"""Zugang zu Logitech-Geräten unter Windows.

Windows macht aus jeder Sammlung im HID-Deskriptor ein eigenes Gerät. Kurze, lange und sehr lange HID++-Berichte
liegen deshalb meist auf drei Geräten, die zusammengehören. Eine Leitung öffnet sie alle.
"""
import ctypes as c
import threading
from ctypes import wintypes as w
from typing import NamedTuple

from .api import (
    ENDLOS, FRIST_UM, GENERIC_READ, GENERIC_WRITE, GUID, HID_GUT, HIDD_ATTRIBUTES, HIDP_CAPS, HIDP_FELD, OVERLAPPED, SP_DEVICE_INTERFACE_DATA,
    SP_DEVINFO_DATA, TEILEN, UEBERLAPPT, UNGUELTIG, VORHANDEN, WARTET, cfgmgr32, fehler, hid, kernel32, setupapi,
)

LOGITECH, LANG = 0x046D, 0x11
HIDPP_BERICHTE = {0x10, 0x11, 0x12}
_SPERRE = threading.Lock()
_gelesen = {}  # Pfad -> Teil oder None. Was ein Gerät kann, ändert sich nicht, deshalb genügt einmal nachsehen.


class Teil(NamedTuple):
    """Eine Sammlung eines HID-Geräts."""
    pfad: str
    pid: int
    version: int
    seite: int          # Usage Page
    art: int            # Usage
    ein: int            # Länge der Berichte vom Gerät, mit der Nummer am Anfang
    aus: int            # Länge der Berichte zum Gerät
    nummern: frozenset  # Berichtsnummern, 0 = ohne Nummer
    gruppe: str         # Gleich bei allen Sammlungen desselben Geräts
    name: str


# Suchen -----------------------------------------------------------------------------------


def _schnittstellen():
    """Alle HID-Geräte als (Pfad, Gruppe)."""
    guid = GUID()
    hid.HidD_GetHidGuid(c.byref(guid))
    liste = setupapi.SetupDiGetClassDevsW(c.byref(guid), None, None, 0x12)  # DIGCF_PRESENT | DIGCF_DEVICEINTERFACE
    if liste in (None, UNGUELTIG):
        return []
    ergebnis, nummer = [], 0
    try:
        while True:
            daten = SP_DEVICE_INTERFACE_DATA(cbSize=c.sizeof(SP_DEVICE_INTERFACE_DATA))
            if not setupapi.SetupDiEnumDeviceInterfaces(liste, None, c.byref(guid), nummer, c.byref(daten)):
                return ergebnis
            nummer += 1
            laenge, info = w.DWORD(), SP_DEVINFO_DATA(cbSize=c.sizeof(SP_DEVINFO_DATA))
            setupapi.SetupDiGetDeviceInterfaceDetailW(liste, c.byref(daten), None, 0, c.byref(laenge), None)
            puffer = c.create_string_buffer(max(laenge.value, 8))
            # cbSize meint den festen Teil: 4 Bytes Größe und das erste Zeichen, aufgefüllt auf 8 unter 64 Bit.
            c.cast(puffer, c.POINTER(w.DWORD))[0] = 8 if c.sizeof(c.c_void_p) == 8 else 6
            if setupapi.SetupDiGetDeviceInterfaceDetailW(liste, c.byref(daten), puffer, laenge, None, c.byref(info)):
                pfad = c.wstring_at(c.addressof(puffer) + 4)
                ergebnis.append((pfad, info.DevInst))
    finally:
        setupapi.SetupDiDestroyDeviceInfoList(liste)


def _gruppe(pfad, knoten):
    """Name des übergeordneten Geräts, das alle Sammlungen gemeinsam haben."""
    eltern, puffer = w.DWORD(), c.create_unicode_buffer(256)
    if cfgmgr32.CM_Get_Parent(c.byref(eltern), knoten, 0) == 0 and cfgmgr32.CM_Get_Device_IDW(eltern, puffer, 256, 0) == 0:
        return puffer.value.lower()
    return gruppe_aus_pfad(pfad)


