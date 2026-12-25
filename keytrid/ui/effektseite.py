"""Seite für eigene Effekte: Liste, Vorschau, Baukasten und Code."""
import copy

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QDialog, QGridLayout, QHBoxLayout, QLineEdit, QMessageBox, QPlainTextEdit, QStackedWidget, QVBoxLayout, QWidget,
)

from ..effekte import GRUNDARTEN, NEUER_BAUKASTEN, NEUER_CODE, REAKTIONEN, code_aus_baukasten, code_uebersetzen
from ..sprache import ENGLISCH, tr
from . import bilder, stil
from .aktionsfeld import Belegungsliste
from .codefeld import Codefeld
from .elemente import Auswahl, Farbwahl, Regler, Schalter, beschriftung, knopf
from .seiten import Kasten, rolle, spalte, zeile

HILFE = '''<style>code { color: #79c0ff; } h3 { margin-bottom: 4px; } td { padding: 2px 14px 2px 0; }</style>
<p>Ein Effekt ist eine Python-Funktion. Sie wird bis zu 30-mal pro Sekunde für jede Taste aufgerufen
und gibt deren Farbe zurück:</p>
<pre>def farbe(taste, zeit, druecke):
    return "rot"</pre>
<h3>Was die Funktion bekommt</h3>
<table>
<tr><td><code>taste.x</code>, <code>taste.y</code></td><td>Lage in Tastenbreiten. Esc liegt bei 0,5 / 0,5, der Nummernblock ab 19</td></tr>
<tr><td><code>taste.name</code></td><td>Zum Beispiel "A", "F5", "LEERTASTE", "NUM 7", "G1", "LOGO"</td></tr>
<tr><td><code>taste.abstand(d)</code></td><td>Entfernung zu einem Tastendruck oder einer anderen Taste</td></tr>
<tr><td><code>zeit</code></td><td>Sekunden seit dem Start</td></tr>
<tr><td><code>druecke</code></td><td>Tastendrücke der letzten 4 Sekunden, jeder mit <code>.name</code>, <code>.x</code>, <code>.y</code>,
<code>.alter</code> (Sekunden) und <code>.gehalten</code></td></tr>
</table>
<h3>Farben</h3>
<table>
<tr><td><code>"rot"</code>, <code>"#ff8800"</code>, <code>(255, 136, 0)</code></td><td>Alle drei Schreibweisen gehen</td></tr>
<tr><td><code>mischen(a, b, 0.5)</code></td><td>0 ist Farbe a, 1 ist Farbe b</td></tr>
<tr><td><code>dunkler(farbe, 0.3)</code></td><td>30 % Helligkeit</td></tr>
<tr><td><code>regenbogen(0.6)</code></td><td>Farbkreis von 0 bis 1</td></tr>
</table>
<h3>Alles auf einmal</h3>
<p>Wenn sich Tasten gegenseitig beeinflussen, nimm statt <code>farbe</code> diese Funktion:</p>
<pre>def bild(tasten, zeit, druecke):
    return {t: "blau" for t in tasten}</pre>
<p>Was du mit <code>print()</code> ausgibst, steht unter dem Code. <code>random</code>, <code>math</code>, <code>sin</code>,
<code>cos</code> und <code>pi</code> sind schon da, andere Module holst du mit <code>import</code>.</p>
<p>Der Code läuft mit deinen Benutzerrechten. Füge deshalb nur Code ein, dem du vertraust.</p>'''
if ENGLISCH:
    from ..sprache_en import HILFE


class Hilfe(QDialog):
    def __init__(self, eltern):
        super().__init__(eltern)
        self.setWindowTitle(tr("Effekte selbst schreiben"))
        self.resize(640, 640)
        text = beschriftung(HILFE, umbruch=True)
        text.setTextFormat(Qt.TextFormat.RichText)
        text.setAlignment(Qt.AlignmentFlag.AlignTop)
        text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        text.setContentsMargins(22, 14, 22, 18)
        innen = QWidget()
        innen.setLayout(spalte(text))
        l = QVBoxLayout(self)
        l.setContentsMargins(0, 0, 0, 0)
        l.addWidget(rolle(innen))


