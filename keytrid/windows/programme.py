"""Das Startmenü: Programme auflisten, starten und später im laufenden System wiedererkennen."""
import ctypes as c
import logging
import os
import re
import subprocess
import threading
from ctypes import wintypes as w

from ..name import KENNUNG
from ..system import OHNE_FENSTER
from . import com
from .api import GUID

log = logging.getLogger(KENNUNG)
VERKNUEPFUNG, I_VERKNUEPFUNG = "{00021401-0000-0000-C000-000000000046}", "{000214F9-0000-0000-C000-000000000046}"
I_DATEI = "{0000010b-0000-0000-C000-000000000046}"
APPS, AUFZAEHLEN = "{1e87508d-89c2-42f0-8a7e-645a0f50ca58}", "{94f60519-2850-4924-aa5a-d15e84868039}"
I_EINTRAG, I_EINTRAEGE = "{43826d1e-e718-42ee-bc55-a1e261c37bfe}", "{70629033-e363-4a28-a567-0db78006e6d7}"
APPORDNER = "shell:AppsFolder\\"
# Diese laufen immer oder für alles Mögliche, daran erkennt man kein bestimmtes Programm.
UNBRAUCHBAR = {"explorer.exe", "cmd.exe", "powershell.exe", "pwsh.exe", "rundll32.exe", "msiexec.exe", "conhost.exe", "svchost.exe",
               "python.exe", "pythonw.exe", "java.exe", "javaw.exe", "wscript.exe", "mmc.exe"}
ENTFERNEN = re.compile(r"uninstall|deinstall|entfernen", re.IGNORECASE)


# Startmenü ------------------------------------------------------------------------------


def verknuepfung(pfad):
    """(Ziel, Argumente) einer .lnk-Datei, leer, wenn sie auf nichts Startbares zeigt."""
    try:
        with com.erzeugen(VERKNUEPFUNG, I_VERKNUEPFUNG) as link:
            with link.als(I_DATEI) as datei:
                datei.ruf(5, (w.LPCWSTR, w.DWORD), pfad, 0)
            ziel, argumente = c.create_unicode_buffer(1024), c.create_unicode_buffer(4096)
            link.ruf(3, (w.LPWSTR, c.c_int, c.c_void_p, w.DWORD), ziel, 1024, None, 0)
            link.ruf(10, (w.LPWSTR, c.c_int), argumente, 4096)
            return os.path.expandvars(ziel.value), argumente.value
    except OSError as f:
        log.info("Verknüpfung %s: %s", pfad, f)
        return "", ""


def adresse(pfad):
    """Ziel einer .url-Datei, so legt Steam seine Spiele ins Startmenü."""
    try:
        with open(pfad, encoding="utf-8", errors="replace") as f:
            return next((z.strip()[4:] for z in f if z.upper().startswith("URL=")), "")
    except OSError:
        return ""


def _apps():
    """Apps aus dem Microsoft Store als (Name, Kennung). Im Startmenü liegen sie nicht als Datei."""
    ordner, gefunden = c.c_void_p(), []
    try:
        ergebnis = c.windll.shell32.SHGetKnownFolderItem(c.byref(GUID.aus(APPS)), 0, None, c.byref(GUID.aus(I_EINTRAG)), c.byref(ordner))
        if ergebnis or not ordner.value:
            return []
        with com.Objekt(ordner) as o, o.holen(3, (c.c_void_p,) * 3, None, c.byref(GUID.aus(AUFZAEHLEN)), c.byref(GUID.aus(I_EINTRAEGE))) as liste:
            while True:
                eintrag = c.c_void_p()
                if liste.ruf(3, (w.ULONG, c.c_void_p, c.c_void_p), 1, c.byref(eintrag), None) != 0 or not eintrag.value:
                    return gefunden
                with com.Objekt(eintrag) as e:
                    texte = []
                    for form in (0, 0x80018001):  # Anzeigename und Kennung innerhalb des Ordners
                        text = c.c_void_p()
                        e.ruf(5, (w.DWORD, c.c_void_p), form, c.byref(text))
                        texte.append(c.wstring_at(text.value))
                        c.windll.ole32.CoTaskMemFree(text)
                if "!" in texte[1]:  # Nur Store-Apps haben ein ! in der Kennung, der Rest steht schon als Datei da.
                    gefunden.append(tuple(texte))
    except (OSError, AttributeError) as f:
        log.info("Apps: %s", f)
        return gefunden


