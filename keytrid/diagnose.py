"""Diagnosebericht zum Einfügen in ein Issue: welche Geräte da sind, was sie melden und welcher Treiber läuft.

Der Bericht ist immer englisch. Seriennummern und Namen, die jemand selbst vergeben hat, kommen nicht hinein.
Deshalb stehen auch die Schlüssel der App (maus-1a2b3c4d) nicht darin, sie enthalten die Nummer des einzelnen Geräts.
"""
import glob
import os
import platform
import struct

from . import lenkrad, zugriff
from .hidpp import F_FEATURE_SET, F_FIRMWARE, Hidpp, HidppFehler, LOGITECH, NichtErreichbar, kandidaten
from .name import NAME, VERSION
from .system import WINDOWS

if WINDOWS:
    from .windows import diagnose as unter_windows

BLUETOOTH = 0x0005
VERSTECKT = 0xE0  # veraltet, versteckt oder nur für den Hersteller


def _datei(pfad):
    try:
        with open(pfad, encoding="utf-8", errors="replace") as f:
            # Der Text landet in einem Codeblock, den ein ` beenden würde.
            return "".join(z for z in f.read().strip() if z.isprintable()).replace("`", "'")
    except OSError:
        return ""


def _fehlertext(fehler):
    return "no answer" if isinstance(fehler, NichtErreichbar) else f"error {fehler.code}"


def system():
    if WINDOWS:
        return unter_windows.system()
    try:
        verteilung = platform.freedesktop_os_release().get("PRETTY_NAME", "Linux")
    except OSError:
        verteilung = "Linux"
    try:
        from PySide6 import __version__ as qt
    except ImportError:
        qt = "?"
    umgebung = os.environ.get("XDG_CURRENT_DESKTOP") or "unknown desktop"
    regeln = {art: "installed" if zugriff.installiert(art) else "not installed" for art in zugriff.REGELN}
    return [f"{NAME} {VERSION}, Python {platform.python_version()}, PySide6 {qt}",
            f"{verteilung}, kernel {platform.release()}, {umgebung} on {os.environ.get('XDG_SESSION_TYPE') or 'unknown session'}",
            f"udev rule for devices: {regeln['geraete']}, for typing effects: {regeln['tippen']}"]


def angeschlossen(wurzel="/sys"):
    """Alles von Logitech, auch was die App nicht kennt, mit dem Treiber, den Linux dafür nimmt."""
    if WINDOWS:
        return unter_windows.angeschlossen()
    treiber, funk = {}, set()
    for ordner in sorted(glob.glob(f"{wurzel}/bus/hid/devices/*")):
        try:
            bus, vid, rest = os.path.basename(ordner).split(":")
            bus, vid, pid = int(bus, 16), int(vid, 16), int(rest.split(".")[0], 16)
        except ValueError:
            continue
        if vid != LOGITECH:
            continue
        if os.path.exists(f"{ordner}/driver"):
            treiber.setdefault(pid, set()).add(os.path.basename(os.path.realpath(f"{ordner}/driver")))
        if bus == BLUETOOTH:
            funk.add(pid)  # Ohne Namen, den kann man bei manchen Geräten selbst vergeben.
    zeilen = []
    for ordner in sorted(glob.glob(f"{wurzel}/bus/usb/devices/*")):
        if _datei(f"{ordner}/idVendor").lower() != f"{LOGITECH:04x}":
            continue
        pid = int(_datei(f"{ordner}/idProduct") or "0", 16)
        zeilen.append((pid, _datei(f"{ordner}/product") or "no name"))
    zeilen += [(pid, "Bluetooth") for pid in sorted(funk)]
    return [f"{LOGITECH:04x}:{pid:04x} {name}, driver {' '.join(sorted(treiber.get(pid, ()))) or 'none'}" for pid, name in zeilen]


def features(hid):
    """Liest die ganze Feature-Tabelle des Geräts als [(Nummer, Art, Version)]."""
    anzahl = hid.ruf(F_FEATURE_SET, 0)[0]
    return [struct.unpack(">HBB", hid.ruf(F_FEATURE_SET, 1, i)[:4]) for i in range(1, anzahl + 1)]


