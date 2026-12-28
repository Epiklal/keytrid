"""Virtueller 7.1-Raumklang für Headsets, die selbst nur Stereo können.

Das G935 und seine Verwandten bekommen über USB nur zwei Kanäle. G HUB rechnet
den Raumklang unter Windows deshalb auf dem PC. Hier macht das PipeWire: Ein
eigener PipeWire-Prozess legt ein Ausgabegerät mit acht Kanälen an, setzt jeden
Kanal mit einer HRTF an seinen Platz im Raum und gibt das Ergebnis als Stereo
an das Headset weiter. Die Rechnung läuft in PipeWire (C), nicht in Python.
"""
import ctypes
import json
import logging
import os
import re
import shutil
import signal
import subprocess
import threading
import time

from .konfig import ORDNER
from .name import KENNUNG

log = logging.getLogger(KENNUNG)

KNOTEN = f"{KENNUNG}_raumklang_71"
# Die Antworten beider Ohren für sieben Richtungen, aus MIT KEMAR erzeugt (paket/hrir-erzeugen.py).
HRIR = (os.path.join(ORDNER, "hrir-71.wav"), os.path.join(os.path.dirname(os.path.abspath(__file__)), "daten", "hrir-71.wav"))
# Reihenfolge der Lautsprecher in der WAV, je zwei Kanäle (linkes, rechtes Ohr).
LAUTSPRECHER = ("FL", "FR", "FC", "RL", "RR", "SL", "SR")
BASS = 0.6  # Der LFE-Kanal läuft mit der Mitte zusammen und soll nicht dröhnen.


def hrir_datei():
    return next((p for p in HRIR if os.path.isfile(p)), None)


def moeglich():
    """Gibt es alles, was der Raumklang braucht? PipeWire bringt den Rest mit."""
    return bool(shutil.which("pipewire") and shutil.which("pw-dump") and shutil.which("pw-metadata") and hrir_datei())


def _pw(*befehl):
    try:
        return subprocess.run(befehl, capture_output=True, text=True, timeout=3).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def ausgaenge():
    """Alle Tonausgänge als {Name: (Hersteller-ID, Produkt-ID)}, aus pw-dump."""
    try:
        objekte = json.loads(_pw("pw-dump") or "[]")
    except ValueError:
        return {}
    geraete = {o.get("id"): o.get("info", {}).get("props", {}) for o in objekte if o.get("type") == "PipeWire:Interface:Device"}
    liste = {}
    for o in objekte:
        p = o.get("info", {}).get("props", {}) if o.get("type") == "PipeWire:Interface:Node" else {}
        if p.get("media.class") != "Audio/Sink" or "node.name" not in p:
            continue
        g = geraete.get(p.get("device.id"), {})
        try:
            liste[p["node.name"]] = (int(g.get("device.vendor.id", "0"), 16), int(g.get("device.product.id", "0"), 16))
        except ValueError:
            liste[p["node.name"]] = (0, 0)
    return liste


def headset_ausgang(pid):
    """Der Tonausgang, der zum selben USB-Gerät gehört wie der HID++-Endpunkt."""
    return next((name for name, ids in ausgaenge().items() if ids == (0x046D, pid) and name != KNOTEN), None)


def _standard(schluessel="default.audio.sink"):
    """Der Standardausgang. Mit default.configured… der, den WirePlumber sich als Wahl merkt."""
    treffer = re.search(r"value:'\{\s*\"name\"\s*:\s*\"([^\"]+)\"", _pw("pw-metadata", "0", schluessel))
    return treffer.group(1) if treffer else None


def _standard_setzen(name):
    _pw("pw-metadata", "0", "default.configured.audio.sink", json.dumps({"name": name}), "Spa:String:JSON")


def _gewaehlter_standard():
    return _standard("default.configured.audio.sink")


def _konfiguration(ziel, name):
    datei = hrir_datei()
    knoten, links = [], []
    eingang = {}
    for nr, lp in enumerate(LAUTSPRECHER):
        if lp == "FC":
            # Mitte und Bass kommen aus derselben Richtung: erst mischen, dann einmal falten.
            knoten.append(f'{{ type = builtin label = mixer name = mitte control = {{ "Gain 1" = 1.0 "Gain 2" = {BASS} }} }}')
            quelle = "mitte:Out"
        else:
            knoten.append(f"{{ type = builtin label = copy name = k{lp} }}")
            eingang[lp] = f'"k{lp}:In"'
            quelle = f"k{lp}:Out"
        for ohr, kanal in (("L", 2 * nr), ("R", 2 * nr + 1)):
            knoten.append(f'{{ type = builtin label = convolver name = f{lp}{ohr} '
                          f'config = {{ filename = "{datei}" channel = {kanal} blocksize = 128 tailsize = 1024 }} }}')
            links += [f'{{ output = "{quelle}" input = "f{lp}{ohr}:In" }}', f'{{ output = "f{lp}{ohr}:Out" input = "mix{ohr}:In {nr + 1}" }}']
    knoten += [f"{{ type = builtin label = mixer name = mix{ohr} }}" for ohr in "LR"]
    reihenfolge = ("FL", "FR", "FC", "LFE", "RL", "RR", "SL", "SR")
    eingaenge = " ".join('"mitte:In 1"' if k == "FC" else '"mitte:In 2"' if k == "LFE" else eingang[k] for k in reihenfolge)
    name = name.replace('"', "")
    zeilen = "\n          ".join
    return f"""# Von {KENNUNG} geschrieben, wird bei jedem Einschalten neu angelegt.
context.properties = {{ log.level = 2 }}
context.spa-libs = {{ audio.convert.* = audioconvert/libspa-audioconvert support.* = support/libspa-support }}
context.modules = [
  {{ name = libpipewire-module-rt flags = [ ifexists nofail ] }}
  {{ name = libpipewire-module-protocol-native }}
  {{ name = libpipewire-module-client-node }}
  {{ name = libpipewire-module-adapter }}
  {{ name = libpipewire-module-filter-chain
    args = {{
      node.description = "{name}"
      media.name = "{name}"
      filter.graph = {{
        nodes = [
          {zeilen(knoten)}
        ]
        links = [
          {zeilen(links)}
        ]
        inputs = [ {eingaenge} ]
        outputs = [ "mixL:Out" "mixR:Out" ]
      }}
      capture.props = {{
        node.name = "{KNOTEN}"
        media.class = Audio/Sink
        audio.channels = 8
        audio.position = [ FL FR FC LFE RL RR SL SR ]
      }}
      playback.props = {{
        node.name = "{KNOTEN}.ausgang"
        node.passive = true
        node.dont-reconnect = true
        audio.channels = 2
        audio.position = [ FL FR ]
        target.object = "{ziel}"
        stream.dont-remix = true
      }}
    }}
  }}
]
"""