def gruppe_aus_pfad(pfad):
    r"""Aus \\?\hid#vid_046d&pid_c539&mi_02&col02#9&2f5d&0&0001#{...} fallen die Nummer der Sammlung und das Ende weg."""
    teile = pfad.lower().split("#")
    if len(teile) < 3:
        return pfad.lower()
    return teile[1].split("&col")[0] + "#" + teile[2].rsplit("&", 1)[0]


def _felder(funktion, art, anzahl, daten):
    if not anzahl:
        return []
    felder, zahl = (HIDP_FELD * anzahl)(), w.USHORT(anzahl)
    return list(felder[:zahl.value]) if funktion(art, felder, c.byref(zahl), daten) == HID_GUT else []


def _ansehen(pfad, knoten):
    griff = kernel32.CreateFileW(pfad, 0, TEILEN, None, VORHANDEN, 0, None)  # Ohne Rechte geht das auch bei Tastaturen.
    if griff in (None, UNGUELTIG):
        return None
    daten = c.c_void_p()
    try:
        a = HIDD_ATTRIBUTES(Size=c.sizeof(HIDD_ATTRIBUTES))
        if not hid.HidD_GetAttributes(griff, c.byref(a)) or a.VendorID != LOGITECH or not hid.HidD_GetPreparsedData(griff, c.byref(daten)):
            return None
        k = HIDP_CAPS()
        if hid.HidP_GetCaps(daten, c.byref(k)) != HID_GUT:
            return None
        nummern = {f.ReportID for f in _felder(hid.HidP_GetValueCaps, 0, k.NumberInputValueCaps, daten)
                   + _felder(hid.HidP_GetButtonCaps, 0, k.NumberInputButtonCaps, daten)}
        name = c.create_unicode_buffer(128)
        name = name.value if hid.HidD_GetProductString(griff, name, c.sizeof(name)) else ""
        return Teil(pfad, a.ProductID, a.VersionNumber, k.UsagePage, k.Usage, k.InputReportByteLength, k.OutputReportByteLength,
                    frozenset(nummern), _gruppe(pfad, knoten), name.strip())
    finally:
        if daten:
            hid.HidD_FreePreparsedData(daten)
        kernel32.CloseHandle(griff)


def teile():
    """Alle Sammlungen aller angeschlossenen Logitech-Geräte."""
    with _SPERRE:
        da = {pfad: knoten for pfad, knoten in _schnittstellen() if "046d" in pfad.lower()}
        for pfad in _gelesen.keys() - da.keys():
            del _gelesen[pfad]
        for pfad in da.keys() - _gelesen.keys():
            teil = _ansehen(pfad, da[pfad])
            if teil:  # Beim Einstecken klappt es manchmal erst beim nächsten Mal.
                _gelesen[pfad] = teil
        return [_gelesen[p] for p in sorted(_gelesen)]


def teil(pfad):
    return next((t for t in teile() if t.pfad == pfad), None)


def zusammen(pfad):
    """Die HID++-Sammlungen des Geräts, zu dem dieser Pfad gehört."""
    alle = teile()
    gruppe = next((t.gruppe for t in alle if t.pfad == pfad), None)
    return [t for t in alle if t.gruppe == gruppe and t.nummern & HIDPP_BERICHTE and t.seite >= 0xFF00]


def kandidaten():
    """Alle Geräte, die lange HID++-Berichte kennen, als (Pfad, Kennung, Name)."""
    # 0x4000 bis 0x4FFF vergeben Empfänger für Funkgeräte, die hier schon über den Empfänger laufen.
    return [(t.pfad, t.pid, t.name) for t in teile() if t.seite >= 0xFF00 and LANG in t.nummern and not 0x4000 <= t.pid < 0x5000]


