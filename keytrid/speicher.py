"""Schreibt Einstellungen in den Onboard-Speicher, damit sie auch ohne die App gelten.

Geändert werden nur die Felder, deren Bedeutung feststeht. Alles andere im Profil
bleibt Byte für Byte, wie es war. Vor jedem Schreiben wird das alte Profil gesichert,
danach wird gelesen und verglichen.
"""
import glob
import logging
import os
import struct
import time

from .geraete import EFFEKT_NR, GERAETEFUNKTION, MEDIEN, MODIFIER, RATE_ALT, effekt_bytes, schlaf_sekunden
from .hidpp import F_PROFILE, HidppFehler
from .konfig import ORDNER
from .name import KENNUNG
from .tastenplan import HID_ZU_EVDEV
from .sprache import tr

log = logging.getLogger(KENNUNG)
SICHERUNG = os.path.join(ORDNER, "sicherung")
FUNKTION_NR = {"scroll_links": 1, "scroll_rechts": 2, "dpi_hoch": 3, "dpi_runter": 4, "dpi_runde": 5, "dpi_shift": 7, "akku": 12}
assert all(GERAETEFUNKTION[nr] == typ for typ, nr in FUNKTION_NR.items())


def pruefsumme(daten):
    c = 0xFFFF
    for byte in daten:
        c ^= byte << 8
        for _ in range(8):
            c = (c << 1 ^ 0x1021 if c & 0x8000 else c << 1) & 0xFFFF
    return c.to_bytes(2, "big")


def gueltig(roh):
    return pruefsumme(roh[:-2]) == roh[-2:]


def aktion_zu_speicher(aktion):
    """Vier Bytes für den Gerätespeicher oder None, wenn das nur die App kann."""
    from evdev import ecodes as e
    typ = aktion["typ"]
    if typ == "aus":
        return b"\x80\x00\xff\xff"
    if typ in FUNKTION_NR:
        return bytes((0x90, FUNKTION_NR[typ], 0xFF, 0))
    if typ == "medien":
        nr = next((n for n, t in MEDIEN.items() if t == aktion.get("taste")), None)
        return bytes((0x80, 3, nr >> 8, nr & 0xFF)) if nr else None
    if typ == "taste":
        tasten = aktion.get("tasten", [])
        mods = sum(1 << MODIFIER.index(t) for t in tasten if t in MODIFIER)
        rest = [t for t in tasten if t not in MODIFIER]
        if len(rest) > 1 or not tasten:
            return None  # Der Speicher kennt nur eine Taste mit Umschalttasten.
        if not rest:
            return bytes((0x80, 2, mods, 0))
        code = e.ecodes.get(rest[0])
        nr = HID_ZU_EVDEV.find(bytes((code,))) if code and code < 256 else -1
        return bytes((0x80, 2, mods, nr)) if nr > 0 else None
    return None


def licht_zu_speicher(z):
    if z["effekt"] not in EFFEKT_NR:
        return None  # Einzelne Tasten und eigene Effekte passen nicht ins Profil.
    werte = bytearray(effekt_bytes(z))
    if z["effekt"] == "statisch":
        werte[3] = 0
    return bytes((EFFEKT_NR[z["effekt"]],)) + bytes(werte)


