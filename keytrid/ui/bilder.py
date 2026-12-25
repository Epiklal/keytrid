"""Die Geräte als Vektorzeichnung mit Lichtvorschau."""
import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient, QTransform
from PySide6.QtWidgets import QWidget

from ..geraete import periode
from ..tastenplan import GRUPPEN, LOGO, RUND_R, TASTEN, VOLL, Plan
from . import stil
from ..sprache import tr

BEWEGT = ("atmen", "farbwechsel", "welle", "druckwelle")
DUNKEL = QColor(0, 0, 0)

__all__ = ["GRUPPEN", "TASTEN"]  # Die Seiten holen sich beides hier ab.


def lichtfarbe(z, t, x=0.5, y=0.5):
    """Farbe einer Stelle (x, y von 0 bis 1) zum Zeitpunkt t."""
    if not z or z["effekt"] in ("aus", "tasten", "eigen"):
        return DUNKEL
    hell, takt = z.get("helligkeit", 100) / 100, periode(z.get("tempo", 50)) / 1000
    effekt = z["effekt"]
    if effekt in ("farbwechsel", "welle"):
        ort = 0.0
        if effekt == "welle":
            r = z.get("richtung", 1)
            mitte = math.hypot(x - 0.5, (y - 0.5) * 0.35) * 1.6
            ort = {1: -x, 6: x, 2: -y * 0.4, 7: y * 0.4, 3: -mitte, 8: mitte}.get(r, -x)
        return QColor.fromHsvF((t / takt + ort) % 1.0, 1, hell)
    farbe = QColor(z["farbe"])
    if effekt == "atmen":
        hell *= 0.5 - 0.5 * math.cos(2 * math.pi * t / takt)
    elif effekt == "druckwelle":
        radius = (t % 2.2) / 2.2 * 1.3
        hell *= max(0.0, 1 - abs(math.hypot(x - 0.42, (y - 0.5) * 0.35) - radius) * 9)
    return QColor(*(round(k * hell) for k in (farbe.red(), farbe.green(), farbe.blue())))


def schein(p, mitte, rx, ry, farbe, staerke=0.5):
    """Weicher Lichtfleck."""
    if farbe.value() < 8:
        return
    if stil.HELL:
        staerke *= 0.4  # Auf hellem Grund fiele sonst auf, wo der Schein am Rand abgeschnitten wird.
    p.save()
    p.translate(mitte)
    p.scale(1, ry / rx)
    g = QRadialGradient(0, 0, rx)
    for stelle, a in ((0, 1.0), (0.35, 0.55), (0.7, 0.14), (1, 0)):
        c = QColor(farbe)
        c.setAlphaF(a * staerke * farbe.valueF())
        g.setColorAt(stelle, c)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(g)
    if not stil.HELL:  # Auf hellem Grund würde Aufhellen den Schein verschlucken.
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
    p.drawEllipse(QPointF(0, 0), rx, rx)
    p.restore()


def leuchtfarbe(farbe):
    """Licht für kleine Flächen: aus wird dunkelgrau statt schwarz, damit die Form sichtbar bleibt."""
    return stil.mischen(QColor("#3a3a40"), farbe, min(1.0, farbe.valueF() * 1.6))


def textfarbe(farbe):
    """Beschriftung in Lichtfarbe. Dunkle Töne wie Blau werden aufgehellt, damit man sie lesen kann."""
    hell = (0.3 * farbe.red() + 0.59 * farbe.green() + 0.11 * farbe.blue()) / 255
    return stil.mischen(leuchtfarbe(farbe), QColor("white"), max(0.0, 0.42 - hell) * min(1.0, farbe.valueF() * 2))


KOERPER, RAND, FLAECHE, KNOPF, STRICH = (QColor(c) for c in ("#17181a", "#3a3b40", "#232428", "#2e3034", "#5c5e65"))


def lampe(p, mitte, r, farbe):
    """Schlichter Leuchtpunkt, dort wo am Gerät eine einzelne Lampe sitzt."""
    schein(p, mitte, r * 3, r * 3, farbe, 0.6)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(leuchtfarbe(farbe))
    p.drawEllipse(mitte, r, r)


def pfad(*teile):
    w = QPainterPath()
    for art, *k in teile:
        q = [QPointF(*k[i:i + 2]) for i in range(0, len(k), 2)]
        {"M": w.moveTo, "L": w.lineTo, "C": w.cubicTo, "Q": w.quadTo}[art](*q)
    return w


def zu(w):
    w.closeSubpath()
    return w


def vieleck(*punkte):
    w = QPainterPath(QPointF(*punkte[0]))
    for k in punkte[1:]:
        w.lineTo(*k)
    return zu(w)


def kasten(x, y, b, h, rund):
    w = QPainterPath()
    w.addRoundedRect(QRectF(x, y, b, h), rund, rund)
    return w


# Tastatur ------------------------------------------------------------------------

M_ORTE = (("M1", 2.4), ("M2", 3.3), ("M3", 4.2), ("MR", 5.1))
MODUS_ORTE = (7.05, 7.95, 8.85)


