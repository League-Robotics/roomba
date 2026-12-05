#!/usr/bin/env python3
"""Go round the METAL/WOOD workbench on straight lines, with a few deliberate
taps, starting and ending under the floor camera (buzzkill-7).

    python3 tools/bench_loop.py

Each side is a straight line parallel to the bench face, CLEAR (10 cm) out
from it, driven on encoder odometry. The bench is on the robot's right the
whole way. Twice per side the robot stops, turns 30 deg toward the face, creeps
in until the bumper touches, and backs out the same way. A touch puts the
robot's centre one bumper radius from a face that is in the map, so it resets
the across-side coordinate; the drift between the two touches of one side
gives odometry's heading error, which is then corrected. The next side's
face fixes the other axis. The bench faces do not show to the light bumpers
(docs/odometry-and-sensors.md), so touching is the only way to sense them.

An unplanned bump while cruising: on the right (bench side) it is used as a
fix and the robot carries on; otherwise it backs off, steps round and re-aims.
"""
import argparse, json, math, os, time
from roomba_link import Robot
from shop_loop import Odom, camera_fix, drive_to, fmt, snap, wrap

R = 0.173                       # bumper radius, m
CLEAR = 0.20                    # gap between bumper and face on the lines
OFF = R + CLEAR
X_N, X_S = -1.19, -2.11         # bench faces, shop m (x-drive shop_model: METAL + WOOD)
Y_E, Y_W = -1.47, 1.28
LX_N, LX_S, LY_E, LY_W = X_N + OFF, X_S - OFF, Y_E - OFF, Y_W + OFF
V = 200.0                       # mm/s on the lines
V_TAP = 80.0
TAP_IN = math.radians(45)
TAP_MAX = 0.70                  # give up a tap after this much creeping, m
HALF_B = 117.5
OUT = os.environ.get("SHOP_LOOP_OUT", ".")

# name, heading (deg; 0 = north/+x, 90 = west/+y), face axis (0 = x, 1 = y),
# face, line, end of the side (along coordinate; None = the start's), taps
# (along coordinates), camera to photograph at the end.
SIDES = [
    ("north face, east-bound",  -90, 0, X_N, LX_N, LY_E, [-0.20, -1.10], None),
    ("east face, south-bound",  180, 1, Y_E, LY_E, LX_S, [-1.25, -1.80], "angst-1"),
    ("south face, west-bound",   90, 0, X_S, LX_S, LY_W, [-1.40, 0.95], "angst-6"),
    ("west face, north-bound",    0, 1, Y_W, LY_W, LX_N, [-2.05, -1.50], None),
    ("north face, east-bound",  -90, 0, X_N, LX_N, None, [1.25, 0.30], None),
]

def unit(th): return (math.cos(th), math.sin(th))
def right_of(th): return unit(th - math.pi / 2)        # points at the bench

def stop(bot): bot.drive(0, 0); time.sleep(0.25)

def check(bot, od):
    """Stop on a wheel drop, or when odometry has had no encoder frame for 0.5 s."""
    if bot.sensors.get(7, 0) & 12: raise RuntimeError("wheel drop")
    if time.time() - od.t_frame > 0.5:
        bot.drive(0, 0); raise RuntimeError("odometry is stale (no encoder frames); stopping")

def turn_to(bot, od, th):
    t0 = time.time()
    while time.time() - t0 < 10:
        err = wrap(th - od.get()[2])
        if abs(err) < math.radians(2): break
        check(bot, od)
        w = max(-1.0, min(1.0, 2.5 * err)); w = math.copysign(max(abs(w), 0.25), w)
        bot.drive(w * HALF_B, -w * HALF_B); time.sleep(0.04)
    stop(bot)

def straight(bot, od, th, v, dist, stop_on_bump=True):
    """Hold heading th for dist metres (v<0 reverses). Returns bump bits or 0."""
    p0 = od.path; t0 = time.time()
    while od.path - p0 < dist and time.time() - t0 < 20:
        check(bot, od); b = bot.sensors.get(7, 0)
        if stop_on_bump and v > 0 and b & 3:
            stop(bot); return b & 3
        w = max(-0.6, min(0.6, 3.0 * wrap(th - od.get()[2])))
        bot.drive(v + w * HALF_B, v - w * HALF_B); time.sleep(0.04)
    stop(bot); return 0

