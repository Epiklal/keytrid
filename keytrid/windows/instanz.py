"""Sorgt dafür, dass die App nur einmal läuft. Ein zweiter Start holt die erste nach vorn."""
import ctypes as c
import getpass
import time

from PySide6.QtCore import QObject
from PySide6.QtNetwork import QLocalServer

from ..name import KENNUNG
from .api import kernel32, user32

LEITUNG = rf"\\.\pipe\{KENNUNG}-{getpass.getuser()}"


def rufen(nachricht):
    """Schickt der laufenden App eine Nachricht. Falsch, wenn keine läuft."""
    user32.AllowSetForegroundWindow(0xFFFFFFFF)  # Sonst dürfte sich das Fenster nicht nach vorn holen.
    for _ in range(5):
        try:
            with open(LEITUNG, "wb", buffering=0) as f:
                f.write(nachricht)
            return True
        except FileNotFoundError:
            return False
        except OSError:  # Gerade beschäftigt
            time.sleep(0.1)
    return False


def da():
    """Ob eine laufende App auf Nachrichten wartet."""
    return bool(kernel32.WaitNamedPipeW(LEITUNG, 1)) or c.get_last_error() != 2  # ERROR_FILE_NOT_FOUND


def warten(frist=10.0):
    """Wartet, bis sich die laufende App beendet hat."""
    ende = time.monotonic() + frist
    while da() and time.monotonic() < ende:
        time.sleep(0.2)
    time.sleep(0.5)  # Die Leitung schließt kurz vor dem Prozess.


class Server(QObject):
    def __init__(self, bei_wunsch):
        super().__init__()
        self._bei_wunsch, self._gaeste = bei_wunsch, []
        self._server = QLocalServer(self)
        self._server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self._server.newConnection.connect(self._neu)
        self._server.listen(LEITUNG)

    def _neu(self):
        while gast := self._server.nextPendingConnection():
            self._gaeste.append(gast)
            gast.readyRead.connect(self._lesen)
            gast.disconnected.connect(self._lesen)
        self._lesen()

    def _lesen(self):
        for gast in list(self._gaeste):
            text = bytes(gast.readAll())
            fertig = gast.state() == gast.LocalSocketState.UnconnectedState
            if text or fertig:
                self._gaeste.remove(gast)
                gast.deleteLater()
            if text:
                self._bei_wunsch(text)

    def close(self):
        self._server.close()