def angeschlossen():
    """Alles von Logitech als (Kennung, Name), jedes Gerät einmal."""
    namen = {}
    for t in teile():
        namen[t.pid] = namen.get(t.pid) or t.name
    return [(pid, name or "no name") for pid, name in sorted(namen.items())]


# Lesen und Schreiben ------------------------------------------------------------------------


def _ereignis():
    return kernel32.CreateEventW(None, True, False, None)


class _Kanal:
    """Eine geöffnete Sammlung mit einem Leseauftrag, der immer im Hintergrund wartet."""

    def __init__(self, t):
        self.teil, self.wartet = t, False
        self.griff = kernel32.CreateFileW(t.pfad, GENERIC_READ | GENERIC_WRITE, TEILEN, None, VORHANDEN, UEBERLAPPT, None)
        if self.griff in (None, UNGUELTIG):
            raise fehler()
        hid.HidD_SetNumInputBuffers(self.griff, 256)
        self.puffer = c.create_string_buffer(max(t.ein, 1))
        self.auftrag = OVERLAPPED(hEvent=_ereignis())

    def bestellen(self):
        if not self.wartet:
            if not kernel32.ReadFile(self.griff, self.puffer, self.teil.ein, None, c.byref(self.auftrag)) and c.get_last_error() != WARTET:
                raise fehler()
            self.wartet = True

    def abholen(self):
        anzahl = w.DWORD()
        self.wartet = False
        if not kernel32.GetOverlappedResult(self.griff, c.byref(self.auftrag), c.byref(anzahl), False):
            raise fehler()
        return self.puffer.raw[:anzahl.value]

    def schliessen(self):
        if self.wartet:
            # Windows schreibt noch in den Puffer, bis der Auftrag wirklich beendet ist.
            kernel32.CancelIoEx(self.griff, None)
            kernel32.GetOverlappedResult(self.griff, c.byref(self.auftrag), c.byref(w.DWORD()), True)
            self.wartet = False
        kernel32.CloseHandle(self.griff)
        kernel32.CloseHandle(self.auftrag.hEvent)


class Leitung:
    """Alle HID++-Sammlungen eines Geräts oder die angegebenen Teile. Gleiche Aufrufe wie hidraw.Leitung."""
    SCHREIBFRIST = 1000  # Millisekunden

    def __init__(self, pfad, auswahl=None):
        auswahl = zusammen(pfad) if auswahl is None else auswahl
        if not auswahl:
            raise FileNotFoundError(pfad)
        self._kanaele = []
        try:
            for t in auswahl:
                self._kanaele.append(_Kanal(t))
        except OSError:
            for k in self._kanaele:
                k.schliessen()
            raise
        self._wecker, self._geschrieben, self._sperre = _ereignis(), _ereignis(), threading.Lock()
        griffe = [self._wecker, *(k.auftrag.hEvent for k in self._kanaele)]
        self._warten, self._offen = (w.HANDLE * len(griffe))(*griffe), True

    def lesen(self):
        """Der nächste Bericht mit seiner Nummer vorne. None nach `wecken`, OSError, wenn das Gerät weg ist."""
        for k in self._kanaele:
            k.bestellen()
        nummer = kernel32.WaitForMultipleObjects(len(self._warten), self._warten, False, ENDLOS)
        if nummer == 0:
            return None
        if nummer >= len(self._warten):
            raise fehler()
        return self._kanaele[nummer - 1].abholen()

    def schreiben(self, bericht):
        k = next((k for k in self._kanaele if bericht[0] in k.teil.nummern and k.teil.aus), None)
        if k is None:
            raise OSError(f"no channel for report {bericht[0]:#x}")
        # Windows verlangt die volle Länge des längsten Berichts dieser Sammlung.
        bericht = bytes(bericht).ljust(k.teil.aus, b"\0")
        with self._sperre:
            if not self._offen:
                raise OSError("closed")
            auftrag, anzahl = OVERLAPPED(hEvent=self._geschrieben), w.DWORD()
            if not kernel32.WriteFile(k.griff, bericht, len(bericht), None, c.byref(auftrag)) and c.get_last_error() != WARTET:
                raise fehler()
            if kernel32.WaitForSingleObject(self._geschrieben, self.SCHREIBFRIST) == FRIST_UM:
                kernel32.CancelIoEx(k.griff, c.byref(auftrag))
            if not kernel32.GetOverlappedResult(k.griff, c.byref(auftrag), c.byref(anzahl), True):
                raise fehler()

    def wecken(self):
        with self._sperre:
            if self._offen:
                kernel32.SetEvent(self._wecker)

    def schliessen(self):
        """Erst rufen, wenn niemand mehr in `lesen` wartet."""
        with self._sperre:
            if not self._offen:
                return
            self._offen = False
            for k in self._kanaele:
                k.schliessen()
            for griff in (self._wecker, self._geschrieben):
                kernel32.CloseHandle(griff)


