#!/usr/bin/env python3
"""Drive a Roomba through field waypoints, steering by its AprilCam pose.

    tools/goto.py 25,-15 25,15 -25,15 -25,-15
    tools/goto.py --tag 70 --camera angst-4 --host kjarr.home 0,0
    tools/goto.py 0,0@90        # then turn to face 90 deg

Runs on the Mac; wheel speeds go to roomba-drive-server on the Pi.
"""
import argparse, math, time
from roomba_link import Pose, Robot

WHEELBASE = 235.0       # mm, Create 2
V_MAX = 120.0           # mm/s
W_MAX = 1.2             # rad/s
SPIN_FIRST = math.radians(25)

def wrap(a): return (a + math.pi) % (2 * math.pi) - math.pi

def turn_to(bot, pose, th, tol=math.radians(2), timeout=15):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if not pose.fresh(): bot.drive(0, 0); time.sleep(0.05); continue
        err = wrap(th - pose.th)
        if abs(err) < tol: break
        w = max(-W_MAX, min(W_MAX, 2.5 * err))
        w = math.copysign(max(abs(w), 0.25), w)
        bot.drive(w * WHEELBASE / 2, -w * WHEELBASE / 2); time.sleep(0.05)
    bot.drive(0, 0); time.sleep(0.4)

def goto(bot, pose, wx, wy, arrive_cm=3.0, timeout=30):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if not pose.fresh():
            bot.drive(0, 0); time.sleep(0.05)
            if time.time() - pose.t > 3: raise RuntimeError("lost the tag; stopped")
            continue
        dx, dy = wx - pose.x, wy - pose.y
        dist = math.hypot(dx, dy)
        if dist < arrive_cm: break
        err = wrap(math.atan2(dy, dx) - pose.th)
        w = max(-W_MAX, min(W_MAX, 2.5 * err))
        v = 0.0 if abs(err) > SPIN_FIRST else min(V_MAX, 40 + 8 * dist) * math.cos(err)
        bot.drive(v + w * WHEELBASE / 2, v - w * WHEELBASE / 2); time.sleep(0.05)
    bot.drive(0, 0); time.sleep(0.4)
    return math.hypot(wx - pose.x, wy - pose.y)

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("waypoints", nargs="+", help="x,y in field cm, optionally @heading_deg")
    ap.add_argument("--tag", type=int, default=70)
    ap.add_argument("--camera", default="angst-4")
    ap.add_argument("--host", default="kjarr.home")
    a = ap.parse_args()
    pose = Pose(a.camera, a.tag); pose.wait()
    bot = Robot(a.host)
    print(f"start  x={pose.x:6.1f} y={pose.y:6.1f} hdg={math.degrees(pose.th):6.1f}")
    try:
        for w in a.waypoints:
            xy, _, hd = w.partition("@")
            wx, wy = map(float, xy.split(","))
            miss = goto(bot, pose, wx, wy)
            if hd: turn_to(bot, pose, math.radians(float(hd)))
            print(f"at ({wx:5.1f},{wy:5.1f})  x={pose.x:6.1f} y={pose.y:6.1f} "
                  f"hdg={math.degrees(pose.th):6.1f} miss={miss:4.1f} cm")
    finally:
        bot.close(); pose.close()

if __name__ == "__main__":
    main()