class Baukasten(QWidget):
    """Grundlicht links, Reaktion auf Tippen rechts."""

    def __init__(self, bei_aenderung):
        super().__init__()
        self.daten, self._melden = copy.deepcopy(NEUER_BAUKASTEN), bei_aenderung
        self.g_art, self.t_art = Auswahl(GRUNDARTEN), Auswahl(REAKTIONEN)
        self.g_farbe, self.g_farbe2, self.t_farbe = Farbwahl(klein=True), Farbwahl(klein=True), Farbwahl(klein=True)
        self.g_tempo, self.t_tempo = Regler(0, 100, 50, name=tr("Tempo Grundlicht")), Regler(0, 100, 50, name=tr("Tempo beim Tippen"))
        self.t_groesse = Regler(0, 100, 40, name=tr("Größe"))
        self.bunt = Schalter(name=tr("Regenbogenfarben"))
        self.k_farbe = Kasten(spalte(beschriftung(tr("Grundfarbe"), "leise"), self.g_farbe, abstand=6))
        self.k_farbe2 = Kasten(spalte(beschriftung(tr("Zweite Farbe"), "leise"), self.g_farbe2, abstand=6))
        self.k_tempo = Kasten(spalte(beschriftung(tr("Tempo des Grundlichts"), "leise"), self.g_tempo, abstand=2))
        self.k_tfarbe = Kasten(spalte(beschriftung(tr("Farbe beim Tippen"), "leise"), self.t_farbe, abstand=6))
        self.k_bunt = Kasten(zeile(self.bunt, beschriftung(tr("In Regenbogenfarben")), None))
        self.t_tempo_name, self.t_groesse_name = beschriftung(tr("Tempo"), "leise"), beschriftung(tr("Breite"), "leise")
        self.k_ttempo = Kasten(spalte(self.t_tempo_name, self.t_tempo, abstand=2))
        self.k_groesse = Kasten(spalte(self.t_groesse_name, self.t_groesse, abstand=2))
        # Untereinander, was man auswählt, nebeneinander, was man einstellt
        gitter = QGridLayout()
        gitter.setContentsMargins(0, 0, 0, 0)
        gitter.setHorizontalSpacing(18)
        gitter.setVerticalSpacing(10)
        for i, (text, wahl) in enumerate(((tr("Grundlicht"), self.g_art), (tr("Beim Tippen"), self.t_art))):
            gitter.addWidget(beschriftung(text, "abschnitt"), i, 0)
            gitter.addWidget(wahl, i, 1)
        gitter.setColumnStretch(2, 1)
        links = QWidget()
        links.setLayout(spalte(self.k_farbe, self.k_farbe2, self.k_tempo, None, abstand=12))
        self.rechts = QWidget()
        self.rechts.setLayout(spalte(self.k_tfarbe, self.k_bunt, self.k_ttempo, self.k_groesse,
                                     None, abstand=12))
        unten = zeile(links, self.rechts, abstand=30)
        unten.setStretch(0, 1)
        unten.setStretch(1, 1)
        self.setLayout(spalte(gitter, unten, None, abstand=20))
        for feld, teil, name in ((self.g_farbe, "grund", "farbe"), (self.g_farbe2, "grund", "farbe2"), (self.t_farbe, "tippen", "farbe")):
            feld.gewaehlt.connect(lambda w, teil=teil, name=name: self._setzen(teil, name, w))
        for feld, teil in ((self.g_art, "grund"), (self.t_art, "tippen")):
            feld.gewaehlt.connect(lambda w, teil=teil: self._setzen(teil, "art", w))
        for feld, teil, name in ((self.g_tempo, "grund", "tempo"), (self.t_tempo, "tippen", "tempo"), (self.t_groesse, "tippen", "groesse")):
            feld.bewegt.connect(lambda w, teil=teil, name=name: self._setzen(teil, name, w))
        self.bunt.geschaltet.connect(lambda an: self._setzen("tippen", "bunt", an))

    def _setzen(self, teil, name, wert):
        self.daten[teil][name] = wert
        self._zeigen()
        self._melden(copy.deepcopy(self.daten))

    def laden(self, daten):
        self.daten = {t: {**NEUER_BAUKASTEN[t], **daten.get(t, {})} for t in ("grund", "tippen")}
        self._zeigen()

    def _zeigen(self):
        g, t = self.daten["grund"], self.daten["tippen"]
        self.g_art.setzen(g["art"])
        self.t_art.setzen(t["art"])
        for feld, wert in ((self.g_farbe, g["farbe"]), (self.g_farbe2, g["farbe2"]), (self.t_farbe, t["farbe"])):
            if feld.farbe() != wert:
                feld.setzen(wert)
        self.g_tempo.setzen(g["tempo"])
        self.t_tempo.setzen(t["tempo"])
        self.t_groesse.setzen(t["groesse"])
        self.bunt.setzen(t["bunt"])
        self.k_farbe.setVisible(g["art"] in ("statisch", "verlauf", "atmen"))
        self.k_farbe2.setVisible(g["art"] == "verlauf")
        self.k_tempo.setVisible(g["art"] in ("atmen", "farbwechsel", "regenbogen"))
        an = t["art"] != "keine"
        self.rechts.setVisible(an)
        self.k_tfarbe.setVisible(an and not t["bunt"])
        for k in (self.k_bunt, self.k_ttempo):
            k.setVisible(an)
        self.k_groesse.setVisible(t["art"] in ("welle", "umkreis", "kreuz"))
        self.t_tempo_name.setText(tr("Tempo der Welle") if t["art"] == "welle" else tr("Verblasst schneller"))
        self.t_groesse_name.setText(tr("Breite der Welle") if t["art"] == "welle" else tr("Größe"))


