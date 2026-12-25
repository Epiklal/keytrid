"""Start: python3 -m keytrid [--versteckt | --effekte | --version]"""
import logging
import os
import shutil
import signal
import socket
import sys

from PySide6.QtCore import QSocketNotifier
from PySide6.QtWidgets import QApplication

from .konfig import Konfig
from .name import KENNUNG, NAME, VERSION
from .zentrale import Zentrale

SOCKEL = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or os.path.expanduser("~/.cache"), f"{KENNUNG}.sock")


def laeuft_schon(nachricht):
    """Holt eine laufende Instanz nach vorn. Wahr, wenn es eine gibt."""
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(1)
    try:
        s.connect(SOCKEL)
        s.sendall(nachricht)
        return True
    except OSError:
        return False
    finally:
        s.close()


def lauschen():
    if os.path.exists(SOCKEL):
        os.unlink(SOCKEL)
    os.makedirs(os.path.dirname(SOCKEL), exist_ok=True)
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.bind(SOCKEL)
    os.chmod(SOCKEL, 0o600)
    s.listen(4)
    s.setblocking(False)
    return s


def main():
    if "--version" in sys.argv:
        print(NAME, VERSION)
        return 0
    logging.basicConfig(level=os.environ.get("APP_LOG", "WARNING"), format="%(levelname)s %(message)s")
    versteckt = "--versteckt" in sys.argv
    effekte = "--effekte" in sys.argv
    if laeuft_schon(b"-" if versteckt else b"effekte" if effekte else b"zeigen"):
        return 0
    app = QApplication([KENNUNG])  # Unter X11 wird daraus die Fensterklasse, an der das Menü die App erkennt.
    app.setApplicationName(KENNUNG)
    app.setApplicationDisplayName(NAME)
    app.setDesktopFileName(KENNUNG)
    app.setQuitOnLastWindowClosed(False)
    from .ui import stil
    from .ui.fenster import Fenster, app_symbol
    konfig = Konfig()
    app.setStyle("Fusion")
    stil.anwenden(app, konfig.app.get("farben", {}))
    app.setWindowIcon(app_symbol())

    zentrale = Zentrale(konfig)
    start = shutil.which(KENNUNG) or os.path.expanduser(f"~/.local/bin/{KENNUNG}")
    fenster = Fenster(konfig, zentrale, start)

    server = lauschen()

    def besuch():
        try:
            c, _ = server.accept()
        except OSError:
            return
        with c:
            c.settimeout(1)
            try:
                wunsch = c.recv(16)
                if wunsch == b"effekte":
                    fenster.zeigen("effekte")
                if wunsch in (b"zeigen", b"effekte"):
                    fenster.vorholen()
            except OSError:
                pass

    horcher = QSocketNotifier(server.fileno(), QSocketNotifier.Type.Read)
    horcher.activated.connect(besuch)

    # Python verarbeitet Signale nur zwischen zwei Bytecodes. Das Socketpaar weckt Qt dafür auf.
    a, b = socket.socketpair()
    a.setblocking(False)
    b.setblocking(False)
    signal.set_wakeup_fd(b.fileno())
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(s, lambda *_: app.quit())
    wecker = QSocketNotifier(a.fileno(), QSocketNotifier.Type.Read)
    wecker.activated.connect(lambda: a.recv(64))

    zentrale.start()
    if effekte:
        fenster.zeigen("effekte")
    if not versteckt:
        fenster.show()
    code = app.exec()
    fenster.tray.hide()
    zentrale.ende()
    konfig.speichern()
    server.close()
    if os.path.exists(SOCKEL):
        os.unlink(SOCKEL)
    if fenster.neustart:
        # So wie gestartet, aber sichtbar
        os.execv(sys.executable, [sys.executable, *(a for a in sys.orig_argv[1:] if a not in ("--versteckt", "--effekte"))])
    return code


if __name__ == "__main__":
    sys.exit(main())
