"""Eigener Prozess, der den Effekt-Code ausführt und Bilder liefert.

Gestartet wird er von effekte.py. Über die Standardeingabe kommen Zeilen:
  c <Länge>   danach folgt so viel Python-Code (UTF-8), der ab jetzt gilt
  d <Code>    Taste gedrückt        u <Code>    Taste losgelassen
  b           nächstes Bild liefern
Antworten: 'B' + Anzahl (2 Byte) + je Lampe Code, Rot, Grün, Blau
           'E' + Länge (4 Byte) + JSON mit Fehlertext und Zeile
"""
import colorsys
import json
import math
import os
import random
import struct
import sys
import time
import traceback

from .tastenplan import NAMEN_DEUTSCH, orte
from .sprache import tr

FARBNAMEN = {
    "schwarz": (0, 0, 0), "aus": (0, 0, 0), "weiß": (255, 255, 255), "weiss": (255, 255, 255), "rot": (255, 0, 0),
    "grün": (0, 255, 0), "gruen": (0, 255, 0), "blau": (0, 0, 255), "gelb": (255, 200, 0), "orange": (255, 90, 0),
    "lila": (140, 0, 255), "pink": (255, 0, 140), "türkis": (0, 255, 200), "tuerkis": (0, 255, 200), "cyan": (0, 220, 255),
}
for _neu, _alt in (("black", "schwarz"), ("off", "aus"), ("white", "weiß"), ("red", "rot"), ("green", "grün"), ("blue", "blau"), ("yellow", "gelb"),
                   ("purple", "lila"), ("turquoise", "türkis")):
    FARBNAMEN[_neu] = FARBNAMEN[_alt]
MERKEN = 4.0  # So viele Sekunden bleibt ein Tastendruck in `druecke`
_zwischen = {}


def rgb(farbe):
    """'#ff0000', 'rot' oder (255, 0, 0) zu drei Zahlen."""
    if isinstance(farbe, str):
        wert = _zwischen.get(farbe)
        if wert is None:
            text = farbe.strip().lower()
            if text in FARBNAMEN:
                wert = FARBNAMEN[text]
            elif text.startswith("#") and len(text) == 7:
                wert = tuple(int(text[i:i + 2], 16) for i in (1, 3, 5))
            else:
                raise ValueError(tr("Unbekannte Farbe: {!r}").format(farbe))
            if len(_zwischen) < 2000:
                _zwischen[farbe] = wert
        return wert
    if farbe is None:
        return (0, 0, 0)
    r, g, b = farbe
    return (min(255, max(0, int(r))), min(255, max(0, int(g))), min(255, max(0, int(b))))


def mischen(a, b, anteil):
    """0 ergibt Farbe a, 1 ergibt Farbe b."""
    anteil = min(1.0, max(0.0, anteil))
    a, b = rgb(a), rgb(b)
    return (a[0] + (b[0] - a[0]) * anteil, a[1] + (b[1] - a[1]) * anteil, a[2] + (b[2] - a[2]) * anteil)


def dunkler(farbe, helligkeit):
    """Helligkeit von 0 (aus) bis 1 (unverändert)."""
    return mischen((0, 0, 0), farbe, helligkeit)


def regenbogen(stelle, helligkeit=1.0, saettigung=1.0):
    """Farbe im Regenbogen, 0 und 1 sind beide Rot."""
    r, g, b = colorsys.hsv_to_rgb(stelle % 1.0, saettigung, min(1.0, max(0.0, helligkeit)))
    return (r * 255, g * 255, b * 255)


def rainbow(position, brightness=1.0, saturation=1.0):
    return regenbogen(position, brightness, saturation)


class Taste:
    __slots__ = ("code", "name", "x", "y", "breite")

    def __init__(self, code, name, x, y, breite):
        self.code, self.name, self.x, self.y, self.breite = code, name, x, y, breite

    def abstand(self, anderes):
        """Entfernung in Tastenbreiten zu einer Taste oder einem Druck."""
        return math.hypot(self.x - anderes.x, self.y - anderes.y)

    distance = abstand
    width = property(lambda self: self.breite)

    def __repr__(self):
        return f"<Taste {self.name}>"


class Druck:
    """Ein Tastendruck. `alter` zählt die Sekunden seit dem Drücken."""
    __slots__ = ("taste", "name", "x", "y", "beginn", "alter", "gehalten")

    def __init__(self, taste, jetzt):
        self.taste, self.name, self.x, self.y = taste, taste.name, taste.x, taste.y
        self.beginn, self.alter, self.gehalten = jetzt, 0.0, True

    abstand = distance = Taste.abstand
    key, start = property(lambda self: self.taste), property(lambda self: self.beginn)
    age, held = property(lambda self: self.alter), property(lambda self: self.gehalten)


