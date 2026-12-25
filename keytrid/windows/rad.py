"""Lenkräder unter Windows. Die App spricht direkt mit ihnen, weil es hier keinen Treiber gibt, der ihre Regler anbietet.

Force Feedback in Spielen kommt weiter von Logitechs Treiber. Fehlt er, schaltet die App das Rad wenigstens in seinen
vollen Modus. Sonst bleiben G25, G27 und andere ein Driving Force mit 200 Grad.
"""
import logging
import struct
import subprocess
import sys
import threading
import time

from .. import lenkrad as basis
from ..hidpp import SEHR_LANG, Endpunkt, Hidpp, HidppFehler, NichtErreichbar
from ..motor import HALTBAR, Motor
from ..name import KENNUNG
from ..schaltung import Schaltlogik
from ..sprache import tr
from ..system import OHNE_FENSTER, hilfsprozess
from . import hid, radbefehle as b

if sys.platform == "win32":
    import winreg

log = logging.getLogger(KENNUNG)
USAGE = {"ABS_X": 0x30, "ABS_Y": 0x31, "ABS_Z": 0x32, "ABS_RX": 0x33, "ABS_RY": 0x34, "ABS_RZ": 0x35}
_versuche = {}  # Pfad -> wie oft schon umgeschaltet


def finden():
    """Alle Lenkräder als (Kennung, Pfad, Pfad)."""
    treffer, alle = {}, hid.teile()
    for pfad in _versuche.keys() - {t.pfad for t in alle}:
        del _versuche[pfad]
    for t in alle:
        if t.pid in basis.MODELLE and t.seite == 1 and t.art in (4, 5, 8):  # Joystick, Gamepad, Mehrachsgerät
            treffer.setdefault(t.pid, t.pfad)
    return [(pid, pfad, pfad) for pid, pfad in treffer.items()]


def umschalten(pid, pfad, _knoten):
    """Schaltet ein verkleidetes Rad in seinen richtigen Modus. Wahr, wenn es sich gleich neu anmeldet."""
    t = hid.teil(pfad)
    befehle = b.umschaltbefehle(t.version) if t and pid == basis.VERKLEIDET else ()
    if not befehle or _versuche.get(pfad, 0) >= 2:
        return False
    _versuche[pfad] = _versuche.get(pfad, 0) + 1
    try:
        leitung = hid.Leitung(pfad, [t])
        try:
            for befehl in befehle:
                leitung.schreiben(b"\0" + befehl)
        finally:
            leitung.schliessen()
    except OSError as f:
        log.info("Lenkrad umschalten: %s", f)  # Ist es schon weg, hat es geklappt.
    return True


def hat_kraft_treiber(pid):
    """Ob ein Treiber für Force Feedback in Spielen eingerichtet ist. DirectInput sucht ihn an dieser Stelle."""
    pfad = rf"System\CurrentControlSet\Control\MediaProperties\PrivateProperties\Joystick\OEM\VID_046D&PID_{pid:04X}\OEMForceFeedback"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, pfad) as k:
            return bool(winreg.QueryValueEx(k, "CLSID")[0])
    except OSError:
        return False


# Antriebe ---------------------------------------------------------------------------------


class Klassisch:
    """Befehle aus sieben Bytes, für alle Räder bis zum G29."""

    def __init__(self, leitung, t):
        self.leitung, self.pid, self.version, self.pfad = leitung, t.pid, t.version, t.pfad
        self.kann = {"zentrierung", "motor"} | ({"winkel"} if b.winkel(t.pid, 900) else set())

    def senden(self, *befehle):
        for befehl in befehle:
            self.leitung.schreiben(b"\0" + befehl)  # Diese Räder nummerieren ihre Berichte nicht.

    def lesen(self):
        return {}

    def winkel(self, grad):
        self.senden(*b.winkel(self.pid, grad))

    def zentrierung(self, prozent):
        self.senden(*b.zentrierung(self.pid, self.version, prozent))

    def kraftgeber(self):
        return KlassischeKraft(self)

    def schliessen(self):
        pass