def tap(bot, od, s, log):
    """Touch the face once. Returns d: how much farther from the face odometry
    thought the robot was than it really was (m), or None on a miss."""
    name, hd, ax, face, line, end, taps, cam = s
    th = math.radians(hd); m = right_of(th)
    turn_to(bot, od, th - TAP_IN)
    p0 = od.path
    bits = straight(bot, od, th - TAP_IN, V_TAP, TAP_MAX)
    went = od.path - p0
    d = None
    if bits:
        pose = od.get()
        contact = face - m[ax] * R
        d = (pose[ax] - contact) * -m[ax]
        od.set_axis(ax, contact)
        log.append({"t": time.time(), "event": "tap", "side": name, "bits": bits, "odom": pose, "d_cm": 100 * d})
        print(f"    tap: odometry was {100*d:+.1f} cm off across the side", flush=True)
    else:
        log.append({"t": time.time(), "event": "tap miss", "side": name, "odom": od.get()})
        print("    tap: no touch (missed the face)", flush=True)
    straight(bot, od, th - TAP_IN, -V_TAP, went)
    turn_to(bot, od, th)
    return d

def run_side(bot, od, s, end_along, log):
    name, hd, ax, face, line, end, taps, cam = s
    th = math.radians(hd); u = unit(th); m = right_of(th); al = 1 - ax; sg = u[al]
    pending = list(taps); obstacles = 0
    last = {"along": None}                     # along coordinate of the last touch of this face

    def heading_from(d, what):
        """A touch of this face, d metres closer than odometry thought: the drift
        since the last touch is odometry's heading error toward the bench."""
        here = od.get()[al]
        if last["along"] is not None:
            D = (here - last["along"]) * sg
            if D > 0.15:
                dth = max(-0.35, min(0.35, d / D))
                od.adjust(-dth)
                print(f"    heading corrected {math.degrees(-dth):+.1f} deg over {D:.2f} m", flush=True)
                log.append({"t": time.time(), "event": "heading", "side": name, "dth_deg": math.degrees(-dth), "from": what})
            elif what == "bump":               # bumped again right away: certainly pointing in
                od.adjust(math.radians(-8))
                print("    heading corrected -8 deg (second bump within 15 cm)", flush=True)
        last["along"] = here

    t0 = time.time()
    while time.time() - t0 < 120:
        x, y, oth = od.get(); p = (x, y)
        if (p[al] - end_along) * sg >= 0: break
        if pending and (p[al] - pending[0]) * sg >= 0:
            stop(bot); pending.pop(0)
            d = tap(bot, od, s, log)
            if d is not None: heading_from(d, "tap")
            continue
        check(bot, od); b = bot.sensors.get(7, 0)
        if b & 3:
            stop(bot); pose = od.get()
            if b & 3 == 1:                         # right only: the bench
                contact = face - m[ax] * R
                d = (pose[ax] - contact) * -m[ax]
                od.set_axis(ax, contact)
                print(f"    bumped the bench: odometry was {100*d:+.1f} cm off", flush=True)
                log.append({"t": time.time(), "event": "bench bump", "side": name, "odom": pose, "d_cm": 100 * d})
                heading_from(d, "bump")
                straight(bot, od, oth, -100, 0.08, stop_on_bump=False)
                turn_to(bot, od, th + math.radians(45))
                straight(bot, od, th + math.radians(45), 120, 0.15)
            else:
                obstacles += 1
                print(f"    bump ({'left' if b & 3 == 2 else 'front'}) at {fmt(pose)}", flush=True)
                log.append({"t": time.time(), "event": "bump", "side": name, "bits": b & 3, "odom": pose})
                if obstacles > 4: raise RuntimeError("blocked on this side; stopping")
                straight(bot, od, oth, -100, 0.10, stop_on_bump=False)
                turn_to(bot, od, th - math.radians(45) if b & 3 == 2 else th + math.radians(45))
                straight(bot, od, od.get()[2], 120, 0.20)
            continue
        lat = (p[ax] - line) * m[ax]               # >0: closer to the bench than the line
        want = th + max(-0.26, min(0.26, 2.5 * lat))
        err = wrap(want - oth)
        w = max(-0.8, min(0.8, 3.0 * err))
        v = V if abs(err) < math.radians(25) else 0.0
        bot.drive(v + w * HALF_B, v - w * HALF_B); time.sleep(0.04)
    stop(bot)
    if cam: snap(cam, f"bench-loop-{cam}.jpg")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--resume", help="x,y,hdg_deg: carry on from this pose (a guess; the next tap fixes it)")
    ap.add_argument("--side", type=int, default=0, help="with --resume: the side to carry on with")
    ap.add_argument("--home", default="0.07,0.08,175", help="with --resume: the start pose x,y,hdg_deg")
    a = ap.parse_args()
    sides = SIDES
    if a.resume:
        x0, y0, h0 = map(float, a.home.split(",")); th0 = math.radians(h0)
        fix = (x0, y0, th0, 0)
        rx, ry, rh = map(float, a.resume.split(","))
        sides = [list(sd) for sd in SIDES[a.side:]]
        al = 1 - sides[0][2]; sg = unit(math.radians(sides[0][1]))[al]
        here = (rx, ry)[al]
        sides[0][6] = [t for t in sides[0][6] if (t - here) * sg > 0.15] or [here + 0.05 * sg]
        if (here - sides[0][6][0]) * sg < -0.15: sides[0][6].insert(0, here + 0.05 * sg)
        sides = [tuple(sd) for sd in sides]
        start_pose = (rx, ry, math.radians(rh))
    else:
        print("start fix from the floor camera ...", flush=True)
        fix = camera_fix()
        if not fix: raise SystemExit("floor camera does not see the robot")
        x0, y0, th0, n = fix; print(f"start {fmt((x0, y0, th0))} ({n} sightings)", flush=True)
        start_pose = (x0, y0, th0)
    bot = Robot(); time.sleep(0.5); od = Odom(bot, *start_pose); log = []
    t_start = time.time()
    try:
        bot.song([(72, 10), (79, 10)])
        if not a.resume: drive_to(bot, od, LX_N, min(y0, 0.0), log)
        for s in sides:
            print(s[0], flush=True)
            turn_to(bot, od, math.radians(s[1]))
            run_side(bot, od, s, s[5] if s[5] is not None else y0, log)
            print(f"  end {fmt(od.get())}  path {od.path:.1f} m", flush=True)
        print("home: under the camera", flush=True)
        drive_to(bot, od, x0, y0, log)
        turn_to(bot, od, th0)
        bot.song([(79, 10), (72, 14)])
    finally:
        bot.close()
    p = od.get()
    taps = sum(1 for e in log if e.get("event") == "tap")
    other = sum(1 for e in log if e.get("event") in ("bump", "bench bump"))
    print(f"done in {time.time()-t_start:.0f} s, {od.path:.1f} m, {taps} taps, {other} other bumps; "
          "checking with the floor camera ...", flush=True)
    end = camera_fix(secs=25)
    if end:
        ex, ey, eth, n = end
        print(f"odometry says {fmt(p)}\ncamera says   {fmt((ex, ey, eth))}  ({n} sightings)")
        print(f"odometry error: {100*math.hypot(p[0]-ex, p[1]-ey):.1f} cm, heading {math.degrees(wrap(p[2]-eth)):+.1f} deg")
        print(f"distance from the start point: {100*math.hypot(ex-x0, ey-y0):.1f} cm")
        print("finishing on the floor camera ...", flush=True)
        from roomba_link import Pose
        from goto import goto, turn_to as cam_turn
        pose = Pose("buzzkill-7", 70); bot = Robot(); time.sleep(0.5)
        try:
            pose.wait(10); goto(bot, pose, 100 * x0, 100 * y0, arrive_cm=4); cam_turn(bot, pose, th0)
        except Exception as e:
            print("camera finish failed:", e)
        finally:
            bot.close(); time.sleep(1.5)
            if pose.x is not None: print(f"home at ({pose.x:+.1f}, {pose.y:+.1f}) cm, hdg {math.degrees(pose.th):.0f}")
            pose.close()
    json.dump({"start": fix, "end": end, "odom_end": p, "log": log},
              open(os.path.join(OUT, f"bench-loop-{int(t_start)}.json"), "w"), indent=1, default=str)

if __name__ == "__main__":
    main()
