"""Schaltung des G25: Hebelposition, Umschalter und die Hilfe für den Rückwärtsgang.

Das Rad schickt in seinen Rohdaten mehr, als der Treiber weitergibt: Byte 8 und 9 sind
die Lage des Hebels, Bit 7 in Byte 2 der Umschalter (Gänge oder Automatik) und Bit 3 in
Byte 10 der Druckkontakt im Hebel. Alles am echten Gerät nachgemessen.

Bei älteren Schaltungen reißt der Druckkontakt ab, sobald man den gedrückten Hebel in
Richtung 6. Gang zieht. Das Rad meldet dann den 6. statt des Rückwärtsgangs. Die Hilfe
merkt sich den Druck und benennt den Knopf im Treiber um, bevor der Gang einrastet.
Spiele bekommen so den Rückwärtsgang direkt vom Lenkrad.
"""
import struct

ERSTER, SECHSTER, LETZTER = 13, 18, 19  # Knopfnummern im HID-Bericht: 1. bis 6. Gang, rückwärts
CODE_GANG = {13: 300, 14: 301, 18: 705}
CODE_RUECK, WIPPE_HOCH, WIPPE_RUNTER = 706, 292, 293


class Knopfkarte:
    """Ändert im Treiber, welchen Tastencode ein Knopf sendet. Gilt bis zum Ausstecken."""
    FORM = "<BBHI32s"
    LESEN, SETZEN = 2 << 30 | 40 << 16 | 0x45 << 8 | 4, 1 << 30 | 40 << 16 | 0x45 << 8 | 4

    def __init__(self, fd):
        import fcntl
        self.fd, self._ioctl = fd, fcntl.ioctl

    def lesen(self, nummer):
        roh = self._ioctl(self.fd, self.LESEN, struct.pack(self.FORM, 1, 0, nummer - 1, 0, b""))
        _, laenge, _, code, kennung = struct.unpack(self.FORM, roh)
        return code, int.from_bytes(kennung[:laenge], "little")

    def setzen(self, nummer, code):
        alt, kennung = self.lesen(nummer)
        if kennung != 0x90000 | nummer:
            raise OSError("Unerwartete Knopfkennung")
        if alt != code:
            self._ioctl(self.fd, self.SETZEN, struct.pack(self.FORM, 1, 4, nummer - 1, code, kennung.to_bytes(4, "little")))


class Schaltlogik:
    """Wertet einen Rohbericht nach dem anderen aus. `setzen(Knopf, Code)` ändert die Karte."""
    MERKEN = 1.5      # So lange nach dem letzten Druck zählt der 6. Gang als rückwärts.
    MINDESTENS = 0.1  # So lange muss der Hebel insgesamt gedrückt gewesen sein.
    NACHLAUF = 0.08   # Erst umstellen, wenn das Loslassen beim Spiel angekommen ist.

    def __init__(self, setzen):
        self._setzen = setzen
        self.hilfe, self.automatik = True, "gaenge"
        self.auto = self.druck = self.rueck = False
        self.gang, self.quer, self.laengs = 0, 0.5, 0.5
        self._gedrueckt, self._letzter_druck, self._zuletzt, self._frei_ab = 0.0, -9.0, None, 0.0
        self._karte = dict(CODE_GANG)

    def bericht(self, r, jetzt):
        """Wahr, wenn sich etwas geändert hat, das man anzeigen sollte."""
        vorher = self.auto, self.druck, self.rueck, self.gang
        knoepfe = int.from_bytes(r[:3], "little") >> 4
        gang = next((n for n in range(ERSTER, LETZTER + 1) if knoepfe >> (n - 1) & 1), 0)
        self.auto, self.druck = bool(r[2] >> 7), bool(r[10] >> 3 & 1)
        self.quer, self.laengs = min(1.0, max(0.0, (r[8] - 60) / 140)), min(1.0, max(0.0, (r[9] - 15) / 220))
        dt = min(0.1, jetzt - self._zuletzt) if self._zuletzt is not None else 0.0
        self._zuletzt = jetzt
        if self.gang and not gang:
            self._frei_ab, self._gedrueckt = jetzt + self.NACHLAUF, 0.0  # Gang ist raus, der Druck ist verbraucht.
        self.gang = gang
        if not gang:
            if self.druck and not self.auto:
                self._gedrueckt += dt
                self._letzter_druck = jetzt
            elif jetzt - self._letzter_druck > self.MERKEN:
                self._gedrueckt = 0.0
            if jetzt >= self._frei_ab:
                self.rueck = self.hilfe and not self.auto and self._gedrueckt >= self.MINDESTENS
                self._karte_anpassen()
        return vorher != (self.auto, self.druck, self.rueck, self.gang)

    def _karte_anpassen(self):
        ziel = {**CODE_GANG, SECHSTER: CODE_RUECK if self.rueck else CODE_GANG[SECHSTER]}
        if self.auto and self.automatik != "gaenge":
            vor, zurueck = (WIPPE_HOCH, WIPPE_RUNTER) if self.automatik == "vor_hoch" else (WIPPE_RUNTER, WIPPE_HOCH)
            ziel[13], ziel[14] = vor, zurueck
        for nummer, code in ziel.items():
            if self._karte[nummer] != code:
                self._setzen(nummer, code)
                self._karte[nummer] = code

    def zuruecksetzen(self):
        for nummer, code in CODE_GANG.items():
            self._setzen(nummer, code)
            self._karte[nummer] = code

    def zustand(self):
        return {"auto": self.auto, "druck": self.druck, "rueck": self.rueck, "quer": self.quer, "laengs": self.laengs}
