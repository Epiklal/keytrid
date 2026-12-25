"""Das Nötigste, um COM-Objekte über ctypes zu benutzen."""
import ctypes as c

from .api import GUID


def bereit():
    """Muss jeder Thread einmal rufen, bevor er COM benutzt. Noch einmal schadet nicht."""
    c.windll.ole32.CoInitializeEx(None, 2)  # COINIT_APARTMENTTHREADED


class Objekt:
    """Ein COM-Zeiger. `ruf(Nummer in der Methodentabelle, Typen, Werte)` wirft OSError, wenn es nicht klappt."""

    def __init__(self, zeiger):
        self.zeiger = zeiger

    def ruf(self, nummer, typen, *werte):
        tabelle = c.cast(self.zeiger, c.POINTER(c.POINTER(c.c_void_p)))[0]
        ergebnis = c.WINFUNCTYPE(c.c_long, c.c_void_p, *typen)(tabelle[nummer])(self.zeiger, *werte)
        if ergebnis < 0:
            raise OSError(f"HRESULT {ergebnis & 0xFFFFFFFF:#010x}")
        return ergebnis

    def holen(self, nummer, typen, *werte):
        """Ruft eine Methode, deren letztes Argument ein neues Objekt liefert."""
        neu = c.c_void_p()
        self.ruf(nummer, (*typen, c.c_void_p), *werte, c.byref(neu))
        if not neu.value:
            raise OSError("no object")
        return Objekt(neu)

    def als(self, iid):
        return self.holen(0, (c.c_void_p,), c.byref(GUID.aus(iid)))

    def __enter__(self):
        return self

    def __exit__(self, *_):
        if self.zeiger:
            tabelle = c.cast(self.zeiger, c.POINTER(c.POINTER(c.c_void_p)))[0]
            c.WINFUNCTYPE(c.c_ulong, c.c_void_p)(tabelle[2])(self.zeiger)  # Release
            self.zeiger = None


def erzeugen(klasse, iid):
    neu = c.c_void_p()
    ergebnis = c.windll.ole32.CoCreateInstance(c.byref(GUID.aus(klasse)), None, 0x17, c.byref(GUID.aus(iid)), c.byref(neu)) & 0xFFFFFFFF
    if ergebnis & 0x80000000 or not neu.value:
        raise OSError(f"HRESULT {ergebnis:#010x}")
    return Objekt(neu)
