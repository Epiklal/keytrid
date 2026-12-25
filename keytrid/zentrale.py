"""Hintergrunddienst: findet Geräte, wendet Einstellungen an, nimmt Tasten entgegen.

Alle Gerätezugriffe laufen in einem einzigen Arbeitsthread, damit die
Oberfläche nie auf ein schlafendes Gerät wartet.
"""
import glob
import heapq
import itertools
import logging
import os
import struct
import threading
import time

from PySide6.QtCore import QObject, Signal

from . import aktionen, desktop, diagnose, lenkrad, speicher, spiele
from .effekte import Laeufer, Sammlung
from .geraete import Headset, Tastatur, erkennen
from .name import KENNUNG
from .hidpp import (
    F_ADC, F_AKKU_EINHEIT, F_FUNK_STATUS, F_GTASTEN, F_HELLIGKEIT, F_KNOPF_SPION, F_MR, F_MTASTEN, F_PROFILE, F_RGB, Endpunkt, Hidpp,
    HidppFehler, NichtErreichbar, kandidaten,
)
from .sprache import tr
from .system import WINDOWS

if WINDOWS:
    from .windows import hid as windows_hid, prozesse, rad as windows_rad

log = logging.getLogger(KENNUNG)


class Arbeiter(threading.Thread):
    """Warteschlange, in der ein neuer Auftrag den alten mit gleichem Namen ersetzt."""

    def __init__(self):
        super().__init__(name="geraete", daemon=True)
        self._bedingung = threading.Condition()
        self._haufen, self._gueltig = [], {}
        self._zaehler = itertools.count()
        self._ende = False

    def auftrag(self, name, funktion, verzug=0.0):
        with self._bedingung:
            nr = next(self._zaehler)
            self._gueltig[name] = nr
            heapq.heappush(self._haufen, (time.monotonic() + verzug, nr, name, funktion))
            self._bedingung.notify()

    def beenden(self):
        with self._bedingung:
            self._ende = True
            self._bedingung.notify()

    def run(self):
        while True:
            with self._bedingung:
                while not self._ende:
                    if self._haufen:
                        rest = self._haufen[0][0] - time.monotonic()
                        if rest <= 0:
                            break
                        self._bedingung.wait(rest)
                    else:
                        self._bedingung.wait()
                if self._ende:
                    return
                _zeit, nr, name, funktion = heapq.heappop(self._haufen)
                if self._gueltig.get(name) != nr:
                    continue
                del self._gueltig[name]
            try:
                funktion()
            except NichtErreichbar as f:
                log.info("%s: %s", name, f)
            except HidppFehler as f:
                log.warning("%s: %s", name, f)
            except Exception:
                log.exception("Auftrag %s", name)


