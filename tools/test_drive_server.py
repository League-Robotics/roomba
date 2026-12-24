#!/usr/bin/env python3
"""drive_server.py on a pretended port: however it is ended, it leaves the wheels still and the Roomba's sensor stream off.
    uv run -q --no-project --with pyserial python3 tools/test_drive_server.py
A stream left on looks like answers to roomba-eyes: a false battery, a false charger, Clean pressed by nobody (2026-12-24: a stop from
Busbot Core ended the server while it was tidying up already)."""
import os, pathlib, pty, signal, subprocess, sys, tempfile, threading, time, tty

HERE = pathlib.Path(__file__).resolve().parent
def run(end):
    with tempfile.TemporaryDirectory() as t:
        m, s = pty.openpty(); tty.setraw(s); got = bytearray(); threading.Thread(target=lambda: [got.extend(b) for b in iter(lambda: os.read(m, 256), b"")], daemon=True).start()
        prog = pathlib.Path(t) / "drive_server.py"; code = (HERE / "drive_server.py").read_text()
        for a, b in (("/dev/serial0", os.ttyname(s)), ("/run/lock/roomba-serial.lock", f"{t}/lock")): assert a in code; code = code.replace(a, b)
        prog.write_text(code); p = subprocess.Popen([sys.executable, str(prog)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        assert p.stdout.readline().strip() == "ready"; p.stdin.write("110 110\n"); time.sleep(0.2); end(p); p.wait(5); time.sleep(0.2); return bytes(got)

def quit_(p): p.stdin.write("q\n")
def term(p): p.send_signal(signal.SIGTERM)
def gone(p): p.stdin.close()
def both(first, gap):
    def f(p): first(p); time.sleep(gap); term(p)
    return f

ways = {"q": quit_, "its program is gone": gone, "SIGTERM": term} | {f"{n}, then SIGTERM {ms} ms later": both(f, ms / 1000) for n, f in (("q", quit_), ("SIGTERM", term)) for ms in (5, 20, 40)}
bad = []
for name, end in ways.items():
    b = run(end); drove = b.rfind(bytes.fromhex("91 00 6e 00 6e")); still = b.rfind(bytes.fromhex("91 00 00 00 00")); on, off = b.rfind(b"\x94"), b.rfind(b"\x96\x00")
    ok = 0 <= drove < still and 0 <= on < off and b.endswith(b"\x80"); print("ok  " if ok else "BAD ", name, "" if ok else b[-24:].hex(" ")); ok or bad.append(name)
print("ALL OK" if not bad else f"{len(bad)} BAD"); sys.exit(bool(bad))
