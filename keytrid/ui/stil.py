"""Farben, Schriften und das gemeinsame Stylesheet."""
import os
import subprocess
import weakref

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPalette
from ..sprache import tr
from ..system import WINDOWS

SCHRIFT, SCHRIFT_ZAHL = ("Segoe UI", "Segoe UI") if WINDOWS else ("Noto Sans", "Noto Sans Display")
SCHRIFT_CODE = "Consolas" if WINDOWS else "Hack"

# Diese Farben werden an Ort und Stelle geändert, deshalb gilt ein Wechsel sofort überall.
GRUND, FLAECHE, FLAECHE2, LINIE, MATT, LEISE, TEXT = (QColor() for _ in range(7))
AKZENT, AUF_AKZENT, WARNUNG, GUT = (QColor() for _ in range(4))
HELL = False
# Wie weit eine Farbe vom Hintergrund zur Schrift liegt
STUFEN = ((FLAECHE, 0.045), (FLAECHE2, 0.085), (LINIE, 0.143), (MATT, 0.37), (LEISE, 0.64))
STANDARDAKZENT = "#8b5cff"
# Name, Hintergrund und Schrift. „system“ nimmt je nach Desktop Schwarz oder Hell.
WELTEN = {
    "schwarz": (tr("Schwarz"), "#0b0b0c", "#ececee"), "grau": (tr("Grau"), "#202125", "#f0f0f2"), "nacht": (tr("Nachtblau"), "#0e1524", "#e6ebf5"),
    "wald": (tr("Wald"), "#0f1a15", "#e6f0ea"), "hell": (tr("Hell"), "#f6f6f8", "#1a1a1d"), "sand": ("Sand", "#f5efe4", "#2a241b"),
}
_system = {"akzent": None, "hell": False, "schema": None}
_gefaerbt = weakref.WeakKeyDictionary()  # Widget -> Funktion, die sein eigenes Stylesheet liefert


def _leuchtdichte(c):
    werte = [k / 12.92 if k <= 0.04045 else ((k + 0.055) / 1.055) ** 2.4 for k in (c.redF(), c.greenF(), c.blueF())]
    return 0.2126 * werte[0] + 0.7152 * werte[1] + 0.0722 * werte[2]


def kontrast(a, b):
    """Verhältnis von 1 (gleich) bis 21 (Schwarz auf Weiß)."""
    x, y = sorted((_leuchtdichte(a), _leuchtdichte(b)))
    return (y + 0.05) / (x + 0.05)


def system_lesen():
    """Merkt sich, ob der Desktop hell oder dunkel ist und welche Akzentfarbe er hat."""
    app = QGuiApplication.instance()
    app.setPalette(QPalette())  # Sonst käme die eigene Palette zurück
    palette = app.palette()
    schema = _system["schema"] = app.styleHints().colorScheme()
    _system["hell"] = (schema == Qt.ColorScheme.Light if schema != Qt.ColorScheme.Unknown
                       else palette.color(QPalette.ColorRole.Window).lightnessF() > 0.5)
    if gnome := _von_gnome("color-scheme"):
        _system["hell"] = gnome != "prefer-dark"
    if (gnome := _von_gnome("accent-color")) in GNOME_AKZENT:
        _system["akzent"] = GNOME_AKZENT[gnome]
        return
    rolle = getattr(QPalette.ColorRole, "Accent", QPalette.ColorRole.Highlight)  # Accent gibt es erst ab Qt 6.6.
    farbe = palette.color(rolle)
    # Fast graue oder sehr dunkle Akzente wären kaum zu sehen.
    _system["akzent"] = farbe.name() if farbe.isValid() and farbe.saturation() > 60 and farbe.value() > 110 else None


def _von_gnome(schluessel):
    """Einstellung aus GNOME, sonst "". Qt gibt den Akzent dort nicht weiter und meldet hell oder dunkel erst verspätet."""
    if "GNOME" not in os.environ.get("XDG_CURRENT_DESKTOP", "").upper():
        return ""
    try:
        return subprocess.run(["gsettings", "get", "org.gnome.desktop.interface", schluessel], capture_output=True, text=True, timeout=1).stdout.strip().strip("'")
    except (OSError, subprocess.TimeoutExpired):
        return ""