def _mit_eltern_beenden():
    # Stürzt Keytrid ab, verschwindet auch der Raumklang, statt verwaist weiterzulaufen.
    try:
        ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, signal.SIGTERM)  # PR_SET_PDEATHSIG
    except OSError:
        pass


class Raumklang:
    """Ein- und Ausschalten des virtuellen 7.1-Ausgangs für ein Headset."""

    def __init__(self):
        self._prozess = None
        self._ziel = None
        self._vorher = None
        self._sperre = threading.Lock()

    def laeuft(self):
        return self._prozess is not None and self._prozess.poll() is None

    def setzen(self, an, pid, name):
        with self._sperre:
            if not an:
                self._aus()
                if pid is not None:
                    self._nach_absturz(headset_ausgang(pid))
                return False
            ziel = headset_ausgang(pid)
            self._nach_absturz(ziel)
            if not ziel:
                log.info("Raumklang: kein Tonausgang für das Headset gefunden")
                self._aus()
                return False
            if self.laeuft() and ziel == self._ziel:
                self._standard_halten()
                return True
            self._aus()
            return self._an(ziel, name)

    def _an(self, ziel, name):
        ordner = os.environ.get("XDG_RUNTIME_DIR") or ORDNER
        datei = os.path.join(ordner, f"{KENNUNG}-raumklang.conf")
        protokoll = os.path.join(ordner, f"{KENNUNG}-raumklang.log")
        with open(datei, "w", encoding="utf-8") as f:
            f.write(_konfiguration(ziel, name))
        try:
            with open(protokoll, "wb") as aus:
                self._prozess = subprocess.Popen(("pipewire", "-c", datei), stdin=subprocess.DEVNULL, stdout=aus, stderr=aus,
                                                 preexec_fn=_mit_eltern_beenden)
        except OSError as f:
            log.warning("Raumklang startet nicht: %s", f)
            self._prozess = None
            return False
        self._ziel = ziel
        frist = time.monotonic() + 4
        while time.monotonic() < frist:
            if not self.laeuft():
                try:
                    with open(protokoll, encoding="utf-8", errors="replace") as f:
                        fehler = f.read()[-400:]
                except OSError:
                    fehler = ""
                log.warning("Raumklang wurde beendet: %s", fehler.strip())
                self._prozess = None
                return False
            if KNOTEN in ausgaenge():
                break
            time.sleep(0.15)
        jetzt = _standard()
        self._vorher = jetzt if jetzt and jetzt != KNOTEN else ziel
        self._standard_halten()
        log.info("Raumklang an für %s", ziel)
        return True

    def _nach_absturz(self, ziel):
        # Wurde Keytrid hart beendet, merkt sich WirePlumber noch den Raumklang als
        # Standard und weicht auf irgendeinen anderen Ausgang aus. Dann zurück aufs Headset.
        if ziel and not self.laeuft() and _gewaehlter_standard() == KNOTEN:
            log.info("Raumklang: Standardausgang nach Absturz zurück auf %s", ziel)
            _standard_setzen(ziel)

    def _standard_halten(self):
        # Nur wer gerade über das Headset hört, bekommt den Raumklang als Standard.
        # Wer auf Lautsprecher umschaltet, wird nicht zurückgeholt.
        if _standard() == self._ziel:
            _standard_setzen(KNOTEN)

    def _aus(self):
        if self._prozess is None:
            return
        if _standard() in (KNOTEN, None) and (self._vorher or self._ziel):
            _standard_setzen(self._vorher or self._ziel)
        if self.laeuft():
            self._prozess.terminate()
            try:
                self._prozess.wait(2)
            except subprocess.TimeoutExpired:
                self._prozess.kill()
        log.info("Raumklang aus")
        self._prozess, self._ziel = None, None


_je_geraet = {}


def fuer(pid):
    """Ein Raumklang je USB-Gerät, auch wenn das Headset aus- und wieder angeht."""
    return _je_geraet.setdefault(pid, Raumklang())
