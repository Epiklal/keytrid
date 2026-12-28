"""Wo auf der G915 welche Taste liegt. Ohne Qt, weil auch der Effektprozess das braucht.

Die Codes sind die der Tastenbeleuchtung: USB-Tastencode minus 3, Zusatztasten ab 153.
Einheit ist eine Tastenbreite, der Ursprung liegt links oben an der Esc-Taste.
"""


from .sprache import ENGLISCH, tr

if ENGLISCH:
    from .sprache_en import BESCHRIFTUNG, TASTENNAMEN
else:
    BESCHRIFTUNG = TASTENNAMEN = {}


def _tastenliste():
    t = []

    def reihe(y, x, *tasten):
        for code, text, *b in tasten:
            w = b[0] if b else 1
            t.append((code, x, y, w, 1, BESCHRIFTUNG.get(code, text)))
            x += w

    reihe(0, 0, (38, "Esc"))
    reihe(0, 2, *((55 + i, f"F{i + 1}") for i in range(4)))
    reihe(0, 6.5, *((59 + i, f"F{i + 5}") for i in range(4)))
    reihe(0, 11, *((63 + i, f"F{i + 9}") for i in range(4)))
    reihe(0, 15.3, (67, "Druck"), (68, "Rollen"), (69, "Pause"))
    reihe(1.25, 0, (50, "^"), *((27 + i, str((i + 1) % 10)) for i in range(10)), (42, "ß"), (43, "´"), (39, "←", 2))
    reihe(1.25, 15.3, (70, "Einfg"), (71, "Pos1"), (72, "Bild↑"))
    reihe(1.25, 18.6, (80, "Num"), (81, "÷"), (82, "×"), (83, "−"))
    reihe(2.25, 0, (40, "Tab", 1.5), (17, "Q"), (23, "W"), (5, "E"), (18, "R"), (20, "T"), (25, "Z"), (21, "U"), (9, "I"),
          (15, "O"), (16, "P"), (44, "Ü"), (45, "+"))
    t.append((37, 13.5, 2.25, 1.5, 2, "Enter"))
    reihe(2.25, 15.3, (73, "Entf"), (74, "Ende"), (75, "Bild↓"))
    reihe(2.25, 18.6, (92, "7"), (93, "8"), (94, "9"))
    t.append((84, 21.6, 2.25, 1, 2, "+"))
    reihe(3.25, 0, (54, "Caps", 1.75), (1, "A"), (19, "S"), (4, "D"), (6, "F"), (7, "G"), (8, "H"), (10, "J"), (11, "K"),
          (12, "L"), (48, "Ö"), (49, "Ä"), (47, "#", 0.75))
    reihe(3.25, 18.6, (89, "4"), (90, "5"), (91, "6"))
    reihe(4.25, 0, (105, "⇧", 1.25), (97, "<"), (26, "Y"), (24, "X"), (3, "C"), (22, "V"), (2, "B"), (14, "N"), (13, "M"),
          (51, ","), (52, "."), (53, "-"), (109, "⇧", 2.75))
    reihe(4.25, 16.3, (79, "↑"))
    reihe(4.25, 18.6, (86, "1"), (87, "2"), (88, "3"))
    t.append((85, 21.6, 4.25, 1, 2, "↵"))
    reihe(5.25, 0, (104, "Strg", 1.25), (107, "Super", 1.25), (106, "Alt", 1.25), (41, "", 6.25), (110, "AltGr", 1.25),
          (111, "Fn", 1.25), (98, tr("Menü"), 1.25), (108, "Strg", 1.25))
    reihe(5.25, 15.3, (77, "←"), (78, "↓"), (76, "→"))
    reihe(5.25, 18.6, (95, "0", 2), (96, ","))
    for i in range(5):
        t.append((180 + i, -1.3, 1.25 + i, 1, 1, f"G{i + 1}"))
    return t


TASTEN = _tastenliste()
# Runde Tasten: Code, Mitte x, Mitte y
RUND = [(153, 9.75, -0.72), (158, 19.1, 0.5), (155, 20.1, 0.5), (157, 21.1, 0.5), (156, 22.1, 0.5)]
RUND_R = 0.36
LOGO, LOGO_ORT = 210, (-0.8, -0.35)

GRUPPEN = {
    "WASD": [23, 1, 19, 4],
    tr("Pfeile"): [76, 77, 78, 79],
    tr("F-Tasten"): list(range(55, 67)),
    tr("Zahlen"): list(range(27, 37)),
    tr("Nummernblock"): list(range(80, 97)),
    tr("G-Tasten"): list(range(180, 185)),
    tr("Alle"): [t[0] for t in TASTEN] + [r[0] for r in RUND],
}