GNOME_AKZENT = {"blue": "#3584e4", "teal": "#2190a4", "green": "#3a944a", "yellow": "#c88800", "orange": "#ed5b00", "red": "#e62d42",
                "pink": "#d56199", "purple": "#9141ac", "slate": "#6f8396"}


def system_gewechselt():
    """Ob der Desktop inzwischen etwas anderes meldet als beim letzten Lesen."""
    return QGuiApplication.instance().styleHints().colorScheme() != _system["schema"]


def welt_farben(einstellung):
    """(Hintergrund, Schrift) zu einer Einstellung."""
    welt = einstellung.get("welt", "system")
    if welt == "eigen":
        hell, ton = bool(einstellung.get("hell")), QColor(einstellung.get("ton") or "#3060ff")
        grund = mischen(QColor("#f7f7f8" if hell else "#0e0e10"), ton if ton.isValid() else QColor("#3060ff"), 0.13)
        return grund, mischen(QColor("#17171a" if hell else "#f2f2f4"), ton, 0.05)
    if welt not in WELTEN:
        welt = "hell" if _system["hell"] else "schwarz"
    return QColor(WELTEN[welt][1]), QColor(WELTEN[welt][2])


def farben_setzen(einstellung):
    """Rechnet alle Farben aus. `einstellung` ist {"welt", "akzent", "ton", "hell"}, alles darf fehlen."""
    global HELL
    grund, text = welt_farben(einstellung)
    HELL = _leuchtdichte(grund) > 0.35
    akzent = einstellung.get("akzent", "system")
    akzent = QColor(_system["akzent"] or STANDARDAKZENT if akzent == "system" else akzent)
    if not akzent.isValid():
        akzent = QColor(STANDARDAKZENT)
    for _ in range(20):  # Weißer Akzent auf Weiß wäre unsichtbar.
        if kontrast(akzent, grund) >= 2.4:
            break
        akzent = mischen(akzent, text, 0.12)
    for ziel, farbe in ((GRUND, grund), (TEXT, text), (AKZENT, akzent), *((z, mischen(grund, text, n + (0.05 if HELL and z is LEISE else 0))) for z, n in STUFEN),
                        (AUF_AKZENT, QColor("white") if kontrast(QColor("white"), akzent) >= 2.9 else QColor("#141416")),
                        (WARNUNG, QColor("#9a5a00" if HELL else "#f0a63a")), (GUT, QColor("#23803f" if HELL else "#5fbf7a"))):
        ziel.setRgb(farbe.red(), farbe.green(), farbe.blue())


def anwenden(app, einstellung):
    """Farben für die ganze App, auch im laufenden Betrieb."""
    system_lesen()
    farben_setzen(einstellung)
    r, p = QPalette.ColorRole, QPalette()
    for rolle, farbe in ((r.Window, GRUND), (r.Base, FLAECHE), (r.AlternateBase, FLAECHE2), (r.Button, FLAECHE2), (r.WindowText, TEXT),
                         (r.Text, TEXT), (r.ButtonText, TEXT), (r.BrightText, TEXT), (r.Highlight, AKZENT), (r.HighlightedText, AUF_AKZENT),
                         (r.ToolTipBase, FLAECHE2), (r.ToolTipText, TEXT), (r.PlaceholderText, LEISE), (r.Link, AKZENT)):
        p.setColor(rolle, farbe)
    for rolle in (r.WindowText, r.Text, r.ButtonText):
        p.setColor(QPalette.ColorGroup.Disabled, rolle, MATT)
    app.setPalette(p)
    app.setStyleSheet(css())
    for w, vorlage in list(_gefaerbt.items()):
        try:
            w.setStyleSheet(vorlage())
        except RuntimeError:
            pass  # Schon gelöscht


