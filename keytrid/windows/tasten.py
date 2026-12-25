"""Tasten und Mausklicks senden. Gleiche Aufrufe wie das virtuelle Gerät von evdev unter Linux."""
import ctypes as c
import threading
import time

from .. import codes as e
from .api import INPUT, KEYBDINPUT, MOUSEINPUT, user32

# Bis 88 sind die Tastencodes des Kernels die Scancodes der PC-Tastatur. Alles andere steht hier, mit 0x100 für die
# Tasten, die ein E0 voranstellen. 84 ist frei, 85 gehört zu japanischen Tastaturen.
_ERWEITERT = {
    89: 0x73, 92: 0x79, 93: 0x70, 94: 0x7B, 96: 0x11C, 97: 0x11D, 98: 0x135, 99: 0x137, 100: 0x138, 102: 0x147, 103: 0x148, 104: 0x149,
    105: 0x14B, 106: 0x14D, 107: 0x14F, 108: 0x150, 109: 0x151, 110: 0x152, 111: 0x153, 113: 0x120, 114: 0x12E, 115: 0x130, 117: 0x59,
    121: 0x7E, 124: 0x7D, 125: 0x15B, 126: 0x15C, 127: 0x15D, 140: 0x121, 142: 0x15F, 155: 0x16C, 158: 0x16A, 159: 0x169, 163: 0x119,
    164: 0x122, 165: 0x110, 166: 0x124, 172: 0x132, 173: 0x167, 217: 0x165, **{183 + i: 0x64 + i for i in range(11)}, 194: 0x76,
}
CODE_ZU_SCAN = {**{code: code for code in range(1, 89) if code not in (84, 85)}, **_ERWEITERT}
# In Tastenmeldungen tauscht Windows Num und Pause: Num kommt mit E0, Pause ohne.
SCAN_ZU_CODE = {**{scan: code for code, scan in CODE_ZU_SCAN.items()}, 0x145: 69, 0x45: 119, 0x146: 119, 0x54: 99, 0x136: 54}
# Diese erkennen Programme nur am virtuellen Tastencode sicher. Er hängt bei ihnen nicht vom Tastaturlayout ab.
CODE_ZU_VK = {54: 0xA1, 69: 0x90, 119: 0x13, 99: 0x2C, 113: 0xAD, 114: 0xAE, 115: 0xAF, 163: 0xB0, 165: 0xB1, 166: 0xB2, 164: 0xB3,
              **{183 + i: 0x7C + i for i in range(12)}}
MIKROFON = 248
MAUS = {e.BTN_LEFT: (0x02, 0x04, 0), e.BTN_RIGHT: (0x08, 0x10, 0), e.BTN_MIDDLE: (0x20, 0x40, 0), e.BTN_SIDE: (0x80, 0x100, 1),
        e.BTN_EXTRA: (0x80, 0x100, 2)}
# Umschalttasten und Medientasten wiederholt auch eine echte Tastatur nicht, außer lauter und leiser.
OHNE_WIEDERHOLUNG = {29, 42, 54, 56, 58, 69, 97, 100, 113, 119, 125, 126, 163, 164, 165, 166}


def eingaben(code, unten):
    """Was SendInput für eine Taste oder Maustaste bekommt. Leer, wenn Windows sie nicht kennt."""
    if code in MAUS:
        an, aus, daten = MAUS[code]
        return [INPUT(type=0, mi=MOUSEINPUT(mouseData=daten, dwFlags=an if unten else aus))]
    # So meldet Windows diese drei selbst. Die rechte Umschalttaste würde ohne E0 zur linken.
    scan = {54: 0x136, 69: 0x145, 119: 0x45}.get(code) or CODE_ZU_SCAN.get(code)
    if scan is None:
        return []
    vk = CODE_ZU_VK.get(code, 0)
    # KEYEVENTF_EXTENDEDKEY für E0, KEYEVENTF_KEYUP, KEYEVENTF_SCANCODE
    return [INPUT(type=1, ki=KEYBDINPUT(wVk=vk, wScan=scan & 0xFF, dwFlags=(scan >> 8) | (0 if unten else 2) | (0 if vk else 8)))]


class Tastengeber:
    """Sammelt mit `write` und schickt mit `syn`. Gehaltene Tasten wiederholt er wie eine Tastatur."""

    def __init__(self):
        self._sammlung, self._bedingung = [], threading.Condition()
        self._gehalten, self._naechste, self._ende = None, 0.0, False
        self._thread = threading.Thread(target=self._wiederholen, name="wiederholen", daemon=True)
        self._thread.start()

    def write(self, art, code, wert):
        if art == e.EV_REL:
            if code == e.REL_HWHEEL_HI_RES:  # Ganze Rasten kommen zusätzlich, die zählen hier nicht doppelt.
                self._sammlung.append(INPUT(type=0, mi=MOUSEINPUT(mouseData=wert & 0xFFFFFFFF, dwFlags=0x1000)))
        elif code == MIKROFON:
            if wert:
                from . import mikrofon
                threading.Thread(target=mikrofon.umschalten, name="mikrofon", daemon=True).start()
        else:
            self._sammlung += eingaben(code, bool(wert))
            self._merken(code, bool(wert))

    def syn(self):
        if self._sammlung:
            self._senden(self._sammlung)
            self._sammlung = []

    def close(self):
        with self._bedingung:
            self._ende = True
            self._bedingung.notify()

    @staticmethod
    def _senden(liste):
        user32.SendInput(len(liste), (INPUT * len(liste))(*liste), c.sizeof(INPUT))

    # Wiederholung -------------------------------------------------------------------------

    @staticmethod
    def _tempo():
        """Verzögerung und Abstand in Sekunden, wie in der Systemsteuerung eingestellt."""
        verzug, tempo = c.c_uint(1), c.c_uint(31)
        user32.SystemParametersInfoW(0x16, 0, c.byref(verzug), 0)  # SPI_GETKEYBOARDDELAY, 0 bis 3
        user32.SystemParametersInfoW(0x0A, 0, c.byref(tempo), 0)   # SPI_GETKEYBOARDSPEED, 0 bis 31
        return 0.25 * (verzug.value + 1), 1 / (2.5 + tempo.value * 27.5 / 31)

    def _merken(self, code, unten):
        if code in MAUS or code in OHNE_WIEDERHOLUNG:
            return
        with self._bedingung:
            if unten:
                self._gehalten, self._naechste = code, time.monotonic() + self._tempo()[0]
            elif self._gehalten == code:
                self._gehalten = None
            self._bedingung.notify()

    def _wiederholen(self):
        while True:
            with self._bedingung:
                while not self._ende and (self._gehalten is None or (rest := self._naechste - time.monotonic()) > 0):
                    self._bedingung.wait(None if self._gehalten is None else rest)
                if self._ende:
                    return
                code = self._gehalten
                self._naechste = time.monotonic() + self._tempo()[1]
                self._senden(eingaben(code, True))  # Unter der Sperre, sonst käme sie noch nach dem Loslassen an.
