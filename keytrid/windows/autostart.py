"""Start beim Anmelden, eingetragen in der Registry des Benutzers."""
import subprocess
import sys

from ..name import NAME
from ..system import GEPACKT, selbst

if sys.platform == "win32":
    import winreg

EINTRAG = r"Software\Microsoft\Windows\CurrentVersion\Run"
# Hier merkt sich der Task-Manager, was jemand dort ausgeschaltet hat.
ERLAUBT = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"


def befehl():
    teile = selbst()
    if not GEPACKT and teile[0].lower().endswith("python.exe"):
        teile[0] = teile[0][:-4] + "w.exe"  # Ohne Konsolenfenster
    return subprocess.list2cmdline(teile)


def _lesen(pfad):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, pfad) as k:
            return winreg.QueryValueEx(k, NAME)[0]
    except OSError:
        return None


def an():
    stand = _lesen(ERLAUBT)
    return _lesen(EINTRAG) is not None and not (isinstance(stand, bytes) and stand and stand[0] & 1)


def setzen(ein, befehl):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, EINTRAG) as k:
        if ein:
            winreg.SetValueEx(k, NAME, 0, winreg.REG_SZ, f"{befehl} --versteckt")
        else:
            _loeschen(k)
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ERLAUBT, 0, winreg.KEY_SET_VALUE) as k:
            _loeschen(k)
    except OSError:
        pass


def _loeschen(k):
    try:
        winreg.DeleteValue(k, NAME)
    except FileNotFoundError:
        pass
