#!/usr/bin/env python3
"""Drive a Roomba with dead front sensors under the shop's floor camera, in short hops, inside a fence.

    uv run --with numpy --with opencv-python-headless python tools/floor_drive.py            # calibrate, then a small tour
    ... tools/floor_drive.py --to 580,350 --to 760,540                                       # camera pixels
    ... tools/floor_drive.py --calibrate-only

Runs on the Mac. The floor camera (buzzkill, camera 4) gives the tag 2 or 3 times a second, too slow to steer by while
moving, so: look, check that the path is clear in a picture, move 25 cm at most (counted by the wheels, tools/blind_legs.py
on the Pi), look again. While it moves, heartbeats go out only as long as the camera sees the tag inside the fence.
Everything is in camera pixels, x right and y down; the turn centre, heading and scale are measured at the start.
"""
import argparse, json, math, os, subprocess, sys, threading, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = os.path.join(HERE, "../../../home-projects/busboom-home-network/config/files/ansible")
FENCE = (470, 180, 820, 620)      # where the robot's centre may be: x0 y0 x1 y1. Benches left and right, robot radius 64 px
R_PX = 64                         # the robot seen from above
CLEAR = 40                        # px (about 11 cm) kept free beside the path
HOP = 250                         # mm, longest straight move
TOUR = [(580, 350), (580, 540), (760, 540), (760, 330), (683, 330)]
wrap = lambda a: (a + math.pi) % (2 * math.pi) - math.pi
rot = lambda a: np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])

class Halt(Exception): pass

class Camera:
    """Tag position from AprilCam, in a y-up frame (x right, y = -pixel y) so that left turns count up."""
    def __init__(self, host, cam, tag):
        self.host, self.cam = host, cam; self.fix = None; self.n = 0
        self.p = subprocess.Popen(["aprilcam", "-d", host, "camera", "tags", cam, "--follow", "--json"], stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, text=True, env=dict(os.environ, PYTHONUNBUFFERED="1"))
        threading.Thread(target=self._run, args=(tag,), daemon=True).start()
    def _run(self, tag):
        for line in self.p.stdout:
            if not line.startswith("{"): continue
            for t in json.loads(line)["tags"]:
                if t["tag"]["family"] == "apriltag" and t["tag"]["number"] == tag:
                    self.fix = (time.time(), t["pixel"]["x"], -t["pixel"]["y"], math.radians(t["image_yaw_deg"])); self.n += 1
    def picture(self):
        import cv2
        r = subprocess.run(["aprilcam", "-d", self.host, "camera", "image", self.cam, "-o", "/tmp/floor_drive.jpg"], capture_output=True, timeout=10)
        if r.returncode: raise Halt("no picture from the floor camera")
        return cv2.GaussianBlur(cv2.imread("/tmp/floor_drive.jpg"), (0, 0), 3).astype(np.int16)
    def close(self): self.p.terminate()

class Legs:
    """tools/blind_legs.py on the Pi."""
    def __init__(self, cmd):
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1); self.lines = []
        self.cv = threading.Condition(); threading.Thread(target=self._run, daemon=True).start()
        print("robot:", self.answer(15))
    def _run(self):
        for l in self.p.stdout:
            with self.cv: self.lines.append(l.strip()); self.cv.notify_all()
        with self.cv: self.lines.append("bye link closed"); self.cv.notify_all()
    def send(self, s):
        try: self.p.stdin.write(s + "\n"); self.p.stdin.flush()
        except (BrokenPipeError, ValueError): pass
    def answer(self, timeout=12):
        with self.cv:
            if not self.cv.wait_for(lambda: self.lines, timeout): raise Halt("the robot did not answer")
            s = self.lines.pop(0)
        if s.startswith(("bye", "stop")): raise Halt("robot: " + s)
        return s
    def close(self):
        self.send("q")
        try: self.p.stdin.close(); self.p.wait(5)
        except Exception: self.p.kill()

