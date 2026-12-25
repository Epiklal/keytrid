"""Die benutzten Windows-Funktionen mit ihren Typen.

Lässt sich auch unter Linux laden, damit man die Teile ohne Windows testen kann. Aufrufen geht dort nicht.
"""
import ctypes as c
import sys
from ctypes import wintypes as w

UNGUELTIG = c.c_void_p(-1).value
GENERIC_READ, GENERIC_WRITE = 0x80000000, 0x40000000
TEILEN, VORHANDEN, UEBERLAPPT = 3, 3, 0x40000000  # FILE_SHARE_READ | WRITE, OPEN_EXISTING, FILE_FLAG_OVERLAPPED
WARTET, ENDLOS, FRIST_UM = 997, 0xFFFFFFFF, 0x102  # ERROR_IO_PENDING, INFINITE, WAIT_TIMEOUT


class GUID(c.Structure):
    _fields_ = [("a", w.DWORD), ("b", w.WORD), ("c", w.WORD), ("d", c.c_ubyte * 8)]

    @classmethod
    def aus(cls, text):
        teile = text.strip("{}").split("-")
        rest = bytes.fromhex(teile[3] + teile[4])
        return cls(int(teile[0], 16), int(teile[1], 16), int(teile[2], 16), (c.c_ubyte * 8)(*rest))


class OVERLAPPED(c.Structure):
    _fields_ = [("Internal", c.c_size_t), ("InternalHigh", c.c_size_t), ("Offset", w.DWORD), ("OffsetHigh", w.DWORD), ("hEvent", w.HANDLE)]


class SP_DEVICE_INTERFACE_DATA(c.Structure):
    _fields_ = [("cbSize", w.DWORD), ("InterfaceClassGuid", GUID), ("Flags", w.DWORD), ("Reserved", c.c_size_t)]


class SP_DEVINFO_DATA(c.Structure):
    _fields_ = [("cbSize", w.DWORD), ("ClassGuid", GUID), ("DevInst", w.DWORD), ("Reserved", c.c_size_t)]


class HIDD_ATTRIBUTES(c.Structure):
    _fields_ = [("Size", w.ULONG), ("VendorID", w.USHORT), ("ProductID", w.USHORT), ("VersionNumber", w.USHORT)]


class HIDP_CAPS(c.Structure):
    _fields_ = [("Usage", w.USHORT), ("UsagePage", w.USHORT), ("InputReportByteLength", w.USHORT), ("OutputReportByteLength", w.USHORT),
                ("FeatureReportByteLength", w.USHORT), ("Reserved", w.USHORT * 17), ("NumberLinkCollectionNodes", w.USHORT),
                ("NumberInputButtonCaps", w.USHORT), ("NumberInputValueCaps", w.USHORT), ("NumberInputDataIndices", w.USHORT),
                ("NumberOutputButtonCaps", w.USHORT), ("NumberOutputValueCaps", w.USHORT), ("NumberOutputDataIndices", w.USHORT),
                ("NumberFeatureButtonCaps", w.USHORT), ("NumberFeatureValueCaps", w.USHORT), ("NumberFeatureDataIndices", w.USHORT)]


class HIDP_FELD(c.Structure):
    """HIDP_VALUE_CAPS. HIDP_BUTTON_CAPS ist gleich groß und hat dieselben Felder, nur ohne Größe und Grenzen."""
    _fields_ = [("UsagePage", w.USHORT), ("ReportID", c.c_ubyte), ("IsAlias", c.c_ubyte), ("BitField", w.USHORT), ("LinkCollection", w.USHORT),
                ("LinkUsage", w.USHORT), ("LinkUsagePage", w.USHORT), ("IsRange", c.c_ubyte), ("IsStringRange", c.c_ubyte),
                ("IsDesignatorRange", c.c_ubyte), ("IsAbsolute", c.c_ubyte), ("HasNull", c.c_ubyte), ("Reserved", c.c_ubyte),
                ("BitSize", w.USHORT), ("ReportCount", w.USHORT), ("Reserved2", w.USHORT * 5), ("UnitsExp", w.ULONG), ("Units", w.ULONG),
                ("LogicalMin", w.LONG), ("LogicalMax", w.LONG), ("PhysicalMin", w.LONG), ("PhysicalMax", w.LONG),
                ("UsageMin", w.USHORT), ("UsageMax", w.USHORT), ("Rest", w.USHORT * 6)]


