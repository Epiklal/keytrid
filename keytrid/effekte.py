"""Eigene Effekte: Dateien, Baukasten und der Läufer, der sie auf die Tastatur bringt."""
import glob
import json
import logging
import os
import re
import struct
import subprocess
import threading
import time

from .hidpp import HidppFehler
from .konfig import ORDNER
from .tastenlicht import vergroebern
from .tastenplan import EVDEV_ZU_LICHT
from .name import KENNUNG
from .sprache import ENGLISCH, tr
from .system import OHNE_FENSTER, WINDOWS, hilfsprozess

log = logging.getLogger(KENNUNG)
EFFEKTORDNER = os.path.join(ORDNER, "effekte")

GRUNDARTEN = [("statisch", tr("Feste Farbe")), ("verlauf", tr("Verlauf")), ("atmen", tr("Atmen")), ("farbwechsel", tr("Farbwechsel")),
              ("regenbogen", tr("Regenbogen"))]
REAKTIONEN = [("keine", tr("Nichts")), ("welle", tr("Welle")), ("leuchten", tr("Taste leuchtet")), ("umkreis", tr("Umkreis")), ("kreuz", tr("Kreuz"))]

VORLAGEN_BAUKASTEN = {
    tr("Schwarze Welle"): {"grund": {"art": "statisch", "farbe": "#ff0000", "farbe2": "#ff6a00", "tempo": 50},
                       "tippen": {"art": "welle", "farbe": "#000000", "bunt": False, "tempo": 50, "groesse": 40}},
    tr("Regenbogen mit Blitz"): {"grund": {"art": "regenbogen", "farbe": "#ff0000", "farbe2": "#0030ff", "tempo": 45},
                             "tippen": {"art": "umkreis", "farbe": "#ffffff", "bunt": False, "tempo": 45, "groesse": 35}},
    tr("Leuchtspur"): {"grund": {"art": "statisch", "farbe": "#000a28", "farbe2": "#0030ff", "tempo": 50},
                   "tippen": {"art": "leuchten", "farbe": "#00ffe0", "bunt": True, "tempo": 25, "groesse": 40}},
}
NEUER_BAUKASTEN = VORLAGEN_BAUKASTEN[tr("Schwarze Welle")]

NEUER_CODE = '''"""Mein Effekt"""

GRUND = "rot"
WELLE = "schwarz"

def farbe(taste, zeit, druecke):
    ergebnis = GRUND
    for d in druecke:
        ring = d.alter * 14              # so weit ist die Welle schon gelaufen
        naehe = 1 - abs(taste.abstand(d) - ring) / 1.6
        ergebnis = mischen(ergebnis, WELLE, naehe)
    return ergebnis
'''

VORLAGEN_CODE = {
    tr("Feuer"): '''"""Flammen von unten, beim Tippen lodert es auf"""

hitze = {}

def bild(tasten, zeit, druecke):
    farben = {}
    for t in tasten:
        flackern = random.random() * 0.5 + 0.5 * sin(zeit * 3 + t.x * 1.7)
        ziel = (t.y / 6) * (0.65 + 0.35 * flackern)
        for d in druecke:
            if t.abstand(d) < 2.5:
                ziel += max(0, 1 - d.alter)
        # Langsam angleichen, sonst zappelt es
        hitze[t.code] = hitze.get(t.code, 0) * 0.75 + ziel * 0.25
        h = min(1, hitze[t.code])
        farben[t] = mischen((40, 0, 0), (255, 150, 0), h) if h > 0.25 else dunkler("rot", h)
    return farben
''',
    tr("Sternenhimmel"): '''"""Funkelnde Sterne, jeder Tastendruck setzt einen neuen"""

NACHT = (0, 0, 14)
sterne = {}

def bild(tasten, zeit, druecke):
    if random.random() < 0.15:
        sterne[random.choice(tasten).code] = (zeit, "weiß")
    for d in druecke:
        if d.alter < 0.1:
            sterne[d.taste.code] = (zeit, "cyan")
    farben = {}
    for t in tasten:
        beginn, farbe = sterne.get(t.code, (-99, "weiß"))
        alter = (zeit - beginn) / 2.5
        farben[t] = mischen(NACHT, farbe, sin(alter * pi)) if 0 <= alter < 1 else NACHT
    return farben
''',
    tr("Tippwärme"): '''"""Je öfter du eine Taste drückst, desto heißer wird sie"""

waerme = {}
gesehen = set()

def bild(tasten, zeit, druecke):
    for d in druecke:
        if d.beginn not in gesehen:
            gesehen.add(d.beginn)
            waerme[d.taste.code] = min(1, waerme.get(d.taste.code, 0) + 0.2)
    farben = {}
    for t in tasten:
        w = waerme[t.code] = waerme.get(t.code, 0) * 0.9985   # kühlt langsam ab
        farben[t] = regenbogen(0.66 * (1 - w), helligkeit=0.25 + 0.75 * w)
    return farben
''',
    "Matrix": '''"""Grüner Regen in den Spalten"""

def farbe(taste, zeit, druecke):
    spalte = int(taste.x * 1.3)
    tempo = 3 + (spalte * 7 % 5)
    kopf = (zeit * tempo + spalte * 3.7) % 12
    abstand = kopf - taste.y
    for d in druecke:
        if d.name == taste.name and d.alter < 0.6:
            return mischen("weiß", "grün", d.alter / 0.6)
    if 0 <= abstand < 0.8:
        return (190, 255, 190)
    if 0 <= abstand < 5:
        return dunkler("grün", 1 - abstand / 5)
    return (0, 12, 0)
''',
}


