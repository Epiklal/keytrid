"""Vom Bild {Lampe: (r, g, b)} zu den Befehlen der beiden Tastenlicht-Protokolle."""

# Neuere Tastaturen (0x8081): kurze Berichte mit 4 einzelnen oder 13 gleichfarbigen Tasten


def pakete(aenderungen):
    gruppen, einzeln, fertig = {}, [], []
    for code, farbe in aenderungen.items():
        gruppen.setdefault(farbe, []).append(code)
    for farbe, codes in gruppen.items():
        while len(codes) > 3:
            fertig.append((6, bytes(farbe) + bytes(codes[:13])))
            codes = codes[13:]
        einzeln += [(c, farbe) for c in codes]
    for i in range(0, len(einzeln), 4):
        fertig.append((1, b"".join(bytes((c, *f)) for c, f in einzeln[i:i + 4])))
    return fertig


# Ältere Tastaturen (0x8080, etwa G512, G810, G910): lange Berichte mit bis zu 14 Tasten je Gruppe

MEDIEN = {155: 0xCD, 156: 0xE2, 157: 0xB5, 158: 0xB6}


def adresse(code):
    """Unser Lampencode als (Gruppe, Taste) des alten Protokolls."""
    if code <= 98:
        return 0x01, code + 3
    if 104 <= code <= 111:
        return 0x01, code + 120
    if code in MEDIEN:
        return 0x02, MEDIEN[code]
    if 180 <= code <= 188:
        return 0x04, code - 179
    if code == 210:
        return 0x10, 1
    return None


def pakete_alt(aenderungen):
    gruppen = {}
    for code, farbe in aenderungen.items():
        a = adresse(code)
        if a:
            gruppen.setdefault(a[0], []).append(bytes((a[1], *farbe)))
    fertig = []
    for gruppe, tasten in gruppen.items():
        for i in range(0, len(tasten), 14):
            teil = tasten[i:i + 14]
            fertig.append((3, bytes((0, gruppe, 0, len(teil))) + b"".join(teil)))
    return fertig


def vergroebern(bild, bits):
    maske, halb = 0xFF << (8 - bits) & 0xFF, 1 << (7 - bits)
    return {c: tuple(min(255, k + halb) & maske if k > halb else 0 for k in f) for c, f in bild.items()}
