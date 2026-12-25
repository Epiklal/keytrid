"""Hauptfenster, Seitenleiste und Symbol in der Kontrollleiste."""
import glob
import os

from PySide6.QtCore import QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QIcon, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication, QHBoxLayout, QLabel, QMainWindow, QMenu, QStackedWidget, QSystemTrayIcon, QVBoxLayout, QWidget,
)

from .. import desktop
from ..name import NAME
from ..system import WINDOWS
from . import stil
from .effektseite import Effektseite
from .elemente import Klappliste, beschriftung, knopf
from .makroseite import Makroseite
from .seiten import SEITEN, Einstellungen, Modell, Sonstigesseite, Uebersicht
from ..sprache import tr

ARTNAME = {"maus": tr("Maus"), "tastatur": tr("Tastatur"), "headset": "Headset", "lenkrad": tr("Lenkrad"), "sonstiges": tr("Gerät")}
FOLGE = list(ARTNAME)


def app_symbol():
    symbol = QIcon()
    for datei in sorted(glob.glob(os.path.join(os.path.dirname(__file__), "logo", "*.png"))):
        symbol.addFile(datei)
    return symbol


class NavKnopf(QWidget):
    geklickt = Signal(str)

    def __init__(self, schluessel, name, zusatz=""):
        super().__init__()
        self.schluessel, self.name, self.zusatz = schluessel, name, zusatz
        self.aktiv, self.akku, self.da, self._ueber = False, None, True, False
        self.setFixedHeight(50 if zusatz else 40)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAccessibleName(name)

    def enterEvent(self, _):
        self._ueber = True
        self.update()

    def leaveEvent(self, _):
        self._ueber = False
        self.update()

    def mousePressEvent(self, _):
        self.geklickt.emit(self.schluessel)

    def keyPressEvent(self, ereignis):
        if ereignis.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return):
            self.geklickt.emit(self.schluessel)
        else:
            super().keyPressEvent(ereignis)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0, 1, 0, -1)
        if self.aktiv or self._ueber:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(stil.LINIE if self.aktiv else stil.FLAECHE2)
            p.drawRoundedRect(r, 8, 8)
        if self.hasFocus():
            p.setPen(QPen(stil.AKZENT, 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), 8, 8)
        innen = r.adjusted(14, 0, -12, 0)
        p.setPen(stil.TEXT if self.da else stil.LEISE)
        p.setFont(stil.schrift(14, 600 if self.aktiv else 500))
        if self.zusatz:
            p.drawText(innen.adjusted(0, 6, 0, 0), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, self.name)
            p.setPen(stil.LEISE if self.da else stil.MATT)
            p.setFont(stil.schrift(12))
            platz = innen.width() - (40 if self.akku and self.da else 0)
            text = p.fontMetrics().elidedText(self.zusatz + ("" if self.da else tr(", aus")), Qt.TextElideMode.ElideRight, int(platz))
            p.drawText(innen.adjusted(0, 0, 0, -6), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom, text)
        else:
            p.drawText(innen, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self.name)
        if self.akku and self.da:
            n = self.akku["prozent"]
            farbe = stil.GUT if self.akku["laedt"] or self.akku["voll"] else stil.WARNUNG if n <= 20 else stil.LEISE
            balken = QRectF(innen.right() - 4, innen.top() + 11, 4, innen.height() - 22)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(stil.LINIE if not self.aktiv else stil.MATT)
            p.drawRoundedRect(balken, 2, 2)
            h = max(3, balken.height() * n / 100)
            p.setBrush(farbe)
            p.drawRoundedRect(QRectF(balken.left(), balken.bottom() - h, 4, h), 2, 2)
            p.setPen(stil.LEISE)
            p.setFont(stil.schrift(12, 600))
            p.drawText(innen.adjusted(0, 0, -11, 0), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, str(n))