def code_uebersetzen(code):
    """Eingebauter Code in der Sprache der App. Laufen würde er auch unübersetzt."""
    if not ENGLISCH:
        return code
    from .sprache_en import KOMMENTARE, WOERTER
    for alt, neu in KOMMENTARE.items():
        code = code.replace(alt, neu)
    return re.sub(r"\b\w+\b", lambda t: WOERTER.get(t.group(), t.group()), code)


def _dateiname(name):
    return re.sub(r"[^\w äöüÄÖÜß()+-]", "", name).strip()[:60] or tr("Effekt")


class Sammlung:
    """Effekte als einzelne Dateien: .json aus dem Baukasten, .py mit eigenem Code."""

    def __init__(self, ordner=EFFEKTORDNER):
        self.ordner = ordner
        if not os.path.isdir(ordner):
            os.makedirs(ordner)
            for name, daten in VORLAGEN_BAUKASTEN.items():
                self.speichern(name, daten)
            for name, code in VORLAGEN_CODE.items():
                self.speichern(name, code_uebersetzen(code))

    def _pfad(self, name):
        for endung in (".json", ".py"):
            p = os.path.join(self.ordner, name + endung)
            if os.path.exists(p):
                return p
        return None

    def namen(self):
        return sorted({os.path.splitext(d)[0] for d in os.listdir(self.ordner) if d.endswith((".json", ".py")) and d[0] != "."},
                      key=str.lower)

    def laden(self, name):
        """Baukasten als dict, Code als str, sonst None."""
        pfad = self._pfad(name)
        if not pfad:
            return None
        try:
            with open(pfad, encoding="utf-8") as f:
                return json.load(f) if pfad.endswith(".json") else f.read()
        except (OSError, ValueError):
            return None

    def quelle(self, name):
        inhalt = self.laden(name)
        return code_aus_baukasten(name, inhalt) if isinstance(inhalt, dict) else inhalt

    def speichern(self, name, inhalt):
        endung = ".json" if isinstance(inhalt, dict) else ".py"
        pfad = os.path.join(self.ordner, name + endung)
        with open(pfad + ".neu", "w", encoding="utf-8") as f:
            f.write(json.dumps(inhalt, ensure_ascii=False, indent=1) if isinstance(inhalt, dict) else inhalt)
        os.replace(pfad + ".neu", pfad)
        anderer = os.path.join(self.ordner, name + (".py" if endung == ".json" else ".json"))
        if os.path.exists(anderer):
            os.remove(anderer)

    def frei(self, name):
        name = basis = _dateiname(name)
        n = 2
        while self._pfad(name):
            name, n = f"{basis} {n}", n + 1
        return name

    def umbenennen(self, alt, neu):
        neu, pfad = _dateiname(neu), self._pfad(alt)
        if not pfad or neu == alt or self._pfad(neu):
            return alt
        os.rename(pfad, os.path.join(self.ordner, neu + os.path.splitext(pfad)[1]))
        return neu

    def loeschen(self, name):
        pfad = self._pfad(name)
        if pfad:
            os.remove(pfad)


