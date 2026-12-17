#!/usr/bin/env python3
"""Measure where the upward camera sits on the robot, from the ceiling tags.

Turns in place in steps, then drives a short way forward and back, with a
ceiling picture at every stop. Fits the camera's offset and turn on the robot
and writes tools/ceiling_mount.json.

    uv run --with opencv-python-headless --with numpy --with scipy tools/ceiling_dance.py

Stops on any bump, wheel drop or cliff, or if the sensor stream goes quiet.
"""
import argparse, json, math, time
import numpy as np
from scipy.optimize import least_squares
import ceiling
from roomba_link import Robot
from shop_loop import Odom, WHEELBASE, wrap

ap = argparse.ArgumentParser()
ap.add_argument("--steps", type=int, default=8)
ap.add_argument("--forward", type=float, default=0.20, help="m")
a = ap.parse_args()

bot = Robot(); time.sleep(1.0)
if not bot.sensors: bot.close(); raise SystemExit("no sensor stream: is the Roomba awake? (press Clean once)")
od = Odom(bot, 0.0, 0.0, 0.0); rec = []

def check():
    f = bot.sensors
    if time.time() - od.t_frame > 0.5: raise RuntimeError("sensor stream stopped")
    if f.get(7, 0): raise RuntimeError(f"bump or wheel drop ({f[7]})")
    if f.get(35) not in (2, 3): raise RuntimeError(f"robot left Safe mode (mode {f.get(35)})")

def turn(target):
    t0 = time.time()
    while abs(target - od.get()[2]) > math.radians(2):
        check()
        if time.time() - t0 > 15: raise RuntimeError("turn took too long")
        e = target - od.get()[2]; v = math.copysign(min(70, max(25, 90 * abs(e))), e)
        bot.drive(v, -v); time.sleep(0.04)
    bot.drive(0, 0); time.sleep(0.5)

def straight(dist):
    x0, y0, th = od.get(); t0 = time.time()
    while math.hypot(od.get()[0] - x0, od.get()[1] - y0) < abs(dist):
        check()
        if time.time() - t0 > 8: raise RuntimeError("drive took too long")
        w = 1.5 * (th - od.get()[2]) * WHEELBASE / 2; v = math.copysign(80, dist)
        bot.drive(v + w, v - w); time.sleep(0.04)
    bot.drive(0, 0); time.sleep(0.5)

def look(name):
    o = od.get(); see = ceiling.sightings(ceiling.grab()); p = ceiling.cam_pose(see)
    print(f"{name:10s} odom ({o[0]:+.3f}, {o[1]:+.3f}) {math.degrees(o[2]):6.1f} | tags {sorted(see)} | camera",
          p and f"({p[0]:+.3f}, {p[1]:+.3f}) {math.degrees(p[2]):6.1f}, fit {p[3]*100:.1f} cm", flush=True)
    if p: rec.append((o, p))

try:
    look("start")
    for i in range(1, a.steps + 1): turn(2 * math.pi * i / a.steps); look(f"turn {i}")
    straight(a.forward); look("forward"); straight(-a.forward); look("back")
except RuntimeError as e:
    print("STOPPED:", e)
finally:
    bot.close()

def model(q, o):
    x0, y0, t0, ex, ey, yaw = q; c, s = math.cos(t0), math.sin(t0)
    x, y, th = x0 + c * o[0] - s * o[1], y0 + s * o[0] + c * o[1], t0 + o[2]
    return x + math.cos(th) * ex - math.sin(th) * ey, y + math.sin(th) * ex + math.cos(th) * ey, th + yaw

def res(q):
    r = []
    for o, p in rec:
        m = model(q, o); r += [m[0] - p[0], m[1] - p[1], 0.15 * wrap(m[2] - p[2])]
    return r

if len(rec) < 5 or not any(math.hypot(o[0], o[1]) > 0.1 for o, _ in rec):
    raise SystemExit(f"only {len(rec)} usable pictures or no forward move: mount not saved")
best = min((least_squares(res, [rec[0][1][0], rec[0][1][1], t, 0, 0, rec[0][1][2] - t], loss="soft_l1", f_scale=0.03)
            for t in np.linspace(-math.pi, math.pi, 8, endpoint=False)), key=lambda s: s.cost)
q = best.x; e = np.array([[*(np.subtract(model(q, o)[:2], p[:2]))] for o, p in rec]); rms = float(np.sqrt((e ** 2).sum(1).mean()))
print(f"\ncamera on the robot: {q[3]*100:+.1f} cm ahead, {q[4]*100:+.1f} cm left, turned {math.degrees(wrap(q[5])):.1f} deg; rms {rms*100:.1f} cm")
if rms < 0.06:
    json.dump({"x": q[3], "y": q[4], "yaw": wrap(q[5]), "rms_m": rms, "pictures": len(rec), "date": time.strftime("%Y-%m-%d")},
              open(ceiling.MOUNT, "w"), indent=1); print("saved", ceiling.MOUNT)
else: print("fit too loose: not saved")
