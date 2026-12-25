"""Installs Keytrid from the finished setup file, tries it out, updates it while it runs and removes it again.

    python paket/windows/installtest.py dist/Keytrid-0.9.0-setup.exe

Only for a test machine: it installs for the current user and deletes an existing installation.
"""
import ctypes
import glob
import os
import subprocess
import sys
import time
import winreg

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from keytrid.name import VERSION  # noqa: E402
from keytrid.windows import autostart, com, instanz, programme, prozesse  # noqa: E402

SETUP = os.path.abspath(sys.argv[1])
FOLDER = os.path.join(os.environ["LOCALAPPDATA"], "Programs", "Keytrid")
APP = os.path.join(FOLDER, "Keytrid.exe")
LINK = os.path.join(os.environ["APPDATA"], "Microsoft", "Windows", "Start Menu", "Programs", "Keytrid.lnk")
UNINSTALL = r"Software\Microsoft\Windows\CurrentVersion\Uninstall"
SILENT = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"]
failed = 0


def check(name, good, info=""):
    global failed
    failed += not good
    print("ok  " if good else "FAIL", name, info, flush=True)
    return good


def wait(condition, seconds=60):
    end = time.time() + seconds
    while time.time() < end:
        if condition():
            return True
        time.sleep(0.3)
    return bool(condition())


def running():
    return [pid for pid, name in prozesse.laufende() if name in ("keytrid.exe", "keytrid-helper.exe")]


def entry():
    """What the list of installed programs says about Keytrid, as a dictionary."""
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL) as key:
        for i in range(winreg.QueryInfoKey(key)[0]):
            with winreg.OpenKey(key, winreg.EnumKey(key, i)) as program:
                values = dict(winreg.EnumValue(program, n)[:2] for n in range(winreg.QueryInfoKey(program)[1]))
            if values.get("DisplayName", "").startswith("Keytrid"):
                return values
    return {}


def install():
    log = os.path.join(os.environ["TEMP"], "keytrid-setup.log")
    code = subprocess.run([SETUP, *SILENT, f"/LOG={log}"], timeout=180).returncode
    if code:
        with open(log, encoding="utf-8", errors="replace") as f:
            print("".join(f.readlines()[-40:]))
    return code


def start():
    """Starts the installed app with a real window and returns the process once it answers."""
    process = subprocess.Popen([APP])
    wait(lambda: instanz.da() or process.poll() is not None)
    return process


def window():
    return ctypes.windll.user32.FindWindowW(None, "Keytrid")


check("the setup file installs without questions", install() == 0)
check("the program is in place", os.path.exists(APP) and os.path.exists(os.path.join(FOLDER, "keytrid-helper.exe")))
com.bereit()
check("the start menu entry leads to it", os.path.normcase(programme.verknuepfung(LINK)[0]) == os.path.normcase(APP), programme.verknuepfung(LINK)[0])
check("Windows lists the version", entry().get("DisplayVersion") == VERSION, entry().get("DisplayVersion"))
check("nothing starts by itself", not running() and not autostart.an())
check("the installed program passes the start test",
      subprocess.run([sys.executable, os.path.join(ROOT, "paket", "windows", "starttest.py"), FOLDER], timeout=240).returncode == 0)

first = start()
check("it opens a window", first.poll() is None and wait(window, 20))
check("an update over the running app works", install() == 0)
check("the update has closed the app", wait(lambda: first.poll() is not None, 5), first.poll())
second = start()
check("the updated app starts", second.poll() is None and wait(window, 20))

autostart.setzen(True, f'"{APP}"')
settings = os.path.join(os.environ["APPDATA"], "Keytrid", "config.json")
check("the app has stored its settings", wait(lambda: os.path.exists(settings), 10))
remover = glob.glob(os.path.join(FOLDER, "unins*.exe"))
if check("there is an uninstaller", remover):
    subprocess.run([remover[0], *SILENT], timeout=180)
    # The uninstaller continues in a copy of itself, so its end says nothing yet.
    check("uninstalling removes the folder", wait(lambda: not os.path.exists(FOLDER)), glob.glob(os.path.join(FOLDER, "**"), recursive=True)[:8])
    check("and quits the running app", wait(lambda: not running(), 10), running())
    check("and removes the start menu entry", not os.path.exists(LINK))
    check("and the autostart", not autostart.an())
    check("and the entry in the list of programs", not entry())
    check("the settings stay", os.path.exists(settings))
print("all good" if not failed else f"{failed} failed")
sys.exit(bool(failed))
