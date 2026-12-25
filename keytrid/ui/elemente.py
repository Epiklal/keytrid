"""Selbst gezeichnete Bedienelemente."""
import colorsys

from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QConicalGradient, QImage, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QComboBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSizePolicy, QSpinBox, QVBoxLayout,
    QWidget,
)

from . import stil
from ..sprache import tr

FARBEN = ("#ff2a20", "#ff6a00", "#ffc400", "#7dff00", "#00ff5a", "#00ffe0", "#0090ff", "#2030ff", "#8a00ff",
          "#ff00c8", "#ff4d7a", "#ffffff")


def beschriftung(text, rolle=None, umbruch=False):
    w = QLabel(text)
    if rolle:
        w.setProperty("rolle", rolle)
    w.setWordWrap(umbruch)
    return w


def knopf(text, rolle=None, klick=None):
    w = QPushButton(text)
    if rolle:
        w.setProperty("rolle", rolle)
    w.setCursor(Qt.CursorShape.PointingHandCursor)
    if klick:
        w.clicked.connect(lambda _=False: klick())
    return w


def leeren(layout):
    while layout.count():
        teil = layout.takeAt(0)
        if teil.widget():
            teil.widget().hide()
            teil.widget().deleteLater()
        elif teil.layout():
            leeren(teil.layout())


class Klappliste(QComboBox):
    """QComboBox mit gezeichnetem Pfeil und ohne versehentliches Umschalten beim Scrollen."""

    def wheelEvent(self, ereignis):
        ereignis.ignore()

    def paintEvent(self, ereignis):
        super().paintEvent(ereignis)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(stil.LEISE if self.isEnabled() else stil.MATT, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        x, y = self.width() - 17, self.height() / 2
        p.drawPolyline([QPointF(x - 4, y - 2), QPointF(x, y + 2), QPointF(x + 4, y - 2)])


class Zahlfeld(QSpinBox):
    """QSpinBox ohne Pfeile. Neuere Qt-Versionen lassen den Innenabstand aus dem Stylesheet weg, deshalb rückt sie den Text selbst zurecht."""

    def _ausrichten(self):
        self.lineEdit().setGeometry(self.rect().adjusted(11, 3, -11, -3))

    def resizeEvent(self, ereignis):
        super().resizeEvent(ereignis)
        self._ausrichten()

    def showEvent(self, ereignis):
        super().showEvent(ereignis)
        self._ausrichten()

    def changeEvent(self, ereignis):
        super().changeEvent(ereignis)
        self._ausrichten()


class Schalter(QWidget):
    geschaltet = Signal(bool)

    def __init__(self, an=False, name=""):
        super().__init__()
        self._an = an
        self.setFixedSize(44, 26)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(name)

    def an(self):
        return self._an

    def setzen(self, an):
        self._an = bool(an)
        self.update()

    def _umlegen(self):
        self._an = not self._an
        self.update()
        self.geschaltet.emit(self._an)

    def mouseReleaseEvent(self, ereignis):
        if self.rect().contains(ereignis.position().toPoint()):
            self._umlegen()

    def keyPressEvent(self, ereignis):
        if ereignis.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return):
            self._umlegen()
        else:
            super().keyPressEvent(ereignis)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        p.setPen(QPen(stil.AKZENT if self.hasFocus() else (stil.AKZENT if self._an else stil.MATT), 1.4))
        p.setBrush(stil.AKZENT if self._an else stil.FLAECHE2)
        p.setOpacity(1 if self.isEnabled() else 0.4)
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(stil.AUF_AKZENT if self._an else stil.LEISE)
        d = r.height() - 7
        x = r.right() - d - 3.5 if self._an else r.left() + 3.5
        p.drawEllipse(QRectF(x, r.top() + 3.5, d, d))


