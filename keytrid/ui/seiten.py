"""Die Seiten der App: Übersicht, Maus, Tastatur, Headset, Einstellungen."""
import copy
import math

from PySide6.QtCore import QRectF, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QPainter
from PySide6.QtWidgets import (
    QApplication, QFrame, QGridLayout, QHBoxLayout, QInputDialog, QMessageBox, QScrollArea, QSizePolicy, QStackedWidget,
    QVBoxLayout, QWidget,
)

from .. import aktionen, konfig as konfigmodul, zugriff
from ..geraete import EFFEKT_NAME, STANDARD_LICHT
from ..lenkrad import NEUER_TREIBER
from ..name import NAME, PROJEKT, VERSION
from . import bilder, stil
from .aktionsfeld import FUER_GTASTEN, FUER_LENKRAD, FUER_MAUS, AktionsEditor, Belegungsliste
from .elemente import Akku, Auswahl, Equalizer, Farbwahl, Regler, Schalter, Weltkachel, Zahlfeld, beschriftung, knopf, leeren
from ..sprache import tr

RICHTUNGEN = [(1, "→"), (6, "←"), (2, "↓"), (7, "↑"), (3, tr("Von der Mitte")), (8, tr("Zur Mitte"))]
KLANG = {
    "Neutral": [0] * 10,
    "Bass": [7, 6, 4, 2, 0, 0, 0, 0, 1, 1],
    tr("Schritte hören"): [-5, -4, -2, 0, 1, 3, 5, 5, 3, 1],
    tr("Stimmen"): [-4, -3, -1, 1, 3, 4, 4, 2, 0, -1],
    tr("Film"): [5, 4, 2, 0, -1, 1, 2, 2, 3, 3],
}
KLANG_FREQ = (32, 64, 125, 250, 500, 1000, 2000, 4000, 8000, 16000)


def klangkurve(name, freq):
    """Rechnet eine Vorlage auf die Bänder des Headsets um, manche haben nur fünf."""
    kurve, werte = KLANG[name], []
    for f in freq:
        stelle = sum(f > x for x in KLANG_FREQ)
        if stelle in (0, len(KLANG_FREQ)):
            werte.append(kurve[min(stelle, len(KLANG_FREQ) - 1)])
            continue
        lo, hi = KLANG_FREQ[stelle - 1], KLANG_FREQ[stelle]
        anteil = math.log(f / lo) / math.log(hi / lo)
        werte.append(round(kurve[stelle - 1] + (kurve[stelle] - kurve[stelle - 1]) * anteil))
    return werte


HELLIGKEITEN = [0, 12, 25, 50, 100]


def zeile(*teile, abstand=12):
    l = QHBoxLayout()
    l.setContentsMargins(0, 0, 0, 0)
    l.setSpacing(abstand)
    for t in teile:
        if t is None:
            l.addStretch()
        elif isinstance(t, QWidget):
            l.addWidget(t)
        else:
            l.addLayout(t)
    return l


def spalte(*teile, abstand=10):
    l = QVBoxLayout()
    l.setContentsMargins(0, 0, 0, 0)
    l.setSpacing(abstand)
    for t in teile:
        if t is None:
            l.addStretch()
        elif isinstance(t, QWidget):
            l.addWidget(t)
        else:
            l.addLayout(t)
    return l


class Kasten(QWidget):
    """Widget um ein Layout, damit man es als Ganzes ein- und ausblenden kann."""

    def __init__(self, layout):
        super().__init__()
        self.setLayout(layout)


def rolle(inhalt):
    s = QScrollArea()
    s.setWidgetResizable(True)
    s.setFrameShape(QFrame.Shape.NoFrame)
    s.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    inhalt.setObjectName("rolle")
    s.setWidget(inhalt)
    return s


class Modell:
    """Schreibt Änderungen in die Konfiguration und schickt sie ans Gerät."""

    def __init__(self, zentrale, konfig, geaendert):
        self.z, self.konfig, self.geaendert = zentrale, konfig, geaendert

    def zugriff_einrichten(self, art):
        """Fragt nach dem Passwort und legt die udev-Regel an. Die App versucht es danach von selbst wieder."""
        import subprocess
        try:
            subprocess.Popen(zugriff.befehl(art))
        except OSError as fehler:
            self.z.meldung.emit(tr("Einrichten geht nicht: {}").format(fehler))

    def werte(self, art):
        return self.konfig.geraet(art)

    def zustand(self, art):
        g = self.z.geraete.get(art)
        return g.zustand if g else {}

    def info(self, schluessel):
        """Steckbrief des Geräts, auch wenn es gerade aus ist."""
        return self.konfig.bekannt[schluessel]

    def geraete(self, *koennen):
        """Schlüssel aller bekannten Geräte, die das alles können."""
        return [s for s, i in self.konfig.bekannt.items() if set(koennen) <= set(i["kann"])]

    def zonen(self, schluessel):
        return list(self.konfig.bekannt.get(schluessel, {}).get("effekte") or ("primaer", "logo"))

    def verbunden(self, art):
        return art in self.z.geraete

    def licht(self, art):
        """Was gerade leuchtet: Einstellung der App oder der Speicher des Geräts."""
        eigen = self.werte(art).get("licht", {})
        if self.z.licht_aus:
            return {}
        if eigen.get("quelle") == "app":
            if eigen.get("zonen", {}).get("primaer", {}).get("effekt") == "eigen":
                return {**eigen, "bild": self.z.laeufer(art).bild}
            return eigen
        return {"zonen": self.zustand(art).get("speicherlicht", {})}

    def licht_aendern(self, art, zonen, tasten=None, **werte):
        self.z.licht_aus = False
        eigen = self.werte(art).get("licht")
        if not eigen or eigen.get("quelle") != "app":
            vorher = copy.deepcopy(self.licht(art).get("zonen", {}))
            self.konfig.vorher_merken(art, "licht", {"quelle": "geraet"})
            eigen = {**(eigen or {}), "quelle": "app", "zonen": {**vorher}}
            self.werte(art)["licht"] = eigen
        for name in self.zonen(art):
            eigen["zonen"].setdefault(name, dict(STANDARD_LICHT))
        for name in zonen:
            eigen["zonen"].setdefault(name, dict(STANDARD_LICHT))
            eigen["zonen"][name].update(werte)
        if tasten is not None:
            eigen.setdefault("tasten", {}).update(tasten)
        self.licht_senden(art)

    def effekt_starten(self, schluessel, name):
        """Eigenen Effekt auf eine Tastatur bringen."""
        self.konfig.vorher_merken(schluessel, "licht", {"quelle": "geraet"})
        self.werte(schluessel).setdefault("licht", {})["eigen"] = name
        self.licht_aendern(schluessel, ("primaer",), effekt="eigen")

    def effekt_umbenannt(self, alt, neu):
        for p in self.konfig.daten["profile"].values():
            for schluessel, werte in p.items():
                if werte.get("licht", {}).get("eigen") == alt:
                    werte["licht"]["eigen"] = neu
        for schluessel in self.geraete("tastenlicht"):
            if self.werte(schluessel).get("licht", {}).get("eigen") == neu:
                self.licht_senden(schluessel)

    def licht_vom_geraet(self, art):
        eigen = self.werte(art).get("licht")
        if eigen:
            eigen["quelle"] = "geraet"
        self.licht_senden(art)

    def licht_senden(self, art):
        licht = copy.deepcopy(self.werte(art).get("licht", {"quelle": "geraet"}))
        self.z.tun(art, "licht", lambda g: g.licht_setzen(licht))
        self.geaendert()

    # Was gilt, solange nichts eingestellt ist. Alles andere steht im Zustand des Geräts.
    VORGABEN = {"software": False, "spielmodus": False, "gesperrt": [0xE3, 0xE7], "bank": "M1", "rueckwaertshilfe": True, "automatik": "gaenge"}

    def setzen(self, art, **werte):
        zustand = self.zustand(art)
        for name in werte:
            bisher = self.VORGABEN[name] if name in self.VORGABEN else zustand.get("rate" if name == "hz" else name)
            self.konfig.vorher_merken(art, name, bool(bisher) if name == "pedale" and bisher is not None else bisher)
        self.werte(art).update(werte)
        self.geaendert()

    def software(self, art, an):
        self.setzen(art, software=an)
        self.z.anwenden(art)


