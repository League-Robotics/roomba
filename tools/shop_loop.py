#!/usr/bin/env python3
"""Drive around the METAL/WOOD workbench in the shop on odometry, starting and
ending under the floor camera (AprilCam buzzkill-7).

Shop frame (x-drive repo, pis/golem_web/gridmap.py): the floor camera's
playfield, origin under the camera, metres, +x north, +y west. The bench and
aisles come from x-drive pis/slam/shop_model/model.json.

    python3 tools/shop_loop.py [--dry-run]

1. Start pose: median of the floor camera's sightings of the robot's tag.
2. Drive the waypoints on encoder odometry only (fitted constants), slowing
   when the light bumpers see something close, and on a bump: back off, turn
   away, re-aim. Frames from the corner cameras (angst-1, angst-6) are saved
   as it passes them.
3. Back under the floor camera: compare odometry with the camera.
"""
import argparse, json, math, os, statistics, subprocess, threading, time
from roomba_link import Pose, Robot

K = {"kL": 0.4395, "kR": 0.4419, "B": 234.6}          # docs/odometry-and-sensors.md
WHEELBASE = 235.0
CRUISE = 150.0          # mm/s
SLOW = 70.0
NEAR = 150              # light bump signal that counts as "close"
# (x, y) shop metres, and a camera to photograph on arrival
ROUTE = [((-0.75, -0.11), None), ((-0.75, -1.92), None), ((-2.64, -1.92), "angst-1"),
         ((-2.64, 1.70), "angst-6"), ((-0.70, 1.70), None), ((-0.70, 0.00), None), (None, None)]
OUT = os.environ.get("SHOP_LOOP_OUT", ".")

def wrap(a): return (a + math.pi) % (2 * math.pi) - math.pi
def wrap16(d): return (d + 32768) % 65536 - 32768

class Odom:
    """Integrates the encoder stream from Robot.log into (x, y, th), metres/rad."""
    def __init__(self, bot, x, y, th):
        self.bot, self.x, self.y, self.th = bot, x, y, th
        self.i = len(bot.log); self.le = self.re = None; self.path = 0.0; self.t_frame = time.time()
        self.lock = threading.Lock()
        threading.Thread(target=self._run, daemon=True).start()
    def _run(self):
        while True:
            log = self.bot.log
            while self.i < len(log):
                f = log[self.i][1]; self.i += 1
                if not isinstance(f.get(43), int) or not isinstance(f.get(44), int): continue
                self.t_frame = time.time()
                if self.le is None: self.le, self.re = f[43], f[44]; continue
                dl, dr = wrap16(f[43] - self.le), wrap16(f[44] - self.re)
                self.le, self.re = f[43], f[44]
                sl, sr = K["kL"] * dl / 1000, K["kR"] * dr / 1000
                ds, dth = (sl + sr) / 2, (sr - sl) / (K["B"] / 1000)
                with self.lock:
                    self.x += ds * math.cos(self.th + dth / 2)
                    self.y += ds * math.sin(self.th + dth / 2)
                    self.th += dth; self.path += abs(ds)
                    self.moved(f.get("t", 0.0), ds, dth)
            time.sleep(0.01)
    def moved(self, t, ds, dth): pass                  # for subclasses; called with the lock held
    def get(self):
        with self.lock: return self.x, self.y, self.th
    def set_axis(self, ax, value):
        """Overwrite one coordinate (0 = x, 1 = y), e.g. from touching a known face."""
        with self.lock:
            if ax == 0: self.x = value
            else: self.y = value
    def adjust(self, dth=0.0):
        with self.lock: self.th += dth

def camera_fix(camera="buzzkill-7", tag=70, secs=20, need=3):
    """Median robot pose from the floor camera over up to `secs` (m, m, rad)."""
    p = Pose(camera, tag); t0 = time.time()
    while time.time() - t0 < secs and len(p.log) < need * 3:
        time.sleep(0.2)
    p.close()
    if len(p.log) < need: return None
    xs = [q[1] / 100 for q in p.log]; ys = [q[2] / 100 for q in p.log]
    th0 = p.log[-1][3]
    th = th0 + statistics.median(wrap(q[3] - th0) for q in p.log)
    return statistics.median(xs), statistics.median(ys), wrap(th), len(p.log)

def snap(camera, name):
    def run():
        subprocess.run(["aprilcam", "camera", "image", camera, "-o", os.path.join(OUT, name)],
                       capture_output=True, timeout=60)
    threading.Thread(target=run, daemon=True).start()

