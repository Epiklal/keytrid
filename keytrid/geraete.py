"""Was Maus, Tastatur und Headset können, übersetzt in einfache Aufrufe."""
import struct
import time

from .hidpp import (
    F_ABTASTRATE, F_ABTASTRATE_NEU, F_ADC, F_AKKU_EINHEIT, F_AKKU_SPANNUNG, F_AKKU_STAND, F_DPI, F_DPI_NEU, F_EQUALIZER,
    F_FN, F_FN_ALT, F_FN_HOST, F_FUNK_STATUS, F_GTASTEN, F_HELLIGKEIT, F_KNOPF_SPION, F_LED, F_MR, F_MTASTEN, F_NEBENTON,
    F_PROFILE, F_RGB, F_SMARTSHIFT, F_TASTEN_SPERREN, F_TASTENLICHT, F_TASTENLICHT_ALT, LANG, SEHR_LANG, HidppFehler, NichtErreichbar,
)

from . import raumklang
from .tastenlicht import pakete, pakete_alt
from .tastenplan import HID_ZU_EVDEV, LOGO, TASTEN
from .sprache import tr

# Effekt-Nummern, die Logitech für alle Geräte gleich vergibt.
EFFEKT_NR = {"aus": 0x00, "statisch": 0x01, "farbwechsel": 0x03, "welle": 0x04, "atmen": 0x0A, "druckwelle": 0x0B}
EFFEKT_NAME = {
    "aus": tr("Aus"), "statisch": tr("Feste Farbe"), "atmen": tr("Atmen"), "farbwechsel": tr("Farbwechsel"),
    "welle": tr("Welle"), "druckwelle": tr("Tastendruck"), "tasten": tr("Einzelne Tasten"),
}
NR_EFFEKT = {v: k for k, v in EFFEKT_NR.items()}
STANDARD_LICHT = {"effekt": "statisch", "farbe": "#ff2a20", "tempo": 50, "helligkeit": 100, "richtung": 1}

SPANNUNG = ((4186, 100), (4067, 90), (3989, 80), (3922, 70), (3859, 60), (3811, 50), (3778, 40), (3751, 30),
            (3717, 20), (3671, 10), (3646, 5), (3579, 2), (3500, 0))


def prozent(millivolt):
    if millivolt >= SPANNUNG[0][0]:
        return 100
    for (v1, p1), (v0, p0) in zip(SPANNUNG, SPANNUNG[1:]):
        if millivolt >= v0:
            return round(p0 + (p1 - p0) * (millivolt - v0) / (v1 - v0))
    return 0


def farbe_bytes(farbe, helligkeit=100):
    zahl = int(farbe.lstrip("#"), 16)
    return bytes(round(((zahl >> s) & 0xFF) * helligkeit / 100) for s in (16, 8, 0))


def periode(tempo):
    """Tempo 0 bis 100 in Millisekunden pro Durchlauf, 20 s bis 1 s."""
    return int(20000 * 0.05 ** (max(0, min(100, tempo)) / 100))


def tempo_aus_periode(ms):
    import math
    return 50 if ms <= 0 else max(0, min(100, round(100 * math.log(ms / 20000) / math.log(0.05))))


