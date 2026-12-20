#!/usr/bin/env python3
"""Where the robot is, from the AprilTags its upward camera sees on the shop ceiling.

Finds the 25h9 ceiling tags in a picture and fits their corners to the map in
tools/ceiling_model.json (lens, tag places and directions, from
tools/ceiling_fit.py; shop frame: metres, +x north, +y west). One tag is enough.
Runs on the Pi inside roomba-eyes (tools/eyes_server.py) and on the Mac:

    uv run --no-project --with opencv-python-headless --with numpy python tools/ceiling.py

takes one picture from the running roomba-eyes service and prints the pose.
sightings() and cam_pose() are the older lens-free version, kept for
tools/ceiling_dance.py and as ceiling_fit.py's starting point.
"""
import json, math, os, time, urllib.error, urllib.request
import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
MAP = os.path.join(HERE, "../../x-drive/pis/slam/ceiling_tags.json")
MOUNT = os.path.join(HERE, "ceiling_mount.json")
MODEL = os.path.join(HERE, "ceiling_model.json")      # lens, and tags with directions (tools/ceiling_fit.py)
W, H = 2304, 1296
F = 982.0                 # px at 2304 wide: 2.75 mm lens, 1.4 um pixels, 2x2 binned
SIDE = 0.155              # tag side, m
TAGS = {int(k): (v["x"], v["y"]) for k, v in json.load(open(MAP))["tags"].items()} if os.path.exists(MAP) else {}
_par = cv2.aruco.DetectorParameters()
_par.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
_det = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_25h9), _par)

def wrap(a): return math.remainder(a, 2 * math.pi)

def grab(host="kjarr.home", save=None):
    """The newest picture from roomba-eyes, scaled to W x H."""
    for k in range(20):                              # the camera may be resting; asking starts it
        try: jpg = urllib.request.urlopen(f"http://{host}:8080/frame.jpg", timeout=10).read(); break
        except urllib.error.HTTPError:
            if k == 19: raise
            time.sleep(1)
    if save: open(save, "wb").write(jpg)
    im = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_GRAYSCALE)
    if im is None: raise RuntimeError("no picture from the Pi")
    return im if im.shape == (H, W) else cv2.resize(im, (W, H), interpolation=cv2.INTER_CUBIC)

# The HuskyLens's own screen hangs in the picture's top edge and shows the tags in front of the robot.
# Read as tags on a wall they come out about 20 cm wrong (2026-12-16, tags 16 and 17).
SCREEN = np.float32([[825, -10], [1500, -10], [1428, 192], [898, 192]])
def on_screen(p): return cv2.pointPolygonTest(SCREEN, (float(p[0]), float(p[1])), False) >= 0

def corners(im):
    """{tag id: its 4 corners in W x H pixels}, from a picture of any size with the same view."""
    c, ids, _ = _det.detectMarkers(im); k = W / im.shape[1]
    out = {} if ids is None else {int(i): q[0] for i, q in zip(ids.ravel(), c)}
    for i, q in curled(im).items(): out.setdefault(i, q)
    for i in [i for i, q in out.items() if on_screen(np.mean(q, 0) * k)]: del out[i]
    # (px + 0.5) * k - 0.5 keeps pixel centres aligned between sizes.
    return {i: (np.asarray(q, float) + 0.5) * k - 0.5 for i, q in out.items()}

_codes = {i: cv2.aruco.generateImageMarker(_det.getDictionary(), i, 7) > 127 for i in range(35)}
_square = np.float32([[0, 0], [70, 0], [70, 70], [0, 70]])

