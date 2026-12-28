"""Baut keytrid/daten/hrir-71.wav aus einer SOFA-Datei (Standard: MIT KEMAR aus libmysofa).

Nur zum Erzeugen der Datei im Repository nötig, nicht zur Laufzeit:
    python3 paket/hrir-erzeugen.py [SOFA-DATEI]

Die WAV hat 14 Kanäle: je Lautsprecher (FL FR FC RL RR SL SR) das linke und
das rechte Ohr, bei 48 kHz. Keytrid faltet damit über den Convolver, der in
PipeWire eingebaut ist. So braucht der Raumklang weder libmysofa noch das
SOFA-Plugin von PipeWire.
"""
import ctypes
import math
import os
import struct
import sys

RATE = 48000
LAENGE = 512  # Samples je Ohr. Danach ist bei KEMAR nur noch Rauschen.
# Richtung in Grad, gegen den Uhrzeigersinn von vorn (SOFA-Konvention).
LAUTSPRECHER = (("FL", 30), ("FR", 330), ("FC", 0), ("RL", 150), ("RR", 210), ("SL", 90), ("SR", 270))
ZIEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "keytrid", "daten", "hrir-71.wav")


def lesen(sofa):
    lib = ctypes.CDLL("libmysofa.so.1")
    lib.mysofa_open.restype = ctypes.c_void_p
    lib.mysofa_open.argtypes = (ctypes.c_char_p, ctypes.c_float, ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int))
    lib.mysofa_getfilter_float.argtypes = (ctypes.c_void_p, ctypes.c_float, ctypes.c_float, ctypes.c_float,
                                           ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_float),
                                           ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_float))
    lib.mysofa_s2c.argtypes = (ctypes.POINTER(ctypes.c_float),)
    lib.mysofa_close.argtypes = (ctypes.c_void_p,)
    laenge, fehler = ctypes.c_int(), ctypes.c_int()
    easy = lib.mysofa_open(sofa.encode(), RATE, ctypes.byref(laenge), ctypes.byref(fehler))
    if not easy:
        sys.exit(f"{sofa}: libmysofa-Fehler {fehler.value}")
    n = laenge.value
    kanaele = []
    for _name, winkel in LAUTSPRECHER:
        pos = (ctypes.c_float * 3)(winkel, 0.0, 1.0)
        lib.mysofa_s2c(pos)
        links, rechts = (ctypes.c_float * n)(), (ctypes.c_float * n)()
        vl, vr = ctypes.c_float(), ctypes.c_float()
        lib.mysofa_getfilter_float(easy, pos[0], pos[1], pos[2], links, rechts, ctypes.byref(vl), ctypes.byref(vr))
        for ir, verzug in ((links, vl.value), (rechts, vr.value)):
            vorne = [0.0] * round(verzug * RATE)  # Manche SOFA-Dateien geben die Laufzeit getrennt an.
            kanaele.append((vorne + list(ir))[:LAENGE] + [0.0] * max(0, LAENGE - n - len(vorne)))
    lib.mysofa_close(easy)
    return kanaele


def schreiben(kanaele, datei):
    spitze = max(abs(x) for k in kanaele for x in k)
    faktor = 0.99 / spitze if spitze > 0.99 else 1.0
    anzahl, laenge = len(kanaele), len(kanaele[0])
    daten = b"".join(struct.pack(f"<{anzahl}f", *(k[i] * faktor for k in kanaele)) for i in range(laenge))
    # WAVE mit 32-Bit-Gleitkomma (Format 3), das libsndfile in PipeWire direkt liest.
    kopf = struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", 36 + len(daten), b"WAVE", b"fmt ", 16, 3, anzahl, RATE,
                       RATE * anzahl * 4, anzahl * 4, 32, b"data", len(daten))
    os.makedirs(os.path.dirname(datei), exist_ok=True)
    with open(datei, "wb") as f:
        f.write(kopf + daten)
    return faktor


if __name__ == "__main__":
    quelle = sys.argv[1] if len(sys.argv) > 1 else "/usr/share/libmysofa/MIT_KEMAR_normal_pinna.sofa"
    k = lesen(quelle)
    f = schreiben(k, ZIEL)
    rest = [sum(x * x for x in kanal[-64:]) / max(1e-12, sum(x * x for x in kanal)) for kanal in k]
    print(f"{os.path.normpath(ZIEL)}: {len(k)} Kanäle, {len(k[0])} Samples, Faktor {f:.3f}, "
          f"Energie in den letzten 64 Samples höchstens {max(rest):.2e}, {os.path.getsize(ZIEL)} Bytes")
    print("Energie je Kanal:", " ".join(f"{math.sqrt(sum(x * x for x in kanal)):.2f}" for kanal in k))