class KlassischeKraft:
    """Hält die Kraft, bis ein neuer Befehl kommt. Deshalb läuft der Motor nur, solange ein zweiter Prozess aufpasst."""

    def __init__(self, antrieb):
        self.antrieb, self._gemeldet = antrieb, 0.0
        self.wache = subprocess.Popen([*hilfsprozess("windows.radwache"), antrieb.pfad], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.DEVNULL, bufsize=0, **OHNE_FENSTER)
        if self.wache.stdout.read(1) != b"!":  # Leer, wenn sie nicht starten konnte
            self.wache.stdin.close()
            raise OSError(tr("Die Sicherung für den Motor startet nicht"))

    def kraft(self, wert):
        jetzt = time.monotonic()
        if jetzt - self._gemeldet > 0.1:
            self._gemeldet = jetzt
            self.wache.stdin.write(b".")  # OSError, wenn sie nicht mehr läuft. Dann hält der Motor an.
        self.antrieb.senden(b.kraft(wert))

    def ende(self):
        try:
            self.antrieb.senden(b.KRAFT_AUS)
        except OSError:
            pass  # Rad ist schon weg
        try:
            self.wache.stdin.close()
        except OSError:
            pass
        threading.Thread(target=self.wache.wait, daemon=True).start()


class MitHidpp:
    """G920, G923 für Xbox und PRO. Winkel und Kraft merkt sich das Rad selbst."""

    def __init__(self, pid):
        pfad = next((p for p, kennung, _ in hid.kandidaten() if kennung == pid), None)
        if pfad is None:
            raise NichtErreichbar()
        self.endpunkt = Endpunkt(pfad, pid)
        self.hid = Hidpp(self.endpunkt, 0xFF)
        self._feder = 0
        try:
            self.kann = {"winkel", "kraft", "zentrierung", "motor"} if self.hid.kann(b.F_KRAFT) else set()
        except HidppFehler:
            self.endpunkt.schliessen()
            raise

    def lesen(self):
        if not self.kann:
            return {}
        return {"winkel": struct.unpack(">H", self.hid.ruf(b.F_KRAFT, 5)[:2])[0],
                "kraft": round(struct.unpack(">H", self.hid.ruf(b.F_KRAFT, 7)[:2])[0] * 100 / 65535)}

    def winkel(self, grad):
        self.hid.ruf(b.F_KRAFT, 6, struct.pack(">H", max(180, grad)))

    def kraft(self, prozent):
        self.hid.ruf(b.F_KRAFT, 8, struct.pack(">HH", round(prozent * 65535 / 100), 0))

    def zentrierung(self, prozent):
        # 18 Bytes passen nur in einen sehr langen Bericht.
        antwort = self.endpunkt.anfrage(0xFF, self.hid.feature_index(b.F_KRAFT), 2, b.hidpp_zentrierung(self._feder, prozent), bericht=SEHR_LANG)
        self._feder = antwort[0]

    def kraftgeber(self):
        return HidppKraft(self.hid)

    def schliessen(self):
        self.endpunkt.schliessen()


class HidppKraft:
    """Jede Kraft endet nach einer Viertelsekunde von selbst, darauf achtet das Rad."""

    def __init__(self, geraet):
        self.hid, self.platz = geraet, 0

    def kraft(self, wert):
        try:
            self.platz = self.hid.ruf(b.F_KRAFT, 2, b.hidpp_kraft(self.platz, wert, HALTBAR))[0]
        except HidppFehler as f:
            raise OSError(str(f)) from f

    def ende(self):
        try:
            if self.platz:
                self.hid.ruf(b.F_KRAFT, 4, self.platz)
        except HidppFehler:
            pass


# Lenkrad -----------------------------------------------------------------------------------


