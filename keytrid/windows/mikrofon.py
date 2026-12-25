"""Schaltet das Standardmikrofon stumm. Eine Taste dafür kennt Windows nicht."""
import ctypes as c
import logging
from ctypes import wintypes as w

from ..name import KENNUNG
from . import com
from .api import GUID

AUFZAEHLER, I_AUFZAEHLER = "{BCDE0395-E52F-467C-8E3D-C4579291692E}", "{A95664D2-9614-4F35-A746-DE8DB63617E6}"
I_LAUTSTAERKE = "{5CDF2C82-841E-4546-9722-0CF74078229A}"


def umschalten():
    """Gibt zurück, ob das Mikrofon danach stumm ist, oder None, wenn es keins gibt."""
    com.bereit()
    try:
        with com.erzeugen(AUFZAEHLER, I_AUFZAEHLER) as alle:
            # GetDefaultAudioEndpoint: 1 = Aufnahme, 0 = das Gerät, das Programme von sich aus nehmen
            with alle.holen(4, (c.c_int, c.c_int), 1, 0) as geraet:
                with geraet.holen(3, (c.c_void_p, w.DWORD, c.c_void_p), c.byref(GUID.aus(I_LAUTSTAERKE)), 0x17, None) as regler:
                    stumm = w.BOOL()
                    regler.ruf(15, (c.c_void_p,), c.byref(stumm))
                    regler.ruf(14, (w.BOOL, c.c_void_p), not stumm.value, None)
                    return not stumm.value
    except OSError as f:
        logging.getLogger(KENNUNG).info("Mikrofon: %s", f)
        return None
