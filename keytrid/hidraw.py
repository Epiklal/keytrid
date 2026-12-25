"""Zugang zu den Geräten unter Linux über /dev/hidraw, ohne Zusatzpakete."""
import glob
import os
import select

LOGITECH, LANG = 0x046D, 0x11


def _uevent(pfad):
    daten = {}
    try:
        with open(pfad) as f:
            for zeile in f:
                k, _, v = zeile.strip().partition("=")
                daten[k] = v
    except OSError:
        pass
    return daten


def kandidaten():
    """Alle hidraw-Knoten von Logitech, die lange HID++-Berichte kennen."""
    treffer = []
    for sys in sorted(glob.glob("/sys/class/hidraw/hidraw*")):
        info = _uevent(f"{sys}/device/uevent")
        try:
            _bus, vid, pid = (int(x, 16) for x in info["HID_ID"].split(":"))
        except (KeyError, ValueError):
            continue
        if vid != LOGITECH:
            continue
        try:
            with open(f"{sys}/device/report_descriptor", "rb") as f:
                beschreibung = f.read()
        except OSError:
            continue
        if bytes((0x85, LANG)) not in beschreibung:
            continue
        # Der Kernel legt für Funkgeräte zusätzlich virtuelle Knoten an. Die
        # laufen über denselben Empfänger, der hier schon dabei ist.
        if "logitech-djdevice" in os.path.realpath(f"{sys}/device/driver") or 0x4000 <= pid < 0x5000:
            continue
        treffer.append((f"/dev/{os.path.basename(sys)}", pid, info.get("HID_NAME", "")))
    return treffer


class Leitung:
    """Ein geöffnetes hidraw-Gerät. `lesen` wartet, bis etwas kommt oder jemand `wecken` ruft."""

    def __init__(self, pfad):
        self.fd = os.open(pfad, os.O_RDWR | os.O_NONBLOCK | os.O_CLOEXEC)
        self._wecker_r, self._wecker_w = os.pipe2(os.O_NONBLOCK | os.O_CLOEXEC)

    def lesen(self):
        """Der nächste Bericht. None nach `wecken`, leer oder OSError, wenn das Gerät weg ist."""
        while True:
            bereit, _, _ = select.select([self.fd, self._wecker_r], [], [])
            if self._wecker_r in bereit:
                return None
            try:
                return os.read(self.fd, 64)
            except BlockingIOError:
                continue

    def schreiben(self, bericht):
        os.write(self.fd, bericht)

    def wecken(self):
        os.write(self._wecker_w, b"x")

    def schliessen(self):
        for fd in (self.fd, self._wecker_r, self._wecker_w):
            try:
                os.close(fd)
            except OSError:
                pass