class MOUSEINPUT(c.Structure):
    _fields_ = [("dx", w.LONG), ("dy", w.LONG), ("mouseData", w.DWORD), ("dwFlags", w.DWORD), ("time", w.DWORD), ("dwExtraInfo", c.c_size_t)]


class KEYBDINPUT(c.Structure):
    _fields_ = [("wVk", w.WORD), ("wScan", w.WORD), ("dwFlags", w.DWORD), ("time", w.DWORD), ("dwExtraInfo", c.c_size_t)]


class _Eingabe(c.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT)]


class INPUT(c.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", w.DWORD), ("u", _Eingabe)]


class RAWINPUTDEVICE(c.Structure):
    _fields_ = [("usUsagePage", w.USHORT), ("usUsage", w.USHORT), ("dwFlags", w.DWORD), ("hwndTarget", w.HWND)]


class RAWINPUTHEADER(c.Structure):
    _fields_ = [("dwType", w.DWORD), ("dwSize", w.DWORD), ("hDevice", w.HANDLE), ("wParam", w.WPARAM)]


class RAWKEYBOARD(c.Structure):
    _fields_ = [("MakeCode", w.USHORT), ("Flags", w.USHORT), ("Reserved", w.USHORT), ("VKey", w.USHORT), ("Message", w.UINT),
                ("ExtraInformation", w.ULONG)]


class RAWTASTE(c.Structure):
    _fields_ = [("header", RAWINPUTHEADER), ("keyboard", RAWKEYBOARD), ("Platz", c.c_ubyte * 64)]


class PROCESSENTRY32W(c.Structure):
    _fields_ = [("dwSize", w.DWORD), ("cntUsage", w.DWORD), ("th32ProcessID", w.DWORD), ("th32DefaultHeapID", c.c_size_t),
                ("th32ModuleID", w.DWORD), ("cntThreads", w.DWORD), ("th32ParentProcessID", w.DWORD), ("pcPriClassBase", w.LONG),
                ("dwFlags", w.DWORD), ("szExeFile", w.WCHAR * 260)]


def _fehlt(name):
    def ruf(*_):
        raise OSError(f"{name} is missing in this version of Windows")
    return ruf


class _Dll:
    """Lädt eine Bibliothek und gibt ihren Funktionen die richtigen Typen."""

    def __init__(self, name, **funktionen):
        if sys.platform != "win32":
            return
        dll = c.WinDLL(name, use_last_error=True)
        for funktion, (ergebnis, *argumente) in funktionen.items():
            f = getattr(dll, funktion, None)
            if f is None:  # Fehlt eine Funktion, soll nur das ausfallen, was sie braucht.
                setattr(self, funktion, _fehlt(funktion))
                continue
            f.restype, f.argtypes = ergebnis, argumente
            setattr(self, funktion, f)


_B, _D, _H, _P, _S = w.BOOL, w.DWORD, w.HANDLE, c.c_void_p, w.LPCWSTR
_PD = c.POINTER(w.DWORD)
kernel32 = _Dll(
    "kernel32",
    CreateFileW=(_H, _S, _D, _D, _P, _D, _D, _H), CloseHandle=(_B, _H), ReadFile=(_B, _H, _P, _D, _PD, _P), WriteFile=(_B, _H, _P, _D, _PD, _P),
    CreateEventW=(_H, _P, _B, _B, _S), SetEvent=(_B, _H), GetOverlappedResult=(_B, _H, _P, _PD, _B), CancelIoEx=(_B, _H, _P),
    WaitForMultipleObjects=(_D, _D, c.POINTER(_H), _B, _D), WaitForSingleObject=(_D, _H, _D),
    CreateToolhelp32Snapshot=(_H, _D, _D), Process32FirstW=(_B, _H, _P), Process32NextW=(_B, _H, _P), OpenProcess=(_H, _D, _B, _D),
    GetApplicationUserModelId=(w.LONG, _H, _PD, w.LPWSTR), GetCurrentThreadId=(_D,), GetCurrentProcess=(_H,),
    CreateJobObjectW=(_H, _P, _S), SetInformationJobObject=(_B, _H, c.c_int, _P, _D), AssignProcessToJobObject=(_B, _H, _H),
    SetPriorityClass=(_B, _H, _D), WaitNamedPipeW=(_B, _S, _D))
user32 = _Dll(
    "user32",
    SendInput=(w.UINT, w.UINT, _P, c.c_int), SystemParametersInfoW=(_B, w.UINT, w.UINT, _P, w.UINT), AllowSetForegroundWindow=(_B, _D),
    RegisterRawInputDevices=(_B, _P, w.UINT, w.UINT), GetRawInputData=(w.UINT, _P, w.UINT, _P, c.POINTER(w.UINT), w.UINT),
    GetRawInputDeviceInfoW=(w.UINT, _H, w.UINT, _P, c.POINTER(w.UINT)),
    CreateWindowExW=(w.HWND, _D, _S, _S, _D, c.c_int, c.c_int, c.c_int, c.c_int, w.HWND, _P, _P, _P), DestroyWindow=(_B, w.HWND),
    GetMessageW=(c.c_int, _P, w.HWND, w.UINT, w.UINT), DispatchMessageW=(c.c_ssize_t, _P), PostThreadMessageW=(_B, _D, w.UINT, w.WPARAM, w.LPARAM))
setupapi = _Dll(
    "setupapi",
    SetupDiGetClassDevsW=(_H, _P, _S, w.HWND, _D), SetupDiEnumDeviceInterfaces=(_B, _H, _P, _P, _D, _P),
    SetupDiGetDeviceInterfaceDetailW=(_B, _H, _P, _P, _D, _PD, _P), SetupDiDestroyDeviceInfoList=(_B, _H))
cfgmgr32 = _Dll("cfgmgr32", CM_Get_Parent=(_D, _PD, _D, w.ULONG), CM_Get_Device_IDW=(_D, _D, w.LPWSTR, w.ULONG, w.ULONG))
_BY, _NT = c.c_ubyte, w.LONG
hid = _Dll(
    "hid",
    HidD_GetHidGuid=(None, _P), HidD_GetAttributes=(_BY, _H, _P), HidD_GetPreparsedData=(_BY, _H, c.POINTER(_P)), HidD_FreePreparsedData=(_BY, _P),
    HidD_GetProductString=(_BY, _H, _P, w.ULONG), HidD_SetNumInputBuffers=(_BY, _H, w.ULONG), HidD_GetInputReport=(_BY, _H, _P, w.ULONG),
    HidP_GetCaps=(_NT, _P, _P), HidP_GetValueCaps=(_NT, c.c_int, _P, c.POINTER(w.USHORT), _P),
    HidP_GetButtonCaps=(_NT, c.c_int, _P, c.POINTER(w.USHORT), _P),
    HidP_GetUsageValue=(_NT, c.c_int, w.USHORT, w.USHORT, w.USHORT, c.POINTER(w.ULONG), _P, _P, w.ULONG),
    HidP_GetUsages=(_NT, c.c_int, w.USHORT, w.USHORT, _P, c.POINTER(w.ULONG), _P, _P, w.ULONG))
HID_GUT = 0x00110000  # HIDP_STATUS_SUCCESS


def fehler():
    """Der letzte Windows-Fehler als OSError. Fehlende Rechte werden zu PermissionError."""
    return c.WinError(c.get_last_error())
