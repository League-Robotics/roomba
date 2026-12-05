#!/usr/bin/env python3
"""Creep at the +x field wall until the bumper closes, logging the light
bumper (IR proximity) signals against the camera's distance to the wall.

    tools/wall_test.py [--heading 0] [-o wall.json]

The wall's x is taken from where the bump happens (centre x + robot radius
along the heading), so no field survey is needed.
"""
import argparse, json, math, time
from roomba_link import Pose, Robot
from goto import goto, turn_to

RADIUS = 17.3   # cm, Create 2 bumper radius
NAMES = {46: "L", 47: "FL", 48: "CL", 49: "CR", 50: "FR", 51: "R"}

ap = argparse.ArgumentParser()
ap.add_argument("--heading", type=float, default=0.0, help="approach heading, deg (0 = straight at the wall)")
ap.add_argument("--start", type=float, default=15.0, help="start x, cm")
ap.add_argument("-o", default="wall.json")
a = ap.parse_args()
pose = Pose(); pose.wait(); bot = Robot(); time.sleep(0.5)
rows = []; bump = None
try:
    goto(bot, pose, a.start, 0); turn_to(bot, pose, math.radians(a.heading)); time.sleep(0.5)
    t0 = time.time()
    while time.time() - t0 < 25:
        f = bot.sensors
        rows.append({"t": time.time(), "x": pose.x, "y": pose.y, "th": pose.th, "cam_fresh": pose.fresh(),
                     **{str(k): f.get(k) for k in (7, 45, 46, 47, 48, 49, 50, 51)}})
        if f.get(7, 0) & 3:
            bump = f[7]; break
        bot.drive(50, 50); time.sleep(0.03)
    bot.drive(0, 0); time.sleep(0.8)
    end = (pose.x, pose.y, pose.th)
    print(f"bump bits={bump} (1 right, 2 left, 3 both) at x={end[0]:.1f} y={end[1]:.1f} hdg={math.degrees(end[2]):.0f}")
    t0 = time.time()
    while time.time() - t0 < 2.5:
        bot.drive(-100, -100); time.sleep(0.05)
    bot.drive(0, 0)
finally:
    bot.close(); pose.close()
    if bump is not None:
        wall_x = end[0] + RADIUS * math.cos(end[2])
        print(f"wall at x={wall_x:.1f} cm")
        for r in rows:
            r["front_gap_cm"] = (wall_x - r["x"]) / max(math.cos(r["th"]), 0.2) - RADIUS
    json.dump(rows, open(a.o, "w"))
    # table: gap vs signals, one row per 2 cm of gap
    last = None
    print(" gap cm   " + "  ".join(f"{n:>4s}" for n in NAMES.values()) + "  bits")
    for r in rows:
        g = r.get("front_gap_cm")
        if g is None or g > 30: continue
        if last is None or last - g >= 2 or r is rows[-1]:
            last = g
            print(f"  {g:5.1f}   " + "  ".join(f"{(r[str(k)] or 0):4d}" for k in NAMES) + f"  {r['45']:06b}")
