"""Check the PyInstaller bundle and pack it. Run by build.ps1 -Public: python package_release.py <version>

Makes dist_public/SilverPalace-v<version>-win64.zip and SilverPalace-v<version>.exe (launcher + that zip)."""

import shutil
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist_public"
BUILD = ROOT / "build"
PACKAGE = "SilverPalace/_internal/silverpalace/"
REQUIRED = ("ocr_server.ps1", "icon_public.ico", "templates/A_0.png", "coffee_ui/refill.png")
# The program reads the screen with Windows OCR and template matching: no model, no ML runtime, no dev tools.
BANNED_MODULES = {
    "torch", "torchvision", "tensorflow", "onnxruntime", "onnxocr", "rapidocr_onnxruntime", "paddle",
    "scipy", "pandas", "matplotlib", "pytest", "ruff", "mss",
}  # fmt: skip
BANNED_FILES = (".onnx", ".pt", ".npz", ".log")


def validate(files, modules):
    """files: paths inside the release zip; modules: names in the bundled Python archive."""
    missing = [name for name in REQUIRED if PACKAGE + name not in files]
    if missing:
        raise ValueError(f"Missing program data: {missing}")
    unwanted = [p for p in files if p.lower().endswith(BANNED_FILES) or "opencv_videoio_ffmpeg" in p.lower()]
    bad_modules = BANNED_MODULES.intersection(n.partition(".")[0] for n in modules)
    if unwanted or bad_modules:
        raise ValueError(f"Unexpected release contents: {unwanted} {sorted(bad_modules)}")


def package(version):
    from PyInstaller.archive.readers import ZlibArchiveReader

    modules = ZlibArchiveReader(str(BUILD / "SilverPalace" / "PYZ-00.pyz")).toc
    paths = sorted(f for f in (DIST / "SilverPalace").rglob("*") if f.is_file())
    names = [p.relative_to(DIST).as_posix() for p in paths]
    validate(names, modules)
    archive = DIST / f"SilverPalace-v{version}-win64.zip"
    exe = DIST / f"SilverPalace-v{version}.exe"
    with ZipFile(archive, "w", ZIP_DEFLATED, compresslevel=9) as z:
        z.comment = version.encode("ascii")  # launcher.py reads its version from here
        for path, name in zip(paths, names):
            z.write(path, name)
    with exe.open("wb") as out:
        for path in (BUILD / "launch" / "SilverPalace.exe", archive):
            with path.open("rb") as src:
                shutil.copyfileobj(src, out)
    for item in (archive, exe):
        with ZipFile(item) as z:
            if z.namelist() != names or z.comment.decode() != version or z.testzip() is not None:
                raise ValueError(f"Archive integrity failure: {item}")
        print(f"{item.name}: {item.stat().st_size / 1_000_000:.2f} MB")


if __name__ == "__main__":
    package(sys.argv[1])
