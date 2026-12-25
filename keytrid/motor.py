"""Dreht ein Lenkrad mit seinem Motor an eine Stelle, zum Beispiel beim Ziehen mit der Maus.

Der Motor läuft nur, solange jemand regelmäßig `puls()` ruft. Jede Kraft gilt zudem nur eine Viertelsekunde.
Hängt die App oder stürzt sie ab, hört das Rad also von selbst auf.
"""
import threading
import time

from .sprache import tr


HALTBAR = 250  # Millisekunden, die eine Kraft ohne Auffrischen wirkt


class Gestoppt(Exception):
    """Der Regler hat abgeschaltet. Der Text sagt, warum."""


class Regler:
    """Rechnet aus Stellung und Ziel (Grad) die Kraft von -1 (links) bis 1 (rechts). Ohne Hardware, damit man ihn testen kann."""
    TEMPO = 270.0        # Grad je Sekunde, so schnell wandert das Ziel höchstens
    ABBREMSEN = 1500.0   # Grad je Sekunde im Quadrat
    ZU_SCHNELL = 900.0   # Grad je Sekunde, da stimmt etwas nicht
    ZUG = 0.010          # Kraft je Grad Abstand
    BREMSE = 0.0030      # Kraft je Grad pro Sekunde gegen die Bewegung, sonst schaukelt das Rad
    ANSCHUB = 0.06       # Überwindet die Reibung im Getriebe
    RUHE = 1.5           # Grad, in denen der Motor schweigt, sobald das Rad steht

    def __init__(self, grenze, richtung=1):
        self.grenze, self.richtung = grenze, richtung
        self.gedreht = False       # Vorzeichen schon einmal getauscht
        self._soll = self._lage = self._zeit = None
        self._schnell = self._soll_tempo = 0.0
        self._hilfe = 0.0          # Wächst, solange das Rad kurz vor dem Ziel klemmt
        self._fest = 0.0           # So lange drückt er schon vergeblich
        self._probe = None         # (Stellung, Kraft) beim ersten Drücken

    def schritt(self, jetzt, lage, ziel):
        if self._zeit is None:
            self._zeit, self._lage, self._soll = jetzt, lage, lage
        dt = min(0.1, max(1e-4, jetzt - self._zeit))
        self._schnell += (((lage - self._lage) / dt) - self._schnell) * min(1.0, dt / 0.012)
        self._zeit, self._lage = jetzt, lage
        # Vor dem Ziel wird es langsamer, sonst schießen schwere Räder darüber hinaus.
        tempo = min(self.TEMPO, (2 * self.ABBREMSEN * abs(ziel - self._soll)) ** 0.5 + 5)
        weg = max(-tempo * dt, min(tempo * dt, ziel - self._soll))
        self._soll += weg
        self._soll_tempo += (weg / dt - self._soll_tempo) * min(1.0, dt / 0.06)
        if abs(self._schnell) > self.ZU_SCHNELL:
            raise Gestoppt(tr("Das Rad wurde zu schnell"))
        rest = self._soll - lage
        if abs(self._schnell) > 20 or abs(rest) < self.RUHE or rest * self._hilfe < 0:
            self._hilfe = 0.0
        elif abs(self._schnell) < 6:
            self._hilfe = max(-0.2, min(0.2, self._hilfe + (0.15 if rest > 0 else -0.15) * dt))
        if abs(rest) < self.RUHE and abs(self._schnell) < 8:
            kraft = 0.0
        else:
            kraft = self.ZUG * rest + self.ANSCHUB * max(-1.0, min(1.0, rest / 5)) - self.BREMSE * (self._schnell - 0.65 * self._soll_tempo) + self._hilfe
        # Beim Abbremsen darf er kräftiger zupacken als beim Antreiben.
        grenze = min(0.8, 1.7 * self.grenze) if kraft * self._schnell < 0 and abs(self._schnell) > 60 else self.grenze
        kraft = max(-grenze, min(grenze, kraft))
        self._richtung_pruefen(lage, rest, kraft)
        self._fest = self._fest + dt if abs(rest) > 12 and abs(self._schnell) < 15 else 0.0
        if self._fest > 1.2:
            raise Gestoppt(tr("Etwas hält das Rad fest"))
        return kraft * self.richtung

    def _richtung_pruefen(self, lage, rest, kraft):
        """Bei manchen Rädern ist das Vorzeichen umgekehrt. Läuft das Rad beim Anfahren vom Ziel weg, dreht der Regler es einmal um."""
        if self._probe is None:
            if abs(kraft) > 0.05:
                self._probe = lage, kraft
            return
        start, erste = self._probe
        weg = (lage - start) * (1 if erste > 0 else -1)
        if weg > 6:
            self._probe = start, 0  # Richtung stimmt
        elif erste and weg < -6:
            if self.gedreht:
                raise Gestoppt(tr("Das Rad dreht in die falsche Richtung"))
            self.gedreht, self.richtung, self._probe = True, -self.richtung, None
            self._soll = lage


