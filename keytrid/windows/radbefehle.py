"""Was Logitech-Lenkräder verstehen. Nur Bytes, ohne Zugriff auf ein Gerät.

Unter Linux erledigt das der Kernel, die Befehle stehen dort in hid-lg4ff.c, die Lage der Achsen in hid-lg.c und die
Räder mit HID++ in hid-logitech-hidpp.c.
"""
import struct

G25, G27, G29, DFGT, DFP, DF = 0xC299, 0xC29B, 0xC24F, 0xC29A, 0xC298, 0xC294
MOMO, MOMO2 = 0xC295, 0xCA03
MIT_WINKEL = {G25, G27, G29, DFGT, 0xC266}
MIT_HIDPP = {0xC262, 0xC26E, 0xC268, 0xC272}
F_KRAFT = 0x8123  # HID++-Funktion für Force Feedback
# Mehrere Modelle melden sich nach dem Einstecken als Driving Force. Welches es wirklich ist, verrät die Geräteversion:
# (Maske, Wert, Modell, Befehle zum Umschalten)
_ZURUECK = b"\xf8\x0a\0\0\0\0\0"  # Nach einem Neustart der USB-Verbindung gilt wieder der alte Modus.
VERKLEIDUNG = (
    (0xFFF8, 0x1350, G29, (_ZURUECK, b"\xf8\x09\x05\x01\x01\0\0")), (0xFF00, 0x8900, G29, (_ZURUECK, b"\xf8\x09\x05\x01\x01\0\0")),
    (0xFF00, 0x1300, DFGT, (_ZURUECK, b"\xf8\x09\x03\x01\0\0\0")), (0xFFF0, 0x1230, G27, (_ZURUECK, b"\xf8\x09\x04\x01\0\0\0")),
    (0xFF00, 0x1200, G25, (b"\xf8\x10\0\0\0\0\0",)), (0xF000, 0x1000, DFP, (b"\xf8\x01\0\0\0\0\0",)),
)
# Diese Räder melden Windows Gas und Bremse nur als eine gemeinsame Achse. Einzeln stehen sie trotzdem im Bericht:
# {Rolle: (erstes Bit, Bits)}
EINZELN = {
    DF: {"gas": (40, 8), "bremse": (48, 8)}, DFP: {"gas": (40, 8), "bremse": (48, 8)}, MOMO: {"gas": (32, 8), "bremse": (40, 8)},
    MOMO2: {"gas": (32, 8), "bremse": (40, 8)},
}
KRAFT_AUS = b"\x13\0\0\0\0\0\0"
# Richtung des Steuerkreuzes als (x, y), 0 ist oben, dann im Uhrzeigersinn
RICHTUNG = ((0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1))


def umschaltbefehle(version):
    """Befehle, mit denen ein verkleidetes Rad sein richtiges Modell zeigt. Leer beim echten Driving Force."""
    return next((befehle for maske, wert, _modell, befehle in VERKLEIDUNG if version & maske == wert), ())


def winkel(pid, grad):
    """Befehle für den Lenkwinkel."""
    if pid in MIT_WINKEL:
        return [b"\xf8\x81" + struct.pack("<H", grad) + b"\0\0\0"]
    if pid != DFP:
        return []
    voll = 900 if grad > 200 else 200
    grob = bytes((0xF8, 3 if voll == 900 else 2, 0, 0, 0, 0, 0))
    if grad == voll:
        return [grob, b"\x81\x0b\0\0\0\0\0"]
    links = (voll - grad + 1) * 2047 // voll
    rechts = 0xFFF - links
    return [grob, bytes((0x81, 0x0B, links >> 4, rechts >> 4, 0xFF, (rechts & 0xE) << 4 | links & 0xE, 0xFF))]


def dfp_achse(wert, grad):
    """Das Driving Force Pro zählt immer in 200 oder 900 Grad, auch wenn weniger eingestellt ist."""
    if grad in (200, 900):
        return wert
    return max(0, min(16383, 8192 + (wert - 8192) * (200 if grad < 200 else 900) // grad))


def zentrierung(pid, version, prozent):
    """Befehle für die Rückstellung zur Mitte, 0 schaltet sie ab."""
    staerke = round(max(0, min(100, prozent)) * 65535 / 100)
    if pid == DF and version >> 8 == 0x21:  # Formula Force EX
        staerke = staerke * 90 // 65535
        return [bytes((0xFE, 3, 0, 0, staerke, 0, 0))]
    if not staerke:
        return [b"\xf5\0\0\0\0\0\0"]
    knick = 0xAAAA
    unten, oben = min(staerke, knick), max(0, staerke - knick)
    a, b = 0x0C * unten + 0x06 * oben, 0x80 * unten + 0xFF * oben
    if pid not in (MOMO, MOMO2):
        a >>= 1
    return [bytes((0xFE, 0x0D, a // knick, a // knick, min(255, b // knick), 0, 0)), b"\x14\0\0\0\0\0\0"]


def kraft(wert):
    """Befehl für eine gleichbleibende Kraft von -1 bis 1."""
    x = max(0, min(255, 0x80 - round(wert * 0x7F)))
    return KRAFT_AUS if x == 0x80 else bytes((0x11, 0x08, x, 0x80, 0, 0, 0))


def hidpp_kraft(platz, wert, dauer):
    """Ein Effekt für Räder mit HID++. Er endet nach `dauer` Millisekunden von selbst."""
    return struct.pack(">BBHHh6x", platz, 0x80, dauer, 0, round(-max(-1.0, min(1.0, wert)) * 0x7FFF))


def hidpp_zentrierung(platz, prozent):
    """Eine Feder zur Mitte ohne Ende, dieselben Werte wie im Linux-Treiber."""
    m = round(max(0, min(100, prozent)) * 65535 / 100)
    rand, steigung = struct.pack(">H", m >> 1), struct.pack(">H", m >> 3)
    return bytes((platz, 0x86, 0, 0, 0, 0)) + rand + steigung + bytes(4) + steigung + rand


def bits(bericht, ab, anzahl):
    """Ein Feld aus dem Bericht ohne Berichtsnummer."""
    return int.from_bytes(bericht, "little") >> ab & (1 << anzahl) - 1
