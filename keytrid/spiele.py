"""Erkennt laufende Spiele und Programme, damit das passende Profil von selbst angeht."""
import logging
import os
import re
import shlex
import threading

from .name import KENNUNG
from .system import WINDOWS

if WINDOWS:
    from .windows import programme, prozesse

log = logging.getLogger(KENNUNG)
DEUTER = {"python", "python3", "sh", "bash", "env", "java", "wine", "wine64", "wine-preloader", "wine64-preloader", "mono"}


def merkmal_aus_befehl(befehl):
    """Woran man ein Programm aus dem Startmenü später im laufenden System erkennt."""
    if WINDOWS:
        return programme.merkmal(befehl)
    steam = re.search(r"steam://(?:rungameid|run|launch)/(\d+)", befehl)
    if steam:
        return f"steam:{steam.group(1)}"
    try:
        teile = shlex.split(befehl)
    except ValueError:
        teile = befehl.split()
    while teile and (teile[0] == "env" or "=" in teile[0] and not teile[0].startswith("/")):
        teile.pop(0)
    if not teile:
        return None
    if os.path.basename(teile[0]) == "flatpak":
        kennung = next((t for t in teile[2:] if not t.startswith("-") and t.count(".") >= 2), None)
        return f"flatpak:{kennung}" if kennung else None
    if teile[0] == "waydroid":
        return None  # Läuft im Android-Container, von außen sieht man das einzelne Spiel nicht.
    kandidat = teile[0]
    if os.path.basename(kandidat) in DEUTER:
        kandidat = next((t for t in teile[1:] if not t.startswith("-")), kandidat)
    return f"prozess:{programmname(kandidat)}"


def programmname(pfad):
    """Letzter Teil des Pfads, auch bei Windows-Schreibweise aus Wine und Proton."""
    return re.split(r"[/\\]", pfad.strip())[-1].lower()


def merkmale(pid, wurzel="/proc"):
    """Alle Merkmale eines Prozesses. Leer, wenn er schon wieder weg ist."""
    try:
        with open(f"{wurzel}/{pid}/cmdline", "rb") as f:
            teile = [t.decode("utf-8", "replace") for t in f.read().split(b"\0") if t]
        with open(f"{wurzel}/{pid}/cgroup") as f:
            gruppe = f.read().strip().rsplit("/", 1)[-1]
        with open(f"{wurzel}/{pid}/comm") as f:
            kurz = f.read().strip().lower()
    except OSError:
        return frozenset()
    if not teile:
        return frozenset()  # Kernel-Threads
    m = {f"prozess:{kurz}", f"prozess:{programmname(teile[0])}"}
    if programmname(teile[0]) in DEUTER:
        weiter = next((t for t in teile[1:] if not t.startswith("-")), None)
        if weiter:
            m.add(f"prozess:{programmname(weiter)}")
    if "SteamLaunch" in teile:
        m |= {f"steam:{t[6:]}" for t in teile if t.startswith("AppId=")}
    flatpak = re.match(r"app-flatpak-(.+)-\d+\.scope$", gruppe)
    if flatpak:
        m.add("flatpak:" + flatpak.group(1).replace("\\x2d", "-"))
    return frozenset(m)


class Waechter:
    """Schaut alle paar Sekunden nach neuen Prozessen und meldet, welches Profil gelten soll."""
    TAKT = 3.0

    def __init__(self, bei_wechsel, wurzel="/proc"):
        self.bei_wechsel, self.wurzel = bei_wechsel, wurzel
        self.regeln = {}         # Merkmal -> Profil
        self._bekannt = {}       # pid -> Merkmale. Jeder Prozess wird nur zweimal gelesen.
        self._frisch = set()     # Beim ersten Blick kann ein Prozess noch das Startprogramm sein.
        self._reihenfolge = []   # Laufende Treffer, der zuletzt gestartete steht hinten.
        self._ziel = None
        self._wecker, self._ende, self._thread = threading.Event(), False, None

    def setzen(self, regeln):
        """regeln: {Profil: [{"name", "merkmal"}]}"""
        self.regeln = {r["merkmal"]: profil for profil, liste in regeln.items() for r in liste}
        if self.regeln and not self._thread:
            self._thread = threading.Thread(target=self._lauf, name="spiele", daemon=True)
            self._thread.start()
        self._wecker.set()

    def beenden(self):
        self._ende = True
        self._wecker.set()

    def schauen(self):
        """Ein Durchgang. Gibt das gewünschte Profil zurück oder None."""
        da = prozesse.laufende() if WINDOWS else {int(p) for p in os.listdir(self.wurzel) if p.isdigit()}
        self._bekannt = {p: m for p, m in self._bekannt.items() if p in da}
        neu = da - self._bekannt.keys()
        for pid in sorted(neu | self._frisch & da):
            self._bekannt[pid] = prozesse.merkmale(pid) if WINDOWS else merkmale(pid, self.wurzel)
        self._frisch = neu
        laufend = set().union(*self._bekannt.values()) & self.regeln.keys() if self._bekannt else set()
        self._reihenfolge = [m for m in self._reihenfolge if m in laufend] + sorted(laufend - set(self._reihenfolge))
        return self.regeln[self._reihenfolge[-1]] if self._reihenfolge else None

    def _lauf(self):
        while not self._ende:
            try:
                ziel = self.schauen() if self.regeln else None
            except OSError as f:
                log.warning("Prozessliste: %s", f)
                ziel = self._ziel
            if ziel != self._ziel:
                self._ziel = ziel
                self.bei_wechsel(ziel)
            self._wecker.wait(self.TAKT if self.regeln else None)
            self._wecker.clear()