class Kraftgeber:
    """Gibt eine Kraft von -1 (links) bis 1 (rechts) über evdev an das Rad."""

    def __init__(self, knoten):
        import evdev
        # Ein eigener Zugang: Schließt er sich, löscht der Kernel alle Kräfte dieses Zugangs.
        self.geraet, self.nummer = evdev.InputDevice(knoten), -1

    def kraft(self, wert):
        from evdev import ecodes, ff
        effekt = ff.Effect(ecodes.FF_CONSTANT, self.nummer, 0x4000, ff.Trigger(0, 0), ff.Replay(HALTBAR, 0),
                           ff.EffectType(ff_constant_effect=ff.Constant(round(-wert * 0x7FFF), ff.Envelope(0, 0, 0, 0))))
        neu = self.nummer < 0
        self.nummer = self.geraet.upload_effect(effekt)
        if neu:
            self.geraet.write(ecodes.EV_FF, self.nummer, 1)

    def ende(self):
        from evdev import ecodes
        try:
            if self.nummer >= 0:
                self.geraet.write(ecodes.EV_FF, self.nummer, 0)
                self.geraet.erase_effect(self.nummer)
        except OSError:
            pass
        self.geraet.close()


class Motor:
    """Führt den Regler an einem echten Rad aus. `rad` ist ein Lenkrad aus lenkrad.py."""
    TAKT = 0.01
    FRIST = 0.35      # So lange darf der Puls ausbleiben

    def __init__(self, rad, bei_wechsel):
        self.rad, self.bei_wechsel = rad, bei_wechsel
        self.laeuft, self.meldung, self.richtung = False, "", 1
        self.ziel = 0.0
        self._puls, self._ende, self._thread = 0.0, threading.Event(), None

    def start(self, kraft):
        self.stopp()
        self.ziel, self.meldung = self.rad.stellung(), ""
        self._puls, self._ende = time.monotonic(), threading.Event()
        self._thread = threading.Thread(target=self._lauf, args=(max(0.05, min(0.7, kraft / 100)), self._ende), name="motor", daemon=True)
        self.laeuft = True
        self._thread.start()

    def puls(self, ziel=None):
        if ziel is not None:
            self.ziel = ziel
        self._puls = time.monotonic()

    def stopp(self):
        self._ende.set()
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(1)

    def aus(self):
        """Wie stopp(), wartet aber nicht."""
        self._ende.set()

    def _lauf(self, grenze, ende):
        vorher, geber = {}, None
        regler = Regler(grenze, self.richtung)
        try:
            vorher = self.rad.motor_freigeben()
            geber = self.rad.kraftgeber()
            while not ende.wait(self.TAKT):
                jetzt = time.monotonic()
                if jetzt - self._puls > self.FRIST:
                    break
                geber.kraft(regler.schritt(jetzt, self.rad.stellung(), self.ziel))
        except Gestoppt as grund:
            self.meldung = str(grund)
        except OSError as fehler:
            self.meldung = tr("Der Motor antwortet nicht: {}").format(fehler)
        finally:
            self.richtung = regler.richtung
            if geber is not None:
                geber.ende()
            self.rad.motor_zurueckstellen(vorher)
            self.laeuft = False
            self.bei_wechsel()
