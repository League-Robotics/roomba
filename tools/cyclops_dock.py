#!/usr/bin/env python3
"""Drive Cyclops home and onto its dock, by the floor camera.

    uv run --no-project --with numpy --with opencv-python-headless --with grpcio python3 tools/cyclops_dock.py
    ... tools/cyclops_dock.py --listen          # only go in front of the dock, face it and say what the infrared receivers hear
    ... tools/cyclops_dock.py --undock          # back off the dock instead
    ... tools/cyclops_dock.py --at x,y,heading  # where it sits docked (shop m, degrees), if not as in DOCK

Runs on the Mac, beside busboom-home-network. The Open Interface's Seek Dock is no use here: with the cliff and bump sensors dead
the robot's own programs refuse to drive. So: place it from the camera's pictures (cyclops_hub.Eye), go in short hops to the line
straight in front of the dock, line up, and creep forward until the charger is felt (tools/blind_legs.py: dock). The camera loses
the tag a few cm before that; the wheels count the rest. If nothing is felt it settles with moves of 1 cm
(seat), then backs out and tries again a little to one side.
It looks at the hub's claim first, and keeps 40 cm from where other robots say they are.
"""
import argparse, json, math, os, sys, threading, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); NET = os.path.join(HERE, "../../../home-projects/busboom-home-network"); HUB = os.path.join(NET, "services/robot-hub")
sys.path[:0] = [HERE, os.path.join(HUB, "tools")]; os.environ.setdefault("APRILCAM", "buzzkill.home:5280")
import cv2, numpy as np
import cyclops_hub as H, floor_drive as F, paint
from table import Unsure, picture
from floor_drive import Halt

DOCK = (-1.214, 0.167, 180.0)                  # where it sits docked: x north, y west (shop m), heading. By the camera, the last 40 cm by the wheels (2026-12-22)
FRONT, PAST = 0.50, 0.06                       # m: where it lines up, in front of the docked place; how far past that place it may creep
AREA = (-0.72, 0.62, -0.42, 0.55)              # x, y limits for its centre while hopping: seen well, clear of the benches
SIDE = [0.0, 0.02, -0.02, 0.04, -0.04]         # m: tries beside the line, one after the other
COAST = 2.3                                    # degrees it turns on after the wheels are told to stop (2026-12-22)
NEAR = 0.40                                    # m kept from the edge of another robot
WHO = "cyclops-dev"
wrap = lambda a: math.remainder(a, 360)

class Watcher:
    """Looks all the time; heartbeats go to the legs only while the robot is seen where it may be."""
    def __init__(self, eye):
        self.eye, self.fix, self.n, self.im, self.legs, self.alive, self.blind_until = eye, None, 0, None, None, True, 0.0
        threading.Thread(target=self.look, daemon=True).start(); threading.Thread(target=self.beat, daemon=True).start()
    def look(self):
        while self.alive:
            t = time.time()
            try:
                im = picture(H.CAMERA_HOST, self.eye.cam["name"], "jpeg"); c, i, _ = self.eye.find.detectMarkers(im); self.im = (t, im)
                at = [v[0] for k, v in zip([] if i is None else i.ravel(), c) if k == H.TAG]
                if len(at) == 1: self.fix = (t, *self.eye.place(at[0])); self.n += 1
            except Unsure: time.sleep(0.3)
            except Exception as e: print("camera:", repr(e), flush=True); time.sleep(0.3)
    def beat(self):
        while self.alive:
            f, now = self.fix, time.time()
            if self.legs and (f and now - f[0] < 1.5 and self.eye_ok(f) or now < self.blind_until): self.legs.send("h")
            time.sleep(0.15)
    @staticmethod
    def eye_ok(f): return DOCK[0] - 0.1 < f[1] < AREA[1] + 0.06 and AREA[2] - 0.06 < f[2] < AREA[3] + 0.06

