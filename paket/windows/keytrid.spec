# Builds dist/Keytrid with Keytrid.exe and keytrid-helper.exe.
# Run from the root of the repository: pyinstaller --noconfirm paket/windows/keytrid.spec
import importlib.util
import os
import sys

from PyInstaller.utils.win32 import versioninfo as v

ROOT = os.path.abspath(os.path.join(SPECPATH, "..", ".."))
sys.path.insert(0, ROOT)
from keytrid.name import NAME, VERSION  # noqa: E402

ICON = os.path.join(SPECPATH, "keytrid.ico")
number = tuple(int(n) for n in VERSION.split(".")) + (0,)
info = v.VSVersionInfo(
    ffi=v.FixedFileInfo(filevers=number, prodvers=number),
    kids=[v.StringFileInfo([v.StringTable("040904B0", [
        v.StringStruct("CompanyName", "Epiklal"), v.StringStruct("FileDescription", NAME), v.StringStruct("ProductName", NAME),
        v.StringStruct("FileVersion", VERSION), v.StringStruct("ProductVersion", VERSION), v.StringStruct("LegalCopyright", "GPL-3.0-or-later")])]),
        v.VarFileInfo([v.VarStruct("Translation", [0x0409, 1200])])])
WINDOWS_PARTS = [f"keytrid.windows.{n[:-3]}" for n in os.listdir(os.path.join(ROOT, "keytrid", "windows")) if n.endswith(".py") and n != "__init__.py"]
# Effects may import modules of the standard library, so the helper brings all of it except the large parts nobody needs there.
SKIP = {"antigravity", "ensurepip", "idlelib", "lib2to3", "pydoc_data", "test", "this", "tkinter", "turtle", "turtledemo", "venv"}
STANDARD = [m for m in sys.stdlib_module_names if not m.startswith("_") and m not in SKIP and importlib.util.find_spec(m)]

app = Analysis([os.path.join(SPECPATH, "start.py")], pathex=[ROOT], hiddenimports=WINDOWS_PARTS, excludes=["evdev", "tkinter"],
               datas=[(os.path.join(ROOT, "keytrid", "ui", "logo"), os.path.join("keytrid", "ui", "logo")), (os.path.join(ROOT, "LICENSE"), ".")])
helper = Analysis([os.path.join(SPECPATH, "helper.py")], pathex=[ROOT], excludes=["evdev", "tkinter", "PySide6"],
                  hiddenimports=["keytrid.effektprozess", "keytrid.windows.radwache", "keytrid.windows.grenzen", *STANDARD])
# The software renderer for OpenGL takes 20 MB and Keytrid does not use OpenGL.
app.binaries = [b for b in app.binaries if "opengl32sw" not in b[0].lower()]

app_exe = EXE(PYZ(app.pure), app.scripts, [], exclude_binaries=True, name=NAME, console=False, icon=ICON, version=info, upx=False)
helper_exe = EXE(PYZ(helper.pure), helper.scripts, [], exclude_binaries=True, name="keytrid-helper", console=True, icon=ICON, version=info, upx=False)
COLLECT(app_exe, app.binaries, app.datas, helper_exe, helper.binaries, helper.datas, name=NAME, upx=False)