def hidpp_geraet(ep, index, g=None):
    """Ein Gerät am Kabel oder an einem Platz eines Empfängers. None, wenn dort nichts ist."""
    ort = f"{LOGITECH:04x}:{ep.pid:04x}" + (f", receiver slot {index}" if ep.ist_empfaenger else "")
    hid = g.hid if g else Hidpp(ep, index)
    try:
        version = hid.ping()
    except HidppFehler as f:
        if g is None and ep.ist_empfaenger:
            return None
        return [g.name if g else "Unknown device", f"  {ort}", f"  HID++ 2.0: {_fehlertext(f)}"]

    def versuch(funktion):
        try:
            return funktion()
        except HidppFehler as f:
            return _fehlertext(f)

    # Die Bytes 1 bis 4 gehören zum einzelnen Gerät und bleiben weg, 7 bis 12 nennen das Modell.
    modell = versuch(lambda: hid.ruf(F_FIRMWARE, 0)[7:13].hex())
    tabelle = versuch(lambda: features(hid))
    zeilen = [g.name if g else versuch(hid.name), f"  {ort}",
              f"  HID++ {version[0]}.{version[1]}, type {versuch(hid.geraetetyp)}, model {modell}",
              f"  recognized as {g.art}: {' '.join(sorted(g.kann)) or 'nothing to set'}" if g else "  not recognized"]
    if isinstance(tabelle, str):
        return [*zeilen, f"  features: {tabelle}"]
    for titel, versteckt in (("features", False), ("hidden features", True)):
        teil = " ".join(f"{nummer:04x}v{v}" for nummer, art, v in tabelle if bool(art & VERSTECKT) == versteckt)
        if teil:
            zeilen.append(f"  {titel}: {teil}")
    return zeilen


def rad(g):
    if WINDOWS:
        return unter_windows.rad(g)
    zeilen = [g.name, f"  {LOGITECH:04x}:{g.pid:04x}"]
    name, modul = g.treiber_im_system()
    fassung = _datei(f"/sys/module/{modul}/version") if modul else ""
    zeilen.append(f"  driver {name or 'none'}, module {' '.join(t for t in (modul or 'none', fassung) if t)}")
    dateien = [n for n in lenkrad.DATEIEN if g._pfad(n)]
    zeilen.append(f"  driver settings: {' '.join(dateien) or 'none'}{'' if g.zustand.get('zugriff') else ' (no write access)'}")
    if g._eingabe:
        from evdev import ecodes as e
        kann = g._eingabe.capabilities()

        def name_von(code, tabelle):
            namen = tabelle.get(code, str(code))
            # Manche Codes heißen zusätzlich FF_EFFECT_MIN oder FF_WAVEFORM_MIN, das sind nur Grenzen.
            return namen if isinstance(namen, str) else next((n for n in namen if not n.endswith(("_MIN", "_MAX"))), namen[0])

        def namen(art, tabelle):
            return " ".join(name_von(c[0] if isinstance(c, tuple) else c, tabelle) for c in kann.get(art, [])) or "none"
        zeilen += [f"  force feedback: {namen(e.EV_FF, e.FF)}", f"  axes: {namen(e.EV_ABS, e.ABS)}", f"  buttons: {len(kann.get(e.EV_KEY, []))}"]
    return [*zeilen, f"  recognized as {g.art}: {' '.join(sorted(g.kann))}"]


def bericht(z):
    """Der ganze Bericht als Text. Fragt die Geräte ab und gehört deshalb in den Arbeitsthread der Zentrale."""
    teile = [system(), ["Connected Logitech devices:", *(f"  {x}" for x in angeschlossen() or ["none"])]]
    for pfad, pid, _name in kandidaten():
        if pfad not in z._endpunkte:
            teile.append([f"Not opened: {LOGITECH:04x}:{pid:04x}", f"  {'no permission' if not WINDOWS and not os.access(pfad, os.R_OK | os.W_OK) else 'busy or just connected'}"])
    for ep in list(z._endpunkte.values()):
        for index in ep.plaetze:
            teile.append(hidpp_geraet(ep, index, z._bekannt.get((ep.pfad, index))))
    teile += [rad(g) for g in list(z.geraete.values()) if g.art == "lenkrad"]
    return "```text\n" + "\n\n".join("\n".join(t) for t in teile if t) + "\n```\n"
