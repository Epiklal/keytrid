"""Was ein Knopf oder eine G-Taste auslöst."""
import os
import subprocess
import threading

from . import codes as e
from .name import NAME
from .sprache import ENGLISCH, tr
from .system import WINDOWS

AKTIONEN = [
    ("standard", tr("Standard")),
    ("aus", tr("Nichts")),
    ("taste", tr("Taste oder Kombination")),
    ("medien", tr("Medien und Ton")),
    ("makro", tr("Makro")),
    ("befehl", tr("Programm oder Befehl")),
    ("dpi_hoch", tr("DPI höher")),
    ("dpi_runter", tr("DPI niedriger")),
    ("dpi_shift", tr("DPI-Shift (halten)")),
    ("dpi_runde", tr("DPI-Stufen durchschalten")),
    ("scroll_links", tr("Nach links scrollen")),
    ("scroll_rechts", tr("Nach rechts scrollen")),
    ("akku", tr("Akkustand anzeigen")),
    ("licht", tr("Licht an/aus")),
    ("profil", tr("Profil wechseln")),
]
AKTIONSNAME = dict(AKTIONEN)
MEDIEN = [("KEY_PLAYPAUSE", tr("Wiedergabe/Pause")), ("KEY_NEXTSONG", tr("Nächster Titel")),
          ("KEY_PREVIOUSSONG", tr("Vorheriger Titel")), ("KEY_MUTE", tr("Ton aus")), ("KEY_VOLUMEUP", tr("Lauter")),
          ("KEY_VOLUMEDOWN", tr("Leiser")), ("KEY_MICMUTE", tr("Mikrofon stumm"))]
MEDIENNAME = dict(MEDIEN)
MODIFIER = ("KEY_LEFTCTRL", "KEY_LEFTSHIFT", "KEY_LEFTALT", "KEY_LEFTMETA", "KEY_RIGHTCTRL", "KEY_RIGHTSHIFT",
            "KEY_RIGHTALT", "KEY_RIGHTMETA")

# Beschriftung nach deutschem Layout, der Kernel kennt nur die US-Namen.
TASTENNAME = {
    "KEY_LEFTCTRL": "Strg", "KEY_RIGHTCTRL": "Strg rechts", "KEY_LEFTSHIFT": "Umschalt", "KEY_RIGHTSHIFT": "Umschalt rechts",
    "KEY_LEFTALT": "Alt", "KEY_RIGHTALT": "AltGr", "KEY_LEFTMETA": "Super", "KEY_RIGHTMETA": "Super rechts",
    "KEY_Y": "Z", "KEY_Z": "Y", "KEY_SEMICOLON": "Ö", "KEY_APOSTROPHE": "Ä", "KEY_LEFTBRACE": "Ü",
    "KEY_RIGHTBRACE": "+", "KEY_MINUS": "ß", "KEY_EQUAL": "´", "KEY_GRAVE": "^", "KEY_BACKSLASH": "#",
    "KEY_102ND": "<", "KEY_COMMA": ",", "KEY_DOT": ".", "KEY_SLASH": "-", "KEY_SPACE": "Leertaste",
    "KEY_ENTER": "Enter", "KEY_ESC": "Esc", "KEY_TAB": "Tab", "KEY_BACKSPACE": "Rücktaste", "KEY_DELETE": "Entf",
    "KEY_INSERT": "Einfg", "KEY_HOME": "Pos1", "KEY_END": "Ende", "KEY_PAGEUP": "Bild auf", "KEY_PAGEDOWN": "Bild ab",
    "KEY_UP": "Hoch", "KEY_DOWN": "Runter", "KEY_LEFT": "Links", "KEY_RIGHT": "Rechts", "KEY_CAPSLOCK": "Feststelltaste",
    "BTN_LEFT": "Linksklick", "BTN_RIGHT": "Rechtsklick", "BTN_MIDDLE": "Mittelklick", "BTN_SIDE": "Maus zurück", "BTN_EXTRA": "Maus vor",
    "KEY_SYSRQ": "Druck", "KEY_COMPOSE": "Menü", "KEY_SCROLLLOCK": "Rollen", "KEY_PAUSE": "Pause",
}


if ENGLISCH:
    from .sprache_en import EVDEV_NAMEN as TASTENNAME


if WINDOWS:
    TASTENNAME.update(KEY_LEFTMETA="Win", KEY_RIGHTMETA=tr("Win rechts"))


def tastenname(code):
    return TASTENNAME.get(code) or code.removeprefix("KEY_").capitalize()


def code_name(nummer):
    """Tastencode zu KEY_-Name."""
    return e.KEY.get(nummer)


def taste_von(ereignis):
    """KEY_-Name zu einem Tastenereignis von Qt oder None."""
    nummer = ereignis.nativeScanCode()
    if WINDOWS:
        from .windows.tasten import SCAN_ZU_CODE
        # Je nach Version setzt Qt für E0 das Bit 0x100 oder schreibt E0 davor.
        return code_name(SCAN_ZU_CODE.get(nummer & 0xFF | 0x100 if nummer > 0xFF else nummer))
    return code_name(nummer - 8)


def beschreiben(aktion, vorgabe=None):
    if not aktion or aktion["typ"] == "standard":
        return beschreiben(vorgabe) if vorgabe else tr("Standard")
    typ = aktion["typ"]
    if typ == "taste":
        return " + ".join(tastenname(t) for t in aktion.get("tasten", [])) or tr("Noch keine Taste")
    if typ == "medien":
        return MEDIENNAME.get(aktion.get("taste"), tr("Medien"))
    if typ == "befehl":
        return aktion.get("name") or aktion.get("befehl") or tr("Noch kein Befehl")
    if typ == "makro":
        return tr("Makro {}").format(aktion['name']) if aktion.get("name") else tr("Noch kein Makro")
    if typ == "profil":
        return tr("Profil {}").format(aktion['name']) if aktion.get("name") else tr("Nächstes Profil")
    return AKTIONSNAME.get(typ, typ)


