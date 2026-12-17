"""Capture the game window and read its text with the OCR built into Windows (no model ships with the program).

Usage: python -m silverpalace.look [x0 y0 x1 y1]   (region in client px)"""

import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

from . import capture
from .paths import RESOURCES

SERVER = RESOURCES / "ocr_server.ps1"
SHOT = os.path.join(tempfile.gettempdir(), "sp_shot.png")
LANG = "zh-Hans-CN"  # the game must be set to Simplified Chinese
LANG_ERR = "缺少文字识别语言包"  # campaign.py stops at once on this prefix instead of retrying


def clean(s):
    return re.sub(r"(?<=[^\x00-\x7f]) (?=[^\x00-\x7f])", "", s).strip()


_srv = None


def _ask(path, lang):
    """One request to the persistent OCR process (starting PowerShell per image would cost ~1 s each)."""
    global _srv
    if _srv is None or _srv.poll() is not None:
        _srv = subprocess.Popen(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SERVER)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    _srv.stdin.write((path + "|" + lang + "\n").encode("utf-8"))
    _srv.stdin.flush()
    box = []  # a hung WinRT call must not freeze the bot
    th = threading.Thread(target=lambda: box.append(_srv.stdout.readline()), daemon=True)
    th.start()
    th.join(8)
    if not box:
        raise TimeoutError("ocr server hung")
    txt = box[0].decode("utf-8", "replace").strip()
    if txt.startswith("NOLANG") and lang != LANG:
        return _ask(path, LANG)  # digits read with any language
    if txt.startswith("NOLANG"):
        raise SystemExit(f"{LANG_ERR}：请在 Windows「设置 → 时间和语言 → 语言」里安装 {lang} 的光学字符识别（OCR）")
    if not txt or txt.startswith("ERR"):
        raise RuntimeError(txt or "ocr server closed")
    return json.loads(txt)


def ocr(path, lang=LANG):
    """Text lines of an image: [{t, w: [{t, x, y, w, h}]}]. Restarts the OCR process once if it fails."""
    global _srv
    mine = os.path.join(tempfile.gettempdir(), f"sp_ocr_{os.getpid()}_")
    tmp = f"{mine}{time.time_ns()}.png"
    shutil.copyfile(path, tmp)  # WinRT may keep the file open: a new name each time
    for old in glob.glob(glob.escape(mine) + "*.png"):
        if old != tmp:
            try:
                os.remove(old)
            except OSError:
                pass
    for attempt in (0, 1):
        try:
            return _ask(tmp, lang)
        except (OSError, RuntimeError, TimeoutError, ValueError):
            if _srv:
                _srv.kill()
            _srv = None
            if attempt:
                raise
            time.sleep(0.2)


def look(region=None):
    path, box = capture.grab(SHOT)
    if region:
        from PIL import Image

        x0, y0, x1, y1 = region
        im = Image.open(path).crop(region)
        im = im.resize((im.width * 2, im.height * 2))
        im.save(path)
        f, ox, oy = 2, x0, y0
    else:
        f, ox, oy = 1, 0, 0
    lines = []
    res = [(l, 0) for l in ocr(path)]
    if not res and not region:  # Windows OCR sometimes returns nothing for a full frame; halves still read fine
        from PIL import Image

        im = Image.open(path)
        res = []
        for k, (a, b) in enumerate(((0, 540), (540, 1080))):
            hp = path.replace(".png", f"_h{k}.png")
            im.crop((0, a, im.width, b)).save(hp)
            res += [(l, a) for l in ocr(hp)]
    for l, dy in res:
        ws = l["w"]
        x0 = min(w["x"] for w in ws)
        y0 = min(w["y"] for w in ws) + dy
        x1 = max(w["x"] + w["w"] for w in ws)
        y1 = max(w["y"] + w["h"] for w in ws) + dy
        cx = ox + (x0 + x1) / 2 / f
        cy = oy + (y0 + y1) / 2 / f
        if "UID" in l["t"].upper() or (cx < 420 and cy > 1035):
            continue  # account id corner: never read or log it
        lines.append(dict(t=clean(l["t"]), cx=int(cx), cy=int(cy)))
    return lines, box


if __name__ == "__main__":
    reg = tuple(map(int, sys.argv[1:5])) if len(sys.argv) >= 5 else None
    for l in look(reg)[0]:
        print(f"c({l['cx']},{l['cy']}) {l['t']}")
