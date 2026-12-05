#!/usr/bin/env python3
"""Odometry calibration run: drive a set of moves, stopping after each, and
record the AprilCam pose and wheel encoder counts at every stop.

    tools/odom_test.py [--reps 2] [-o odom-run.json]
    uv run --with numpy python tools/odom_fit.py odom-run.json

Starts by driving (camera-steered) to the field centre facing 0 deg. Each move
is open loop (fixed wheel speeds for a fixed time); between moves the robot
stands still 1.5 s and the stop's pose is the median of the camera poses in
its last second, so camera latency does not matter.
"""
import argparse, json, math, statistics, time
from roomba_link import Pose, Robot
from goto import goto, turn_to

# (name, right mm/s, left mm/s, seconds)
MOVES = [
    ("fwd 100",  100,  100, 3.0), ("back 100", -100, -100, 3.0),
    ("fwd 200",  200,  200, 1.5), ("back 200", -200, -200, 1.5),
    ("spin ccw", 100, -100, 7.4), ("spin cw",  -100,  100, 7.4),
    ("arc left", 150,   75, 3.0), ("arc back", -150,  -75, 3.0),
    ("arc right", 75,  150, 3.0), ("arc back2", -75, -150, 3.0),
]

def wrap16(d): return (d + 32768) % 65536 - 32768

def stop_sample(bot, pose, settle=1.5):
    t0 = time.time(); time.sleep(settle)
    ps = [p for p in pose.log if p[0] > t0 + settle - 1.0]
    while len(ps) < 3 and time.time() - t0 < settle + 3.0:   # tag dropped out: wait a little
        time.sleep(0.2); ps = [p for p in pose.log if p[0] > t0]
    if not ps: raise RuntimeError("no camera poses during stop")
    th0 = ps[-1][3]
    th = th0 + statistics.median(((p[3] - th0 + math.pi) % (2 * math.pi)) - math.pi for p in ps)
    f = bot.sensors
    return {"t": time.time(), "x": statistics.median(p[1] for p in ps),
            "y": statistics.median(p[2] for p in ps), "th": th,
            "enc_l": f[43], "enc_r": f[44], "n_cam": len(ps)}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=2)
    ap.add_argument("-o", default="odom-run.json")
    a = ap.parse_args()
    pose = Pose(); pose.wait(); bot = Robot(); time.sleep(0.5)
    run = {"moves": [], "stops": []}
    try:
        goto(bot, pose, 0, 0); turn_to(bot, pose, 0.0)
        run["stops"].append(stop_sample(bot, pose))
        # Unwrap encoder counts as we go (they are 16-bit and roll over).
        for rep in range(a.reps):
            for name, r, l, secs in MOVES:
                t0 = time.time()
                while time.time() - t0 < secs:
                    bot.drive(r, l); time.sleep(0.05)
                bot.drive(0, 0)
                st = stop_sample(bot, pose); prev = run["stops"][-1]
                st["d_l"] = wrap16(st["enc_l"] - prev["enc_l"])
                st["d_r"] = wrap16(st["enc_r"] - prev["enc_r"])
                run["moves"].append({"name": name, "r": r, "l": l, "secs": secs})
                run["stops"].append(st)
                print(f"{rep} {name:9s} cam dx={st['x']-prev['x']:6.1f} dy={st['y']-prev['y']:6.1f} "
                      f"dth={math.degrees(st['th']-prev['th']):7.1f}  enc dl={st['d_l']:6d} dr={st['d_r']:6d}", flush=True)
    finally:
        bot.close(); pose.close()
        json.dump(run, open(a.o, "w"), indent=1)
        print("saved", a.o)

if __name__ == "__main__":
    main()
