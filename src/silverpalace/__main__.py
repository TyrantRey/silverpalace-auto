"""Entry point for `python -m silverpalace`, the `silverpalace` script and SilverPalace.exe.

No argument opens the window. A mode word runs one part without it:
card [--rewards] [--one] | clicker | coffee [peak|fast|1-7] | selftest"""

import os
import sys
import tempfile
import traceback
from pathlib import Path

from .paths import DATA

PARTS = ("card", "clicker", "coffee")


def selftest():
    """Check that every part imports and its data files are in place. Touches neither the game nor the screen."""
    out = []
    try:
        from . import app, campaign, clicker, coffee, look, recog  # noqa: F401

        out.append(f"card templates: {sum(map(len, recog.templates().values()))}")
        out.append(f"coffee templates: {len(coffee.UI)}")
        if not look.SERVER.is_file():
            raise FileNotFoundError(look.SERVER)
        out.append("ok")
    except (Exception, SystemExit):
        out.append(traceback.format_exc())
    (Path(tempfile.gettempdir()) / "sp_selftest.txt").write_text("\n".join(out), encoding="utf-8")


def run_part(mode, args):
    if sys.stdout is None:  # windowed exe / pythonw: no console
        sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")
    crash = DATA / f"{mode}_error.txt"  # the window shows this in 執行記錄 if the part dies
    crash.unlink(missing_ok=True)
    try:
        if mode == "card":
            from . import campaign

            campaign.main()
        elif mode == "clicker":
            from . import clicker

            clicker.main()
        else:
            from . import coffee

            coffee.main(args)
    except Exception:
        crash.write_text(traceback.format_exc(), encoding="utf-8")
        raise


def main():
    for stream in (sys.stdout, sys.stderr):  # Traditional Chinese Windows (cp950) cannot print 简体
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "selftest":
        selftest()
    elif mode in PARTS:
        run_part(mode, sys.argv[2:])
    else:
        from . import app

        app.main()


if __name__ == "__main__":
    main()
