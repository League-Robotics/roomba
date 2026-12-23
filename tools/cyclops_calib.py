#!/usr/bin/env python3
"""Measure Cyclops's cameras: the up camera's lens and place, the front camera's, and where the tag on its back sits.

    P="uv run --no-project --with numpy --with scipy --with opencv-python-headless --with grpcio python3 tools/cyclops_calib.py"
    $P drive out.jsonl [MM] # under the floor camera: goes MM ahead first (out of the sun, say: it bleaches the tag), turns once on the
                            # spot in 12 steps, and moves 25 cm back and ahead twice
    $P fit out.jsonl[,out2.jsonl...] [LOOKS] [--write]

`drive` stands still for every measurement: the floor camera's place of the tag, and the corners of every 25h9 tag that the up and
front cameras see (cyclops_eyes.py). It drives through roomba-drive-server in Safe mode, so the bumper and the cliff sensors stop
it, and only while the floor camera sees the robot well inside its picture.
`fit` solves all stops together: the robot's place at each, the tag's place on it, the up camera's lens, tilt and place against the
ceiling tags of ceiling_model.json, and then the front camera's against the Robot Hub's wall tags. LOOKS adds stops elsewhere
for the front camera, one JSON a line: {"at": [x, y, th] by the up camera, "front": {tag: corners}}. --write saves cyclops_up.json and
cyclops_front.json, and prints the MOUNT line for cyclops_hub.py. The runs of 2026-12-23 are in docs/cyclops/.
"""
import json, math, os, sys, threading, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); HUB = os.path.join(HERE, "../../../home-projects/busboom-home-network/services/robot-hub")
sys.path[:0] = [HERE, os.path.join(HUB, "tools")]; os.environ.setdefault("APRILCAM", "buzzkill.home:5280")
import cv2, numpy as np
import ceiling, cyclops_hub as H
from cyclops_eyes import central, wall_place
WALL_SIDE = 0.155        # m: the wall tags, as tools/ceiling_model.json has them ("wall_side")
ceiling_edge = 480     # px: a tag further from the middle of the up camera's picture is up to 7 cm wrong, so it is left out when another is nearer
HOST = os.environ.get("CYCLOPS", "cyclops.home"); wrap = lambda a: math.remainder(a, 2 * math.pi)
UP_YAW = math.radians(-90)                      # the way it is mounted, roughly: the fit begins there
UP_AT = (-0.065, -0.010)                        # m ahead and left of the turning centre: the up camera, as the floor camera sees it (good to 1 cm). Held tight: the pictures alone cannot tell its place from its tilt
AREA = (-0.60, 0.65, -0.52, 0.50)               # x, y limits (shop m) for the tag while driving: open floor, seen well
MM = math.pi * 72 / 508.8; BASE = 231.7         # mm of wheel per encoder count; mm between the wheels

def floor_eye():
    with open(os.path.join(HUB, "map/welding_table.json")) as f: return H.Eye(json.load(f)["check_camera"])
def raw_tag(eye, im):
    """The tag on its back, as (x, y in m, direction in rad) of the tag itself, or None unless exactly one is seen."""
    c, i, _ = eye.find.detectMarkers(im); at = [v[0] for k, v in zip([] if i is None else i.ravel(), c) if k == H.TAG]
    if len(at) != 1: return None
    q = eye.floor(at[0], H.MOUNT["up"]); d = q[1] + q[2] - q[0] - q[3]; n, w = q.mean(0) / 100; dx, dy, turn = eye.dot; C, S = math.cos(turn), math.sin(turn)
    return dx + C * n - S * w, dy + S * n + C * w, wrap(math.atan2(d[1], d[0]) + turn)

def raw_beep(bot):
    """Two notes: about to move."""
    bot.song([(72, 10), (79, 14)]); time.sleep(1.0)