class Ausfuehrer:
    """Führt Aktionen aus. `druck` darf aus jedem Thread kommen."""

    def __init__(self, zentrale):
        self.zentrale = zentrale
        self._geraet = None
        self._sperre = threading.Lock()
        self._scrollen = {}
        self._makros = {}  # Name -> Ereignis, das ein laufendes Makro anhält

    def _uinput(self):
        if self._geraet is None and WINDOWS:
            from .windows.tasten import Tastengeber
            self._geraet = Tastengeber()
        elif self._geraet is None:
            from evdev import UInput, UInputError
            tasten = [*e.KEY, e.BTN_LEFT, e.BTN_RIGHT, e.BTN_MIDDLE, e.BTN_SIDE, e.BTN_EXTRA]
            try:
                self._geraet = UInput({e.EV_KEY: tasten, e.EV_REL: [e.REL_HWHEEL, e.REL_HWHEEL_HI_RES, e.REL_X, e.REL_Y]},
                                      name=NAME)
            except UInputError as f:
                raise OSError(str(f)) from f
        return self._geraet

    def vorbereiten(self):
        """Legt das virtuelle Gerät vorab an, sonst verpasst der Desktop den ersten Druck."""
        with self._sperre:
            try:
                self._uinput()
            except OSError as f:
                self.zentrale.meldung.emit(tr("Tasten können nicht gesendet werden: {}").format(f))

    def schliessen(self):
        for stopp in [*self._scrollen.values(), *self._makros.values()]:
            stopp.set()
        if self._geraet:
            self._geraet.close()
            self._geraet = None

    def _senden(self, codes, wert):
        with self._sperre:
            try:
                ui = self._uinput()
            except OSError:
                return
            for name in (codes if wert else reversed(codes)):
                if name in e.ecodes:
                    ui.write(e.EV_KEY, e.ecodes[name], wert)
            ui.syn()

    # Makros: Schritte sind [Taste, gedrückt, Pause davor in ms]. „einmal“ läuft durch,
    # „halten“ wiederholt bis zum Loslassen, „wechsel“ wiederholt bis zum nächsten Druck.

    def makro(self, name, unten):
        m = self.zentrale.konfig.makros.get(name)
        if not m or not m.get("schritte"):
            return
        modus, laeuft = m.get("modus", "einmal"), self._makros.get(name)
        if laeuft and not laeuft.is_set():
            if modus == "halten" and not unten or modus == "wechsel" and unten:
                laeuft.set()
            return
        if unten:
            stopp = self._makros[name] = threading.Event()
            schritte = [tuple(s) for s in m["schritte"]]
            threading.Thread(target=self._makro_lauf, args=(schritte, modus != "einmal", m.get("pause"), stopp), name="makro", daemon=True).start()

    def _makro_lauf(self, schritte, wiederholen, feste_pause, stopp):
        gehalten = []
        try:
            while True:
                for taste, unten, pause in schritte:
                    # Mindestens 1 ms, damit kein Programm mit Tasten überschwemmt wird.
                    if stopp.wait(max(1, pause if feste_pause is None else feste_pause) / 1000):
                        return
                    self._senden([taste], 1 if unten else 0)
                    if unten:
                        gehalten.append(taste)
                    elif taste in gehalten:
                        gehalten.remove(taste)
                if not wiederholen:
                    return
        finally:
            for taste in reversed(gehalten):  # Abgebrochen mitten im Druck: nichts darf hängen bleiben.
                self._senden([taste], 0)
            stopp.set()

    def _rollen(self, richtung, stopp):
        while True:
            with self._sperre:
                ui = self._uinput()
                ui.write(e.EV_REL, e.REL_HWHEEL, richtung)
                ui.write(e.EV_REL, e.REL_HWHEEL_HI_RES, richtung * 120)
                ui.syn()
            if stopp.wait(0.09):
                return

    def druck(self, aktion, unten, geraet=None):
        typ = aktion["typ"]
        if typ == "taste":
            self._senden(aktion.get("tasten", []), 1 if unten else 0)
        elif typ == "medien" and aktion.get("taste"):
            self._senden([aktion["taste"]], 1 if unten else 0)
        elif typ in ("scroll_links", "scroll_rechts"):
            alt = self._scrollen.pop(typ, None)
            if alt:
                alt.set()
            if unten:
                stopp = self._scrollen[typ] = threading.Event()
                threading.Thread(target=self._rollen, args=(-1 if typ == "scroll_links" else 1, stopp), daemon=True).start()
        elif typ == "makro":
            self.makro(aktion.get("name"), unten)
        elif typ.startswith("dpi_"):
            self.zentrale.dpi_aktion(typ, unten, geraet)
        elif not unten:
            return
        elif typ == "befehl" and aktion.get("befehl"):
            try:
                if WINDOWS:
                    from .windows.programme import starten
                    starten(aktion["befehl"])
                    return
                subprocess.Popen(aktion["befehl"], shell=True, start_new_session=True, cwd=os.path.expanduser("~"),
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError as f:
                self.zentrale.meldung.emit(tr("Befehl startet nicht: {}").format(f))
        elif typ == "akku":
            self.zentrale.akku_zeigen()
        elif typ == "licht":
            self.zentrale.licht_schalten.emit()
        elif typ == "profil":
            self.zentrale.profil_wunsch.emit(aktion.get("name", ""))
