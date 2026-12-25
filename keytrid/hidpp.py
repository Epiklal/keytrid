"""HID++ 2.0 über /dev/hidraw, ohne Zusatzpakete.

Ein Endpunkt ist ein hidraw-Gerät. Darüber sind ein (Kabel, Headset-Empfänger)
oder mehrere Geräte (Lightspeed-Empfänger) über ihren Index erreichbar.
"""
import glob
import os
import select
import struct
import threading
import time
from .sprache import tr

LOGITECH = 0x046D
SW_ID = 0x0D  # der Kernel nutzt 0x01, Solaar wechselt durch 0x02 bis 0x0F
KURZ, LANG, SEHR_LANG = 0x10, 0x11, 0x12

F_FEATURE_SET = 0x0001
F_FIRMWARE = 0x0003
F_NAME = 0x0005
F_AKKU_STAND = 0x1000
F_AKKU_SPANNUNG = 0x1001
F_AKKU_EINHEIT = 0x1004
F_ADC = 0x1F20
F_FUNK_STATUS = 0x1D4B
F_SMARTSHIFT = 0x2110
F_DPI = 0x2201
F_DPI_NEU = 0x2202
F_FN_ALT = 0x40A0
F_FN = 0x40A2
F_FN_HOST = 0x40A3
F_TASTEN_SPERREN = 0x4522
F_GTASTEN = 0x8010
F_MTASTEN = 0x8020
F_MR = 0x8030
F_HELLIGKEIT = 0x8040
F_ABTASTRATE = 0x8060
F_ABTASTRATE_NEU = 0x8061
F_LED = 0x8070
F_RGB = 0x8071
F_TASTENLICHT_ALT = 0x8080
F_TASTENLICHT = 0x8081
F_PROFILE = 0x8100
F_KNOPF_SPION = 0x8110
F_NEBENTON = 0x8300
F_EQUALIZER = 0x8310

FEHLER = {
    1: "unbekannt", 2: tr("ungültiger Wert"), 3: tr("außerhalb des Bereichs"), 4: tr("Hardwarefehler"),
    5: tr("Gerät nicht verbunden"), 6: tr("ungültiger Feature-Index"), 7: tr("ungültige Funktion"),
    8: tr("beschäftigt"), 9: tr("nicht unterstützt"),
}


class HidppFehler(Exception):
    def __init__(self, code, text=None):
        self.code = code
        super().__init__(text or FEHLER.get(code, tr("Fehler {}").format(code)))


class NichtErreichbar(HidppFehler):
    def __init__(self, text=tr("Gerät antwortet nicht")):
        super().__init__(-1, text)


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