def code_aus_baukasten(name, d):
    """Übersetzt den Baukasten in lesbaren Code. Genau dieser Code läuft auch."""
    g, r = {**NEUER_BAUKASTEN["grund"], **d.get("grund", {})}, {**NEUER_BAUKASTEN["tippen"], **d.get("tippen", {})}
    takt = round(20 * 0.05 ** (g["tempo"] / 100), 2)
    kopf, grund = [], {
        "statisch": "    ergebnis = GRUND",
        "verlauf": "    ergebnis = mischen(GRUND, ZWEITE, taste.x / 22)",
        "atmen": "    ergebnis = dunkler(GRUND, 0.5 - 0.5 * cos(2 * pi * zeit / TAKT))",
        "farbwechsel": "    ergebnis = regenbogen(zeit / TAKT)",
        "regenbogen": "    ergebnis = regenbogen(zeit / TAKT - taste.x / 24)",
    }.get(g["art"], "    ergebnis = GRUND")
    if g["art"] in ("statisch", "verlauf", "atmen"):
        kopf.append(f'GRUND = "{g["farbe"]}"')
    if g["art"] == "verlauf":
        kopf.append(f'ZWEITE = "{g["farbe2"]}"')
    if g["art"] in ("atmen", "farbwechsel", "regenbogen"):
        kopf.append(f"TAKT = {takt}          # Sekunden pro Durchlauf")
    zeilen = ["def farbe(taste, zeit, druecke):", grund]
    if r["art"] != "keine":
        tempo, groesse = r["tempo"] / 100, r["groesse"] / 100
        if r["bunt"]:
            tippfarbe = "regenbogen(d.x / 24 + d.beginn / 7)"
        else:
            kopf.append(f'TIPPEN = "{r["farbe"]}"')
            tippfarbe = "TIPPEN"
        if r["art"] == "welle":
            kopf += [f"TEMPO = {round(5 + tempo * 25, 1)}         # Tasten pro Sekunde",
                     f"BREITE = {round(0.7 + groesse * 3.3, 2)}       # Breite des Rings in Tasten"]
            staerke = ["        ring = d.alter * TEMPO",
                       "        if ring > 27:            # schon über den Rand gelaufen",
                       "            continue",
                       "        staerke = 1.4 * (1 - abs(taste.abstand(d) - ring) / BREITE)"]
        else:
            kopf.append(f"DAUER = {round(2.6 - tempo * 2.35, 2)}        # Sekunden bis zum Verblassen")
            if r["art"] == "leuchten":
                bedingung = "taste.name == d.name"
            elif r["art"] == "kreuz":
                kopf.append(f"LAENGE = {round(2 + groesse * 20, 1)}       # Tasten in jede Richtung")
                bedingung = "min(abs(taste.x - d.x), abs(taste.y - d.y)) < 0.5 and taste.abstand(d) < LAENGE"
            else:
                kopf.append(f"UMKREIS = {round(1.2 + groesse * 6, 1)}      # Tasten rundherum")
                bedingung = "taste.abstand(d) < UMKREIS"
            weich = " * (1 - taste.abstand(d) / UMKREIS)" if r["art"] == "umkreis" else ""
            staerke = [f"        if not ({bedingung}):", "            continue",
                       "        alter = 0 if d.gehalten else d.alter",
                       f"        staerke = 1.3 * (1 - alter / DAUER){weich}"]
        zeilen += ["    for d in druecke:", *staerke, f"        ergebnis = mischen(ergebnis, {tippfarbe}, staerke)"]
    zeilen.append("    return ergebnis")
    return f'"""{name}"""\n\n' + "\n".join(kopf) + ("\n\n" if kopf else "") + "\n".join(zeilen) + "\n"


def _usb_ordner(pfad):
    """Vom hidraw-Knoten hoch zum USB- oder Bluetooth-Gerät, an dem auch die Tasten hängen."""
    ordner = os.path.realpath(f"/sys/class/hidraw/{os.path.basename(pfad)}/device")
    oben = ordner
    while len(ordner) > 5:
        if os.path.exists(f"{ordner}/idVendor"):
            return ordner
        ordner = os.path.dirname(ordner)
    return oben


def eingabeknoten(tastatur):
    """Eingabeknoten dieser Tastatur. Aus /sys gelesen, denn alle Geräte zu öffnen dauert über eine Sekunde."""
    if tastatur is None:
        return []
    wurzel = _usb_ordner(tastatur.hid.endpunkt.pfad) + "/"
    return [f"/dev/input/{os.path.basename(o)}" for o in glob.glob("/sys/class/input/event*")
            if os.path.realpath(o).startswith(wurzel)]


