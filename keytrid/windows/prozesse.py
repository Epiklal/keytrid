"""Laufende Programme: für Profile, die mit einem Spiel angehen, und um G HUB zu bemerken."""
import ctypes as c
import sys
from ctypes import wintypes as w

from .api import PROCESSENTRY32W, UNGUELTIG, kernel32

if sys.platform == "win32":
    import winreg

# Der Dienst lghub_updater läuft auch dann, wenn G HUB nichts einstellt. LCore gehört zur älteren Gaming Software.
LOGITECH = {"lghub_agent.exe", "lcore.exe"}


def _alle():
    """Alle Prozesse als (Nummer, Name)."""
    bild = kernel32.CreateToolhelp32Snapshot(2, 0)  # TH32CS_SNAPPROCESS
    if bild in (None, UNGUELTIG):
        return
    try:
        eintrag = PROCESSENTRY32W(dwSize=c.sizeof(PROCESSENTRY32W))
        weiter = kernel32.Process32FirstW(bild, c.byref(eintrag))
        while weiter:
            yield eintrag.th32ProcessID, eintrag.szExeFile.lower()
            weiter = kernel32.Process32NextW(bild, c.byref(eintrag))
    finally:
        kernel32.CloseHandle(bild)


def _steamspiel():
    """Nummer des Spiels, das Steam gerade ausführt, sonst 0."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            return int(winreg.QueryValueEx(k, "RunningAppID")[0])
    except (OSError, ValueError):
        return 0


def laufende():
    """Alle Prozesse und das laufende Steam-Spiel, jeweils als (Nummer, Name)."""
    da, spiel = set(_alle()), _steamspiel()
    return da | {(0, f"steam:{spiel}")} if spiel else da


def _app_kennung(nummer):
    """Kennung einer App aus dem Microsoft Store, sonst ""."""
    griff = kernel32.OpenProcess(0x1000, False, nummer)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not griff:
        return ""
    try:
        laenge = w.DWORD(256)
        puffer = c.create_unicode_buffer(laenge.value)
        return puffer.value if kernel32.GetApplicationUserModelId(griff, c.byref(laenge), puffer) == 0 else ""
    except OSError:
        return ""
    finally:
        kernel32.CloseHandle(griff)


def merkmale(prozess):
    """Woran `spiele.merkmal_aus_befehl` einen Prozess wiedererkennt."""
    nummer, name = prozess
    if name.startswith("steam:"):
        return frozenset({name})
    app = _app_kennung(nummer).lower() if nummer else ""
    return frozenset({f"prozess:{name}", f"app:{app}"} if app else {f"prozess:{name}"})


def logitech_laeuft():
    return any(name in LOGITECH for _nummer, name in _alle())
