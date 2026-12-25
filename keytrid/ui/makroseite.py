"""Makros aufnehmen, bearbeiten und testen."""
import copy
import time

from PySide6.QtCore import QEvent, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QMessageBox, QSizePolicy, QVBoxLayout, QWidget

from .. import aktionen
from . import stil
from .aktionsfeld import Belegungsliste
from .elemente import Auswahl, Zahlfeld, beschriftung, knopf
from .seiten import Kasten, rolle, spalte, zeile
from ..sprache import tr
from ..system import WINDOWS

MODI = [("einmal", tr("Einmal")), ("halten", tr("Solange gehalten")), ("wechsel", tr("An und aus"))]
MODUSTEXT = {"einmal": tr("Ein Druck spielt das Makro einmal ab."), "halten": tr("Wiederholt sich, bis du die Taste loslässt."),
             "wechsel": tr("Ein Druck startet die Wiederholung, der nächste beendet sie.")}
MAUS = {Qt.MouseButton.LeftButton: "BTN_LEFT", Qt.MouseButton.RightButton: "BTN_RIGHT", Qt.MouseButton.MiddleButton: "BTN_MIDDLE",
        Qt.MouseButton.BackButton: "BTN_SIDE", Qt.MouseButton.ForwardButton: "BTN_EXTRA"}
LAENGSTE_PAUSE = 10000


class Aufnahmefeld(QWidget):
    """Zeichnet Tasten und Mausklicks mit ihren Pausen auf, solange die Aufnahme läuft."""
    fertig = Signal(list)

    def __init__(self):
        super().__init__()
        self.laeuft, self.schritte, self._zuletzt, self._unten = False, [], 0.0, set()
        self.setFixedHeight(84)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(tr("Aufnahme"))

    def starten(self):
        self.laeuft, self.schritte, self._zuletzt, self._unten = True, [], time.monotonic(), set()
        self.setFocus()
        self.grabKeyboard()
        self.update()

    def beenden(self):
        if not self.laeuft:
            return
        self.laeuft = False
        self.releaseKeyboard()
        for taste in list(self._unten):  # Was beim Beenden noch gehalten wird, muss auch wieder hoch.
            self._schritt(taste, False)
        self.update()
        if self.schritte:
            self.schritte[0][2] = 0
            self.fertig.emit(self.schritte)

    def _schritt(self, taste, unten):
        jetzt = time.monotonic()
        pause = min(LAENGSTE_PAUSE, round((jetzt - self._zuletzt) * 1000))
        self._zuletzt = jetzt
        (self._unten.add if unten else self._unten.discard)(taste)
        self.schritte.append([taste, int(unten), pause])
        self.update()

    def event(self, ereignis):
        if self.laeuft and ereignis.type() in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease, QEvent.Type.ShortcutOverride):
            if ereignis.type() != QEvent.Type.ShortcutOverride and not ereignis.isAutoRepeat():
                code = aktionen.taste_von(ereignis)
                unten = ereignis.type() == QEvent.Type.KeyPress
                if WINDOWS and code == "KEY_RIGHTALT" and unten and self.schritte and self.schritte[-1][:2] == ["KEY_LEFTCTRL", 1]:
                    # Windows schickt vor AltGr ein Strg, das niemand gedrückt hat.
                    self._unten.discard(self.schritte.pop()[0])
                if WINDOWS and code == "KEY_SYSRQ" and not unten and code not in self._unten:
                    self._schritt(code, True)  # Druck meldet Windows erst beim Loslassen.
                if code and (unten or code in self._unten):
                    self._schritt(code, unten)
            ereignis.accept()
            return True
        return super().event(ereignis)

    def mousePressEvent(self, ereignis):
        if not self.laeuft:
            self.starten()
        elif ereignis.button() in MAUS:
            self._schritt(MAUS[ereignis.button()], True)

    def mouseReleaseEvent(self, ereignis):
        taste = MAUS.get(ereignis.button())
        if self.laeuft and taste in self._unten:
            self._schritt(taste, False)

    def focusOutEvent(self, ereignis):
        self.beenden()
        super().focusOutEvent(ereignis)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(QPen(stil.AKZENT if self.laeuft else stil.LINIE, 1.6, Qt.PenStyle.SolidLine if self.laeuft else Qt.PenStyle.DashLine))
        p.setBrush(stil.FLAECHE)
        p.drawRoundedRect(r, 10, 10)
        p.setPen(stil.TEXT)
        p.setFont(stil.schrift(14, 600))
        n = sum(s[1] for s in self.schritte)
        oben = tr("Nimmt auf: {} Tasten").format(n) if self.laeuft else tr("Hier klicken, um aufzunehmen")
        p.drawText(r.adjusted(0, 0, 0, -26), Qt.AlignmentFlag.AlignCenter, oben)
        p.setPen(stil.LEISE)
        p.setFont(stil.schrift(13))
        letzte = "  ".join(aktionen.tastenname(s[0]) for s in self.schritte if s[1])
        unten = p.fontMetrics().elidedText(letzte, Qt.TextElideMode.ElideLeft, int(r.width() - 30)) if self.laeuft and letzte else \
            tr("Tippe und klicke in diesem Feld") if self.laeuft else tr("Tasten und Mausklicks mit den Pausen dazwischen")
        p.drawText(r.adjusted(0, 28, 0, 0), Qt.AlignmentFlag.AlignCenter, unten)


