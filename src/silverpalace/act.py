"""Send a command to the elevated clicker. X/Y are game client pixels (as printed by look.py in c(...)).

Usage: python -m silverpalace.act ping | click X Y | drag X Y X2 Y2 | move X Y | quit"""

import ctypes
import json
import socket
import sys

from . import capture
from .paths import DATA


def act(op, *a):
    if op in ("click", "drag"):
        if (DATA / "card.stop").exists() or ctypes.windll.user32.GetAsyncKeyState(0x77) & 0x8001:
            raise SystemExit("F8")
        h = capture.find_window()
        if capture.u.IsIconic(h) or tuple(capture.client_rect(h)[k] for k in ("width", "height")) != capture.SIZE:
            raise SystemExit("遊戲最小化或尺寸改變")
    cmd = {"op": op}
    if len(a) >= 2:
        cmd.update(x=int(a[0]), y=int(a[1]))
    if len(a) >= 4:
        cmd.update(x2=int(a[2]), y2=int(a[3]))
    s = socket.create_connection(("127.0.0.1", 47321), timeout=10)
    s.sendall(json.dumps(cmd).encode())
    r = json.loads(s.recv(65536).decode())
    s.close()
    if not r.get("ok"):
        raise SystemExit(str(r))
    return r


if __name__ == "__main__":
    print(json.dumps(act(*sys.argv[1:]), ensure_ascii=False))