def profil_bauen(alt, art, werte, zustand):
    """Neues Profil aus dem alten und den Einstellungen der App. Dazu, was geht und was nicht."""
    neu, drin, nicht = bytearray(alt), [], []
    hz = werte.get("hz")
    if hz in RATE_ALT.values():
        neu[0] = next(ms for ms, h in RATE_ALT.items() if h == hz)
        drin.append(tr("Abtastrate {} Hz").format(hz))
    if art == "maus":
        stufen = sorted(werte.get("stufen") or zustand.get("speicherstufen") or [])[:5]
        shift, dpi = werte.get("shift_dpi", zustand.get("shift_dpi")), werte.get("dpi")
        if stufen and ("stufen" in werte or "dpi" in werte or "shift_dpi" in werte):
            for i in range(5):
                neu[3 + 2 * i:5 + 2 * i] = struct.pack("<H", stufen[i] if i < len(stufen) else 0)
            naechste = lambda ziel: min(range(len(stufen)), key=lambda i: abs(stufen[i] - ziel))
            if dpi:
                neu[1] = naechste(dpi)
            if shift:
                neu[2] = naechste(shift)
            drin.append(tr("DPI-Stufen ") + ", ".join(map(str, stufen)) + tr(", Start mit {}").format(stufen[neu[1]] if neu[1] < len(stufen) else stufen[0]))
            for wert, text in ((dpi, "DPI"), (shift, tr("DPI-Shift"))):
                if wert and wert not in stufen:
                    nicht.append(tr("{} {} ist keine deiner Stufen, im Gerät gilt {}").format(text, wert, stufen[naechste(wert)]))
        belegung = {int(n): a for n, a in werte.get("knoepfe", {}).items() if a["typ"] != "standard"}
    else:
        bank = werte.get("bank", "M1")
        belegung = {int(n[1:]): a for n, a in werte.get("gtasten", {}).get(bank, {}).items() if a["typ"] != "standard"}
    from .aktionen import beschreiben
    gespeichert = 0
    for nr, aktion in sorted(belegung.items()):
        roh = aktion_zu_speicher(aktion)
        name = f"G{nr}" if art == "tastatur" else tr("Maustaste {}").format(nr)
        if roh is None:
            nicht.append(f"{name}: {beschreiben(aktion)}")
        elif 1 <= nr <= 16 and (art != "maus" or nr > 2):
            neu[32 + 4 * (nr - 1):36 + 4 * (nr - 1)] = roh
            gespeichert += 1
    if gespeichert:
        drin.append(tr("1 Tastenbelegung") if gespeichert == 1 else tr("{} Tastenbelegungen").format(gespeichert))
    licht = werte.get("licht", {})
    if licht.get("quelle") == "app":
        # Zwei Zonen, danach dieselben noch einmal für einen Zustand, den das Gerät selbst wählt.
        namen, leuchtet = ("primaer", "logo") if art == "maus" else ("logo", "primaer"), 0
        for i, zone in enumerate(namen):
            z = licht.get("zonen", {}).get(zone)
            roh = licht_zu_speicher(z) if z else None
            if roh:
                for platz in (i, i + 2):
                    if neu[208 + 11 * platz] != 0xFF:
                        neu[208 + 11 * platz:219 + 11 * platz] = roh
                leuchtet += 1
            elif z:
                nicht.append(tr("Eigener Effekt") if z["effekt"] == "eigen" else tr("Licht einzelner Tasten"))
        if leuchtet:
            drin.append(tr("Licht"))
    # Bytes 28 bis 31: Sekunden bis Stromsparen und bis zum Abschalten. 0xFFFF heißt, das Gerät nimmt seine eigene Zeit.
    minuten = werte.get("schlafzeit")
    if minuten is not None and art in ("maus", "tastatur"):
        ruhe = struct.unpack("<H", neu[28:30])[0]
        if minuten:
            ruhe = min(60 if ruhe == 0xFFFF else ruhe, minuten * 30)
        neu[28:32] = struct.pack("<HH", ruhe, schlaf_sekunden(minuten))
        drin.append(tr("Ausschalten nach {} min").format(minuten) if minuten else tr("Nie ausschalten"))
    neu[-2:] = pruefsumme(bytes(neu[:-2]))
    return bytes(neu), drin, nicht