class Lichttafel(QWidget):
    """Zone, Effekt, Farbe, Tempo. Für alle Geräte mit Licht gleich."""
    zone_neu = Signal()

    def __init__(self, modell, schluessel):
        super().__init__()
        self.m, self.key = modell, schluessel
        info = modell.info(schluessel)
        self.tastatur, self.regler = info["art"] == "tastatur", "helligkeit" in info["kann"]
        self.einzelne, namen = "tastenlicht" in info["kann"], info.get("zonennamen", {})
        self.alle = tuple(info.get("effekte") or ("primaer",))
        self.zone = "alle" if len(self.alle) > 1 else "primaer"
        self.zonen = Auswahl([("alle", tr("Alles"))] + [(z, namen.get(z, z)) for z in sorted(self.alle, key=lambda z: z != "primaer")], "alle")
        self.zonen.setVisible(len(self.alle) > 1)
        self.effekt = Auswahl([("statisch", tr("Feste Farbe"))])
        self.farbe = Farbwahl()
        self.tempo = Regler(0, 100, 50, name=tr("Tempo"))
        self.hell = Regler(5, 100, 100, schritt=5, name=tr("Helligkeit"))
        self.richtung = Auswahl(RICHTUNGEN, 1)
        self.quelle = beschriftung("", "leise")
        self.zurueck = knopf(tr("Gerätespeicher benutzen"), "flach", lambda: self.m.licht_vom_geraet(self.key))

        self.k_farbe = Kasten(spalte(beschriftung(tr("Farbe"), "leise"), self.farbe, abstand=8))
        self.k_tempo = Kasten(spalte(beschriftung(tr("Tempo"), "leise"), self.tempo, abstand=4))
        self.k_hell = Kasten(spalte(beschriftung(tr("Helligkeit"), "leise"), self.hell, abstand=4))
        self.k_richtung = Kasten(spalte(beschriftung(tr("Richtung"), "leise"), self.richtung, abstand=6))
        self.extra = QVBoxLayout()
        self.extra.setSpacing(12)
        self.zurueck.setStyleSheet("padding-left: 0; padding-right: 0; border: 0;")
        self.herkunft = Kasten(zeile(self.quelle, self.zurueck, *(() if self.tastatur else (None,)), abstand=0))
        rechts = spalte(self.k_tempo, self.k_hell, self.k_richtung, self.extra, None, abstand=12)
        if self.tastatur:
            mitte = zeile(self.k_farbe, rechts, abstand=32)
            mitte.setStretch(1, 1)
            self.setLayout(spalte(zeile(self.zonen, self.effekt, None), mitte, None, abstand=14))
        else:
            self.setLayout(spalte(zeile(self.zonen, None), zeile(self.effekt, None), self.k_farbe, rechts, self.herkunft, None, abstand=18))

        self.zonen.gewaehlt.connect(self._zone)
        self.effekt.gewaehlt.connect(lambda e: self._aendern(effekt=e))
        self.farbe.gewaehlt.connect(self._farbe)
        self.tempo.bewegt.connect(lambda w: self._aendern(tempo=w))
        self.hell.bewegt.connect(lambda w: self._aendern(helligkeit=w))
        self.richtung.gewaehlt.connect(lambda w: self._aendern(richtung=w))

    def ziele(self):
        return self.alle if self.zone == "alle" else (self.zone,)

    def _zone(self, zone):
        self.zone = zone
        self.auffrischen()
        self.zone_neu.emit()

    def einzeln(self):
        return self.einzelne and self.m.licht(self.key).get("zonen", {}).get("primaer", {}).get("effekt") == "tasten"

    def _farbe(self, farbe):
        if self.einzeln() and self.zone != "logo":
            return  # Hier ist die Farbe der Pinsel, erst ein Klick auf eine Taste malt.
        aktuell = self.m.licht(self.key).get("zonen", {}).get(self.ziele()[0], {}).get("effekt")
        farbig = aktuell in ("statisch", "atmen", "druckwelle") and not self._gemischt()
        self._aendern(farbe=farbe, **({} if farbig else {"effekt": "statisch"}))

    def _gemischt(self):
        """Wahr, wenn bei „Alles“ das Logo etwas anderes tut als der Rest, zum Beispiel aus ist."""
        zonen = self.m.licht(self.key).get("zonen", {})
        haupt = zonen.get("primaer", {}).get("effekt")
        if self.zone != "alle" or not haupt or haupt == "eigen":
            return False
        # Ein Logo kann keine Welle und keine einzelnen Tasten, dafür nimmt es den nächstbesten Effekt.
        passt = (haupt, {"welle": "farbwechsel", "druckwelle": "statisch", "tasten": "statisch"}.get(haupt))
        return any(zonen.get(z, {}).get("effekt", haupt) not in passt for z in self.alle)

    def _aendern(self, **werte):
        ziele = self.ziele()
        verfuegbar = self.m.zustand(self.key).get("effekte", {})
        if werte.get("effekt") and self.zone == "alle":
            # Das Logo kann weniger Effekte als die Tasten.
            for z in ziele:
                e = werte["effekt"]
                if e != "tasten" and e not in verfuegbar.get(z, [e]):
                    e = "farbwechsel" if e == "welle" else "statisch"
                if e == "tasten" and z != "primaer":
                    e = "statisch"
                self.m.licht_aendern(self.key, (z,), **{"farbe": self.farbe.farbe(), **werte, "effekt": e})
            return
        if werte.get("effekt") in ("statisch", "atmen", "druckwelle"):
            werte.setdefault("farbe", self.farbe.farbe())
        self.m.licht_aendern(self.key, ziele, **werte)

    def auffrischen(self):
        licht = self.m.licht(self.key)
        zone = "primaer" if self.zone == "alle" else self.zone
        z = licht.get("zonen", {}).get(zone) or dict(STANDARD_LICHT)
        effekte = self.m.zustand(self.key).get("effekte", {}).get(zone) or ["aus", "statisch", "atmen", "farbwechsel"]
        folge = [e for e in EFFEKT_NAME if e in effekte]
        if self.einzelne and zone == "primaer":
            folge.append("tasten")
        self.effekt.punkte_setzen([(e, EFFEKT_NAME[e]) for e in folge])
        self.effekt.setzen(None if self._gemischt() else z["effekt"])
        e = z["effekt"]
        self.k_farbe.setVisible(True)
        if e in ("statisch", "atmen", "druckwelle") and z["farbe"] != self.farbe.farbe():
            self.farbe.setzen(z["farbe"])
        self.k_tempo.setVisible(e in ("atmen", "farbwechsel", "welle", "druckwelle"))
        self.k_hell.setVisible(e not in ("aus", "tasten", "eigen") and not self.regler)
        self.k_richtung.setVisible(e == "welle")
        self.tempo.setzen(z.get("tempo", 50))
        self.hell.setzen(z.get("helligkeit", 100))
        self.richtung.setzen(z.get("richtung", 1))
        eigen = self.m.werte(self.key).get("licht", {}).get("quelle") == "app"
        self.quelle.setText(tr("Dein Effekt „{}“ läuft   ").format(licht.get('eigen')) if e == "eigen" else
                            "" if eigen else tr("Leuchtet gerade aus dem Gerätespeicher"))
        self.zurueck.setVisible(eigen)
        self.setEnabled(self.m.verbunden(self.key))


class Optionentafel(QWidget):
    """Kleine Schalter und Regler, die ein Gerät zusätzlich anbietet."""

    def __init__(self, modell, schluessel):
        super().__init__()
        self.m, self.key, self.felder = modell, schluessel, {}
        self.inhalt = QVBoxLayout()
        self.inhalt.setSpacing(16)
        self.setLayout(spalte(self.inhalt, None))

    def _setzen(self, name, wert):
        bisher = {o["id"]: o.get("wert") for o in self.m.zustand(self.key).get("optionen", ())}
        self.m.konfig.vorher_merken(self.key, "optionen", bisher)
        self.m.werte(self.key).setdefault("optionen", {})[name] = wert
        self.m.geaendert()
        self.m.z.tun(self.key, name, lambda g: g.option(name, wert))

    def auffrischen(self):
        for o in self.m.zustand(self.key).get("optionen", ()):
            if o["id"] not in self.felder:
                if o["typ"] == "schalter":
                    f = Schalter(name=o["name"])
                    f.geschaltet.connect(lambda w, n=o["id"]: self._setzen(n, w))
                    self.inhalt.addLayout(zeile(f, beschriftung(o["name"]), None))
                else:
                    f = Regler(o["lo"], o["hi"], o["lo"], name=o["name"])
                    f.bewegt.connect(lambda w, n=o["id"]: self._setzen(n, w))
                    self.inhalt.addLayout(spalte(beschriftung(o["name"]), f, abstand=4))
                self.felder[o["id"]] = f
            self.felder[o["id"]].setzen(o.get("wert"))


class Geraeteseite(QWidget):
    def __init__(self, modell, schluessel):
        super().__init__()
        self.setObjectName("flaeche")
        self.m, self.key = modell, schluessel
        self.info = modell.info(schluessel)
        self.art, self.kann = self.info["art"], set(self.info["kann"])
        self.titel = beschriftung(self.info["kurz"], "titel")
        self.akku = Akku()
        self.status = beschriftung("", "leise")
        self.ins_geraet = knopf(tr("Im Gerät speichern"), klick=self._ins_geraet)
        self.ins_geraet.setToolTip(tr("Damit Licht, DPI und Tasten auch ohne die App gelten"))
        self.ins_geraet.setVisible("speicher" in self.kann)
        self.kopf = zeile(self.titel, self.akku, self.status, None, self.ins_geraet, abstand=14)
        self.kopf.setContentsMargins(36, 0, 28 if self.art == "tastatur" else 0, 0)
        self.bild = bilder.GeraeteBild(self.info)
        self.reiter = Auswahl(reiter=True)
        self.stapel = QStackedWidget()
        self.reiter.gewaehlt.connect(self._reiter)
        self._seiten = {}

    def seite(self, schluessel, text, widget):
        self._seiten[schluessel] = self.stapel.addWidget(rolle(widget))
        self.reiter.punkte_setzen(self.reiter._punkte + [(schluessel, text)])
        if self.reiter.wert() is None:
            self.reiter.setzen(schluessel)

    def _ins_geraet(self):
        from .speicherdialog import SpeicherDialog
        SpeicherDialog(self, self.m, self.key).exec()

    def schlaf_kasten(self, hinweis):
        """Auswahl, nach wie vielen Minuten ohne Benutzung das Gerät ausgeht, oder nie."""
        self.schlaf = Auswahl([(0, tr("Nie")), (1, "1 min"), (2, "2 min"), (5, "5 min"), (10, "10 min"),
                               (15, "15 min"), (30, "30 min"), (60, tr("1 Std"))])
        self.schlaf.gewaehlt.connect(self._schlafzeit)
        self.k_schlaf = Kasten(spalte(beschriftung(tr("Ausschalten nach"), "abschnitt"), zeile(self.schlaf, None),
                                      beschriftung(hinweis, "leise", True), abstand=4))
        self.k_schlaf.setVisible("schlafzeit" in self.kann)
        return self.k_schlaf

    def _schlafzeit(self, minuten):
        self.m.setzen(self.key, schlafzeit=minuten)
        self.m.z.tun(self.key, "schlafzeit", lambda g: g.schlafzeit(minuten))

    def schlaf_auffrischen(self):
        if hasattr(self, "schlaf"):
            z, w = self.m.zustand(self.key), self.m.werte(self.key)
            self.schlaf.setzen(w.get("schlafzeit", z.get("schlafzeit")))
            self.k_schlaf.setEnabled(bool(z))

    def optionen_dazu(self):
        self.optionen = Optionentafel(self.m, self.key) if "optionen" in self.kann else None
        if self.optionen:
            self.seite("optionen", tr("Mehr"), self.optionen)

    def gedrueckt(self, name, unten):
        pass

    def _reiter(self, schluessel):
        self.stapel.setCurrentIndex(self._seiten[schluessel])
        self.auffrischen()

    def auffrischen(self):
        da, zustand = self.m.verbunden(self.key), self.m.zustand(self.key)
        self.ins_geraet.setEnabled(da)
        if getattr(self, "optionen", None):
            self.optionen.auffrischen()
        self.akku.setzen(zustand.get("akku"))
        akku = zustand.get("akku") or {}
        self.status.setText(tr("Nicht verbunden") if not da else tr("Voll geladen") if akku.get("voll") else tr("Lädt") if akku.get("laedt") else "")
        self.bild.licht = self.m.licht(self.key) if da else {}
        self.bild.auffrischen()