class Fenster(QMainWindow):
    def __init__(self, konfig, zentrale, startbefehl):
        super().__init__()
        self.konfig, self.z = konfig, zentrale
        self.setWindowTitle(NAME)
        self.resize(1200, 780)
        self.setMinimumSize(1040, 700)
        self._speicheruhr = QTimer(self, singleShot=True, interval=600)
        self._speicheruhr.timeout.connect(konfig.speichern)
        self._malen = QTimer(self, singleShot=True, interval=15)
        self._malen.timeout.connect(self._auffrischen_jetzt)
        self.m = Modell(zentrale, konfig, self.geaendert)
        self._gewarnt = {}

        self.uebersicht = Uebersicht(self.m)
        self.effekte, self.makros = Effektseite(self.m), Makroseite(self.m)
        self.einstellungen = Einstellungen(self.m, startbefehl)
        self.seiten = {"uebersicht": self.uebersicht, "effekte": self.effekte, "makros": self.makros, "einstellungen": self.einstellungen}
        self.stapel = QStackedWidget()
        for s in self.seiten.values():
            self.stapel.addWidget(s)

        leiste = QWidget(objectName="leiste")
        leiste.setFixedWidth(208)
        l = QVBoxLayout(leiste)
        l.setContentsMargins(12, 22, 12, 16)
        l.setSpacing(3)
        titel = beschriftung(NAME)
        titel.setStyleSheet("font-size: 17px; font-weight: 700; padding: 0 0 14px 13px;")
        l.addWidget(titel)
        self.nav = {}
        self._nav(l, "uebersicht", tr("Übersicht"), "")
        self.geraeteleiste = QVBoxLayout()
        self.geraeteleiste.setSpacing(3)
        l.addLayout(self.geraeteleiste)
        self._nav(l, "effekte", tr("Effekte"), "")
        self._nav(l, "makros", tr("Makros"), "")
        l.addStretch()
        self.uebernehmen = knopf(tr("Übernehmen"), "haupt", self._uebernehmen)
        self.uebernehmen.setToolTip(tr("Schickt alle Einstellungen noch einmal an die Geräte und speichert sie"))
        l.addWidget(self.uebernehmen)
        l.addSpacing(12)
        l.addWidget(beschriftung(tr("Profil"), "leise"))
        self.profile = Klappliste()
        self.profile.activated.connect(lambda _: self.profil_wechseln(self.profile.currentText()))
        l.addWidget(self.profile)
        l.addSpacing(8)
        self._nav(l, "einstellungen", tr("Einstellungen"), "")

        mitte = QWidget(objectName="flaeche")
        ml = QHBoxLayout(mitte)
        ml.setContentsMargins(0, 0, 0, 0)
        ml.setSpacing(0)
        ml.addWidget(leiste)
        ml.addWidget(self.stapel, 1)
        self.setCentralWidget(mitte)

        self.meldung = QLabel(self)
        stil.faerben(self.meldung, lambda: f"background: {stil.FLAECHE2.name()}; border: 1px solid {stil.WARNUNG.name()};"
                                   "border-radius: 8px; padding: 9px 14px;")
        self.meldung.hide()
        self._meldungsuhr = QTimer(self, singleShot=True, interval=6000)
        self._meldungsuhr.timeout.connect(self.meldung.hide)

        self.uebersicht.geoeffnet.connect(self.zeigen)
        self.einstellungen.vergessen.connect(self._vergessen)
        self.einstellungen.profil_neu.connect(self._profil_aktiv)
        self.einstellungen.aussehen.geaendert.connect(self._farben_neu)
        QApplication.styleHints().colorSchemeChanged.connect(self._system_gewechselt)
        # Manche Desktops melden hell oder dunkel erst, nachdem das Fenster schon gebaut ist.
        QTimer.singleShot(1500, lambda: stil.system_gewechselt() and self._system_gewechselt())
        zentrale.verbunden.connect(self._zustand)
        zentrale.verbunden.connect(lambda _: self._speicheruhr.start())  # Neue Geräte gleich merken
        zentrale.getrennt.connect(self._zustand)
        zentrale.zustand_neu.connect(self._zustand)
        zentrale.taste.connect(self._taste)
        zentrale.taste.connect(lambda *_: self._speicheruhr.start())  # DPI-Tasten und M1 bis M3 ändern Einstellungen
        zentrale.achse.connect(self._achse)
        zentrale.meldung.connect(self.melden)
        zentrale.licht_schalten.connect(self.licht_schalten)
        zentrale.profil_wunsch.connect(self._profil_wunsch)
        zentrale.uebernommen.connect(self._uebernommen)
        zentrale.spiel.connect(self._spiel)
        self._vor_spiel = None  # (Profil vorher, Profil des Spiels)
        zentrale.effekt_bild.connect(self._effekt_bild)
        zentrale.effekt_fehler.connect(self._effekt_fehler)
        self._knopfuhr = QTimer(self, singleShot=True, interval=2500)
        self._knopfuhr.timeout.connect(lambda: self.uebernehmen.setText(tr("Übernehmen")))

        self._hinweis_gezeigt = False
        self.neustart = False
        self.einstellungen.beenden.connect(QApplication.quit)
        self.einstellungen.neustart.connect(self._neustart)
        self._tray()
        for schluessel in konfig.bekannt:
            self._seite_bauen(schluessel)
        self.zeigen("uebersicht")
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.setFocus()

    def _seite_bauen(self, schluessel):
        """Legt Seite und Eintrag für ein Gerät an, oder neu, wenn es jetzt mehr oder weniger kann."""
        info = self.konfig.bekannt[schluessel]
        alt = self.seiten.get(schluessel)
        if alt and alt.info == info:
            return
        offen = alt is not None and self.stapel.currentWidget() is alt
        if alt:
            self._seite_weg(schluessel)
        seite = SEITEN.get(info["art"], Sonstigesseite)(self.m, schluessel)
        if hasattr(seite, "effekte"):
            seite.effekte.connect(lambda: self._zu_effekten(schluessel))
        self.seiten[schluessel] = seite
        self.stapel.addWidget(seite)
        k = NavKnopf(schluessel, ARTNAME[info["art"]], info["kurz"])
        k.geklickt.connect(self.zeigen)
        self.nav[schluessel] = k
        platz = sum(FOLGE.index(self.konfig.bekannt[s]["art"]) <= FOLGE.index(info["art"])
                    for s in self.nav if s != schluessel and s in self.konfig.bekannt)
        self.geraeteleiste.insertWidget(platz, k)
        if offen:
            self.zeigen(schluessel)

    def _seite_weg(self, schluessel):
        seite, k = self.seiten.pop(schluessel, None), self.nav.pop(schluessel, None)
        if seite:
            if self.stapel.currentWidget() is seite:
                self.zeigen("uebersicht")
            self.stapel.removeWidget(seite)
            seite.deleteLater()
        if k:
            self.geraeteleiste.removeWidget(k)
            k.hide()
            k.deleteLater()

    def _vergessen(self, schluessel):
        self.konfig.vergessen(schluessel)
        self._seite_weg(schluessel)
        self.geaendert()

    def _zu_effekten(self, schluessel):
        self.zeigen("effekte")
        self.effekte._tastatur(schluessel)

    def _nav(self, layout, schluessel, name, zusatz):
        k = NavKnopf(schluessel, name, zusatz)
        k.geklickt.connect(self.zeigen)
        layout.addWidget(k)
        self.nav[schluessel] = k

    def _neustart(self):
        self.neustart = True
        QApplication.quit()

    def _farben_neu(self):
        stil.anwenden(QApplication.instance(), self.konfig.app.get("farben", {}))
        self.geaendert()

    def _system_gewechselt(self, *_):
        """Der Desktop wurde von hell auf dunkel gestellt oder umgekehrt."""
        if "system" in (self.konfig.app.get("farben", {}).get(n, "system") for n in ("welt", "akzent")):
            QTimer.singleShot(0, self._farben_neu)

    def _tray(self):
        self.tray = QSystemTrayIcon(app_symbol(), self)
        self.tray.setToolTip(NAME)
        self.traymenue = QMenu()
        self.traymenue.aboutToShow.connect(self._traymenue)
        self._traymenue()
        self.tray.setContextMenu(self.traymenue)
        self.tray.activated.connect(lambda grund: grund == QSystemTrayIcon.ActivationReason.Trigger and self.umschalten())
        self.tray.show()
        if WINDOWS:
            from ..windows.anzeige import Anzeige
            self.anzeige = Anzeige(self.tray)

    def _traymenue(self):
        m = self.traymenue
        m.clear()
        m.addAction(tr("Öffnen"), self.vorholen)
        for g in list(self.z.geraete.values()):
            akku = g.zustand.get("akku")
            if akku:
                a = m.addAction(f"{g.kurz}: {akku['prozent']} %" + (tr(", lädt") if akku["laedt"] else ""))
                a.setEnabled(False)
        m.addSeparator()
        m.addAction(tr("Licht einschalten") if self.z.licht_aus else tr("Licht ausschalten"), self.licht_schalten)
        if len(self.konfig.profile) > 1:
            u = m.addMenu(tr("Profil"))
            for name in self.konfig.profile:
                a = u.addAction(name, lambda n=name: self.profil_wechseln(n))
                a.setCheckable(True)
                a.setChecked(name == self.konfig.profil)
        m.addSeparator()
        m.addAction(tr("Beenden"), QApplication.quit)

    # Anzeige -----------------------------------------------------------------------

    def zeigen(self, schluessel):
        for k, n in self.nav.items():
            n.aktiv = k == schluessel
            n.update()
        self.stapel.setCurrentWidget(self.seiten[schluessel])
        self._auffrischen_jetzt()

    def vorholen(self):
        self.show()
        self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self.raise_()
        self.activateWindow()

    def umschalten(self):
        if self.isVisible() and self.isActiveWindow():
            self.hide()
        else:
            self.vorholen()

    def geaendert(self):
        self._speicheruhr.start()
        self._malen.start()

    def _zustand(self, art):
        g = self.z.geraete.get(art)
        if g:
            self._seite_bauen(art)
        akku = g.zustand.get("akku") if g else None
        if akku:
            leer = akku["prozent"] <= 15 and not akku["laedt"] and not akku["voll"]
            if leer and not self._gewarnt.get(art):
                desktop.benachrichtigen(tr("Noch {} % Akku.").format(akku['prozent']), "battery-low", tr("{} fast leer").format(g.kurz))
            if leer or akku["prozent"] > 25:
                self._gewarnt[art] = leer
        self.tray.setToolTip(NAME + "\n" + "\n".join(
            f"{d.kurz}: {d.zustand['akku']['prozent']} %" for d in list(self.z.geraete.values()) if d.zustand.get("akku")))
        self._malen.start()

    def _auffrischen_jetzt(self):
        for art in [s for s in self.nav if s in self.konfig.bekannt]:
            n = self.nav[art]
            n.da, n.akku = self.m.verbunden(art), self.m.zustand(art).get("akku")
            n.update()
        if [self.profile.itemText(i) for i in range(self.profile.count())] != self.konfig.profile:
            self.profile.clear()
            self.profile.addItems(self.konfig.profile)
        self.profile.setCurrentText(self.konfig.profil)
        self.stapel.currentWidget().auffrischen()

    def _taste(self, art, name, unten):
        if self.isVisible() and art in self.seiten:
            self.seiten[art].gedrueckt(name, unten)

    def _achse(self, schluessel, name, unten):
        if self.stapel.currentWidget() is self.seiten.get(schluessel) and self.isVisible():
            self.seiten[schluessel].live(name, unten)

    def _effekt_bild(self, schluessel):
        """Neues Bild vom Effekt. Gemalt wird nur, wenn man es auch sieht."""
        if not self.isActiveWindow():
            return
        bild, seite = self.z.laeufer(schluessel).bild, self.stapel.currentWidget()
        if seite is self.uebersicht:
            licht = self.uebersicht.tisch.licht.get(schluessel, {})
            if "bild" in licht:
                licht["bild"] = bild
                self.uebersicht.tisch.update()
        elif getattr(seite, "key", None) == schluessel and "bild" in seite.bild.licht:
            seite.bild.licht["bild"] = bild
            seite.bild.update()

    def _effekt_fehler(self, text, zeile):
        if self.stapel.currentWidget() is not self.effekte or not self.isVisible():
            self.melden(tr("Effekt: ") + (tr("Zeile {}: ").format(zeile) if zeile else "") + text)

    def melden(self, text):
        self.meldung.setText(text)
        self.meldung.adjustSize()
        self.meldung.move(self.width() - self.meldung.width() - 24, self.height() - self.meldung.height() - 20)
        self.meldung.show()
        self.meldung.raise_()
        self._meldungsuhr.start()

    # Aktionen ------------------------------------------------------------------------

    def _uebernehmen(self):
        self.uebernehmen.setEnabled(False)
        self.uebernehmen.setText(tr("Wird gesendet …"))
        self.konfig.speichern()
        self.z.uebernehmen()

    def _uebernommen(self, gut, fehler):
        self.uebernehmen.setEnabled(True)
        self.uebernehmen.setText(tr("Übernommen") if gut and not fehler else tr("Übernehmen"))
        self._knopfuhr.start()
        if fehler:
            self.melden(tr("Nicht übernommen: ") + ", ".join(fehler))
        elif not gut:
            self.melden(tr("Kein Gerät verbunden."))

    def licht_schalten(self):
        self.z.licht_aus = not self.z.licht_aus
        for art in self.m.geraete("licht"):
            if self.z.licht_aus:
                self.z.tun(art, "licht", lambda g: g.licht_setzen(self.z.DUNKEL))
            else:
                self.m.licht_senden(art)
        self._malen.start()

    def _spiel(self, profil):
        """Ein verknüpftes Spiel ist gestartet oder das letzte beendet."""
        if profil in self.konfig.profile:
            vorher = self._vor_spiel[0] if self._vor_spiel else self.konfig.profil
            self.profil_wechseln(profil)
            self._vor_spiel = vorher, profil
            self.konfig.daten["rueckkehr"] = vorher  # Falls die App vor dem Spiel endet
            self.geaendert()
        elif self._vor_spiel:
            vorher, vom_spiel = self._vor_spiel
            self._vor_spiel = None
            # Wer während des Spiels selbst umgeschaltet hat, behält seine Wahl.
            if self.konfig.profil == vom_spiel and vorher in self.konfig.profile:
                self.profil_wechseln(vorher)
            self.konfig.daten.pop("rueckkehr", None)
            self.geaendert()

    def _profil_wunsch(self, name):
        alle = self.konfig.profile
        self.profil_wechseln(name if name in alle else alle[(alle.index(self.konfig.profil) + 1) % len(alle)])

    def profil_wechseln(self, name):
        if name != self.konfig.profil:
            self.konfig.daten.pop("rueckkehr", None)  # Selbst gewählt, das soll auch nach einem Neustart gelten.
            self.konfig.waehlen(name)
            self._profil_aktiv()
            if not self.isActiveWindow():
                desktop.einblenden("preferences-desktop-peripherals", tr("Profil {}").format(name))

    def _profil_aktiv(self):
        self.z.licht_aus = False
        self.z.alles_anwenden()
        self.geaendert()

    def closeEvent(self, ereignis):
        if self.konfig.app.get("tray", True):
            ereignis.ignore()
            self.hide()
            # GNOME zeigt von Haus aus keine Symbole in der Leiste, dann sieht man nicht, dass die App noch läuft.
            if not self.tray.isSystemTrayAvailable() and not self._hinweis_gezeigt:
                self._hinweis_gezeigt = True
                # GNOME verschluckt Meldungen einer App, deren Fenster noch vorne ist, deshalb erst einen Moment danach.
                QTimer.singleShot(900, lambda: desktop.benachrichtigen(tr("Zum Öffnen noch einmal starten. Beenden geht in den Einstellungen."),
                                                                       titel=tr("{} läuft weiter").format(NAME)))
        else:
            ereignis.accept()
            QApplication.quit()

    def sizeHint(self):
        return QSize(1200, 780)