class Makroseite(QWidget):
    def __init__(self, modell):
        super().__init__()
        self.setObjectName("flaeche")
        self.m, self.name, self.schritt = modell, None, None
        self.liste = Belegungsliste()
        self.liste.gewaehlt.connect(self._waehlen)
        innen = QWidget()
        innen.setLayout(spalte(self.liste, None))
        links = QWidget()
        links.setFixedWidth(230)
        links.setLayout(spalte(beschriftung(tr("Makros"), "titel"), Kasten(QVBoxLayout()), knopf(tr("Neues Makro"), klick=self._neu),
                               Kasten(QVBoxLayout()), rolle(innen), abstand=8))
        links.layout().setStretch(4, 1)

        self.feld_name = QLineEdit()
        self.feld_name.setStyleSheet("font-size: 15px; font-weight: 600;")
        self.feld_name.setMinimumWidth(240)
        self.feld_name.setAccessibleName(tr("Name des Makros"))
        self.feld_name.editingFinished.connect(self._umbenennen)
        self.probe = knopf(tr("In 3 Sekunden testen"), klick=self._proben)
        self.probe.setToolTip(tr("Wechsle in der Zeit in ein Textfeld, dort kommt das Makro an"))
        self.aufnahme = Aufnahmefeld()
        self.aufnahme.fertig.connect(self._aufgenommen)
        self.stopp = knopf(tr("Aufnahme beenden"), "haupt", self.aufnahme.beenden)
        self.modus = Auswahl(MODI)
        self.modus.gewaehlt.connect(lambda w: self._setzen(modus=w))
        self.modustext = beschriftung("", "leise")
        self.pausen = Auswahl([("echt", tr("Wie aufgenommen")), ("fest", tr("Immer gleich"))])
        self.pausen.gewaehlt.connect(lambda w: self._setzen(pause=None if w == "echt" else self.fest.value()))
        self.fest = Zahlfeld()
        self.fest.setRange(1, LAENGSTE_PAUSE)
        self.fest.setValue(30)
        self.fest.setSuffix(" ms")
        self.fest.setFixedWidth(96)
        self.fest.valueChanged.connect(lambda w: self._setzen(pause=w))
        self.schritte = Belegungsliste()
        self.schritte.HOEHE = 30
        self.schritte.gewaehlt.connect(self._schritt)
        schrittrolle = QWidget()
        schrittrolle.setLayout(spalte(self.schritte, None))
        self.pause_vor = Zahlfeld()
        self.pause_vor.setRange(0, LAENGSTE_PAUSE)
        self.pause_vor.setSuffix(" ms")
        self.pause_vor.setFixedWidth(104)
        self.pause_vor.valueChanged.connect(self._pause)
        self.k_schritt = Kasten(zeile(beschriftung(tr("Pause davor"), "leise"), self.pause_vor, knopf(tr("Hoch"), "flach", lambda: self._schieben(-1)),
                                      knopf(tr("Runter"), "flach", lambda: self._schieben(1)), knopf(tr("Entfernen"), "flach", self._weg), None, abstand=6))
        self.teil = QWidget()
        rechts = spalte(
            zeile(self.feld_name, None, self.probe, knopf(tr("Löschen"), "flach", self._loeschen), abstand=8),
            self.aufnahme, zeile(self.stopp, None),
            zeile(beschriftung(tr("Abspielen"), "abschnitt"), self.modus, self.modustext, None, abstand=14),
            zeile(beschriftung(tr("Pausen"), "abschnitt"), self.pausen, self.fest, None, abstand=14),
            rolle(schrittrolle), self.k_schritt, abstand=14)
        rechts.setContentsMargins(0, 0, 0, 0)
        rechts.setStretch(5, 1)
        self.teil.setLayout(rechts)
        self.leer = beschriftung(tr("Leg links ein Makro an und nimm es auf. Danach kannst du es bei Maus oder Tastatur auf eine Taste legen, "
                                 "unter „Makro“. In manchen Online-Spielen sind Makros verboten."), "leise", True)
        self.leer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        l = QHBoxLayout(self)
        l.setContentsMargins(28, 26, 24, 20)
        l.setSpacing(26)
        l.addWidget(links)
        l.addWidget(self.teil, 1)
        l.addWidget(self.leer, 1)
        self._uhr = QTimer(self, singleShot=True, interval=3000)
        self._uhr.timeout.connect(self._abspielen)
        self._laedt = False

    @property
    def makros(self):
        return self.m.konfig.makros

    def makro(self):
        return self.makros.get(self.name)

    def _setzen(self, **werte):
        if self.makro() is not None and not self._laedt:
            self.makro().update(werte)
            self.m.geaendert()

    def _neu(self):
        name, n = tr("Makro 1"), 1
        while name in self.makros:
            n += 1
            name = tr("Makro {}").format(n)
        self.makros[name] = {"schritte": [], "modus": "einmal", "pause": None}
        self.m.geaendert()
        self._waehlen(name)
        self.feld_name.setFocus()
        self.feld_name.selectAll()

    def _waehlen(self, name):
        self.aufnahme.beenden()
        self.name, self.schritt = name, None
        self.auffrischen()

    def _umbenennen(self):
        neu = self.feld_name.text().strip()[:40]
        if self.name and neu and neu != self.name and neu not in self.makros:
            self.m.konfig.makro_umbenennen(self.name, neu)
            self.name = neu
            self.m.geaendert()
        self.auffrischen()

    def _loeschen(self):
        f = QMessageBox(self)
        f.setWindowTitle(tr("Makro löschen"))
        f.setText(tr("„{}“ löschen? Tasten, auf denen es liegt, tun dann nichts mehr.").format(self.name))
        ja = f.addButton(tr("Löschen"), QMessageBox.ButtonRole.DestructiveRole)
        f.addButton(tr("Abbrechen"), QMessageBox.ButtonRole.RejectRole)
        f.exec()
        if f.clickedButton() is ja:
            self.makros.pop(self.name, None)
            self.m.geaendert()
            self._waehlen(next(iter(self.makros), None))

    def _aufgenommen(self, schritte):
        self._setzen(schritte=copy.deepcopy(schritte))
        self.schritt = None
        self.auffrischen()

    def _proben(self):
        self.m.z.ausfuehrer.vorbereiten()
        self.probe.setText(tr("Gleich geht es los …"))
        self.probe.setEnabled(False)
        self._uhr.start()

    def _abspielen(self):
        self.probe.setText(tr("In 3 Sekunden testen"))
        self.probe.setEnabled(True)
        if self.makro():
            self.m.z.ausfuehrer.makro(self.name, True)
            if self.makro().get("modus") != "einmal":  # Wiederholungen nur kurz zeigen
                name, unten = self.name, self.makro()["modus"] == "wechsel"
                QTimer.singleShot(1500, lambda: self.m.z.ausfuehrer.makro(name, unten))

    # Einzelne Schritte

    def _schritt(self, i):
        self.schritt = i
        self.auffrischen()

    def _pause(self, ms):
        if self._schritt_gueltig() and not self._laedt:
            self.makro()["schritte"][self.schritt][2] = ms
            self.m.geaendert()

    def _schritt_gueltig(self):
        return self.makro() is not None and self.schritt is not None and 0 <= self.schritt < len(self.makro()["schritte"])

    def _schieben(self, richtung):
        if not self._schritt_gueltig():
            return
        s, ziel = self.makro()["schritte"], self.schritt + richtung
        if 0 <= ziel < len(s):
            s[self.schritt], s[ziel] = s[ziel], s[self.schritt]
            self.schritt = ziel
            self.m.geaendert()

    def _weg(self):
        if self._schritt_gueltig():
            s = self.makro()["schritte"]
            taste, unten, _p = s.pop(self.schritt)
            # Das passende Gegenstück mit entfernen, sonst bliebe die Taste hängen.
            folge = range(self.schritt, len(s)) if unten else range(self.schritt - 1, -1, -1)
            partner = next((i for i in folge if s[i][0] == taste and s[i][1] != unten), None)
            if partner is not None:
                s.pop(partner)
            self.schritt = None
            self.m.geaendert()

    def gedrueckt(self, _name, _unten):
        pass

    def auffrischen(self):
        self._laedt = True
        if self.name not in self.makros:
            self.name, self.schritt = next(iter(self.makros), None), None
        m = self.makro()
        if self.schritt is not None and (m is None or self.schritt >= len(m["schritte"])):
            self.schritt = None
        self.liste.setzen([(n, n, "", True) for n in self.makros], self.name)
        m = self.makro()
        self.teil.setVisible(m is not None)
        self.leer.setVisible(m is None)
        if m is not None:
            if not self.feld_name.hasFocus():
                self.feld_name.setText(self.name)
            self.stopp.setVisible(self.aufnahme.laeuft)
            self.probe.setVisible(bool(m["schritte"]))
            modus, fest = m.get("modus", "einmal"), m.get("pause")
            self.modus.setzen(modus)
            self.modustext.setText(MODUSTEXT[modus])
            self.pausen.setzen("echt" if fest is None else "fest")
            self.fest.setVisible(fest is not None)
            if fest is not None and not self.fest.hasFocus():
                self.fest.setValue(fest)
            zeilen = []
            for i, (taste, unten, pause) in enumerate(m["schritte"]):
                pause = pause if fest is None else fest
                zeilen.append((i, ("↓  " if unten else "↑  ") + aktionen.tastenname(taste), tr("nach {} ms").format(pause) if pause else "sofort", bool(unten)))
            self.schritte.setzen(zeilen, self.schritt)
            self.k_schritt.setVisible(self.schritt is not None)
            self.pause_vor.setEnabled(fest is None)
            if self.schritt is not None and self.schritt < len(m["schritte"]) and not self.pause_vor.hasFocus():
                self.pause_vor.setValue(m["schritte"][self.schritt][2])
        self._laedt = False
