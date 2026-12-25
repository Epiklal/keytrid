"""Liest mit, welche Tasten auf einer Logitech-Tastatur gedrückt werden, für Effekte. Nichts davon wird gespeichert.

Windows erlaubt je Prozess nur einen Empfänger für Rohdaten. Deshalb hört ein Thread für alle Tastaturen zu.
"""
import ctypes as c
import logging
import threading
from ctypes import wintypes as w

from ..name import KENNUNG
from .api import RAWINPUTDEVICE, RAWINPUTHEADER, RAWTASTE, fehler, kernel32, user32
from .tasten import SCAN_ZU_CODE

log = logging.getLogger(KENNUNG)
WM_INPUT, WM_QUIT = 0xFF, 0x12
_SPERRE = threading.Lock()
_empfaenger = {}  # Marke -> (USB-Kennung, Funktion)
_lauscher = None


def raw_zu_code(taste, merker, vk):
    """Tastencode zu einer Meldung aus den Rohdaten. None bei den Füllmeldungen, die Windows dazwischenschiebt."""
    if merker & 4 or vk == 0x13:  # E1 gibt es nur bei Pause
        return 119
    if vk == 0xFF or not taste:
        return None
    if merker & 2:
        return SCAN_ZU_CODE.get(taste | 0x100) if taste != 0x2A else None
    return 69 if taste == 0x45 else SCAN_ZU_CODE.get(taste)


class _Lauscher(threading.Thread):
    def __init__(self):
        super().__init__(name="tippen-windows", daemon=True)
        self._namen, self._bereit, self.nummer = {}, threading.Event(), 0

    def beenden(self):
        self._bereit.wait(2)
        user32.PostThreadMessageW(self.nummer, WM_QUIT, 0, 0)

    def run(self):
        self.nummer = kernel32.GetCurrentThreadId()
        # Ein unsichtbares Fenster, das nur Nachrichten bekommt (HWND_MESSAGE).
        fenster = user32.CreateWindowExW(0, "STATIC", None, 0, 0, 0, 0, 0, w.HWND(-3), None, None, None)
        # Usage 1/6 sind Tastaturen, RIDEV_INPUTSINK liest auch, wenn ein anderes Fenster vorne ist.
        anmeldung = RAWINPUTDEVICE(1, 6, 0x100, fenster)
        angemeldet = fenster and user32.RegisterRawInputDevices(c.byref(anmeldung), 1, c.sizeof(RAWINPUTDEVICE))
        if not angemeldet:
            log.warning("Tippen: %s", fehler())
        nachricht = w.MSG()
        self._bereit.set()
        while angemeldet and user32.GetMessageW(c.byref(nachricht), None, 0, 0) > 0:
            if nachricht.message == WM_INPUT:
                self._lesen(nachricht.lParam)
            user32.DispatchMessageW(c.byref(nachricht))
        if fenster:
            user32.DestroyWindow(fenster)

    def _geraetename(self, griff):
        if griff not in self._namen:
            laenge = w.UINT(512)
            puffer = c.create_unicode_buffer(laenge.value)
            user32.GetRawInputDeviceInfoW(griff, 0x20000007, puffer, c.byref(laenge))  # RIDI_DEVICENAME
            self._namen[griff] = puffer.value.lower()
        return self._namen[griff]

    def _lesen(self, griff):
        daten = RAWTASTE()
        laenge = w.UINT(c.sizeof(daten))
        gelesen = user32.GetRawInputData(griff, 0x10000003, c.byref(daten), c.byref(laenge), c.sizeof(RAWINPUTHEADER))  # RID_INPUT
        if gelesen in (0, 0xFFFFFFFF) or daten.header.dwType != 1:
            return
        t = daten.keyboard
        code = raw_zu_code(t.MakeCode, t.Flags, t.VKey)
        if code is None:
            return
        name = self._geraetename(daten.header.hDevice)
        for pid, funktion in list(_empfaenger.values()):
            if gehoert_zu(name, pid):
                funktion(code, not t.Flags & 1)


def gehoert_zu(name, pid):
    """Ob ein Gerätename zu dieser Kennung gehört. Über Bluetooth heißt es dort vid&02046d_pid&b35b."""
    return "046d" in name and (f"pid_{pid:04x}" in name or f"pid&{pid:04x}" in name)


def mitlesen(pid, funktion, ende):
    """Ruft funktion(Tastencode, gedrückt) für jede Taste dieser Tastatur, bis `ende` gesetzt ist."""
    global _lauscher
    marke = object()
    with _SPERRE:
        _empfaenger[marke] = pid, funktion
        if _lauscher is None or not _lauscher.is_alive():
            _lauscher = _Lauscher()
            _lauscher.start()
    ende.wait()
    with _SPERRE:
        del _empfaenger[marke]
        if not _empfaenger and _lauscher:
            _lauscher.beenden()
            _lauscher.join(1)
            _lauscher = None