def drive(out, first=0):
    from roomba_link import Robot
    from table import picture
    eye = floor_eye(); seen = {"t": 0.0, "at": None}; alive = [True]; f = open(out, "w")
    def watch():
        while alive:
            t = time.time()
            try:
                at = raw_tag(eye, picture(H.CAMERA_HOST, eye.cam["name"], "jpeg"))
                if at: seen.update(t=t, at=at)
            except Exception as e: print("floor camera:", repr(e), flush=True); time.sleep(0.3)
    threading.Thread(target=watch, daemon=True).start()
    get = lambda: json.load(urllib.request.urlopen(f"http://{HOST}:8080/state.json", timeout=4)); get()
    bot = Robot(HOST); time.sleep(1.0)
    if not bot.sensors: bot.close(); raise SystemExit("no sensor stream: is it asleep? Press Clean once")
    s0 = bot.sensors; print("sensors:", {k: s0.get(k) for k in (7, 34, 35, 28, 29, 30, 31)}, flush=True)
    if s0.get(34): bot.close(); raise SystemExit("on the charger")
    diff = lambda b, a: ((b - a + 32768) & 65535) - 32768
    def check():
        s, a = bot.sensors, seen["at"]
        if time.time() - bot.log[-1][0] > 0.5: raise RuntimeError("the sensor stream stopped")
        if time.time() - seen["t"] > 2.0: raise RuntimeError("the floor camera lost the tag")
        if not (AREA[0] < a[0] < AREA[1] and AREA[2] < a[1] < AREA[3]): raise RuntimeError(f"near the edge of the area: {a[0]:.2f}, {a[1]:.2f}")
        if s[7] & 15: raise RuntimeError(f"bump or wheel drop ({s[7]})")
        if s[18] & 1: raise RuntimeError("Clean pressed")
        if s[35] != 2: raise RuntimeError(f"left Safe mode ({s[35]}): a cliff?")
    def move(r, l, goal, limit=8.0):
        """Wheels at r, l mm/s until they have gone goal mm on average."""
        l0, r0, t0 = bot.sensors[43], bot.sensors[44], time.time()
        while time.time() - t0 < limit:
            check(); far = (abs(diff(bot.sensors[43], l0)) + abs(diff(bot.sensors[44], r0))) * MM / 2
            if far >= goal: break
            k = 1 if goal - far > 15 else 0.4; bot.drive(r * k, l * k); time.sleep(0.03)
        bot.drive(0, 0)
        if far < goal: raise RuntimeError("the wheels did not get there in time")
    def measure(kind):
        time.sleep(0.7); t0 = time.time(); fl, last = [], 0.0; tags = {"up": {}, "front": {}}; n = {"up": -1, "front": -1}
        while time.time() - t0 < 1.4 or len(fl) < 3:
            check()
            if seen["t"] > max(last, t0): last = seen["t"]; fl.append(seen["at"])
            c = get()["cameras"]
            for k in tags:
                if c[k]["n"] != n[k] and c[k]["t"] > t0: n[k] = c[k]["n"]; [tags[k].setdefault(i, []).append(q) for i, q in c[k]["tags"].items()]
            time.sleep(0.06)
            if time.time() - t0 > 6: raise RuntimeError("too few looks from the floor camera")
        a = np.array(fl); row = {"kind": kind, "floor": [*a[:, :2].mean(0), math.atan2(np.sin(a[:, 2]).mean(), np.cos(a[:, 2]).mean())],
             "up": {i: np.mean(q, 0).tolist() for i, q in tags["up"].items() if len(q) > 2}, "front": {i: np.mean(q, 0).tolist() for i, q in tags["front"].items() if len(q) > 1}}
        f.write(json.dumps(row) + "\n"); f.flush(); print(f"  {kind:5s} tag at {row['floor'][0]:+.3f}, {row['floor'][1]:+.3f}, {math.degrees(row['floor'][2]):4.0f} deg; up {sorted(row['up'], key=int)}, front {sorted(row['front'], key=int)}", flush=True)
    try:
        if first: raw_beep(bot); move(80, 80, first)
        measure("start")
        for k in range(12): move(60, -60, math.radians(30) * BASE / 2); measure("turn")
        for k in range(2):
            move(-100, -100, 250); measure("back"); move(100, 100, 250); measure("ahead")
            if k == 0: move(60, -60, math.radians(90) * BASE / 2); measure("turn")
        print("FINISHED")
    except RuntimeError as e: print("STOPPED:", e); return 1
    finally: bot.close(); alive.clear()

