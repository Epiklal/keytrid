"""Kleiner Python-Editor mit Zeilennummern, Farben und Fehlermarkierung."""
import re

from PySide6.QtCore import QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QSyntaxHighlighter, QTextCharFormat, QTextCursor, QTextFormat
from PySide6.QtWidgets import QPlainTextEdit, QTextEdit, QWidget

from . import stil
from ..sprache import tr

FELD = "#151517"  # Bleibt immer dunkel, dafür sind die Farben im Code gemacht.
WOERTER = ("def return for in if elif else while and or not import from as None True False lambda break continue pass global "
           "try except with is class yield").split()
HELFER = ("mischen dunkler regenbogen rgb random math sin cos pi tasten taste_mit_namen taste zeit druecke "
          "mix darker rainbow keys key_named key time presses").split()


def _format(farbe, fett=False):
    f = QTextCharFormat()
    f.setForeground(QColor(farbe))
    if fett:
        f.setFontWeight(QFont.Weight.Bold)
    return f


class Faerber(QSyntaxHighlighter):
    REGELN = [
        (re.compile(r"\b(" + "|".join(WOERTER) + r")\b"), _format("#ff7b72")),
        (re.compile(r"\b(" + "|".join(HELFER) + r")\b"), _format("#79c0ff")),
        (re.compile(r"\b\d+(\.\d+)?\b"), _format("#e3b341")),
        (re.compile(r"\bdef\s+(\w+)"), _format("#d2a8ff", True)),
        (re.compile(r"\"[^\"\n]*\"|'[^'\n]*'"), _format("#7ee787")),
        (re.compile(r"#[^\n\"']*$"), _format("#8b949e")),
    ]

    def highlightBlock(self, text):
        for muster, form in self.REGELN:
            for t in muster.finditer(text):
                g = 1 if muster.groups and muster.pattern.startswith(r"\bdef") else 0
                self.setFormat(t.start(g), t.end(g) - t.start(g), form)


class Nummern(QWidget):
    def __init__(self, feld):
        super().__init__(feld)
        self.feld = feld

    def sizeHint(self):
        return QSize(self.feld.nummernbreite(), 0)

    def paintEvent(self, ereignis):
        self.feld.nummern_malen(ereignis)


class Codefeld(QPlainTextEdit):
    ausfuehren = Signal()

    def __init__(self):
        super().__init__()
        schrift = QFont(stil.SCHRIFT_CODE)
        schrift.setStyleHint(QFont.StyleHint.Monospace)
        schrift.setPixelSize(13)
        self.setFont(schrift)
        stil.faerben(self, lambda: f"QPlainTextEdit {{ font-family: {stil.SCHRIFT_CODE}, monospace; font-size: 13px; background: {FELD}; color: #ececee;"
                     f" border: 1px solid {stil.LINIE.name()}; border-radius: 8px; selection-background-color: #3b4a63; selection-color: #ececee; }}"
                     f" QPlainTextEdit:focus {{ border-color: {stil.MATT.name()}; }}")
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.setTabStopDistance(4 * self.fontMetrics().horizontalAdvance(" "))
        self.setAccessibleName(tr("Effekt-Code"))
        self._faerber = Faerber(self.document())
        self._nummern, self._fehler = Nummern(self), 0
        self.blockCountChanged.connect(lambda _: self._rand())
        self.updateRequest.connect(self._rollen)
        self._rand()

    def fehlerzeile(self, zeile):
        self._fehler = zeile
        marken = []
        block = self.document().findBlockByNumber(zeile - 1) if zeile else None
        if block and block.isValid():
            m = QTextEdit.ExtraSelection()
            m.format.setBackground(QColor(229, 57, 53, 60))
            m.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
            m.cursor = QTextCursor(block)
            marken.append(m)
        self.setExtraSelections(marken)
        self._nummern.update()

    # Zeilennummern

    def nummernbreite(self):
        return 20 + self.fontMetrics().horizontalAdvance("9") * max(2, len(str(self.blockCount())))

    def _rand(self):
        self.setViewportMargins(self.nummernbreite(), 6, 0, 0)

    def _rollen(self, rect, dy):
        self._nummern.scroll(0, dy) if dy else self._nummern.update(0, rect.y(), self._nummern.width(), rect.height())

    def resizeEvent(self, ereignis):
        super().resizeEvent(ereignis)
        r = self.contentsRect()
        self._nummern.setGeometry(QRect(r.left(), r.top() + 6, self.nummernbreite(), r.height() - 6))

    def nummern_malen(self, ereignis):
        p = QPainter(self._nummern)
        p.setFont(self.font())
        block = self.firstVisibleBlock()
        oben = self.blockBoundingGeometry(block).translated(self.contentOffset()).top()
        while block.isValid() and oben <= ereignis.rect().bottom():
            hoehe = self.blockBoundingRect(block).height()
            nr = block.blockNumber() + 1
            p.setPen(QColor("#ff7b72" if nr == self._fehler else "#6e6e78"))
            p.drawText(0, int(oben), self._nummern.width() - 10, int(hoehe), Qt.AlignmentFlag.AlignRight, str(nr))
            oben += hoehe
            block = block.next()

    # Tasten

    def keyPressEvent(self, ereignis):
        k, strg = ereignis.key(), ereignis.modifiers() & Qt.KeyboardModifier.ControlModifier
        c = self.textCursor()
        if strg and k in (Qt.Key.Key_S, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.ausfuehren.emit()
        elif k == Qt.Key.Key_Tab and not c.hasSelection():
            c.insertText(" " * (4 - c.positionInBlock() % 4))
        elif k in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab):
            self._einruecken(k == Qt.Key.Key_Tab)
        elif k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            zeile = c.block().text()[:c.positionInBlock()]
            rand = len(zeile) - len(zeile.lstrip(" "))
            c.insertText("\n" + " " * (rand + (4 if zeile.rstrip().endswith(":") else 0)))
            self.ensureCursorVisible()
        elif k == Qt.Key.Key_Backspace and not c.hasSelection() and c.positionInBlock() and \
                not c.block().text()[:c.positionInBlock()].strip():
            for _ in range((c.positionInBlock() - 1) % 4 + 1):
                c.deletePreviousChar()
        else:
            super().keyPressEvent(ereignis)

    def _einruecken(self, rein):
        c = self.textCursor()
        erste, letzte = self.document().findBlock(c.selectionStart()), self.document().findBlock(c.selectionEnd())
        c.beginEditBlock()
        block = erste
        while block.isValid() and block.blockNumber() <= letzte.blockNumber():
            z = QTextCursor(block)
            if rein:
                z.insertText("    ")
            else:
                for _ in range(min(4, len(block.text()) - len(block.text().lstrip(" ")))):
                    z.deleteChar()
            block = block.next()
        c.endEditBlock()