ALLE = [Taste(*o) for o in orte()]
NACH_CODE = {t.code: t for t in ALLE}
NACH_NAME = {t.name: t for t in ALLE}
for _code, _name in NAMEN_DEUTSCH.items():
    NACH_NAME.setdefault(_name, NACH_CODE[_code])


def _nach_name(name):
    return NACH_NAME[name.upper()]


def neue_umgebung():
    """Alles, was ein Effekt ohne import benutzen kann, auf Deutsch und Englisch."""
    return {
        "__name__": "effekt", "__builtins__": __builtins__, "mischen": mischen, "dunkler": dunkler, "regenbogen": regenbogen,
        "rgb": rgb, "math": math, "random": random, "sin": math.sin, "cos": math.cos, "pi": math.pi, "tasten": ALLE,
        "taste_mit_namen": _nach_name, "mix": mischen, "darker": dunkler, "rainbow": rainbow, "keys": ALLE, "key_named": _nach_name,
    }


class Effekt:
    def __init__(self, quelle):
        umgebung = neue_umgebung()
        exec(compile(quelle, "effekt", "exec"), umgebung)
        self.je_taste, self.ganz = umgebung.get("farbe") or umgebung.get("color"), umgebung.get("bild") or umgebung.get("frame")
        if not callable(self.je_taste) and not callable(self.ganz):
            raise ValueError(tr("Es fehlt eine Funktion „farbe(taste, zeit, druecke)“ oder „bild(tasten, zeit, druecke)“."))

    def rechnen(self, zeit, druecke):
        if callable(self.ganz):
            ergebnis = {}
            for schluessel, farbe in (self.ganz(ALLE, zeit, druecke) or {}).items():
                t = schluessel if isinstance(schluessel, Taste) else NACH_NAME.get(str(schluessel).upper()) or NACH_CODE.get(schluessel)
                if t is None:
                    raise ValueError(tr("Diese Taste gibt es nicht: {!r}").format(schluessel))
                ergebnis[t.code] = rgb(farbe)
            return [(t.code, ergebnis.get(t.code, (0, 0, 0))) for t in ALLE]
        f = self.je_taste
        return [(t.code, rgb(f(t, zeit, druecke))) for t in ALLE]


def fehlertext(f):
    zeile = None
    if isinstance(f, SyntaxError):
        return f"{f.msg}", f.lineno
    for r in traceback.extract_tb(f.__traceback__):
        if r.filename == "effekt":
            zeile = r.lineno
    return f"{type(f).__name__}: {f}" if not isinstance(f, ValueError) else str(f), zeile


def main():
    # print() im Effekt darf die Bilder nicht stören und landet deshalb in der Fehlerausgabe.
    if sys.platform == "win32":
        from .windows.grenzen import begrenzen
        begrenzen()
    ausgabe = os.fdopen(os.dup(1), "wb", buffering=0)
    os.dup2(2, 1)
    sys.stdout = os.fdopen(1, "w", buffering=1)
    eingabe = sys.stdin.buffer
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
        os.nice(5)
    except (ImportError, OSError, ValueError):
        pass
    ausgabe.write(b"R")  # Bereit, ab jetzt zählt die Zeit je Bild.
    effekt, druecke, los = None, [], time.monotonic()

    def fehler(f):
        text, zeile = fehlertext(f)
        roh = json.dumps({"text": text, "zeile": zeile}).encode()
        ausgabe.write(b"E" + struct.pack(">I", len(roh)) + roh)

    while True:
        befehl = eingabe.readline().split()
        if not befehl:
            return
        art = befehl[0]
        if art == b"c":
            quelle = eingabe.read(int(befehl[1])).decode()
            try:
                effekt, los = Effekt(quelle), time.monotonic()
            except Exception as f:  # Fremder Code darf alles werfen.
                effekt = None
                fehler(f)
        elif art == b"d":
            t = NACH_CODE.get(int(befehl[1]))
            if t:
                druecke.append(Druck(t, time.monotonic()))
                del druecke[:-40]
        elif art == b"u":
            for d in druecke:
                if d.taste.code == int(befehl[1]):
                    d.gehalten = False
        elif art == b"b":
            jetzt = time.monotonic()
            for d in druecke:
                d.alter = jetzt - d.beginn
            druecke = [d for d in druecke if d.alter < MERKEN or d.gehalten]
            if effekt is None:
                ausgabe.write(b"B\0\0")
                continue
            try:
                lampen = effekt.rechnen(jetzt - los, druecke)
            except Exception as f:
                effekt = None
                fehler(f)
                ausgabe.write(b"B\0\0")  # Der Läufer wartet auf ein Bild, auch wenn es leer ist.
                continue
            ausgabe.write(b"B" + struct.pack(">H", len(lampen)) + b"".join(bytes((c, *f)) for c, f in lampen))


if __name__ == "__main__":
    main()
