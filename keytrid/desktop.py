"""Kurze Einblendungen und Benachrichtigungen, passend zum Desktop."""
import os
import subprocess

from .name import KENNUNG, NAME
from .system import WINDOWS

if WINDOWS:
    from .windows.anzeige import bote


def _starten(*befehl):
    try:
        subprocess.Popen(befehl, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except OSError:
        return False


def ist_kde():
    return "KDE" in os.environ.get("XDG_CURRENT_DESKTOP", "").upper().split(":")


def benachrichtigen(text, symbol=KENNUNG, titel=NAME, dauer=6000, ersetzt=None):
    """Ersetzt eine frühere Nachricht mit demselben `ersetzt`, statt sie zu stapeln."""
    if WINDOWS:
        bote.nachricht.emit(titel, text, dauer)
        return True
    # Ohne desktop-entry: Damit zeigt GNOME 50 die Meldung gar nicht erst an.
    zusatz = ["-h", "int:transient:1", "-h", f"string:x-canonical-private-synchronous:{KENNUNG}-{ersetzt}"] if ersetzt else []
    return _starten("notify-send", "-a", NAME, "-i", symbol, "-t", str(dauer), *zusatz, titel, *([text] if text else []))


def einblenden(symbol, text):
    """Zum Beispiel „1600 DPI“. Plasma hat dafür eine eigene Anzeige in der Mitte, sonst eine kurze Nachricht."""
    if WINDOWS:
        bote.einblendung.emit(text)
        return
    if ist_kde() and _starten("busctl", "--user", "call", "org.kde.plasmashell", "/org/kde/osdService",
                              "org.kde.osdService", "showText", "ss", symbol, text):
        return
    benachrichtigen("", symbol, text, 1500, "anzeige")
