#!/usr/bin/env python3
"""Runs on the Pi (installed as roomba-drive-server). Drives the Create 2 from
commands on stdin and streams its sensors on stdout.

Commands, one per line:
    R L        wheel speeds, mm/s (-500..500), right then left (Safe mode)
    seek       Seek Dock: the robot finds the dock by its IR beams (Passive)
    safe       back to Safe mode (after seek, or after a bump stop)
    m M S V    cleaning-motor outputs, PWM duty -127..127: M main brush,
               S side brush (both reversible), V vacuum (0..127 only).
               All three are off at start, after seek/safe, and at exit.
    raw B ...  send these Open Interface bytes as they are (songs, LEDs, ...)
    q          stop, Passive mode, exit (also on end of input)

If wheel commands stop for WATCHDOG seconds the wheels are stopped, so a
dropped connection cannot leave the robot driving.

Output: "ready", then one line per sensor frame (every 15 ms):
    s <pi time> <json: packet id -> value>
Packets: 7 bumps/drops, 18 buttons (1 = Clean), 17/52/53 IR omni/left/right, 21 charging state,
34 charging sources, 35 OI mode, 43/44 left/right encoder counts (raw,
unsigned, they roll over), 45 light bumper bits, 46-51 light bump signals
(L FL CL CR FR R, 0-4095), 28-31 cliff signals (L FL FR R, 0-4095).
"""
import fcntl, json, os, select, signal, struct, sys, time
import serial

WATCHDOG = 0.5
# packet id -> (bytes, struct format)
PACKETS = {7: (1, "B"), 18: (1, "B"), 17: (1, "B"), 52: (1, "B"), 53: (1, "B"), 21: (1, "B"),
           34: (1, "B"), 35: (1, "B"), 43: (2, "H"), 44: (2, "H"), 45: (1, "B"),
           **{i: (2, "H") for i in range(46, 52)},      # light bump signals L FL CL CR FR R
           **{i: (2, "H") for i in range(28, 32)}}      # cliff signals L FL FR R
# roomba-eyes polls the Clean button on this port between sessions; it lets go while this is held.
lock = open("/run/lock/roomba-serial.lock", "a+"); fcntl.flock(lock, fcntl.LOCK_EX)
lock.truncate(0); lock.write(f"{os.getpid()}\n"); lock.flush()          # whom the hub's stop ends on Cyclops (cyclops_hub.py)
s = serial.Serial("/dev/serial0" if os.path.exists("/dev/serial0") else "/dev/ttyS0", 115200, timeout=0)       # Ubuntu, on Cyclops, has no serial0

def out(line):
    sys.stdout.write(line + "\n"); sys.stdout.flush()

def drive(r, l):
    r = max(-500, min(500, int(r))); l = max(-500, min(500, int(l)))
    s.write(struct.pack(">Bhh", 145, r, l))

def motors_off():
    s.write(bytes([144, 0, 0, 0]))              # PWM motors: main, side, vacuum = 0
    s.write(bytes([138, 0]))                    # Motors: all off

def pwm(main, side, vac):
    c = lambda v, lo: max(lo, min(127, int(v)))
    s.write(struct.pack(">Bbbb", 144, c(main, -127), c(side, -127), c(vac, 0)))

def parse_stream(buf):
    """Pull complete stream frames (19, n, [id data].., checksum) from buf."""
    frames = []
    while True:
        i = buf.find(b"\x13")
        if i < 0: return frames, b""
        buf = buf[i:]
        if len(buf) < 2: return frames, buf
        n = buf[1]
        if len(buf) < n + 3: return frames, buf
        frame = buf[:n + 3]
        if sum(frame) & 0xFF:                  # bad checksum: resync
            buf = buf[1:]; continue
        body = frame[2:-1]; vals = {}; j = 0; ok = True
        while j < len(body):
            pid = body[j]
            if pid not in PACKETS: ok = False; break
            size, fmt = PACKETS[pid]
            vals[pid] = struct.unpack(">" + fmt, body[j + 1:j + 1 + size])[0]
            j += 1 + size
        if ok: frames.append(vals)
        buf = buf[n + 3:]

s.write(bytes([128])); time.sleep(0.1)          # Start
s.write(bytes([131])); time.sleep(0.2)          # Safe
motors_off()
s.reset_input_buffer()
ids = list(PACKETS)
s.write(bytes([148, len(ids), *ids]))           # Stream
out("ready")

fd = sys.stdin.fileno(); inbuf = b""; sbuf = b""
last = time.time(); moving = seeking = False; done = False; charger = 0
signal.signal(signal.SIGTERM, lambda *a: sys.exit(1))      # so the wheels are stopped below, whoever ends this
try:
    while not done:
        ready, _, _ = select.select([fd, s.fileno()], [], [], 0.1)
        if s.fileno() in ready:
            sbuf += s.read(4096)
            frames, sbuf = parse_stream(sbuf)
            now = time.time()
            for f in frames:
                charger = f.get(34, charger)
                out(f"s {now:.3f} {json.dumps(f)}")
        if fd in ready:
            chunk = os.read(fd, 4096)
            if not chunk: break
            inbuf += chunk
            *lines, inbuf = inbuf.split(b"\n")
            for line in lines:
                parts = line.decode().split()
                if parts == ["q"]: done = True; break
                if parts == ["seek"]: moving = False; seeking = True; s.write(bytes([143]))
                elif parts == ["safe"]: seeking = False; s.write(bytes([131])); time.sleep(0.05); motors_off()
                elif len(parts) == 4 and parts[0] == "m": pwm(*map(float, parts[1:]))
                elif parts and parts[0] == "raw": s.write(bytes(int(b) & 0xFF for b in parts[1:]))
                elif len(parts) == 2:
                    drive(float(parts[0]), float(parts[1]))
                    moving = parts != ["0", "0"]; last = time.time()
        if moving and time.time() - last > WATCHDOG:
            drive(0, 0); moving = False
finally:
    signal.signal(signal.SIGTERM, signal.SIG_IGN)      # tidying up already: being told once more must not cut it short (the stream would stay on)
    if seeking and not charger: s.write(bytes([131])); time.sleep(0.05)    # Seek Dock runs by itself: leaving it needs a mode change
    drive(0, 0); motors_off(); time.sleep(0.05)
    s.write(bytes([150, 0]))                     # stop the stream
    s.write(bytes([128]))                        # back to Passive