class TastaturZeichner:
    @staticmethod
    def feld(rect, plan):
        u = min(rect.width() / plan.breit, rect.height() / plan.hoch)
        x = rect.center().x() - plan.breit * u / 2 - plan.links * u
        y = rect.center().y() - plan.hoch * u / 2 - plan.oben * u
        return x, y, u

    @classmethod
    def taste_bei(cls, rect, punkt, plan=VOLL):
        x0, y0, u = cls.feld(rect, plan)
        x, y = (punkt.x() - x0) / u, (punkt.y() - y0) / u
        for code, kx, ky, w, h, _ in plan.tasten:
            if kx <= x < kx + w and ky <= y < ky + h:
                return code
        for code, mx, my in [*plan.rund, (LOGO, *plan.logo)]:
            if math.hypot(x - mx, y - my) < 0.45:
                return code
        return None

    @classmethod
    def malen(cls, p, rect, licht, t, dimmen=1.0, text=True, bank=None, unten=(), marke=None, gesperrt=(), plan=VOLL):
        x0, y0, u = cls.feld(rect, plan)
        zonen, bild = licht.get("zonen", {}), licht.get("bild")
        haupt, tasten = zonen.get("primaer"), licht.get("tasten", {})
        einzeln = haupt and haupt["effekt"] == "tasten"

        def farbe(code, x, y):
            if bild is not None:
                c = QColor(*bild.get(code, (0, 0, 0)))
            elif einzeln:
                c = QColor(tasten.get(str(code), "#000000"))
            else:
                c = lichtfarbe(haupt, t, (x + 1.5) / 24.5, y / 6.3)
            return QColor(*(round(k * dimmen) for k in (c.red(), c.green(), c.blue())))

        def f(x, y, w, h):
            return QRectF(x0 + x * u, y0 + y * u, w * u, h * u)

        # Lichtschein auf dem Tisch. Er ist weich, deshalb genügt ein Zehntel der Auflösung.
        feld = f(plan.links - 4.5, -2.5, plan.breit + 9, 11)
        klein = QImage(max(1, round(feld.width() / 10)), max(1, round(feld.height() / 10)), QImage.Format.Format_ARGB32_Premultiplied)
        klein.fill(0)
        q = QPainter(klein)
        q.scale(klein.width() / feld.width(), klein.height() / feld.height())
        q.translate(-feld.topLeft())
        for i, code in enumerate((54, 6, 11, 37, 74, 90, 84) if plan.numblock else (54, 6, 11, 37, 74)):
            x = -0.5 + i * 3.9
            schein(q, QPointF(x0 + x * u, y0 + 3 * u), 5 * u, 5 * u, farbe(code, x, 3), 0.3)
        q.end()
        p.save()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawImage(feld, klein)
        p.restore()

        ebenen = cls._ebenen(p, rect, x0, y0, u, text, plan)
        p.drawImage(rect.topLeft(), ebenen["koerper"])

        # Einzelne Lampe oben links und gewählte M-Taste
        if bild is not None:
            c = farbe(LOGO, 0, 0)
        elif einzeln and str(LOGO) in tasten:
            c = QColor(tasten[str(LOGO)])
        else:
            c = lichtfarbe(zonen.get("logo"), t)
        lampe(p, QPointF(x0 + plan.logo[0] * u, y0 + plan.logo[1] * u), 0.2 * u, c)
        if bank and text and plan.baenke:
            p.setFont(stil.schrift(max(6, round(0.27 * u)), 700))
            p.setPen(QColor("white"))
            p.drawText(f(dict(M_ORTE)[bank] - 0.5, -1.22, 1, 1), Qt.AlignmentFlag.AlignCenter, bank)

        # Rand und Beschriftung liegen als Schablone vor und werden nur noch eingefärbt.
        raender, schriften = [], []
        for code, x, y, w, h, _name in plan.tasten:
            c = farbe(code, x + w / 2, y + h / 2)
            feld = f(x, y, w, h).translated(-rect.topLeft())
            rand = QColor(c)
            rand.setAlphaF(min(1, 0.3 + 0.6 * c.valueF()) if c.value() > 8 else 0)
            raender.append((feld, rand))
            schriften.append((feld, textfarbe(c)))
        for code, x, y in plan.rund:
            schriften.append((f(x - 0.4, y - 0.4, 0.8, 0.8).translated(-rect.topLeft()), textfarbe(farbe(code, x, y))))
        p.drawImage(rect.topLeft(), cls._einfaerben(ebenen["rand"], raender))
        p.drawImage(rect.topLeft(), ebenen["kappen"])
        p.drawImage(rect.topLeft(), cls._einfaerben(ebenen["schrift"], schriften))

        for code, x, y, w, h, _name in plan.tasten:
            r = f(x, y, w, h).adjusted(0.07 * u, 0.07 * u, -0.07 * u, -0.07 * u)
            if code == marke or code in unten:
                p.setPen(QPen(QColor("white"), 1.6))
                p.setBrush(QColor(255, 255, 255, 60) if code in unten else Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(r, 0.16 * u, 0.16 * u)
            if code in gesperrt:
                p.setPen(QPen(stil.AKZENT, 2))
                p.drawLine(r.topLeft() + QPointF(5, 5), r.bottomRight() - QPointF(5, 5))

    _speicher = {}

    @classmethod
    def _ebenen(cls, p, rect, x0, y0, u, text, plan):
        """Alles, was nicht von der Lichtfarbe abhängt, einmal je Größe vorgezeichnet."""
        dpr = p.device().devicePixelRatioF()
        schluessel = (round(rect.width(), 1), round(rect.height(), 1), round(x0 - rect.x(), 2), round(y0 - rect.y(), 2), dpr, text, plan.schluessel)
        if schluessel in cls._speicher:
            return cls._speicher[schluessel]
        while len(cls._speicher) >= 5:
            cls._speicher.pop(next(iter(cls._speicher)))

        def f(x, y, w, h):
            return QRectF(x0 - rect.x() + x * u, y0 - rect.y() + y * u, w * u, h * u)

        def ebene(malen):
            b = QImage(math.ceil(rect.width() * dpr), math.ceil(rect.height() * dpr), QImage.Format.Format_ARGB32_Premultiplied)
            b.setDevicePixelRatio(dpr)
            b.fill(0)
            q = QPainter(b)
            q.setRenderHint(QPainter.RenderHint.Antialiasing)
            malen(q)
            q.end()
            return b

        def kreis(q, x, y):
            q.drawEllipse(f(x - RUND_R, y - RUND_R, 2 * RUND_R, 2 * RUND_R))

        def koerper(q):
            q.setPen(QPen(RAND, 1.2))
            q.setBrush(KOERPER)
            q.drawRoundedRect(f(plan.links, plan.oben, plan.breit, plan.hoch).adjusted(1, 1, -1, -1), 0.4 * u, 0.4 * u)
            q.setPen(Qt.PenStyle.NoPen)
            q.setBrush(FLAECHE)
            for name, x in M_ORTE if plan.baenke else ():
                kreis(q, x, -0.72)
            for x in MODUS_ORTE:
                kreis(q, x, -0.72)
            for _code, x, y in plan.rund:
                kreis(q, x, y)
            if plan.numblock:  # Drehregler für die Lautstärke
                q.drawRoundedRect(f(19.2, -1.0, 2.8, 0.55), 0.27 * u, 0.27 * u)
            if text and plan.baenke:
                q.setFont(stil.schrift(max(6, round(0.25 * u)), 700))
                q.setPen(QColor("#8b8f96"))
                for name, x in M_ORTE:
                    q.drawText(f(x - 0.5, -1.22, 1, 1), Qt.AlignmentFlag.AlignCenter, name)

        def kappe(x, y, w, h):
            return f(x, y, w, h).adjusted(0.07 * u, 0.07 * u, -0.07 * u, -0.07 * u)

        def rand(q):
            q.setPen(Qt.PenStyle.NoPen)
            q.setBrush(QColor("white"))
            d = 0.045 * u
            for _c, x, y, w, h, _n in plan.tasten:
                q.drawRoundedRect(kappe(x, y, w, h).adjusted(-d, -d, d, d), 0.2 * u, 0.2 * u)

        def kappen(q):
            q.setPen(Qt.PenStyle.NoPen)
            q.setBrush(FLAECHE)
            for _c, x, y, w, h, _n in plan.tasten:
                q.drawRoundedRect(kappe(x, y, w, h), 0.16 * u, 0.16 * u)

        def schrift(q):
            for code, x, y in plan.rund:
                cls._medienzeichen(q, f(x, y, 0, 0).topLeft(), RUND_R * u * 0.42, code, QColor("white"))
            q.setPen(QColor("white"))
            for _c, x, y, w, h, name in plan.tasten:
                if text and name:
                    gross = 0.35 if len(name) == 1 else 0.29 if name[0] in "FG" and name[-1].isdigit() else 0.225
                    q.setFont(stil.schrift(max(6, round(gross * u)), 600))
                    feld = kappe(x, y, w, h)
                    breite = q.fontMetrics().horizontalAdvance(name) + 1
                    q.save()
                    q.translate(feld.center())
                    if breite > feld.width() - 2:  # „PrtSc“ passt klein gezeichnet sonst nicht auf die Taste.
                        q.scale(*[(feld.width() - 2) / breite] * 2)
                    q.drawText(QRectF(-breite, -feld.height(), 2 * breite, 2 * feld.height()), Qt.AlignmentFlag.AlignCenter, name)
                    q.restore()

        cls._speicher[schluessel] = fertig = {
            "koerper": ebene(koerper), "rand": ebene(rand), "kappen": ebene(kappen), "schrift": ebene(schrift)}
        return fertig

    @staticmethod
    def _einfaerben(schablone, felder):
        b = schablone.copy()
        q = QPainter(b)
        q.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        for feld, farbe in felder:
            q.fillRect(feld.toAlignedRect(), farbe)  # ganze Pixel, sonst bleiben weiße Ränder
        q.end()
        return b

    @staticmethod
    def _medienzeichen(p, m, s, code, farbe):
        p.save()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(farbe)

        def dreieck(x, richtung):
            p.drawPath(vieleck((x - s * 0.6 * richtung, m.y() - s), (x + s * 0.8 * richtung, m.y()), (x - s * 0.6 * richtung, m.y() + s)))

        def balken(x):
            p.drawRect(QRectF(x - s * 0.17, m.y() - s, s * 0.34, 2 * s))

        if code == 155:
            dreieck(m.x() - s * 0.7, 1)
            balken(m.x() + s * 0.6)
            balken(m.x() + s * 1.2)
        elif code == 157:
            dreieck(m.x() - s * 0.2, 1)
            balken(m.x() + s * 0.9)
        elif code == 158:
            dreieck(m.x() + s * 0.2, -1)
            balken(m.x() - s * 0.9)
        elif code == 156:
            p.drawPath(vieleck(*((m.x() + s * x, m.y() + s * y) for x, y in
                                 ((-1.2, -0.45), (-0.6, -0.45), (0.2, -1.1), (0.2, 1.1), (-0.6, 0.45), (-1.2, 0.45)))))
            p.setPen(QPen(farbe, max(1, s * 0.3)))
            p.drawLine(m + QPointF(s * 0.6, -s * 0.6), m + QPointF(s * 1.5, s * 0.6))
            p.drawLine(m + QPointF(s * 1.5, -s * 0.6), m + QPointF(s * 0.6, s * 0.6))
        else:
            p.drawEllipse(m, s * 0.55, s * 0.55)
            p.setPen(QPen(farbe, max(1, s * 0.28)))
            for i in range(8):
                r = QPointF(math.cos(i * math.pi / 4), math.sin(i * math.pi / 4))
                p.drawLine(m + r * s * 0.9, m + r * s * 1.35)
        p.restore()


# Maus --------------------------------------------------------------------------------
# Eine beliebige Maus von oben. Die Knöpfe sitzen dort, wo man sie an der Hand hat.

M_BREIT, M_HOCH = 190, 330
M_KOERPER = kasten(28, 8, 140, 314, 70)
M_LINKS = zu(pfad(("M", 94, 14), ("C", 54, 14, 34, 42, 34, 80), ("L", 34, 146), ("L", 94, 146)))
M_RECHTS = zu(pfad(("M", 102, 14), ("C", 142, 14, 162, 42, 162, 80), ("L", 162, 146), ("L", 102, 146)))
M_KNOEPFE = {
    1: M_LINKS, 2: M_RECHTS, 3: kasten(88, 44, 20, 50, 10),
    11: vieleck((82, 61), (74, 69), (82, 77)), 10: vieleck((114, 61), (122, 69), (114, 77)),
    9: kasten(89, 116, 18, 22, 5), 8: kasten(38, 54, 13, 34, 5), 7: kasten(38, 94, 13, 34, 5),
    6: kasten(8, 142, 15, 38, 6), 5: kasten(26, 156, 12, 34, 5), 4: kasten(26, 196, 12, 34, 5),
}
M_NAME = {1: tr("Linksklick"), 2: tr("Rechtsklick"), 3: tr("Mausrad drücken"), 4: tr("Zurück (G4)"), 5: tr("Vor (G5)"), 6: tr("Daumentaste (G6)"),
          7: tr("Oben hinten (G7)"), 8: tr("Oben vorn (G8)"), 9: tr("Hinter dem Rad (G9)"), 10: tr("Rad nach rechts"), 11: tr("Rad nach links")}


class MausZeichner:
    verhaeltnis = M_BREIT / M_HOCH
    KNOEPFE = (11, 10, 9, 8, 7, 6, 5, 4)
    NUMMERN = True

    @staticmethod
    def trafo(rect):
        s = min(rect.width() / M_BREIT, rect.height() / M_HOCH)
        return QTransform(s, 0, 0, s, rect.center().x() - M_BREIT * s / 2, rect.center().y() - M_HOCH * s / 2)

    @classmethod
    def knopf_bei(cls, rect, punkt):
        q = cls.trafo(rect).inverted()[0].map(punkt)
        for nr in (3, *cls.KNOEPFE, 1, 2):
            w = M_KNOEPFE[nr]
            if w.contains(q) or (nr not in (1, 2) and w.boundingRect().adjusted(-2, -1, 2, 1).contains(q)):
                return nr
        return None

    @classmethod
    def malen(cls, p, rect, licht, t, unten=(), marke=None):
        zonen = licht.get("zonen", {})
        haupt = lichtfarbe(zonen.get("primaer"), t)
        logo = lichtfarbe(zonen.get("logo") or zonen.get("primaer"), t)
        p.save()
        p.setTransform(cls.trafo(rect), True)
        schein(p, QPointF(98, 240), 120, 110, logo, 0.42)
        schein(p, QPointF(98, 110), 90, 96, haupt, 0.22)
        if 6 in cls.KNOEPFE:  # Auflage für den Daumen
            p.setPen(QPen(RAND, 1.4))
            p.setBrush(KOERPER)
            p.drawPath(kasten(4, 136, 60, 122, 24))
        p.setPen(QPen(RAND, 1.6))
        p.setBrush(KOERPER)
        p.drawPath(M_KOERPER)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(FLAECHE)
        p.drawPath(M_LINKS)
        p.drawPath(M_RECHTS)
        p.setBrush(STRICH)
        p.drawPath(M_KNOEPFE[3])
        p.setBrush(KNOPF)
        for nr in cls.KNOEPFE:
            p.setPen(QPen(KOERPER, 1.6))
            p.drawPath(M_KNOEPFE[nr])
        if cls.NUMMERN:
            p.setFont(stil.schrift(9, 700))
            p.setPen(QColor("#a4a7ae"))
            for nr in (3, 9, 8, 7, 6, 5, 4):
                p.drawText(M_KNOEPFE[nr].boundingRect(), Qt.AlignmentFlag.AlignCenter, str(nr))
            p.drawText(QRectF(58, 61, 14, 16), Qt.AlignmentFlag.AlignCenter, "11")  # Rad nach links und rechts kippen
            p.drawText(QRectF(124, 61, 14, 16), Qt.AlignmentFlag.AlignCenter, "10")
        for i in range(3):
            lampe(p, QPointF(60, 100 + i * 13), 2.8, haupt)
        lampe(p, QPointF(98, 246), 12, logo)
        for nr in set(unten) | ({marke} if marke else set()):
            if nr not in M_KNOEPFE:
                continue
            an = QColor(stil.AKZENT)
            an.setAlpha(190 if nr in unten else 110)
            p.setPen(QPen(stil.AKZENT, 1.8))
            p.setBrush(an)
            p.drawPath(M_KNOEPFE[nr])
        p.restore()


class AndereMausZeichner(MausZeichner):
    """Mäuse, bei denen wir nicht wissen, welcher Knopf wo sitzt."""
    KNOEPFE = (5, 4)
    NUMMERN = False

    @classmethod
    def knopf_bei(cls, _rect, _punkt):
        return None


# Headset -------------------------------------------------------------------------------

H_BREIT, H_HOCH = 270, 268


class HeadsetZeichner:
    verhaeltnis = H_BREIT / H_HOCH

    @classmethod
    def malen(cls, p, rect, licht, t):
        zonen = licht.get("zonen", {})
        logo, streifen = lichtfarbe(zonen.get("logo"), t), lichtfarbe(zonen.get("primaer"), t)
        s = min(rect.width() / H_BREIT, rect.height() / H_HOCH)
        p.save()
        p.translate(rect.center().x() - H_BREIT * s / 2, rect.center().y() - H_HOCH * s / 2)
        p.scale(s, s)
        for x in (74, 196):
            schein(p, QPointF(x, 180), 100, 96, streifen, 0.38)

        def strich(w, farbe, breite):
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(farbe), breite, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawPath(w)

        buegel = pfad(("M", 46, 140), ("C", 40, -18, 230, -18, 224, 140))
        strich(buegel, RAND, 19)
        strich(buegel, KOERPER, 16)
        for seite in (0, 1):
            p.save()
            if seite:
                p.translate(H_BREIT, 0)
                p.scale(-1, 1)
            p.setPen(QPen(RAND, 1.6))
            p.setBrush(FLAECHE)
            p.drawPath(kasten(76, 126, 30, 112, 14))
            p.setBrush(KOERPER)
            p.drawPath(kasten(18, 122, 56, 120, 24))
            linie = pfad(("M", 75, 140), ("L", 75, 224))
            c = QColor(streifen)
            c.setAlpha(round(70 * streifen.valueF()))
            strich(linie, c.name(QColor.NameFormat.HexArgb), 14)
            strich(linie, leuchtfarbe(streifen).name(), 5)
            p.restore()
            lampe(p, QPointF(46 if not seite else H_BREIT - 46, 182), 9, logo)
        arm = pfad(("M", 38, 240), ("C", 44, 262, 72, 262, 100, 258))
        strich(arm, STRICH, 4)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(STRICH)
        p.drawPath(kasten(98, 251, 26, 12, 6))
        p.restore()


# Lenkrad ------------------------------------------------------------------------------------

L_BREIT, L_HOCH = 300, 300
L_KNOEPFE = {
    "wippe_links": kasten(-104, -66, 38, 44, 10), "wippe_rechts": kasten(66, -66, 38, 44, 10),
    "rad_links": kasten(-83, -15, 30, 30, 15), "rad_rechts": kasten(53, -15, 30, 30, 15),
}


class LenkradZeichner:
    verhaeltnis = 1.0

    @staticmethod
    def trafo(rect, winkel):
        s = min(rect.width() / L_BREIT, rect.height() / L_HOCH)
        t = QTransform()
        t.translate(rect.center().x(), rect.center().y())
        t.scale(s, s)
        t.rotate(winkel)
        return t

    @classmethod
    def rolle_bei(cls, rect, winkel, punkt, nummern):
        q = cls.trafo(rect, winkel).inverted()[0].map(punkt)
        return next((r for r, w in L_KNOEPFE.items() if r in nummern and w.contains(q)), None)

    @classmethod
    def malen(cls, p, rect, _licht, _t, winkel=0.0, nummern=(), unten=(), marke=None):
        """nummern: {Rolle: Nummer} der Tasten, die dieses Lenkrad hat. Sie drehen sich mit."""
        def taste(rolle):
            if rolle not in nummern:
                return
            w, an = L_KNOEPFE[rolle], rolle in unten
            p.setPen(QPen(stil.AKZENT if an or rolle == marke else RAND, 2))
            p.setBrush(stil.AKZENT if an else KNOPF)
            p.drawPath(w)
            p.save()
            p.translate(w.boundingRect().center())
            p.rotate(-winkel)  # Die Zahl bleibt lesbar, auch wenn das Rad gedreht ist.
            p.setFont(stil.schrift(13, 700))
            p.setPen(stil.AUF_AKZENT if an else QColor("#b4b7be"))
            p.drawText(QRectF(-16, -10, 32, 20), Qt.AlignmentFlag.AlignCenter, str(nummern[rolle]))
            p.restore()

        p.save()
        p.setTransform(cls.trafo(rect, winkel), True)
        taste("wippe_links")
        taste("wippe_rechts")
        p.setPen(QPen(KNOPF, 24, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        for x, y in ((-122, 0), (122, 0), (0, 122)):
            p.drawLine(QPointF(0, 0), QPointF(x, y))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(RAND, 27))
        p.drawEllipse(QPointF(0, 0), 126, 126)
        p.setPen(QPen(FLAECHE, 24))
        p.drawEllipse(QPointF(0, 0), 126, 126)
        p.setPen(QPen(stil.AKZENT, 24, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        p.drawArc(QRectF(-126, -126, 252, 252), 86 * 16, 8 * 16)  # Markierung für die Mitte
        p.setPen(QPen(RAND, 1.6))
        p.setBrush(KOERPER)
        p.drawEllipse(QPointF(0, 0), 42, 42)
        taste("rad_links")
        taste("rad_rechts")
        p.restore()


class SonstigesZeichner:
    """Für alles ohne eigene Zeichnung, zum Beispiel Lautsprecher oder Mauspads mit Licht."""
    verhaeltnis = 1.0

    @classmethod
    def malen(cls, p, rect, licht, t):
        zonen = licht.get("zonen", {})
        haupt = lichtfarbe(zonen.get("primaer"), t)
        logo = lichtfarbe(zonen.get("logo") or zonen.get("primaer"), t)
        s = min(rect.width(), rect.height()) / 260
        p.save()
        p.translate(rect.center())
        p.scale(s, s)
        schein(p, QPointF(0, 0), 170, 170, haupt, 0.4)
        p.setPen(QPen(leuchtfarbe(haupt), 5))
        p.setBrush(KOERPER)
        p.drawRoundedRect(QRectF(-90, -90, 180, 180), 34, 34)
        lampe(p, QPointF(0, 0), 18, logo)
        p.restore()


# Zusatzteil eines Lenkrads: Steuerkreuz, acht Knöpfe und Schaltung ------------------------------

Z_BREIT, Z_HOCH = 470, 206
Z_KNOEPFE = {
    "kreuz_oben": kasten(61, 24, 22, 27, 5), "kreuz_unten": kasten(61, 73, 22, 27, 5),
    "kreuz_links": kasten(34, 51, 27, 22, 5), "kreuz_rechts": kasten(83, 51, 27, 22, 5),
    "schwarz_oben": kasten(182, 22, 26, 26, 13), "schwarz_unten": kasten(182, 76, 26, 26, 13),
    "schwarz_links": kasten(155, 49, 26, 26, 13), "schwarz_rechts": kasten(209, 49, 26, 26, 13),
    **{f"rot_{i + 1}": kasten(40 + i * 52, 142, 34, 24, 8) for i in range(4)},
    **{f"gang_{g}": kasten(x, y, 34, 34, 10) for g, x, y in (("1", 280, 26), ("3", 332, 26), ("5", 384, 26), ("2", 280, 138), ("4", 332, 138),
                                                             ("6", 384, 138), ("r", 426, 138))},
}


def zeichner_fuer(info):
    if info["art"] == "maus":
        return MausZeichner if "G502" in info["name"].upper() and " X" not in info["name"].upper() else AndereMausZeichner
    return {"tastatur": TastaturZeichner, "headset": HeadsetZeichner, "lenkrad": LenkradZeichner}.get(info["art"], SonstigesZeichner)


def plan_fuer(info):
    """Bauform der Tastatur aus dem Steckbrief, je Form nur einmal gebaut."""
    p = info.get("plan") or {}
    schluessel = tuple(sorted(p.items()))
    if schluessel not in _PLAENE:
        _PLAENE[schluessel] = Plan(**p) if p else VOLL
    return _PLAENE[schluessel]


_PLAENE = {}


# Widgets ----------------------------------------------------------------------------------

class Leinwand(QWidget):
    """Zeichenfläche, die nur dann neu malt, wenn sich etwas bewegt."""

    def __init__(self):
        super().__init__()
        self.setMouseTracking(True)
        self._uhr = QTimer(self)
        self._uhr.setInterval(40)
        self._uhr.timeout.connect(self._takt)

    def _takt(self):
        # Die Vorschau läuft nur im aktiven Fenster, beim Spielen soll sie nichts kosten.
        if self.window().isActiveWindow():
            self.update()

    def _bewegt(self):
        return False

    def auffrischen(self):
        if self.isVisible() and self._bewegt():
            if not self._uhr.isActive():
                self._uhr.start()
        else:
            self._uhr.stop()
        self.update()

    def showEvent(self, ereignis):
        super().showEvent(ereignis)
        self.auffrischen()

    def hideEvent(self, ereignis):
        super().hideEvent(ereignis)
        self._uhr.stop()

    @staticmethod
    def _licht_bewegt(licht):
        return any(z["effekt"] in BEWEGT for z in licht.get("zonen", {}).values())


class GeraeteBild(Leinwand):
    angeklickt = Signal(int)
    gedrueckt = Signal(int, bool)
    gemalt = Signal(int)
    rolle_angeklickt = Signal(str)  # Taste am Lenkrad
    gefasst = Signal()              # Lenkrad mit der Maus: anfassen, drehen (Grad), loslassen
    gedreht = Signal(float)
    losgelassen = Signal()

    def __init__(self, info):
        super().__init__()
        self.art, self.zeichner = info["art"], zeichner_fuer(info)
        self.plan = plan_fuer(info) if self.art == "tastatur" else None
        self.winkel, self.nummern = 0.0, {}  # Lenkrad: Stellung und {Rolle: Nummer} seiner Tasten
        self.licht, self.dimmen, self.bank = {}, 1.0, None
        self.unten, self.marke, self.gesperrt = set(), None, ()
        self.klickbar = False    # Knöpfe oder G-Tasten auswählen
        self.malbar = False      # Tasten einfärben, auch durch Ziehen
        self.waehlbar = None     # Welche Codes sich anklicken lassen
        self.drehbar = False     # Lenkrad mit der Maus drehen
        self._griff, self._zug = None, 0.0
        self._ueber, self._zuletzt = None, None

    def _bewegt(self):
        return self._licht_bewegt(self.licht)

    # Platz um das Gerät, in dem der Lichtschein auslaufen kann
    RAND = {"maus": (46, 18, 46, 34), "tastatur": (36, 8, 28, 22), "headset": (50, 0, 50, 40), "lenkrad": (40, 20, 40, 20),
            "sonstiges": (50, 20, 50, 40)}

    def _rahmen(self):
        l, o, r, u = self.RAND[self.art]
        return QRectF(self.rect()).adjusted(l, o, -r, -u)

    def _bei(self, punkt):
        if self.art == "maus":
            nr = self.zeichner.knopf_bei(self._rahmen(), punkt)
        elif self.art == "tastatur":
            nr = TastaturZeichner.taste_bei(self._rahmen(), punkt, self.plan)
        elif self.art == "lenkrad":
            return LenkradZeichner.rolle_bei(self._rahmen(), self.winkel, punkt, self.nummern)
        else:
            return None
        return nr if self.waehlbar is None or nr in self.waehlbar else None

    def _griffwinkel(self, punkt):
        d = punkt - self._rahmen().center()
        return math.degrees(math.atan2(d.y(), d.x()))

    def _am_kranz(self, punkt):
        r = self._rahmen()
        d = punkt - r.center()
        return self.drehbar and 25 < math.hypot(d.x(), d.y()) < min(r.width(), r.height()) / 2 + 8

    def mousePressEvent(self, ereignis):
        nr = self._bei(ereignis.position())
        if nr is None:
            if ereignis.button() == Qt.MouseButton.LeftButton and self._am_kranz(ereignis.position()):
                self._griff, self._zug = self._griffwinkel(ereignis.position()), self.winkel
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
                self.gefasst.emit()
            return
        if self.art == "lenkrad":
            self.rolle_angeklickt.emit(nr)
        elif self.malbar:
            self._zuletzt = nr
            self.gemalt.emit(nr)
        elif self.klickbar:
            self._zuletzt = nr
            self.angeklickt.emit(nr)
            self.gedrueckt.emit(nr, True)

    def mouseMoveEvent(self, ereignis):
        if not (self.klickbar or self.malbar or self.art == "lenkrad"):
            return
        if self._griff is not None:
            neu = self._griffwinkel(ereignis.position())
            self._zug += (neu - self._griff + 180) % 360 - 180  # Auch über mehrere Umdrehungen
            self._griff = neu
            self.gedreht.emit(self._zug)
            return
        nr = self._bei(ereignis.position())
        self.setCursor(Qt.CursorShape.PointingHandCursor if nr is not None else Qt.CursorShape.OpenHandCursor
                       if self._am_kranz(ereignis.position()) else Qt.CursorShape.ArrowCursor)
        if nr != self._ueber:
            self._ueber = nr
            self.setToolTip(M_NAME.get(nr, "") if self.art == "maus" and nr else "")
            self.update()
        if self.malbar and ereignis.buttons() & Qt.MouseButton.LeftButton and nr is not None and nr != self._zuletzt:
            self._zuletzt = nr
            self.gemalt.emit(nr)

    def loslassen(self):
        if self._griff is not None:
            self._griff = None
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.losgelassen.emit()

    def mouseReleaseEvent(self, _):
        self.loslassen()
        if self.klickbar and not self.malbar and self._zuletzt is not None:
            self.gedrueckt.emit(self._zuletzt, False)
        self._zuletzt = None

    def leaveEvent(self, _):
        self._ueber = None
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t, r = time.monotonic(), self._rahmen()
        marke = self._ueber if (self.klickbar or self.malbar) and self._ueber is not None else self.marke
        if self.art == "tastatur":
            TastaturZeichner.malen(p, r, self.licht, t, self.dimmen, bank=self.bank, unten=self.unten, marke=marke,
                                   gesperrt=self.gesperrt, plan=self.plan)
        elif self.art == "maus":
            self.zeichner.malen(p, r, self.licht, t, unten=self.unten, marke=marke)
        elif self.art == "lenkrad":
            self.zeichner.malen(p, r, self.licht, t, winkel=self.winkel, nummern=self.nummern, unten=self.unten,
                                marke=self._ueber or self.marke)
        else:
            self.zeichner.malen(p, r, self.licht, t)


class SchaltungBild(Leinwand):
    """Zusatzteil mit allen Knöpfen an ihrem Platz. Gedrückte leuchten, ein Klick wählt einen aus."""
    angeklickt = Signal(str)

    def __init__(self):
        super().__init__()
        self.unten, self.marke, self._ueber = set(), None, None
        self.schaltung = None  # Lage des Hebels und Stellung des Umschalters
        self.nummern = {}
        self.setFixedHeight(214)

    def _trafo(self):
        s = min(self.width() / Z_BREIT, self.height() / Z_HOCH, 1.15)
        return QTransform(s, 0, 0, s, 0, (self.height() - Z_HOCH * s) / 2)

    def _bei(self, punkt):
        q = self._trafo().inverted()[0].map(punkt)
        return next((n for n, w in self._knoepfe().items() if w.contains(q)), None)

    def _knoepfe(self):
        """In Automatik gibt es nur vor und zurück statt der Gänge."""
        if not self.schaltung or not self.schaltung["auto"]:
            return Z_KNOEPFE
        return {**{n: w for n, w in Z_KNOEPFE.items() if not n.startswith("gang")},
                "hebel_vor": Z_KNOEPFE["gang_3"], "hebel_zurueck": Z_KNOEPFE["gang_4"]}

    def mousePressEvent(self, ereignis):
        rolle = self._bei(ereignis.position())
        if rolle:
            self.angeklickt.emit(rolle)

    def mouseMoveEvent(self, ereignis):
        self._ueber = self._bei(ereignis.position())
        self.setCursor(Qt.CursorShape.PointingHandCursor if self._ueber else Qt.CursorShape.ArrowCursor)
        self.update()

    def leaveEvent(self, _):
        self._ueber = None
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setOpacity(1 if self.isEnabled() else 0.4)
        p.setTransform(self._trafo(), True)
        p.setPen(QPen(RAND, 1.4))
        p.setBrush(KOERPER)
        p.drawPath(kasten(2, 2, Z_BREIT - 4, Z_HOCH - 4, 20))
        # Kulisse der Schaltung
        s = self.schaltung
        auto = bool(s and s["auto"])
        p.setPen(QPen(FLAECHE, 11, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        if not auto:
            p.drawLine(QPointF(297, 99), QPointF(443, 99))
            p.drawLine(QPointF(443, 99), QPointF(443, 154))
        for x in (349,) if auto else (297, 349, 401):
            p.drawLine(QPointF(x, 44), QPointF(x, 154))
        p.setFont(stil.schrift(14, 700))
        for rolle, w in self._knoepfe().items():
            an, gewaehlt = rolle in self.unten, rolle == self.marke
            p.setPen(QPen(stil.AKZENT if an or gewaehlt else STRICH if rolle == self._ueber else KOERPER, 2))
            p.setBrush(stil.AKZENT if an else QColor("#6e2a2a") if rolle.startswith("rot") else KNOPF)
            p.drawPath(w)
            r, nummer = w.boundingRect(), str(self.nummern.get(rolle, ""))
            p.setPen(stil.AUF_AKZENT if an else QColor("#b4b7be"))
            if rolle.startswith(("gang", "hebel")):
                # Groß der Gang, klein darunter die Nummer für das Spiel
                gross = "▲" if rolle == "hebel_vor" else "▼" if rolle == "hebel_zurueck" else rolle[5:].upper()
                p.setFont(stil.schrift(14, 700))
                p.drawText(r.adjusted(0, 2, 0, -13), Qt.AlignmentFlag.AlignCenter, gross)
                p.setFont(stil.schrift(9, 600))
                p.setPen(stil.AUF_AKZENT if an else QColor("#9a9aa2"))
                p.drawText(r.adjusted(0, 19, 0, -2), Qt.AlignmentFlag.AlignCenter, nummer)
            elif nummer:
                p.setFont(stil.schrift(12, 700))
                p.drawText(r, Qt.AlignmentFlag.AlignCenter, nummer)
        if s:
            # Der Hebel selbst. Mit Ring, solange er gedrückt ist oder die Hilfe rückwärts erwartet.
            m = QPointF(349 if auto else 297 + 104 * s["quer"], 160 - 122 * s["laengs"])
            if s["druck"] or s["rueck"]:
                p.setPen(QPen(stil.AKZENT, 2.4))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(m, 15, 15)
            p.setPen(QPen(KOERPER, 2))
            p.setBrush(QColor("#d8dade"))
            p.drawEllipse(m, 9.5, 9.5)


class Schreibtisch(Leinwand):
    """Alle Geräte nebeneinander, wie sie auf dem Tisch liegen."""
    geoeffnet = Signal(str)
    FOLGE = ("headset", "tastatur", "maus", "lenkrad", "sonstiges")
    # Höhe im Verhältnis zur Tastatur, damit die Größen ungefähr stimmen
    GROESSE = {"headset": 1.24, "tastatur": 1.0, "maus": 0.92, "lenkrad": 1.7, "sonstiges": 0.9}
    UNTER = 58  # Platz für Name und Werte

    def __init__(self):
        super().__init__()
        self.geraete = []  # [(Schlüssel, Steckbrief)]
        self.licht, self.da, self.werte, self.dimmen = {}, {}, {}, {}
        self._ueber = None
        self.setMinimumHeight(300)

    def setzen(self, geraete):
        self.geraete = sorted(geraete, key=lambda g: self.FOLGE.index(g[1]["art"]))
        self.licht = {s: self.licht.get(s, {}) for s, _ in geraete}

    def _bewegt(self):
        return any(self.da.get(s) and self._licht_bewegt(l) for s, l in self.licht.items())

    def _breite(self, info):
        if info["art"] == "tastatur":
            plan = plan_fuer(info)
            return plan.breit / plan.hoch
        return self.GROESSE[info["art"]] * zeichner_fuer(info).verhaeltnis

    ZELLE = 150.0  # So breit wird jedes Gerät mindestens gerechnet, damit sein Name darunter passt.

    def _reihe(self, geraete, b, h):
        """Größe (Höhe einer Tastatur), mit der diese Geräte nebeneinander passen."""
        breiten = [self._breite(i) for _s, i in geraete]
        kh = min(h * 0.88 / max(self.GROESSE[i["art"]] for _s, i in geraete), h * 0.7)
        while kh > 20 and sum(max(self.ZELLE, kh * x) for x in breiten) + 14 * (len(breiten) - 1) > b:
            kh *= 0.97
        return kh

    def _felder(self):
        """Rechteck je Gerät. Bei vielen Geräten in mehreren Reihen, so groß es geht."""
        if not self.geraete:
            return {}
        b, h, n = self.width() - 48, self.height(), len(self.geraete)
        beste = None
        for zeilen in range(1, 4):
            je = -(-n // zeilen)
            reihen = [self.geraete[i:i + je] for i in range(0, n, je)]
            hoch = h / len(reihen) - self.UNTER
            kh = min(self._reihe(r, b, hoch) for r in reihen)
            if beste is None or kh > beste[0] * 1.08:
                beste = kh, hoch, reihen
        kh, hoch, reihen = beste
        felder = {}
        for nr, reihe in enumerate(reihen):
            zellen = [max(self.ZELLE, kh * self._breite(i)) for _s, i in reihe]
            luft = min(64.0, max(14.0, (b - sum(zellen)) / max(1, len(reihe) - 1)))
            x = 24 + (b - sum(zellen) - luft * (len(reihe) - 1)) / 2
            oben = nr * (hoch + self.UNTER)
            for (s, info), zelle in zip(reihe, zellen):
                breit, hoehe = kh * self._breite(info), kh * self.GROESSE[info["art"]]
                felder[s] = QRectF(x + (zelle - breit) / 2, oben + (hoch - hoehe) * 0.56, breit, hoehe)
                x += zelle + luft
        self._namen = {s: max(felder[t].bottom() for t, _ in reihe) + 14 for reihe in reihen for s, _ in reihe}
        return felder

    def mouseMoveEvent(self, ereignis):
        alt = self._ueber
        self._ueber = next((s for s, r in self._felder().items() if r.contains(ereignis.position())), None)
        self.setCursor(Qt.CursorShape.PointingHandCursor if self._ueber else Qt.CursorShape.ArrowCursor)
        if alt != self._ueber:
            self.update()

    def leaveEvent(self, _):
        self._ueber = None
        self.update()

    def mousePressEvent(self, _):
        if self._ueber:
            self.geoeffnet.emit(self._ueber)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t = time.monotonic()
        felder = self._felder()
        if not felder:
            p.setFont(stil.schrift(15))
            p.setPen(stil.LEISE)
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, tr("Noch kein Logitech-Gerät gefunden. Schließ eines an, es erscheint hier von selbst."))
            return
        for s, info in self.geraete:
            r, da, zeichner = felder[s], self.da.get(s), zeichner_fuer(info)
            licht = self.licht.get(s, {}) if da else {}
            breit = QRectF(r.center().x() - 120, self._namen[s], 240, 22)
            breit.moveLeft(max(4.0, min(self.width() - 244.0, breit.left())))
            p.setOpacity(1.0)
            p.setFont(stil.schrift(15, 600))
            p.setPen(stil.TEXT if da else stil.LEISE)
            p.drawText(breit, Qt.AlignmentFlag.AlignCenter, info["kurz"])
            p.setFont(stil.schrift(13))
            p.setPen(stil.LEISE)
            p.drawText(breit.translated(0, 22), Qt.AlignmentFlag.AlignCenter, self.werte.get(s, ""))
            if self._ueber == s:
                r = r.translated(0, -4)
            if not da:
                # Erst ganz malen, dann blass einsetzen. Sonst schienen übereinanderliegende Teile durch.
                b = QImage((r.size() * self.devicePixelRatioF()).toSize(), QImage.Format.Format_ARGB32_Premultiplied)
                b.setDevicePixelRatio(self.devicePixelRatioF())
                b.fill(0)
                q, ziel, r = QPainter(b), r.topLeft(), QRectF(QPointF(0, 0), r.size())
                q.setRenderHint(QPainter.RenderHint.Antialiasing)
            else:
                q = p
            if info["art"] == "tastatur":
                zeichner.malen(q, r, licht, t, self.dimmen.get(s, 1.0), plan=plan_fuer(info))
            else:
                zeichner.malen(q, r, licht, t)
            if q is not p:
                q.end()
                p.setOpacity(0.35)
                p.drawImage(ziel, b)
