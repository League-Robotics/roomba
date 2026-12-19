#!/usr/bin/env python3
"""Measure the HuskyLens's place on the robot: where the turning centre is in its picture, its scale, and its yaw.

    python3 tools/husky_calib.py drive [out.jsonl]     from the dock: back out, go under tag 13, turn both ways, run west and back
    uv run --no-project --with numpy python tools/husky_calib.py fit out.jsonl     writes tools/husky_model.json

`drive` records every HuskyLens reply (tag corners) with the wheels' position at that moment. `fit` needs no
trusted start: turning on the spot, a tag's corners circle the pixel straight above the turning centre, which
becomes the lens centre (so tilt and mount offset need no numbers of their own); the tags' size in pixels gives
focal length over ceiling height; the straight run gives the yaw between the picture and the robot's front.
"""
import json, math, os, sys, threading, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.dirname(os.path.abspath(__file__))
HOST = os.environ.get("ROOMBA_HOST", "kjarr.home")

def drive(out):
    from roomba_link import Robot
    from shop_loop import Odom, WHEELBASE, wrap
    from undock import undock
    f = open(out, "a"); bot = Robot(HOST); time.sleep(1.2)
    if not bot.sensors: bot.close(); raise SystemExit("no sensor stream: asleep?")
    od = Odom(bot, -1.123, 0.074, math.pi); phase = ["docked"]; stop = []
    def watch():
        seen = 0
        while not stop:
            try:
                h = json.load(urllib.request.urlopen(f"http://{HOST}:8080/state.json?idle", timeout=2))["husky"]
                if h.get("ok") and h.get("boxes") and h["last_seen"] != seen:
                    seen = h["last_seen"]; f.write(json.dumps({"t": seen, "phase": phase[0], "odom": od.get(), "boxes": h["boxes"]}) + "\n"); f.flush()
            except Exception as e: print("eyes:", repr(e), flush=True)
            time.sleep(0.07)
    threading.Thread(target=watch, daemon=True).start()
    def check():
        s = bot.sensors
        if time.time() - bot.log[-1][0] > 0.8: raise RuntimeError("sensor stream stopped")
        if s.get(7, 0) & 3: raise RuntimeError(f"bump (bits {s[7]}) at {od.get()}")
        if s.get(7, 0) & 12 or s.get(35) not in (2, 3): raise RuntimeError(f"wheel drop or left Safe mode: {s.get(7)}, mode {s.get(35)}")
    def rest(sec, name=None):
        if name: phase[0] = name
        t = time.time()
        while time.time() - t < sec: bot.drive(0, 0); time.sleep(0.05)
    def turn_to(goal):
        t = time.time()
        while abs(e := wrap(goal - od.get()[2])) > 0.03 and time.time() - t < 25:
            check(); w = math.copysign(max(0.25, min(0.6, 1.5 * abs(e))), e); bot.drive(w * WHEELBASE / 2, -w * WHEELBASE / 2); time.sleep(0.04)
        rest(0.5)
    def spin(total, w=0.35):
        th = od.get()[2]; done = 0.0; t = time.time()
        while done < abs(total) and time.time() - t < 80:
            check(); s = math.copysign(w, total) * WHEELBASE / 2; bot.drive(s, -s); time.sleep(0.04)
            n = od.get()[2]; done += abs(n - th); th = n
        rest(0.5)
    def go(dist, v=80):
        p0 = od.path; h = od.get()[2]; t = time.time()
        while od.path - p0 < dist and time.time() - t < 30:
            check(); w = 1.5 * wrap(h - od.get()[2]); bot.drive(v + w * WHEELBASE / 2, v - w * WHEELBASE / 2); time.sleep(0.04)
        rest(0.5)
    try:
        rest(2.5)
        if bot.sensors.get(34):
            phase[0] = "undock"
            if not undock(bot): raise RuntimeError("still on the dock")
        rest(2, "undocked"); print("off the dock at", od.get(), flush=True)
        phase[0] = "to spot"; turn_to(-math.pi / 2); go(0.50); rest(2, "spot"); print("at the spot", od.get(), flush=True)
        phase[0] = "spin ccw"; spin(2.5 * math.pi); rest(1.5, "still")
        phase[0] = "spin cw"; spin(-2.5 * math.pi); rest(1.5, "still")
        phase[0] = "turn"; turn_to(math.pi / 2); rest(1.5, "still")
        phase[0] = "run west"; go(0.9); rest(1.5, "still")
        phase[0] = "turn"; turn_to(-math.pi / 2); rest(1.5, "still")
        phase[0] = "run east"; go(0.9); rest(2, "end")
        print("done at", od.get(), flush=True)
    except RuntimeError as e: print("STOPPED:", e, flush=True)
    finally: stop.append(1); bot.close()

