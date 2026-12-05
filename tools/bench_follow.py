#!/usr/bin/env python3
"""Go round the METAL/WOOD workbench by touch, starting and ending under the
floor camera (buzzkill-7). Bench on the robot's right the whole way.

The bench's faces do not show to the light bumpers (dark, IR-absorbing; see
docs/odometry-and-sensors.md), but they stop the bumper. So along each side
the robot steers slightly into the face (at most 12 deg) and touches it
every few tens of cm. Every touch is a fix: the face is in the map, so the
robot's centre is one radius from it, which resets the across-side
coordinate; two touches on one side also give the heading error (the angle
between odometry's track and the face). Odometry carries only the distance
along each side and the corners.

    python3 tools/bench_follow.py
"""
import json, math, os, sys, time
from roomba_link import Robot
from shop_loop import camera_fix, Odom, fmt, wrap, back, spin, go

R = 0.173                       # bumper radius, m
X_N, X_S = -1.19, -2.11         # bench faces, shop m (x-drive shop_model: METAL + WOOD)
Y_E, Y_W = -1.47, 1.28
PAST = 0.12                     # go this far past a face's end (beyond R) before turning
BIAS = 0.04                     # aim this far inside the face, so the robot keeps touching
MAX_IN = math.radians(12)       # steepest approach to the face
V = 120.0                       # mm/s along a side
OUT = os.environ.get("SHOP_LOOP_OUT", ".")

# One side: travel heading, the face's normal pointing at the bench (into the
# face), the face's coordinate along that normal, and where the side ends
# along the travel direction. Heading: 0 = north (+x), 90 = west (+y).
def side(name, heading_deg, face_axis, face_val, end_val):
    return {"name": name, "th": math.radians(heading_deg), "axis": face_axis, "face": face_val, "end": end_val}
SIDES = [
    side("north face, going east",  -90, "x", X_N, Y_E - R - PAST),   # bench to the south (-x)
    side("east face, going south",  180, "y", Y_E, X_S - R - PAST),   # bench to the west (+y)
    side("south face, going west",   90, "x", X_S, Y_W + R + PAST),   # bench to the north (+x)
    side("west face, going north",    0, "y", Y_W, X_N + R + PAST),   # bench to the east (-y)
    side("north face, going east",  -90, "x", X_N, 0.0),              # back to the camera's side
]

def geom(s):
    """Unit travel u, unit normal into the bench m, and the right-hand sign."""
    u = (math.cos(s["th"]), math.sin(s["th"]))
    m = (math.cos(s["th"] - math.pi / 2), math.sin(s["th"] - math.pi / 2))   # right of travel
    return u, m

