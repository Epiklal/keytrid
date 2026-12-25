"""Der Teil des Diagnoseberichts, den Windows anders beantwortet als Linux. Immer englisch."""
import platform
import sys

from ..name import NAME, VERSION
from . import hid, prozesse


def system():
    try:
        from PySide6 import __version__ as qt
    except ImportError:
        qt = "?"
    laeuft = "running" if prozesse.logitech_laeuft() else "not running"
    return [f"{NAME} {VERSION}, Python {platform.python_version()}, PySide6 {qt}",
            f"Windows {platform.release()}, build {sys.getwindowsversion().build}, {platform.machine()}", f"Logitech software: {laeuft}"]


def angeschlossen():
    """Alles von Logitech mit den Sammlungen, in die Windows es aufteilt."""
    alle, zeilen = hid.teile(), []
    for pid, name in hid.angeschlossen():
        zeilen.append(f"{hid.LOGITECH:04x}:{pid:04x} {name}".replace("`", "'"))
        zeilen += [f"  {t.seite:04x}/{t.art:04x} in {t.ein} out {t.aus} reports {' '.join(f'{n:02x}' for n in sorted(t.nummern)) or 'none'}"
                   for t in alle if t.pid == pid]
    return zeilen


def rad(g):
    z = g.treiber()
    return [g.name, f"  {hid.LOGITECH:04x}:{g.pid:04x}", f"  force feedback driver: {'installed' if z['stand'] == 'mit_kraft' else 'none'}",
            f"  axes: {' '.join(f'{u:02x}' for u in sorted(g.leser.achsen)) or 'none'}", f"  buttons: {len(g.leser.knoepfe)}",
            f"  recognized as {g.art}: {' '.join(sorted(g.kann))}"]
