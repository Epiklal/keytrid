"""Editor für die Belegung eines Knopfes oder einer G-Taste."""
import configparser
import glob
import os
import re

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QPainter, QPen
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QPushButton, QSizePolicy, QVBoxLayout,
    QWidget,
)

from .. import aktionen
from . import stil
from .elemente import Klappliste, beschriftung, knopf, leeren
from ..sprache import tr
from ..system import WINDOWS

FUER_MAUS = [a for a, _ in aktionen.AKTIONEN]
FUER_LENKRAD = [a for a in FUER_MAUS if a not in ("aus", "scroll_links", "scroll_rechts")]
FUER_GTASTEN = [a for a in FUER_MAUS if a not in ("standard", "scroll_links", "scroll_rechts")]


def programme():
    """Installierte Programme als (Name, Befehl)."""
    if WINDOWS:
        from ..windows import programme as startmenue
        return startmenue.alle()
    ordner = [os.path.expanduser("~/.local/share")] + (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
    gefunden = {}
    for o in ordner:
        for datei in glob.glob(os.path.join(o, "applications", "*.desktop")):
            c = configparser.ConfigParser(interpolation=None, strict=False)
            c.optionxform = str
            try:
                c.read(datei, encoding="utf-8")
                d = c["Desktop Entry"]
            except (configparser.Error, KeyError, UnicodeDecodeError, OSError):
                continue
            if d.get("Type") != "Application" or d.get("NoDisplay") == "true" or d.get("Hidden") == "true" or not d.get("Exec"):
                continue
            befehl = re.sub(r"\s*%[a-zA-Z]", "", d["Exec"]).strip()
            if d.get("Terminal") == "true":
                befehl = "konsole -e " + befehl
            gefunden.setdefault(d.get("Name[de]") or d.get("Name") or os.path.basename(datei), befehl)
    return sorted(gefunden.items(), key=lambda x: x[0].lower())


class ProgrammWahl(QDialog):
    def __init__(self, eltern):
        super().__init__(eltern)
        self.setWindowTitle(tr("Programm wählen"))
        self.resize(420, 520)
        self.ergebnis = None
        l = QVBoxLayout(self)
        self.suche = QLineEdit()
        self.suche.setPlaceholderText(tr("Suchen"))
        self.liste = QListWidget()
        stil.faerben(self.liste, lambda: f"QListWidget {{ background: {stil.FLAECHE.name()}; border: 1px solid {stil.LINIE.name()};"
                     f" border-radius: 7px; }} QListWidget::item {{ padding: 7px; }}"
                     f" QListWidget::item:selected {{ background: {stil.AKZENT.name()}; color: {stil.AUF_AKZENT.name()}; }}")
        for name, befehl in programme():
            e = QListWidgetItem(name)
            e.setData(Qt.ItemDataRole.UserRole, befehl)
            self.liste.addItem(e)
        l.addWidget(self.suche)
        l.addWidget(self.liste)
        self.suche.textChanged.connect(self._filtern)
        self.suche.returnPressed.connect(lambda: self._fertig(self.liste.currentItem()))
        self.liste.itemActivated.connect(self._fertig)
        self.liste.itemClicked.connect(self._fertig)

    def _filtern(self, text):
        erster = None
        for i in range(self.liste.count()):
            e = self.liste.item(i)
            e.setHidden(text.lower() not in e.text().lower())
            if not e.isHidden() and erster is None:
                erster = e
        self.liste.setCurrentItem(erster)

    def _fertig(self, eintrag):
        if eintrag:
            self.ergebnis = (eintrag.text(), eintrag.data(Qt.ItemDataRole.UserRole))
            self.accept()


class Aufnahme(QPushButton):
    """Nimmt nach einem Klick die nächste gedrückte Kombination auf."""
    aufgenommen = Signal(list)

    def __init__(self, tasten):
        self._laeuft, self._unten, self._alle = False, set(), []
        super().__init__()
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumWidth(220)
        self.zeigen(tasten)
        self.clicked.connect(self._start)

    def zeigen(self, tasten):
        self._tasten = tasten
        self.setText(" + ".join(aktionen.tastenname(t) for t in tasten) or tr("Klicken, dann Taste drücken"))

    def _start(self):
        self._laeuft, self._unten, self._alle = True, set(), []
        self.setText(tr("Jetzt drücken …"))
        self.grabKeyboard()

    def _ende(self):
        self._laeuft = False
        self.releaseKeyboard()
        if self._alle:
            mods = [t for t in self._alle if t in aktionen.MODIFIER]
            self._tasten = mods + [t for t in self._alle if t not in aktionen.MODIFIER]
            self.aufgenommen.emit(self._tasten)
        self.zeigen(self._tasten)

    def event(self, ereignis):
        # Tab und Umschalt+Tab würden sonst den Fokus verschieben.
        if self._laeuft and ereignis.type() == ereignis.Type.KeyPress:
            self.keyPressEvent(ereignis)
            return True
        return super().event(ereignis)

    def keyPressEvent(self, ereignis):
        if not self._laeuft:
            return super().keyPressEvent(ereignis)
        code = aktionen.taste_von(ereignis)
        if WINDOWS and code == "KEY_RIGHTALT" and self._alle[-1:] == ["KEY_LEFTCTRL"]:
            # Windows schickt vor AltGr ein Strg, das niemand gedrückt hat.
            self._unten.discard(self._alle.pop())
        if code and not ereignis.isAutoRepeat():
            self._unten.add(code)
            if code not in self._alle:
                self._alle.append(code)

    def keyReleaseEvent(self, ereignis):
        if not self._laeuft:
            return super().keyReleaseEvent(ereignis)
        if not ereignis.isAutoRepeat():
            code = aktionen.taste_von(ereignis)
            if WINDOWS and code == "KEY_SYSRQ" and code not in self._alle:
                self._alle.append(code)  # Druck meldet Windows erst beim Loslassen.
            self._unten.discard(code)
            if not self._unten and self._alle:
                self._ende()

    def focusOutEvent(self, ereignis):
        if self._laeuft:
            self._ende()
        super().focusOutEvent(ereignis)


class Umschalttaste(QPushButton):
    def __init__(self, text, an):
        super().__init__(text)
        self.setCheckable(True)
        self.setChecked(an)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        stil.faerben(self, lambda: f"QPushButton {{ padding: 7px 11px; color: {stil.LEISE.name()}; }}"
                     f"QPushButton:checked {{ background: {stil.LINIE.name()}; border-color: {stil.AKZENT.name()}; color: {stil.TEXT.name()}; }}")


class AktionsEditor(QWidget):
    geaendert = Signal(dict)

    def __init__(self, erlaubt, konfig):
        super().__init__()
        self.erlaubt, self.konfig = erlaubt, konfig
        self.aktion = {"typ": "standard"}
        l = QVBoxLayout(self)
        l.setContentsMargins(0, 0, 0, 0)
        l.setSpacing(12)
        kopf = QHBoxLayout()
        self.titel = beschriftung("", "abschnitt")
        self.typ = Klappliste()
        self.typ.setMinimumWidth(240)
        for a in erlaubt:
            self.typ.addItem(aktionen.AKTIONSNAME[a], a)
        self.typ.activated.connect(self._typ_neu)
        kopf.addWidget(self.titel)
        kopf.addStretch()
        kopf.addWidget(self.typ)
        l.addLayout(kopf)
        self.details = QHBoxLayout()
        self.details.setSpacing(8)
        l.addLayout(self.details)
        self.setMinimumHeight(92)

    def setzen(self, titel, aktion, vorgabe=None):
        aktion = dict(aktion or {"typ": "standard" if "standard" in self.erlaubt else "aus"})
        if titel == self.titel.text() and aktion == self.aktion:
            return  # Ein Neuaufbau würde eine laufende Eingabe abbrechen.
        self.titel.setText(titel)
        standard = self.typ.findData("standard")
        if standard >= 0:
            self.typ.setItemText(standard, tr("Standard ({})").format(aktionen.beschreiben(vorgabe)) if vorgabe else tr("Standard"))
        self.aktion = aktion
        self.typ.setCurrentIndex(max(0, self.typ.findData(self.aktion["typ"])))
        self._details()

    def _typ_neu(self, _):
        typ = self.typ.currentData()
        if typ != self.aktion["typ"]:
            self.aktion = {"typ": typ}
            if typ == "medien":
                self.aktion["taste"] = aktionen.MEDIEN[0][0]
            self._details()
            self.geaendert.emit(dict(self.aktion))

    def _setze(self, **werte):
        self.aktion.update(werte)
        self.geaendert.emit(dict(self.aktion))

    def _details(self):
        leeren(self.details)
        typ = self.aktion["typ"]
        if typ == "taste":
            tasten = self.aktion.get("tasten", [])
            aufnahme = Aufnahme(tasten)
            schalter = {}

            def aus_aufnahme(neu):
                for m, s in schalter.items():
                    s.setChecked(m in neu)
                self._setze(tasten=neu)

            def mod(m, an):
                neu = [t for t in self.aktion.get("tasten", []) if t != m]
                if an:
                    neu.insert(0, m)
                aufnahme.zeigen(neu)
                self._setze(tasten=neu)

            for m in ("KEY_LEFTCTRL", "KEY_LEFTSHIFT", "KEY_LEFTALT", "KEY_LEFTMETA"):
                s = schalter[m] = Umschalttaste(aktionen.tastenname(m), m in tasten)
                s.clicked.connect(lambda an, m=m: mod(m, an))
                self.details.addWidget(s)
            aufnahme.aufgenommen.connect(aus_aufnahme)
            self.details.addWidget(aufnahme, 1)
        elif typ == "medien":
            c = Klappliste()
            for code, name in aktionen.MEDIEN:
                c.addItem(name, code)
            c.setCurrentIndex(max(0, c.findData(self.aktion.get("taste"))))
            c.activated.connect(lambda _: self._setze(taste=c.currentData()))
            self.details.addWidget(c, 1)
        elif typ == "befehl":
            feld = QLineEdit(self.aktion.get("befehl", ""))
            feld.setPlaceholderText(tr("Befehl, zum Beispiel: notepad") if WINDOWS else tr("Befehl, zum Beispiel: konsole"))

            def text():
                if feld.text() != self.aktion.get("befehl", ""):
                    self.aktion.pop("name", None)
                    self._setze(befehl=feld.text())

            def waehlen():
                d = ProgrammWahl(self)
                if d.exec() and d.ergebnis:
                    feld.setText(d.ergebnis[1])
                    self._setze(name=d.ergebnis[0], befehl=d.ergebnis[1])

            feld.editingFinished.connect(text)
            self.details.addWidget(feld, 1)
            self.details.addWidget(knopf(tr("Programm wählen"), klick=waehlen))
        elif typ == "makro":
            c = Klappliste()
            for n in self.konfig.makros:
                c.addItem(n, n)
            if not c.count():
                self.details.addWidget(beschriftung(tr("Leg zuerst links unter „Makros“ eines an."), "leise"), 1)
                return
            c.setCurrentIndex(c.findData(self.aktion.get("name", "")))
            c.setPlaceholderText(tr("Makro wählen"))
            c.activated.connect(lambda _: self._setze(name=c.currentData()))
            self.details.addWidget(c, 1)
        elif typ == "profil":
            c = Klappliste()
            c.addItem(tr("Nächstes Profil"), "")
            for n in self.konfig.profile:
                c.addItem(n, n)
            c.setCurrentIndex(max(0, c.findData(self.aktion.get("name", ""))))
            c.activated.connect(lambda _: self._setze(name=c.currentData()))
            self.details.addWidget(c, 1)
        else:
            self.details.addStretch()


class Belegungsliste(QWidget):
    """Zeilen aus Knopfname und Aktion."""
    gewaehlt = Signal(object)
    HOEHE = 36

    def __init__(self):
        super().__init__()
        self.zeilen, self.aktiv, self._ueber, self.unten = [], None, None, set()
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def setzen(self, zeilen, aktiv):
        """zeilen: [(Schlüssel, Name, Text, geändert)]"""
        self.zeilen, self.aktiv = zeilen, aktiv
        self.setFixedHeight(len(zeilen) * self.HOEHE + 2)
        self.update()

    def _bei(self, y):
        i = int(y // self.HOEHE)
        return self.zeilen[i][0] if 0 <= i < len(self.zeilen) else None

    def mouseMoveEvent(self, ereignis):
        self._ueber = self._bei(ereignis.position().y())
        self.update()

    def leaveEvent(self, _):
        self._ueber = None
        self.update()

    def mousePressEvent(self, ereignis):
        s = self._bei(ereignis.position().y())
        if s is not None:
            self.gewaehlt.emit(s)

    def keyPressEvent(self, ereignis):
        r = {Qt.Key.Key_Up: -1, Qt.Key.Key_Down: 1}.get(ereignis.key())
        folge = [z[0] for z in self.zeilen]
        if r and folge:
            i = folge.index(self.aktiv) if self.aktiv in folge else 0
            self.gewaehlt.emit(folge[max(0, min(len(folge) - 1, i + r))])
        else:
            super().keyPressEvent(ereignis)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setOpacity(1 if self.isEnabled() else 0.45)
        for i, (schluessel, name, text, geaendert) in enumerate(self.zeilen):
            r = QRectF(0, i * self.HOEHE, self.width(), self.HOEHE)
            aktiv = schluessel == self.aktiv
            if aktiv or schluessel == self._ueber or schluessel in self.unten:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(stil.AKZENT if schluessel in self.unten else stil.FLAECHE2 if aktiv else stil.FLAECHE)
                p.drawRoundedRect(r.adjusted(0, 1, 0, -1), 7, 7)
            elif i:
                p.setPen(QPen(stil.FLAECHE2, 1))
                p.drawLine(r.topLeft(), r.topRight())
            p.setFont(stil.schrift(14, 600 if aktiv else 400))
            unten = schluessel in self.unten
            p.setPen(stil.AUF_AKZENT if unten else stil.TEXT)
            p.drawText(r.adjusted(14, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, name)
            p.setFont(stil.schrift(14))
            p.setPen(stil.AUF_AKZENT if unten else stil.TEXT if geaendert else stil.LEISE)
            p.drawText(r.adjusted(0, 0, -14, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, text)
