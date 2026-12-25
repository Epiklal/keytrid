"""Starts Keytrid on Windows without a window and checks the parts that work without a Logitech device.

    python paket/windows/starttest.py                      from the source code
    python paket/windows/starttest.py dist/Keytrid         the built program
"""
import ctypes
import os
import struct
import subprocess
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BUILT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else None
APP = [os.path.join(BUILT, "Keytrid.exe")] if BUILT else [sys.executable, "-m", "keytrid"]
HELPER = [os.path.join(BUILT, "keytrid-helper.exe"), "effektprozess"] if BUILT else [sys.executable, "-m", "keytrid.effektprozess"]
os.environ.update(APPDATA=tempfile.mkdtemp(), QT_QPA_PLATFORM="offscreen", APP_LOG="INFO",
                  PYTHONPATH=os.pathsep.join([ROOT, *filter(None, [os.environ.get("PYTHONPATH")])]))
sys.path.insert(0, ROOT)
failed = 0


def check(name, good, info=""):
    global failed
    failed += not good
    print("ok  " if good else "FAIL", name, info, flush=True)


def windows_parts():
    from keytrid.windows import api, autostart, hid, instanz, mikrofon, programme, prozesse, tasten, tippen  # noqa: F401
    sizes = {api.HIDP_CAPS: 64, api.HIDP_FELD: 72, api.INPUT: 40, api.SP_DEVICE_INTERFACE_DATA: 32, api.SP_DEVINFO_DATA: 32,
             api.RAWINPUTHEADER: 24, api.OVERLAPPED: 32, api.PROCESSENTRY32W: 568, api.RAWKEYBOARD: 16, api.HIDD_ATTRIBUTES: 12}
    check("structures have the size Windows expects", all(ctypes.sizeof(s) == n for s, n in sizes.items()),
          [(s.__name__, ctypes.sizeof(s), n) for s, n in sizes.items() if ctypes.sizeof(s) != n] or "")
    check("all HID devices can be listed", isinstance(hid.teile(), list), f"{len(hid._schnittstellen())} interfaces, {len(hid.teile())} from Logitech")
    names = {n for _, n in prozesse.laufende()}
    check("running programs are found", os.path.basename(sys.executable).lower() in names, f"{len(names)} names")
    check("start menu can be read", isinstance(programme.alle(), list), f"{len(programme.alle())} programs")
    before = autostart.an()
    autostart.setzen(True, "keytrid-test")
    on = autostart.an()
    autostart.setzen(False, "")
    check("autostart can be turned on and off", on and not autostart.an(), "" if not before else "was on before")
    keys = tasten.Tastengeber()
    keys.write(1, 194, 1)  # F24, no program reacts to it
    keys.write(1, 194, 0)
    keys.syn()
    keys.close()
    check("a key press can be sent", True)
    heard, stop = [], threading.Event()
    listener = threading.Thread(target=tippen.mitlesen, args=(0xC33E, lambda *a: heard.append(a), stop))
    listener.start()
    time.sleep(0.5)
    ready = tippen._lauscher is not None and tippen._lauscher.is_alive()
    stop.set()
    listener.join(3)
    check("typing listener starts and stops", ready and not listener.is_alive() and tippen._lauscher is None)


def helper():
    p = subprocess.Popen(HELPER, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    code = b'import statistics\ndef color(key, time, presses):\n    print("hello")\n    return "red"\n'
    p.stdin.write(b"c %d\n" % len(code) + code + b"b\n")
    p.stdin.flush()
    ready, kind = p.stdout.read(1), p.stdout.read(1)
    lamps = struct.unpack(">H", p.stdout.read(2))[0] if kind == b"B" else 0
    first = p.stdout.read(4) if lamps else b""
    p.kill()
    check("an effect runs in the helper process", ready == b"R" and kind == b"B" and lamps > 90 and first[1:] == b"\xff\0\0", f"{lamps} keys")


def app():
    log = tempfile.TemporaryFile()
    p = subprocess.Popen(APP, stdout=log, stderr=log, cwd=ROOT)
    from keytrid.windows import instanz
    end = time.time() + 60
    while not instanz.da() and p.poll() is None and time.time() < end:
        time.sleep(0.3)
    time.sleep(3)
    check("the app starts and keeps running", p.poll() is None)
    second = subprocess.run(APP, timeout=60, cwd=ROOT).returncode
    check("a second start ends and leaves the first one running", second == 0 and p.poll() is None)
    subprocess.run([*APP, "--beenden"], timeout=60, cwd=ROOT)
    try:
        code = p.wait(20)
    except subprocess.TimeoutExpired:
        p.kill()
        code = "timeout"
    check("--beenden ends it", code == 0, code)
    log.seek(0)
    text = log.read().decode("utf-8", "replace")
    check("no errors in the log", "Traceback" not in text and "Error" not in text, text[-3000:] if "Traceback" in text or "Error" in text else "")
    config = os.path.join(os.environ["APPDATA"], "Keytrid", "config.json")
    check("settings are stored in APPDATA", os.path.exists(config))


for part in (windows_parts, helper, app):
    try:
        part()
    except Exception as error:  # noqa: BLE001
        check(part.__name__, False, repr(error))
print("all good" if not failed else f"{failed} failed")
sys.exit(bool(failed))
