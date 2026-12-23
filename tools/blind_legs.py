#!/usr/bin/env python3
"""Runs on the Pi of a Roomba whose front sensors are dead (heimdall). One short, measured move at a time.

tools/floor_drive.py copies this over and talks to it. Standard library only. Commands on stdin, one per line:
    go MM       straight, at most 300 mm (negative = back)
    turn DEG    on the spot, at most 100 degrees (positive = left)
    dock MM     forward slowly until the charger is felt, at most MM (450); then Passive mode, so that it charges
    nudge MM    the same, but a very slow small move either way, at most 40 mm: to settle on the contacts
    undock MM   the first move off the charger: straight back, at most 300 mm
    h           "I can see you and all is well": without one for 0.7 s a move stops
    beep        three warning beeps
    ir          what the three infrared receivers hear (a dock says 160 to 175)
    q           stop and leave (also on end of input)
Answers: "ready {...}", "done KIND LEFT_MM RIGHT_MM VOLTS [heard]", "stop WHY" (move ended early), "bye WHY".

Safe mode will not drive this robot forward (its cliff sensors read as a drop), so moves use Full mode, which has no
stops of its own. The stops are here: Clean pressed, a wheel hanging, a motor overloaded, a wheel not turning, the
charger, lost serial link, no heartbeat, too far, too long. Between moves it is back in Safe mode, so lifting it is safe.
If the Pi loses power in a move NOTHING stops the wheels: stay beside it.
"""
import fcntl, json, math, os, select, signal, struct, sys, termios, time

PORT = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyS0"
FAST, SLOW, CREEP, NUDGE, MM, BASE = 100, 40, 60, 30, math.pi * 72 / 508.8, 235.0
lock = os.open(os.environ.get("ROOMBA_LOCK", "/run/lock/roomba-serial.lock"), os.O_RDWR | os.O_CREAT, 0o644)      # shared with tools/cyclops_hub.py
fd = os.open(PORT, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
a = termios.tcgetattr(fd); a[0] = a[1] = a[3] = 0; a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
a[4] = a[5] = termios.B115200; termios.tcsetattr(fd, termios.TCSANOW, a)

class Bye(Exception): pass
def gone(*_): raise Bye("told to stop")
for sg in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP): signal.signal(sg, gone)
def out(s): sys.stdout.write(s + "\n"); sys.stdout.flush()
def tx(*b): os.write(fd, bytes(b))
def wheels(r, l): os.write(fd, struct.pack(">Bhh", 145, int(r), int(l)))
def halt():
    for _ in range(3): wheels(0, 0); time.sleep(0.02)
def song(*n): tx(140, 0, len(n) // 2, *n); tx(141, 0)
def read():
    termios.tcflush(fd, termios.TCIFLUSH); tx(142, 100); r = b""; e = time.time() + 0.12
    while time.time() < e and len(r) < 80:
        if select.select([fd], [], [], 0.02)[0]: r += os.read(fd, 4096)
    if len(r) != 80 or b"bat:" in r or r[40] > 3: return None
    H = lambda o: struct.unpack(">H", r[o:o + 2])[0]
    return dict(drop=r[0] >> 2 & 3, over=r[7] & 24, clean=r[11] & 1, volts=H(17) / 1000, dock=r[39], charge=r[16], mode=r[40], ir=[r[10], r[69], r[70]], l=H(52), r=H(54))
def read_ok():
    for _ in range(5):
        s = read()
        if s: return s
    raise Bye("no answer from the robot (asleep? press Clean)")
diff = lambda b, a: ((b - a + 32768) & 65535) - 32768

def own():
    """The port is this program's until it ends. The number in the file is whom the hub's stop ends."""
    end = time.time() + 5
    while True:
        try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB); break
        except BlockingIOError:
            if time.time() > end: sys.exit(print("bye another program has the robot", flush=True))
            time.sleep(0.05)
    os.ftruncate(lock, 0); os.pwrite(lock, b"%d\n" % os.getpid(), 0)

beat = 0.0; inbuf = b""; todo = []
def listen(wait=0.0):
    global beat, inbuf
    if not select.select([0], [], [], wait)[0]: return
    c = os.read(0, 4096)
    if not c: raise Bye("the driver went away")
    inbuf += c; *lines, inbuf = inbuf.split(b"\n")
    for w in (x.decode().split() for x in lines):
        if w == ["h"]: beat = time.time()
        elif w == ["q"]: raise Bye("done")
        elif w: todo.append(w)