class Auswahl(QWidget):
    """Nebeneinanderliegende Möglichkeiten, eine ist gewählt."""
    gewaehlt = Signal(object)

    def __init__(self, punkte=(), wert=None, reiter=False):
        super().__init__()
        self._reiter = reiter
        self._punkte, self._wert, self._ueber = [], wert, None
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self.punkte_setzen(punkte)

    def punkte_setzen(self, punkte):
        self._punkte = list(punkte)
        self.updateGeometry()
        self.update()

    def wert(self):
        return self._wert

    def setzen(self, wert):
        self._wert = wert
        self.update()

    def _schrift(self):
        return stil.schrift(15 if self._reiter else 13, 600)

    def _felder(self):
        from PySide6.QtGui import QFontMetricsF
        fm, x, felder = QFontMetricsF(self._schrift()), 0.0 if self._reiter else 3.0, []
        rand = 12 if self._reiter else 13
        for wert, text in self._punkte:
            b = fm.horizontalAdvance(text) + 2 * rand
            felder.append((wert, text, QRectF(x, 3, b, self.height() - 6)))
            x += b + (6 if self._reiter else 0)
        return felder, x + 3

    def sizeHint(self):
        return QSize(int(self._felder()[1]) + 1, 38)

    minimumSizeHint = sizeHint

    def _bei(self, punkt):
        return next((w for w, _t, r in self._felder()[0] if r.contains(punkt)), None)

    def mouseMoveEvent(self, ereignis):
        self._ueber = self._bei(ereignis.position())
        self.update()

    def leaveEvent(self, _):
        self._ueber = None
        self.update()

    def mousePressEvent(self, ereignis):
        wert = self._bei(ereignis.position())
        if wert is not None:
            self._waehlen(wert)

    def keyPressEvent(self, ereignis):
        werte = [w for w, _ in self._punkte]
        schritt = {Qt.Key.Key_Left: -1, Qt.Key.Key_Right: 1}.get(ereignis.key())
        if schritt and werte:
            i = werte.index(self._wert) if self._wert in werte else 0
            self._waehlen(werte[max(0, min(len(werte) - 1, i + schritt))])
        else:
            super().keyPressEvent(ereignis)

    def _waehlen(self, wert):
        if wert != self._wert:
            self._wert = wert
            self.update()
            self.gewaehlt.emit(wert)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setOpacity(1 if self.isEnabled() else 0.4)
        p.setFont(self._schrift())
        if not self._reiter:
            p.setPen(QPen(stil.MATT if self.hasFocus() else stil.LINIE, 1))
            p.setBrush(stil.FLAECHE)
            p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 9, 9)
        for wert, text, r in self._felder()[0]:
            aktiv = wert == self._wert
            if aktiv and not self._reiter:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(stil.LINIE)
                p.drawRoundedRect(r, 7, 7)
            if aktiv and self._reiter:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(stil.AKZENT)
                p.drawRoundedRect(QRectF(r.left() + 12, r.bottom() - 1, r.width() - 24, 3), 1.5, 1.5)
            p.setPen(stil.TEXT if aktiv or wert == self._ueber else stil.LEISE)
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, text)


