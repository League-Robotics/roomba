#!/usr/bin/env python3
"""Drive shop waypoints, locating the robot from the ceiling tags all the way.

    uv run --no-project --with opencv-python-headless --with numpy python -u tools/ceiling_drive.py [options] -- 1.1,0.05 -0.6,0.05 0.2,0.1

Waypoints are shop metres (+x north, +y west). The roomba-eyes service on the Pi
(tools/eyes_server.py) gives a position about 4 times a second from any ceiling
tag in view; the wheels fill in between. Each position is compared with where
the wheels had the robot when the picture was taken, so it works on the move.
With no tag seen for --blind metres it slows and turns to look; it stops if that
finds nothing. On a bump it backs off, sidesteps and carries on, up to --bumps
times. It also stops when someone presses Clean, and on a wheel drop, cliff, lost sensor stream, or a waypoint
too near a mapped obstacle. Driven from another computer, it also keeps clear of the other robots on the
Robot Hub, before and during the drive (hub_robot.py, on the Pi, does that itself). Watch it at http://kjarr.home:8080/.
"""
import argparse, bisect, collections, json, math, os, signal, sys, threading, time, urllib.request
from roomba_link import Robot
from shop_loop import Odom, WHEELBASE, wrap

MODEL = os.environ.get("SHOP_MODEL") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../x-drive/pis/slam/shop_model/model.json")
if not os.path.exists(MODEL): MODEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shop_model.json")      # on the Pi
RADIUS, MARGIN = 0.175, 0.10
MIN_BATTERY = 25
AHEAD = 0.25                    # m: it steers for the point of the leg this far on, so it comes back onto the line, not just to its end

def aim(p, a, b):
    """The point to steer for from p, on the leg from a to b."""
    n = math.dist(a, b)
    if n < 1e-6: return b
    u = ((b[0] - a[0]) / n, (b[1] - a[1]) / n); k = min(n, max(0.0, (p[0] - a[0]) * u[0] + (p[1] - a[1]) * u[1]) + AHEAD)
    return a[0] + k * u[0], a[1] + k * u[1]

def seg_dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]; n = dx * dx + dy * dy
    t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n)) if n else 0
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)

def clearance(p, boxes):
    """(m from the robot's edge to the nearest mapped obstacle, its name)."""
    best = (9.0, "-")
    for b in boxes:
        c = b["corners"]; n = len(c); inside = False
        for i in range(n):
            (x1, y1), (x2, y2) = c[i], c[(i + 1) % n]
            if (y1 > p[1]) != (y2 > p[1]) and p[0] < (x2 - x1) * (p[1] - y1) / (y2 - y1) + x1: inside = not inside
        d = -1.0 if inside else min(seg_dist(p, c[i], c[(i + 1) % n]) for i in range(n)) - RADIUS
        best = min(best, (d, b["name"]))
    return best

# Outer faces of the METAL + WOOD workbench: (axis, coordinate, outward sign, extent along).
# Touch-tested (docs/odometry-and-sensors.md). SAW and WELD are not used: their
# bases do not line up with the mapped tops.
FACES = [(0, -1.19, 1, (-1.47, 1.28)), (0, -2.11, -1, (-1.47, 1.28)), (1, -1.47, -1, (-2.11, -1.19)), (1, 1.28, 1, (-2.11, -1.19))]
BUMPER = 0.173

def touched_face(x, y, th, bits, reach=0.45):
    """(axis, coordinate the centre must have) if this bump was the workbench."""
    d = th + {1: -math.pi / 4, 2: math.pi / 4, 3: 0}[bits]; u = (math.cos(d), math.sin(d)); p = (x, y); best = None
    for ax, f, out, (lo, hi) in FACES:
        gap = (p[ax] - f) * out - BUMPER
        if u[ax] * out < -0.3 and lo - 0.15 < p[1 - ax] < hi + 0.15 and abs(gap) < reach and (best is None or abs(gap) < best[0]):
            best = (abs(gap), ax, f + out * BUMPER)
    return best and best[1:]

KEEP = 0.20                      # m kept between this robot's edge and another robot's
def in_way(a, b, others):
    """The robot that driving from a to b would come too near to, or None. Going away from one that is already near is allowed."""
    for n, (x, y, r) in others.items():
        d = seg_dist((x, y), a, b)
        if d < r + RADIUS + KEEP and d < math.dist((x, y), a) - 0.01: return n
