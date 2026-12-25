"""Benachrichtigungen und die kurze Einblendung, zum Beispiel „1600 DPI“."""
import ctypes as c

from PySide6.QtCore import QObject, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QFontMetrics, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QWidget

from ..name import NAME


class _Bote(QObject):
    """Bringt Meldungen aus den Arbeitsthreads in den Thread der Oberfläche."""
    nachricht = Signal(str, str, int)  # Titel, Text, Dauer in Millisekunden
    einblendung = Signal(str)


bote = _Bote()


def anmelden():
    """Unter diesem Namen gruppiert Windows das Fenster in der Taskleiste und nennt die App in Benachrichtigungen."""
    c.windll.shell32.SetCurrentProcessExplicitAppUserModelID(f"Epiklal.{NAME}")


class Einblendung(QWidget):
    """Text am unteren Bildschirmrand, der nach kurzer Zeit verschwindet und keine Klicks abfängt."""
    DAUER = 1500

    def __init__(self):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.WindowTransparentForInput | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self._text = ""
        self._uhr = QTimer(self, singleShot=True, interval=self.DAUER)
        self._uhr.timeout.connect(self.hide)

    def zeigen(self, text):
        from ..ui import stil
        self._text, self._schrift = text, stil.schrift(20, 600)
        self.resize(QFontMetrics(self._schrift).horizontalAdvance(text) + 56, 60)
        platz = (QGuiApplication.screenAt(self.cursor().pos()) or QGuiApplication.primaryScreen()).availableGeometry()
        self.move(platz.center().x() - self.width() // 2, platz.bottom() - self.height() - 60)
        self.show()
        self.update()
        self._uhr.start()

    def paintEvent(self, _):
        from ..ui import stil
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(stil.LINIE, 1))
        p.setBrush(stil.FLAECHE)
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 12, 12)
        p.setFont(self._schrift)
        p.setPen(stil.TEXT)
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self._text)


class Anzeige(QObject):
    """Verbindet den Boten mit dem Symbol im Infobereich und der Einblendung."""

    def __init__(self, tray):
        super().__init__(tray)
        self._tray, self._einblendung = tray, Einblendung()
        bote.nachricht.connect(self._nachricht)
        bote.einblendung.connect(self._einblenden)

    def _nachricht(self, titel, text, dauer):
        # Ohne Text zeigt Windows die Meldung nicht an.
        titel, text = (titel, text) if text else (NAME, titel)
        self._tray.showMessage(titel, text, self._tray.icon(), dauer)

    def _einblenden(self, text):
        self._einblendung.zeigen(text)