class Regler(QWidget):
    """Schieberegler. `marken` sind anspringbare Stellen, `skala` kann krumm sein."""
    bewegt = Signal(int)

    def __init__(self, lo, hi, wert, schritt=1, marken=(), farbe=None, log=False, name=""):
        super().__init__()
        self.lo, self.hi, self.schritt = lo, hi, schritt
        self._wert, self.marken, self.farbe, self.log = wert, list(marken), farbe, log
        self.setMinimumHeight(28)
        self.setMinimumWidth(140)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(name)
        self._zieht = False

    def sizeHint(self):
        return QSize(260, 28)

    def wert(self):
        return self._wert

    def setzen(self, wert):
        if not self._zieht and wert is not None:
            self._wert = max(self.lo, min(self.hi, wert))
            self.update()

    def _anteil(self, wert):
        if self.log:
            import math
            return math.log(max(wert, self.lo) / self.lo) / math.log(self.hi / self.lo)
        return (wert - self.lo) / ((self.hi - self.lo) or 1)

    def _x(self, wert):
        return 9 + self._anteil(wert) * (self.width() - 18)

    def _aus_x(self, x):
        t = max(0.0, min(1.0, (x - 9) / (self.width() - 18)))
        for m in self.marken:
            if abs(self._x(m) - x) < 5:
                return m
        roh = self.lo * (self.hi / self.lo) ** t if self.log else self.lo + t * (self.hi - self.lo)
        return int(max(self.lo, min(self.hi, round(roh / self.schritt) * self.schritt)))

    def _ziehen(self, wert):
        if wert != self._wert:
            self._wert = wert
            self.update()
            self.bewegt.emit(wert)

    def mousePressEvent(self, ereignis):
        self._zieht = True
        self._ziehen(self._aus_x(ereignis.position().x()))

    def mouseMoveEvent(self, ereignis):
        if self._zieht:
            self._ziehen(self._aus_x(ereignis.position().x()))

    def mouseReleaseEvent(self, _):
        self._zieht = False

    def keyPressEvent(self, ereignis):
        r = {Qt.Key.Key_Left: -1, Qt.Key.Key_Down: -1, Qt.Key.Key_Right: 1, Qt.Key.Key_Up: 1}.get(ereignis.key())
        if r:
            self._ziehen(int(max(self.lo, min(self.hi, self._wert + r * self.schritt))))
        else:
            super().keyPressEvent(ereignis)

    def wheelEvent(self, ereignis):
        ereignis.ignore()  # sonst verstellt man beim Scrollen der Seite versehentlich Werte

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setOpacity(1 if self.isEnabled() else 0.4)
        y, x = self.height() / 2, self._x(self._wert)
        farbe = self.farbe or stil.AKZENT
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(stil.LINIE)
        p.drawRoundedRect(QRectF(9, y - 2, self.width() - 18, 4), 2, 2)
        p.setBrush(farbe)
        if self.lo < 0 < self.hi:
            m = self._x(0)
            p.drawRoundedRect(QRectF(min(m, x), y - 2, abs(x - m), 4), 2, 2)
        else:
            p.drawRoundedRect(QRectF(9, y - 2, x - 9, 4), 2, 2)
        for m in self.marken:
            p.setBrush(farbe if m <= self._wert else stil.MATT)
            p.drawEllipse(QPointF(self._x(m), y), 3.2, 3.2)
        if self.hasFocus():
            ring = QColor(farbe)
            ring.setAlpha(70)
            p.setBrush(ring)
            p.drawEllipse(QPointF(x, y), 12, 12)
        p.setBrush(QColor("#f4f4f5"))
        if stil.HELL:
            p.setPen(QPen(farbe, 1.6))
        p.drawEllipse(QPointF(x, y), 7.5, 7.5)


class Akku(QWidget):
    def __init__(self):
        super().__init__()
        self.stand = None
        self.setFixedSize(58, 18)

    def setzen(self, stand):
        self.stand = stand
        self.setToolTip("" if not stand else (tr("Voll geladen") if stand["voll"] else tr("Lädt") if stand["laedt"] else tr("Akku")))
        self.update()

    def paintEvent(self, _):
        if not self.stand:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        n = self.stand["prozent"]
        farbe = stil.GUT if self.stand["laedt"] or self.stand["voll"] else (stil.WARNUNG if n <= 20 else stil.LEISE)
        p.setPen(QPen(stil.MATT, 1.2))
        p.drawRoundedRect(QRectF(1, 4, 19, 10), 2.5, 2.5)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(stil.MATT)
        p.drawRoundedRect(QRectF(21, 7, 2, 4), 1, 1)
        p.setBrush(farbe)
        p.drawRoundedRect(QRectF(3, 6, max(1.5, 15 * n / 100), 6), 1, 1)
        p.setPen(stil.LEISE)
        p.setFont(stil.schrift(12, 600))
        p.drawText(QRectF(27, 0, 31, 18), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, str(n))


