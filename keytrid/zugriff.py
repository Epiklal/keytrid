"""udev-Regeln, damit die App ohne root an die Geräte kommt.

Die Regel „geraete“ gehört zum Paket. Sie lässt die Schnittstellen aus, über die Tastaturen normale
Tastendrücke melden. „tippen“ erlaubt genau das und wird nur eingerichtet, wenn jemand es will.

Ausgeben für den Paketbau: python3 -m keytrid.zugriff geraete
"""
import os
import sys

from .name import KENNUNG, NAME

RADRECHTE = ("cd /sys%p && for f in range combine_pedals gain autocenter spring_level damper_level friction_level; "
             "do [ -f $$f ] && chmod a+w $$f; done; true")
REGELN = {
    "geraete": f'''# {NAME}: Logitech-Geräte ohne root einstellen
ACTION=="remove", GOTO="ende"

# Steuerkanal der Geräte. Tastatur- (01) und Mausschnittstellen (02) bleiben gesperrt, dort laufen normale Eingaben.
SUBSYSTEM!="hidraw", GOTO="kein_hidraw"
ATTRS{{bInterfaceProtocol}}=="01", GOTO="ende"
ATTRS{{bInterfaceProtocol}}=="02", GOTO="ende"
# Für jedes Funkgerät legt der Kernel unter dem Empfänger einen eigenen Knoten an, auch dort laufen normale Eingaben.
DEVPATH=="*:046D:*/*:046D:*", GOTO="ende"
KERNELS=="*:046D:*.*", TAG+="uaccess"
GOTO="ende"
LABEL="kein_hidraw"

# Virtuelle Tastatur für eigene Tastenbelegungen und Makros
SUBSYSTEM=="misc", KERNEL=="uinput", TAG+="uaccess", OPTIONS+="static_node=uinput"

# Lenkwinkel, Kraft und Dämpfung von Lenkrädern
SUBSYSTEM=="hid", KERNEL=="0003:046D:*", DRIVER=="logitech|logitech-hidpp-device", RUN+="/bin/sh -c '{RADRECHTE}'"
LABEL="ende"
''',
    "tippen": f'''# {NAME}: Tastendrücke von Logitech-Tastaturen lesen, für Effekte beim Tippen
# Damit können alle Programme des angemeldeten Benutzers mitlesen, was auf diesen Tastaturen getippt wird.
ACTION!="remove", SUBSYSTEM=="input", KERNEL=="event*", ENV{{ID_INPUT_KEYBOARD}}=="1", KERNELS=="*:046D:*.*", TAG+="uaccess"
''',
}
ORDNER = ("/etc/udev/rules.d", "/run/udev/rules.d", "/usr/local/lib/udev/rules.d", "/usr/lib/udev/rules.d", "/lib/udev/rules.d")


def dateiname(art):
    # Vor 73-seat-late.rules, dort vergibt systemd die Rechte.
    return f"70-{KENNUNG}.rules" if art == "geraete" else f"70-{KENNUNG}-{art}.rules"


def installiert(art):
    return any(os.path.exists(os.path.join(o, dateiname(art))) for o in ORDNER)


def befehl(art):
    """Richtet eine Regel mit Passwortabfrage ein und wendet sie sofort an."""
    skript = ('umask 022; printf %s "$1" > "/etc/udev/rules.d/$2" && { modprobe -q uinput; echo uinput > /etc/modules-load.d/$3.conf; } '
              '&& udevadm control --reload-rules && '
              "udevadm trigger --action=change --subsystem-match=hidraw --subsystem-match=misc --subsystem-match=hid --subsystem-match=input")
    return ["pkexec", "/bin/sh", "-c", skript, "sh", REGELN[art], dateiname(art), KENNUNG]


if __name__ == "__main__":
    sys.stdout.write(REGELN[sys.argv[1]])
