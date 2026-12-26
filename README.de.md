# Keytrid

Keytrid stellt Mäuse, Tastaturen, Headsets und Lenkräder von Logitech unter Linux und Windows ein: Licht, Tasten, DPI-Stufen, Makros, Equalizer und Lenkwinkel.
Es läuft unter Wayland, X11 und Windows 10 oder 11, auf Deutsch und Englisch.

*[English version](README.md)*

![Übersicht mit Maus, Tastatur, Headset und Lenkrad](docs/overview.png)

Keytrid spricht selbst mit den Geräten und braucht weder ein Konto noch Internet. Das Projekt hat nichts mit der Firma Logitech zu tun.

## Was sich einstellen lässt

| Gerät | Einstellungen |
|---|---|
| Maus | DPI und DPI-Stufen, Abtastrate, Licht, eine Aktion für jede Taste |
| Tastatur | Licht je Zone oder je Taste, Effekte, G-Tasten mit drei Belegungen, Spielmodus, der Tasten wie Super sperrt |
| Headset | Equalizer, Nebenton, Abschaltzeit, Licht, G-Tasten |
| Lenkrad | Lenkwinkel, Kraft, Rückstellung, Dämpfung, eine Aktion für jeden Knopf, verrutschte Mitte korrigieren |

Die Einstellungen gehören zu einem Profil. Verknüpfst du ein Profil mit einem Spiel, geht es beim Start des Spiels an und danach wieder aus. Makros nimmst du
in der App auf und legst sie auf eine beliebige Taste.

Mäuse und Tastaturen mit eigenem Speicher können DPI, Tasten und Licht auch selbst behalten. Vor dem Schreiben sichert Keytrid den alten Speicher, danach liest es
das Ergebnis zurück.

![Effektseite: Regenbogen, Welle, Feuer und Matrix auf der Tastatur, mit Reaktion auf Tastendrücke](docs/effects.gif)

## Getestete Geräte

Getestet habe ich Keytrid an einer G502 Lightspeed, einer G915, einem G935 und einem G25, alles unter Linux. Die Windows-Version ist neu. Jeder Build startet,
installiert und entfernt sie auf einem Windows-Rechner ohne Geräte. Mit Geräten lief sie nur in Wine: G502, G915 und G935 haben auf Abfragen geantwortet, das Lenkrad war nachgebaut.