class Farbfeld(QWidget):
    """Farbrad: Winkel ist der Farbton, Abstand die Sättigung."""
    gewaehlt = Signal(str)

    def __init__(self, farbe="#ff2a20", groesse=148):
        super().__init__()
        self.setFixedSize(groesse, groesse)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self._bild = None
        self.setzen(farbe)

    def setzen(self, farbe):
        c = QColor(farbe)
        self.h, self.s, self.v = max(0.0, c.hsvHueF()), c.hsvSaturationF(), c.valueF()
        self.update()

    def _rad(self):
        n = 2 * self.width()
        bild = QImage(n, n, QImage.Format.Format_ARGB32_Premultiplied)
        bild.fill(0)
        p = QPainter(bild)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        ton = QConicalGradient(n / 2, n / 2, 0)
        for i in range(25):
            ton.setColorAt(i / 24, QColor.fromHsvF((i / 24) % 1, 1, 1))
        p.setBrush(ton)
        p.drawEllipse(2, 2, n - 4, n - 4)
        from PySide6.QtGui import QRadialGradient
        weiss = QRadialGradient(n / 2, n / 2, n / 2 - 2)
        for i in range(9):
            c = QColor("white")
            c.setAlphaF(1 - i / 8)
            weiss.setColorAt(i / 8, c)
        p.setBrush(weiss)
        p.drawEllipse(2, 2, n - 4, n - 4)
        p.end()
        bild.setDevicePixelRatio(2)
        return bild

    def _nehmen(self, punkt):
        import math
        m = self.width() / 2
        dx, dy = punkt.x() - m, m - punkt.y()
        self.h = (math.atan2(dy, dx) / (2 * math.pi)) % 1
        self.s, self.v = min(1.0, math.hypot(dx, dy) / (m - 1)), 1.0
        self.update()
        r, g, b = colorsys.hsv_to_rgb(self.h, self.s, 1)
        self.gewaehlt.emit("#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255)))

    def mousePressEvent(self, ereignis):
        self._nehmen(ereignis.position())

    def mouseMoveEvent(self, ereignis):
        self._nehmen(ereignis.position())

    def paintEvent(self, _):
        import math
        if self._bild is None:
            self._bild = self._rad()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setOpacity(1 if self.isEnabled() else 0.35)
        p.drawImage(0, 0, self._bild)
        m = self.width() / 2
        x = m + math.cos(self.h * 2 * math.pi) * self.s * (m - 9)
        y = m - math.sin(self.h * 2 * math.pi) * self.s * (m - 9)
        p.setPen(QPen(QColor(0, 0, 0, 160), 4))
        p.setBrush(QColor.fromHsvF(self.h, self.s, self.v))
        p.drawEllipse(QPointF(x, y), 7, 7)
        p.setPen(QPen(QColor("white"), 2))
        p.drawEllipse(QPointF(x, y), 7, 7)


class Tupfer(QWidget):
    """Kleine Farbfläche zum Anklicken."""
    gewaehlt = Signal(str)

    def __init__(self, farbe, groesse=26):
        super().__init__()
        self.farbe, self.aktiv = farbe, False
        self.setFixedSize(groesse, groesse)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(farbe)

    def mousePressEvent(self, _):
        self.gewaehlt.emit(self.farbe)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        blass = stil.kontrast(QColor(self.farbe), stil.GRUND) < 1.25  # Schwarz auf Schwarz oder Weiß auf Weiß
        p.setPen(QPen(stil.TEXT, 2) if self.aktiv else QPen(stil.MATT, 1.4) if blass else Qt.PenStyle.NoPen)
        p.setBrush(QColor(self.farbe))
        rand = 1.5 if self.aktiv else 3.5
        p.drawEllipse(r.adjusted(rand, rand, -rand, -rand))


class Weltkachel(QWidget):
    """Kleine Vorschau einer Farbwelt zum Anklicken."""
    gewaehlt = Signal(str)

    def __init__(self, welt, name):
        super().__init__()
        self.welt, self.name, self.aktiv, self.einstellung = welt, name, False, {}
        self.setFixedSize(82, 78)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(tr("Farbwelt {}").format(name))

    def mousePressEvent(self, _):
        self.gewaehlt.emit(self.welt)

    def keyPressEvent(self, ereignis):
        if ereignis.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.gewaehlt.emit(self.welt)
        else:
            super().keyPressEvent(ereignis)

    def _fenster(self, p, r, grund, text):
        p.setPen(Qt.PenStyle.NoPen)
        p.fillRect(r, grund)
        p.fillRect(QRectF(r.left(), r.top(), 20, r.height()), stil.mischen(grund, text, 0.08))
        p.setBrush(stil.mischen(grund, text, 0.64))
        for y, breite in ((11, 34), (19, 24)):
            p.drawRoundedRect(QRectF(r.left() + 27, r.top() + y, breite, 3), 1.5, 1.5)
        p.setBrush(stil.AKZENT)
        p.drawRoundedRect(QRectF(r.left() + 27, r.top() + 31, 20, 8), 3, 3)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r, form = QRectF(2, 2, 78, 52), QPainterPath()
        form.addRoundedRect(r, 8, 8)
        p.save()
        p.setClipPath(form)
        if self.welt == "system":  # Halb dunkel, halb hell
            self._fenster(p, r, *(QColor(c) for c in stil.WELTEN["schwarz"][1:]))
            schnitt = QPainterPath(QPointF(r.right(), r.top()))
            for punkt in (r.bottomRight(), r.bottomLeft()):
                schnitt.lineTo(punkt)
            p.setClipPath(schnitt, Qt.ClipOperation.IntersectClip)
            self._fenster(p, r, *(QColor(c) for c in stil.WELTEN["hell"][1:]))
        else:
            self._fenster(p, r, *stil.welt_farben({**self.einstellung, "welt": self.welt}))
        p.restore()
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(stil.AKZENT if self.aktiv or self.hasFocus() else stil.LINIE, 2 if self.aktiv else 1.2))
        p.drawPath(form)
        p.setFont(stil.schrift(12, 600 if self.aktiv else 400))
        p.setPen(stil.TEXT if self.aktiv else stil.LEISE)
        p.drawText(QRectF(0, 58, 82, 18), Qt.AlignmentFlag.AlignCenter, self.name)