class Speicher:
    """Zugriff auf die Profile eines Geräts. Nur im Arbeitsthread benutzen."""

    def __init__(self, geraet):
        self.g = geraet
        info = geraet.hid.ruf(F_PROFILE, 0)
        if info[0] != 1 or info[1] > 4:
            raise HidppFehler(9, tr("Diesen Speicher kennt die App nicht"))
        self.sektoren, self.groesse = info[6], struct.unpack(">H", info[7:9])[0]

    def lesen(self, sektor):
        n, b = self.groesse, b""
        while len(b) + 16 <= n:
            b += self.g.hid.ruf(F_PROFILE, 5, struct.pack(">HH", sektor, len(b)))
        if len(b) < n:  # Der letzte Block darf nicht über das Ende hinausragen.
            letzter = self.g.hid.ruf(F_PROFILE, 5, struct.pack(">HH", sektor, n - 16))
            b += letzter[16 - (n - len(b)):]
        return b

    def profile(self):
        """Nummern der Profile, die das Gerät benutzt."""
        kopf = self.lesen(0)
        eintraege = [struct.unpack(">HB", kopf[i:i + 3]) for i in range(0, 64, 4)]
        ende = next((i for i, (s, _a) in enumerate(eintraege) if s == 0xFFFF), len(eintraege))
        return [s for s, an in eintraege[:ende] if an and 0 < s < self.sektoren]

    def _schreiben(self, sektor, daten):
        ruf = self.g.hid.ruf
        ruf(F_PROFILE, 6, struct.pack(">HHH", sektor, 0, len(daten)), frist=3)
        for i in range(0, len(daten), 16):
            ruf(F_PROFILE, 7, daten[i:i + 16], frist=3)
        ruf(F_PROFILE, 8, frist=5)

    def schreiben(self, sektor, neu):
        """Sichert, schreibt, liest zurück. Stimmt etwas nicht, kommt das alte Profil wieder hinein."""
        if not 0 < sektor < self.sektoren or len(neu) != self.groesse or not gueltig(neu):
            raise HidppFehler(2, tr("Das Profil ist ungültig und wurde nicht geschrieben"))
        alt = self.lesen(sektor)
        if alt == neu:
            return None
        pfad = sichern(self.g.schluessel, sektor, alt)
        try:
            self._schreiben(sektor, neu)
            if self.lesen(sektor) == neu:
                return pfad
        except HidppFehler as f:  # Auch wenn das Gerät selbst einen Fehler meldet, kann schon ein Teil geschrieben sein.
            log.warning("Profil %s schreiben: %s", sektor, f)
        time.sleep(0.3)
        try:
            self._schreiben(sektor, alt)
        except HidppFehler as f:
            log.warning("Profil %s zurückschreiben: %s", sektor, f)
        if self._steht(sektor, alt):
            raise HidppFehler(4, tr("Schreiben fehlgeschlagen, das alte Profil ist wiederhergestellt"))
        raise HidppFehler(4, tr("Schreiben fehlgeschlagen, das alte Profil steht vielleicht nicht mehr im Gerät. Hol es unter „Frühere Profile“ zurück."))

    def _steht(self, sektor, daten):
        try:
            return self.lesen(sektor) == daten
        except HidppFehler:
            return False


def sichern(schluessel, sektor, daten):
    ordner = os.path.join(SICHERUNG, schluessel)
    os.makedirs(ordner, exist_ok=True)
    name = f"profil{sektor}-{time.strftime('%Y-%m-%d_%H-%M-%S')}"
    for nr in range(100):  # Zwei Sicherungen in derselben Sekunde dürfen sich nicht überschreiben.
        pfad = os.path.join(ordner, f"{name}{f'-{nr}' if nr else ''}.bin")
        try:
            with open(pfad, "xb") as f:
                f.write(daten)
            return pfad
        except FileExistsError:
            continue
    raise OSError(tr("Die Sicherung ließ sich nicht anlegen"))


def sicherungen(schluessel):
    """Neueste zuerst, als (Pfad, Profilnummer, lesbares Datum)."""
    treffer = []
    for pfad in sorted(glob.glob(os.path.join(SICHERUNG, schluessel, "profil*-*.bin")), key=os.path.getmtime, reverse=True):
        nummer, _, datum = os.path.basename(pfad)[6:-4].partition("-")
        tag, _, uhr = datum.partition("_")
        if nummer.isdigit():
            treffer.append((pfad, int(nummer), ".".join(reversed(tag.split("-"))) + " " + uhr.replace("-", ":")[:5]))
    return treffer