class Zentrale(QObject):
    verbunden = Signal(str)            # art
    getrennt = Signal(str)             # art
    zustand_neu = Signal(str)          # art
    taste = Signal(str, str, bool)     # art, Name, gedrückt
    meldung = Signal(str)
    licht_schalten = Signal()
    profil_wunsch = Signal(str)
    effekt_bild = Signal(str)          # Tastatur
    zugriff_neu = Signal()               # Die Rechte für die Geräte fehlen oder sind jetzt da
    effekt_fehler = Signal(str, int)   # Text, Zeile (0 = unbekannt)
    achse = Signal(str, str, object)   # Lenkrad, Name, gedrückt (nur bei Knöpfen)
    spiel = Signal(str)                # Profil für das laufende Programm, leer = keins mehr
    gespeichert = Signal(str, str)     # Gerät, Ergebnis als Satz
    uebernommen = Signal(list, list)   # Arten, bei denen es geklappt hat, und Fehlertexte
    diagnose_fertig = Signal(str)      # Bericht als Text, leer bei einem Fehler

    DUNKEL = {"quelle": "app", "zonen": {"primaer": {"effekt": "aus"}, "logo": {"effekt": "aus"}}}
    SUCHTAKT = 3.0
    RADFRIST = 5.0
    PRUEFTAKT = 20.0

    def __init__(self, konfig):
        super().__init__()
        self.konfig = konfig
        self.geraete = {}       # Schlüssel -> Geraet
        self._endpunkte = {}    # pfad -> Endpunkt
        self.gesperrt = False   # Ein Gerät ist da, darf aber nicht geöffnet werden
        self._rad_seit = {}     # Schlüssel -> seit wann das Lenkrad da ist
        self._bekannt = {}      # (pfad, index) -> Geraet, auch wenn es gerade aus ist
        self._gedrueckt = {}
        self._halten = {}
        self._vor_shift = {}
        self._erst_ab = {}      # (pfad, index) -> frühester nächster Versuch
        self.licht_aus = False  # Hauptschalter, steht nicht in der Konfiguration
        self.arbeiter = Arbeiter()
        self.sammlung = Sammlung()
        self._laeufer = {}
        self.waechter = spiele.Waechter(lambda profil: self.spiel.emit(profil or ""))
        self.ausfuehrer = aktionen.Ausfuehrer(self)

    def start(self):
        self.arbeiter.start()
        self.arbeiter.auftrag("suchen", self._suchen)
        self.arbeiter.auftrag("pruefen", self._pruefen, self.PRUEFTAKT)
        self.waechter.setzen(self.konfig.programme)

    def laeufer(self, schluessel):
        """Der Effekt-Läufer einer Tastatur."""
        if schluessel not in self._laeufer:
            self._laeufer[schluessel] = Laeufer(lambda: self.effekt_bild.emit(schluessel), self.effekt_fehler.emit)
        return self._laeufer[schluessel]

    def ende(self):
        """Gibt den Geräten ihren eigenen Speicher zurück."""
        fertig = threading.Event()

        def loslassen():
            for art, g in self.geraete.items():
                try:
                    g.loslassen(self.konfig.geraet(art))
                except HidppFehler as f:
                    log.info("Loslassen %s: %s", art, f)
            fertig.set()

        self.waechter.beenden()
        for l in list(self._laeufer.values()):
            l.stopp()
        self.arbeiter.auftrag("suchen", lambda: None)
        self.arbeiter.auftrag("pruefen", lambda: None)
        self.arbeiter.auftrag("loslassen", loslassen)
        fertig.wait(4)
        self.arbeiter.beenden()
        self.ausfuehrer.schliessen()
        for ep in list(self._endpunkte.values()):
            ep.schliessen()

    # Suchen und Verbinden ------------------------------------------------------

    def _suchen(self):
        try:
            self._suchlauf()
        finally:
            self.arbeiter.auftrag("suchen", self._suchen, self.SUCHTAKT)

    def _suchlauf(self):
        da, gesperrt = {pfad: pid for pfad, pid, _ in kandidaten()}, False
        if WINDOWS:
            # Lenkräder mit HID++ öffnet windows/rad.py selbst. Und neben G HUB überschreiben sich beide Programme gegenseitig.
            da = {pfad: pid for pfad, pid in da.items() if pid not in lenkrad.MODELLE}
            gesperrt = prozesse.logitech_laeuft()
        for pfad in [p for p, ep in self._endpunkte.items() if p not in da or not ep._thread.is_alive()]:
            self._endpunkt_weg(pfad)
        for pfad, pid in da.items():
            if pfad not in self._endpunkte:
                try:
                    self._endpunkte[pfad] = Endpunkt(pfad, pid, self._ereignis, self._abgerissen)
                except PermissionError:
                    gesperrt = True
                    continue
                except OSError:
                    continue
            ep = self._endpunkte[pfad]
            for index in ep.plaetze:
                self._versuchen(ep, index)
        if gesperrt != self.gesperrt:
            self.gesperrt = gesperrt
            self.zugriff_neu.emit()
        raeder = {f"lenkrad-{pid:04x}": (pid, ordner, knoten) for pid, ordner, knoten in lenkrad.finden()}
        for schluessel in [s for s, g in self.geraete.items() if g.art == "lenkrad" and s not in raeder]:
            self._trennen(schluessel)
        jetzt = time.monotonic()
        self._rad_seit = {s: self._rad_seit.get(s, jetzt) for s in raeder}
        for schluessel, daten in raeder.items():
            if daten[0] == lenkrad.VERKLEIDET and jetzt - self._rad_seit[schluessel] < self.RADFRIST:
                continue  # Vielleicht wird gleich ein anderes Modell daraus.
            if WINDOWS and schluessel not in self.geraete and windows_rad.umschalten(*daten):
                self._rad_seit[schluessel] = jetzt
                continue  # Das Rad meldet sich gleich unter seinem richtigen Namen neu an.
            if schluessel not in self.geraete:
                g = lenkrad.erstellen(*daten)
                g.bei_achse = self._rad_ereignis
                self._verbinden(g)

    def _versuchen(self, ep, index):
        platz = (ep.pfad, index)
        g = self._bekannt.get(platz)
        if g and self.geraete.get(g.schluessel) is g or time.monotonic() < self._erst_ab.get(platz, 0):
            return
        try:
            if g is None:
                hid = Hidpp(ep, index)
                hid.ping()
                g = erkennen(hid)
                self._bekannt[platz] = g
            if g.schluessel in self.geraete:
                return  # Hängt gleichzeitig am Kabel und am Empfänger.
            g.erreichbar()
        except HidppFehler:
            # Leere Plätze großer Empfänger nicht dauernd abfragen, das würde den Rest ausbremsen.
            # Meldet sich dort ein Gerät an, sagt der Empfänger von selbst Bescheid.
            if len(ep.plaetze) > 2 or g is None and not ep.ist_empfaenger:
                self._erst_ab[platz] = time.monotonic() + 30
            return
        self._verbinden(g)

    def _verbinden(self, g):
        g.bei_software = self.ausfuehrer.vorbereiten
        if isinstance(g, Tastatur):
            g.bei_effekt = lambda name: self._effekt(g, name)
        try:
            g.einrichten()
        except HidppFehler as f:
            log.warning("%s: Einrichten: %s", g.name, f)
            return
        log.info("verbunden: %s", g.name)
        self.konfig.merken(g.schluessel, g.steckbrief())
        self.geraete[g.schluessel] = g
        self._gedrueckt[g.schluessel] = 0
        try:
            self._einstellen(g)
            g.lesen()
        except HidppFehler as f:
            log.warning("%s: %s", g.schluessel, f)
        if g.art == "lenkrad" and self.konfig.geraet(g.schluessel).get("knoepfe"):
            self.ausfuehrer.vorbereiten()
        self.verbunden.emit(g.schluessel)
        # Solaar schreibt kurz nach dem Verbinden seine eigenen Werte.
        self.arbeiter.auftrag(f"nachfassen-{g.schluessel}", lambda: self._nachfassen(g.schluessel), 5)

    def _effekt(self, g, name):
        quelle = self.sammlung.quelle(name) if name else None
        if name and quelle is None:
            self.effekt_fehler.emit(tr("Den Effekt „{}“ gibt es nicht mehr.").format(name), 0)
        if quelle is None:
            self.laeufer(g.schluessel).stopp()
        else:
            self.laeufer(g.schluessel).start(name, quelle, g)

    def _einstellen(self, g):
        g.anwenden(self.konfig.geraet(g.schluessel))
        if self.licht_aus:
            g.licht_setzen(self.DUNKEL)

    def _trennen(self, art):
        g = self.geraete.pop(art, None)
        if g:
            if art in self._laeufer:
                self._laeufer[art].stopp()
            if g.art == "lenkrad":
                g.schliessen()
            log.info("getrennt: %s", art)
            self.getrennt.emit(art)

    def _endpunkt_weg(self, pfad):
        for schluessel, g in list(self._bekannt.items()):
            if schluessel[0] == pfad:
                del self._bekannt[schluessel]
                if self.geraete.get(g.schluessel) is g:
                    self._trennen(g.schluessel)
        for platz in [p for p in self._erst_ab if p[0] == pfad]:
            del self._erst_ab[platz]
        ep = self._endpunkte.pop(pfad, None)
        if ep:
            ep.schliessen()

    def _abgerissen(self, ep):
        self.arbeiter.auftrag("suchen", self._suchen)

    def _nachfassen(self, art):
        g = self.geraete.get(art)
        if g and not g.stimmt_noch(self.konfig.geraet(art)):
            log.info("%s: Einstellungen waren überschrieben, setze neu", art)
            g.lesen()
            self._einstellen(g)

    def _pruefen(self):
        try:
            for art, g in list(self.geraete.items()):
                try:
                    g.zustand["akku"] = g.akku()
                    self._nachfassen(art)
                    self.zustand_neu.emit(art)
                except NichtErreichbar:
                    self._trennen(art)
                except HidppFehler as f:
                    log.info("Prüfung %s: %s", art, f)
        finally:
            self.arbeiter.auftrag("pruefen", self._pruefen, self.PRUEFTAKT)

    # Aufträge aus der Oberfläche -------------------------------------------------

    def tun(self, art, name, funktion):
        """Führt funktion(geraet) im Arbeitsthread aus. Gleicher Name ersetzt den Vorgänger."""
        def lauf():
            g = self.geraete.get(art)
            if not g:
                return
            try:
                funktion(g)
            except NichtErreichbar:
                self._trennen(art)
                return
            except HidppFehler as f:
                self.meldung.emit(f"{g.name}: {f}")
            self.zustand_neu.emit(art)
        self.arbeiter.auftrag(f"{art}-{name}", lauf)

    def anwenden(self, art):
        def f(g):
            self._einstellen(g)
            g.lesen()
        self.tun(art, "anwenden", f)

    def uebernehmen(self):
        """Schickt das ganze Profil noch einmal an alle Geräte und meldet das Ergebnis."""
        def lauf():
            gut, fehler = [], []
            for art, g in list(self.geraete.items()):
                try:
                    self._einstellen(g)
                    g.lesen()
                    gut.append(art)
                except NichtErreichbar:
                    fehler.append(tr("{} antwortet nicht").format(g.name))
                    self._trennen(art)
                except HidppFehler as f:
                    fehler.append(f"{g.name}: {f}")
                self.zustand_neu.emit(art)
            self.uebernommen.emit(gut, fehler)
        self.arbeiter.auftrag("uebernehmen", lauf)

    def diagnose_erstellen(self):
        """Fragt alle Geräte für den Diagnosebericht ab. Schlafende Geräte kosten dabei je eine halbe Sekunde."""
        def lauf():
            text = ""
            try:
                text = diagnose.bericht(self)
            finally:
                self.diagnose_fertig.emit(text)
        self.arbeiter.auftrag("diagnose", lauf)

    # Onboard-Speicher ----------------------------------------------------------------

    def speicher_ansehen(self, schluessel, fertig):
        """Liest die Profile des Geräts. `fertig` bekommt (aktives Profil, {Nummer: Bytes})."""
        def f(g):
            s = speicher.Speicher(g)
            fertig(g.onboard_profil(), {n: s.lesen(n) for n in s.profile()})
        self.tun(schluessel, "speicher", f)

    def ins_geraet(self, schluessel, sektor, daten):
        """Schreibt ein fertiges Profil in den Speicher des Geräts und meldet das Ergebnis."""
        def f(g):
            try:
                pfad = speicher.Speicher(g).schreiben(sektor, daten)
            except (HidppFehler, OSError) as fehler:
                self.gespeichert.emit(schluessel, str(fehler))
                return
            g.lesen()
            self.gespeichert.emit(schluessel, tr("Gespeichert in Profil {}.").format(sektor) if pfad else tr("Profil {} war schon genau so.").format(sektor))
        self.tun(schluessel, "speicher-schreiben", f)

    def alles_anwenden(self):
        for schluessel in list(self.geraete):
            self.anwenden(schluessel)

    # Ereignisse vom Gerät (Lesethread!) --------------------------------------------

    def _ereignis(self, ep, index, feature, funktion, daten):
        if feature is None:  # Empfänger meldet An- oder Abmeldung eines Funkgeräts
            self._erst_ab.pop((ep.pfad, index), None)
            self.arbeiter.auftrag("suchen", self._suchen, 0.3)
            self.arbeiter.auftrag("pruefen", self._pruefen, 0.5)
            return
        g = self._bekannt.get((ep.pfad, index))
        if g is None:
            return
        nummer = g.hid.nach_index.get(feature)
        art = g.schluessel
        if nummer == F_KNOPF_SPION and funktion == 0:
            self._tasten(g, struct.unpack(">H", daten[:2])[0], "")
        elif nummer == F_GTASTEN and funktion == 0:
            self._tasten(g, struct.unpack("<I", daten[:4])[0], "G")
        elif nummer == F_MTASTEN and funktion == 0:
            self._bank(g, daten[0])
        elif nummer == F_MR and funktion == 0:
            self.taste.emit(art, "MR", bool(daten[0]))
        elif nummer == F_RGB and funktion == 1 and isinstance(g, Tastatur):
            self._ruhe(g, daten[0] == 0)
        elif nummer == F_HELLIGKEIT and funktion == 0:
            g.zustand["helligkeit"] = struct.unpack(">H", daten[:2])[0]
            werte = self.konfig.geraet(art)
            if "helligkeit" in werte:
                werte["helligkeit"] = g.zustand["helligkeit"]
            self.zustand_neu.emit(art)
        elif nummer == F_PROFILE and art in self.geraete:
            self.tun(art, "lesen", lambda d: d.lesen())
        elif nummer == F_FUNK_STATUS and art in self.geraete and daten[1] == 1:
            self.arbeiter.auftrag(f"neu-{art}", lambda: self._neu_anwenden(art), 0.5)
            self.arbeiter.auftrag(f"nachfassen-{art}", lambda: self._nachfassen(art), 5)
        elif nummer == F_AKKU_EINHEIT:
            self.arbeiter.auftrag("pruefen", self._pruefen, 0.2)
        elif nummer == F_ADC:
            if isinstance(g, Headset) and art not in self.geraete:
                self.arbeiter.auftrag("suchen", self._suchen, 0.8)
            else:
                self.arbeiter.auftrag("pruefen", self._pruefen, 0.2)

    def _ruhe(self, g, ruhig):
        """Die Tastatur meldet, dass niemand mehr tippt oder wieder jemand tippt."""
        schlaf, laeufer = f"schlaf-{g.schluessel}", self.laeufer(g.schluessel)

        def aktiv():
            return self.geraete.get(g.schluessel) is g and g.licht_uebernommen()

        def schlafen():
            if aktiv() and g.achtet:
                log.info("Tastatur ruht, Licht aus")
                laeufer.pause(True)
                g.licht_schlafen()

        def beginnen():
            if aktiv() and not g.achtet:
                log.info("Tastatur meldet Ruhe")
                g.auf_aufwachen_achten()
                self.arbeiter.auftrag(schlaf, schlafen, g.ruhezeit())

        def wecken():
            if aktiv() and g.achtet:
                log.info("Tastatur ist wieder wach")
                laeufer.pause(False)
                self.arbeiter.auftrag(schlaf, lambda: None)
                g.licht_setzen(self.DUNKEL if self.licht_aus else self.konfig.geraet(g.schluessel).get("licht", {}))

        # Das Gerät schickt mehrere gleiche Meldungen hintereinander, nur der Wechsel zählt.
        self.arbeiter.auftrag(f"ruhe-{g.schluessel}", beginnen if ruhig else wecken, 0.05)

    def _neu_anwenden(self, art):
        g = self.geraete.get(art)
        if g:
            self._einstellen(g)
            self.zustand_neu.emit(art)

    def _tasten(self, g, maske, vorsatz):
        art = g.schluessel
        alt, self._gedrueckt[art] = self._gedrueckt.get(art, 0), maske
        werte = self.konfig.geraet(art)
        for bit in range(16):
            if not (alt ^ maske) >> bit & 1:
                continue
            nummer, unten = bit + 1, bool(maske >> bit & 1)
            self.taste.emit(art, f"{vorsatz}{nummer}", unten)
            if art in self._laeufer and self._laeufer[art].laeuft:
                self._laeufer[art].druck(179 + nummer, unten)
            if not (werte.get("software") or g.zustand.get("software")):
                continue
            # Beim Loslassen gilt die Aktion vom Drücken, auch wenn sich die Bank geändert hat.
            schluessel = (art, nummer)
            if unten:
                self._halten[schluessel] = aktion = self._aktion(g, werte, nummer)
            else:
                aktion = self._halten.pop(schluessel, None)
            if aktion and aktion["typ"] not in ("aus", "standard"):
                self.ausfuehrer.druck(aktion, unten, g)

    @staticmethod
    def _aktion(g, werte, nummer):
        if g.art == "maus":
            return None if nummer in g.FEST else g.knopf_aktion(werte, nummer)
        name, belegung = f"G{nummer}", werte.get("gtasten", {})
        if g.art == "headset":
            return belegung.get(name)
        aktion = belegung.get(werte.get("bank", "M1"), {}).get(name) if werte.get("software") else None
        if aktion and aktion["typ"] != "standard":
            return aktion
        return g.zustand.get("vorgabe", {}).get(name)

    def _rad_ereignis(self, g, name, unten):
        """Lenkung, Pedale und Knöpfe eines Lenkrads. Belegte Knöpfe lösen zusätzlich ihre Aktion aus."""
        self.achse.emit(g.schluessel, name, unten)
        if not name.startswith("knopf:"):
            return
        platz = (g.schluessel, name)
        if unten:
            aktion = self.konfig.geraet(g.schluessel).get("knoepfe", {}).get(name[6:])
            self._halten[platz] = aktion
        else:
            aktion = self._halten.pop(platz, None)
        if aktion and aktion["typ"] not in ("aus", "standard"):
            self.ausfuehrer.druck(aktion, unten, g)

    def _bank(self, g, maske):
        for bit, bank in enumerate(("M1", "M2", "M3")):
            if maske >> bit & 1:
                self.taste.emit(g.schluessel, bank, True)
                werte = self.konfig.geraet(g.schluessel)
                if werte.get("software") and werte.get("bank", "M1") != bank:
                    werte["bank"] = bank
                    self.tun(g.schluessel, "bank", lambda d, b=bank: d.bank_leuchten(b))

    # Aktionen, die Gerätewissen brauchen ----------------------------------------------

    def stufen(self, schluessel):
        maus = self.geraete.get(schluessel)
        eigene = self.konfig.geraet(schluessel).get("stufen")
        return eigene or (maus.zustand.get("speicherstufen") if maus else None) or [400, 800, 1600, 3200, 6400]

    def dpi_setzen(self, schluessel, wert, merken=True, zeigen=False):
        if merken:
            maus = self.geraete.get(schluessel)
            self.konfig.vorher_merken(schluessel, "dpi", maus.zustand.get("dpi") if maus else None)
            self.konfig.geraet(schluessel)["dpi"] = wert

        def f(maus):
            neu = maus.dpi(wert)
            if zeigen:
                desktop.einblenden("input-mouse", f"{neu} DPI")
        self.tun(schluessel, "dpi", f)

    def dpi_aktion(self, typ, unten, quelle=None):
        """Gilt für die Maus, die gedrückt wurde, bei einer Taste der Tastatur für die erste Maus."""
        maus = quelle if quelle is not None and "dpi" in quelle.kann else next(
            (g for g in self.geraete.values() if "dpi" in g.kann), None)
        if not maus:
            return
        s = maus.schluessel
        jetzt, stufen = maus.zustand.get("dpi", 1000), sorted(self.stufen(s))
        if typ == "dpi_shift":
            if unten:
                self._vor_shift[s] = jetzt
                self.dpi_setzen(s, self.konfig.geraet(s).get("shift_dpi", maus.zustand.get("shift_dpi", 400)), merken=False)
            elif s in self._vor_shift:
                self.dpi_setzen(s, self._vor_shift.pop(s), merken=False)
            return
        if not unten:
            return
        if typ == "dpi_hoch":
            ziel = next((x for x in stufen if x > jetzt), stufen[-1])
        elif typ == "dpi_runter":
            ziel = next((x for x in reversed(stufen) if x < jetzt), stufen[0])
        else:
            ziel = next((x for x in stufen if x > jetzt), stufen[0])
        self.dpi_setzen(s, ziel, zeigen=True)

    def nicht_unterstuetzt(self):
        """Namen angeschlossener Logitech-USB-Geräte, mit denen die App nichts anfangen kann."""
        kennt = {ep.pid for ep in list(self._endpunkte.values())
                 if ep.ist_empfaenger or any(p == ep.pfad for p, _i in list(self._bekannt))} | set(lenkrad.MODELLE)
        if WINDOWS:
            return sorted({name for pid, name in windows_hid.angeschlossen() if pid not in kennt})
        namen = []
        for ordner in glob.glob("/sys/bus/usb/devices/*/idVendor"):
            ordner = os.path.dirname(ordner)
            try:
                with open(f"{ordner}/idVendor") as f, open(f"{ordner}/idProduct") as g:
                    vid, pid = int(f.read(), 16), int(g.read(), 16)
                if vid == 0x046D and pid not in kennt:
                    with open(f"{ordner}/product") as f:
                        namen.append(f.read().strip())
            except (OSError, ValueError):
                continue
        return sorted(set(namen))

    def akku_zeigen(self):
        teile = [f"{g.kurz} {g.zustand['akku']['prozent']} %" for g in self.geraete.values() if g.zustand.get("akku")]
        desktop.einblenden("battery-full", "   ".join(teile))