def move(kind, amount):
    if kind == "undock": amount = -abs(amount)
    line = kind != "turn"; lim = {"turn": 100, "dock": 450, "nudge": 40}.get(kind, 300); amount = max(-lim, min(lim, amount)); heard = []
    goal = abs(amount) if line else math.radians(abs(amount)) * BASE / 2     # mm each wheel rolls
    way = 1 if amount > 0 else -1; sr, sl = (way, way) if line else (way, -way)
    tx(132); time.sleep(0.05); s = read_ok()
    if s["mode"] != 3: return out(f"stop would not enter Full mode ({s['mode']})")
    l0, r0, t0, miss, why = s["l"], s["r"], time.time(), 0, None; best, best_t = 0.0, time.time()
    home = kind in ("dock", "nudge")
    try:
        while True:
            listen(); s = read(); t = time.time() - t0
            if not s:
                miss += 1
                if miss >= 3: raise Bye("lost the serial link in a move")
                continue
            miss = 0; l, r = diff(s["l"], l0) * MM * sl, diff(s["r"], r0) * MM * sr; far = (l + r) / 2
            if far > best + 4: best, best_t = far, time.time()
            if s["clean"]: raise Bye("Clean pressed")
            if s["drop"]: raise Bye("wheel hanging or robot lifted")
            if any(s["ir"]) and (not heard or heard[-1][1:] != s["ir"]): heard.append([round(far if line else math.degrees(way * far * 2 / BASE)), *s["ir"]])
            if home and s["dock"] & 2: break
            why = ("motor overloaded" if s["over"] else "touching the charger" if s["dock"] and kind != "undock" else "left Full mode" if s["mode"] != 3 else
                   "no heartbeat" if time.time() - beat > 0.7 else "a wheel is not turning" if t > 1 and min(l, r) < 15 and goal > 20 else
                   "wheels disagree" if abs(l - r) > 40 else "up against something" if time.time() - best_t > 0.8 else "too long" if t > (10 if kind == "dock" else 6) else
                   "no charger there" if kind == "dock" and far >= goal else None)
            if why or far >= goal: break
            v = CREEP if kind == "dock" else NUDGE if kind == "nudge" else 20 if kind == "turn" and goal - far < 12 else SLOW if goal - far < 25 else FAST; trim = max(-15, min(15, 2 * (l - r)))
            wheels(sr * (v + trim), sl * (v - trim)); time.sleep(0.02)
    finally: halt()
    if home:                                                                         # the robot reports the charger late: stand still and wait for it
        end = time.time() + 1.5; s = read_ok()
        while not s["dock"] & 2 and time.time() < end: time.sleep(0.05); s = read_ok()
        if s["dock"] & 2:
            tx(128); time.sleep(4); s = read_ok()                                    # Passive: only then does it charge
            why = None if s["dock"] & 2 else "felt the charger, then lost it"
        else: why = why or "no charger there"
        if why: tx(131)
    else: time.sleep(0.25); s = read_ok(); tx(131)
    l, r = diff(s["l"], l0) * MM, diff(s["r"], r0) * MM
    more = " " + json.dumps(heard, separators=(",", ":")) if heard else ""
    out(f"stop {why}; {l:.0f} {r:.0f}{more}" if why else f"done {kind} {l:.1f} {r:.1f} {s['volts']:.2f}{more}")
    if home and not why: raise Bye(f"docked, charging state {s['charge']}")

own(); why = "?"
try:
    for _ in range(6): tx(128); time.sleep(0.1)
    s = read_ok()
    if s["drop"]: raise Bye("a wheel is hanging")
    if not s["dock"]: tx(131); time.sleep(0.1)
    out("ready " + json.dumps(s))
    while True:
        listen(0.05); s = read_ok()
        if s["clean"]: raise Bye("Clean pressed")
        if s["drop"]: raise Bye("wheel hanging or robot lifted")
        if s["mode"] < 2 and not s["dock"]: tx(131)                                 # in Safe mode it would not charge
        if todo:
            w = todo.pop(0)
            if w == ["beep"]:
                for _ in range(3): song(84, 12); time.sleep(0.6)
                out("done beep 0 0 0")
            elif w == ["ir"]:                                                        # what the infrared receivers hear in 1.5 s
                got = [set(), set(), set()]; end = time.time() + 1.5
                while time.time() < end: [g.add(v) for g, v in zip(got, read_ok()["ir"]) if v]; time.sleep(0.03)
                out("done ir omni,left,right " + json.dumps([sorted(g) for g in got], separators=(",", ":")))
            elif s["dock"] and w[0] not in ("undock", "nudge"): out("stop on the charger: undock first")
            elif w[0] in ("go", "turn", "dock", "nudge", "undock") and len(w) == 2: move(w[0], float(w[1]))
            else: out("stop unknown command")
except Bye as e: why = str(e)
except Exception as e: why = repr(e)
finally:
    halt(); tx(128); time.sleep(0.1); tx(173)
    try: out("bye " + why)
    except Exception: pass
