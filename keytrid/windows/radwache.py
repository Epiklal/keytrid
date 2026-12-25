"""Eigener Prozess, der den Motor eines Lenkrads abschaltet, wenn die App abstürzt oder hängt.

Ältere Räder halten eine Kraft, bis ein neuer Befehl kommt. Unter Linux lässt der Kernel sie ablaufen, hier passt dieser
Prozess auf: Er erwartet regelmäßig ein Zeichen. Bleibt es aus, schickt er dem Rad „Kraft aus“ und beendet sich.
"""
import os
import sys
import threading
import time

FRIST = 0.4


def main():
    from . import hid
    from .radbefehle import KRAFT_AUS
    pfad = sys.argv[-1]
    leitung = hid.Leitung(pfad, [t for t in hid.teile() if t.pfad == pfad])
    letztes, zu_ende = [time.monotonic()], threading.Event()

    def zuhoeren():
        while os.read(0, 64):
            letztes[0] = time.monotonic()
        zu_ende.set()
    threading.Thread(target=zuhoeren, daemon=True).start()
    os.write(1, b"!")  # Ab jetzt darf der Motor laufen.
    while not zu_ende.wait(0.05) and time.monotonic() - letztes[0] < FRIST:
        pass
    leitung.schreiben(b"\0" + KRAFT_AUS)


if __name__ == "__main__":
    main()
