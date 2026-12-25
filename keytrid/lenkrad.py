"""Logitech-Lenkräder. Sie sprechen kein HID++, der Kernel stellt ihre Regler unter /sys bereit.

Der Lenkwinkel (range) geht mit dem Treiber aus dem Kernel. Kraft, Zentrierung und
gemeinsame Pedale kommen dazu, wenn das Rad oder der Treiber sie anbietet.
"""
import glob
import os
import threading
import time

from .hidpp import HidppFehler, NichtErreichbar
from .schaltung import Knopfkarte, Schaltlogik
from .motor import Kraftgeber, Motor
from .sprache import tr
from .system import WINDOWS

# USB-Kennung: (Name, größter Lenkwinkel, Achsen für Gas, Bremse, Kupplung)
# _A am G25 nachgemessen, die übrigen nach der Tabelle von Oversteer.
_A, _B, _PRO = ("ABS_Z", "ABS_RZ", "ABS_Y"), ("ABS_Y", "ABS_Z", "ABS_RZ"), ("ABS_RX", "ABS_RY", "ABS_RZ")
MODELLE = {
    0xC24F: ("G29", 900, _A), 0xC262: ("G920", 900, _B), 0xC266: ("G923 (PlayStation)", 900, _A),
    0xC267: ("G923 (PlayStation)", 900, _A), 0xC26E: ("G923 (Xbox)", 900, _B), 0xC268: ("PRO Racing Wheel", 1080, _PRO),
    0xC272: ("PRO Racing Wheel (Xbox)", 1080, _PRO), 0xC29B: ("G27", 900, _A), 0xC299: ("G25", 900, _A),
    0xC29A: ("Driving Force GT", 900, _B), 0xC298: ("Driving Force Pro", 900, _B), 0xC294: ("Driving Force", 200, _B),
    0xC295: ("MOMO Force", 270, _B), 0xCA03: ("MOMO Racing", 240, _B), 0xC29C: ("Speed Force Wireless", 180, _B),
}
STEIGEND = {0xC268, 0xC272}  # Hier wächst der Wert beim Treten, bei allen anderen fällt er.
ACHSE_X = 0  # Code der Lenkachse
KREUZ = {"kreuz_oben": "ABS_HAT0Y-1", "kreuz_unten": "ABS_HAT0Y+1", "kreuz_links": "ABS_HAT0X-1", "kreuz_rechts": "ABS_HAT0X+1"}
ROLLENNAME = {
    "wippe_links": tr("Schaltwippe links"), "wippe_rechts": tr("Schaltwippe rechts"), "rad_links": tr("Linker Lenkradknopf"),
    "rad_rechts": tr("Rechter Lenkradknopf"), "schwarz_oben": tr("Schwarz oben"), "schwarz_rechts": tr("Schwarz rechts"),
    "schwarz_unten": tr("Schwarz unten"), "schwarz_links": tr("Schwarz links"), "rot_1": tr("Rot 1 (links)"), "rot_2": tr("Rot 2"), "rot_3": tr("Rot 3"),
    "rot_4": tr("Rot 4 (rechts)"), "kreuz_oben": tr("Steuerkreuz oben"), "kreuz_rechts": tr("Steuerkreuz rechts"), "kreuz_unten": tr("Steuerkreuz unten"),
    "kreuz_links": tr("Steuerkreuz links"), **{f"gang_{g}": tr("{}. Gang").format(g) for g in range(1, 7)}, "gang_r": tr("Rückwärtsgang"),
    "hebel_vor": tr("Automatik: Hebel vor"), "hebel_zurueck": tr("Automatik: Hebel zurück"),
}
# So melden sich G25, G27, G29 und andere nach dem Einstecken, bis der Treiber sie umschaltet.
VERKLEIDET = 0xC294
MIT_SCHALTUNG = {0xC299}  # Hier ist bekannt, was in den Rohdaten steht.
# Welcher Knopf wo sitzt, am G25 nachgemessen. Bei anderen Rädern heißen sie „Knopf 1“, „Knopf 2“ ...
ROLLEN = {0xC299: {
    "wippe_links": "293", "wippe_rechts": "292", "rad_links": "295", "rad_rechts": "294",
    "schwarz_oben": "291", "schwarz_rechts": "290", "schwarz_unten": "288", "schwarz_links": "289",
    "rot_1": "299", "rot_2": "296", "rot_3": "297", "rot_4": "298", **KREUZ,
    "gang_1": "300", "gang_2": "301", "gang_3": "302", "gang_4": "303", "gang_5": "704", "gang_6": "705", "gang_r": "706",
    "hebel_vor": "hebel_vor", "hebel_zurueck": "hebel_zurueck",
}}
# Diese drei gibt es nur mit dem erweiterten Treiber new-lg4ff, sie gelten von 0 bis 100.
STUFEN = {"feder": "spring_level", "daempfung": "damper_level", "reibung": "friction_level"}
DATEIEN = ("range", "gain", "autocenter", "combine_pedals", *STUFEN.values())
NEUER_TREIBER = "https://github.com/berarma/new-lg4ff"
OHNE_NEUEN = {0xC262, 0xC26E, 0xC268, 0xC272}  # Diese Räder sprechen HID++, new-lg4ff kennt sie nicht.
MIT_REIBUNG = {0xC298, 0xC299, 0xC29A, 0xC29B}  # Reibung bietet new-lg4ff nur für diese an.