def faerben(widget, vorlage):
    """Eigenes Stylesheet, das einen Farbwechsel mitmacht. `vorlage` liefert den Text."""
    _gefaerbt[widget] = vorlage
    widget.setStyleSheet(vorlage())


def schrift(groesse, gewicht=400, zahl=False):
    f = QFont(SCHRIFT_ZAHL if zahl else SCHRIFT)
    f.setPixelSize(groesse)
    f.setWeight(QFont.Weight(gewicht))
    return f


def mischen(a, b, anteil):
    return QColor(*(round(x + (y - x) * anteil) for x, y in zip(a.getRgb(), b.getRgb())))


def css():
    a = AKZENT.name()
    return f"""
    * {{ font-family: '{SCHRIFT}'; font-size: 14px; color: {TEXT.name()}; }}
    QMainWindow, #flaeche, QDialog, QScrollArea, #rolle {{ background: {GRUND.name()}; border: 0; }}
    #leiste {{ background: {FLAECHE.name()}; border: 0; }}
    QLabel {{ background: transparent; }}
    QLabel[rolle="titel"] {{ font-size: 24px; font-weight: 600; }}
    QLabel[rolle="abschnitt"] {{ font-size: 15px; font-weight: 600; }}
    QLabel[rolle="leise"] {{ color: {LEISE.name()}; font-size: 13px; }}
    QLabel[rolle="wert"] {{ color: {TEXT.name()}; font-size: 13px; font-weight: 600; }}
    QPushButton {{ background: {FLAECHE2.name()}; border: 1px solid {LINIE.name()}; border-radius: 7px; padding: 7px 14px; }}
    QPushButton:hover {{ border-color: {MATT.name()}; }}
    QPushButton:pressed {{ background: {LINIE.name()}; }}
    QPushButton:focus {{ border-color: {a}; }}
    QPushButton:disabled {{ color: {MATT.name()}; }}
    QPushButton[rolle="haupt"] {{ background: {a}; border-color: {a}; color: {AUF_AKZENT.name()}; font-weight: 600; }}
    QPushButton[rolle="haupt"]:hover {{ background: {AKZENT.lighter(112).name()}; }}
    QPushButton[rolle="flach"] {{ background: transparent; border-color: transparent; color: {LEISE.name()}; }}
    QPushButton[rolle="flach"]:hover {{ color: {TEXT.name()}; border-color: {LINIE.name()}; }}
    QLineEdit, QSpinBox, QComboBox {{ background: {FLAECHE.name()}; border: 1px solid {LINIE.name()}; border-radius: 7px;
        padding: 6px 10px; selection-background-color: {a}; selection-color: {AUF_AKZENT.name()}; }}
    QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{ border-color: {a}; }}
    QSpinBox::up-button, QSpinBox::down-button {{ width: 0; border: 0; }}
    QComboBox::drop-down {{ border: 0; width: 22px; }}
    QComboBox QAbstractItemView {{ background: {FLAECHE2.name()}; border: 1px solid {LINIE.name()}; outline: 0;
        selection-background-color: {a}; selection-color: {AUF_AKZENT.name()}; padding: 4px; }}
    QMenu {{ background: {FLAECHE2.name()}; border: 1px solid {LINIE.name()}; padding: 5px; }}
    QMenu::item {{ padding: 6px 22px 6px 12px; border-radius: 5px; }}
    QMenu::item:selected {{ background: {a}; color: {AUF_AKZENT.name()}; }}
    QToolTip {{ background: {FLAECHE2.name()}; color: {TEXT.name()}; border: 1px solid {LINIE.name()}; padding: 4px 7px; }}
    QScrollBar:vertical {{ background: transparent; width: 9px; margin: 0; }}
    QScrollBar::handle:vertical {{ background: {LINIE.name()}; border-radius: 4px; min-height: 30px; }}
    QScrollBar:horizontal {{ background: transparent; height: 9px; margin: 0; }}
    QScrollBar::handle:horizontal {{ background: {LINIE.name()}; border-radius: 4px; min-width: 30px; }}
    QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; height: 0; width: 0; }}
    """


farben_setzen({"welt": "schwarz"})