def alle():
    """Installierte Programme als [(Name, Befehl)]."""
    com.bereit()
    gefunden = {}
    for basis in ("APPDATA", "PROGRAMDATA"):
        wurzel = os.path.join(os.environ.get(basis, ""), "Microsoft", "Windows", "Start Menu", "Programs")
        for ordner, _unter, dateien in os.walk(wurzel):
            for datei in dateien:
                (name, endung), pfad = os.path.splitext(datei), os.path.join(ordner, datei)
                if ENTFERNEN.search(name) or name in gefunden:
                    continue
                if endung.lower() == ".lnk":
                    ziel = verknuepfung(pfad)[0]
                    if not ziel or ziel.lower().endswith((".exe", ".bat", ".cmd")):  # Handbücher und Webseiten weglassen
                        gefunden[name] = f'"{pfad}"'
                elif endung.lower() == ".url" and not adresse(pfad).lower().startswith(("http", "file:")):
                    gefunden[name] = adresse(pfad)
    for name, kennung in _apps():
        gefunden.setdefault(name, APPORDNER + kennung)
    return sorted((x for x in gefunden.items() if x[1]), key=lambda x: x[0].lower())


# Wiedererkennen und Starten ---------------------------------------------------------------


def zerlegen(befehl):
    """Trennt einen Befehl in Programm und Argumente. Backslashes bleiben stehen, anders als bei shlex."""
    befehl = befehl.strip()
    if befehl.startswith('"'):
        datei, _, rest = befehl[1:].partition('"')
        return datei, rest.strip()
    if "://" in befehl or befehl.lower().startswith("shell:") or os.path.exists(befehl):
        return befehl, ""
    datei, _, rest = befehl.partition(" ")
    return datei, rest.strip()


def merkmal(befehl):
    """Woran man das Programm später erkennt, passend zu `prozesse.merkmale`. None, wenn das nicht geht."""
    steam = re.search(r"steam://(?:rungameid|run|launch)/(\d+)", befehl) or re.search(r"steam\.exe.*-applaunch\s+(\d+)", befehl, re.IGNORECASE)
    if steam:
        return f"steam:{steam.group(1)}"
    if befehl.lower().startswith(APPORDNER.lower()):
        return "app:" + befehl[len(APPORDNER):].lower()
    datei, argumente = zerlegen(befehl)
    if datei.lower().endswith(".lnk"):
        com.bereit()
        ziel, argumente = verknuepfung(datei)
        return merkmal(f'"{ziel}" {argumente}') if ziel and not ziel.lower().endswith(".lnk") else None
    if datei.lower().endswith(".url"):
        ziel = adresse(datei)
        return merkmal(ziel) if ziel and not ziel.lower().endswith(".url") else None
    # Discord und andere starten über einen Updater, der das eigentliche Programm nennt.
    echt = re.search(r'--processStart[ =]"?([^" ]+\.exe)', argumente, re.IGNORECASE)
    name = re.split(r"[/\\]", echt.group(1) if echt else datei)[-1].lower()
    if not name or "://" in datei:
        return None
    name = name if "." in name else name + ".exe"
    return None if name in UNBRAUCHBAR else f"prozess:{name}"


def starten(befehl):
    """Startet, was man auch unter „Ausführen“ eintippen kann: Programme, Verknüpfungen, Adressen, Befehle."""
    def lauf():
        com.bereit()
        heim, (datei, argumente) = os.path.expanduser("~"), zerlegen(befehl)
        try:
            os.startfile(datei, "open", argumente, heim)
        except OSError:
            # Kein Programm, vielleicht ein Befehl der Eingabeaufforderung.
            subprocess.Popen(befehl, shell=True, cwd=heim, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             **OHNE_FENSTER)
    # Windows braucht dafür manchmal Sekunden, so lange darf der Lesethread nicht stehen.
    threading.Thread(target=lauf, name="starten", daemon=True).start()