class Rohr:
    """Liest die Ausgabe eines Prozesses mit einer Frist. Unter Windows kann select das nicht, deshalb liest ein Thread vor."""

    def __init__(self, strom):
        self._strom, self._daten, self._ende = strom, bytearray(), False
        self.bereit = False  # Ob sich der Prozess schon gemeldet hat
        self._bedingung = threading.Condition()
        threading.Thread(target=self._fuellen, name="rohr", daemon=True).start()

    def _fuellen(self):
        while not self._ende:
            try:
                stueck = os.read(self._strom.fileno(), 65536)
            except (OSError, ValueError):
                stueck = b""
            with self._bedingung:
                self._daten += stueck
                self._ende = not stueck
                self._bedingung.notify_all()

    def lesen(self, anzahl, frist):
        with self._bedingung:
            while len(self._daten) < anzahl:
                rest = frist - time.monotonic()
                if self._ende:
                    raise EOFError
                if rest <= 0:
                    raise TimeoutError
                self._bedingung.wait(rest)
            teil = bytes(self._daten[:anzahl])
            del self._daten[:anzahl]
        return teil


class Laeufer:
    """Startet den Effektprozess, reicht Tastendrücke weiter und schickt die Bilder ans Gerät."""

    BILDER = 30          # je Sekunde, höchstens
    RUHIG = 5            # je Sekunde, wenn sich nichts bewegt
    GEDULD = 2.0         # Sekunden, die ein Bild dauern darf
    STARTFRIST = 20.0    # So lange darf der Prozess zum Starten brauchen, ein Virenscanner kann ihn aufhalten.

    def __init__(self, bei_bild=None, bei_fehler=None):
        self.bei_bild, self.bei_fehler = bei_bild, bei_fehler
        self.name, self.quelle, self.tastatur = None, None, None
        self.bild, self.fehler, self.ausgabe = {}, None, ""
        self._gesendet, self._prozess, self._thread, self._ende = {}, None, None, threading.Event()
        self._schreiben, self._wecker, self._pause = threading.Lock(), threading.Event(), False
        self.bildrate = 0.0
        self.tippen_gesperrt = False  # Die Tastatur ist da, ihre Tastendrücke darf die App aber nicht lesen

    @property
    def laeuft(self):
        return self._thread is not None and self._thread.is_alive()

    def start(self, name, quelle, tastatur):
        """Startet oder tauscht den Code im laufenden Prozess, damit es nicht flackert."""
        if self.laeuft and self.tastatur is tastatur and self._prozess.poll() is None:
            gleich, self._pause = quelle == self.quelle, False
            self.name, self.quelle = name, quelle
            self.neu_senden()
            if not gleich or self.fehler:
                self.fehler = None
                self._code_schicken()
            return
        self.stopp()
        self.name, self.quelle, self.tastatur, self.fehler, self.ausgabe = name, quelle, tastatur, None, ""
        self._gesendet, self._pause = {}, False
        self._ende = threading.Event()
        umgebung = {**os.environ, "PYTHONPATH": os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "PYTHONIOENCODING": "utf-8"}
        self._prozess = subprocess.Popen(hilfsprozess("effektprozess"), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                         stderr=subprocess.PIPE, env=umgebung, bufsize=0, **OHNE_FENSTER)
        self._prozess.rohr = Rohr(self._prozess.stdout)
        self._code_schicken()
        threading.Thread(target=self._mitlesen, args=(self._prozess,), daemon=True).start()
        threading.Thread(target=self._tippen, args=(self._ende,), name="tippen", daemon=True).start()
        self._thread = threading.Thread(target=self._lauf, args=(self._prozess, self._ende), name="effekt", daemon=True)
        self._thread.start()

    def stopp(self):
        self._ende.set()
        self._wecker.set()
        p, self._prozess = self._prozess, None
        if p:
            p.kill()
            p.wait()
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(1)
        self._thread, self.name, self.quelle, self.bild = None, None, None, {}

    def pause(self, an):
        self._pause = an
        if not an:
            self.neu_senden()

    def neu_senden(self):
        """Nach dem Aufwachen oder einer neuen Übernahme weiß die Tastatur nichts mehr."""
        self._gesendet = {}
        self._wecker.set()

    def druck(self, code, unten):
        self._schicken(b"%s %d\n" % (b"d" if unten else b"u", code))
        self._wecker.set()

    # Prozess ----------------------------------------------------------------------------

    def _schicken(self, daten):
        p = self._prozess
        if p:
            with self._schreiben:
                try:
                    p.stdin.write(daten)
                except (OSError, ValueError):
                    pass

    def _code_schicken(self):
        roh = self.quelle.encode()
        self._schicken(b"c %d\n" % len(roh) + roh)

    def _mitlesen(self, p):
        for zeile in p.stderr:
            self.ausgabe = (self.ausgabe + zeile.decode("utf-8", "replace"))[-4000:]

    def _holen(self, p):
        """Nächstes Bild oder None, wenn stattdessen ein Fehler kam."""
        if not p.rohr.bereit:
            p.rohr.lesen(1, time.monotonic() + self.STARTFRIST)  # Ein R, sobald der Prozess läuft
            p.rohr.bereit = True
        self._schicken(b"b\n")
        frist = time.monotonic() + self.GEDULD
        while True:
            art = p.rohr.lesen(1, frist)
            if art == b"E":
                laenge = struct.unpack(">I", p.rohr.lesen(4, frist))[0]
                f = json.loads(p.rohr.lesen(laenge, frist))
                self._melden(f["text"], f["zeile"])
                continue  # Nach einem Fehler beim Laden kommt trotzdem noch ein Bild.
            anzahl = struct.unpack(">H", p.rohr.lesen(2, frist))[0]
            roh = p.rohr.lesen(4 * anzahl, frist)
            return {roh[i]: (roh[i + 1], roh[i + 2], roh[i + 3]) for i in range(0, len(roh), 4)}

    def _melden(self, text, zeile=None):
        self.fehler = (text, zeile)
        log.info("Effekt %s: %s (Zeile %s)", self.name, text, zeile)
        if self.bei_fehler:
            self.bei_fehler(text, zeile or 0)

    def _lauf(self, p, ende):
        gleich, fertig = 0, time.monotonic()
        while not ende.is_set():
            beginn = time.monotonic()
            if not self._pause:
                try:
                    bild = self._holen(p)
                except TimeoutError:
                    if not ende.is_set():
                        self._melden(tr("Der Code braucht länger als {:g} Sekunden für ein Bild. Steckt darin eine Endlosschleife?").format(self.GEDULD))
                        p.kill()
                    return
                except (EOFError, OSError, ValueError):
                    if not ende.is_set():
                        self._melden(tr("Der Effekt wurde unerwartet beendet."))
                    return
                if bild:
                    gleich = gleich + 1 if bild == self.bild else 0
                    self.bild = bild
                    if gleich < 2 and self.bei_bild:
                        self.bei_bild()
                    try:
                        self._senden(bild)
                    except HidppFehler as f:
                        log.info("Effekt: %s", f)
                        self._gesendet = {}
                        ende.wait(0.5)
            jetzt = time.monotonic()
            self.bildrate = self.bildrate * 0.9 + 0.1 / max(0.001, jetzt - fertig)
            fertig = jetzt
            takt = 1 / (self.RUHIG if self._pause or gleich > self.BILDER else self.BILDER)
            self._wecker.wait(max(0.0, takt - (jetzt - beginn)))
            if self._wecker.is_set():
                self._wecker.clear()
                gleich = 0

    def _senden(self, bild):
        g = self.tastatur
        if g is None:
            return
        for bits in (8, 5, 4, 3):
            ziel = bild if bits == 8 else vergroebern(bild, bits)
            neu = {c: f for c, f in ziel.items() if self._gesendet.get(c) != f}
            fertig = g.bild_befehle(neu)
            if len(fertig) <= g.berichte_je_bild:
                break
        if not fertig:
            return
        g.bild_senden(fertig)
        self._gesendet = {**self._gesendet, **neu}

    # Tastendrücke -------------------------------------------------------------------------

    def _getippt(self, taste, unten):
        code = EVDEV_ZU_LICHT.get(taste)
        if code:
            self.druck(code, unten)

    def _tippen(self, ende):
        """Liest mit, welche Taste gedrückt wird. Nichts davon wird gespeichert."""
        if WINDOWS:
            from .windows.tippen import mitlesen
            if self.tastatur is not None:
                mitlesen(self.tastatur.hid.endpunkt.pid, self._getippt, ende)
            return
        import select

        import evdev
        offen = {}
        while not ende.is_set():
            if not offen:
                verboten = False
                for pfad in eingabeknoten(self.tastatur):
                    try:
                        d = evdev.InputDevice(pfad)
                        offen[d.fd] = d
                    except PermissionError:
                        verboten = True
                    except OSError:
                        continue
                self.tippen_gesperrt = verboten and not offen
                if not offen:
                    ende.wait(2)
                    continue
            try:
                bereit = select.select(list(offen), [], [], 0.5)[0]
                for fd in bereit:
                    for e in offen[fd].read():
                        if e.type == 1 and e.value in (0, 1):
                            self._getippt(e.code, bool(e.value))
            except OSError:
                for d in offen.values():
                    d.close()
                offen = {}
        for d in offen.values():
            d.close()