class Driver:
    def __init__(self, cam, legs):
        self.cam, self.legs = cam, legs; self.sign, self.off, self.head, self.scale = 1, None, None, 0.375     # px per mm, a guess until measured
        self.base = None; self.known = None; self.track = []; self.alive = True; threading.Thread(target=self._beat, daemon=True).start()
    def _beat(self):
        while self.alive:
            f = self.cam.fix
            if f and time.time() - f[0] < 1.5 and self.inside(self.centre(f), 25): self.legs.send("h")
            time.sleep(0.15)
    def centre(self, f): return np.array(f[1:3]) - (rot(self.sign * f[3]) @ self.off if self.off is not None else 0)
    def heading(self, f): return wrap(self.sign * f[3] + self.head)
    @staticmethod
    def inside(c, slack=0): return FENCE[0] - slack <= c[0] <= FENCE[2] + slack and FENCE[1] - slack <= -c[1] <= FENCE[3] + slack
    def look(self, settle=2):
        """Mean of the next few fixes, robot standing still."""
        n, t0, got = self.cam.n + 1, time.time(), []            # skip one: it may have been taken while still moving
        last = n
        while len(got) < settle:
            if time.time() - t0 > 8: raise Halt("the camera lost the tag")
            if self.cam.n > last: last = self.cam.n; got.append(self.cam.fix)
            time.sleep(0.02)
        a = np.array([g[1:3] for g in got]); y = [g[3] for g in got]
        return (got[-1][0], *a.mean(0), math.atan2(np.mean(np.sin(y)), np.mean(np.cos(y))))
    def path_clear(self, a, b):
        """Compare a picture now with the first one, along the way from a to b (y-up pixels)."""
        img = self.cam.picture(); h, w = img.shape[:2]; X, Y = np.meshgrid(np.arange(w), -np.arange(h))
        dist = lambda p: np.hypot(X - p[0], Y - p[1])
        here = dist(a) < R_PX + 22
        if self.base is None: self.base, self.known = img.copy(), ~here
        ab = b - a; L2 = max(1e-6, float(ab @ ab)); u = np.clip(((X - a[0]) * ab[0] + (Y - a[1]) * ab[1]) / L2, 0, 1)
        lane = np.hypot(X - a[0] - u * ab[0], Y - a[1] - u * ab[1]) < R_PX + CLEAR
        bad = lane & self.known & ~here & (np.abs(img - self.base).max(2) > 38)
        fill = ~self.known & ~here; self.base[fill] = img[fill]; self.known |= fill              # floor it stood on at the start
        return int(bad.sum())
    def wait_clear(self, a, b):
        t0 = time.time(); n = self.path_clear(a, b)
        while n > 150:
            print(f"  something is in the way ({n} px); waiting", flush=True)
            if time.time() - t0 > 20: raise Halt("the path stayed blocked")
            time.sleep(1); n = self.path_clear(a, b)
    def do(self, cmd): self.legs.send(cmd); return self.legs.answer()
    def calibrate(self):
        f = [self.look(3)]; p0 = np.array(f[0][1:3])
        if not self.inside(p0): raise Halt(f"starts outside the fence: tag at {p0[0]:.0f},{-p0[1]:.0f}")
        self.wait_clear(p0, p0); self.do("beep")
        for i in range(4):
            enc = self.do("turn 90"); f.append(self.look()); d = math.degrees(wrap(f[-1][3] - f[-2][3]))
            if i == 0: self.sign = 1 if d > 0 else -1
            print(f"  turn {i+1}: camera saw {self.sign * d:+.1f} deg; tag at {f[-1][1]:.0f},{-f[-1][2]:.0f}; {enc}", flush=True)
            if not 60 < self.sign * d < 120: raise Halt("the camera and the wheels disagree about a turn")
        A, y = [], []
        for g in f:
            R = rot(self.sign * g[3]); A += [[1, 0, *R[0]], [0, 1, *R[1]]]; y += [g[1], g[2]]
        x, *_ = np.linalg.lstsq(np.array(A), np.array(y), rcond=None); self.off = x[2:]
        res = np.abs(np.array(A) @ x - y).max(); print(f"  turn centre {x[0]:.0f},{-x[1]:.0f}; tag {np.hypot(*self.off):.1f} px off it; worst fit {res:.1f} px", flush=True)
        if res > 12 or np.hypot(*self.off) > 60: raise Halt("the turn does not fit a circle")
        a = self.centre(f[-1]); self.wait_clear(a, a); ans = self.do("go -100").split(); g = self.look(); d = a - self.centre(g)
        mm = -(float(ans[2]) + float(ans[3])) / 2; self.scale = np.hypot(*d) / mm; self.head = wrap(math.atan2(d[1], d[0]) - self.sign * g[3])
        print(f"  backed {mm:.0f} mm, camera saw {np.hypot(*d):.0f} px: {10 * self.scale:.2f} px/cm; facing {math.degrees(self.heading(g)):.0f} deg in the picture", flush=True)
        if not 0.25 < self.scale < 0.55: raise Halt("the scale makes no sense")
    def goto(self, px, py, arrive=12):
        goal = np.array([px, -py], float)
        if not self.inside(goal): raise Halt(f"{px},{py} is outside the fence")
        for _ in range(14):
            f = self.look(); c = self.centre(f); self.track.append((round(float(c[0])), round(float(-c[1])))); d = goal - c; far = np.hypot(*d)
            if not self.inside(c, 15): raise Halt("outside the fence")
            if far < arrive: print(f"at {c[0]:.0f},{-c[1]:.0f}: {far / self.scale / 10:.1f} cm from the goal {px},{py}", flush=True); return
            err = math.degrees(wrap(math.atan2(d[1], d[0]) - self.heading(f)))
            if abs(err) > 6: self.do(f"turn {max(-90, min(90, err)):.1f}"); continue
            mm = min(HOP, far / self.scale); u = d / far; self.wait_clear(c, c + u * mm * self.scale); self.do(f"go {mm:.0f}")
        raise Halt(f"did not get to {px},{py} in 14 moves")

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("--to", action="append", help="x,y in camera pixels")
    ap.add_argument("--calibrate-only", action="store_true"); ap.add_argument("--tag", type=int, default=73)
    ap.add_argument("--pi", default="192.168.4.155"); ap.add_argument("--daemon", default="buzzkill.home"); ap.add_argument("--camera", default="4")
    a = ap.parse_args(); ssh = ["ssh", "-i", KEY, "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", f"ansible@{a.pi}"]
    with open(os.path.join(HERE, "blind_legs.py")) as f: subprocess.run(ssh + ["cat > /tmp/blind_legs.py"], stdin=f, check=True)
    cam = Camera(a.daemon, a.camera, a.tag); legs = drv = None
    try:
        legs = Legs(ssh + ["sudo python3 -u /tmp/blind_legs.py"]); drv = Driver(cam, legs); drv.calibrate()
        if not a.calibrate_only:
            for x, y in [tuple(map(float, t.split(","))) for t in a.to] if a.to else TOUR: drv.goto(x, y)
        print("FINISHED")
    except Halt as e: print("HALTED:", e); return 1
    finally:
        if drv: drv.alive = False; print("track:", drv.track)
        if legs: legs.close()
        cam.close()

if __name__ == "__main__": sys.exit(main())