def finden(wurzel="/sys/class/input"):
    """Alle Lenkräder als (Kennung, Ordner des HID-Geräts, Eingabeknoten)."""
    if WINDOWS:
        from .windows import rad
        return rad.finden()
    treffer = {}
    for ordner in sorted(glob.glob(f"{wurzel}/event*")):
        if "/devices/virtual/" in os.path.realpath(ordner):
            continue  # Von einem Programm nachgemacht, zum Beispiel von Steam, und kein echtes Lenkrad
        try:
            with open(f"{ordner}/device/id/vendor") as f, open(f"{ordner}/device/id/product") as g:
                vid, pid = int(f.read(), 16), int(g.read(), 16)
        except (OSError, ValueError):
            continue
        if vid == 0x046D and pid in MODELLE and pid not in treffer:
            treffer[pid] = (os.path.realpath(f"{ordner}/device/device"), f"/dev/input/{os.path.basename(ordner)}")
    return [(pid, *t) for pid, t in treffer.items()]


def erstellen(pid, ordner, knoten):
    if WINDOWS:
        from .windows.rad import Lenkrad as Klasse
    else:
        Klasse = Lenkrad
    return Klasse(pid, ordner, knoten)


class Lenkrad:
    """Gleiche Schnittstelle wie die HID++-Geräte, damit der Rest der App keinen Unterschied kennt."""
    art = "lenkrad"
    hid, zonen, speicher_lesbar = None, {}, False

    def __init__(self, pid, ordner, knoten):
        self.pid, self.name = pid, f"Logitech {MODELLE[pid][0]}"
        self.kurz, self.groesster, self.pedale = MODELLE[pid]
        self.steigend, self.rollen = pid in STEIGEND, ROLLEN.get(pid, {})
        self.knopfnamen = {}  # Kennung -> Name, in der Reihenfolge der Liste
        self.nummern = {}     # Kennung -> Nummer, wie Spiele sie anzeigen (die erste ist 1)
        self.schluessel, self.ordner, self.knoten = f"lenkrad-{pid:04x}", ordner, knoten
        self.kann, self.zustand = {"live"}, {}
        self.bei_achse, self.schaltung, self.motor = None, None, None
        self._grenzen, self._als = {}, {}
        self._hat_schaltung = pid in MIT_SCHALTUNG
        self._ende = threading.Event()
        self._eingabe = None

    # /sys ------------------------------------------------------------------------

    def _pfad(self, name):
        p = os.path.join(self.ordner, name)
        return p if os.path.exists(p) else None

    def _lesen(self, name):
        p = self._pfad(name)
        try:
            with open(p) as f:
                return int(f.read().split()[0])
        except (OSError, ValueError, IndexError, TypeError):
            return None

    def _schreiben(self, name, wert):
        try:
            with open(self._pfad(name), "w") as f:
                f.write(str(int(wert)))
        except PermissionError as fehler:
            raise HidppFehler(-2, tr("Für diese Einstellung fehlt noch der Zugriff")) from fehler
        except OSError as fehler:
            raise NichtErreichbar(str(fehler)) from fehler

    def treiber_im_system(self):
        """Name des Treibers und seines Moduls, wie Linux sie nennt. Leer, wenn es keinen gibt."""
        pfade = (os.path.join(self.ordner, "driver"), os.path.join(self.ordner, "driver", "module"))
        return tuple(os.path.basename(os.path.realpath(p)) if os.path.exists(p) else "" for p in pfade)

    def treiber(self):
        """Welcher Treiber das Rad bedient: „neu“ ist new-lg4ff, „kern“ der einfache aus dem Kernel."""
        name, modul = self.treiber_im_system()
        # new-lg4ff meldet sich als hid_logitech_new. Seine Regler verraten ihn auch unter anderem Namen.
        if modul == "hid_logitech_new" or any(self._pfad(datei) for datei in STUFEN.values()):
            return {"stand": "neu", "name": "new-lg4ff"}
        if name == "logitech":
            return {"stand": "kern", "name": "hid-logitech"}
        if name == "logitech-hidpp-device":
            return {"stand": "hidpp", "name": "hid-logitech-hidpp"}
        return {"stand": "fremd" if name else "", "name": name}

    # Einrichten ----------------------------------------------------------------------

    def erreichbar(self):
        if not os.path.exists(self.ordner):
            raise NichtErreichbar(tr("Lenkrad nicht verbunden"))
        return True

    def einrichten(self):
        import evdev
        try:
            self._eingabe = evdev.InputDevice(self.knoten)
            kraft = self._eingabe.capabilities().get(evdev.ecodes.EV_FF, [])
        except OSError:
            kraft = []
        self.kann = {"live"}
        self._knoepfe_benennen()
        if self._pfad("range"):
            self.kann.add("winkel")
        if self._pfad("gain") or evdev.ecodes.FF_GAIN in kraft:
            self.kann.add("kraft")
        if self._pfad("autocenter") or evdev.ecodes.FF_AUTOCENTER in kraft:
            self.kann.add("zentrierung")
        if self._pfad("combine_pedals"):
            self.kann.add("pedale")
        self.kann |= {name for name, datei in STUFEN.items() if self._pfad(datei)}
        if self._eingabe and os.access(self.knoten, os.W_OK):
            if evdev.ecodes.ABS_X in {code for code, _info in self._eingabe.capabilities().get(evdev.ecodes.EV_ABS, [])}:
                self.kann.add("mitte")
                if evdev.ecodes.FF_CONSTANT in kraft:
                    self.kann.add("motor")
                    self.motor = Motor(self, lambda: self.bei_achse and self.bei_achse(self, "motor", None))
        self._roh = self._rohdaten_oeffnen() if self._hat_schaltung and self._eingabe else None
        if self._roh is not None:
            self.kann |= {"schaltung", "schalthilfe"}
        else:
            for name in ("hebel_vor", "hebel_zurueck"):
                self.knopfnamen.pop(name, None)
        self.zustand = {"groesster": self.groesster, "effekte": {}, "achsen": {}}
        self.lesen()
        if self._eingabe:
            threading.Thread(target=self._mithoeren, name="lenkrad", daemon=True).start()
        if self._roh is not None:
            threading.Thread(target=self._rohdaten, name="schaltung", daemon=True).start()

    def steckbrief(self):
        return {"art": self.art, "name": self.name, "kurz": self.kurz, "kann": sorted(self.kann), "groesster": self.groesster,
                "knopfnamen": self.knopfnamen, "rollen": self.rollen, "nummern": self.nummern,
                "treiber": {**self.treiber(), "neuer": self.pid not in OHNE_NEUEN, "reibung": self.pid in MIT_REIBUNG}}

    def _knoepfe_benennen(self):
        from evdev import ecodes as e
        kann = self._eingabe.capabilities() if self._eingabe else {}
        achsen = {code for code, _info in kann.get(e.EV_ABS, [])}
        self._namen_setzen(sorted(kann.get(e.EV_KEY, [])), [k for k in KREUZ.values() if e.ecodes[k[:9]] in achsen])

    def _namen_setzen(self, codes, kreuz):
        """Gibt allen Knöpfen und Richtungen des Steuerkreuzes einen Namen und die Nummer, die Spiele anzeigen."""
        kennungen = [str(c) for c in codes]
        self.nummern = {k: i + 1 for i, k in enumerate(kennungen)}
        kennungen += kreuz
        if self._hat_schaltung and kennungen:
            kennungen += ["hebel_vor", "hebel_zurueck"]
            self.nummern |= {"hebel_vor": self.nummern["300"], "hebel_zurueck": self.nummern["301"]}
        bekannt = {kennung: ROLLENNAME[rolle] for rolle, kennung in {**KREUZ, **self.rollen}.items() if kennung in kennungen}
        rest = {k: tr("Knopf {}").format(i + 1) for i, k in enumerate(kennungen) if k not in bekannt}
        self.knopfnamen = {**{k: n for k, n in bekannt.items() if k in self.rollen.values()}, **rest,
                           **{k: n for k, n in bekannt.items() if k not in self.rollen.values()}}

    def lesen(self):
        z = self.zustand
        z["winkel"] = self._lesen("range") or z.get("winkel") or self.groesster
        for name, datei, vorgabe in (("kraft", "gain", 100), ("zentrierung", "autocenter", 0)):
            if self.motor and self.motor.laeuft and name in z:
                continue  # Solange die App selbst dreht, stehen hier andere Werte.
            roh = self._lesen(datei)
            z[name] = round(roh * 100 / 65535) if roh is not None else z.get(name, vorgabe)
        z["pedale"] = self._lesen("combine_pedals") or 0
        if "mitte" in self.kann:
            info = self._eingabe.absinfo(ACHSE_X)
            z["versatz"] = info.min / ((info.max - info.min) or 1) * z["winkel"]  # Ohne Verschiebung fängt die Achse bei 0 an.
        for name in STUFEN.keys() & self.kann:
            z[name] = self._lesen(STUFEN[name]) or 0
        z["zugriff"] = all(os.access(p, os.W_OK) for p in map(self._pfad, DATEIEN) if p)
        z["akku"], z["software"] = None, False

    def akku(self):
        self.erreichbar()

    # Einstellen ------------------------------------------------------------------------

    def winkel(self, grad):
        self._schreiben("range", max(40, min(self.groesster, grad)))
        self.zustand["winkel"] = grad
        if self.zustand.get("versatz"):
            self._versetzen(self.zustand["versatz"])  # Die Achse zählt jetzt in anderen Schritten.

    # Mitte ---------------------------------------------------------------------------------

    def stellung(self):
        """Wie weit das Rad gerade gedreht ist, in Grad von der Mitte."""
        return self.zustand["achsen"].get("lenkung", 0) * self.zustand["winkel"] / 2

    def mitte_setzen(self):
        """Erklärt die jetzige Stellung zur Mitte. Der Kernel sagt das auch jedem Spiel, das danach startet."""
        neu = self.zustand.get("versatz", 0) + self.stellung()
        if abs(neu) > min(150, self.zustand["winkel"] / 3):
            raise HidppFehler(-2, tr("Das Rad steht zu weit von der Mitte weg. Halt es gerade und versuch es noch einmal."))
        self._versetzen(neu)

    def mitte_zurueck(self):
        self._versetzen(0)

    def _versetzen(self, grad):
        info = self._eingabe.absinfo(ACHSE_X)
        breite = info.max - info.min
        unten = round(grad / self.zustand["winkel"] * breite)
        try:
            self._eingabe.set_absinfo(ACHSE_X, min=unten, max=unten + breite)
        except OSError as fehler:
            raise HidppFehler(-2, tr("Das Rad nimmt den Wert nicht an")) from fehler
        self.zustand["versatz"] = grad if unten else 0
        self._grenzen[ACHSE_X] = unten, unten + breite
        self._achse("lenkung", self._eingabe.absinfo(ACHSE_X).value, self._grenzen[ACHSE_X])

    # Motor -----------------------------------------------------------------------------------

    def kraftgeber(self):
        return Kraftgeber(self.knoten)

    def motor_freigeben(self):
        """Volle Kraft und keine Rückstellung, solange die App selbst dreht. Gibt zurück, was vorher galt."""
        vorher = {n: self._lesen(n) for n in ("gain", "autocenter") if self._pfad(n)}
        for name, wert in (("gain", 65535), ("autocenter", 0)):
            if name in vorher and vorher[name] != wert:
                self._schreiben(name, wert)
        return vorher

    def motor_zurueckstellen(self, vorher):
        for name, wert in vorher.items():
            if wert is not None:
                try:
                    self._schreiben(name, wert)
                except HidppFehler:
                    pass  # Rad ist schon weg

    def _staerke(self, name, datei, ereignis, prozent):
        wert = round(max(0, min(100, prozent)) * 65535 / 100)
        if self._pfad(datei):
            self._schreiben(datei, wert)
        elif self._eingabe:
            from evdev import ecodes
            try:
                self._eingabe.write(ecodes.EV_FF, ecodes.ecodes[ereignis], wert)
            except OSError as fehler:
                raise HidppFehler(-2, tr("Das Rad nimmt den Wert nicht an")) from fehler
        self.zustand[name] = prozent

    def kraft(self, prozent):
        self._staerke("kraft", "gain", "FF_GAIN", prozent)

    def zentrierung(self, prozent):
        self._staerke("zentrierung", "autocenter", "FF_AUTOCENTER", prozent)

    def stufe(self, name, prozent):
        self._schreiben(STUFEN[name], max(0, min(100, prozent)))
        self.zustand[name] = prozent

    def pedale_zusammen(self, an):
        self._schreiben("combine_pedals", 1 if an else 0)
        self.zustand["pedale"] = int(an)

    def anwenden(self, werte):
        for name in ("winkel", "kraft", "zentrierung"):
            if name in werte and name in self.kann:
                getattr(self, name)(werte[name])
        for name in STUFEN.keys() & self.kann & werte.keys():
            self.stufe(name, werte[name])
        if "schalthilfe" in self.kann:
            self.rueckwaertshilfe(werte.get("rueckwaertshilfe", True))
            self.automatik(werte.get("automatik", "gaenge"))
        if "pedale" in werte and "pedale" in self.kann:
            self.pedale_zusammen(werte["pedale"])

    def stimmt_noch(self, werte):
        # Spiele und Steam stellen den Lenkwinkel selbst um, das soll so bleiben.
        return True

    def loslassen(self, _werte):
        self.schliessen()
        for _ in range(20):
            if self.schaltung is None:
                break
            time.sleep(0.05)

    def licht_setzen(self, _licht):
        pass

    def modus_wechseln(self, _an):
        pass

    def schliessen(self):
        if self.motor:
            self.motor.stopp()
        self._ende.set()

    # Live-Anzeige ---------------------------------------------------------------------------

    def _kennung(self, code, unten):
        """Unter welcher Kennung ein Knopf gedrückt wurde, so heißt er auch beim Loslassen."""
        if not unten:
            return self._als.pop(code, str(code))
        hebel = {300: "hebel_vor", 301: "hebel_zurueck"}.get(code) if self.schaltung and self.schaltung.auto else None
        self._als[code] = hebel or str(code)
        return self._als[code]

    def _knopf(self, kennung, unten):
        gedrueckt = self.zustand["gedrueckt"]
        (gedrueckt.add if unten else gedrueckt.discard)(kennung)
        if self.bei_achse:
            self.bei_achse(self, f"knopf:{kennung}", unten)

    def _mithoeren(self):
        import select

        from evdev import ecodes as e
        d = self._eingabe
        grenzen = self._grenzen
        grenzen.update({code: (info.min, info.max) for code, info in d.capabilities().get(e.EV_ABS, [])})
        rolle = {e.ecodes["ABS_X"]: "lenkung", **{e.ecodes[a]: n for a, n in zip(self.pedale, ("gas", "bremse", "kupplung"))}}
        kreuz = {e.ABS_HAT0X: "ABS_HAT0X", e.ABS_HAT0Y: "ABS_HAT0Y"}
        # Ein eingelegter Gang zählt schon vor dem ersten Ereignis, löst aber keine Aktion aus.
        gedrueckt = self.zustand["gedrueckt"] = {str(c) for c in d.active_keys()}

        try:
            for code, name in rolle.items():
                if code in grenzen:
                    self._achse(name, d.absinfo(code).value, grenzen[code])
            while not self._ende.is_set():
                if not select.select([d.fd], [], [], 0.5)[0]:
                    continue
                for ev in d.read():
                    if ev.type == e.EV_ABS and ev.code in rolle:
                        self._achse(rolle[ev.code], ev.value, grenzen[ev.code])
                    elif ev.type == e.EV_ABS and ev.code in kreuz:
                        name = kreuz[ev.code]
                        for alt in [k for k in gedrueckt if k.startswith(name)]:
                            self._knopf(alt, False)
                        if ev.value:
                            self._knopf(f"{name}{ev.value:+d}", True)
                    elif ev.type == e.EV_KEY and ev.value in (0, 1):
                        self._knopf(self._kennung(ev.code, ev.value), bool(ev.value))
        except OSError:
            pass
        finally:
            for _ in range(20):
                if self.schaltung is None:
                    break
                time.sleep(0.05)  # Die Schaltung stellt noch ihre Knöpfe zurück.
            d.close()

    # Schaltung ----------------------------------------------------------------------------------

    def _rohdaten_oeffnen(self):
        for knoten in glob.glob(f"{self.ordner}/hidraw/hidraw*"):
            try:
                return os.open(f"/dev/{os.path.basename(knoten)}", os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
            except OSError:
                continue
        return None

    def _rohdaten(self):
        import select
        karte, zuletzt, lage = Knopfkarte(self._eingabe.fd), 0.0, None
        logik = Schaltlogik(karte.setzen)
        try:
            logik.zuruecksetzen()  # Falls die App beim letzten Mal abgestürzt ist
            logik.hilfe, logik.automatik = self._hilfe, self._automatik
            self.schaltung = logik
            r = None
            while not self._ende.is_set():
                # Ein stilles Rad meldet nichts. Dann gilt die letzte Lage weiter, damit Fristen trotzdem ablaufen.
                if select.select([self._roh], [], [], 0.1)[0]:
                    neuer = os.read(self._roh, 64)
                    r = neuer if len(neuer) >= 11 else r
                if r is None:
                    continue
                jetzt = time.monotonic()
                neu, hier = logik.bericht(r, jetzt), (round(logik.quer * 40), round(logik.laengs * 40))
                if neu or hier != lage and jetzt - zuletzt > 0.033:
                    self.zustand["schaltung"], lage, zuletzt = logik.zustand(), hier, jetzt
                    if self.bei_achse:
                        self.bei_achse(self, "schaltung", None)
        except OSError:
            pass
        finally:
            try:
                logik.zuruecksetzen()
            except (OSError, ValueError):
                pass
            self.schaltung = None
            os.close(self._roh)

    _hilfe, _automatik = True, "gaenge"

    def rueckwaertshilfe(self, an):
        self._hilfe = bool(an)
        if self.schaltung:
            self.schaltung.hilfe = self._hilfe

    def automatik(self, art):
        self._automatik = art
        if self.schaltung:
            self.schaltung.automatik = art

    def _achse(self, name, wert, grenzen):
        lo, hi = grenzen
        anteil = (wert - lo) / ((hi - lo) or 1)
        # Lenkung von -1 bis 1, Pedale von 0 (los) bis 1 (durchgetreten).
        self.zustand["achsen"][name] = 2 * anteil - 1 if name == "lenkung" else anteil if self.steigend else 1 - anteil
        if self.bei_achse:
            self.bei_achse(self, name, None)