class Home:
    def __init__(self, eye, legs, dock=DOCK):
        self.w, self.legs, self.dock, self.base, self.known = Watcher(eye), legs, dock, None, None; self.w.legs = legs; self.cam = self
        self.model = eye.cam | {"plane_cm": 0}
    def do(self, cmd, t=15): self.legs.send(cmd); return self.legs.answer(t)
    def at(self, k=3):
        """Where it is, standing still: the mean of the next k looks."""
        n, t0, got = self.w.n + 1, time.time(), []; last = n
        while len(got) < k:
            if time.time() - t0 > 8: raise Halt("the camera does not see the robot")
            if self.w.n > last: last = self.w.n; got.append(self.w.fix)
            time.sleep(0.02)
        x, y = (sum(g[j] for g in got) / k for j in (1, 2)); return x, y, math.degrees(math.atan2(sum(math.sin(math.radians(g[3])) for g in got), sum(math.cos(math.radians(g[3])) for g in got)))
    # the way is clear? floor_drive.py's comparison of pictures, which works in pixels with y up
    def picture(self):
        t0 = time.time()
        while not self.w.im or self.w.im[0] < t0:
            if time.time() - t0 > 5: raise Halt("no picture from the floor camera")
            time.sleep(0.03)
        return cv2.GaussianBlur(self.w.im[1], (0, 0), 3).astype(np.int16)
    def pixel(self, x, y):
        p, _ = paint.to_pixels(self.model, np.array([[100 * (x - self.w.eye.dot[0]), 100 * (y - self.w.eye.dot[1])]]), 6.0); return np.array([p[0][0], -p[0][1]])
    def others(self):
        try: d = json.load(urllib.request.urlopen("http://robots.home/api/robots", timeout=4))
        except (OSError, ValueError): return []
        d = d if isinstance(d, list) else d.get("robots", d)
        return [(r["name"], r["pose"]["x"], r["pose"]["y"], (r.get("info") or {}).get("radius_m", 0.3), time.time() - r["pose"]["t"]) for r in (d if isinstance(d, list) else d.values()) if r["name"] != H.NAME and r.get("pose")]
    def clear(self, a, b):
        """Wait until nothing is in the way from a to b (shop m)."""
        t0 = time.time()
        while True:
            n = F.Driver.path_clear(self, self.pixel(*a), self.pixel(*b)); why = f"something is in the way ({n} px)" if n > 150 else None
            for who, x, y, r, age in self.others():                # an old word counts only if the picture agrees, and that is looked at above
                ab = (b[0] - a[0], b[1] - a[1]); L = ab[0] ** 2 + ab[1] ** 2; u = max(0, min(1, ((x - a[0]) * ab[0] + (y - a[1]) * ab[1]) / L)) if L else 0
                if age < 120 and math.hypot(a[0] + u * ab[0] - x, a[1] + u * ab[1] - y) - r - 0.17 < NEAR: why = f"{who} is too near"
            if not why: return
            print("  waiting:", why, flush=True)
            if time.time() - t0 > 30: raise Halt(why)
            time.sleep(1)
    def turn(self, e): return self.do(f"turn {math.copysign(max(0.5, min(90, abs(e)) - COAST), e):.1f}")
    def face(self, h, tight=2.0):
        for _ in range(6):
            p = self.at(); e = wrap(h - p[2]); print("  facing %.1f" % p[2], flush=True)
            if abs(e) < tight: return p
            self.turn(e)
        raise Halt("can't face that way")
    def goto(self, x, y, arrive=0.015):
        if not (AREA[0] <= x <= AREA[1] and AREA[2] <= y <= AREA[3]): raise Halt(f"{x:.2f}, {y:.2f} is outside the area")
        for _ in range(16):
            p = self.at(); d = math.hypot(x - p[0], y - p[1])
            if d < arrive: print("  at %.3f, %.3f heading %.0f" % p, flush=True); return p
            way = math.degrees(math.atan2(y - p[1], x - p[0])); back = abs(wrap(way - p[2])) > 100 and d < 0.12      # a small step back needs no turning round
            e = wrap(way - p[2] - (180 if back else 0))
            if abs(e) > (4 if d > 0.08 else 8): self.turn(e); continue
            mm = min(250, 1000 * d); u = mm / 1000 / d; self.clear(p[:2], (p[0] + u * (x - p[0]), p[1] + u * (y - p[1]))); self.do(f"go {-mm if back else mm:.0f}")
        raise Halt(f"did not get to {x:.2f}, {y:.2f}")
    def line(self, out, side):
        X, Y, h = self.dock; h = math.radians(h); return X - out * math.cos(h) - side * math.sin(h), Y - out * math.sin(h) + side * math.cos(h)
    def home(self, listen=False):
        for side in SIDE:
            self.goto(*self.line(FRONT, side), arrive=0.008); p = self.face(self.dock[2], 1.5); h = math.radians(self.dock[2])
            gap = (self.dock[0] - p[0]) * math.cos(h) + (self.dock[1] - p[1]) * math.sin(h); off = -(self.dock[0] - p[0]) * math.sin(h) + (self.dock[1] - p[1]) * math.cos(h) + side
            print(f"  lined up {100 * gap:.0f} cm from the docked place, {100 * off:+.1f} cm off the line, facing {p[2]:.1f}", flush=True)
            if listen: return self.hear()
            self.clear(p[:2], self.line(0.3, side))
            if gap + PAST > 0.44:                                  # come nearer first, then line up once more: less for the wheels alone
                self.do(f"go {1000 * gap - 330:.0f}"); p = self.at(2); gap = (self.dock[0] - p[0]) * math.cos(h) + (self.dock[1] - p[1]) * math.sin(h); e = wrap(self.dock[2] - p[2])
                if abs(e) > 1.5: self.turn(e)
            mm = 1000 * (gap + PAST)
            self.w.blind_until = time.time() + mm / 60 + 5; self.legs.send(f"dock {min(450, mm):.0f}")
            try: s = self.legs.answer(25); print("  ", s, flush=True); return True
            except Halt as e:
                self.w.blind_until = 0; print("  ", e, flush=True)
                if "no charger" in str(e) or "up against" in str(e) or "lost it" in str(e):
                    if self.seat(): return True
                if not any(w in str(e) for w in ("no charger", "up against", "not turning", "disagree", "overloaded", "lost it")): raise
            self.w.blind_until = time.time() + 5
            try: print("  back out:", self.do("go -300"), flush=True)
            except Halt as e:                                      # it was on the contacts after all, and told so late (so it went on 2026-12-22)
                if "touching" not in str(e): raise
                if self.seat(): return True
                raise
            self.w.blind_until = 0
        raise Halt("no charger felt in any of the tries")
    def seat(self):
        """It stands at the dock without contact: small slow moves, each followed by a wait, until the charger is felt."""
        blocked = False
        for cmd in ("nudge 12", "nudge 12", "nudge 12", "nudge 12", "turn 1", "nudge 12", "turn -3", "nudge 12", "turn 1", "nudge -10", "nudge -10", "nudge -10"):
            if blocked and cmd == "nudge 12" and was == "nudge 12": continue
            was = cmd; self.w.blind_until = time.time() + 12
            try: s = self.do(cmd)
            except Halt as e:
                print("   ", cmd, "|", str(e)[:70], flush=True); blocked = blocked or "up against" in str(e) or "not turning" in str(e)
                if not any(w in str(e) for w in ("no charger", "up against", "not turning", "lost it", "touching", "on the charger")): raise
                continue
            finally: self.w.blind_until = 0
            print("   ", cmd, "|", s[:70], flush=True)
            if cmd.startswith("nudge"): return True
        return False
    def hear(self):
        for d in (0, 15, -30): 
            if d: self.do(f"turn {d}")
            print("  hears", self.do("ir"), flush=True)
        return True