def effekt_bytes(z):
    """Die zehn Parameterbytes eines Effekts."""
    b = bytearray(10)
    effekt, hell, ms = z["effekt"], z.get("helligkeit", 100), periode(z.get("tempo", 50))
    if effekt == "statisch":
        b[0:3] = farbe_bytes(z["farbe"], hell)
        b[3] = 2
    elif effekt == "atmen":
        b[0:3] = farbe_bytes(z["farbe"])
        b[3:5] = struct.pack(">H", ms)
        b[6] = max(1, hell)
    elif effekt == "farbwechsel":
        b[5:7] = struct.pack(">H", ms)
        b[7] = max(1, hell)
    elif effekt == "welle":
        b[6], b[7], b[8], b[9] = ms & 0xFF, z.get("richtung", 1), max(1, hell), ms >> 8
    elif effekt == "druckwelle":
        b[0:3] = farbe_bytes(z["farbe"], hell)
        b[4:6] = struct.pack(">H", max(10, ms // 60))
    return bytes(b)


def licht_aus_speicher(roh):
    """Ein 11-Byte-Lichteintrag aus dem Onboard-Profil, für die Vorschau."""
    effekt = NR_EFFEKT.get(roh[0])
    if effekt is None:
        return None
    p, z = roh[1:], dict(STANDARD_LICHT, effekt=effekt)
    if effekt in ("statisch", "atmen", "druckwelle"):
        z["farbe"] = "#" + p[0:3].hex()
    ms = {"atmen": struct.unpack(">H", p[3:5])[0], "farbwechsel": struct.unpack(">H", p[5:7])[0],
          "welle": p[9] << 8 | p[6]}.get(effekt, 0)
    z["tempo"] = tempo_aus_periode(ms)
    if effekt == "welle":
        z["richtung"] = p[7]
    return z

# Abtastraten: früher Millisekunden je Bericht, bei neueren Mäusen ein Index
RATE_ALT = {1: 1000, 2: 500, 3: 333, 4: 250, 5: 200, 6: 167, 7: 143, 8: 125}
# Sekunden bis zum Abschalten. Mehr als 0xFFFE geht nicht, 0xFFFF heißt „Vorgabe des Geräts“.
# Gut 18 Stunden gelten in der App als „Nie“.
SCHLAF_NIE = 0xFFFE


def schlaf_minuten(sekunden):
    """Minuten für die Auswahl, 0 für „Nie“, None, wenn das Gerät seine eigene Zeit nimmt."""
    if sekunden == 0xFFFF:
        return None
    return 0 if sekunden >= SCHLAF_NIE else max(1, sekunden // 60)


def schlaf_sekunden(minuten):
    return SCHLAF_NIE if minuten == 0 else minuten * 60
RATE_NEU = (125, 250, 500, 1000, 2000, 4000, 8000)
ZONENORT = {1: ("primaer", tr("Hauptlicht")), 2: ("logo", "Logo"), 3: ("links", tr("Links")), 4: ("rechts", tr("Rechts")), 5: ("rundum", tr("Rundum"))}


class Geraet:
    """Alles, was mehrere Gerätearten gemeinsam haben. Was davon geht, steht nach dem Verbinden in `kann`."""
    art = "sonstiges"
    HAUPTZONE = tr("Hauptlicht")

    def __init__(self, hid, name, schluessel):
        self.hid, self.name, self.schluessel = hid, name, schluessel
        self.kurz = kurzname(name)
        self.zonen = {}  # Zone -> (Zonenindex, {Effektnummer: Effektindex})
        self.kann = set()
        self.zustand = {}
        self.software = False      # Steuert die App die Tasten nach eigener Belegung?
        self.rate_wunsch = None
        self.bei_software = None   # Wird aufgerufen, bevor die App Tasten senden muss

    def erreichbar(self):
        self.hid.ping()
        return True

    def einrichten(self):
        """Einmal nach dem Verbinden: Fähigkeiten und aktuelle Werte lesen."""
        # Ereignisse nennen nur den Index, deshalb alle Quellen vorab nachschlagen.
        for f in (F_FUNK_STATUS, F_ADC, F_GTASTEN, F_MTASTEN, F_MR, F_HELLIGKEIT, F_PROFILE, F_KNOPF_SPION, F_AKKU_EINHEIT):
            self.hid.kann(f)
        self.zonen, self.kann = {}, set()
        self._zonen_lesen()
        self._speicher_pruefen()
        if self.zonen:
            self.kann.add("licht")
        if self.akku_art():
            self.kann.add("akku")
        if self.hid.kann(F_PROFILE):
            self.kann.add("software")
        if self.speicher_lesbar and self.art in ("maus", "tastatur"):
            self.kann.add("speicher")
        self.zustand["raten"] = self.raten()
        if self.zustand["raten"]:
            self.kann.add("rate")
        if self.hid.kann(F_GTASTEN):
            self.zustand["gtasten"] = self.hid.ruf(F_GTASTEN, 0)[0]
            if self.zustand["gtasten"]:
                self.kann.add("gtasten")
        if self.hid.kann(F_MTASTEN):
            self.kann.add("baenke")
        self.zustand["effekte"] = {
            z: [NR_EFFEKT[n] for n in effekte if n in NR_EFFEKT] for z, (_i, effekte) in self.zonen.items()
        }
        self.zustand["optionen"] = self.optionen()
        if self.zustand["optionen"]:
            self.kann.add("optionen")
        self.lesen()

    def steckbrief(self):
        """Was sich die App merkt, damit sie die Seite auch zeigen kann, wenn das Gerät aus ist."""
        return {"art": self.art, "name": self.name, "kurz": self.kurz, "kann": sorted(self.kann),
                **{k: self.zustand[k] for k in ("effekte", "zonennamen", "raten", "gtasten", "knoepfe", "plan", "eq_freq")
                   if self.zustand.get(k)}}

    def lesen(self):
        self.zustand["akku"] = self.akku()
        self.zustand["software"] = self.software_modus()
        if "rate" in self.kann:
            self.zustand["rate"] = self.rate()
        for o in self.zustand.get("optionen", ()):
            o["wert"] = self.option(o["id"])

    def schlafzeit(self, minuten):
        """Ohne Einstellung zur Laufzeit gilt die Zeit erst, wenn sie im Profil steht."""

    # Akku ------------------------------------------------------------------------

    def akku_art(self):
        return next((f for f in (F_AKKU_EINHEIT, F_AKKU_SPANNUNG, F_AKKU_STAND, F_ADC) if self.hid.kann(f)), None)

    def akku(self):
        """None bei Geräten ohne Akku. Prüft nebenbei, ob das Gerät noch da ist."""
        f = self.akku_art()
        if f is None:
            self.hid.ping()
            return None
        if f == F_AKKU_SPANNUNG:
            v, flags = struct.unpack(">HB", self.hid.ruf(f, 0)[:3])
            am_strom = bool(flags & 0x80)
            voll = am_strom and flags & 0x03 == 1
            return {"prozent": 100 if voll else prozent(v), "laedt": am_strom and not voll, "voll": voll}
        if f == F_AKKU_EINHEIT:
            stand, stufe, zustand = self.hid.ruf(f, 1)[:3]
            # Manche Geräte nennen keine Prozente, nur eine grobe Stufe.
            stand = stand or next((p for bit, p in ((8, 90), (4, 50), (2, 20), (1, 5)) if stufe & bit), 0)
            return {"prozent": stand, "laedt": zustand in (1, 2), "voll": zustand == 3}
        if f == F_AKKU_STAND:
            stand, _naechster, zustand = self.hid.ruf(f, 0)[:3]
            return {"prozent": 100 if zustand == 3 else stand, "laedt": zustand in (1, 2, 4), "voll": zustand == 3}
        try:
            v, flags = struct.unpack(">HB", self.hid.ruf(F_ADC, 0)[:3])
        except HidppFehler as fehler:
            raise NichtErreichbar(tr("Gerät ist aus")) from fehler
        if not flags & 0x01:
            raise NichtErreichbar(tr("Gerät ist aus"))
        return {"prozent": prozent(v), "laedt": bool(flags & 0x02), "voll": False}

    # Licht -----------------------------------------------------------------

    def _zonen_lesen(self):
        self.zustand["zonennamen"] = {}
        neu, feature = self.hid.kann(F_RGB), F_RGB if self.hid.kann(F_RGB) else F_LED
        if not neu and not self.hid.kann(F_LED):
            return
        anzahl = self.hid.ruf(F_RGB, 0, 0xFF, 0xFF, 0)[2] if neu else self.hid.ruf(F_LED, 0)[0]
        for z in range(anzahl):
            info = self.hid.ruf(feature, 0, z, 0xFF, 0) if neu else self.hid.ruf(feature, 1, z)
            ort, zahl = struct.unpack(">HB", info[2:5] if neu else info[1:4])
            effekte = {}
            for e in range(zahl):
                roh = self.hid.ruf(feature, 0, z, e, 0) if neu else self.hid.ruf(feature, 2, z, e)
                effekte.setdefault(struct.unpack(">H", roh[2:4])[0], e)
            name, text = ZONENORT.get(ort, (f"zone{z}", tr("Zone {}").format(z + 1)))
            if name in self.zonen:
                name, text = f"zone{z}", tr("Zone {}").format(z + 1)
            self.zonen[name] = (z, effekte)
            self.zustand["zonennamen"][name] = self.HAUPTZONE if name == "primaer" else text
        if self.zonen and "primaer" not in self.zonen:
            # Die Oberfläche braucht eine Hauptzone, die erste übernimmt das.
            alt = next(iter(self.zonen))
            self.zonen = {"primaer" if n == alt else n: w for n, w in self.zonen.items()}
            namen = self.zustand["zonennamen"]
            self.zustand["zonennamen"] = {"primaer" if n == alt else n: t for n, t in namen.items()}

    # Stufe 3 heißt: Effekte und Stromsparen macht die App. Mit weniger nimmt die
    # Tastatur Befehle zwar an, zeigt aber weiter das Licht aus ihrem Speicher.
    # Das zweite Byte sagt, worauf das Gerät achten soll: 4 auf Ruhe, 2 auf Aufwachen.
    RGB_WACH, RGB_RUHE, RGB_FREI = (1, 3, 4), (1, 3, 2), (1, 0, 0)

    def licht_uebernehmen(self, an):
        if self.hid.kann(F_RGB):
            self.hid.ruf(F_RGB, 5, *(self.RGB_WACH if an else self.RGB_FREI))
        elif self.hid.kann(F_LED):
            self.hid.ruf(F_LED, 8, 1 if an else 0)

    def licht_uebernommen(self):
        if self.hid.kann(F_RGB):
            return self.hid.ruf(F_RGB, 5, 0)[1] == 3
        if self.hid.kann(F_LED):
            return self.hid.ruf(F_LED, 7)[0] != 0
        return False

    def zone_setzen(self, zone, z):
        if zone not in self.zonen:
            return
        index, effekte = self.zonen[zone]
        nr = EFFEKT_NR.get(z["effekt"], 1)
        if nr not in effekte:
            z, nr = {**STANDARD_LICHT, **z} | {"effekt": "statisch"}, 1
        if nr not in effekte:
            return
        daten = effekt_bytes(z)
        if self.hid.kann(F_RGB):
            self.hid.ruf(F_RGB, 1, index, effekte[nr], daten, 1)
        else:
            self.hid.ruf(F_LED, 3, index, effekte[nr], daten, 0)

    def licht_setzen(self, licht):
        """Schaltet auch in den Software-Modus, wenn das Gerät sein Licht sonst nicht hergibt."""
        app = licht.get("quelle", "geraet") == "app"
        if app and self.hid.kann(F_RGB) and not (self.zustand.get("software") and self.software_modus()):
            self.modus_wechseln(True)
        if not app:
            if self.zonen:
                self.licht_uebernehmen(False)
            if self.hid.kann(F_RGB) and not self.software:
                self.modus_wechseln(False)
            return
        if not self.licht_uebernommen():
            self.licht_uebernehmen(True)
        for zone, z in licht.get("zonen", {}).items():
            self.zone_setzen(zone, z)

    # Onboard-Speicher --------------------------------------------------------

    def _speicher_pruefen(self):
        """Bis Profilformat 4 ist der Aufbau bekannt, neuere Mäuse legen ihn anders ab."""
        self.speicher_lesbar = False
        if self.hid.kann(F_PROFILE):
            speicher, form = self.hid.ruf(F_PROFILE, 0)[:2]
            self.speicher_lesbar = speicher == 1 and form <= 4

    def software_modus(self, an=None):
        if not self.hid.kann(F_PROFILE):
            return bool(self.zustand.get("software")) if an is None else an
        if an is None:
            return self.hid.ruf(F_PROFILE, 2)[0] == 2
        self.hid.ruf(F_PROFILE, 1, 2 if an else 1)
        return an

    _profil = 0

    def onboard_profil(self):
        """Das aktive Profil. Im Software-Modus meldet das Gerät 0, dann gilt das letzte echte."""
        jetzt = struct.unpack(">H", self.hid.ruf(F_PROFILE, 4)[:2])[0]
        if jetzt:
            self._profil = jetzt
        elif not self._profil:
            kopf = self.speicher_lesen(0, 0, 32)
            eintraege = [struct.unpack(">HB", kopf[i:i + 3]) for i in range(0, 32, 4)]
            self._profil = next((s for s, an in eintraege if an == 1 and 0 < s < 0xFF), 1)
        return self._profil

    def speicher_lesen(self, sektor, ab, laenge):
        daten = b""
        while len(daten) < laenge:
            daten += self.hid.ruf(F_PROFILE, 5, struct.pack(">HH", sektor, ab + len(daten)))
        return daten[:laenge]

    def _speicher_licht(self, sektor, reihenfolge):
        roh = self.speicher_lesen(sektor, 208, 22)
        self.zustand["speicherlicht"] = {
            zone: licht for zone, licht in zip(reihenfolge, (licht_aus_speicher(roh[:11]), licht_aus_speicher(roh[11:])))
            if licht
        }

    def braucht_software(self, werte):
        return bool(werte.get("software")) or (self.hid.kann(F_RGB) and werte.get("licht", {}).get("quelle") == "app")

    def _umleiten(self, an):
        """Tasten zur App umleiten oder dem Gerät zurückgeben."""
        if "gtasten" in self.kann:
            self.hid.ruf(F_GTASTEN, 2, 1 if an else 0)

    def modus_wechseln(self, an):
        """Software-Modus. Tasten kommen dann als Ereignis, die App führt sie selbst aus."""
        if an and self.bei_software:
            self.bei_software()
        if self.hid.kann(F_PROFILE) and an != self.software_modus():
            self.software_modus(an)
        self._umleiten(an)
        self.zustand["software"] = an
        if an:
            self.rate_anpassen()

    # Abtastrate in Hertz --------------------------------------------------------

    def raten(self):
        if self.hid.kann(F_ABTASTRATE_NEU):
            flags = struct.unpack(">H", self.hid.ruf(F_ABTASTRATE_NEU, 1)[:2])[0]
            return [hz for i, hz in enumerate(RATE_NEU) if flags >> i & 1]
        if self.hid.kann(F_ABTASTRATE):
            flags = self.hid.ruf(F_ABTASTRATE, 0)[0]
            return sorted(RATE_ALT[ms] for ms in range(1, 9) if flags >> (ms - 1) & 1)
        return []

    def rate(self, hz=None):
        if self.hid.kann(F_ABTASTRATE_NEU):
            if hz is not None:
                self.hid.ruf(F_ABTASTRATE_NEU, 3, RATE_NEU.index(hz))
            return RATE_NEU[min(6, self.hid.ruf(F_ABTASTRATE_NEU, 2)[0])]
        if hz is not None:
            self.hid.ruf(F_ABTASTRATE, 2, next(ms for ms, h in RATE_ALT.items() if h == hz))
        return RATE_ALT.get(self.hid.ruf(F_ABTASTRATE, 1)[0], 1000)

    def rate_anpassen(self):
        hz = self.rate_wunsch or self.zustand.get("speicherrate")
        if "rate" in self.kann:
            if hz in self.zustand["raten"] and hz != self.rate():
                self.rate(hz)
            self.zustand["rate"] = self.rate()

    # Kleine Schalter, die vor allem Büro-Geräte haben ---------------------------------

    def optionen(self):
        o = []
        if self.hid.kann(F_SMARTSHIFT):
            o.append({"id": "smartshift", "name": tr("Mausrad läuft frei ab diesem Schwung"), "typ": "regler", "lo": 1, "hi": 50})
        if any(self.hid.kann(f) for f in (F_FN, F_FN_ALT, F_FN_HOST)):
            o.append({"id": "fn", "name": tr("F-Tasten ohne Fn benutzen"), "typ": "schalter"})
        return o

    def option(self, name, wert=None):
        if name == "smartshift":
            if wert is not None:
                self.hid.ruf(F_SMARTSHIFT, 1, 0, 255 if wert >= 50 else max(1, wert))
            modus, schwelle = self.hid.ruf(F_SMARTSHIFT, 0)[:2]
            return 1 if modus == 1 else min(50, schwelle)
        f = next(f for f in (F_FN, F_FN_ALT, F_FN_HOST) if self.hid.kann(f))
        ziel = (0xFF,) if f == F_FN_HOST else ()  # 0xFF meint den Rechner, mit dem das Gerät gerade spricht
        if wert is not None:
            self.hid.ruf(f, 1, *ziel, 1 if wert else 0)
        return bool(self.hid.ruf(f, 0, *ziel)[len(ziel)] & 1)

    # Einstellungen ---------------------------------------------------------------

    def anwenden(self, werte):
        """Setzt alles, was in `werte` steht. Fehlende Einträge bleiben unberührt."""
        self.software, self.rate_wunsch = bool(werte.get("software")), werte.get("hz")
        if self.hid.kann(F_PROFILE) or "gtasten" in self.kann:
            self.modus_wechseln(self.braucht_software(werte))
        elif self.rate_wunsch:
            self.rate_anpassen()
        if "licht" in werte and self.zonen:
            self.licht_setzen(werte["licht"])
        for name, wert in werte.get("optionen", {}).items():
            if any(o["id"] == name for o in self.zustand.get("optionen", ())):
                self.option(name, wert)

    def stimmt_noch(self, werte):
        """Falsch, wenn das Gerät (oder Solaar) die Einstellungen verworfen hat."""
        if werte.get("licht", {}).get("quelle") == "app" and self.zonen and not self.licht_uebernommen():
            return False
        return bool(self.zustand.get("software")) == self.software_modus()

    def loslassen(self, werte):
        if werte.get("licht", {}).get("quelle") == "app" and self.zonen:
            self.licht_uebernehmen(False)
        if self.zustand.get("software"):
            self.modus_wechseln(False)


FUELLWOERTER = {"WIRELESS", "GAMING", "MOUSE", "KEYBOARD", "HEADSET", "RGB", "MECHANICAL", "LIGHTSYNC", "MULTI-DEVICE", "BLUETOOTH",
                "OPTICAL", "LOGITECH", "LOGI", "SPEAKER", "SPEAKERS", "ADVANCED", "TACTILE", "LINEAR", "CLICKY"}


def kurzname(name):
    worte = [w for w in name.split() if w.upper() not in FUELLWOERTER]
    worte = [w.capitalize() if w.upper() in ("LIGHTSPEED", "HERO") else w for w in worte]
    return " ".join(worte)[:26] or name


MODIFIER = ("KEY_LEFTCTRL", "KEY_LEFTSHIFT", "KEY_LEFTALT", "KEY_LEFTMETA", "KEY_RIGHTCTRL", "KEY_RIGHTSHIFT",
            "KEY_RIGHTALT", "KEY_RIGHTMETA")
MEDIEN = {0xCD: "KEY_PLAYPAUSE", 0xB5: "KEY_NEXTSONG", 0xB6: "KEY_PREVIOUSSONG", 0xE2: "KEY_MUTE", 0xE9: "KEY_VOLUMEUP",
          0xEA: "KEY_VOLUMEDOWN"}
GERAETEFUNKTION = {1: "scroll_links", 2: "scroll_rechts", 3: "dpi_hoch", 4: "dpi_runter", 5: "dpi_runde", 7: "dpi_shift",
                   8: "profil", 10: "profil", 12: "akku"}


def aktion_aus_speicher(roh):
    """Vier Bytes Tastenbelegung aus dem Onboard-Profil als Aktion der App. None heißt: normale Maustaste."""
    from .aktionen import code_name
    if roh[0] == 0x80 and roh[1] == 1:
        return None
    if roh[0] == 0x80 and roh[1] == 2 and roh[3] < len(HID_ZU_EVDEV):
        tasten = [m for i, m in enumerate(MODIFIER) if roh[2] >> i & 1]
        name = code_name(HID_ZU_EVDEV[roh[3]]) if HID_ZU_EVDEV[roh[3]] else None
        if tasten or name:
            return {"typ": "taste", "tasten": tasten + ([name] if name else [])}
    elif roh[0] == 0x80 and roh[1] == 3 and (roh[2] << 8 | roh[3]) in MEDIEN:
        return {"typ": "medien", "taste": MEDIEN[roh[2] << 8 | roh[3]]}
    elif roh[0] == 0x90 and roh[1] in GERAETEFUNKTION:
        return {"typ": GERAETEFUNKTION[roh[1]]}
    return {"typ": "aus"}


class Maus(Geraet):
    art = "maus"
    HAUPTZONE = tr("DPI-Anzeige")
    FEST = (1, 2)  # Links und rechts bleiben immer, wie sie sind.

    def einrichten(self):
        self.zustand["vorgabe"], self.zustand["knoepfe"] = {}, 0
        super_kann = set()
        if self.hid.kann(F_DPI_NEU) or self.hid.kann(F_DPI):
            self._dpi_liste()
            super_kann.add("dpi")
        if self.hid.kann(F_KNOPF_SPION) and self.hid.kann(F_PROFILE):
            self.zustand["knoepfe"] = min(16, self.hid.ruf(F_KNOPF_SPION, 0)[0])
            super_kann.add("knoepfe")
        super().einrichten()
        self.kann |= super_kann
        if self.speicher_lesbar:
            self.kann.add("schlafzeit")  # Nur über das Profil im Speicher, eine Einstellung zur Laufzeit hat die Maus nicht.
        self.lesen()

    def lesen(self):
        super().lesen()
        if "dpi" in self.kann:
            self.zustand["dpi"] = self.dpi()
        if self.speicher_lesbar:
            sektor = self.onboard_profil()
            kopf = self.speicher_lesen(sektor, 0, 13)
            stufen = struct.unpack("<5H", kopf[3:13])
            self.zustand["speicherrate"] = RATE_ALT.get(kopf[0], 1000)
            self.zustand["speicherstufen"] = [d for d in stufen if 0 < d < 0xFFFF]
            self.zustand["shift_dpi"] = stufen[kopf[2]] if kopf[2] < 5 and 0 < stufen[kopf[2]] < 0xFFFF else 400
            roh = self.speicher_lesen(sektor, 32, 4 * self.zustand["knoepfe"])
            belegung = {n + 1: aktion_aus_speicher(roh[n * 4:n * 4 + 4]) for n in range(len(roh) // 4)}
            self.zustand["vorgabe"] = {n: a for n, a in belegung.items() if a}
            self._speicher_licht(sektor, ("primaer", "logo"))
            self.zustand["schlafzeit"] = schlaf_minuten(struct.unpack("<H", self.speicher_lesen(sektor, 30, 2))[0])

    # Empfindlichkeit

    def _dpi_liste(self):
        """Mögliche Werte: einzelne Zahlen oder Bereiche mit Schrittweite."""
        neu = self.hid.kann(F_DPI_NEU)
        roh = b""
        for seite in range(16):
            roh += self.hid.ruf(F_DPI_NEU, 2, 0, 0, seite)[3:] if neu else self.hid.ruf(F_DPI, 1, 0, 0, seite)[1:]
            if roh[-2:] == b"\0\0":
                break
        zahlen = [z for z in struct.unpack(f">{len(roh) // 2}H", roh[:len(roh) // 2 * 2])]
        werte, i = [], 0
        while i < len(zahlen) and zahlen[i]:
            if zahlen[i] >> 13 == 7 and werte and i + 1 < len(zahlen):
                werte += range(werte[-1] + (zahlen[i] & 0x1FFF), zahlen[i + 1] + 1, max(1, zahlen[i] & 0x1FFF))
                i += 1
            else:
                werte.append(zahlen[i])
            i += 1
        self._dpi_werte = sorted(set(werte)) or [400, 800, 1600]
        schritte = [b - a for a, b in zip(self._dpi_werte, self._dpi_werte[1:])]
        self.zustand["dpi_bereich"] = [self._dpi_werte[0], self._dpi_werte[-1], max(50, min(schritte, default=50))]

    def dpi(self, wert=None):
        neu = self.hid.kann(F_DPI_NEU)
        if wert is None:
            roh = self.hid.ruf(F_DPI_NEU, 5, 0) if neu else self.hid.ruf(F_DPI, 2, 0)
            return struct.unpack(">H", roh[1:3])[0] or struct.unpack(">H", roh[3:5])[0]
        wert = min(self._dpi_werte, key=lambda w: abs(w - wert))
        if neu:
            hoehe = self.hid.ruf(F_DPI_NEU, 5, 0)[9]  # Abhebehöhe unverändert zurückschreiben
            self.hid.ruf(F_DPI_NEU, 6, 0, struct.pack(">HH", wert, wert), hoehe)
        else:
            self.hid.ruf(F_DPI, 3, 0, struct.pack(">H", wert))
        self.zustand["dpi"] = wert
        return wert

    # Knöpfe

    def knopf_aktion(self, werte, nummer):
        a = werte.get("knoepfe", {}).get(str(nummer)) if werte.get("software") else None
        if a and a["typ"] != "standard":
            return a
        return self.zustand["vorgabe"].get(nummer)

    def _umleiten(self, an):
        super()._umleiten(an)
        if "knoepfe" in self.kann:
            if an:
                self.knoepfe_setzen(self._werte)
            else:
                self.hid.ruf(F_KNOPF_SPION, 4, bytes(range(1, self.zustand["knoepfe"] + 1)))
                self.hid.ruf(F_KNOPF_SPION, 2)

    def knoepfe_setzen(self, werte):
        belegung = bytes(n if n in self.FEST or not self.knopf_aktion(werte, n) else 0 for n in range(1, self.zustand["knoepfe"] + 1))
        self.hid.ruf(F_KNOPF_SPION, 4, belegung)
        self.hid.ruf(F_KNOPF_SPION, 1)

    _werte = {}

    def anwenden(self, werte):
        self._werte = werte
        super().anwenden(werte)
        if "dpi" in werte and "dpi" in self.kann:
            self.dpi(werte["dpi"])


class Tastatur(Geraet):
    art = "tastatur"
    HAUPTZONE = tr("Tasten@Zone")

    def __init__(self, hid, name, schluessel):
        super().__init__(hid, name, schluessel)
        self.ruht = False        # Licht ist wegen Nichtbenutzung aus
        self.schlaf_live = False  # Abschaltzeit lässt sich zur Laufzeit setzen, nicht nur im Profil
        self.achtet = False      # Das Gerät wartet gerade darauf, dass wieder jemand tippt
        self.eigen = None        # Name des eigenen Effekts, der gerade läuft
        self.bei_effekt = None   # Startet den eigenen Effekt, None beendet ihn
        self.bei_schlafzeit = None  # Wird nach einer neuen Abschaltzeit aufgerufen
        self.lampen = set()

    def einrichten(self):
        self.ruht = self.achtet = False
        self._lampen_lesen()
        super().einrichten()
        if self.lampen:
            self.kann |= {"licht", "tastenlicht"}
            self.zustand["effekte"].setdefault("primaer", ["aus", "statisch"])
            self.zustand["zonennamen"].setdefault("primaer", self.HAUPTZONE)
        if self.hid.kann(F_HELLIGKEIT):
            self.kann.add("helligkeit")
            self.zustand["helligkeit_max"] = struct.unpack(">H", self.hid.ruf(F_HELLIGKEIT, 0)[:2])[0]
        if self.hid.kann(F_TASTEN_SPERREN):
            self.kann.add("sperren")
        self.schlaf_live = False
        if self.hid.kann(F_RGB):
            try:
                self._ruhezeiten()
                self.schlaf_live = True
            except HidppFehler:
                pass
        if self.schlaf_live or self.speicher_lesbar:
            self.kann.add("schlafzeit")
        self.lesen()

    def _lampen_lesen(self):
        """Welche Tasten einzeln leuchten können. Daraus ergibt sich auch die Bauform."""
        self.lampen = set()
        ohne = any(w in self.name.upper() for w in ("TKL", "G410", "PRO ", "TENKEYLESS", "G515", "60"))
        if self.hid.kann(F_TASTENLICHT):
            for seite in range(3):
                roh = self.hid.ruf(F_TASTENLICHT, 0, 0, seite)[2:16]
                self.lampen |= {seite * 112 + b * 8 + i for b in range(14) for i in range(8) if roh[b] >> i & 1}
            self.lampen.discard(0)
            ohne = not self.lampen & set(range(86, 96))
        elif self.hid.kann(F_TASTENLICHT_ALT):
            self.lampen = {t[0] for t in TASTEN if t[0] < 180} - (set(range(80, 97)) if ohne else set())
            if self.hid.kann(F_GTASTEN):
                self.lampen |= {180 + i for i in range(self.hid.ruf(F_GTASTEN, 0)[0])}
            self.lampen |= {LOGO, 155, 156, 157, 158}
        rund = bool(self.lampen & {155, 156, 157, 158}) or not self.lampen
        gzahl = min(9, self.hid.ruf(F_GTASTEN, 0)[0]) if self.hid.kann(F_GTASTEN) else 0
        self.zustand["plan"] = {"numblock": not ohne, "gtasten": gzahl, "rund": rund, "baenke": self.hid.kann(F_MTASTEN)}

    def lesen(self):
        super().lesen()
        if "helligkeit" in self.kann:
            self.helligkeit()
        if self.schlaf_live:
            self.zustand["schlafzeit"] = schlaf_minuten(self._ruhezeiten()[1])
        if self.speicher_lesbar:
            sektor = self.onboard_profil()
            if not self.schlaf_live:
                self.zustand["schlafzeit"] = schlaf_minuten(struct.unpack("<H", self.speicher_lesen(sektor, 30, 2))[0])
            self._speicher_licht(sektor, ("logo", "primaer"))
            self.zustand["speicherrate"] = RATE_ALT.get(self.speicher_lesen(sektor, 0, 1)[0], 1000)
            roh = self.speicher_lesen(sektor, 32, 4 * self.zustand.get("gtasten", 0))
            self.zustand["vorgabe"] = {f"G{i + 1}": aktion_aus_speicher(roh[i * 4:i * 4 + 4]) or {"typ": "aus"}
                                       for i in range(len(roh) // 4)}

    def helligkeit(self, wert=None):
        if wert is not None:
            self.hid.ruf(F_HELLIGKEIT, 2, struct.pack(">H", wert))
        self.zustand["helligkeit"] = struct.unpack(">H", self.hid.ruf(F_HELLIGKEIT, 1)[:2])[0]
        return self.zustand["helligkeit"]

    def rate_anpassen(self):
        """Eigene Effekte brauchen 1000 Hz, mit 125 Hz ruckeln sie. Eine selbst gewählte Rate geht vor."""
        if self.eigen and not self.rate_wunsch and 1000 in self.zustand["raten"]:
            self.rate_wunsch = 1000
            super().rate_anpassen()
            self.rate_wunsch = None
        else:
            super().rate_anpassen()

    # Einzelne Tasten

    @property
    def berichte_je_bild(self):
        """Mehr schafft das Gerät nicht flüssig, dann fasst der Effekt ähnliche Farben zusammen.

        Beim alten Protokoll hängt die Zahl nicht von den Farben ab, da bringt das nichts.
        """
        return 9 if self.hid.kann(F_TASTENLICHT) else 99

    def bild_befehle(self, bild):
        """Übersetzt {Lampe: (r, g, b)} in Berichte, unbekannte Lampen fallen weg."""
        bild = {c: f for c, f in bild.items() if c in self.lampen}
        return pakete(bild) if self.hid.kann(F_TASTENLICHT) else pakete_alt(bild)

    def bild_senden(self, befehle):
        neu = self.hid.kann(F_TASTENLICHT)
        feature, bericht = (F_TASTENLICHT, LANG) if neu else (F_TASTENLICHT_ALT, SEHR_LANG)
        # Unter 1000 Hz verliert die Tastatur Befehle, sobald zwei gleichzeitig unterwegs sind.
        breite = 2 if self.zustand.get("rate", 0) >= 1000 else 1
        try:
            self.hid.strom(feature, befehle, bericht, breite)
        except NichtErreichbar:
            time.sleep(0.05)
            self.hid.strom(feature, befehle, bericht, 1)
        if neu:
            self.hid.ruf(F_TASTENLICHT, 7, 0, frist=0.5)
        else:
            self.hid.ruf(F_TASTENLICHT_ALT, 5, frist=0.5)

    def tasten_faerben(self, tasten, grund="#000000"):
        """tasten: {Lampencode: "#rrggbb"}, alle übrigen bekommen die Grundfarbe."""
        bild = {c: tuple(farbe_bytes(grund)) for c in self.lampen if c != LOGO}
        bild |= {int(c): tuple(farbe_bytes(f)) for c, f in tasten.items()}
        self.bild_senden(self.bild_befehle(bild))

    def licht_setzen(self, licht):
        haupt = licht.get("zonen", {}).get("primaer", {})
        app = licht.get("quelle") == "app"
        self.eigen = licht.get("eigen") if app and haupt.get("effekt") == "eigen" and self.lampen else None
        if not self.eigen and self.bei_effekt:
            self.bei_effekt(None)
        if not app:
            super().licht_setzen(licht)
            return
        if self.zustand.get("software"):
            self.rate_anpassen()
        if self.ruht or self.achtet:
            self.licht_wecken()
        zonen = licht.get("zonen", {})
        einzeln = haupt.get("effekt") == "tasten"
        grund = haupt.get("farbe_grund", "#000000")
        if einzeln:
            # Einzelne Tasten sind nur über einer festen Grundfarbe zu sehen.
            zonen = {**zonen, "primaer": dict(haupt, effekt="statisch", farbe=grund)}
        if self.eigen:
            zonen = {z: dict(STANDARD_LICHT, farbe="#000000") for z in self.zonen}
        super().licht_setzen({**licht, "zonen": zonen})
        if einzeln:
            tasten = dict(licht.get("tasten", {}))
            if zonen.get("logo", {}).get("effekt") == "statisch":
                tasten.setdefault(str(LOGO), zonen["logo"]["farbe"])
            self.tasten_faerben(tasten, grund)
        elif self.lampen and not self.zonen:
            # Ohne Effekt-Zonen bleibt nur, alle Tasten einzeln zu färben.
            farbe = "#000000" if haupt.get("effekt") == "aus" else haupt.get("farbe", "#000000")
            self.tasten_faerben({str(LOGO): farbe}, farbe)
        if self.eigen and self.bei_effekt:
            self.bei_effekt(self.eigen)

    # Ruhe: Bei Stufe 3 schaltet das Gerät sein Licht nicht mehr selbst ab.

    def _ruhezeiten(self):
        """Sekunden ohne Tastendruck, bis das Gerät Ruhe meldet und bis das Licht ausgeht."""
        return struct.unpack(">HH", self.hid.ruf(F_RGB, 7, 0)[3:7])

    def ruhezeit(self):
        """Sekunden vom Ruhe-Ereignis bis zum Abschalten, nach den Zeiten im Gerät. None bei „Nie“."""
        ruhe, schlaf = self._ruhezeiten()
        if schlaf >= SCHLAF_NIE:
            return None
        return max(0, (schlaf or 300) - (ruhe or 60))

    def schlafzeit(self, minuten):
        """Aus nach so vielen Minuten ohne Tastendruck, 0 heißt nie. Die Ruhe kommt spätestens nach der halben Zeit."""
        if not self.schlaf_live:
            return  # Gilt erst, wenn das Profil im Speicher landet.
        alt = self.hid.ruf(F_RGB, 7, 0)
        ruhe = struct.unpack(">H", alt[3:5])[0] or 60
        schlaf = schlaf_sekunden(minuten)
        self.hid.ruf(F_RGB, 7, 1, *alt[1:3], *struct.pack(">HH", min(ruhe, schlaf // 2), schlaf))
        self.zustand["schlafzeit"] = schlaf_minuten(self._ruhezeiten()[1])
        if self.bei_schlafzeit:
            self.bei_schlafzeit()

    def auf_aufwachen_achten(self):
        self.hid.ruf(F_RGB, 5, *self.RGB_RUHE)
        self.achtet = True

    def licht_schlafen(self):
        self.hid.ruf(F_RGB, 8, 1, 3, 0)
        self.ruht = True

    def licht_wecken(self):
        if self.ruht:
            self.hid.ruf(F_RGB, 8, 1, 1, 0)
        self.ruht = self.achtet = False
        self.licht_uebernehmen(True)

    # Tasten

    def bank_leuchten(self, bank):
        if "baenke" in self.kann:
            self.hid.ruf(F_MTASTEN, 1, {"M1": 1, "M2": 2, "M3": 4}.get(bank, 0))

    def tasten_sperren(self, nutzungen):
        if "sperren" in self.kann:
            self.hid.ruf(F_TASTEN_SPERREN, 3)
            if nutzungen:
                self.hid.ruf(F_TASTEN_SPERREN, 1, bytes(nutzungen[:16]))

    def anwenden(self, werte):
        haupt = werte.get("licht", {})
        self.eigen = haupt.get("eigen") if haupt.get("zonen", {}).get("primaer", {}).get("effekt") == "eigen" else None
        super().anwenden(werte)
        if self.lampen and not self.zonen and "licht" in werte:
            self.licht_setzen(werte["licht"])
        self.bank_leuchten(werte.get("bank", "M1") if self.software else None)
        if "helligkeit" in werte and "helligkeit" in self.kann:
            self.helligkeit(werte["helligkeit"])
        if self.schlaf_live and werte.get("schlafzeit") is not None and werte["schlafzeit"] != self.zustand.get("schlafzeit"):
            self.schlafzeit(werte["schlafzeit"])
        if "gesperrt" in werte or "spielmodus" in werte:
            self.tasten_sperren(werte.get("gesperrt", []) if werte.get("spielmodus") else [])

    def loslassen(self, werte):
        self.bank_leuchten(None)
        if werte.get("spielmodus"):
            self.tasten_sperren([])
        if self.ruht:
            self.hid.ruf(F_RGB, 8, 1, 1, 0)
        super().loslassen(werte)


class Headset(Geraet):
    art = "headset"
    HAUPTZONE = tr("Streifen")

    def __init__(self, hid, name, schluessel):
        super().__init__(hid, name, schluessel)
        self._licht_app, self._seit, self._nachgefasst = False, 0.0, True
        self.raum = raumklang.fuer(hid.endpunkt.pid)

    def licht_uebernehmen(self, an):
        super().licht_uebernehmen(an)
        self._licht_app = an

    def licht_uebernommen(self):
        return self._licht_app  # Das G935 kennt keine Abfrage dafür.

    def erreichbar(self):
        # Der Funkstick antwortet auch, wenn das Headset aus ist. Erst die
        # Akkumessung zeigt, ob es wirklich da ist.
        self.akku()
        return True

    def einrichten(self):
        self._licht_app, self._seit, self._nachgefasst = False, time.monotonic(), False
        super().einrichten()
        if self.hid.kann(F_EQUALIZER):
            anzahl, bereich, _x, lo, hi = struct.unpack(">BBBbb", self.hid.ruf(F_EQUALIZER, 0)[:5])
            self.zustand["eq_bereich"] = [lo or -bereich, hi or bereich]
            freq = []
            while len(freq) < anzahl:
                freq += struct.unpack(">7H", self.hid.ruf(F_EQUALIZER, 1, len(freq))[1:15])
            self.zustand["eq_freq"] = freq[:anzahl]
            self.kann.add("eq")
        if self.hid.kann(F_NEBENTON):
            self.kann.add("nebenton")
        if self.hid.kann(F_ADC):
            self.kann.add("autoaus")
        if raumklang.moeglich() and raumklang.headset_ausgang(self.hid.endpunkt.pid):
            self.kann.add("raumklang")
        self.lesen()

    def lesen(self):
        super().lesen()
        self.zustand["raumklang"] = self.raum.laeuft()
        if "nebenton" in self.kann:
            self.zustand["nebenton"] = self.hid.ruf(F_NEBENTON, 0)[0]
        if "autoaus" in self.kann:
            self.zustand["autoaus"] = self.hid.ruf(F_ADC, 1)[0]
        if "eq" in self.kann:
            n = len(self.zustand["eq_freq"])
            self.zustand["eq"] = list(struct.unpack(f">{n}b", self.hid.ruf(F_EQUALIZER, 2, 0)[:n]))

    def nebenton(self, wert):
        self.hid.ruf(F_NEBENTON, 1, wert)
        self.zustand["nebenton"] = wert

    def autoaus(self, minuten):
        self.hid.ruf(F_ADC, 2, minuten)
        self.zustand["autoaus"] = minuten

    def equalizer(self, werte):
        werte = list(werte)[:len(self.zustand["eq_freq"])]
        self.hid.ruf(F_EQUALIZER, 3, 2, struct.pack(f">{len(werte)}b", *werte))
        self.zustand["eq"] = werte

    def raumklang(self, an):
        """Virtuelles 7.1: das Headset bekommt Stereo, PipeWire rechnet die Richtungen."""
        self.zustand["raumklang"] = self.raum.setzen(an, self.hid.endpunkt.pid, f"{self.kurz} 7.1 Raumklang")

    def anwenden(self, werte):
        super().anwenden(werte)
        for name in ("nebenton", "autoaus"):
            if name in werte and name in self.kann and werte[name] != self.zustand.get(name):
                getattr(self, name)(werte[name])
        if "eq" in werte and "eq" in self.kann and werte["eq"] != self.zustand.get("eq"):
            self.equalizer(werte["eq"])
        if "raumklang" in self.kann:
            self.raumklang(bool(werte.get("raumklang")))

    def loslassen(self, werte):
        self.raum.setzen(False, None, "")
        super().loslassen(werte)

    def stimmt_noch(self, werte):
        # Ob Solaar nach dem Einschalten das Licht verstellt hat, lässt sich nicht
        # abfragen. Deshalb einmal nach ein paar Sekunden alles neu setzen.
        if not self._nachgefasst and time.monotonic() - self._seit > 4:
            self._nachgefasst = True
            return False
        if "raumklang" in self.kann and bool(werte.get("raumklang")) != self.raum.laeuft():
            return False  # Der Raumklang ist abgestürzt oder PipeWire wurde neu gestartet.
        return True


def erkennen(hid):
    """Baut das passende Gerät, wenn es HID++ 2 spricht."""
    name = hid.name()
    gross = name.upper()
    klasse = next((k for k, worte in ((Maus, ("MOUSE", "TRACKBALL")), (Tastatur, ("KEYBOARD",)), (Headset, ("HEADSET", "HEADPHONE")))
                   if any(w in gross for w in worte)), None)
    if klasse is None:
        klasse = {0: Tastatur, 3: Maus, 4: Maus, 5: Maus, 8: Headset}.get(hid.geraetetyp(), Geraet)
    return klasse(hid, name, f"{klasse.art}-{hid.kennung()}")
