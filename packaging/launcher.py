"""Single-file launcher: SilverPalace-v<ver>.exe = this (PyInstaller onefile) + the release zip appended to its end.
First run unpacks the program to %LOCALAPPDATA%\\SilverPalace\\<version>; later runs start it straight away,
so logs, progress and settings persist (a plain onefile build would lose them in a fresh temp dir every run).
The version is the zip's comment, written by package_release.py from pyproject.toml."""

import ctypes
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

home = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "SilverPalace"


def box(text, flags=0x40):
    ctypes.windll.user32.MessageBoxW(None, text, "SilverPalace 自動助手", flags)


def main():
    base = home
    try:
        with zipfile.ZipFile(sys.executable) as z:  # the zip sits at the end of this exe
            version = z.comment.decode("ascii")
            if not version or any(c not in "0123456789." for c in version):
                raise ValueError("release archive has no version")
            base = home / version
            exe = base / "SilverPalace" / "SilverPalace.exe"
            if not exe.exists():
                tmp = home / (version + ".part")
                shutil.rmtree(tmp, ignore_errors=True)
                z.extractall(tmp)
                shutil.rmtree(base, ignore_errors=True)
                tmp.rename(base)
        subprocess.Popen([str(exe)] + sys.argv[1:], cwd=str(exe.parent))
    except Exception as e:
        box(f"啟動失敗：{e}\n\n請檢查 {base} 的寫入權限。", 0x10)


if __name__ == "__main__":
    main()
