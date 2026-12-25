"""Einstellungen als JSON im Ordner der App, unter ~/.config oder %APPDATA%."""
import copy
import json
import os
import tempfile

from .name import KENNUNG, NAME
from .sprache import tr
from .system import WINDOWS, einstellungsordner

ORDNER = einstellungsordner()
DATEI = os.path.join(ORDNER, "config.json")
AUTOSTART = os.path.join(os.path.dirname(ORDNER), "autostart", f"{KENNUNG}.desktop")

LEER = {"version": 1, "profil": tr("Standard"), "profile": {tr("Standard"): {}}, "app": {"tray": True}}


class Konfig:
    def __init__(self, datei=DATEI):
        self.datei = datei
        self.daten = copy.deepcopy(LEER)
        try:
            with open(datei, encoding="utf-8") as f:
                geladen = json.load(f)
            self.daten.update(self._saeubern(geladen))
        except FileNotFoundError:
            pass
        except (OSError, ValueError, AttributeError):
            # Kaputte Datei nicht überschreiben, sondern beiseitelegen.
            os.replace(datei, datei + ".kaputt")
        # Wurde die App während eines Spiels beendet, gilt wieder das Profil von davor.
        vorher = self.daten.pop("rueckkehr", None)
        if vorher in self.daten["profile"]:
            self.daten["profil"] = vorher
        self.daten.setdefault("bekannt", {})
        for profil in self.daten["profile"].values():
            for werte in profil.values():
                if "rate" in werte:  # Bis Version 1 stand hier Millisekunden statt Hertz.
                    werte["hz"] = {1: 1000, 2: 500, 4: 250, 8: 125}.get(werte.pop("rate"), 1000)
        if self.daten["profil"] not in self.daten["profile"]:
            self.daten["profil"] = next(iter(self.daten["profile"]))

    @staticmethod
    def _saeubern(roh):
        """Lässt nur durch, womit der Rest der App rechnet. Die Datei darf man auch von Hand ändern."""
        gut = {k: v for k, v in roh.items() if isinstance(v, dict) or k in ("version", "profil", "rueckkehr")}
        profile = {n: {s: w for s, w in p.items() if isinstance(w, dict)} for n, p in gut.get("profile", {}).items() if isinstance(p, dict)}
        if profile:
            gut["profile"] = profile
        else:
            gut.pop("profile", None)
        if not isinstance(gut.get("app", {}).get("farben", {}), dict):
            del gut["app"]["farben"]
        noetig = {"art", "name", "kurz", "kann"}
        gut["bekannt"] = {s: i for s, i in gut.get("bekannt", {}).items() if isinstance(i, dict) and noetig <= i.keys()}
        gut["programme"] = {p: [r for r in liste if isinstance(r, dict) and {"name", "merkmal"} <= r.keys()]
                            for p, liste in gut.get("programme", {}).items() if isinstance(liste, list)}
        gut["makros"] = {n: m for n, m in gut.get("makros", {}).items() if isinstance(m, dict) and isinstance(m.get("schritte"), list)}
        return gut

    def vorher_merken(self, schluessel, name, wert):
        """Wird etwas zum ersten Mal eingestellt, behalten alle anderen Profile den bisherigen Wert.

        Sonst wüsste beim Zurückwechseln niemand mehr, was vorher galt.
        """
        if wert is None or name in self.geraet(schluessel):
            return
        for profil, geraete in self.daten["profile"].items():
            if profil != self.profil:
                geraete.setdefault(schluessel, {}).setdefault(name, copy.deepcopy(wert))

    def speichern(self):
        os.makedirs(os.path.dirname(self.datei), exist_ok=True)
        for versuch in range(3):
            try:
                text = json.dumps(self.daten, ensure_ascii=False, indent=1)
                break
            except RuntimeError:  # Ein Gerät hat gerade etwas eingetragen.
                if versuch == 2:
                    raise
        fd, temp = tempfile.mkstemp(dir=os.path.dirname(self.datei), prefix=".config-")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(temp, self.datei)

    @property
    def profil(self):
        return self.daten["profil"]

    @property
    def profile(self):
        return list(self.daten["profile"])

    @property
    def app(self):
        return self.daten.setdefault("app", {})

    def geraet(self, schluessel):
        return self.daten["profile"][self.profil].setdefault(schluessel, {})

    @property
    def bekannt(self):
        """Steckbriefe aller Geräte, die schon einmal verbunden waren. Als Kopie, weil zwei Threads darauf zugreifen."""
        return dict(self.daten["bekannt"])

    def merken(self, schluessel, steckbrief):
        neu = schluessel not in self.bekannt
        self.daten["bekannt"][schluessel] = steckbrief
        # Früher gab es je Art nur ein Gerät, dessen Einstellungen übernimmt das erste passende.
        art = steckbrief["art"]
        for profil in self.daten["profile"].values():
            if art in profil:
                alt = profil.pop(art)
                profil[schluessel] = {**alt, **profil.get(schluessel, {})}
        return neu

    def vergessen(self, schluessel):
        self.daten["bekannt"].pop(schluessel, None)
        for profil in self.daten["profile"].values():
            profil.pop(schluessel, None)

    @property
    def programme(self):
        """Welche Spiele und Programme ein Profil von selbst einschalten."""
        return self.daten.setdefault("programme", {})

    @property
    def makros(self):
        return self.daten.setdefault("makros", {})

    def makro_umbenennen(self, alt, neu):
        """Zieht auch alle Tasten mit, auf denen das Makro liegt."""
        self.daten["makros"] = {neu if n == alt else n: m for n, m in self.makros.items()}

        def tauschen(teil):
            if isinstance(teil, dict):
                if teil.get("typ") == "makro" and teil.get("name") == alt:
                    teil["name"] = neu
                for wert in teil.values():
                    tauschen(wert)
        tauschen(self.daten["profile"])

    def waehlen(self, name):
        if name in self.daten["profile"]:
            self.daten["profil"] = name

    def neu(self, name):
        """Neues Profil als Kopie des aktuellen, damit man nicht bei null anfängt."""
        self.daten["profile"][name] = copy.deepcopy(self.daten["profile"][self.profil])
        self.daten["profil"] = name

    def umbenennen(self, alt, neu):
        self.daten["profile"] = {neu if n == alt else n: p for n, p in self.daten["profile"].items()}
        if self.profil == alt:
            self.daten["profil"] = neu
        if alt in self.programme:
            self.programme[neu] = self.programme.pop(alt)

    def loeschen(self, name):
        if len(self.daten["profile"]) > 1:
            del self.daten["profile"][name]
            self.programme.pop(name, None)
            if self.profil == name:
                self.daten["profil"] = next(iter(self.daten["profile"]))


def autostart():
    if WINDOWS:
        from .windows import autostart as eintrag
        return eintrag.an()
    return os.path.exists(AUTOSTART)


def autostart_setzen(an, befehl):
    if WINDOWS:
        from .windows import autostart as eintrag
        eintrag.setzen(an, befehl)
        return
    if not an:
        if os.path.exists(AUTOSTART):
            os.remove(AUTOSTART)
        return
    os.makedirs(os.path.dirname(AUTOSTART), exist_ok=True)
    with open(AUTOSTART, "w", encoding="utf-8") as f:
        f.write(f"[Desktop Entry]\nType=Application\nName={NAME}\nIcon={KENNUNG}\n"
                f"Exec={befehl} --versteckt\nX-KDE-autostart-phase=2\n")
