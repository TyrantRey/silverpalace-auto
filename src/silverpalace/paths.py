"""Where things live. RESOURCES is read-only package data; DATA holds logs, state and stop flags.

Packaged (SilverPalace.exe): DATA is the folder of the exe, so a release keeps its progress beside the program.
From source: DATA is %LOCALAPPDATA%\\SilverPalace\\data, so nothing is written into the installed package."""

import os
import sys
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)
RESOURCES = Path(__file__).resolve().parent
DATA = (
    Path(sys.executable).resolve().parent
    if FROZEN
    else Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "SilverPalace" / "data"
)
DATA.mkdir(parents=True, exist_ok=True)


def command(mode="", windowed=False):
    """Program and arguments that start one part: the exe with a mode word, or `python -m silverpalace <mode>`."""
    if FROZEN:
        return sys.executable, [mode] if mode else []
    python = Path(sys.executable).with_name("pythonw.exe" if windowed else "python.exe")
    return str(python), ["-I", "-X", "utf8", "-m", "silverpalace"] + ([mode] if mode else [])