# Spielgeräte --------------------------------------------------------------------------------


class Spielgeraet:
    """Zerlegt die Berichte eines Lenkrads in Achsen (Usage -> Wert), Knöpfe und Steuerkreuz."""
    KREUZ = 0x39

    def __init__(self, pfad):
        griff = kernel32.CreateFileW(pfad, 0, TEILEN, None, VORHANDEN, 0, None)
        if griff in (None, UNGUELTIG):
            raise fehler()
        self._daten = c.c_void_p()
        try:
            if not hid.HidD_GetPreparsedData(griff, c.byref(self._daten)):
                raise fehler()
        finally:
            kernel32.CloseHandle(griff)
        k = HIDP_CAPS()
        hid.HidP_GetCaps(self._daten, c.byref(k))
        self.achsen, self.kreuz = {}, None  # Usage -> (kleinster, größter Wert)
        for f in _felder(hid.HidP_GetValueCaps, 0, k.NumberInputValueCaps, self._daten):
            if f.UsagePage != 1:
                continue
            for usage in range(f.UsageMin, (f.UsageMax if f.IsRange else f.UsageMin) + 1):
                # Steht im Deskriptor FFFF als zwei Bytes, liest Windows das als -1.
                grenzen = f.LogicalMin, f.LogicalMax if f.LogicalMax > f.LogicalMin else (1 << f.BitSize) - 1
                if usage == self.KREUZ:
                    self.kreuz = grenzen
                else:
                    self.achsen[usage] = grenzen
        self.knoepfe = sorted({n for f in _felder(hid.HidP_GetButtonCaps, 0, k.NumberInputButtonCaps, self._daten) if f.UsagePage == 9
                               for n in range(f.UsageMin, (f.UsageMax if f.IsRange else f.UsageMin) + 1)})

    def _wert(self, usage, bericht):
        wert = w.ULONG()
        gut = hid.HidP_GetUsageValue(0, 1, 0, usage, c.byref(wert), self._daten, bericht, len(bericht)) == HID_GUT
        return wert.value if gut else None

    def lesen(self, bericht):
        """(Achsen, gedrückte Knöpfe, Richtung des Steuerkreuzes von 0 = oben im Uhrzeigersinn oder None)"""
        achsen = {u: wert for u in self.achsen if (wert := self._wert(u, bericht)) is not None}
        liste, anzahl = (w.USHORT * max(1, len(self.knoepfe)))(), w.ULONG(len(self.knoepfe))
        gut = hid.HidP_GetUsages(0, 9, 0, liste, c.byref(anzahl), self._daten, bericht, len(bericht)) == HID_GUT
        richtung = None
        if self.kreuz:
            wert = self._wert(self.KREUZ, bericht)
            if wert is not None and self.kreuz[0] <= wert <= self.kreuz[1]:
                richtung = wert - self.kreuz[0]
        return achsen, set(liste[:anzahl.value]) if gut else set(), richtung

    def schliessen(self):
        if self._daten:
            hid.HidD_FreePreparsedData(self._daten)
            self._daten = None