class Mausseite(Geraeteseite):
    def __init__(self, modell, schluessel):
        super().__init__(modell, schluessel)
        # Nur die gezeichnete G502 hat Namen für ihre Tasten, sonst zählen wir durch.
        self.eigenes_bild = self.bild.zeichner is bilder.MausZeichner
        self.knopfzahl = self.info.get("knoepfe", 0) if "knoepfe" in self.kann else 0
        self.reihenfolge = (3, 11, 10, 9, 8, 7, 6, 5, 4) if self.eigenes_bild else tuple(range(3, self.knopfzahl + 1))
        self.wahl = 6 if self.eigenes_bild else 3
        self.schalter = Schalter(name=tr("Tasten über die App steuern"))
        self.schalter.geschaltet.connect(lambda an: self.m.software(self.key, an))
        self.hinweis = beschriftung("", "leise", True)
        self.hinweis.setMinimumHeight(56)
        self.hinweis.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.bild.setMinimumSize(250, 340)
        links = QWidget()
        links.setFixedWidth(350)
        unter = Kasten(spalte(zeile(self.schalter, beschriftung(tr("App steuert die Tasten")), None), self.hinweis))
        unter.layout().setContentsMargins(36, 0, 10, 0)
        unter.setVisible("software" in self.kann)
        ls = spalte(self.bild, unter, abstand=0)
        ls.setStretch(0, 1)
        links.setLayout(ls)

        # Empfindlichkeit
        self.dpi_zahl = beschriftung("")
        self.dpi_zahl.setFont(stil.schrift(64, 300, zahl=True))
        self.dpi_zahl.setStyleSheet("font-family: 'Noto Sans Display'; font-size: 64px; font-weight: 300;")
        self.dpi = Regler(100, 25600, 1000, schritt=50, log=True, name="DPI")
        self.dpi.bewegt.connect(self._dpi)
        self.stufen = QHBoxLayout()
        self.stufen.setSpacing(8)
        self.raten = Auswahl()
        self.raten.gewaehlt.connect(self._rate)
        self.shift = Zahlfeld()
        self.shift.setRange(100, 25600)
        self.shift.setSingleStep(50)
        self.shift.setFixedWidth(84)
        self.shift.editingFinished.connect(lambda: self.m.setzen(self.key, shift_dpi=self.shift.value()))
        self.stufe_neu = knopf(tr("Stufe hinzufügen"), "flach", self._stufe_dazu)
        self.k_software = Kasten(spalte(
            zeile(beschriftung(tr("Stufen"), "abschnitt"), None, self.stufe_neu),
            beschriftung(tr("Zwischen diesen Werten springen die DPI-Tasten."), "leise"),
            self.stufen,
            zeile(beschriftung(tr("DPI-Shift, solange die Taste gehalten wird")), self.shift, None),
            abstand=10))
        self.k_rate = Kasten(spalte(Kasten(QVBoxLayout()), beschriftung(tr("Abtastrate"), "abschnitt"), zeile(self.raten, None), abstand=10))
        self.k_software.setVisible("knoepfe" in self.kann)
        self.k_rate.setVisible("rate" in self.kann)
        e = QWidget()
        e.setLayout(spalte(zeile(self.dpi_zahl, beschriftung("DPI", "leise"), None, abstand=8), self.dpi,
                           Kasten(QVBoxLayout()), self.k_software, self.k_rate, None, abstand=8))
        if "dpi" in self.kann:
            self.seite("dpi", tr("Empfindlichkeit"), e)

        # Tasten
        self.liste = Belegungsliste()
        self.liste.gewaehlt.connect(self._knopf)
        self.editor = AktionsEditor(FUER_MAUS, self.m.konfig)
        self.editor.geaendert.connect(self._belegen)
        t = QWidget()
        t.setLayout(spalte(self.liste, self.editor, None, abstand=18))
        if self.knopfzahl:
            self.seite("tasten", tr("Tasten"), t)
        self._halten = (e, t)  # Ohne Reiter gehören sie niemandem und würden sonst weggeräumt.

        # Licht
        self.licht = Lichttafel(modell, schluessel) if "licht" in self.kann else None
        if self.licht:
            self.seite("licht", tr("Licht"), self.licht)
        schlaf = self.schlaf_kasten(tr("So lange ohne Bewegung, dann geht die Maus aus. Eine Bewegung weckt sie wieder. "
                                       "Die Maus übernimmt die Zeit mit „Im Gerät speichern“."))
        if self.licht:
            self.licht.extra.addWidget(schlaf)
        else:
            e.layout().insertWidget(e.layout().count() - 1, schlaf)
        self.optionen_dazu()

        rechts = spalte(zeile(self.reiter, None), self.stapel, abstand=18)
        haupt = zeile(links, rechts, abstand=20)
        haupt.setStretch(1, 1)
        l = spalte(self.kopf, haupt, abstand=14)
        l.setStretch(1, 1)
        l.setContentsMargins(0, 28, 28, 24)
        self.setLayout(l)
        self.bild.waehlbar = set(range(3, 12))
        self.bild.angeklickt.connect(self._knopf)
        self._stufen_stand = None

    def _dpi(self, wert):
        self.dpi_zahl.setText(str(wert))
        self.m.z.dpi_setzen(self.key, wert)
        self.m.geaendert()

    def _rate(self, hz):
        def f(g):
            g.rate_wunsch = hz
            if g.zustand.get("software") or "software" not in g.kann:
                g.rate_anpassen()  # Sonst bestimmt der Gerätespeicher, gemerkt ist sie trotzdem.
        self.m.setzen(self.key, hz=hz)
        self.m.z.tun(self.key, "rate", f)

    def _knopfname(self, nr):
        return bilder.M_NAME[nr] if self.eigenes_bild else {3: tr("Mausrad drücken"), 4: tr("Zurück"), 5: tr("Vor")}.get(nr, tr("Taste {}").format(nr))

    def _stufen_bauen(self, stufen, bearbeitbar):
        stand = (tuple(stufen), bearbeitbar)
        if stand == self._stufen_stand:
            return
        self._stufen_stand = stand
        leeren(self.stufen)

        speichern = self._stufen_speichern
        for i, s in enumerate(stufen):
            feld = Zahlfeld()
            feld.setRange(100, 25600)
            feld.setSingleStep(50)
            feld.setValue(s)
            feld.setFixedWidth(76)
            feld.setAccessibleName(tr("Stufe {}").format(i + 1))
            feld.editingFinished.connect(
                lambda f=feld, i=i: f.value() != stufen[i] and speichern(stufen[:i] + [round(f.value() / 50) * 50] + stufen[i + 1:]))
            weg = knopf("×", "flach", lambda i=i: speichern(stufen[:i] + stufen[i + 1:]))
            weg.setStyleSheet("padding: 4px 6px;")
            weg.setToolTip(tr("Stufe entfernen"))
            weg.setVisible(len(stufen) > 1)
            self.stufen.addLayout(zeile(feld, weg, abstand=0))
        self.stufen.addStretch()
        self.stufe_neu.setVisible(len(stufen) < 5)

    def _stufen_speichern(self, neu):
        self.m.setzen(self.key, stufen=sorted(set(neu)))
        self.auffrischen()

    def _stufe_dazu(self):
        stufen = sorted(self.m.z.stufen(self.key))
        self._stufen_speichern(stufen + [min(25600, stufen[-1] + 800)])

    def _knopf(self, nr):
        self.wahl = nr
        self.auffrischen()

    def _belegen(self, aktion):
        self.m.werte(self.key).setdefault("knoepfe", {})[str(self.wahl)] = aktion
        self.m.geaendert()
        werte = self.m.werte(self.key)
        self.m.z.tun(self.key, "knoepfe", lambda g: g.knoepfe_setzen(werte) if werte.get("software") else None)
        self._liste()

    def _liste(self):
        belegung = self.m.werte(self.key).get("knoepfe", {})
        zeilen = []
        vorgabe = self.m.zustand(self.key).get("vorgabe", {})
        for nr in self.reihenfolge:
            a = belegung.get(str(nr))
            zeilen.append((nr, self._knopfname(nr), aktionen.beschreiben(a, vorgabe.get(nr)),
                           bool(a and a["typ"] != "standard")))
        self.liste.setzen(zeilen, self.wahl)

    def auffrischen(self):
        super().auffrischen()
        z, w = self.m.zustand(self.key), self.m.werte(self.key)
        da, software = bool(z), bool(w.get("software"))
        self.schalter.setzen(software)
        self.schalter.setEnabled(da)
        self.hinweis.setText(tr("Eigene Belegung, DPI-Stufen und Abtastrate gelten, solange {} läuft.").format(NAME) if software else
                             tr("Aus: Tasten, Stufen und Abtastrate kommen aus dem Speicher der Maus."))
        dpi = z.get("dpi", w.get("dpi", 1000))
        self.dpi.setEnabled(da)
        self.dpi.marken = sorted(self.m.z.stufen(self.key))
        self.dpi.setzen(dpi)
        if not self.dpi._zieht:
            self.dpi_zahl.setText(str(dpi))
        self.k_software.setEnabled(da and software)
        self._stufen_bauen(sorted(self.m.z.stufen(self.key)), software)
        self.raten.punkte_setzen([(hz, f"{hz} Hz") for hz in self.info.get("raten", ())])
        self.raten.setzen(z.get("rate"))
        # Ohne Onboard-Speicher lässt sich die Rate immer ändern.
        self.k_rate.setEnabled(da and (software or "software" not in self.kann))
        if not self.shift.hasFocus():
            self.shift.setValue(w.get("shift_dpi", z.get("shift_dpi", 400)))
        tasten = self.reiter.wert() == "tasten"
        self.bild.klickbar = tasten and software
        self.bild.marke = self.wahl if tasten else None
        self.liste.setEnabled(software)
        self.editor.setEnabled(software)
        self._liste()
        self.editor.setzen(self._knopfname(self.wahl), w.get("knoepfe", {}).get(str(self.wahl)), z.get("vorgabe", {}).get(self.wahl))
        if self.licht:
            self.licht.auffrischen()
        self.schlaf_auffrischen()

    def gedrueckt(self, name, unten):
        if name.isdigit():
            for menge in (self.bild.unten, self.liste.unten):
                (menge.add if unten else menge.discard)(int(name))
            self.bild.update()
            self.liste.update()


class GTastenTafel(QWidget):
    """Belegung der G-Tasten, bei der Tastatur mit drei Bänken."""

    def __init__(self, modell, schluessel):
        super().__init__()
        info = modell.info(schluessel)
        self.m, self.key, self.anzahl, art = modell, schluessel, info.get("gtasten", 0), info["art"]
        self.tastatur = art == "tastatur"
        self.mit_baenken = self.tastatur and "baenke" in info["kann"]
        self.wahl = "G1"
        self.schalter = Schalter(name=tr("G-Tasten über die App steuern"))
        self.schalter.geschaltet.connect(lambda an: self.m.software(self.key, an))
        self.hinweis = beschriftung("", "leise", True)
        self.baenke = Auswahl([(b, b) for b in ("M1", "M2", "M3")], "M1")
        self.baenke.gewaehlt.connect(self._bank)
        self.baenke.setVisible(self.mit_baenken)
        self.liste = Belegungsliste()
        self.liste.gewaehlt.connect(self.waehlen)
        self.editor = AktionsEditor((["standard"] if art == "tastatur" else []) + FUER_GTASTEN, self.m.konfig)
        self.editor.geaendert.connect(self._belegen)
        kopf = zeile(self.schalter, beschriftung(tr("App steuert die G-Tasten")), None, self.baenke)
        unten = zeile(self.liste, self.editor, abstand=36) if art == "tastatur" else spalte(self.liste, self.editor, abstand=18)
        if art == "tastatur":
            unten.setStretch(0, 4)
            unten.setStretch(1, 5)
            unten.setAlignment(self.liste, Qt.AlignmentFlag.AlignTop)
            unten.setAlignment(self.editor, Qt.AlignmentFlag.AlignTop)
        self.setLayout(spalte(kopf, self.hinweis, unten, None, abstand=14))

    def _belegung(self):
        g = self.m.werte(self.key).setdefault("gtasten", {})
        return g.setdefault(self.m.werte(self.key).get("bank", "M1"), {}) if self.tastatur else g

    def _bank(self, bank):
        self.m.setzen(self.key, bank=bank)
        self.m.z.tun(self.key, "bank", lambda g: g.bank_leuchten(bank) if self.m.werte(self.key).get("software") else None)

    def waehlen(self, name):
        self.wahl = name
        self.auffrischen()

    def _belegen(self, aktion):
        self._belegung()[self.wahl] = aktion
        self.m.geaendert()

    def auffrischen(self):
        w = self.m.werte(self.key)
        an, da = bool(w.get("software")), self.m.verbunden(self.key)
        self.schalter.setzen(an)
        self.schalter.setEnabled(da)
        self.baenke.setzen(w.get("bank", "M1"))
        for t in (self.baenke, self.liste, self.editor):
            t.setEnabled(an and da)
        wo = tr("der Tastatur") if self.tastatur else tr("des Headsets")
        text = tr("Die Belegung gilt, solange {} läuft.").format(NAME)
        if self.mit_baenken:
            text += tr(" Mit M1, M2 und M3 wechselst du zwischen drei Belegungen.")
        self.hinweis.setText(text if an else tr("Aus: Die G-Tasten machen, was im Speicher {} steht.").format(wo))
        b = self._belegung()
        vorgabe = self.m.zustand(self.key).get("vorgabe", {})
        zeilen = []
        for i in range(1, self.anzahl + 1):
            name = f"G{i}"
            text = aktionen.beschreiben(b.get(name) or {"typ": "standard" if vorgabe else "aus"}, vorgabe.get(name))
            zeilen.append((name, name, text, b.get(name, {}).get("typ", "standard") != "standard"))
        self.liste.setzen(zeilen, self.wahl)
        self.editor.setzen(self.wahl, b.get(self.wahl), vorgabe.get(self.wahl))

    def gedrueckt(self, name, unten):
        (self.liste.unten.add if unten else self.liste.unten.discard)(name)
        self.liste.update()