def run_side(bot, od, s, log):
    u, m = geom(s)
    ax = 0 if s["axis"] == "x" else 1
    along_ax = 1 - ax
    sgn_end = u[along_ax]                       # +1 if the along coordinate grows
    contact = s["face"] - m[ax] * R             # centre coordinate at contact
    last_fix = None; bumps = 0; stuck = 0; last_bump_along = None
    t0 = time.time()
    while time.time() - t0 < 90:
        x, y, th = od.get(); p = (x, y)
        along = p[along_ax]
        if (along - s["end"]) * sgn_end >= 0: break
        f = bot.sensors
        if f.get(7, 0) & 12: raise RuntimeError("wheel drop")
        if f.get(7, 0) & 3:
            bumps += 1; bits = f[7] & 3
            pose = od.get()
            if bits & 1 or bits == 3:           # right (bench side) or square: a fix
                lat_odom = pose[ax]
                fix = {"t": time.time(), "side": s["name"], "bits": bits, "odom": pose, "err_cm": 100 * (lat_odom - contact) * -m[ax]}
                if last_fix is not None:
                    d = (pose[0] - last_fix[0], pose[1] - last_fix[1])
                    D = d[0] * u[0] + d[1] * u[1]; Lt = d[0] * -m[0] + d[1] * -m[1]
                    if D > 0.25:
                        phi = math.atan2(Lt, D)          # odometry's track turned away from the face by phi
                        if abs(phi) < math.radians(20):
                            od.adjust(dth=-0.7 * phi); fix["dth_deg"] = round(math.degrees(-0.7 * phi), 1)
                od.set_axis(ax, contact)                 # across-side coordinate = one radius from the face
                last_fix = od.get()[:2]; fix["after"] = od.get(); log.append(fix)
                print(f"    touch {s['name'][:5]}: off by {fix['err_cm']:+.1f} cm"
                      + (f", heading {fix['dth_deg']:+.1f} deg" if "dth_deg" in fix else ""), flush=True)
            else:
                log.append({"t": time.time(), "side": s["name"], "bits": bits, "odom": pose, "event": "left bump"})
                print(f"    left bump (not the bench) at {fmt(pose)}", flush=True)
            if last_bump_along is not None and abs(along - last_bump_along) < 0.03:
                stuck += 1
            else:
                stuck = 0
            last_bump_along = along
            if stuck >= 2:                     # something in the way: step out round it
                print("    blocked: stepping out", flush=True)
                back(bot, 0.08); spin(bot, 0.8); go(bot, 0.20); spin(bot, -0.8); stuck = 0
            else:
                back(bot, 0.04); spin(bot, 0.35 if bits & 1 else -0.35)
            continue
        # steer toward a line just inside the face, never steeper than MAX_IN
        lat_gap = (contact - p[ax]) * m[ax] + BIAS          # >0: need to move toward the bench
        into = max(-MAX_IN, min(MAX_IN, 3.0 * lat_gap))
        want = s["th"] - into                               # right of travel is -angle
        err = wrap(want - th)
        w = max(-1.2, min(1.2, 3.0 * err))
        v = V if abs(err) < math.radians(30) else 0.0
        bot.drive(v + w * 117.5, v - w * 117.5); time.sleep(0.04)
    bot.drive(0, 0); time.sleep(0.2)
    return bumps

def turn_to(bot, od, th):
    t0 = time.time()
    while time.time() - t0 < 10:
        err = wrap(th - od.get()[2])
        if abs(err) < math.radians(3): break
        w = max(-1.0, min(1.0, 2.5 * err)); w = math.copysign(max(abs(w), 0.3), w)
        bot.drive(w * 117.5, -w * 117.5); time.sleep(0.04)
    bot.drive(0, 0); time.sleep(0.2)

def main():
    print("start fix from the floor camera ...", flush=True)
    fix = camera_fix()
    if not fix: raise SystemExit("floor camera does not see the robot")
    x0, y0, th0, n = fix; print(f"start {fmt((x0, y0, th0))} ({n} sightings)", flush=True)
    bot = Robot(); time.sleep(0.5); od = Odom(bot, x0, y0, th0); log = []
    t_start = time.time()
    try:
        bot.song([(72, 10), (79, 10)])
        # get to the north face's line, east of the start, ready to follow
        from shop_loop import drive_to
        drive_to(bot, od, X_N + R + 0.12, min(y0, 0.0), log)
        for s in SIDES:
            print(f"{s['name']}", flush=True)
            turn_to(bot, od, s["th"])
            b = run_side(bot, od, s, log)
            print(f"  end {fmt(od.get())}  bumps {b}  path {od.path:.1f} m", flush=True)
        print("home: under the camera", flush=True)
        drive_to(bot, od, x0, y0, log)
        bot.song([(79, 10), (72, 14)])
    finally:
        bot.close()
    p = od.get()
    print(f"done in {time.time()-t_start:.0f} s, {od.path:.1f} m; checking with the floor camera ...", flush=True)
    end = camera_fix(secs=25)
    if end:
        ex, ey, eth, n = end
        print(f"odometry says {fmt(p)}\ncamera says   {fmt((ex, ey, eth))}  ({n} sightings)")
        print(f"odometry error: {100*math.hypot(p[0]-ex, p[1]-ey):.1f} cm, heading {math.degrees(wrap(p[2]-eth)):+.1f} deg")
        print(f"distance from the start point: {100*math.hypot(ex-x0, ey-y0):.1f} cm")
    json.dump({"start": fix, "end": end, "log": log}, open(os.path.join(OUT, "bench-follow.json"), "w"), indent=1, default=str)

if __name__ == "__main__":
    main()
