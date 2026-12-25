"""Fragt vor dem Schreiben, was in welches Profil des Geräts soll."""
from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QDialog, QVBoxLayout

from .. import speicher
from .elemente import Auswahl, Klappliste, beschriftung, knopf
from .seiten import Kasten, spalte, zeile
from ..sprache import tr


class Bote(QObject):
    """Bringt das Ergebnis aus dem Arbeitsthread in die Oberfläche."""
    gelesen = Signal(int, object)  # Als dict käme es ohne die Profilnummern an.


class SpeicherDialog(QDialog):
    def __init__(self, eltern, modell, schluessel):
        super().__init__(eltern)
        self.m, self.key = modell, schluessel
        self.info = modell.info(schluessel)
        self.setWindowTitle(tr("In {} speichern").format(self.info['kurz']))
        self.setMinimumWidth(560)
        self.profile, self.neu = {}, None
        self.wahl = Auswahl([])
        self.wahl.gewaehlt.connect(self._vorschau)
        self.drin, self.nicht = beschriftung(tr("Liest den Speicher …"), umbruch=True), beschriftung("", "leise", True)
        self.stand = beschriftung("", "leise", True)
        self.speichern = knopf(tr("Speichern"), "haupt", self._speichern)
        self.speichern.setEnabled(False)
        self.sicherungen = Klappliste()
        self.zurueck = knopf(tr("Zurückholen"), klick=self._zurueckholen)
        self.k_alt = Kasten(spalte(beschriftung(tr("Frühere Profile"), "abschnitt"),
                                   beschriftung(tr("Vor jedem Speichern legt die App eine Sicherung an."), "leise"),
                                   zeile(self.sicherungen, self.zurueck, None), abstand=8))
        l = spalte(beschriftung(tr("Was hier landet, gilt auch ohne die App und an anderen Rechnern."), "leise", True),
                   zeile(beschriftung(tr("Profil im Gerät")), self.wahl, None, abstand=14), self.drin, self.nicht,
                   zeile(self.speichern, self.stand, None), Kasten(QVBoxLayout()), self.k_alt, abstand=14)
        l.setContentsMargins(24, 22, 24, 22)
        self.setLayout(l)
        self.bote = Bote(self)
        self.bote.gelesen.connect(self._gelesen)
        modell.z.gespeichert.connect(self._ergebnis)
        self._listen()
        modell.z.speicher_ansehen(schluessel, self.bote.gelesen.emit)

    def _gelesen(self, aktiv, profile):
        self.profile = profile
        self.wahl.punkte_setzen([(n, tr("Profil {}").format(n)) for n in profile])
        self.wahl.setzen(aktiv if aktiv in profile else next(iter(profile), None))
        self._vorschau()

    def _vorschau(self, _=None):
        nummer = self.wahl.wert()
        if nummer not in self.profile:
            self.drin.setText(tr("Dieses Gerät hat kein beschreibbares Profil."))
            return
        alt = self.profile[nummer]
        if not speicher.gueltig(alt):
            self.drin.setText(tr("Dieses Profil ist beschädigt oder anders aufgebaut. Die App lässt es in Ruhe."))
            self.speichern.setEnabled(False)
            return
        self.neu, drin, nicht = speicher.profil_bauen(alt, self.info["art"], self.m.werte(self.key), self.m.zustand(self.key))
        self.drin.setText(tr("Wird gespeichert: ") + "; ".join(drin) if drin else tr("Du hast in der App noch nichts eingestellt, das ins Gerät passt."))
        self.nicht.setText(tr("Nicht oder nur anders möglich: ") + "; ".join(dict.fromkeys(nicht)) if nicht else "")
        self.nicht.setVisible(bool(nicht))
        self.speichern.setEnabled(bool(drin) and self.neu != alt)
        if drin and self.neu == alt:
            self.stand.setText(tr("Steht schon genau so im Gerät."))

    def _speichern(self):
        self._schreiben(self.wahl.wert(), self.neu)

    def _zurueckholen(self):
        pfad, nummer = self.sicherungen.currentData()
        with open(pfad, "rb") as f:
            self._schreiben(nummer, f.read())

    def _schreiben(self, nummer, daten):
        if nummer is None or not daten:
            return
        for k in (self.speichern, self.zurueck):
            k.setEnabled(False)
        self.stand.setText(tr("Schreibt und prüft …"))
        self.m.z.ins_geraet(self.key, nummer, daten)

    def _ergebnis(self, schluessel, text):
        if schluessel == self.key:
            self.stand.setText(text)
            self.zurueck.setEnabled(True)
            self._listen()
            self.m.z.speicher_ansehen(self.key, self.bote.gelesen.emit)

    def _listen(self):
        self.sicherungen.clear()
        for pfad, nummer, datum in speicher.sicherungen(self.key):
            self.sicherungen.addItem(tr("Profil {} vom {}").format(nummer, datum), (pfad, nummer))
        self.k_alt.setVisible(self.sicherungen.count() > 0)

    def done(self, ergebnis):
        self.m.z.gespeichert.disconnect(self._ergebnis)
        super().done(ergebnis)