def fit(path):
    import numpy as np
    rows = [json.loads(l) for l in open(path)]; old = json.load(open(os.path.join(HERE, "husky_model.json")))
    tags = json.load(open(os.path.join(HERE, "ceiling_model.json"))); side = tags["side"]
    # 1. the turning centre in the picture: each corner of a tag keeps its distance from it through a turn
    A, B = [], []
    for ph in ("spin ccw", "spin cw"):
        tracks = {}
        for r in rows:
            if r["phase"] != ph: continue
            for b in r["boxes"]:
                for k, c in enumerate(b["corners"]): tracks.setdefault((b["id"], k), []).append(c)
        for key, pts in tracks.items():
            p = np.array(pts)
            if len(p) < 12: continue
            # x^2 + y^2 = 2 a x + 2 b y + c, one c per track: subtract the track's mean
            q = p - p.mean(0); A.append(2 * q); B.append((p ** 2).sum(1) - (p ** 2).sum(1).mean())
            print(f"  {ph} tag {key[0]} corner {key[1]}: {len(p)} points")
    A, B = np.vstack(A), np.hstack(B); c0 = np.linalg.lstsq(A, B, rcond=None)[0]; res = A @ c0 - B
    print(f"turning centre in the picture: ({c0[0]:.1f}, {c0[1]:.1f}) px; residual {np.sqrt((res ** 2).mean()) / 2 / 40:.2f} px at 40 px out")
    # 2. scale: a tag's side in pixels, near the centre, against its real side and height
    px = []
    for r in rows:
        for b in r["boxes"]:
            if str(b["id"]) not in tags["tags"] or r["phase"] == "undock": continue
            q = np.array(b["corners"]); d = np.linalg.norm(q.mean(0) - c0); k = (*tags["tags"][str(b["id"])], 1.0)[3]
            s = np.mean([np.linalg.norm(q[i] - q[(i + 1) % 4]) for i in range(4)]); px.append((d, s * k, b["id"]))
    px = np.array(px); near = px[px[:, 0] < 60]
    for i in sorted(set(px[:, 2])):
        for lo, hi in ((0, 40), (40, 80), (80, 120), (120, 200)):
            m = px[(px[:, 2] == i) & (px[:, 0] >= lo) & (px[:, 0] < hi)]
            if len(m): print(f"  tag {int(i)} at {lo}-{hi} px out: side {np.median(m[:, 1]):.2f} px (x height factor), {len(m)} sightings")
    s0 = float(np.median(near[:, 1])); z = old["lens"][7]; f = s0 * z / side
    print(f"tag side {s0:.2f} px near the centre -> f = {f:.1f} px for a ceiling {z} m up")
    # 3. yaw: the camera's own track on the straight runs against the heading it reports
    import ceiling
    m = {"lens": [f, float(c0[0]), float(c0[1]), 0.0, 0.0, 0.0, 0.0, z], "side": side, "tags": tags["tags"]}
    def cam(r): return ceiling.fit_pose({b["id"]: np.array(b["corners"])[[1, 0, 3, 2]] - 0.5 for b in r["boxes"]}, m)
    yaws = []
    for ph in ("run west", "run east"):
        P = np.array([p for r in rows if r["phase"] == ph and (p := cam(r))])
        if len(P) < 6: print(f"  {ph}: only {len(P)} fixes"); continue
        d = P[-1, :2] - P[0, :2]; way = math.atan2(d[1], d[0]); u = d / np.linalg.norm(d)
        off = (P[:, :2] - P[0, :2]) @ np.array([-u[1], u[0]])
        th = math.atan2(np.sin(P[:, 2]).mean(), np.cos(P[:, 2]).mean()); yaws.append(ceiling.wrap(th - way))
        print(f"  {ph}: {len(P)} fixes over {np.linalg.norm(d):.2f} m heading {math.degrees(way):.1f}, sideways scatter {100 * off.std():.1f} cm, camera heading {math.degrees(th):.1f} -> yaw {math.degrees(yaws[-1]):.1f}")
    yaw = math.atan2(sum(map(math.sin, yaws)), sum(map(math.cos, yaws)))
    mount = {"x": 0.0, "y": 0.0, "yaw": yaw}
    # how well it hangs together: the position while turning on the spot, and the docked position against dock.json's
    for ph in ("docked", "spin ccw", "spin cw", "end"):
        P = np.array([p for r in rows if r["phase"] == ph and (p := ceiling.robot_pose({b["id"]: np.array(b["corners"])[[1, 0, 3, 2]] - 0.5 for b in r["boxes"]}, m, mount))])
        if len(P): print(f"  {ph}: ({P[:, 0].mean():+.3f}, {P[:, 1].mean():+.3f}) spread {100 * P[:, :2].std(0).max():.1f} cm, heading {math.degrees(math.atan2(np.sin(P[:, 2]).mean(), np.cos(P[:, 2]).mean())):.1f}, {len(P)} fixes")
    new = {"lens": [round(v, 3) for v in m["lens"]], "width": 320, "height": 240, "mount": {k: round(v, 4) for k, v in mount.items()},
           "calibrated": True, "date": time.strftime("%Y-%m-%d"),
           "how": "tools/husky_calib.py: lens centre = the pixel above the turning centre (two turns on the spot under tag 13), so tilt and mount offset are in it; "
                  "f from the tags' size near the centre for the ceiling height given; yaw from a straight run each way. No lens bend measured. "
                  "lens = f, cx, cy, k1, k2, tilt x, tilt y, ceiling height above the lens (m), as in ceiling_model.json; tags and their side come from there"}
    print(json.dumps(new, indent=1))
    if "--write" in sys.argv: json.dump(new, open(os.path.join(HERE, "husky_model.json"), "w"), indent=1); print("written")

if __name__ == "__main__":
    if sys.argv[1] == "drive": drive(sys.argv[2] if len(sys.argv) > 2 else "husky_calib.jsonl")
    else: fit(sys.argv[2])