class Endpunkt:
    """Ein geöffnetes hidraw-Gerät mit Lesethread."""

    def __init__(self, pfad, pid, bei_ereignis=None, bei_ende=None):
        self.pfad, self.pid = pfad, pid
        self.bei_ereignis = bei_ereignis
        self.bei_ende = bei_ende
        self.fd = os.open(pfad, os.O_RDWR | os.O_NONBLOCK | os.O_CLOEXEC)
        self.offen = True
        self._sperre = threading.RLock()
        self._bedingung = threading.Condition()
        self._erwartet = None
        self._antwort = None
        self._strom = None  # (Gerät, Index, Adressen), dazu gezählte Antworten
        self._strom_zahl = 0
        self._wecker_r, self._wecker_w = os.pipe2(os.O_NONBLOCK | os.O_CLOEXEC)
        self._thread = threading.Thread(target=self._lesen, name=f"hidpp-{pfad}", daemon=True)
        self._thread.start()

    @property
    def ist_empfaenger(self):
        return 0xC500 <= self.pid < 0xC600

    @property
    def plaetze(self):
        """Unter welchen Nummern Geräte antworten können."""
        if not self.ist_empfaenger:
            return (0xFF,)
        # Unifying und Bolt nehmen sechs Geräte, Powerplay meldet die Matte als Nummer 7.
        return {0xC52B: range(1, 7), 0xC532: range(1, 7), 0xC548: range(1, 7), 0xC53A: (1, 7)}.get(self.pid, (1, 2))

    def schliessen(self):
        if not self.offen:
            return
        self.offen = False
        os.write(self._wecker_w, b"x")
        if threading.current_thread() is not self._thread:
            self._thread.join(1)
        for fd in (self.fd, self._wecker_r, self._wecker_w):
            try:
                os.close(fd)
            except OSError:
                pass

    def _lesen(self):
        while self.offen:
            try:
                bereit, _, _ = select.select([self.fd, self._wecker_r], [], [])
                if self._wecker_r in bereit:
                    return
                bericht = os.read(self.fd, 64)
            except BlockingIOError:
                continue
            except OSError:
                break
            if not bericht:
                break
            if bericht[0] in (KURZ, LANG, SEHR_LANG) and len(bericht) >= 7:
                self._verteilen(bericht)
        with self._bedingung:
            self._bedingung.notify_all()
        if self.offen and self.bei_ende:
            self.bei_ende(self)

    def _verteilen(self, b):
        with self._bedingung:
            s = self._strom
            if s and b[1] == s[0] and (b[2] == s[1] and b[3] in s[2] or b[2] == 0xFF and b[3] == s[1] and b[4] in s[2]):
                self._strom_zahl += 1
                self._bedingung.notify_all()
                return
            e = self._erwartet
            if e and self._antwort is None and b[1] == e[0]:
                if b[2] == e[1] and b[3] == e[2]:
                    self._antwort = ("ok", b[4:])
                elif b[2] in (0xFF, 0x8F) and b[3] == e[1] and b[4] == e[2]:
                    self._antwort = ("v2" if b[2] == 0xFF else "v1", b[5])
                if self._antwort:
                    self._bedingung.notify_all()
                    return
        # 0x40/0x41: Der Empfänger meldet, dass sich ein Funkgerät an- oder abmeldet.
        if b[0] == KURZ and b[2] in (0x40, 0x41):
            if self.bei_ereignis:
                self.bei_ereignis(self, b[1], None, b[2], b[4:])
            return
        # Ereignisse tragen die Software-ID 0, alles andere sind fremde Antworten.
        if b[2] not in (0xFF, 0x8F) and b[3] & 0x0F == 0 and self.bei_ereignis:
            self.bei_ereignis(self, b[1], b[2], b[3] >> 4, b[4:])

    def anfrage(self, geraet, index, funktion, daten=b"", frist=1.0):
        adresse = (funktion << 4) | SW_ID
        paket = bytes((LANG, geraet, index, adresse)) + bytes(daten)
        paket = paket.ljust(20, b"\0")
        if len(paket) != 20:
            raise ValueError(tr("zu viele Daten für einen Bericht"))
        with self._sperre:
            if not self.offen:
                raise NichtErreichbar(tr("Verbindung geschlossen"))
            with self._bedingung:
                self._erwartet, self._antwort = (geraet, index, adresse), None
            try:
                os.write(self.fd, paket)
            except OSError as f:
                raise NichtErreichbar(str(f)) from f
            ende = time.monotonic() + frist
            with self._bedingung:
                while self._antwort is None:
                    rest = ende - time.monotonic()
                    if rest <= 0 or not self._thread.is_alive():
                        self._erwartet = None
                        raise NichtErreichbar()
                    self._bedingung.wait(rest)
                art, wert = self._antwort
                self._erwartet = None
        if art == "ok":
            return wert
        if art == "v1":  # Empfänger meldet: Gerät schläft oder ist aus
            raise NichtErreichbar(tr("Gerät schläft oder ist ausgeschaltet"))
        raise HidppFehler(wert)


    def strom(self, geraet, index, befehle, breite=2, frist=0.25, bericht=LANG):
        """Viele Befehle schnell nacheinander, höchstens `breite` davon unbeantwortet.

        Mehr verkraftet die G915 nicht, sie lässt dann einzelne fallen.
        """
        adressen = {(fn << 4) | SW_ID for fn, _ in befehle}
        with self._sperre:
            if not self.offen:
                raise NichtErreichbar(tr("Verbindung geschlossen"))
            with self._bedingung:
                self._strom, self._strom_zahl = (geraet, index, adressen), 0
            try:
                for i, (fn, daten) in enumerate(befehle):
                    with self._bedingung:
                        if not self._bedingung.wait_for(lambda: i - self._strom_zahl < breite, frist):
                            raise NichtErreichbar(tr("Lichtbefehle bleiben unbeantwortet"))
                    os.write(self.fd, bytes((bericht, geraet, index, (fn << 4) | SW_ID)) + daten.ljust(16 if bericht == LANG else 60, b"\0"))
                with self._bedingung:
                    if not self._bedingung.wait_for(lambda: self._strom_zahl >= len(befehle), frist):
                        raise NichtErreichbar(tr("Lichtbefehle bleiben unbeantwortet"))
            except OSError as f:
                raise NichtErreichbar(str(f)) from f
            finally:
                with self._bedingung:
                    self._strom = None


class Hidpp:
    """Ein Gerät hinter einem Endpunkt."""

    def __init__(self, endpunkt, index):
        self.endpunkt, self.index = endpunkt, index
        self.features = {}
        self.nach_index = {}

    def ping(self, frist=0.6):
        antwort = self.endpunkt.anfrage(self.index, 0, 1, b"\0\0\x5a", frist)
        return antwort[0], antwort[1]

    def feature_index(self, nummer):
        if nummer not in self.features:
            i = self.endpunkt.anfrage(self.index, 0, 0, struct.pack(">H", nummer))[0]
            self.features[nummer] = i
            if i:
                self.nach_index[i] = nummer
        return self.features[nummer]

    def kann(self, nummer):
        return self.feature_index(nummer) != 0

    def ruf(self, feature, funktion, *daten, frist=1.0):
        i = self.feature_index(feature)
        if not i:
            raise HidppFehler(9)
        roh = b"".join(bytes((d,)) if isinstance(d, int) else bytes(d) for d in daten)
        for versuch in range(3):
            try:
                return self.endpunkt.anfrage(self.index, i, funktion, roh, frist)
            except HidppFehler as f:
                if f.code != 8 or versuch == 2:
                    raise
                time.sleep(0.05)

    def strom(self, feature, befehle, bericht=LANG, breite=1):
        self.endpunkt.strom(self.index, self.feature_index(feature), befehle, bericht=bericht, breite=breite)

    def geraetetyp(self):
        """0 Tastatur, 2 Nummernblock, 3 Maus, 4 Touchpad, 5 Trackball, 8 Headset ..."""
        return self.ruf(F_NAME, 2)[0]

    def kennung(self):
        """Bleibt gleich, egal ob das Gerät am Kabel oder am Empfänger hängt."""
        roh = self.ruf(F_FIRMWARE, 0)
        einheit, modell = roh[1:5].hex(), roh[7:13].hex()
        return einheit if einheit not in ("00000000", "ffffffff") else modell.strip("0") or modell

    def name(self):
        laenge = self.ruf(F_NAME, 0)[0]
        text = b""
        while len(text) < laenge:
            text += self.ruf(F_NAME, 1, len(text))[: laenge - len(text)]
        return text.decode("ascii", "replace").strip("\0 ")
