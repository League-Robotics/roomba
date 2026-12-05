#!/usr/bin/env python3
"""Drive laps (camera-steered) while dead reckoning from the encoders alone,
and report how far the odometry drifts from the camera.

    tools/odom_laps.py [--laps 3] [--kL 0.4395 --kR 0.4419 --B 234.6]

Odometry starts at the camera pose and is never corrected afterwards.
"""
import argparse, math, time
from roomba_link import Pose, Robot
from goto import goto, turn_to
from odom_fit import predict

ap = argparse.ArgumentParser()
ap.add_argument("--laps", type=int, default=3)
ap.add_argument("--kL", type=float, default=0.4395)
ap.add_argument("--kR", type=float, default=0.4419)
ap.add_argument("--B", type=float, default=234.6)
ap.add_argument("--nominal", action="store_true", help="use 0.4446/0.4446/235")
a = ap.parse_args()
c = {"kL": 0.4446, "kR": 0.4446, "B": 235.0} if a.nominal else {"kL": a.kL, "kR": a.kR, "B": a.B}
W = [(30, -15), (30, 15), (-30, 15), (-30, -15)]

pose = Pose(); pose.wait(); bot = Robot(); time.sleep(0.5)
def wrap16(d): return (d + 32768) % 65536 - 32768
try:
    goto(bot, pose, *W[-1]); time.sleep(1.0)
    ox, oy, oth = 10 * pose.x, 10 * pose.y, pose.th
    le, re = bot.sensors[43], bot.sensors[44]
    path = 0.0
    print(f"start x={pose.x:.1f} y={pose.y:.1f}   constants {c}")
    print(" lap  wp    path cm   pos err cm   heading err deg")
    for lap in range(a.laps):
        for i, (wx, wy) in enumerate(W):
            # drive, integrating odometry in small steps as frames arrive
            done = [False]
            import threading
            def drv():
                goto(bot, pose, wx, wy); done[0] = True
            th_ = threading.Thread(target=drv); th_.start()
            while not done[0] or th_.is_alive():
                f = bot.sensors; dl = wrap16(f[43] - le); dr = wrap16(f[44] - re)
                if dl or dr:
                    le, re = f[43], f[44]
                    dx, dy, dth = predict(c, dl, dr, oth); ox += dx; oy += dy; oth += dth
                    path += abs(c["kL"] * dl + c["kR"] * dr) / 2
                time.sleep(0.015)
            time.sleep(0.6)
            f = bot.sensors; dl = wrap16(f[43] - le); dr = wrap16(f[44] - re); le, re = f[43], f[44]
            dx, dy, dth = predict(c, dl, dr, oth); ox += dx; oy += dy; oth += dth
            e = math.hypot(ox / 10 - pose.x, oy / 10 - pose.y)
            eh = math.degrees((oth - pose.th + math.pi) % (2 * math.pi) - math.pi)
            print(f"  {lap}   {i}   {path/10:7.0f}   {e:9.1f}   {eh:+10.1f}", flush=True)
finally:
    bot.close(); pose.close()