def drive_to(bot, od, gx, gy, log, arrive=0.06, timeout=60):
    t0 = time.time(); bumps = 0
    while time.time() - t0 < timeout:
        f = bot.sensors
        if f.get(7, 0) & 12:
            raise RuntimeError("wheel drop: stopping")
        if f.get(7, 0) & 3:                                     # bumped
            bumps += 1; side = f[7] & 3
            log.append({"t": time.time(), "event": "bump", "bits": side, "pose": od.get()})
            print(f"    bump ({'right' if side == 1 else 'left' if side == 2 else 'both'}) at {fmt(od.get())}", flush=True)
            if bumps > 6: raise RuntimeError("bumped too often here; stopping")
            back(bot, 0.12)
            turn = -0.5 if side == 2 else 0.5                    # left bump -> turn right
            spin(bot, turn); go(bot, 0.15)
            continue
        x, y, th = od.get()
        dx, dy = gx - x, gy - y; dist = math.hypot(dx, dy)
        if dist < arrive: break
        err = wrap(math.atan2(dy, dx) - th)
        w = max(-1.2, min(1.2, 2.5 * err))
        near = max(f.get(i, 0) for i in range(46, 52)) > NEAR
        vmax = SLOW if near else CRUISE
        v = 0.0 if abs(err) > math.radians(25) else min(vmax, 60 + 400 * dist) * math.cos(err)
        bot.drive(v + w * WHEELBASE / 2, v - w * WHEELBASE / 2)
        time.sleep(0.05)
    bot.drive(0, 0); time.sleep(0.3)
    return bumps

def timed(bot, r, l, secs):
    t0 = time.time()
    while time.time() - t0 < secs:
        if bot.sensors.get(7, 0) & 3 and (r + l) > 0: break
        bot.drive(r, l); time.sleep(0.05)
    bot.drive(0, 0); time.sleep(0.2)
def back(bot, m): timed(bot, -100, -100, m / 0.1)
def go(bot, m): timed(bot, 100, 100, m / 0.1)
def spin(bot, rad):
    w = 0.8 if rad > 0 else -0.8
    timed(bot, w * WHEELBASE / 2, -w * WHEELBASE / 2, abs(rad) / 0.8)

def fmt(p): return f"({p[0]:+.2f}, {p[1]:+.2f}) hdg {math.degrees(p[2]):5.0f}"

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    print("start fix from the floor camera ...", flush=True)
    fix = camera_fix()
    if not fix: raise SystemExit("floor camera does not see the robot's tag")
    x0, y0, th0, n = fix
    print(f"start {fmt((x0, y0, th0))}  ({n} sightings)", flush=True)
    route = [(w if w else (x0, y0), c) for w, c in ROUTE]
    if a.dry_run:
        for w, c in route: print("  ->", w, c or "")
        return
    bot = Robot(); time.sleep(0.5)
    od = Odom(bot, x0, y0, th0); log = []
    t_start = time.time()
    try:
        bot.song([(72, 10), (79, 10)])
        for i, ((gx, gy), cam) in enumerate(route):
            print(f"leg {i}: to ({gx:+.2f}, {gy:+.2f})", flush=True)
            b = drive_to(bot, od, gx, gy, log)
            p = od.get()
            log.append({"t": time.time(), "event": "waypoint", "i": i, "goal": (gx, gy), "pose": p, "bumps": b})
            print(f"  at {fmt(p)}  bumps {b}  path {od.path:.1f} m", flush=True)
            if cam: snap(cam, f"loop-{i}-{cam}.jpg")
    finally:
        bot.close()
    print(f"loop done in {time.time()-t_start:.0f} s, {od.path:.1f} m; checking with the floor camera ...", flush=True)
    end = camera_fix(secs=25)
    p = od.get()
    if end:
        ex, ey, eth, n = end
        print(f"odometry says {fmt(p)}")
        print(f"camera says   {fmt((ex, ey, eth))}  ({n} sightings)")
        print(f"odometry error: {100*math.hypot(p[0]-ex, p[1]-ey):.1f} cm, heading {math.degrees(wrap(p[2]-eth)):+.1f} deg")
        log.append({"event": "end", "odom": p, "camera": end})
    else:
        print(f"odometry says {fmt(p)}; floor camera does not see the tag")
    json.dump({"start": fix, "log": log}, open(os.path.join(OUT, "shop-loop.json"), "w"), indent=1)

if __name__ == "__main__":
    main()