class Tastaturseite(Geraeteseite):
    effekte = Signal()  # Zur Seite mit den eigenen Effekten
    SPERRBAR = {"Super": [0xE3, 0xE7], tr("Feststelltaste"): [0x39], tr("Menü"): [0x65], tr("Alt links"): [0xE2], "Tab": [0x2B], "Num": [0x53]}

    def __init__(self, modell, schluessel):
        super().__init__(modell, schluessel)
        self.bild.setMinimumHeight(250)
        self.bild.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.licht = Lichttafel(modell, self.key)
        self.licht.farbe.gewaehlt.connect(lambda _: self._hinweis())
        self.hell = Regler(0, len(HELLIGKEITEN) - 1, 1, marken=range(len(HELLIGKEITEN)), name=tr("Helligkeit der Tastatur"))
        self.hell.bewegt.connect(self._helligkeit)
        self.k_hell = Kasten(spalte(beschriftung(tr("Helligkeit der Tastatur"), "leise"), self.hell, abstand=4))
        self.k_hell.setVisible("helligkeit" in self.kann)
        self.licht.extra.addWidget(self.k_hell)
        self.licht.extra.addWidget(self.schlaf_kasten(
            tr("So lange ohne Tastendruck, dann geht das Licht aus. Beim nächsten Tastendruck geht es wieder an.")))
        gruppen = QGridLayout()
        gruppen.setSpacing(8)
        for i, (name, codes) in enumerate(self.bild.plan.gruppen.items()):
            gruppen.addWidget(knopf(name, klick=lambda c=codes: self._malen(c)), i // 4, i % 4)
        self.k_gruppen = Kasten(spalte(
            beschriftung(tr("Farbe wählen, dann oben über Tasten ziehen oder eine Gruppe färben:"), "leise", True), gruppen, abstand=8))
        self.licht.extra.addWidget(self.k_gruppen)
        if "licht" in self.kann:
            self.seite("licht", tr("Licht"), self.licht)
        self.gtasten = GTastenTafel(modell, schluessel) if "gtasten" in self.kann else None
        if self.gtasten:
            self.seite("gtasten", tr("G-Tasten"), self.gtasten)

        self.spiel = Schalter(name=tr("Spielmodus"))
        self.spiel.geschaltet.connect(lambda an: self._sperren(spielmodus=an))
        self.sperrknoepfe = {}
        reihe = QHBoxLayout()
        reihe.setSpacing(8)
        from .aktionsfeld import Umschalttaste
        for name, codes in self.SPERRBAR.items():
            k = Umschalttaste(name, False)
            k.clicked.connect(lambda an, c=codes: self._sperrliste(c, an))
            self.sperrknoepfe[name] = k
            reihe.addWidget(k)
        reihe.addStretch()
        self.raten = Auswahl()
        self.raten.gewaehlt.connect(self._rate)
        self.k_rate = Kasten(spalte(beschriftung(tr("Abtastrate"), "abschnitt"),
                                    beschriftung(tr("Einstellbar, wenn die App Licht oder G-Tasten steuert."), "leise"),
                                    zeile(self.raten, None)))
        s = QWidget()
        s.setLayout(spalte(zeile(self.spiel, beschriftung(tr("Störende Tasten beim Spielen sperren")), None), reihe,
                           Kasten(QVBoxLayout()), self.k_rate, None, abstand=14))
        self.k_rate.setVisible("rate" in self.kann)
        if "sperren" in self.kann or "rate" in self.kann:
            self.seite("spiel", tr("Spielmodus"), s)
        self._halten = (s,)
        self.optionen_dazu()
        if "tastenlicht" in self.kann:
            self.reiter.punkte_setzen(self.reiter._punkte + [("effekte", tr("Effekte & Code"))])

        unter = spalte(zeile(self.reiter, None, self.licht.herkunft), self.stapel, abstand=12)
        unter.setContentsMargins(36, 0, 28, 0)
        l = spalte(self.kopf, self.bild, unter, abstand=10)
        l.setStretch(1, 5)
        l.setStretch(2, 4)
        l.setContentsMargins(0, 28, 0, 16)
        self.setLayout(l)
        self.bild.gemalt.connect(lambda code: self._malen([code]))
        self.bild.angeklickt.connect(lambda code: self.gtasten and (self.gtasten.waehlen(f"G{code - 179}") or self.auffrischen()))

    def _reiter(self, schluessel):
        if schluessel == "effekte":  # Führt auf eine eigene Seite, hier bleibt der alte Reiter stehen.
            offen = next(s for s, i in self._seiten.items() if i == self.stapel.currentIndex())
            self.reiter.setzen(offen)
            self.effekte.emit()
        else:
            super()._reiter(schluessel)

    def _hinweis(self):
        self.bild.update()

    def _malen(self, codes):
        farbe = self.licht.farbe.farbe()
        if 47 in codes:
            codes = codes + [46]  # ISO und ANSI melden die Taste neben Enter unterschiedlich
        self.m.licht_aendern(self.key, (), tasten={str(c): farbe for c in codes})

    def _helligkeit(self, i):
        wert = HELLIGKEITEN[i]
        self.m.setzen(self.key, helligkeit=wert)
        self.m.z.tun(self.key, "helligkeit", lambda g: g.helligkeit(wert))

    def _rate(self, hz):
        def f(g):
            g.rate_wunsch = hz
            if g.zustand.get("software") or "software" not in g.kann:
                g.rate_anpassen()  # Sonst bestimmt der Gerätespeicher, gemerkt ist sie trotzdem.
        self.m.setzen(self.key, hz=hz)
        self.m.z.tun(self.key, "rate", f)

    def _sperrliste(self, codes, an):
        liste = [c for c in self.m.werte(self.key).get("gesperrt", [0xE3, 0xE7]) if c not in codes]
        self._sperren(gesperrt=liste + (codes if an else []))

    def _sperren(self, **werte):
        w = self.m.werte(self.key)
        w.setdefault("gesperrt", [0xE3, 0xE7])
        self.m.setzen(self.key, **werte)
        sperre = list(w["gesperrt"]) if w.get("spielmodus") else []
        self.m.z.tun(self.key, "sperren", lambda g: g.tasten_sperren(sperre))

    def auffrischen(self):
        super().auffrischen()
        z, w = self.m.zustand(self.key), self.m.werte(self.key)
        da, wo = bool(z), self.reiter.wert()
        stand = z.get("helligkeit", 100)
        self.bild.dimmen = 0.6 + 0.4 * stand / 100 if stand else 0.0
        self.bild.bank = w.get("bank", "M1") if w.get("software") else None
        einzeln = self.licht.einzeln()
        self.licht.herkunft.setVisible(da and wo == "licht")
        self.bild.malbar = da and wo == "licht" and einzeln
        self.bild.klickbar = da and wo == "gtasten" and bool(w.get("software"))
        self.bild.waehlbar = set(range(180, 189)) if self.bild.klickbar else None
        self.bild.marke = 179 + int(self.gtasten.wahl[1:]) if self.bild.klickbar and self.gtasten else None
        gesperrt = w.get("gesperrt", [0xE3, 0xE7])
        self.bild.gesperrt = {c - 3 if c < 0xE0 else c - 120 for c in gesperrt} if w.get("spielmodus") else ()
        self.licht.auffrischen()
        self.k_gruppen.setVisible(einzeln and self.licht.zone != "logo")
        self.hell.setzen(min(range(len(HELLIGKEITEN)), key=lambda i: abs(HELLIGKEITEN[i] - stand)))
        self.schlaf_auffrischen()
        if self.gtasten:
            self.gtasten.auffrischen()
        self.spiel.setzen(w.get("spielmodus", False))
        self.spiel.setEnabled(da)
        for name, codes in self.SPERRBAR.items():
            self.sperrknoepfe[name].setChecked(codes[0] in gesperrt)
            self.sperrknoepfe[name].setEnabled(da)
        self.raten.punkte_setzen([(hz, f"{hz} Hz") for hz in self.info.get("raten", ())])
        self.raten.setzen(z.get("rate"))
        self.k_rate.setEnabled(da and bool(z.get("software")))

    def gedrueckt(self, name, unten):
        if self.gtasten:
            self.gtasten.gedrueckt(name, unten)
        if name.startswith("G"):
            (self.bild.unten.add if unten else self.bild.unten.discard)(179 + int(name[1:]))
            self.bild.update()


class Headsetseite(Geraeteseite):
    def __init__(self, modell, schluessel):
        super().__init__(modell, schluessel)
        self.bild.setMinimumSize(280, 300)
        links = QWidget()
        links.setFixedWidth(380)
        self.hinweis = beschriftung(tr("Das Headset ist aus. Schalte es ein, dann erscheint es hier von selbst."), "leise", True)
        unter = spalte(self.hinweis)
        unter.setContentsMargins(36, 0, 10, 0)
        ls = spalte(self.bild, unter)
        ls.setStretch(0, 1)
        links.setLayout(ls)

        self.freq = self.info.get("eq_freq") or list(KLANG_FREQ)
        self.eq = Equalizer()
        self.eq.setzen([0] * len(self.freq), self.freq)
        self.eq.bewegt.connect(self._eq)
        self.vorlagen = Auswahl([(n, n) for n in KLANG])
        self.vorlagen.gewaehlt.connect(lambda n: self._eq(klangkurve(n, self.freq)))
        self.nebenton = Regler(0, 100, 0, name=tr("Nebenton"))
        self.nebenton.bewegt.connect(lambda w: self._wert("nebenton", w))
        self.nebenton_zahl = beschriftung("", "wert")
        self.raumschalter = Schalter(name=tr("7.1-Raumklang"))
        self.raumschalter.geschaltet.connect(lambda an: self._wert("raumklang", an))
        self.auto = Auswahl([(0, tr("Nie")), (5, "5 min"), (10, "10 min"), (15, "15 min"), (30, "30 min"), (60, tr("1 Std"))])
        self.auto.gewaehlt.connect(lambda w: self._wert("autoaus", w))
        teile = []
        if "eq" in self.kann:
            teile += [zeile(self.vorlagen, None), self.eq]
        if "raumklang" in self.kann:
            teile += [zeile(beschriftung(tr("7.1-Raumklang"), "abschnitt"), None, self.raumschalter),
                      beschriftung(tr("Spiele und Filme mit 7.1-Ton klingen räumlich. Das Headset bekommt Stereo, "
                                      "die Richtungen rechnet PipeWire auf dem PC, wie G HUB unter Windows."), "leise", True)]
        if "nebenton" in self.kann:
            teile += [zeile(beschriftung(tr("Nebenton"), "abschnitt"), None, self.nebenton_zahl),
                      beschriftung(tr("Wie laut du dich selbst über das Mikrofon hörst."), "leise"), self.nebenton]
        if "autoaus" in self.kann:
            teile += [zeile(beschriftung(tr("Automatisch ausschalten"), "abschnitt"), None), zeile(self.auto, None)]
        self.k_klang = QWidget()
        self.k_klang.setLayout(spalte(
            *teile, None, abstand=12))
        if teile:
            self.seite("klang", tr("Klang"), self.k_klang)
        self.licht = Lichttafel(modell, schluessel) if "licht" in self.kann else None
        if self.licht:
            self.seite("licht", tr("Licht"), self.licht)
        self.gtasten = GTastenTafel(modell, schluessel) if "gtasten" in self.kann else None
        if self.gtasten:
            self.seite("gtasten", tr("G-Tasten"), self.gtasten)
        self.optionen_dazu()

        rechts = spalte(zeile(self.reiter, None), self.stapel, abstand=18)
        haupt = zeile(links, rechts, abstand=8)
        haupt.setStretch(1, 1)
        l = spalte(self.kopf, haupt, abstand=14)
        l.setStretch(1, 1)
        l.setContentsMargins(0, 28, 28, 24)
        self.setLayout(l)

    def _eq(self, werte):
        werte = list(werte)
        self.eq.setzen(werte)
        self.m.setzen(self.key, eq=werte)
        self.m.z.tun(self.key, "eq", lambda g: g.equalizer(werte))

    def _wert(self, name, wert):
        self.m.setzen(self.key, **{name: wert})
        self.m.z.tun(self.key, name, lambda g: getattr(g, name)(wert))

    def auffrischen(self):
        super().auffrischen()
        z, w = self.m.zustand(self.key), self.m.werte(self.key)
        da = bool(z)
        self.hinweis.setVisible(not da)
        self.k_klang.setEnabled(da)
        werte = z.get("eq") or w.get("eq") or []
        werte = werte if len(werte) == len(self.freq) else [0] * len(self.freq)
        self.eq.setzen(werte, z.get("eq_freq"), z.get("eq_bereich"))
        self.vorlagen.setzen(next((n for n in KLANG if klangkurve(n, self.freq) == list(werte)), None))
        self.raumschalter.setzen(z.get("raumklang", w.get("raumklang", False)))
        self.nebenton.setzen(z.get("nebenton", w.get("nebenton", 0)))
        self.nebenton_zahl.setText(tr("Aus") if not self.nebenton.wert() else f"{self.nebenton.wert()} %")
        self.auto.setzen(z.get("autoaus", w.get("autoaus")))
        for teil in (self.licht, self.gtasten):
            if teil:
                teil.auffrischen()

    def gedrueckt(self, name, unten):
        if self.gtasten:
            self.gtasten.gedrueckt(name, unten)


class Sonstigesseite(Geraeteseite):
    """Lautsprecher, Mauspads und was sonst HID++ spricht."""

    def __init__(self, modell, schluessel):
        super().__init__(modell, schluessel)
        self.bild.setFixedWidth(360)
        self.licht = Lichttafel(modell, schluessel) if "licht" in self.kann else None
        if self.licht:
            self.seite("licht", tr("Licht"), self.licht)
        self.optionen_dazu()
        if not self._seiten:
            leer = QWidget()
            leer.setLayout(spalte(beschriftung(tr("Dieses Gerät zeigt nur seinen Akkustand, einstellen lässt sich hier nichts."), "leise", True), None))
            self.seite("info", "Info", leer)
        haupt = zeile(self.bild, spalte(zeile(self.reiter, None), self.stapel, abstand=18), abstand=10)
        haupt.setStretch(1, 1)
        l = spalte(self.kopf, haupt, abstand=14)
        l.setStretch(1, 1)
        l.setContentsMargins(0, 28, 28, 24)
        self.setLayout(l)

    def auffrischen(self):
        super().auffrischen()
        if self.licht:
            self.licht.auffrischen()


class Balken(QWidget):
    """Senkrechte Anzeige für ein Pedal."""

    def __init__(self, name):
        super().__init__()
        self.name, self.wert = name, 0.0
        self.setFixedSize(64, 168)

    def setzen(self, wert):
        self.wert = wert
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(20, 2, 24, 138)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(stil.FLAECHE2)
        p.drawRoundedRect(r, 6, 6)
        h = r.height() * max(0.0, min(1.0, self.wert))
        if h > 1:
            p.setBrush(stil.AKZENT)
            p.drawRoundedRect(QRectF(r.left(), r.bottom() - h, r.width(), h), min(6, h / 2), min(6, h / 2))
        p.setFont(stil.schrift(13))
        p.setPen(stil.LEISE)
        p.drawText(QRectF(0, 146, 64, 20), Qt.AlignmentFlag.AlignCenter, self.name)


class Lenkradseite(Geraeteseite):
    WINKEL = (180, 270, 360, 540, 720, 900, 1080)

    def __init__(self, modell, schluessel):
        super().__init__(modell, schluessel)
        self.groesster, self._laedt = self.info.get("groesster", 900), False
        self.akku.hide()  # Lenkräder haben keinen, sonst bleibt vor dem Treiber eine Lücke.
        self.bild.setMinimumSize(320, 320)
        self.grad = beschriftung("0°")
        self.grad.setStyleSheet("font-family: 'Noto Sans Display'; font-size: 34px; font-weight: 300;")
        self.grad.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.balken = {n: Balken(t) for n, t in (("kupplung", tr("Kupplung")), ("bremse", tr("Bremse")), ("gas", tr("Gas")))}
        self.knopf = beschriftung(tr("Drück einen Knopf am Lenkrad, um ihn zu testen."), "leise")
        self.knopf.setAlignment(Qt.AlignmentFlag.AlignCenter)
        links = QWidget()
        links.setFixedWidth(380)
        ls = spalte(self.bild, self.grad, zeile(None, *self.balken.values(), None, abstand=18), self.knopf, abstand=10)
        ls.setStretch(0, 1)
        links.setLayout(ls)

        self.winkel_zahl = Zahlfeld()
        self.winkel_zahl.setRange(40, self.groesster)
        self.winkel_zahl.setSuffix("°")
        self.winkel_zahl.setFixedWidth(84)
        self.winkel_zahl.setKeyboardTracking(False)
        self.winkel_zahl.setAccessibleName(tr("Lenkwinkel in Grad"))
        self.winkel_zahl.valueChanged.connect(self._winkel)
        self.winkel = Regler(40, self.groesster, self.groesster, schritt=5, name=tr("Lenkwinkel"))
        self.winkel.bewegt.connect(self._winkel)
        self.schnell = Auswahl([(w, f"{w}°") for w in self.WINKEL if w <= self.groesster])
        self.schnell.gewaehlt.connect(self._winkel)
        self.kraft_zahl, self.mitte_zahl = beschriftung("", "wert"), beschriftung("", "wert")
        self.kraft = Regler(0, 100, 100, schritt=5, name=tr("Kraft"))
        self.kraft.bewegt.connect(lambda w: self._wert("kraft", w))
        self.mitte = Regler(0, 100, 0, schritt=5, name=tr("Zentrierung"))
        self.mitte.bewegt.connect(lambda w: self._wert("zentrierung", w))
        self.pedale = Schalter(name=tr("Gas und Bremse als eine Achse"))
        self.pedale.geschaltet.connect(lambda an: self._wert("pedale", an, "pedale_zusammen"))
        self.zugriff = Kasten(spalte(
            beschriftung(tr("Zum Ändern fehlt noch der Zugriff"), "abschnitt"),
            beschriftung(tr("Linux erlaubt das zuerst nur dem Administrator. Einmal einrichten genügt, dafür fragt dein System nach deinem "
                         "Passwort."), "leise", True), zeile(knopf(tr("Zugriff einrichten"), "haupt", self._zugriff), None), abstand=8))
        teile = [self.zugriff]
        if "winkel" in self.kann:
            teile += [zeile(beschriftung(tr("Lenkwinkel"), "abschnitt"), None, self.winkel_zahl),
                      beschriftung(tr("Wie weit du das Rad von ganz links bis ganz rechts drehst. Tipp jeden Wert ein, zum Beispiel 280. Er gehört "
                                   "zum Profil, jedes Spiel kann also seinen eigenen haben."), "leise", True), self.winkel, zeile(self.schnell, None)]
        self.versatz, self.mitte_weg = beschriftung("", "wert"), knopf(tr("Zurücksetzen"), "flach", lambda: self.m.z.tun(self.key, "mitte", lambda g: g.mitte_zurueck()))
        self.mitte_hinweis = beschriftung(tr("Die Rückstellung zieht weiter zu der Mitte, die sich das Rad selbst gemerkt hat. Steck das Lenkrad kurz aus und "
                                             "wieder ein, dann sucht es sie neu."), "leise", True)
        if "mitte" in self.kann:
            teile += [zeile(beschriftung(tr("Mitte"), "abschnitt"), None, self.versatz),
                      beschriftung(tr("Steht das Rad gerade, aber die Anzeige links nicht auf 0°? Halt es gerade und klick hier. Das gilt, bis du das Rad "
                                      "aussteckst. Ein laufendes Spiel musst du neu starten."), "leise", True),
                      zeile(knopf(tr("Hier ist die Mitte"), klick=lambda: self.m.z.tun(self.key, "mitte", lambda g: g.mitte_setzen())), self.mitte_weg, None),
                      self.mitte_hinweis]
        if "kraft" in self.kann:
            teile += [zeile(beschriftung(tr("Kraft"), "abschnitt"), None, self.kraft_zahl), self.kraft]
        if "zentrierung" in self.kann:
            teile += [zeile(beschriftung(tr("Rückstellung zur Mitte"), "abschnitt"), None, self.mitte_zahl),
                      beschriftung(tr("Zieht das Rad auch ohne Spiel in die Mitte. Die meisten Spiele machen das selbst."), "leise", True), self.mitte]
        self.stufen = {}
        for name, text, erklaerung in (("feder", tr("Feder"), tr("Wie stark Spiele das Rad zur Mitte ziehen dürfen.")),
                                       ("daempfung", tr("Dämpfung"), tr("Bremst schnelle Bewegungen, das Rad fühlt sich schwerer an.")),
                                       ("reibung", tr("Reibung"), tr("Gleichmäßiger Widerstand beim Drehen."))):
            if name in self.kann:
                regler, zahl = Regler(0, 100, 0, schritt=5, name=text), beschriftung("", "wert")
                regler.bewegt.connect(lambda w, n=name: self._stufe(n, w))
                self.stufen[name] = regler, zahl
                teile += [zeile(beschriftung(text, "abschnitt"), beschriftung(erklaerung, "leise"), None, zahl), regler]
        treiber = self._treiberzeilen()
        teile += treiber
        if "pedale" in self.kann:
            teile += [zeile(self.pedale, beschriftung(tr("Gas und Bremse als eine Achse, für sehr alte Spiele")), None)]
        self.mausdreh, self.motorkraft = Schalter(name=tr("Mit der Maus drehen")), Regler(10, 60, 25, schritt=5, name=tr("Stärke des Motors"))
        self.motorstand, self.motorzahl = beschriftung("", "leise"), beschriftung("", "wert")
        self._puls = QTimer(self, interval=100)
        self._puls.timeout.connect(lambda: self._motor(lambda motor: motor.puls()))
        if "motor" in self.kann:
            self.motorkraft.setzen(self.m.konfig.app.get("motorkraft", 25))
            self.motorkraft.bewegt.connect(self._motorkraft)
            self.mausdreh.geschaltet.connect(self._mausdreh)
            self.bild.gefasst.connect(self._gefasst)
            self.bild.gedreht.connect(lambda grad: self._motor(lambda motor: motor.puls(grad)))
            self.bild.losgelassen.connect(self._losgelassen)
            teile += [zeile(self.mausdreh, beschriftung(tr("Mit der Maus drehen"), "abschnitt"), None, self.motorstand),
                      beschriftung(tr("Zum Testen: Fass das Rad links im Bild an und zieh, dann dreht der Motor das echte Rad mit. Nimm vorher die Hände weg "
                                      "und halt Kabel fern. Loslassen stoppt den Motor."), "leise", True),
                      zeile(beschriftung(tr("Stärke des Motors")), None, self.motorzahl), self.motorkraft]
        if len(teile) == 1 + len(treiber):
            teile += [beschriftung(tr("Der Treiber bietet für dieses Lenkrad keine Einstellungen an. Die Anzeige links funktioniert trotzdem."), "leise", True)]
        self.felder = QWidget()
        self.felder.setLayout(spalte(*teile, None, abstand=14))
        self.seite("werte", tr("Einstellungen"), self.felder)

        # Knöpfe
        self.namen, self.rollen = self.info.get("knopfnamen", {}), self.info.get("rollen", {})
        self.nach_kennung = {k: r for r, k in self.rollen.items()}
        self.nummern = self.info.get("nummern", {})
        self.bild.rolle_angeklickt.connect(self._am_rad)
        self.wahl = next(iter(self.namen), None)
        self.zusatz = bilder.SchaltungBild()
        self.zusatz.setVisible("gang_1" in self.rollen)
        mit_schaltung = "schaltung" in self.kann
        self.schaltstand = beschriftung("", "leise")
        self.schaltstand.setVisible(mit_schaltung)
        self.hilfe = Schalter(name=tr("Rückwärtsgang-Hilfe"))
        self.hilfe.geschaltet.connect(lambda an: self._wert("rueckwaertshilfe", an))
        self.automatik = Auswahl([("gaenge", tr("1. und 2. Gang")), ("vor_hoch", tr("Vor schaltet hoch")), ("zurueck_hoch", tr("Zurück schaltet hoch"))])
        self.automatik.gewaehlt.connect(lambda w: self._wert("automatik", w))
        self.k_schaltung = Kasten(spalte(
            zeile(self.hilfe, beschriftung(tr("Rückwärtsgang-Hilfe")), None),
            beschriftung(tr("Für ausgeleierte Schaltungen: Hebel kurz nach unten drücken, dann in den 6. Gang ziehen. Das zählt auch dann als "
                         "Rückwärtsgang, wenn der Kontakt unterwegs abreißt."), "leise", True),
            beschriftung(tr("In Automatik meldet der Hebel"), "abschnitt"), zeile(self.automatik, None),
            beschriftung(tr("„Hoch“ und „runter“ wirken im Spiel wie die Schaltwippen."), "leise"), abstand=8))
        self.k_schaltung.setVisible(mit_schaltung)
        self.zusatz.angeklickt.connect(lambda r: self._waehlen(self.rollen.get(r)))
        self.liste = Belegungsliste()
        self.liste.gewaehlt.connect(self._waehlen)
        listeninhalt = QWidget()
        listeninhalt.setLayout(spalte(self.liste, None))
        self.editor = AktionsEditor(["standard"] + [a for a in FUER_LENKRAD if a != "standard"], self.m.konfig)
        self.editor.geaendert.connect(self._belegen)
        tasten = QWidget()
        tl = spalte(self.zusatz, self.schaltstand, beschriftung(tr("Die Nummern sind die, die Spiele anzeigen. Manche Spiele zählen ab 0, dann ist es eine weniger. "
                                                           "Standard heißt: Nur das Spiel bekommt den Knopf. Eine Belegung kommt zusätzlich dazu."), "leise", True),
                    self.editor, self.k_schaltung, self.liste, None, abstand=12)
        tasten.setLayout(tl)
        self._halten = (tasten,)
        if self.namen:
            self.seite("tasten", tr("Tasten"), tasten)
        haupt = zeile(links, spalte(zeile(self.reiter, None), self.stapel, abstand=16), abstand=30)
        haupt.setStretch(1, 1)
        l = spalte(self.kopf, haupt, abstand=14)
        l.setStretch(1, 1)
        l.setContentsMargins(0, 28, 28, 24)
        self.setLayout(l)

    def _treiberzeilen(self):
        """Sagt, was dem Treiber fehlt. Wie er heißt, steht oben neben dem Namen des Lenkrads."""
        t = self.info.get("treiber") or {}
        stand, neuer = t.get("stand"), t.get("neuer")
        if stand in (None, "", "neu"):
            return []
        if stand == "fremd":
            text = tr("Linux hat für dieses Lenkrad keinen passenden Treiber geladen.") + (" " + tr("new-lg4ff unterstützt es.") if neuer else "")
        elif neuer:
            text = (tr("Regler für Feder, Dämpfung und Reibung gibt es nur mit dem Treiber new-lg4ff.") if t["reibung"] else
                    tr("Regler für Feder und Dämpfung gibt es nur mit dem Treiber new-lg4ff."))
        else:
            text = tr("Regler für Feder, Dämpfung und Reibung gibt es für dieses Lenkrad nicht, new-lg4ff unterstützt es nicht.")
        zeilen = [beschriftung(tr("Treiber"), "abschnitt"), beschriftung(text, "leise", True)]
        if neuer:
            zeilen.append(zeile(knopf(tr("new-lg4ff auf GitHub ansehen"), klick=lambda: QDesktopServices.openUrl(QUrl(NEUER_TREIBER))), None))
        return zeilen

    # Mit der Maus drehen

    def _motor(self, tun):
        rad = self.m.z.geraete.get(self.key)
        if rad and rad.motor:
            tun(rad.motor)

    def _motorkraft(self, wert):
        self.m.konfig.app["motorkraft"] = wert
        self.motorzahl.setText(f"{wert} %")
        self.m.geaendert()

    def _mausdreh(self, an):
        self.bild.drehbar = an
        self.motorstand.setText(tr("Zieh am Rad im Bild") if an else "")
        if not an:
            self.bild.loslassen()

    def _gefasst(self):
        self._motor(lambda motor: motor.start(self.motorkraft.wert()))
        self._puls.start()

    def _losgelassen(self):
        self._puls.stop()
        self._motor(lambda motor: motor.aus())

    def hideEvent(self, ereignis):
        super().hideEvent(ereignis)
        self.mausdreh.setzen(False)
        self._mausdreh(False)

    def _am_rad(self, rolle):
        """Klick auf eine Taste im Lenkrad-Bild: gleich zur Belegung."""
        self.reiter.setzen("tasten")
        self._reiter("tasten")
        self._waehlen(self.rollen.get(rolle))

    def _nummer(self, kennung):
        """Nummer, die ein Spiel für diesen Knopf anzeigt. Das Steuerkreuz hat keine."""
        automatik = self.m.werte(self.key).get("automatik", "gaenge")
        if kennung in ("hebel_vor", "hebel_zurueck") and automatik != "gaenge":
            hoch = (kennung == "hebel_vor") == (automatik == "vor_hoch")
            kennung = self.rollen["wippe_rechts" if hoch else "wippe_links"]
        return self.nummern.get(kennung)

    def _name(self, kennung):
        name, nummer = self.namen.get(kennung, tr("Knopf {}").format(kennung)), self._nummer(kennung)
        return name if nummer is None or name.startswith(tr("Knopf ")) else tr("{}  (Nr. {})").format(name, nummer)

    def _winkel(self, grad):
        if not self._laedt:
            self._wert("winkel", grad)

    def _waehlen(self, kennung):
        if kennung in self.namen:
            self.wahl = kennung
            self.auffrischen()

    def _belegen(self, aktion):
        belegung = self.m.werte(self.key).setdefault("knoepfe", {})
        if aktion["typ"] == "standard":
            belegung.pop(self.wahl, None)
        else:
            belegung[self.wahl] = aktion
            self.m.z.ausfuehrer.vorbereiten()
        self.m.geaendert()

    def _wert(self, name, wert, funktion=None):
        self.m.setzen(self.key, **{name: wert})
        self.m.z.tun(self.key, name, lambda g: getattr(g, funktion or name)(wert))

    def _stufe(self, name, wert):
        self.m.setzen(self.key, **{name: wert})
        self.m.z.tun(self.key, name, lambda g: g.stufe(name, wert))

    def _zugriff(self):
        self.m.zugriff_einrichten("geraete")
        for sekunden in (6, 20):  # So lange dauert die Passworteingabe ungefähr.
            self.m.z.arbeiter.auftrag(f"{self.key}-zugriff{sekunden}", lambda: self.m.z.anwenden(self.key), sekunden)

    def live(self, name, unten):
        achsen = self.m.zustand(self.key).get("achsen", {})
        if name.startswith("knopf:"):
            kennung, rolle = name[6:], self.nach_kennung.get(name[6:], "")
            for menge, wert in ((self.liste.unten, kennung), (self.zusatz.unten, rolle), (self.bild.unten, rolle)):
                (menge.add if unten else menge.discard)(wert)
            self.bild.update()
            self.liste.update()
            self.zusatz.update()
            name, gang = self._name(kennung), rolle.startswith("gang")
            self.knopf.setText(name + (tr(" eingelegt") if gang else tr(" gedrückt")) if unten else tr("Leerlauf") if gang else tr("{} losgelassen").format(name))
        elif name == "schaltung":
            s = self.zusatz.schaltung = self.m.zustand(self.key).get("schaltung")
            self.zusatz.update()
            if s:
                self.schaltstand.setText(tr("Umschalter steht auf ") + (tr("Automatik") if s["auto"] else tr("Gänge")) +
                                         (tr(", Hebel gedrückt") if s["druck"] else tr(", Rückwärtsgang bereit") if s["rueck"] else ""))
        elif name == "motor":
            rad = self.m.z.geraete.get(self.key)
            if rad and rad.motor and not rad.motor.laeuft:
                self.bild.loslassen()
                self.motorstand.setText(rad.motor.meldung or (tr("Zieh am Rad im Bild") if self.bild.drehbar else ""))
        elif name == "lenkung":
            grad = achsen.get("lenkung", 0) * self.m.zustand(self.key).get("winkel", self.groesster) / 2
            self.bild.winkel = grad
            self.bild.update()
            self.grad.setText(f"{round(grad)}°")
        elif name in self.balken:
            self.balken[name].setzen(achsen.get(name, 0))

    def auffrischen(self):
        super().auffrischen()
        z, treiber = self.m.zustand(self.key), (self.info.get("treiber") or {}).get("name")
        if treiber and self.m.verbunden(self.key):
            self.status.setText(tr("Treiber: {}").format(treiber))
        self.felder.setEnabled(bool(z))
        self.zugriff.setVisible(bool(z) and not z.get("zugriff"))
        self._laedt = True
        if "winkel" in z:
            self.winkel.setzen(z["winkel"])
            self.schnell.setzen(z["winkel"])
            if not self.winkel_zahl.hasFocus():
                self.winkel_zahl.setValue(z["winkel"])
        self._laedt = False
        belegung = self.m.werte(self.key).get("knoepfe", {})
        self.liste.setzen([(k, self._name(k), aktionen.beschreiben(belegung.get(k)), k in belegung) for k in self.namen], self.wahl)
        self.bild.nummern = self.zusatz.nummern = {r: self._nummer(k) for r, k in self.rollen.items() if self._nummer(k)}
        self.liste.unten = set(z.get("gedrueckt", ()))
        self.zusatz.unten = {self.nach_kennung[k] for k in self.liste.unten if k in self.nach_kennung}
        self.bild.unten = self.zusatz.unten
        self.zusatz.marke = self.nach_kennung.get(self.wahl)
        self.bild.marke = self.zusatz.marke if self.reiter.wert() == "tasten" else None
        self.zusatz.update()
        if self.wahl:
            self.editor.setzen(self._name(self.wahl), belegung.get(self.wahl))
        for feld, zahl, name, einheit in ((self.kraft, self.kraft_zahl, "kraft", " %"),
                                          (self.mitte, self.mitte_zahl, "zentrierung", " %")):
            if name in z:
                feld.setzen(z[name])
            zahl.setText(f"{feld.wert()}{einheit}" if feld.wert() or name != "zentrierung" else tr("Aus"))
        for name, (regler, zahl) in self.stufen.items():
            regler.setzen(z.get(name))
            zahl.setText(f"{regler.wert()} %")
        self.pedale.setzen(z.get("pedale", 0))
        versatz = z.get("versatz", 0)
        self.versatz.setText(tr("{} verschoben").format(f"{versatz:+.1f}°") if abs(versatz) >= 0.05 else "")
        self.mitte_weg.setVisible(abs(versatz) >= 0.05)
        self.mitte_hinweis.setVisible(abs(versatz) >= 0.05 and z.get("zentrierung", 0) > 0)
        self.motorzahl.setText(f"{self.motorkraft.wert()} %")
        w = self.m.werte(self.key)
        self.hilfe.setzen(w.get("rueckwaertshilfe", True))
        self.automatik.setzen(w.get("automatik", "gaenge"))
        for name in ("lenkung", "schaltung", *self.balken):
            self.live(name, None)


SEITEN = {"maus": Mausseite, "tastatur": Tastaturseite, "headset": Headsetseite, "lenkrad": Lenkradseite}


class Uebersicht(QWidget):
    geoeffnet = Signal(str)

    def __init__(self, modell):
        super().__init__()
        self.setObjectName("flaeche")
        self.m = modell
        self.tisch = bilder.Schreibtisch()
        self.tisch.geoeffnet.connect(self.geoeffnet)
        self.effekt = Auswahl([("statisch", tr("Feste Farbe")), ("atmen", tr("Atmen")), ("farbwechsel", tr("Farbwechsel")),
                               ("welle", tr("Welle")), ("aus", tr("Aus"))])
        self.farbe = Farbwahl()
        self.tempo = Regler(0, 100, 50, name=tr("Tempo"))
        self.k_tempo = Kasten(spalte(beschriftung(tr("Tempo"), "leise"), self.tempo, abstand=4))
        self.effekt.gewaehlt.connect(lambda e: self._alle(effekt=e))
        self.farbe.gewaehlt.connect(self._farbe)
        self.tempo.bewegt.connect(lambda t: self._alle(tempo=t))
        rechts = spalte(beschriftung(tr("Alle Geräte zusammen beleuchten"), "abschnitt"), zeile(self.effekt, None), self.k_tempo, None,
                        abstand=16)
        unten = zeile(self.farbe, rechts, abstand=36)
        unten.setStretch(1, 1)
        unten.setContentsMargins(36, 0, 36, 0)
        self.zugriff = QWidget()
        self.zugriff.setLayout(zeile(spalte(
            beschriftung(tr("Deine Geräte sind da, aber noch gesperrt"), "abschnitt"),
            beschriftung(tr("Linux lässt zuerst nur den Administrator an sie heran. Einmal einrichten genügt, dafür fragt dein System nach "
                         "deinem Passwort."), "leise", True), abstand=4), knopf(tr("Zugriff einrichten"), "haupt", lambda: self.m.zugriff_einrichten("geraete")),
            abstand=24))
        self.zugriff.layout().setStretch(0, 1)
        self.zugriff.layout().setContentsMargins(36, 26, 36, 0)
        self.zugriff.setVisible(modell.z.gesperrt)
        modell.z.zugriff_neu.connect(lambda: self.zugriff.setVisible(modell.z.gesperrt))
        l = spalte(self.zugriff, self.tisch, unten, abstand=18)
        l.setStretch(1, 1)
        l.setContentsMargins(0, 0, 0, 30)
        self.setLayout(l)

    def _farbe(self, farbe):
        extra = {} if self.effekt.wert() in ("statisch", "atmen") else {"effekt": "statisch"}
        if extra:
            self.effekt.setzen("statisch")
        self._alle(farbe=farbe, **extra)

    def _alle(self, **werte):
        werte.setdefault("effekt", self.effekt.wert() or "statisch")
        werte.setdefault("tempo", self.tempo.wert())
        werte.setdefault("farbe", self.farbe.farbe())
        for s in self.m.geraete("licht"):
            effekte = self.m.info(s).get("effekte", {})
            for zone in self.m.zonen(s):
                w = dict(werte)
                if w["effekt"] not in effekte.get(zone, [w["effekt"]]):
                    # Eine Welle braucht viele Lampen nebeneinander, das können meist nur Tastaturen.
                    w["effekt"] = "farbwechsel" if w["effekt"] == "welle" and "farbwechsel" in effekte[zone] else "statisch"
                self.m.licht_aendern(s, (zone,), **w)

    def auffrischen(self):
        effekte, farben = set(), set()
        self.tisch.setzen(list(self.m.konfig.bekannt.items()))
        for s, info in self.m.konfig.bekannt.items():
            z, da = self.m.zustand(s), self.m.verbunden(s)
            if not da:
                teile = [tr("Ausgeschaltet") if info["art"] == "headset" else tr("Nicht verbunden")]
            else:
                akku = z.get("akku")
                teile = [] if not akku else [tr("Akku voll")] if akku["voll"] else [tr("Akku {} %").format(akku['prozent'])] + ([tr("lädt")] if akku["laedt"] else [])
                if "dpi" in z:
                    teile.append(f"{z['dpi']} DPI")
                elif "rate" in z:
                    teile.append(f"{z['rate']} Hz")
                elif "winkel" in z:
                    teile.append(f"{z['winkel']}°")
            self.tisch.werte[s], self.tisch.da[s] = ", ".join(teile), da
            self.tisch.licht[s] = licht = self.m.licht(s)
            stand = z.get("helligkeit", 100)
            self.tisch.dimmen[s] = 0.6 + 0.4 * stand / 100 if stand else 0.0
            for zone in licht.get("zonen", {}).values() if da else ():
                effekte.add("farbwechsel" if zone["effekt"] == "welle" else zone["effekt"])
                farben.add(zone.get("farbe"))
                if zone["effekt"] == "welle":
                    farben.add("welle")
        self.tisch.auffrischen()
        gleich = effekte.pop() if len(effekte) == 1 else None
        self.effekt.setzen("welle" if gleich == "farbwechsel" and "welle" in farben else gleich)
        if gleich in ("statisch", "atmen") and len(farben) == 1 and QColor(next(iter(farben))).isValid():
            neu = next(iter(farben))
            if neu != self.farbe.farbe():
                self.farbe.setzen(neu)
        self.k_tempo.setVisible(self.effekt.wert() in ("atmen", "farbwechsel", "welle"))


class Aussehen(QWidget):
    """Farbwelt und Akzentfarbe der App."""
    geaendert = Signal()

    def __init__(self, konfig):
        super().__init__()
        self.farben = konfig.app.setdefault("farben", {})
        # Beim Ziehen im Farbrad kommen viele Farben kurz nacheinander.
        self._uhr = QTimer(self, singleShot=True, interval=50)
        self._uhr.timeout.connect(self.geaendert)
        self.kacheln = [Weltkachel(w, n) for w, n in (("system", "System"), *((w, d[0]) for w, d in stil.WELTEN.items()), ("eigen", tr("Eigene")))]
        for k in self.kacheln:
            k.gewaehlt.connect(lambda w: self._setzen(welt=w))
        self.hell = Auswahl([(False, tr("Dunkel")), (True, tr("Hell"))])
        self.hell.gewaehlt.connect(lambda an: self._setzen(hell=an))
        self.ton = Farbwahl(klein=True)
        self.ton.gewaehlt.connect(lambda f: self._setzen(ton=f))
        self.eigen = QWidget()
        self.eigen.setLayout(zeile(self.ton, spalte(None, beschriftung(tr("Farbton des Hintergrunds"), "leise"), self.hell, None, abstand=10), None, abstand=24))
        self.quelle = Auswahl([("system", tr("Vom System")), ("eigen", tr("Eigene"))])
        self.quelle.gewaehlt.connect(lambda q: self._setzen(akzent="system" if q == "system" else self.akzent.farbe()))
        self.akzent = Farbwahl(stil.STANDARDAKZENT, klein=True)
        self.akzent.gewaehlt.connect(lambda f: self._setzen(akzent=f))
        self.setLayout(spalte(zeile(*self.kacheln, None, abstand=6), self.eigen, beschriftung(tr("Akzentfarbe")), self.quelle, self.akzent, abstand=12))
        self._zeigen()

    def _setzen(self, **werte):
        self.farben.update(werte)
        self._zeigen()
        self._uhr.start()

    def _zeigen(self):
        welt, akzent = self.farben.get("welt", "system"), self.farben.get("akzent", "system")
        for k in self.kacheln:
            k.aktiv, k.einstellung = k.welt == welt, self.farben
            k.update()
        self.eigen.setVisible(welt == "eigen")
        self.hell.setzen(bool(self.farben.get("hell")))
        self.ton.setzen(self.farben.get("ton") or "#3060ff")
        self.quelle.setzen("system" if akzent == "system" else "eigen")
        self.akzent.setVisible(akzent != "system")
        if akzent != "system":
            self.akzent.setzen(akzent)


class Einstellungen(QWidget):
    profil_neu = Signal()
    beenden = Signal()
    neustart = Signal()
    vergessen = Signal(str)

    def __init__(self, modell, startbefehl):
        super().__init__()
        self.setObjectName("flaeche")
        self.m = modell
        self.auto = Schalter(konfigmodul.autostart(), tr("Beim Anmelden starten"))
        self.auto.geschaltet.connect(lambda an: konfigmodul.autostart_setzen(an, startbefehl))
        self.tray = Schalter(modell.konfig.app.get("tray", True), tr("Im Hintergrund weiterlaufen"))
        self.tray.geschaltet.connect(lambda an: (modell.konfig.app.update(tray=an), modell.geaendert()))
        self.aussehen = Aussehen(modell.konfig)
        self.sprache = Auswahl([("system", tr("Vom System")), ("de", "Deutsch"), ("en", "English")], modell.konfig.app.get("sprache", "system"))
        self.sprache.gewaehlt.connect(self._sprache)
        self.neue_sprache = QWidget()
        self.neue_sprache.setLayout(zeile(beschriftung(tr("Die neue Sprache gilt nach einem Neustart der App."), "leise"),
                                          knopf(tr("Neu starten"), klick=self.neustart.emit), None, abstand=16))
        self.neue_sprache.hide()
        self.profile = QVBoxLayout()
        self.profile.setSpacing(0)
        self.geraeteliste = QVBoxLayout()
        self.geraeteliste.setSpacing(0)
        self.fremde = beschriftung("", "leise", True)
        self.diagnose = knopf(tr("Diagnosebericht kopieren"), klick=self._diagnose)
        self._diagnoseuhr = QTimer(self, singleShot=True, interval=3000)
        self._diagnoseuhr.timeout.connect(lambda: self.diagnose.setText(tr("Diagnosebericht kopieren")))
        modell.z.diagnose_fertig.connect(self._diagnose_fertig)
        self._stand = None

        def eintrag(schalter, titel, text):
            s = spalte(beschriftung(titel), beschriftung(text, "leise", True), abstand=2)
            z = zeile(schalter, s, abstand=16)
            z.setStretch(1, 1)
            return z

        innen = QWidget()
        innen.setMaximumWidth(720)
        l = spalte(
            beschriftung(tr("Einstellungen"), "titel"), Kasten(QVBoxLayout()),
            eintrag(self.auto, tr("Beim Anmelden starten"), tr("Startet unsichtbar und stellt dein Profil auf allen Geräten ein.")),
            eintrag(self.tray, tr("Im Hintergrund weiterlaufen"),
                    tr("Beim Schließen des Fensters bleibt die App an. Eigene Tasten, Effekte und Profile für Spiele brauchen das.")),
            Kasten(QVBoxLayout()), beschriftung(tr("Aussehen"), "abschnitt"), self.aussehen,
            Kasten(QVBoxLayout()), beschriftung(tr("Sprache"), "abschnitt"), zeile(self.sprache, None), self.neue_sprache,
            Kasten(QVBoxLayout()), beschriftung(tr("Profile"), "abschnitt"),
            beschriftung(tr("Ein Profil merkt sich Licht, Tasten, DPI und Klang aller Geräte. Mit einem Spiel verknüpft, geht es beim Start "
                         "von selbst an und danach wieder aus."), "leise", True),
            self.profile, zeile(knopf(tr("Neues Profil"), klick=self._neu), None),
            Kasten(QVBoxLayout()), beschriftung(tr("Geräte"), "abschnitt"), self.geraeteliste, self.fremde,
            beschriftung(tr("Ein Gerät fehlt oder macht nicht, was es soll? Der Diagnosebericht nennt Modell, USB-Kennung, HID++-Funktionen und Treiber "
                            "deiner Logitech-Geräte, aber keine Seriennummern. Kopier ihn und füg ihn auf GitHub in deine Meldung ein."), "leise", True),
            zeile(self.diagnose, knopf(tr("Problem auf GitHub melden"), "flach", lambda: QDesktopServices.openUrl(QUrl(PROJEKT + "/issues/new"))), None),
            Kasten(QVBoxLayout()), beschriftung(tr("Zusammen mit Solaar und Piper"), "abschnitt"),
            beschriftung(tr("Solaar schreibt beim Aufwachen eines Geräts eigene Werte. {} merkt das und stellt dein Profil wieder her. "
                            "Piper ändert den Speicher im Gerät, der gilt nur, wenn {} nicht steuert.").format(NAME, NAME), "leise", True),
            Kasten(QVBoxLayout()), zeile(knopf(tr("{} beenden").format(NAME), klick=self.beenden.emit), None, beschriftung(tr("Version {}").format(VERSION), "leise")),
            None, abstand=14)
        innen.setLayout(l)
        aussen = zeile(rolle(innen), None)
        aussen.setContentsMargins(36, 28, 28, 24)
        aussen.setStretch(0, 1)
        self.setLayout(aussen)

    def _diagnose(self):
        self._diagnoseuhr.stop()
        self.diagnose.setEnabled(False)
        self.diagnose.setText(tr("Fragt die Geräte ab …"))
        self.m.z.diagnose_erstellen()

    def _diagnose_fertig(self, text):
        self.diagnose.setEnabled(True)
        if text:
            QApplication.clipboard().setText(text)
            self.diagnose.setText(tr("Kopiert"))
            self._diagnoseuhr.start()
        else:
            self.diagnose.setText(tr("Diagnosebericht kopieren"))
            self.m.z.meldung.emit(tr("Der Diagnosebericht ließ sich nicht erstellen."))

    def _sprache(self, wahl):
        self.m.konfig.app["sprache"] = wahl
        self.m.geaendert()
        self.neue_sprache.show()

    def _fragen(self, titel, text=""):
        name, ok = QInputDialog.getText(self, titel, "Name", text=text)
        name = name.strip()
        if ok and name and name not in self.m.konfig.profile:
            return name
        return None

    def _neu(self):
        name = self._fragen(tr("Neues Profil"))
        if name:
            self.m.konfig.neu(name)
            self.m.geaendert()
            self.profil_neu.emit()

    def _programm(self, profil):
        from ..spiele import merkmal_aus_befehl
        from .aktionsfeld import ProgrammWahl
        d = ProgrammWahl(self)
        if not d.exec() or not d.ergebnis:
            return
        name, befehl = d.ergebnis
        merkmal = merkmal_aus_befehl(befehl)
        if not merkmal:
            self.m.z.meldung.emit(tr("„{}“ lässt sich von außen nicht erkennen.").format(name))
            return
        for liste in self.m.konfig.programme.values():  # Ein Spiel gehört immer nur zu einem Profil.
            liste[:] = [r for r in liste if r["merkmal"] != merkmal]
        self.m.konfig.programme.setdefault(profil, []).append({"name": name, "merkmal": merkmal})
        self._programme_neu()

    def _programm_weg(self, profil, i):
        del self.m.konfig.programme[profil][i]
        self._programme_neu()

    def _programme_neu(self):
        self.m.z.waechter.setzen(self.m.konfig.programme)
        self.m.geaendert()

    def _umbenennen(self, alt):
        name = self._fragen(tr("Profil umbenennen"), alt)
        if name:
            self.m.konfig.umbenennen(alt, name)
            self._programme_neu()

    def _loeschen(self, name):
        f = QMessageBox(self)
        f.setWindowTitle(tr("Profil löschen"))
        f.setText(tr("„{}“ löschen? Das lässt sich nicht rückgängig machen.").format(name))
        ja = f.addButton(tr("Löschen"), QMessageBox.ButtonRole.DestructiveRole)
        f.addButton(tr("Abbrechen"), QMessageBox.ButtonRole.RejectRole)
        f.exec()
        if f.clickedButton() is ja:
            aktiv = self.m.konfig.profil == name
            self.m.konfig.loeschen(name)
            self._programme_neu()
            if aktiv:
                self.profil_neu.emit()

    def auffrischen(self):
        self.auto.setzen(konfigmodul.autostart())
        fremde = self.m.z.nicht_unterstuetzt()
        stand = (self.m.konfig.profil, self.m.konfig.profile, copy.deepcopy(self.m.konfig.programme), [(s, self.m.verbunden(s)) for s in self.m.konfig.bekannt], fremde)
        if stand == self._stand:
            return  # Nur neu aufbauen, wenn sich etwas geändert hat, sonst verschwinden Knöpfe unter der Maus.
        self._stand = stand
        leeren(self.profile)
        for name in self.m.konfig.profile:
            aktiv = name == self.m.konfig.profil
            teile = [beschriftung(name, "abschnitt" if aktiv else None)]
            if aktiv:
                teile.append(beschriftung(tr("aktiv"), "leise"))
            teile += [None, knopf(tr("Umbenennen"), "flach", lambda n=name: self._umbenennen(n))]
            if len(self.m.konfig.profile) > 1:
                teile.append(knopf(tr("Löschen"), "flach", lambda n=name: self._loeschen(n)))
            self.profile.addLayout(zeile(*teile))
            eintraege = [beschriftung(tr("Geht an mit"), "leise")]
            for i, r in enumerate(self.m.konfig.programme.get(name, [])):
                k = knopf(f"{r['name']}  ×", klick=lambda n=name, i=i: self._programm_weg(n, i))
                k.setToolTip(tr("Verknüpfung entfernen"))
                eintraege.append(k)
            eintraege.append(knopf(tr("Spiel hinzufügen"), "flach", lambda n=name: self._programm(n)))
            self.profile.addLayout(zeile(*eintraege, None, abstand=8))
        leeren(self.geraeteliste)
        for s, info in self.m.konfig.bekannt.items():
            da = self.m.verbunden(s)
            teile = [beschriftung(info["kurz"]), beschriftung(tr("verbunden") if da else tr("nicht verbunden"), "leise"), None]
            if not da:
                teile.append(knopf(tr("Vergessen"), "flach", lambda s=s: self.vergessen.emit(s)))
            teile[0].setMinimumHeight(36)
            self.geraeteliste.addLayout(zeile(*teile))
        self.fremde.setText(tr("Angeschlossen, aber nicht einstellbar: ") + ", ".join(fremde) if fremde else "")
        self.fremde.setVisible(bool(fremde))