def fit(path, write, looks=None):
    from scipy.optimize import least_squares
    runs = [[json.loads(l) for l in open(q)] for q in path.split(",")]; rows = sum(runs, []); N = len(rows); model = json.load(open(ceiling.MODEL)); T, side = model["tags"], model["side"]; s = side / 2
    obj = np.array([[-s, -s], [s, -s], [s, s], [-s, s]]); rot = lambda a: np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    F = np.array([r["floor"] for r in rows])
    # First by the floor camera alone, each run by itself: the tag may have been moved between them. A run begins with 13 stops of one
    # turn on the spot: tag = centre + R(direction) @ off.
    C, heads, n = [], [], 0
    for run in runs:
        f = np.array([r["floor"] for r in run]); A = np.array([row for h in f[:13, 2] for row in ([1, 0, *rot(h)[0]], [0, 1, *rot(h)[1]])]); y = f[:13, :2].ravel()
        x, *_ = np.linalg.lstsq(A, y, rcond=None); off = x[2:]; c = np.array([v[:2] - rot(v[2]) @ off for v in f]); C.append(c); print(f"floor camera: the circle fits to {1000 * np.abs(A @ x - y).max():.1f} mm")
        for i in range(1, len(run)):
            if run[i]["kind"] in ("ahead", "back"): d = (c[i] - c[i - 1]) * (1 if run[i]["kind"] == "ahead" else -1); heads.append(wrap(math.atan2(d[1], d[0]) - f[i, 2])); print(f"  {run[i]['kind']}: {1000 * np.hypot(*d):.0f} mm, straight ahead is {math.degrees(heads[-1]):.1f} deg from the tag")
    C = np.vstack(C); turn = math.atan2(np.sin(heads).mean(), np.cos(heads).mean()); m = rot(-turn) @ off      # the last run's tag; every tag is taken to point the same way
    print(f"tag {100 * m[0]:.1f} cm ahead, {100 * m[1]:.1f} cm left of the turning centre, turn {math.degrees(turn):.1f} deg")
    P0 = np.c_[C, F[:, 2] + turn]
    # The up camera. Unknown: lens (f, cx, cy, k1, k2, tilt x, tilt y), height under the ceiling, its place on the robot, and each stop's place.
    # Tags the ceiling model lacks but the hub has get their direction from their neighbours in the pictures, and hardly move from the hub's place.
    maps = json.load(urllib.request.urlopen("http://robots.home/api/map", timeout=5))["tags"]; ang = lambda q: math.atan2(q[1][1] - q[0][1], q[1][0] - q[0][0])
    T = {t: [*v, 1.0][:4] for t, v in T.items()}; new = []
    for k in maps:
        t = k["tag"].partition("-")[2]; a = [ang(r["up"][t]) - ang(r["up"][o]) + T[o][2] for r in rows if t in r["up"] for o in r["up"] if o in T and o not in new]
        if k["tag"].startswith("25h9") and k.get("normal") and k["normal"][2] < -0.5 and t not in T and len(a) > 3: T[t] = [k["x"], k["y"], math.atan2(np.sin(a).mean(), np.cos(a).mean()), 1.0]; new.append(t)
    # The hub's places are used for all of them: they agree with the floor camera but for one shift of the whole map, 2.5 cm west (2026-12-23),
    # which is fitted too, and put into the tags that are written: so both ways of placing the robot give one answer.
    for k in maps:
        t = k["tag"].partition("-")[2]
        if k["tag"].startswith("25h9") and k.get("normal") and k["normal"][2] < -0.5 and t in T: T[t] = [k["x"], k["y"], *T[t][2:]]
    near = lambda q: np.hypot(*(np.mean(q, 0) - [640, 360])) < ceiling_edge
    see = [(i, t, np.array(q)) for i, r in enumerate(rows) for t, q in r["up"].items() if t in T and near(q)]; print("new tags", new, end="; "); print(len(see), "ceiling tag sightings,", sorted({t for _, t, _ in see}, key=int))
    def project(L, X):                                          # ceiling_fit.py's
        f, cx, cy, k1, k2, ax, ay, z = L; X, Y, Z = X[:, 0], X[:, 1], X[:, 2] * z; Y, Z = Y - ax * Z, Z + ax * Y; X, Z = X + ay * Z, Z - ay * X
        u, v = X / Z, Y / Z; r = u * u + v * v; g = 1 + k1 * r + k2 * r * r; return np.c_[f * u * g + cx, f * v * g + cy]
    def up_res(p, parts=False):
        L, (mx, my, yaw), S, new_, G = p[:8], p[8:11], p[11:11 + 3 * N].reshape(-1, 3), p[11 + 3 * N:-3].reshape(-1, 4), p[-3:]; e = []
        for i, t, q in see:
            x, y, d, k = T[t] + (new_[new.index(t)] if t in new else np.zeros(4)); x, y = rot(G[2]) @ [x, y] + G[:2]; d += G[2]; X, Y, th = S[i]; c, n = math.cos(th), math.sin(th); cam = np.array([X + c * mx - n * my, Y + n * mx + c * my])
            w = (obj @ rot(d).T + [x, y] - cam) @ rot(th + yaw); e.append(project(L, np.c_[w, np.full(4, k)]) - q)
        e = np.concatenate(e).ravel()
        if parts: return e
        dS = S - P0; dS[:, 2] = np.remainder(dS[:, 2] + math.pi, 2 * math.pi) - math.pi
        prior = [(L[1] - 640) / 40, (L[2] - 360) / 40, (L[3] + 0.3) / 0.15, (L[4] - 0.05) / 0.1, L[5] / 0.1, L[6] / 0.1, (L[7] - 2.45) / 0.01, (mx - UP_AT[0]) / 0.004, (my - UP_AT[1]) / 0.004]
        return np.concatenate([e / 1.0, (dS / [0.02, 0.02, 0.03]).ravel(), prior, (new_ / [0.005, 0.005, 0.1, 0.005]).ravel(), G / [0.05, 0.05, 0.003]])
    m_ = 11 + 3 * N + 4 * len(new) + 3; pattern = np.zeros((8 * len(see), m_), bool); pattern[:, :11] = pattern[:, -3:] = True          # which numbers a corner depends on: makes it many times faster
    for j, (i, t, _) in enumerate(see):
        pattern[8 * j:8 * j + 8, 11 + 3 * i:14 + 3 * i] = True
        if t in new: k = 11 + 3 * N + 4 * new.index(t); pattern[8 * j:8 * j + 8, k:k + 4] = True
    rest = np.zeros((3 * N + 9 + 4 * len(new) + 3, m_), bool); rest[np.arange(3 * N), 11 + np.arange(3 * N)] = True
    for j, k in enumerate((1, 2, 3, 4, 5, 6, 7, 8, 9)): rest[3 * N + j, k] = True
    rest[np.arange(3 * N + 9, len(rest)), np.arange(11 + 3 * N, m_)] = True; pattern = np.vstack([pattern, rest]).astype(int); best = None
    for yaw in (UP_YAW,):
        r = least_squares(up_res, jac_sparsity=pattern, x0= np.r_[917, 640, 360, -0.25, 0.03, 0, 0, 2.45, *UP_AT, yaw, P0.ravel(), np.zeros(4 * len(new) + 3)], bounds=(np.r_[300, np.full(10 + 3 * N + 4 * len(new) + 3, -np.inf)], np.inf), x_scale=np.r_[100, 20, 20, .1, .1, .05, .05, .1, .1, .1, .3, np.tile([.05, .05, .05], N), np.tile([.05, .05, .1, .03], len(new)), .05, .05, .05], loss="soft_l1", max_nfev=60)
        if best is None or r.cost < best.cost: best = r
    p = best.x; e = up_res(p, True); S = p[11:11 + 3 * N].reshape(-1, 3); G = p[-3:]
    T = {t: np.array(w) + (p[11 + 3 * N:-3].reshape(-1, 4)[new.index(t)] if t in new else 0) for t, w in T.items()}; T = {t: [*map(float, rot(G[2]) @ w[:2] + G[:2]), float(w[2] + G[2]), float(w[3])] for t, w in T.items()}
    print(f"the hub's map lies {100 * G[0]:+.1f} cm north, {100 * G[1]:+.1f} cm west, {math.degrees(G[2]):+.2f} deg from the floor camera's"); print(f"up camera: f {p[0]:.0f} centre {p[1]:.0f}, {p[2]:.0f} k {p[3]:.3f} {p[4]:.3f} tilt {math.degrees(p[5]):.1f}, {math.degrees(p[6]):.1f} deg, {p[7]:.3f} m under the ceiling; "
        f"{100 * p[8]:.1f} cm ahead, {100 * p[9]:.1f} left, yaw {math.degrees(wrap(p[10])):.1f}; corners fit to {math.sqrt((e ** 2).mean()):.2f} px, worst {np.abs(e).max():.1f}")
    up = {"lens": [float(v) for v in p[:8]], "width": 1280, "height": 720, "side": side, "tags": T, "mount": {"x": float(p[8]), "y": float(p[9]), "yaw": float(wrap(p[10]))}, "date": time.strftime("%Y-%m-%d"), "how": "tools/cyclops_calib.py", "stops": N, "edge": ceiling_edge}
    ds = []
    for i, r in enumerate(rows):
        q = ceiling.robot_pose(central({int(t): np.array(v) for t, v in r["up"].items()}, up), up, up["mount"])
        if q: ds.append((1000 * math.dist(q[:2], P0[i, :2]), abs(math.degrees(wrap(q[2] - P0[i, 2])))))
    a = np.array(ds); print(f"ceiling against floor camera, {len(ds)} of {N} stops: place median {np.median(a[:, 0]):.0f} mm, worst {a[:, 0].max():.0f} mm; heading median {np.median(a[:, 1]):.1f}, worst {a[:, 1].max():.1f} deg")
    # The front camera, with the robot now where the ceiling says. Wall tags hang upright, any way up.
    walls = {}
    for k in maps:
        fam, _, i = k["tag"].partition("-"); v = k.get("normal")
        if fam == "25h9" and v and abs(v[2]) < 0.3 and k.get("z") is not None and not k.get("disputed") and not k.get("mobile"): walls[i] = (np.array([k["x"], k["y"], k["z"]]), np.array(v[:2]) / math.hypot(*v[:2]))
    more = [json.loads(l) for l in open(looks)] if looks else []; rows = rows + more; S = np.vstack([S] + [np.array(r["at"])[None] for r in more])
    fr = [(i, t, np.array(q)) for i, r in enumerate(rows) for t, q in r["front"].items() if t in walls]; print(len(fr), "wall tag sightings,", sorted({t for _, t, _ in fr}, key=int)); front = None
    # One lens for all runs, but an aim for each: the camera was tilted by hand between runs. LOOKS belong to the last run.
    # A wall tag's place in the hub's map is good to 2 cm, which is 10 to 20 px here, so each may shift that much; so may each stop, a little.
    if len(fr) >= 4:
        of = [n for n, run in enumerate(runs) for _ in run] + [len(runs) - 1] * len(more); aims = sorted({of[i] for i, _, _ in fr}); stops = sorted({i for i, _, _ in fr}); tags_ = sorted({t for _, t, _ in fr})
        def parts_(p): a = 5 + 6 * len(aims); b = a + 3 * len(stops); return p[:5], p[5:a].reshape(-1, 6), p[a:b].reshape(-1, 3), p[b:].reshape(-1, 4)
        def fproj(p, i, t):
            (f, cx, cy, k1, w), aim, st, tg = parts_(p); mx, my, up_, yaw, pitch, roll = aim[aims.index(of[i])]; o, n = walls[t]; q = tg[tags_.index(t)]; o = o + q[:3]; n = rot(q[3]) @ n
            r = np.array([-n[1], n[0], 0]); u = np.array([0, 0, 1.0]); h = w / 2; pts = np.array([o - h * r + h * u, o + h * r + h * u, o + h * r - h * u, o - h * r - h * u]); X, Y, th = S[i] + st[stops.index(i)]; c, s_ = math.cos(th), math.sin(th)
            v = pts - [X + c * mx - s_ * my, Y + s_ * mx + c * my, up_]; a = th + yaw; fx, lf = v[:, 0] * math.cos(a) + v[:, 1] * math.sin(a), -v[:, 0] * math.sin(a) + v[:, 1] * math.cos(a)
            z = fx * math.cos(pitch) + v[:, 2] * math.sin(pitch); d = fx * math.sin(pitch) - v[:, 2] * math.cos(pitch); x_, y_ = -lf / z, d / z; x_, y_ = x_ * math.cos(roll) - y_ * math.sin(roll), x_ * math.sin(roll) + y_ * math.cos(roll)
            g = 1 + k1 * (x_ ** 2 + y_ ** 2); return np.c_[f * g * x_ + cx, f * g * y_ + cy], z
        def order(q): c = q.mean(0); return np.roll(q, -min(range(4), key=lambda j: q[j].sum() - c.sum()), 0)
        def fres(p, parts=False):
            e = []
            for i, t, q in fr:
                m_, z = fproj(p, i, t); e.append(m_ - order(q) if z.min() > 0.1 else np.full((4, 2), 500.0))
            e = np.concatenate(e).ravel()
            if parts: return e
            L, aim, st, tg = parts_(p); return np.r_[e, (L[0] - 1100) / 100, (L[1] - 640) / 40, (L[2] - 480) / 40, L[3] / 0.1, (L[4] - WALL_SIDE) / 0.002, ((aim - [0.05, 0, 0.13, 0, 0, 0]) / [0.08, 0.05, 0.03, 0.2, 0.3, 0.05]).ravel(), (st / [0.01, 0.01, 0.007]).ravel(), (tg / [0.02, 0.02, 0.02, 0.03]).ravel()]
        n0 = lambda f, pt: np.r_[f, 640, 480, 0, WALL_SIDE, np.tile([0.05, 0, 0.13, 0, pt, 0], len(aims)), np.zeros(3 * len(stops) + 4 * len(tags_))]
        sc = np.r_[100, 20, 20, .1, .01, np.tile([.05, .05, .05, .1, .1, .05], len(aims)), np.full(3 * len(stops) + 4 * len(tags_), .01)]
        p = min((least_squares(fres, n0(f, pt), x_scale=sc, loss="soft_l1", f_scale=2, max_nfev=80) for f, pt in ((1050, 0.0),)), key=lambda r: r.cost).x
        e = fres(p, True); L, aim, st, tg = parts_(p); q0 = [L[0], L[1], L[2], L[3], *aim[-1][:5], L[4], aim[-1][5]]
        for i, t in enumerate(tags_): print(f"  tag {t} lies {1000 * tg[i, 0]:+.0f}, {1000 * tg[i, 1]:+.0f}, {1000 * tg[i, 2]:+.0f} mm from the hub's place, turned {math.degrees(tg[i, 3]):+.1f} deg; {sum(1 for _, u, _ in fr if u == t)} sightings")
        print(f"front camera: f {q0[0]:.0f} centre {q0[1]:.0f}, {q0[2]:.0f} k {q0[3]:.3f}, tag side {1000 * q0[9]:.0f} mm; its last aim: {100 * q0[4]:.1f} cm ahead, {100 * q0[5]:.1f} left, {100 * q0[6]:.1f} up, yaw {math.degrees(q0[7]):.1f}, pitch {math.degrees(q0[8]):.1f}, roll {math.degrees(q0[10]):.1f} deg; corners fit to {math.sqrt((e ** 2).mean()):.1f} px, worst {np.abs(e).max():.1f}")
        front = {"lens": [float(v) for v in q0[:4]], "side": float(q0[9]), "mount": dict(zip(("x", "y", "up", "yaw", "pitch", "roll"), map(float, (*q0[4:9], q0[10])))),
                 "tags": {t: [*map(float, walls[t][0] + tg[i, :3]), *map(float, rot(tg[i, 3]) @ walls[t][1])] for i, t in enumerate(tags_)}, "date": time.strftime("%Y-%m-%d"), "how": "tools/cyclops_calib.py; tags: the hub's places, put right by this fit", "sightings": len(fr)}
        last = [i for i in range(len(rows)) if of[i] == len(runs) - 1 and rows[i]["front"]]
        trial = {t: [*v, 0.02] for t, v in front["tags"].items()}; off = {}                    # 2 cm: the map
        for i in last:
            w = wall_place({t: np.array(q) for t, q in rows[i]["front"].items()}, trial, front)
            if w: [off.setdefault(str(t), []).append(math.dist(w[:2], S[i, :2])) for t in w[4]]
            print(f"  stop {i} {sorted(rows[i]['front'])}: the wall tags alone " + (f"put it {1000 * math.dist(w[:2], S[i, :2]):.0f} mm and {abs(math.degrees(wrap(w[2] - S[i, 2]))):.1f} deg from there; they claim {1000 * w[3]:.0f} mm" if w else "do not tell"))
        for t, d in off.items():
            if len(d) > 2: front["tags"][t].append(round(max(0.02, math.sqrt(sum(v * v for v in d) / len(d))), 3)); print(f"  by tag {t} alone it was {1000 * front['tags'][t][5]:.0f} mm off, rms of {len(d)} stops")      # cyclops_eyes.py adds this to what it claims
    print(f'MOUNT = {{"ahead": {100 * m[0]:.1f}, "left": {100 * m[1]:.1f}, "up": {H.MOUNT["up"]}, "turn": {math.degrees(turn):.1f}}}')
    if write:
        json.dump(up, open(os.path.join(HERE, "cyclops_up.json"), "w"), indent=1); print("wrote cyclops_up.json")
        if front: json.dump(front, open(os.path.join(HERE, "cyclops_front.json"), "w"), indent=1); print("wrote cyclops_front.json")

if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("drive", "fit"): sys.exit(__doc__)
    sys.exit(drive(sys.argv[2], *map(float, sys.argv[3:4])) if sys.argv[1] == "drive" else fit(sys.argv[2], "--write" in sys.argv, *[a for a in sys.argv[3:] if not a.startswith("-")][:1]))
