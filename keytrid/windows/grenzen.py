"""Hält den Effektprozess klein: höchstens 1 GB Speicher und Vorrang für alles andere."""
import ctypes as c
from ctypes import wintypes as w

from .api import kernel32


class _Grenzen(c.Structure):
    """JOBOBJECT_EXTENDED_LIMIT_INFORMATION"""
    _fields_ = [("ProzessZeit", c.c_int64), ("JobZeit", c.c_int64), ("LimitFlags", w.DWORD), ("Min", c.c_size_t), ("Max", c.c_size_t),
                ("Prozesse", w.DWORD), ("Kerne", c.c_size_t), ("Vorrang", w.DWORD), ("Klasse", w.DWORD), ("Zaehler", c.c_uint64 * 6),
                ("ProcessMemoryLimit", c.c_size_t), ("JobMemoryLimit", c.c_size_t), ("SpitzeProzess", c.c_size_t), ("SpitzeJob", c.c_size_t)]


def begrenzen(speicher=1 << 30):
    selbst = kernel32.GetCurrentProcess()
    kernel32.SetPriorityClass(selbst, 0x4000)  # BELOW_NORMAL_PRIORITY_CLASS
    job = kernel32.CreateJobObjectW(None, None)  # Bleibt bis zum Ende des Prozesses offen.
    grenzen = _Grenzen(LimitFlags=0x100, ProcessMemoryLimit=speicher)  # JOB_OBJECT_LIMIT_PROCESS_MEMORY
    if job and kernel32.SetInformationJobObject(job, 9, c.byref(grenzen), c.sizeof(grenzen)):
        kernel32.AssignProcessToJobObject(job, selbst)
