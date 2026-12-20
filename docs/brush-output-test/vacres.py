#!/usr/bin/env python3
"""Bench test on the Pi: ET5410 load on the Roomba's vacuum output.
    probe            load input off; brush forward at rising duty; what does the load see?
    sweep A1 A2 ...  brush forward at 100 %; load steps through these currents (A)
Forward (default direction) only. Everything is switched off at exit."""
import fcntl, struct, sys, time
import serial

LOAD = "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0"
lock = open("/run/lock/roomba-serial.lock", "w"); fcntl.flock(lock, fcntl.LOCK_EX)
rb = serial.Serial("/dev/serial0", 115200, timeout=0.2)
ld = serial.Serial(); ld.port, ld.baudrate, ld.timeout, ld.dtr, ld.rts = LOAD, 115200, 1.5, False, False
ld.open(); time.sleep(0.3)

def lask(q):
    ld.reset_input_buffer(); ld.write((q + "\n").encode()); return ld.readline().decode(errors="replace").strip()
def lnum(q): return float(lask(q).lstrip("R").strip())
def rq(pid, fmt):
    n = struct.calcsize(">" + fmt)
    for _ in range(3):
        rb.reset_input_buffer(); rb.write(bytes([142, pid])); b = rb.read(n)
        if len(b) == n: return struct.unpack(">" + fmt, b)[0]
    return None
def robot():
    return dict(mode=rq(35, "B"), batt_mv=rq(22, "H"), batt_ma=rq(23, "h"), brush_ma=rq(56, "h"), overcur=rq(14, "B"), bumps=rq(7, "B"))
def load(n=3):
    v = [lnum("MEAS:VOLT?") for _ in range(n)]; a = [lnum("MEAS:CURR?") for _ in range(n)]
    return sum(v) / n, sum(a) / n
def off():
    rb.write(bytes([144, 0, 0, 0])); rb.write(bytes([138, 0]))

try:
    print("load:", lask("CH:SW OFF"), lask("CH:SW?"), lask("CH:MODE?"))
    rb.write(bytes([128])); time.sleep(0.1); rb.write(bytes([131])); time.sleep(0.2); off(); time.sleep(0.2)
    r = robot(); print("robot idle:", r, "load V,A: %.2f %.3f" % load(), flush=True)
    if r["mode"] is None: sys.exit("robot does not answer (asleep?)")
    if r["mode"] != 2: sys.exit("robot did not go to Safe mode")
    if sys.argv[1] == "probe":
        for what, cmd in [("pwm 32 (25%)", [144, 0, 0, 32]), ("pwm 64 (50%)", [144, 0, 0, 64]), ("pwm 96 (75%)", [144, 0, 0, 96]),
                          ("pwm 127", [144, 0, 0, 127]), ("motors on, 100%", [138, 2])]:
            off(); time.sleep(0.2); rb.write(bytes(cmd)); time.sleep(1.0)
            r = robot(); v, a = load()
            print(f"{what}: load {v:.2f} V {a:.3f} A  robot {r}", flush=True)
            if r["brush_ma"] is not None and abs(r["brush_ma"]) > 300:
                print("brush current with the load off: wired backwards or shorted; stopping"); break
            if r["mode"] != 2: print("left Safe mode; stopping"); break
    else:
        print("mode:", lask("CH:MODE CR"), lask("CH:MODE?"))
        rb.write(bytes([138, 2])); time.sleep(1.0)
        print("ohm_set,ohm_back,load_v,load_a,batt_v,batt_ma,overcur,off_v")
        for ohm in [float(x) for x in sys.argv[2:]]:
            lask(f"RESI:CR {ohm:.1f}"); back = lask("RESI:CR?"); lask("CH:SW ON"); time.sleep(1.5)
            v, a = load(); r = robot(); lask("CH:SW OFF"); time.sleep(0.7); v0, _ = load(1)
            print(f"{ohm},{back},{v:.2f},{a:.3f},{(r['batt_mv'] or 0) / 1000:.2f},{r['batt_ma']},{r['overcur']},{v0:.2f}", flush=True)
            if r["mode"] != 2: print("# left Safe mode"); break
finally:
    try: print("load off:", lask("CH:SW OFF"), lask("CH:MODE CC"), lask("CH:MODE?"), "restore:", lask("CURR:CC 2.00"), lask("CURR:CC?"), lask("CH:SW?"))
    finally:
        off(); time.sleep(0.05); rb.write(bytes([128]))
