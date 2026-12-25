"""Was Linux und Windows unterscheidet und mehrere Teile der App brauchen."""
import os
import sys

from .name import KENNUNG, NAME

WINDOWS = sys.platform == "win32"
GEPACKT = getattr(sys, "frozen", False)  # Als fertiges Programm verteilt, ohne eigenes Python
# Unter Windows bekäme jeder Hilfsprozess sonst ein schwarzes Fenster.
OHNE_FENSTER = {"creationflags": 0x08000000} if WINDOWS else {}


def einstellungsordner():
    if WINDOWS:
        return os.path.join(os.environ.get("APPDATA") or os.path.expanduser(r"~\AppData\Roaming"), NAME)
    return os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), KENNUNG)


def hilfsprozess(modul):
    """Befehl, der ein Modul der App in einem eigenen Prozess startet."""
    if GEPACKT:
        return [os.path.join(os.path.dirname(sys.executable), f"{KENNUNG}-helper.exe"), modul]
    python = sys.executable
    if WINDOWS and python.lower().endswith("pythonw.exe"):
        python = python[:-5] + ".exe"  # pythonw hat keine Ein- und Ausgabe.
    return [python, "-m", f"keytrid.{modul}"]


def selbst():
    """Befehl, der die App startet, für Autostart und Neustart unter Windows."""
    return [sys.executable] if GEPACKT else [sys.executable, "-m", KENNUNG]


def systemsprache():
    """Kürzel der Sprache des Systems, zum Beispiel „de“."""
    for name in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        wert = os.environ.get(name, "")
        if wert:
            return "de" if wert.lower().startswith("de") else "en"
    if WINDOWS:
        import ctypes
        # Die unteren zehn Bit nennen die Sprache ohne das Land, 7 ist Deutsch.
        return "de" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 7 else "en"
    return "en"