class Farbwahl(QWidget):
    gewaehlt = Signal(str)

    def __init__(self, farbe="#ff2a20", klein=False):
        super().__init__()
        aussen = QHBoxLayout(self)
        aussen.setContentsMargins(0, 0, 0, 0)
        aussen.setSpacing(20)
        self.rad = Farbfeld(farbe, 104 if klein else 148)
        aussen.addWidget(self.rad)
        rechts = QVBoxLayout()
        rechts.setSpacing(12)
        gitter = QGridLayout()
        gitter.setSpacing(8)
        self.tupfer = []
        # In Effekten ist Schwarz eine echte Farbe: Die Taste geht aus.
        for i, f in enumerate(FARBEN[:10] + ("#ffffff", "#000000") if klein else FARBEN):
            t = Tupfer(f)
            t.gewaehlt.connect(self._neu)
            gitter.addWidget(t, i // 6, i % 6)
            self.tupfer.append(t)
        rechts.addStretch()
        rechts.addLayout(gitter)
        self.hexa = QLineEdit(farbe)
        self.hexa.setMaxLength(7)
        self.hexa.setFixedWidth(96)
        self.hexa.setAccessibleName(tr("Farbe als Hexwert"))
        self.hexa.editingFinished.connect(self._aus_text)
        rechts.addWidget(self.hexa)
        rechts.addStretch()
        aussen.addLayout(rechts)
        aussen.addStretch()
        self.rad.gewaehlt.connect(self._neu)
        self.setzen(farbe)

    def farbe(self):
        return self._farbe

    def setzen(self, farbe):
        self._farbe = farbe
        self.rad.setzen(farbe)
        if not self.hexa.hasFocus():
            self.hexa.setText(farbe)
        for t in self.tupfer:
            t.aktiv = t.farbe == farbe
            t.update()

    def _neu(self, farbe):
        self.hexa.clearFocus()
        von_rad = self.sender() is self.rad
        self._farbe = farbe
        if not von_rad:
            self.rad.setzen(farbe)
        self.hexa.setText(farbe)
        for t in self.tupfer:
            t.aktiv = t.farbe == farbe
            t.update()
        self.gewaehlt.emit(farbe)

    def _aus_text(self):
        text = "#" + self.hexa.text().strip().lstrip("#").lower()
        if QColor(text).isValid() and len(text) == 7:
            if text != self._farbe:
                self.setzen(text)
                self.gewaehlt.emit(text)
        else:
            self.hexa.setText(self._farbe)


class Equalizer(QWidget):
    """Ziehbare Kurve mit einem Punkt pro Frequenzband."""
    bewegt = Signal(list)

    def __init__(self):
        super().__init__()
        self.freq = [32, 64, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]
        self.werte, self.lo, self.hi = [0] * 10, -12, 12
        self.aktiv = None
        self.setMinimumHeight(230)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName("Equalizer")

    def setzen(self, werte, freq=None, bereich=None):
        if self.aktiv is None or not self._gezogen():
            self.werte = list(werte)
        if self.aktiv is not None and self.aktiv >= len(self.werte):
            self.aktiv = None
        if freq:
            self.freq = freq
        if bereich:
            self.lo, self.hi = bereich
        self.update()

    def _gezogen(self):
        from PySide6.QtWidgets import QApplication
        return bool(QApplication.mouseButtons() & Qt.MouseButton.LeftButton)

    def _feld(self):
        return QRectF(38, 14, self.width() - 56, self.height() - 44)

    def _punkt(self, i, wert=None):
        f = self._feld()
        w = self.werte[i] if wert is None else wert
        return QPointF(f.left() + f.width() * i / (len(self.werte) - 1),
                       f.bottom() - f.height() * (w - self.lo) / (self.hi - self.lo))

    def _band(self, x):
        f = self._feld()
        return max(0, min(len(self.werte) - 1, round((x - f.left()) / f.width() * (len(self.werte) - 1))))

    def _ziehen(self, y):
        f = self._feld()
        w = round(self.lo + (f.bottom() - y) / f.height() * (self.hi - self.lo))
        w = max(self.lo, min(self.hi, w))
        if w != self.werte[self.aktiv]:
            self.werte[self.aktiv] = w
            self.bewegt.emit(list(self.werte))
        self.update()

    def mousePressEvent(self, ereignis):
        self.aktiv = self._band(ereignis.position().x())
        self._ziehen(ereignis.position().y())

    def mouseMoveEvent(self, ereignis):
        if ereignis.buttons() & Qt.MouseButton.LeftButton and self.aktiv is not None:
            self._ziehen(ereignis.position().y())
        else:
            self.aktiv = self._band(ereignis.position().x())
            self.update()

    def leaveEvent(self, _):
        if not self.hasFocus():
            self.aktiv = None
        self.update()

    def keyPressEvent(self, ereignis):
        k = ereignis.key()
        if self.aktiv is None:
            self.aktiv = 0
        if k in (Qt.Key.Key_Left, Qt.Key.Key_Right):
            self.aktiv = max(0, min(len(self.werte) - 1, self.aktiv + (1 if k == Qt.Key.Key_Right else -1)))
            self.update()
        elif k in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            w = self.werte[self.aktiv] + (1 if k == Qt.Key.Key_Up else -1)
            if self.lo <= w <= self.hi:
                self.werte[self.aktiv] = w
                self.bewegt.emit(list(self.werte))
                self.update()
        else:
            super().keyPressEvent(ereignis)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setOpacity(1 if self.isEnabled() else 0.4)
        f = self._feld()
        p.setFont(stil.schrift(12))
        for w in (self.hi, self.hi // 2, 0, self.lo // 2, self.lo):
            y = self._punkt(0, w).y()
            p.setPen(QPen(stil.LINIE if w else stil.MATT, 1))
            p.drawLine(QPointF(f.left(), y), QPointF(f.right(), y))
            p.setPen(stil.MATT)
            p.drawText(QRectF(0, y - 9, 30, 18), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{w:+d}" if w else "0")
        punkte = [self._punkt(i) for i in range(len(self.werte))]
        kurve = QPainterPath(punkte[0])
        for a, b in zip(punkte, punkte[1:]):
            m = (a.x() + b.x()) / 2
            kurve.cubicTo(QPointF(m, a.y()), QPointF(m, b.y()), b)
        flaeche = QPainterPath(kurve)
        flaeche.lineTo(f.right(), f.bottom())
        flaeche.lineTo(f.left(), f.bottom())
        verlauf = QLinearGradient(0, f.top(), 0, f.bottom())
        oben, unten = QColor(stil.AKZENT), QColor(stil.AKZENT)
        oben.setAlpha(90)
        unten.setAlpha(0)
        verlauf.setColorAt(0, oben)
        verlauf.setColorAt(1, unten)
        p.fillPath(flaeche, verlauf)
        p.setPen(QPen(stil.AKZENT, 2.4))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(kurve)
        for i, q in enumerate(punkte):
            an = i == self.aktiv
            p.setPen(QPen(stil.AKZENT, 2))
            p.setBrush(stil.TEXT if an else stil.GRUND)
            p.drawEllipse(q, 6 if an else 4.5, 6 if an else 4.5)
            hz = self.freq[i]
            p.setPen(stil.TEXT if an else stil.LEISE)
            p.setFont(stil.schrift(12, 600 if an else 400))
            p.drawText(QRectF(q.x() - 30, f.bottom() + 8, 60, 18), Qt.AlignmentFlag.AlignCenter,
                       f"{hz / 1000:g} k" if hz >= 1000 else str(hz))
            if an:
                p.drawText(QRectF(q.x() - 30, max(0, q.y() - 27), 60, 18), Qt.AlignmentFlag.AlignCenter, f"{self.werte[i]:+d} dB")

    def event(self, ereignis):
        if ereignis.type() == QEvent.Type.FocusIn:
            self.aktiv = self.aktiv or 0
        return super().event(ereignis)