Andere Geräte erkennt Keytrid an den Funktionen, die sie über HID++ 2.0 melden. Viele sollten also gehen, prüfen konnte ich sie aber nur mit nachgebauten Geräten.
Lenkwinkel und Kraft von Lenkrädern kommen vom Kernel-Treiber `hid-logitech`. Für Dämpfung, Feder und Reibung braucht es
[new-lg4ff](https://github.com/berarma/new-lg4ff). Stimmt bei deinem Gerät etwas nicht, öffne bitte ein Issue mit dem Namen des Geräts und was du siehst.

## Installieren

**Debian, Ubuntu, Linux Mint.** Einmal die Paketquelle eintragen, danach kommen Updates mit den System-Updates:

```sh
curl -fsSL https://epiklal.github.io/apt/epiklal-archive-keyring.gpg | sudo tee /usr/share/keyrings/epiklal-archive-keyring.gpg >/dev/null
curl -fsSL https://epiklal.github.io/apt/epiklal.sources | sudo tee /etc/apt/sources.list.d/epiklal.sources >/dev/null
sudo apt update && sudo apt install keytrid
```

Ubuntu 24.04 und Linux Mint haben keine Pakete für PySide6. Dort lädt die Installation es von pypi.org nach `/opt/keytrid`.

**Fedora.** Die `.rpm` aus den [Releases](https://github.com/Epiklal/keytrid/releases/latest) laden und `sudo dnf install ./keytrid-*.noarch.rpm` ausführen.

**Arch.**

```sh
git clone https://github.com/Epiklal/keytrid.git
cd keytrid/paket/arch && makepkg -si
```

**Windows 10 und 11.** `Keytrid-VERSION-setup.exe` aus den [Releases](https://github.com/Epiklal/keytrid/releases/latest) laden und starten. Das installiert nur für deinen
Benutzer und braucht keine Administratorrechte. Die Datei ist nicht signiert, deshalb warnt Windows beim ersten Mal. Mit *Weitere Informationen* und *Trotzdem
ausführen* geht es weiter.

**Alles andere.** Python ab 3.10, PySide6 und python-evdev mit der Paketverwaltung installieren, dann im Checkout `./install.sh` ausführen. Das installiert nur für
deinen Benutzer. `./install.sh --remove` entfernt es wieder.

GNOME zeigt ohne die Erweiterung AppIndicator kein Symbol in der Leiste. Keytrid läuft nach dem Schließen des Fensters trotzdem weiter. Starte es noch einmal, um das
Fenster zurückzuholen, oder beende es in den Einstellungen.

## Was unter Windows anders ist

Beende G HUB, bevor du Keytrid benutzt. Beide stellen dieselben Geräte ein und überschreiben sich gegenseitig. Läuft G HUB noch, zeigt Keytrid einen Hinweis.

Tasten und Makros gehen über `SendInput`. Manche Spiele mit Anti-Cheat ignorieren das, und Fenster mit Administratorrechten bekommen davon nichts mit.

Lenkwinkel und Rückstellung stellt Keytrid am Lenkrad selbst ein. Hat Windows keinen Treiber für ein G25, G27, G29, Driving Force GT oder Driving Force Pro, schaltet
Keytrid es auch aus dem Modus mit 200 Grad heraus. Für Force Feedback in Spielen braucht es weiter den Treiber von Logitech. Drei Dinge fehlen, weil sie am
Linux-Treiber hängen: die Mitte verschieben, die Hilfe für den Rückwärtsgang des G25 und die Regler für Dämpfung, Feder und Reibung.

## Zugriffsrechte

Dieser Abschnitt gilt für Linux. Unter Windows ist nichts einzurichten.


Die Pakete laden beim Hochfahren das Modul `uinput` und legen eine udev-Regel für den angemeldeten Benutzer an. Die Regel öffnet den Steuerkanal von Logitech-Geräten, `/dev/uinput` für eigene Tasten und Makros und die
Lenkrad-Werte in `/sys`. Nach `./install.sh` bietet die App das selbst an, sobald sie ein gesperrtes Gerät findet.

Die Schnittstellen, über die normales Tippen läuft, lässt sie aus. Effekte, die auf Tippen reagieren, brauchen sie aber. Deshalb fragt die App, bevor sie eine
zweite Regel anlegt. Danach kann jedes Programm, das du startest, mitlesen, was du auf einer Logitech-Tastatur tippst.

Bei Tastaturen, die über Bluetooth oder einen Unifying-Empfänger verbunden sind, kommen Tippen und Einstellungen über denselben Kanal. Dort reicht zum Mitlesen
schon die erste Regel.

Effekte mit Python-Code laufen mit deinen Benutzerrechten. Füge nur Code ein, dem du vertraust.

## Einen Effekt schreiben

Unter *Effekte* öffnet *Neuer Code* einen Editor. Die Funktion wird bis zu 30-mal pro Sekunde für jede Taste aufgerufen und gibt deren Farbe zurück:

```python
def farbe(taste, zeit, druecke):
    ergebnis = "rot"
    for d in druecke:
        ring = d.alter * 14
        ergebnis = mischen(ergebnis, "schwarz", 1 - abs(taste.abstand(d) - ring) / 1.6)
    return ergebnis
```

Damit leuchtet die Tastatur rot, und von jeder gedrückten Taste läuft ein schwarzer Ring nach außen. Der Knopf *Hilfe* zeigt alles, was eine Funktion benutzen kann.

## Zusammen mit anderen Programmen

Solaar schreibt beim Aufwachen eines Geräts eigene Werte. Keytrid merkt das und stellt dein Profil wieder her. Piper ändert den Speicher im Gerät, der gilt nur, solange
Keytrid nicht steuert.

## Dateien

| Pfad | Inhalt |
|---|---|
| `~/.config/keytrid/config.json` | Profile, Makros, Einstellungen |
| `~/.config/keytrid/effekte/` | deine Effekte, je eine Datei |
| `~/.config/keytrid/sicherung/` | Sicherungen des Gerätespeichers |

Unter Windows liegt der Ordner in `%APPDATA%\Keytrid`.

## Lizenz

[GPL-3.0-or-later](LICENSE)