def curled(im):
    """{tag id: corners} for big tags on curled paper. Their edges bow, and OpenCV
    drops outlines that are not straight; here the outline's hull is squared off and
    the squares must match the tag's code, with at most one wrong."""
    h, w = im.shape; blur = cv2.GaussianBlur(im, (5, 5), 0); out = {}
    for block in (w // 10 | 1, w // 5 | 1):
        b = cv2.threshold(cv2.subtract(cv2.blur(blur, (block, block)), blur), 8, 255, cv2.THRESH_BINARY)[1]
        for k in cv2.findContours(b, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)[0]:
            hull = cv2.convexHull(k); a = cv2.contourArea(hull)
            if not (w / 26) ** 2 < a < (w / 4) ** 2 or cv2.contourArea(k) < 0.8 * a: continue
            q = cv2.approxPolyDP(hull, 0.04 * cv2.arcLength(hull, True), True)[:, 0].astype(np.float32)
            if len(q) != 4 or q.min() < 2 or q[:, 0].max() > w - 3 or q[:, 1].max() > h - 3: continue   # cut off by the picture's edge
            if cv2.contourArea(q, True) < 0: q = q[::-1].copy()                      # clockwise in the picture
            v = cv2.warpPerspective(im, cv2.getPerspectiveTransform(q, _square), (70, 70), flags=cv2.INTER_AREA)
            m = v.reshape(7, 10, 7, 10)[:, 3:7, :, 3:7].mean((1, 3)); t = cv2.threshold(v, 0, 255, cv2.THRESH_OTSU)[0]; bits = m > t
            if not bits.any() or bits.all() or m[bits].min() - m[~bits].max() < 12: continue       # black and white must be plainly apart
            for r in range(4):
                for i, code in _codes.items():
                    if i not in out and (np.rot90(bits, r) != code).sum() <= 1: out[i] = np.roll(q, r, 0)
    return out

def sightings(im):
    """{tag id: (x, y, z) in the camera frame, m}; x right, y down the picture, z up to the ceiling."""
    big = cv2.resize(im, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    s = SIDE / 2; obj = np.array([[-s, s, 0], [s, s, 0], [s, -s, 0], [-s, -s, 0]])
    K = np.array([[F, 0, W / 2], [0, F, H / 2], [0, 0, 1.0]]); out = {}
    for img, k in ((im, 1.0), (big, 2.0)):
        c, ids, _ = _det.detectMarkers(img)
        for i, q in zip([] if ids is None else ids.ravel(), c):
            if int(i) not in TAGS or int(i) in out: continue
            ok, _, t = cv2.solvePnP(obj, q[0].astype(float) / k, K, None, flags=cv2.SOLVEPNP_IPPE_SQUARE)
            if ok: out[int(i)] = t.ravel()
    return out

def cam_pose(see):
    """(x, y, th, rms m) of the camera in the shop, or None. th turns the picture's x axis to shop x."""
    if len(see) < 2: return None
    z = float(np.median([t[2] for t in see.values()]))
    # Rays scaled to one ceiling height: much steadier than each tag's own distance.
    a = np.array([[t[0] / t[2] * z, t[1] / t[2] * z] for t in see.values()]); b = np.array([TAGS[i] for i in see])
    ac, bc = a.mean(0), b.mean(0); p, q = a - ac, b - bc
    th = math.atan2((p[:, 0] * q[:, 1] - p[:, 1] * q[:, 0]).sum(), (p * q).sum())
    c, s = math.cos(th), math.sin(th); R = np.array([[c, -s], [s, c]])
    t = bc - R @ ac
    return float(t[0]), float(t[1]), th, float(np.sqrt((((a @ R.T + t) - b) ** 2).sum(1).mean()))

def to_ceiling(px, m):
    """Pixels to ceiling points relative to the camera, m (undoes lens, tilt and distance)."""
    f, cx, cy, k1, k2, ax, ay, z = m["lens"]; d = (np.asarray(px, float) - [cx, cy]) / f; u = d.copy()
    for _ in range(12):
        r = (u ** 2).sum(1, keepdims=True); u = d / (1 + k1 * r + k2 * r * r)
    X, Y, Z = u[:, 0], u[:, 1], np.ones(len(u))
    X, Z = X - ay * Z, Z + ay * X
    Y, Z = Y + ax * Z, Z - ax * Y
    return np.c_[X / Z * z, Y / Z * z]

def fit_pose(corners, m):
    """Camera (x, y, th, rms m) from any number of tags: {id: 4 corners in full-size pixels}. One is enough."""
    s = m["side"] / 2; obj = np.array([[-s, -s], [s, -s], [s, s], [-s, s]]); A, B = [], []
    for i, q in corners.items():
        if str(i) not in m["tags"]: continue
        x, y, d, k = (*m["tags"][str(i)], 1.0)[:4]; c, n = math.cos(d), math.sin(d)      # k: how far up it hangs, over the usual ceiling's
        A.append(to_ceiling(q, m) * k); B.append(obj @ np.array([[c, -n], [n, c]]).T + [x, y])
    if not A: return None
    a, b = np.vstack(A), np.vstack(B); ac, bc = a.mean(0), b.mean(0); p, q = a - ac, b - bc
    th = math.atan2((p[:, 0] * q[:, 1] - p[:, 1] * q[:, 0]).sum(), (p * q).sum())
    c, n = math.cos(th), math.sin(th); R = np.array([[c, -n], [n, c]]); t = bc - R @ ac
    return float(t[0]), float(t[1]), th, float(np.sqrt((((a @ R.T + t) - b) ** 2).sum(1).mean()))

WALL_TOP = 1.5      # m above the camera: wall tags hang under 0.7 m from the floor, ceiling tags at 2.6 m
def wall_view(q, m):
    """One upright tag (4 corners, full-size pixels): where its centre is from the
    camera, levelled (x, y in the camera's turn, z up, m), and the way it faces (rad, same turn)."""
    f, cx, cy, k1, k2, ax, ay, _ = m["lens"]; s = m.get("wall_side", m["side"]) / 2
    obj = np.array([[-s, s, 0], [s, s, 0], [s, -s, 0], [-s, -s, 0]])
    n, R, T, _ = cv2.solvePnPGeneric(obj, np.asarray(q, float).reshape(-1, 1, 2), np.array([[f, 0, cx], [0, f, cy], [0, 0, 1.0]]),
                                     np.array([k1, k2, 0, 0, 0.0]), flags=cv2.SOLVEPNP_IPPE_SQUARE)
    def level(v):
        X, Y, Z = v; X, Z = X - ay * Z, Z + ay * X; Y, Z = Y + ax * Z, Z - ax * Y; return np.array([X, Y, Z])
    best = None
    for r, t in zip(R[:n], T[:n]):
        face = level(cv2.Rodrigues(r)[0][:, 2])
        if best is None or abs(face[2]) < abs(best[1][2]): best = (level(t.ravel()), face)   # of the two solutions, the upright one
    if best is None or abs(best[1][2]) > 0.35: return None                       # not on a wall
    if best[0][2] > WALL_TOP: return None                                        # a ceiling tag missing from the map, not a wall tag
    return best[0], math.atan2(best[1][1], best[1][0])

def wall_pose(found, walls, m, mount):
    """Robot (x, y, th, 0.0, id) from the nearest mapped wall tag: {id: [x, y, facing rad]}."""
    best = None
    for i, q in found.items():
        if str(i) in walls and (v := wall_view(q, m)) and (best is None or np.linalg.norm(v[0]) < np.linalg.norm(best[1][0])): best = (i, v)
    if not best: return None
    i, (t, face) = best; x, y, d = walls[str(i)][:3]; a = d - face; c, s = math.cos(a), math.sin(a)
    th = wrap(a - mount["yaw"]); X, Y = x - c * t[0] + s * t[1], y - s * t[0] - c * t[1]; c, s = math.cos(th), math.sin(th)
    return X - c * mount["x"] + s * mount["y"], Y - s * mount["x"] - c * mount["y"], th, 0.0, i

FRONT = os.path.join(HERE, "front_mount.json")      # the forward camera: where it sits on the robot, how high, how far tilted up
FRONT_SIDE = 60     # px: a smaller tag (further than about 2.5 m) says too little about where the camera is
def front_pose(found, tags, m, mount):
    """Robot (x, y, th, fit m, [ids]) from the mapped wall tags the forward camera sees, or None.
    tags: {id: [x, y, z, nx, ny]}, centre and the way it faces. All of them go into one fit; it must put the
    camera at its own height and tilt, which also tells the two answers of a single flat tag apart."""
    f, cx, cy, k1, k2 = m["lens"][:5]; s = m.get("wall_side", m["side"]) / 2; obj, img, ids = [], [], []
    for i, q in found.items():
        if str(i) not in tags: continue
        q = np.asarray(q, float); c = q.mean(0)
        if np.mean([np.linalg.norm(q[j] - q[j - 1]) for j in range(4)]) < FRONT_SIDE: continue
        x, y, z, nx, ny = tags[str(i)]; o = np.array([x, y, z]); u = np.array([0, 0, 1.0]); r = np.cross(u, [nx, ny, 0])
        obj += [o - s * r + s * u, o + s * r + s * u, o + s * r - s * u, o - s * r - s * u]        # top left, then clockwise, seen from in front
        img += list(np.roll(q, -min(range(4), key=lambda j: q[j].sum() - c.sum()), 0)); ids.append(i)   # tags hang any way up: start at the top left of the picture
    if not ids: return None
    obj, img = np.array(obj), np.array(img); K = np.array([[f, 0, cx], [0, f, cy], [0, 0, 1.0]]); D = np.array([k1, k2, 0, 0, 0.0])
    if len(ids) == 1: n, R, T, _ = cv2.solvePnPGeneric(obj, img, K, D, flags=cv2.SOLVEPNP_IPPE)
    else: ok, r1, t1 = cv2.solvePnP(obj, img, K, D); n, R, T = int(ok), [r1], [t1]
    good = []
    for r, t in zip(R[:n], T[:n]):
        M = cv2.Rodrigues(r)[0]; C = (-M.T @ t).ravel(); fwd = M.T @ [0, 0, 1.0]; down = M.T @ [0, 1.0, 0]
        px = float(np.sqrt(((cv2.projectPoints(obj, r, t, K, D)[0].reshape(-1, 2) - img) ** 2).sum(1).mean()))
        if px > 5 or abs(C[2] - mount["up"]) > 0.08 or abs(math.degrees(math.asin(max(-1, min(1, fwd[2])))) - mount["pitch_deg"]) > 6 or down[2] > -0.9: continue
        good.append((px, C, fwd))
    if len(good) != 1: return None
    px, C, fwd = good[0]; th = wrap(math.atan2(fwd[1], fwd[0]) - mount["yaw"]); c, s = math.cos(th), math.sin(th)
    far = float(np.linalg.norm(obj.mean(0) - C))
    return C[0] - c * mount["x"] + s * mount["y"], C[1] - s * mount["x"] - c * mount["y"], th, px * far / f, ids

def robot_pose(found, model=None, mount=None):
    """(x, y, th, rms m) of the robot's centre of rotation from corners()' result, or None."""
    p = fit_pose(found, model or json.load(open(MODEL))); m = mount or json.load(open(MOUNT))
    if not p: return None
    th = wrap(p[2] - m["yaw"]); c, s = math.cos(th), math.sin(th)
    return p[0] - c * m["x"] + s * m["y"], p[1] - s * m["x"] - c * m["y"], th, p[3]

if __name__ == "__main__":
    f = corners(grab()); r = robot_pose(f); print("tags:", sorted(f))
    print("robot:", r and f"({r[0]:+.3f}, {r[1]:+.3f}) m, heading {math.degrees(r[2]):.1f} deg, fit {r[3]*100:.1f} cm")
