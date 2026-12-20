"""Capture the game window and read its text with the OCR built into Windows (no model ships with the program).

The game may be set to Simplified or Traditional Chinese. Traditional text is converted to Simplified
right after OCR, so every page, button and card name elsewhere in the program is matched in Simplified only.

Usage: python -m silverpalace.look [x0 y0 x1 y1]   (region in client px)"""

import ctypes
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
from .paths import DATA, RESOURCES

SERVER = RESOURCES / "ocr_server.ps1"
SHOT = os.path.join(tempfile.gettempdir(), "sp_shot.png")
LANGUAGES = {"zh-Hans-CN": "简体中文", "zh-Hant-TW": "繁體中文"}  # game languages the bot reads
LANG = "zh-Hans-CN"
SETTING = DATA / "language.txt"  # the game language chosen in the window; missing = LANG
# Traditional characters that Windows' own mapping (LCMapStringEx) leaves alone or maps to a rare form.
# The last one is an OCR misreading: the zh-Hant engine reads 競 (in 開始競秘, 競秘獎勵) as 兢.
EXTRA = str.maketrans("後燻薰乾麼麽於徵嚐鑑蹟夥慾鍾麪盃菸兢", "后熏熏干么么于征尝鉴迹伙欲钟面杯烟竞")


def language():
    """OCR language of the game text."""
    try:
        lang = SETTING.read_text(encoding="utf-8").strip()
    except OSError:
        return LANG
    return lang if lang in LANGUAGES else LANG


def set_language(lang):
    if lang not in LANGUAGES:
        raise ValueError(lang)
    SETTING.write_text(lang, encoding="utf-8")


def simplify(s):
    """Traditional Chinese -> Simplified, character by character. Simplified text comes back unchanged."""
    if not s or s.isascii():
        return s
    out = ctypes.create_unicode_buffer(len(s) + 1)
    n = ctypes.windll.kernel32.LCMapStringEx("zh-CN", 0x02000000, s, len(s), out, len(s) + 1, None, None, 0)
    return (out.value if n else s).translate(EXTRA)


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
    if txt.startswith("NOLANG") and lang not in LANGUAGES:
        return _ask(path, language())  # digits read with any language
    if txt.startswith("NOLANG"):
        raise SystemExit(f"{LANG_ERR}：请在 Windows「设置 → 时间和语言 → 语言」里安装 {lang} 的光学字符识别（OCR）")
    if not txt or txt.startswith("ERR"):
        raise RuntimeError(txt or "ocr server closed")
    return json.loads(txt)


def ocr(path, lang=None):
    """Text lines of an image: [{t, w: [{t, x, y, w, h}]}], in `lang` or the game language.
    Restarts the OCR process once if it fails."""
    global _srv
    lang = lang or language()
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
        lines.append(dict(t=simplify(clean(l["t"])), cx=int(cx), cy=int(cy)))
    return lines, box


def zoom(region, scale=2, shot=None):
    """Lines of one region of a saved frame (the one look() saved last), enlarged, without a new capture.
    The Traditional Chinese OCR skips some small labels on a full frame that it reads in a crop."""
    from PIL import Image

    x0, y0, x1, y1 = region
    path = SHOT.replace(".png", "_zoom.png")
    with Image.open(shot or SHOT) as frame:
        im = frame.crop(region)
        im.resize((im.width * scale, im.height * scale)).save(path)
    lines = []
    for l in ocr(path):
        ws = l["w"]
        cx = x0 + (min(w["x"] for w in ws) + max(w["x"] + w["w"] for w in ws)) / 2 / scale
        cy = y0 + (min(w["y"] for w in ws) + max(w["y"] + w["h"] for w in ws)) / 2 / scale
        lines.append(dict(t=simplify(clean(l["t"])), cx=int(cx), cy=int(cy)))
    return lines


if __name__ == "__main__":
    reg = tuple(map(int, sys.argv[1:5])) if len(sys.argv) >= 5 else None
    for l in look(reg)[0]:
        print(f"c({l['cx']},{l['cy']}) {l['t']}")