def claimed():
    r = json.load(urllib.request.urlopen(f"http://robots.home/api/robots/{H.NAME}", timeout=5)).get("claim") or {}
    return None if not r or r.get("until", 0) < time.time() or r.get("who") == WHO else f"{r['who']}: {r.get('why')}"

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("--at"); ap.add_argument("--listen", action="store_true"); ap.add_argument("--undock", action="store_true"); ap.add_argument("--seat", action="store_true", help="it already stands at the dock: only settle it on the contacts"); ap.add_argument("--to"); ap.add_argument("--pi", default="192.168.4.155")
    a = ap.parse_args()
    if why := claimed(): print("claimed by", why); return 1
    ssh = ["ssh", "-i", F.KEY, "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", f"ansible@{a.pi}"]
    with open(os.path.join(HERE, "blind_legs.py")) as f: F.subprocess.run(ssh + ["cat > /tmp/blind_legs.py"], stdin=f, check=True)
    with open(os.path.join(HUB, "map/welding_table.json")) as f: eye = H.Eye(json.load(f)["check_camera"])
    legs = home = None
    try:
        legs = F.Legs(ssh + ["sudo python3 -u /tmp/blind_legs.py"]); home = Home(eye, legs, tuple(map(float, a.at.split(","))) if a.at else DOCK)
        if a.undock: home.w.blind_until = time.time() + 8; print(home.do("undock 300"))
        elif a.seat:
            home.do("beep")
            if not home.seat(): raise Halt("no charger felt")
        else:
            p = home.at(); print("at %.3f, %.3f heading %.0f" % p, flush=True); home.clear(p[:2], p[:2]); home.do("beep")
            if a.to: home.goto(*map(float, a.to.split(",")))
            else: home.home(a.listen)
        print("FINISHED")
    except Halt as e: print("HALTED:", e); return 1
    finally:
        if home: home.w.alive = False
        if legs: legs.close()

if __name__ == "__main__": sys.exit(main())