class Others:
    """The other robots' places from the Robot Hub: {name: (x, y, radius)}, asked for every second."""
    def __init__(self, me): self.me, self.now, self.t = me, {}, 0.0; self.ask(); threading.Thread(target=self.watch, daemon=True).start()
    def ask(self):
        d = json.load(urllib.request.urlopen("http://robots.home/api/robots", timeout=3)); d = d if isinstance(d, list) else d.get("robots", d); new = {}
        for r in d if isinstance(d, list) else d.values():
            p = r.get("pose")
            if r["name"] != self.me and p and time.time() - p["t"] < 180: new[r["name"]] = (p["x"], p["y"], (r.get("info") or {}).get("radius_m") or 0.3)       # a robot that is on says its place every 20 s or so
        self.now, self.t = new, time.time()
    def watch(self):
        while True:
            time.sleep(1)
            try: self.ask()
            except (OSError, ValueError, KeyError): pass

class Tracker(Odom):
    """Wheel odometry corrected by every ceiling fix from roomba-eyes."""
    LATENCY = 0.25                  # s from exposure to the picture's time stamp (estimate)
    def __init__(self, bot, x, y, th, host, log):
        self.hist = collections.deque(maxlen=400); self.url = f"http://{host}:8080/state.json"; self.out = log
        self.fixes = self.jumps = 0; self.since = 0.0; self.off = []; self.pending = []; self.tags = []; self.gaps = []
        super().__init__(bot, x, y, th); threading.Thread(target=self._watch, daemon=True).start()
    def moved(self, t, ds, dth):
        self.hist.append((t, self.x, self.y, self.th)); self.since += abs(ds)
    def _watch(self):
        seen = 0.0
        while True:
            try:
                p = json.load(urllib.request.urlopen(self.url, timeout=2))["pose"]
                if p and p["t"] != seen: seen = p["t"]; self._fix(p)
            except Exception as e: self.out({"eyes_error": repr(e)}); time.sleep(0.5)
            time.sleep(0.08)
    def _fix(self, p):
        if p["fit_m"] > 0.06: return
        with self.lock:
            h = list(self.hist); t = p["t"] - self.LATENCY; i = bisect.bisect_left([q[0] for q in h], t)
            if not h or i == 0: return
            was = h[min(i, len(h) - 1)]; before = h[max(0, i - 14)]
            # Turning fast: a late picture would look like a wrong heading.
            if was[0] > before[0] and abs(was[3] - before[3]) / (was[0] - before[0]) > 0.25: return
            dx, dy, dth = p["x"] - was[1], p["y"] - was[2], wrap(p["th"] - was[3]); off = math.hypot(dx, dy); g = 0.35
            if off > 0.30 or abs(dth) > math.radians(20):
                # Believe a jump only when three fixes running ask for the same one.
                self.pending = [q for q in self.pending if math.hypot(q[0] - dx, q[1] - dy) < 0.12 and abs(wrap(q[2] - dth)) < 0.12] + [(dx, dy, dth)]
                if len(self.pending) < 3: return
                g = 1.0; self.jumps += 1
            self.pending = []; a = g * dth; c, s = math.cos(a), math.sin(a)
            def move(x, y, th):                      # turn about where it was then, and shift
                ux, uy = x - was[1], y - was[2]; return was[1] + g * dx + c * ux - s * uy, was[2] + g * dy + s * ux + c * uy, th + a
            self.x, self.y, self.th = move(self.x, self.y, self.th)
            self.hist = collections.deque(((q[0], *move(*q[1:])) for q in h), maxlen=400)
            self.gaps.append(self.since); self.since = 0.0; self.fixes += 1; self.off.append(off); self.tags = p["tags"]
        self.out({"fix": p, "off_m": round(off, 3), "dth_deg": round(math.degrees(dth), 1), "gain": g})

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("points", nargs="+"); ap.add_argument("--speed", type=float, default=120)
    ap.add_argument("--out", default="ceiling_run"); ap.add_argument("--host", default="kjarr.home")
    ap.add_argument("--bumps", type=int, default=6, help="give up after this many")
    ap.add_argument("--blind", type=float, default=1.0, help="m it may go on wheels alone before it looks around")
    ap.add_argument("--wait", action="store_true", help="start when someone presses Clean")
    ap.add_argument("--min-battery", type=int, default=MIN_BATTERY)
    ap.add_argument("--heading", type=float, help="turn to this at the end, degrees, anticlockwise from north")
    ap.add_argument("--dry-run", action="store_true"); ap.add_argument("--alone", action="store_true", help="don't ask the Robot Hub where the other robots are")
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    pts = [tuple(map(float, p.split(","))) for p in a.points]; boxes = json.load(open(MODEL))["boxes"]
    f = open(os.path.join(a.out, "log.jsonl"), "a")
    def log(d): f.write(json.dumps({"t": time.time(), **d}) + "\n"); f.flush()

    get = lambda q="": json.load(urllib.request.urlopen(f"http://{a.host}:8080/state.json{q}", timeout=5))
    st = get("?idle")
    if a.wait:
        n = st["robot"]["clean_presses"]; print("waiting for Clean", flush=True)
        while st["robot"]["clean_presses"] <= n:
            time.sleep(0.3)
            try: st = get("?idle")
            except OSError: pass
        print("Clean pressed: starting in a few seconds", flush=True)
    t0 = time.time()                                 # the camera rests when nobody asks for it: give it time to start
    while time.time() - t0 < 20:
        st = get()
        if st["pose"] and st["now"] - st["pose"]["t"] < 2: break
        time.sleep(0.5)
    b = st["robot"].get("battery")
    if b: print(f"battery {b['percent']}%", flush=True)
    if b and b["percent"] < a.min_battery and not a.dry_run: raise SystemExit(f"battery under {a.min_battery}%: not driving")
    r = st["pose"]
    if not r or st["now"] - r["t"] > 2: raise SystemExit("no ceiling tag in view (or roomba-eyes is stuck): see http://%s:8080/" % a.host)
    print(f"start ({r['x']:+.2f}, {r['y']:+.2f}) heading {math.degrees(r['th']):.0f}, tags {r['tags']}", flush=True)
    worst = (9, "-"); prev = (r["x"], r["y"]); tight = clearance(prev, boxes)[0]
    if tight < MARGIN: print(f"starting in a tight spot ({tight*100:.0f} cm): must move away from it", flush=True)
    for p in pts:
        for i in range(1, 61):
            c = clearance((prev[0] + (p[0] - prev[0]) * i / 60, prev[1] + (p[1] - prev[1]) * i / 60), boxes)
            if tight < MARGIN and c[0] >= tight - 0.002: tight = c[0]; continue     # leaving a tight start: each step must be no closer
            tight = 9; worst = min(worst, c)
        prev = p
    print(f"{len(pts)} legs; tightest clearance {worst[0]*100:.0f} cm ({worst[1]})", flush=True)
    if worst[0] < MARGIN: raise SystemExit("too close to a mapped obstacle: not driving")
    others = None
    if not a.alone and a.host != "localhost":
        try: others = Others({"kjarr": "minotaur", "heimdall": "cyclops"}.get(a.host.split(".")[0], a.host.split(".")[0]))
        except (OSError, ValueError, KeyError) as e: raise SystemExit(f"the Robot Hub does not say where the other robots are ({e!r}): not driving. Look at the floor, then use --alone")
        for p, q in zip([(r["x"], r["y"])] + pts, pts):
            if n := in_way(p, q, others.now): raise SystemExit(f"{n} is in the way, at ({others.now[n][0]:+.2f}, {others.now[n][1]:+.2f}): not driving")
        print("other robots about:", ", ".join(others.now) or "none", flush=True)
    if a.dry_run: return

    def told(*_a): raise RuntimeError("told to stop")
    signal.signal(signal.SIGTERM, told); failed = False
    bot = Robot(a.host); time.sleep(1.0)
    if not bot.sensors: bot.close(); raise SystemExit("no sensor stream: is the Roomba awake? (press Clean once)")
    if bot.sensors.get(34): bot.close(); raise SystemExit("on the charger: not driving")     # going on the charger also wakes it, which looks like Clean
    od = Tracker(bot, r["x"], r["y"], r["th"], a.host, log); bumps = 0
    def check():
        f = bot.sensors
        if time.time() - od.t_frame > 0.5: raise RuntimeError("sensor stream stopped")
        if f.get(18, 0) & 1: raise RuntimeError("Clean pressed")
        if f.get(7, 0) & 12: raise RuntimeError(f"wheel drop (bits {f[7]}) at ({od.get()[0]:+.2f}, {od.get()[1]:+.2f})")
        if f.get(35) not in (2, 3): raise RuntimeError(f"robot left Safe mode (mode {f.get(35)}): cliff or wheel drop?")
    def move(v, w, dist=None, turn=None, stop_on_bump=False):
        p0 = od.path; th0 = od.get()[2]; t0 = time.time()
        while time.time() - t0 < 6:
            check()
            if stop_on_bump and bot.sensors.get(7, 0) & 3: break
            if dist and od.path - p0 >= dist: break
            if turn and abs(wrap(od.get()[2] - th0)) >= turn: break
            bot.drive(v + w * WHEELBASE / 2, v - w * WHEELBASE / 2); time.sleep(0.04)
        bot.drive(0, 0); time.sleep(0.2)
    def bumped():
        nonlocal bumps
        bits = bot.sensors[7] & 3 or 3; bumps += 1; x, y, th = od.get()
        print(f"  BUMP {bumps} {({1: 'right', 2: 'left', 3: 'front'})[bits]} at ({x:+.2f}, {y:+.2f}) heading {math.degrees(wrap(th)):.0f}", flush=True)
        log({"bump": bits, "pose": od.get()})
        if bumps > a.bumps: raise RuntimeError("too many bumps")
        face = touched_face(x, y, th, bits) if od.since > 0.5 else None      # only when the tags have been out of sight
        if face: print(f"    workbench: {'xy'[face[0]]} {(x, y)[face[0]]:+.2f} -> {face[1]:+.2f}", flush=True); od.set_axis(*face)
        move(-80, 0, dist=0.12); x, y, th = od.get()
        free = lambda s: clearance((x + 0.3 * math.cos(th + s * 0.8), y + 0.3 * math.sin(th + s * 0.8)), boxes)[0]
        side = {1: 1, 2: -1}.get(bits, 1 if free(1) > free(-1) else -1)
        move(0, side * 0.6, turn=math.radians(45)); move(80, 0, dist=0.15, stop_on_bump=True)
    def look():
        """Stand still, then turn in steps, until a tag is seen: one on the ceiling, or a wall tag in front (roomba-eyes places it from either)."""
        print(f"  no tag for {od.since:.1f} m: looking around", flush=True)
        for k in range(9):
            n = od.fixes; t0 = time.time()
            while time.time() - t0 < 2.6:                   # the forward camera gives under two pictures a second
                bot.drive(0, 0); check(); time.sleep(0.05)
                if od.fixes > n: print(f"    found {od.tags}", flush=True); return
            move(0, 0.6, turn=math.radians(40))
        raise RuntimeError("lost: no ceiling tag in a full turn")
    try:
        t_run = time.time(); leg = od.get()[:2]              # leg: where the line it follows begins; anew after a bump or a look round
        for gx, gy in pts:
            t0 = time.time(); limit = 25 + math.dist(od.get()[:2], (gx, gy)) / (a.speed / 1000) * 2.5
            while True:
                check()
                if bot.sensors.get(7, 0) & 3: bot.drive(0, 0); bumped(); t0 = time.time(); leg = od.get()[:2]; continue
                if od.since > a.blind: bot.drive(0, 0); look(); leg = od.get()[:2]; continue
                x, y, th = od.get(); d = math.hypot(gx - x, gy - y)
                if d < 0.04: break
                if others:
                    if time.time() - others.t > 10: raise RuntimeError("the Robot Hub stopped answering")
                    if n := in_way((x, y), (x + (gx - x) * min(1, 0.4 / d), y + (gy - y) * min(1, 0.4 / d)), others.now): raise RuntimeError(f"{n} came into the way")
                if time.time() - t0 > limit: raise RuntimeError("leg took too long")
                ax, ay = aim((x, y), leg, (gx, gy)) if d > 0.1 else (gx, gy); e = wrap(math.atan2(ay - y, ax - x) - th); w = max(-0.7, min(0.7, 2.0 * e))
                if d < 0.08 and abs(e) > math.radians(60): break          # just past it
                near = max(bot.sensors.get(i, 0) for i in range(46, 52)) > 150
                v = 0 if abs(e) > math.radians(15) else min(60 if near or od.since > a.blind / 2 else a.speed, 40 + 400 * d)
                bot.drive(v + w * WHEELBASE / 2, v - w * WHEELBASE / 2); time.sleep(0.04)
            bot.drive(0, 0); x, y, th = od.get(); leg = (gx, gy)
            print(f"  at ({x:+.2f}, {y:+.2f}) heading {math.degrees(wrap(th)):.0f} | {od.fixes} fixes so far, tags {od.tags}", flush=True)
        t0 = time.time()
        while a.heading is not None and abs(e := wrap(math.radians(a.heading) - od.get()[2])) > math.radians(3):
            check()
            if time.time() - t0 > 20: raise RuntimeError("could not turn to the heading")
            w = math.copysign(max(0.25, min(0.6, 1.5 * abs(e))), e); bot.drive(w * WHEELBASE / 2, -w * WHEELBASE / 2); time.sleep(0.04)
        bot.drive(0, 0)
        o = sorted(od.off) or [0]
        print(f"route done: {od.path:.1f} m in {time.time()-t_run:.0f} s, {bumps} bumps, {od.fixes} fixes; correction median {100*o[len(o)//2]:.1f} cm, "
              f"95% under {100*o[int(.95*(len(o)-1))]:.1f} cm; {od.jumps} jumps; longest without a tag {100*max(od.gaps or [0]):.0f} cm")
    except RuntimeError as e: print("STOPPED:", e); failed = True
    finally: bot.close()
    sys.exit(failed)

if __name__ == "__main__": main()