class Effektseite(QWidget):
    def __init__(self, modell):
        super().__init__()
        self.setObjectName("flaeche")
        self.m, self.s = modell, modell.z.sammlung
        self.name = None
        self._geladen = None

        self.liste = Belegungsliste()
        self.liste.gewaehlt.connect(self._waehlen)
        listenrolle = QWidget()
        listenrolle.setLayout(spalte(self.liste, None))
        links = QWidget()
        links.setFixedWidth(212)
        links.setLayout(spalte(
            beschriftung(tr("Effekte"), "titel"), Kasten(QVBoxLayout()),
            knopf(tr("Neuer Code"), klick=self.neuer_code),
            knopf(tr("Neuer Baukasten"), klick=lambda: self._neu(tr("Mein Effekt"), copy.deepcopy(NEUER_BAUKASTEN))),
            Kasten(QVBoxLayout()), rolle(listenrolle),
            knopf(tr("Ordner öffnen"), "flach", lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(self.s.ordner))), abstand=8))
        links.layout().setStretch(5, 1)

        self.key = None  # Tastatur, um die es gerade geht
        self.wahl = Auswahl([])
        self.wahl.gewaehlt.connect(self._tastatur)
        self.bild = bilder.GeraeteBild({"art": "tastatur", "name": ""})
        self.bild.RAND = {"tastatur": (6, 4, 6, 16)}
        self.bild.setFixedHeight(252)
        self.bild.klickbar = True
        self.bild.gedrueckt.connect(lambda c, unten: self.key and self.m.z.laeufer(self.key).druck(c, unten))

        self.feld_name = QLineEdit()
        self.feld_name.setAccessibleName(tr("Name des Effekts"))
        self.feld_name.setMinimumWidth(210)
        self.feld_name.setStyleSheet("font-size: 15px; font-weight: 600;")
        self.feld_name.editingFinished.connect(self._umbenennen)
        self.stand = beschriftung("", "leise")
        self.als_code = knopf(tr("Als Code"), "flach", self._als_code)
        self.als_code.setToolTip(tr("Legt eine Kopie als Python-Code an, die du weiterbearbeiten kannst"))
        self.weg = knopf(tr("Löschen"), "flach", self._loeschen)
        kopf = zeile(self.feld_name, self.stand, None, self.als_code, knopf(tr("Kopieren"), "flach", self._kopieren), self.weg, abstand=8)

        self.baukasten = Baukasten(self._baukasten)
        self.code = Codefeld()
        self.code.ausfuehren.connect(self._code)
        self.code.textChanged.connect(self._getippt)
        self.start = knopf(tr("Speichern und starten"), "haupt", self._code)
        self.start.setToolTip(tr("Strg+S"))
        self.meldung = beschriftung("", "leise", True)
        self.ausgabe = QPlainTextEdit(readOnly=True)
        self.ausgabe.setFixedHeight(64)
        stil.faerben(self.ausgabe, lambda: f"font-family: {stil.SCHRIFT_CODE}, monospace; font-size: 12px; color: {stil.LEISE.name()}; background: {stil.GRUND.name()};"
                                   f" border: 1px solid {stil.LINIE.name()}; border-radius: 8px;")
        fuss = zeile(self.start, knopf(tr("Hilfe"), klick=lambda: Hilfe(self).show()), self.meldung, abstand=10)
        fuss.setStretch(2, 1)
        codeseite = QWidget()
        cl = spalte(self.code, self.ausgabe, fuss, abstand=10)
        cl.setStretch(0, 1)
        codeseite.setLayout(cl)
        self.leer = beschriftung(tr("Wähle links einen Effekt. Er läuft dann sofort auf deiner Tastatur."), "leise")
        self.leer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.stapel = QStackedWidget()
        for s in (self.leer, rolle(self.baukasten), codeseite):
            self.stapel.addWidget(s)
        self.kopf = Kasten(kopf)
        text = beschriftung(tr("Damit Effekte auf dein Tippen reagieren, muss die App Tastendrücke lesen dürfen. Danach können das alle Programme, "
                            "die du startest, aber nur bei Logitech-Tastaturen. Die App speichert nichts davon."), "leise", True)
        self.tippen = QWidget()
        self.tippen.setLayout(zeile(text, knopf(tr("Erlauben"), klick=lambda: self.m.zugriff_einrichten("tippen")), abstand=20))
        self.tippen.layout().setStretch(0, 1)
        self.tippen.hide()
        rechts = spalte(zeile(self.wahl, None), self.bild, self.tippen, self.kopf, self.stapel, abstand=12)
        rechts.setStretch(4, 1)
        l = QHBoxLayout(self)
        l.setContentsMargins(28, 26, 24, 20)
        l.setSpacing(26)
        l.addWidget(links)
        l.addLayout(rechts, 1)

        self._sichern = QTimer(self, singleShot=True, interval=40)
        self._sichern.timeout.connect(self._baukasten_speichern)
        self._takt = QTimer(self, interval=400)
        self._takt.timeout.connect(self._stand)
        modell.z.effekt_fehler.connect(self._fehler)

    def showEvent(self, ereignis):
        super().showEvent(ereignis)
        self._takt.start()

    def hideEvent(self, ereignis):
        super().hideEvent(ereignis)
        self._takt.stop()

    # Auswahl

    def _tastatur(self, schluessel):
        self.key = schluessel
        self.bild.plan = bilder.plan_fuer(self.m.info(schluessel))
        self.auffrischen()

    def aktiv(self):
        licht = self.m.licht(self.key) if self.key else {}
        return licht.get("eigen") if licht.get("zonen", {}).get("primaer", {}).get("effekt") == "eigen" else None

    def _waehlen(self, name):
        self.name = name
        if self.key:
            self.m.effekt_starten(self.key, name)
        self.auffrischen()

    def _neu(self, name, inhalt):
        name = self.s.frei(name)
        self.s.speichern(name, inhalt)
        self._waehlen(name)
        self.feld_name.setFocus()
        self.feld_name.selectAll()

    def neuer_code(self):
        self._neu(tr("Mein Code"), code_uebersetzen(NEUER_CODE))

    def _kopieren(self):
        inhalt = self.s.laden(self.name)
        if inhalt is not None:
            self._neu(self.name, inhalt)

    def _als_code(self):
        """Behält das Original und legt den Code daneben."""
        inhalt = self.s.laden(self.name)
        if isinstance(inhalt, dict):
            self._neu(tr("{} (Code)").format(self.name), code_uebersetzen(code_aus_baukasten("§", inhalt)).replace("§", self.name))

    def _umbenennen(self):
        neu = self.feld_name.text().strip()
        if not self.name or not neu or neu == self.name:
            return
        alt, self.name = self.name, self.s.umbenennen(self.name, neu)
        if self.name != alt:
            self.m.effekt_umbenannt(alt, self.name)
        self._geladen = None
        self.auffrischen()

    def _loeschen(self):
        f = QMessageBox(self)
        f.setWindowTitle(tr("Effekt löschen"))
        f.setText(tr("„{}“ löschen? Das lässt sich nicht rückgängig machen.").format(self.name))
        ja = f.addButton(tr("Löschen"), QMessageBox.ButtonRole.DestructiveRole)
        f.addButton(tr("Abbrechen"), QMessageBox.ButtonRole.RejectRole)
        f.exec()
        if f.clickedButton() is ja:
            lief = self.aktiv() == self.name
            self.s.loeschen(self.name)
            self.name = None
            if lief:
                self.m.licht_aendern(self.key, ("primaer",), effekt="statisch")
            self.auffrischen()

    # Bearbeiten

    def _baukasten(self, daten):
        self._offen = (self.name, daten)
        if not self._sichern.isActive():
            self._sichern.start()

    def _baukasten_speichern(self):
        name, daten = self._offen
        self.s.speichern(name, daten)
        if self.key:
            self.m.effekt_starten(self.key, name)

    def _code(self):
        self.s.speichern(self.name, self.code.toPlainText())
        self.code.document().setModified(False)
        self.meldung.setText("")
        self.code.fehlerzeile(0)
        if self.key:
            self.m.z.laeufer(self.key).ausgabe = ""
            self.m.effekt_starten(self.key, self.name)
        self._stand()

    def _getippt(self):
        if self.code.document().isModified():
            self.meldung.setText(tr("Geändert, noch nicht gestartet"))
            stil.faerben(self.meldung, str)

    def _fehler(self, text, nr):
        if self.name and self.aktiv() == self.name and isinstance(self._geladen, str):
            self.meldung.setText(tr("Zeile {}: {}").format(nr, text) if nr else text)
            stil.faerben(self.meldung, lambda: f"color: {stil.WARNUNG.name()};")
            self.code.fehlerzeile(nr)

    def _stand(self):
        l = self.m.z.laeufer(self.key or "")
        laeuft = self.name is not None and l.laeuft and l.name == self.name
        self.stand.setText("" if not self.name else tr("Fehler im Code") if laeuft and l.fehler else
                           tr("läuft") if laeuft else
                           tr("Keine passende Tastatur") if not self.key else tr("Tastatur nicht verbunden") if not self.m.verbunden(self.key) else tr("läuft nicht"))
        gesperrt = laeuft and l.tippen_gesperrt
        if self.tippen.isVisible() and not gesperrt:
            self.setFocus()  # Sonst landet der Cursor im Namen, und wer zum Ausprobieren tippt, benennt den Effekt um.
        self.tippen.setVisible(gesperrt)
        ausgabe = l.ausgabe if laeuft else ""
        if ausgabe != self.ausgabe.toPlainText():
            self.ausgabe.setPlainText(ausgabe)
            self.ausgabe.verticalScrollBar().setValue(self.ausgabe.verticalScrollBar().maximum())
        self.ausgabe.setVisible(bool(ausgabe))

    def auffrischen(self):
        tastaturen = self.m.geraete("tastenlicht")
        self.wahl.punkte_setzen([(s, self.m.info(s)["kurz"]) for s in tastaturen])
        self.wahl.setVisible(len(tastaturen) > 1)
        if self.key not in tastaturen:
            self.key = next((s for s in tastaturen if self.m.verbunden(s)), tastaturen[0] if tastaturen else None)
            if self.key:
                self.bild.plan = bilder.plan_fuer(self.m.info(self.key))
        self.wahl.setzen(self.key)
        namen = self.s.namen()
        if self.name not in namen:
            self.name = self.aktiv() if self.aktiv() in namen else None
        self.liste.setzen([(n, n, tr("läuft") if n == self.aktiv() else "", True) for n in namen], self.name)
        self.bild.licht = self.m.licht(self.key) if self.key and self.m.verbunden(self.key) else {}
        self.bild.dimmen = 1.0
        self.bild.auffrischen()
        self.kopf.setVisible(self.name is not None)
        if self.name is None:
            self._geladen = None
            self.stapel.setCurrentIndex(0)
            return
        inhalt = self.s.laden(self.name)
        ist_code = not isinstance(inhalt, dict)
        if not self.feld_name.hasFocus():
            self.feld_name.setText(self.name)
        self.als_code.setVisible(not ist_code)
        self.stapel.setCurrentIndex(2 if ist_code else 1)
        # Nur beim Wechsel neu laden, sonst verschwindet, was gerade getippt wird.
        if (self.name, ist_code) != getattr(self, "_schluessel", None) or self._geladen is None:
            self._schluessel = (self.name, ist_code)
            if ist_code:
                self.code.setPlainText(inhalt or "")
                self.code.document().setModified(False)
                self.code.fehlerzeile(0)
                self.meldung.setText(tr("Strg+S speichert und startet"))
                stil.faerben(self.meldung, str)
                l = self.m.z.laeufer(self.key or "")
                f = l.fehler if l.name == self.name else None
                self._geladen = inhalt or ""
                if f:
                    self._fehler(f[0], f[1] or 0)
            else:
                self.baukasten.laden(inhalt)
                self._geladen = inhalt
        self._stand()

    def gedrueckt(self, _name, _unten):
        pass