NAMEN = {code: name.upper() for code, _x, _y, _w, _h, name in TASTEN}
NAMEN.update({
    39: "RÜCKTASTE", 41: "LEERTASTE", 54: "FESTSTELL", 105: "UMSCHALT", 109: "UMSCHALT RECHTS", 104: "STRG", 108: "STRG RECHTS",
    107: "SUPER", 76: "RECHTS", 77: "LINKS", 78: "RUNTER", 79: "HOCH", 72: "BILD AUF", 75: "BILD AB", 84: "NUM +", 85: "NUM ENTER",
    81: "NUM /", 82: "NUM *", 83: "NUM -", 95: "NUM 0", 96: "NUM ,", LOGO: "LOGO", 153: "HELLIGKEIT", 158: "ZURÜCK",
    155: "PAUSE/PLAY", 157: "WEITER", 156: "STUMM",
})
NAMEN.update({86 + i: f"NUM {i + 1}" for i in range(9)})
NAMEN_DEUTSCH = dict(NAMEN)  # Gehen in Effekten immer, auch wenn die App englisch ist
NAMEN.update(TASTENNAMEN)

# Linux-Tastencode zu Lichtcode, für die Reaktion auf Tippen
_HID = bytes.fromhex(
    "000000001e302e2012212223172425263231181910131f14162f112d152c0203"
    "0405060708090a0b1c010e0f390c0d1a1b2b2b2728293334353a3b3c3d3e3f40"
    "4142434457586346776e66686f6b6d6a696c674562374a4e604f50514b4c4d47"
    "48495253567f7475")
HID_ZU_EVDEV = _HID
EVDEV_ZU_LICHT = {ev: hid - 3 for hid, ev in enumerate(_HID) if ev and hid != 0x31}
EVDEV_ZU_LICHT.update({29: 104, 42: 105, 56: 106, 125: 107, 97: 108, 54: 109, 100: 110, 126: 111,
                       164: 155, 113: 156, 163: 157, 165: 158})


def orte():
    """Alle Lampen als (Code, Name, Mitte x, Mitte y, Breite)."""
    for code, x, y, w, h, _n in TASTEN:
        yield code, NAMEN[code], x + w / 2, y + h / 2, w
    for code, x, y in RUND:
        yield code, NAMEN[code], x, y, 0.7
    yield LOGO, "LOGO", LOGO_ORT[0], LOGO_ORT[1], 1


class Plan:
    """Bauform einer Tastatur: mit oder ohne Nummernblock, G-Tasten und Medientasten."""

    def __init__(self, numblock=True, gtasten=5, rund=True, baenke=True):
        self.schluessel = (numblock, gtasten, rund, baenke)
        self.numblock, self.gtasten, self.baenke = numblock, gtasten, baenke
        self.tasten = [t for t in TASTEN if t[0] < 180 and (numblock or not 80 <= t[0] <= 96)]
        # Bis fünf G-Tasten stehen in einer Spalte links. Hat eine Tastatur mehr (G910), stehen
        # G6 bis G9 in einer Reihe über F1 bis F4, links daneben M1 bis MR.
        self.oben_reihe = gtasten > 5
        for i in range(gtasten):
            if i < 5:
                self.tasten.append((180 + i, -1.3, 1.25 + i, 1, 1, f"G{i + 1}"))
            else:
                self.tasten.append((180 + i, 2 + (i - 5), -1.3, 1, 1, f"G{i + 1}"))
        if self.oben_reihe:
            self.m_orte, self.m_y = (("M1", -1.05), ("M2", -0.2), ("M3", 0.65), ("MR", 1.5)), -0.8
        else:
            self.m_orte, self.m_y = (("M1", 2.4), ("M2", 3.3), ("M3", 4.2), ("MR", 5.1)), -0.72
        if not rund:
            self.rund = []
        elif numblock:
            self.rund = RUND
        else:
            self.rund = [RUND[0]] + [(c, 15.4 + i * 0.84, -0.72) for i, (c, _x, _y) in enumerate(RUND[1:])]
        self.links = -0.25 if not gtasten else -1.55 if gtasten <= 5 else -1.7
        self.oben, self.hoch = (-1.6, 8.06) if self.oben_reihe else (-1.28, 7.74)
        self.breit = (22.85 if numblock else 18.55) - self.links
        self.logo = (11.0, -0.8) if self.oben_reihe else LOGO_ORT if gtasten else (0.45, -0.72)
        codes = {t[0] for t in self.tasten} | {r[0] for r in self.rund}
        self.gruppen = {n: [c for c in g if c in codes] for n, g in GRUPPEN.items() if n not in (tr("Alle"), tr("G-Tasten"))}
        self.gruppen = {n: g for n, g in self.gruppen.items() if g}
        if gtasten:
            self.gruppen[tr("G-Tasten")] = [180 + i for i in range(gtasten)]
        self.gruppen[tr("Alle")] = sorted(codes)


VOLL = Plan()
