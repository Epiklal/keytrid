# Keytrid

Keytrid sets up Logitech mice, keyboards, headsets and steering wheels on Linux: lighting, buttons, DPI steps, macros, equalizer and steering range.
It runs on Wayland and X11, in English and German.

*[Deutsche Fassung](README.de.md)*

![Overview with a mouse, a keyboard, a headset and a steering wheel](docs/overview.png)

Keytrid talks to the devices itself and needs neither an account nor an internet connection. The project is not affiliated with Logitech.

## What you can change

| Device | Settings |
|---|---|
| Mouse | DPI and DPI steps, polling rate, lighting, switch-off time, an action for every button |
| Keyboard | lighting per zone or per key, effects, G keys in three sets, game mode that blocks keys such as Super, time until the lighting goes off |
| Headset | equalizer, 7.1 surround through PipeWire, sidetone, switch-off time, lighting, G keys |
| Steering wheel | steering range, force, centering, damping, an action for every button, correcting the center after it has drifted |

Settings belong to a profile. If you link a profile to a game, it switches on when the game starts and off again afterwards. Macros are recorded in the
app and can be put on any button or key.

Mice and keyboards with onboard memory can also store DPI, buttons and lighting themselves. Keytrid makes a backup of the old memory
before it writes and reads the result back.

![Effects page: rainbow, wave, fire and Matrix on the keyboard, reacting to key presses](docs/effects.gif)

## Tested devices

I have tested Keytrid on a G502 Lightspeed, a G915, a G935 and a G25.

Other devices are detected by the features they report over HID++ 2.0, so many of them should work, but I could only check them with simulated devices. The
steering range and force of wheels come from the kernel driver `hid-logitech`. Damping, spring and friction need
[new-lg4ff](https://github.com/berarma/new-lg4ff). If something is wrong with your device, please open an issue with its name and what you see.

## Install

**Debian, Ubuntu, Linux Mint.** Add the package source once, updates then arrive with the system updates:

```sh
curl -fsSL https://epiklal.github.io/apt/epiklal-archive-keyring.gpg | sudo tee /usr/share/keyrings/epiklal-archive-keyring.gpg >/dev/null
curl -fsSL https://epiklal.github.io/apt/epiklal.sources | sudo tee /etc/apt/sources.list.d/epiklal.sources >/dev/null
sudo apt update && sudo apt install keytrid
```

Ubuntu 24.04 and Linux Mint have no PySide6 packages. There the installation downloads it from pypi.org into `/opt/keytrid`.

**Fedora.** Download the `.rpm` from the [releases](https://github.com/Epiklal/keytrid/releases/latest) and run `sudo dnf install ./keytrid-*.noarch.rpm`.

**Arch.**

```sh
git clone https://github.com/Epiklal/keytrid.git
cd keytrid/paket/arch && makepkg -si
```

**Anything else.** Install Python 3.10 or newer, PySide6 and python-evdev with your package manager, then run `./install.sh` from a checkout. It installs
for your user only. `./install.sh --remove` takes it away again.

On GNOME there is no tray icon unless you have the AppIndicator extension. Keytrid still runs in the background after you close the window. Start it again to get
the window back, or quit it in the settings.

## Permissions

The packages load the `uinput` module at boot and install a udev rule for the logged-in user. The rule opens the control channel of Logitech devices, `/dev/uinput` for custom buttons and macros, and the
wheel settings in `/sys`. With `./install.sh` the app offers to set this up when it finds a locked device.

It leaves out the interfaces that carry normal typing. Effects that react to typing need them, so the app asks before it adds a second rule. After that,
every program you start can read what you type on a Logitech keyboard.

Keyboards connected over Bluetooth or a Unifying receiver send typing and settings through the same channel. For those, the first rule is already enough to read
what you type.

Effects with Python code run with your user rights. Only paste code you trust.

## Writing an effect

Under *Effects*, *New code* opens an editor. The function is called up to 30 times per second for every key and returns its color:

```python
def color(key, time, presses):
    result = "red"
    for p in presses:
        ring = p.age * 14
        result = mix(result, "black", 1 - abs(key.distance(p) - ring) / 1.6)
    return result
```

This paints the keyboard red and sends a black ring outward from every key you press. The *Help* button lists everything a function can use.

## Together with other tools

Solaar writes its own values when a device wakes up. Keytrid notices this and restores your profile. Piper changes the memory in the device, which only applies
while Keytrid is not in control.

## Files

| Path | Content |
|---|---|
| `~/.config/keytrid/config.json` | profiles, macros, settings |
| `~/.config/keytrid/effekte/` | your effects, one file each |
| `~/.config/keytrid/sicherung/` | backups of the device memory |

The source code is written in German, including names and comments.

## License

[GPL-3.0-or-later](LICENSE)