class Lenkrad(basis.Lenkrad):
    """Ein Lenkrad mit denselben Aufrufen wie unter Linux.

    „Hier ist die Mitte“ und die Hilfe für den Rückwärtsgang gibt es hier nicht. Beides ändert, was Spiele vom Rad sehen,
    und das ginge unter Windows nur mit einem virtuellen Lenkrad.
    """

    def __init__(self, pid, ordner, knoten):
        super().__init__(pid, ordner, knoten)
        self.leser = self._leitung = self._antrieb = self._roh = None

    def erreichbar(self):
        if hid.teil(self.knoten) is None:
            raise NichtErreichbar(tr("Lenkrad nicht verbunden"))
        return True

    def einrichten(self):
        t = hid.teil(self.knoten)
        if t is None:
            raise NichtErreichbar(tr("Lenkrad nicht verbunden"))
        try:
            self.leser, self._leitung = hid.Spielgeraet(self.knoten), hid.Leitung(self.knoten, [t])
        except OSError as f:
            raise NichtErreichbar(str(f)) from f
        try:
            self._antrieb = MitHidpp(self.pid) if self.pid in b.MIT_HIDPP else Klassisch(self._leitung, t)
        except (HidppFehler, OSError) as f:
            log.warning("%s: %s", self.name, f)  # Anzeige und Knöpfe gehen trotzdem.
        self.kann = {"live"} | (self._antrieb.kann if self._antrieb else set())
        # Dieselben Nummern wie der Linux-Kernel, damit Einstellungen und Namen auf beiden Systemen passen.
        self._namen_setzen([(287 if n <= 16 else 687) + n for n in self.leser.knoepfe], list(basis.KREUZ.values()) if self.leser.kreuz else [])
        if self._hat_schaltung:
            self.kann.add("schaltung")
        if "motor" in self.kann:
            self.motor = Motor(self, lambda: self.bei_achse and self.bei_achse(self, "motor", None))
        self.zustand = {"groesster": self.groesster, "effekte": {}, "achsen": {}, "gedrueckt": set()}
        self._startwerte()
        self.lesen()
        threading.Thread(target=self._mithoeren, name="lenkrad", daemon=True).start()

    def _startwerte(self):
        """Ohne Logitechs Treiber stellt niemand das Rad ein. Dann bekommt es dieselben Anfangswerte wie unter Linux."""
        if isinstance(self._antrieb, Klassisch) and not hat_kraft_treiber(self.pid):
            try:
                self._antrieb.winkel(self.groesster)
                self._antrieb.zentrierung(0)
            except OSError as f:
                raise NichtErreichbar(str(f)) from f

    def treiber(self):
        mit = hat_kraft_treiber(self.pid)
        return {"stand": "mit_kraft" if mit else "ohne_kraft", "name": "Logitech" if mit else "Windows"}

    def lesen(self):
        z = self.zustand
        if self._antrieb and not (self.motor and self.motor.laeuft):
            z.update(self._antrieb.lesen())
        for name, vorgabe in (("winkel", self.groesster), ("kraft", 100), ("zentrierung", 0)):
            z.setdefault(name, vorgabe)
        z.update(zugriff=True, pedale=0, akku=None, software=False)

    # Einstellen -------------------------------------------------------------------------------

    def _stellen(self, name, wert):
        if name not in self.kann:
            return  # Zum Beispiel aus einem Profil, das unter Linux entstanden ist
        try:
            getattr(self._antrieb, name)(wert)
        except OSError as f:
            raise NichtErreichbar(str(f)) from f
        self.zustand[name] = wert

    def winkel(self, grad):
        self._stellen("winkel", max(40, min(self.groesster, grad)))

    def kraft(self, prozent):
        self._stellen("kraft", max(0, min(100, prozent)))

    def zentrierung(self, prozent):
        self._stellen("zentrierung", max(0, min(100, prozent)))

    def kraftgeber(self):
        return self._antrieb.kraftgeber()

    def motor_freigeben(self):
        vorher = {n: self.zustand[n] for n in ("kraft", "zentrierung") if n in self.kann}
        for name, wert in (("kraft", 100), ("zentrierung", 0)):
            if name in vorher and (vorher[name] != wert or name == "zentrierung"):
                self._stellen(name, wert)
        return vorher

    def motor_zurueckstellen(self, vorher):
        for name, wert in vorher.items():
            try:
                self._stellen(name, wert)
            except HidppFehler:
                pass  # Rad ist schon weg

    def schliessen(self):
        super().schliessen()
        if self._leitung:
            self._leitung.wecken()

    # Live-Anzeige -------------------------------------------------------------------------------

    def _mithoeren(self):
        logik = Schaltlogik(lambda _nummer, _code: None) if self._hat_schaltung else None
        if logik:
            logik.hilfe, self.schaltung = False, logik
        einzeln = b.EINZELN.get(self.pid, {})
        rollen = {"lenkung": "ABS_X", **dict(zip(("gas", "bremse", "kupplung"), self.pedale))}
        rollen = {name: USAGE[achse] for name, achse in rollen.items() if name not in einzeln}
        alt = {"achsen": {}, "knoepfe": set(), "kreuz": set(), "schaltung": None, "zeit": 0.0}
        try:
            while not self._ende.is_set():
                bericht = self._leitung.lesen()
                if bericht is None:
                    break
                self._auswerten(bericht, rollen, einzeln, logik, alt)
        except OSError:
            pass
        finally:
            self.schaltung = None
            self._leitung.schliessen()
            self.leser.schliessen()
            if self._antrieb:
                self._antrieb.schliessen()

    def _auswerten(self, bericht, rollen, einzeln, logik, alt):
        """Vergleicht einen Bericht mit dem vorigen und meldet, was sich geändert hat."""
        if self.leser.achsen.get(USAGE["ABS_X"]) is None:
            return
        achsen, knoepfe, richtung = self.leser.lesen(bericht)
        if logik and len(bericht) >= 12:
            jetzt = time.monotonic()
            neu, hier = logik.bericht(bericht[1:], jetzt), (round(logik.quer * 40), round(logik.laengs * 40))
            if neu or hier != alt["schaltung"] and jetzt - alt["zeit"] > 0.033:
                self.zustand["schaltung"], alt["schaltung"], alt["zeit"] = logik.zustand(), hier, jetzt
                if self.bei_achse:
                    self.bei_achse(self, "schaltung", None)
        werte = {name: (achsen[u], self.leser.achsen[u]) for name, u in rollen.items() if u in achsen}
        if self.pid == b.DFP and "lenkung" in werte:
            werte["lenkung"] = b.dfp_achse(werte["lenkung"][0], self.zustand.get("winkel", 900)), werte["lenkung"][1]
        werte.update({name: (b.bits(bericht[1:], ab, zahl), (0, (1 << zahl) - 1)) for name, (ab, zahl) in einzeln.items()})
        for name, (wert, grenzen) in werte.items():
            if alt["achsen"].get(name) != wert:
                alt["achsen"][name] = wert
                self._achse(name, wert, grenzen)
        for nummer in sorted(alt["knoepfe"] ^ knoepfe):
            code, unten = (287 if nummer <= 16 else 687) + nummer, nummer in knoepfe
            self._knopf(self._kennung(code, unten), unten)
        alt["knoepfe"] = knoepfe
        x, y = b.RICHTUNG[richtung] if richtung is not None and richtung < 8 else (0, 0)
        kreuz = {f"{achse}{wert:+d}" for achse, wert in (("ABS_HAT0X", x), ("ABS_HAT0Y", y)) if wert}
        for kennung in alt["kreuz"] - kreuz:
            self._knopf(kennung, False)
        for kennung in kreuz - alt["kreuz"]:
            self._knopf(kennung, True)
        alt["kreuz"] = kreuz
