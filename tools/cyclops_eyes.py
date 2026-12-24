#!/usr/bin/env python3
"""cyclops-eyes: Cyclops's two cameras, and where it is by the tags on the ceiling. Runs on its Pi, heimdall
(ansible/playbooks/cyclops.yml). View only: nothing here moves the robot. The page that shows it is http://cyclops.home (cyclops_web.py).

    http://cyclops.home:8080/up.jpg  /front.jpg      the newest picture of each camera
    /up.mjpg  /front.mjpg                            live
    /state.json                                      tags in view, the robot's pose (shop frame, m and rad), its battery
                                                     pose: by the ceiling, or by wall tags in front where no ceiling tag is seen; fit_m: how far off it may
                                                     be (users take it under 0.06). cameras.front.pose: what the wall tags alone say

The answers have the shape of Minotaur's (eyes_server.py), so tools/ceiling_drive.py drives Cyclops too: --host cyclops.home.
The cameras run only while somebody asks (30 s after the last question they rest): they drain the robot's battery.
Ask /state.json?idle to look without waking them; it still gives the last pose.

up: USB camera (Sonix, 0c45:636b) looking at the ceiling. front: Pi camera (OV5647) on the ribbon, which on Ubuntu only libcamera
can read; ROS's libcamera is on the Pi, and its libcamerify makes the camera look like an ordinary one to a second copy of this
program (--front). The widths must be multiples of 32, or the rows come out sheared.
Lens and place of the up camera: cyclops_up.json, of the front one: cyclops_front.json (tools/cyclops_calib.py). Without them there is no pose.
"""
import json, math, os, struct, subprocess, sys, threading, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import cv2, numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); PORT = int(os.environ.get("CYCLOPS_EYES_PORT", 8080)); IDLE_AFTER = 30.0
UP_DEV = os.environ.get("CYCLOPS_UP", "/dev/v4l/by-id/usb-Sonix_Technology_Co.__Ltd._USB_2.0_Camera_SN0001-video-index0")
UP_SIZE, FRONT_SIZE, FRONT_HZ = (1280, 720), (1280, 960), 5
LIBCAMERIFY = os.environ.get("LIBCAMERIFY", "/opt/ros/kilted/bin/libcamerify"); LIBS = "/opt/ros/kilted/lib:/opt/ros/kilted/lib/aarch64-linux-gnu"
LAST = os.environ.get("CYCLOPS_LAST", "/run/cyclops-hub.last")          # the battery, as cyclops_hub.py last read it
HUB_MAP = "http://robots.home/api/map"

def front_reader():
    """The second copy: the ribbon camera's pictures as length + JPEG on stdout."""
    c = cv2.VideoCapture(0, cv2.CAP_V4L2); c.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"RGB3")); c.set(3, FRONT_SIZE[0]); c.set(4, FRONT_SIZE[1]); due = 0.0
    if not c.isOpened(): sys.exit("the ribbon camera does not open")
    bad = 0; last = time.time()
    while True:
        if not c.grab():                                     # now and then, when the Pi is busy, a picture is lost: go on
            bad += 1
            if time.time() - last > 3: sys.exit(f"the ribbon camera stopped ({bad} pictures lost)")
            time.sleep(0.02); continue
        now = last = time.time()
        if now < due: continue
        due = now + 1 / FRONT_HZ; ok, im = c.retrieve()
        if ok: j = cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes(); sys.stdout.buffer.write(struct.pack(">dI", now, len(j)) + j); sys.stdout.buffer.flush()

if __name__ == "__main__" and "--front" in sys.argv: front_reader()

import ceiling
cv2.setNumThreads(2)                                         # leave the Pi room to answer the page and to stop the robot
def load(name):
    try:
        with open(os.path.join(HERE, name)) as f: return json.load(f)
    except (OSError, ValueError): return None
up_model, front_model = load("cyclops_up.json"), load("cyclops_front.json")
lock = threading.Condition(); asked = 0.0; hub_walls = {}; seen = {}
cams = {k: {"n": 0, "t": 0.0, "jpg": None, "im": None, "ok": False, "error": "resting", "size": list(s), "tags": {}, "rate_hz": 0.0, "pose": None} for k, s in (("up", UP_SIZE), ("front", FRONT_SIZE))}
pose = {"now": None, "last": None}
def wanted(): return time.time() - asked < IDLE_AFTER
def got(k, t, jpg, im):
    c = cams[k]
    with lock: c["rate_hz"] += 0.2 * (1 / max(t - c["t"], 1e-3) - c["rate_hz"]); c.update(n=c["n"] + 1, t=t, jpg=jpg, im=im, ok=True, error=None); lock.notify_all()
def rest(k, why):
    with lock: cams[k].update(jpg=None, im=None, ok=False, error=why, tags={}, rate_hz=0.0, pose=None); lock.notify_all()
def find(im):
    c, i, _ = ceiling._det.detectMarkers(im); return {} if i is None else {int(a): q[0].astype(float) for a, q in zip(i.ravel(), c)}

def up_loop():
    while True:
        while not wanted(): time.sleep(0.2)
        subprocess.run(["v4l2-ctl", "-d", UP_DEV, "-c", "power_line_frequency=2"], capture_output=True)     # 60 Hz lamps
        c = cv2.VideoCapture(UP_DEV, cv2.CAP_V4L2); c.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG")); c.set(3, UP_SIZE[0]); c.set(4, UP_SIZE[1]); c.set(cv2.CAP_PROP_FPS, 10)
        while c.isOpened() and wanted():
            ok, im = c.read(); t = time.time()
            if not ok: break
            got("up", t, None, im)
        c.release(); rest("up", "resting" if not wanted() else "the USB camera does not answer")
        if wanted(): time.sleep(2)

def front_loop():
    env = dict(os.environ, LD_LIBRARY_PATH=LIBS, LIBCAMERA_LOG_LEVELS="*:ERROR")
    while True:
        while not wanted(): time.sleep(0.2)
        p = subprocess.Popen([LIBCAMERIFY, sys.executable, "-u", os.path.abspath(__file__), "--front"], stdout=subprocess.PIPE, env=env)       # what it complains about goes to the journal
        while wanted():
            h = p.stdout.read(12)
            if len(h) < 12: break
            t, n = struct.unpack(">dI", h); j = p.stdout.read(n)
            if len(j) == n: got("front", t, j, None)
        ended = p.poll(); p.kill(); p.wait()
        if ended is not None: print("the ribbon camera's reader ended:", ended, flush=True)
        rest("front", "resting" if not wanted() else "the ribbon camera does not answer")
        if wanted(): time.sleep(3)

def next_of(k, n):
    """Wait for a picture newer than the n-th of camera k."""
    with lock:
        while cams[k]["n"] == n or not cams[k]["ok"]: lock.wait()
        c = cams[k]; return c["n"], c["t"], c["jpg"], c["im"]

def central(found, m):
    """The mapped tags near the middle of the up camera's picture, or all of them if there are none: at the edge they are up to 7 cm wrong."""
    known = {i: q for i, q in found.items() if str(i) in m["tags"]}; return {i: q for i, q in known.items() if np.hypot(*(np.mean(q, 0) - [m["width"] / 2, m["height"] / 2])) < m["edge"]} or known

UNTRIED = 0.10       # m: how far off a place by a wall tag may be that the calibration did not try. A tried one has its own figure, the 6th number in cyclops_front.json
def wall_place(found, walls, m):
    """(x, y, th, how far off it may be in m, [ids], how far the camera has nodded down since its calibration) from the mapped wall tags the front camera sees, or None. The camera's height is
    known; its mount gives when something is bumped (2.3 deg on 2026-12-23), so its nod is looked for too, beside the robot's place and direction. A single tag seen square on tells the direction badly: that shows in the 4th number."""
    f, cx, cy, k1 = m["lens"][:4]; u = m["mount"]; h = m["side"] / 2; cr, sr = math.cos(u["roll"]), math.sin(u["roll"]); pts, img, ids = [], [], []
    for i, q in found.items():
        if str(i) not in walls: continue
        x, y, z, nx, ny = walls[str(i)][:5]; o, r, up = np.array([x, y, z]), np.array([-ny, nx, 0.0]), np.array([0, 0, 1.0]); q = np.asarray(q, float); c = q.mean(0)
        pts += [o - h * r + h * up, o + h * r + h * up, o + h * r - h * up, o - h * r - h * up]; img += list(np.roll(q, -min(range(4), key=lambda j: q[j].sum() - c.sum()), 0)); ids.append(i)     # top left first, whichever way up it hangs
    if not ids: return None
    pts, img = np.array(pts), np.array(img)
    def off(p):
        c, s, cp, sp = math.cos(p[2]), math.sin(p[2]), math.cos(u["pitch"] + p[3]), math.sin(u["pitch"] + p[3]); v = pts - [p[0] + c * u["x"] - s * u["y"], p[1] + s * u["x"] + c * u["y"], u["up"]]; a = p[2] + u["yaw"]; fx, lf = v[:, 0] * math.cos(a) + v[:, 1] * math.sin(a), -v[:, 0] * math.sin(a) + v[:, 1] * math.cos(a)
        z = fx * cp + v[:, 2] * sp
        if z.min() < 0.1: return np.full(2 * len(pts) + 1, 1e3)
        x_, y_ = -lf / z, (fx * sp - v[:, 2] * cp) / z; x_, y_ = x_ * cr - y_ * sr, x_ * sr + y_ * cr; g = f * (1 + k1 * (x_ ** 2 + y_ ** 2)); return np.r_[(np.c_[g * x_ + cx, g * y_ + cy] - img).ravel(), p[3] / 0.04]
    def slope(p, e): return np.array([(off(p + d) - e) / 1e-4 for d in np.eye(4) * 1e-4]).T
    q = img[:4]; o = pts[:4].mean(0); w = walls[str(ids[0])]; far = f * m["side"] / max(np.linalg.norm(q[3] - q[0]), np.linalg.norm(q[2] - q[1])); face = math.atan2(w[4], w[3]); side = math.atan2(cx - q[:, 0].mean(), f); ends = []
    for k in (-70, -35, 0, 35, 70):                             # begin at places all round the first tag, at the distance its height tells
        a = face + math.radians(k); th = a + math.pi - side - u["yaw"]; p = np.array([o[0] + far * math.cos(a), o[1] + far * math.sin(a), th, 0.0]); p[:2] -= [math.cos(th) * u["x"] - math.sin(th) * u["y"], math.sin(th) * u["x"] + math.cos(th) * u["y"]]; e = off(p); lam = 1e-2
        for _ in range(25):
            J = slope(p, e); A = J.T @ J; d = np.linalg.solve(A + lam * np.diag(np.diag(A) + 1e-9), -J.T @ e); e2 = off(p + d)
            if e2 @ e2 < e @ e: p, e, lam = p + d, e2, lam * 0.3
            else: lam *= 10
            if np.abs(d).max() < 1e-4 or lam > 1e6: break
        ends.append((math.sqrt(e @ e / len(img)), p))
    ends.sort(key=lambda r: r[0]); px, p = ends[0]
    if px > 4: return None
    if any(r[0] < 1.5 * px + 0.3 and math.dist(r[1][:2], p[:2]) > 0.05 for r in ends[1:]): return None             # two places explain the picture about equally well
    C = np.linalg.inv((J := slope(p, off(p))).T @ J) * max(px, 0.7) ** 2; return p[0], p[1], math.remainder(p[2], 2 * math.pi), math.sqrt(C[0, 0] + C[1, 1] + max(walls[str(i)][5] if len(walls[str(i)]) > 5 else UNTRIED for i in ids) ** 2), ids, -p[3]

def say_pose(t, r, source, ids):
    p = {"t": t, "x": round(r[0], 4), "y": round(r[1], 4), "th": round(r[2], 4), "fit_m": round(r[3], 4), "source": source, "tags": sorted(ids)}
    with lock: pose["now"] = pose["last"] = p

def up_tags():
    n = 0
    while True:
        n, t, _, im = next_of("up", n); found = find(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY))
        with lock: cams["up"]["tags"] = {str(i): q.round(1).tolist() for i, q in found.items()}
        for i in found: seen[i] = t
        used = central(found, up_model) if up_model else {}; r = used and ceiling.robot_pose(used, up_model, up_model["mount"])
        if r: say_pose(t, r, "ceiling", used)
        elif pose["now"] and (pose["now"]["source"] == "ceiling" or t - pose["now"]["t"] > 2): pose["now"] = None

def front_tags():
    n = 0
    while True:
        n, t, jpg, _ = next_of("front", n); im = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_GRAYSCALE)
        if im is None: continue
        found = find(im)
        with lock: cams["front"]["tags"] = {str(i): q.round(1).tolist() for i, q in found.items()}
        for i in found: seen[i] = t
        w = wall_place(found, dict(hub_walls) | front_model["tags"], front_model) if front_model else None
        with lock: cams["front"]["pose"] = w and {"t": t, "x": round(w[0], 4), "y": round(w[1], 4), "th": round(w[2], 4), "fit_m": round(w[3], 4), "tags": sorted(w[4]), "nod_deg": round(math.degrees(w[5]), 1)}      # its own opinion, for comparing
        if w and not (pose["now"] and pose["now"]["source"] == "ceiling"): say_pose(t, w, "wall", w[4])                # the ceiling comes first

def hub_loop():
    """The wall tags as the Robot Hub has them, shop frame: id -> [x, y, z, nx, ny]."""
    while True:
        try:
            new = {}
            for k in json.load(urllib.request.urlopen(HUB_MAP, timeout=5))["tags"]:
                fam, _, i = k["tag"].partition("-"); v = k.get("normal")
                if fam != "25h9" or not v or abs(v[2]) > 0.3 or k.get("z") is None or k.get("disputed") or k.get("mobile") or k.get("frame") != "shop": continue
                d = math.hypot(v[0], v[1]); new[i] = [k["x"], k["y"], k["z"], v[0] / d, v[1] / d]
            if new: hub_walls.clear(); hub_walls.update(new)
        except Exception as e: print("no wall tags from the hub:", repr(e), flush=True)
        time.sleep(300 if hub_walls else 20)

def state():
    try:
        with open(LAST) as f: b = json.load(f)
    except (OSError, ValueError): b = None
    with lock:
        return {"now": time.time(), "camera": {"ok": cams["up"]["ok"], "error": cams["up"]["error"]}, "pose": pose["now"], "last_pose": pose["last"], "calibrated": bool(up_model),
                "cameras": {k: {j: c[j] for j in ("ok", "error", "t", "n", "size", "tags", "pose")} | {"rate_hz": round(c["rate_hz"], 1)} for k, c in cams.items()},
                "robot": {"battery": b, "clean_presses": 0}, "seen": dict(seen)}

class Web(BaseHTTPRequestHandler):
    timeout = 20
    def log_message(self, *_a): pass
    def head(self, kind, n=None, code=200):
        self.send_response(code); self.send_header("Content-Type", kind); self.send_header("Cache-Control", "no-store"); self.send_header("Access-Control-Allow-Origin", "*")
        if n is not None: self.send_header("Content-Length", str(n))
        self.end_headers()
    def answer(self, body, kind, code=200): self.head(kind, len(body), code); self.wfile.write(body)
    def jpeg(self, k, n, wait):
        """(number, JPEG) of the first picture after the n-th, or None after `wait` seconds."""
        end = time.time() + wait
        with lock:
            while cams[k]["n"] == n or not cams[k]["ok"]:
                if not lock.wait(max(0.0, end - time.time())): return None
            c = cams[k]; m, t, j, im = c["n"], c["t"], c["jpg"], c["im"]
        if j is None:
            j = cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 75])[1].tobytes()
            with lock:
                if cams[k]["t"] == t: cams[k]["jpg"] = j
        return m, j
    def do_GET(self):
        global asked
        p, _, q = self.path.partition("?"); k = p[1:].split(".")[0]
        try:
            if p == "/state.json":
                if q != "idle": asked = time.time()
                self.answer(json.dumps(state()).encode(), "application/json")
            elif p in ("/up.jpg", "/front.jpg"):
                asked = time.time(); got_one = self.jpeg(k, 0 if cams[k]["ok"] else cams[k]["n"], 8)
                self.answer(got_one[1], "image/jpeg") if got_one else self.answer(json.dumps({"error": cams[k]["error"] or "no picture"}).encode(), "application/json", 503)
            elif p in ("/up.mjpg", "/front.mjpg"):
                self.head("multipart/x-mixed-replace; boundary=f"); n = 0; asked = time.time()
                while (g := self.jpeg(k, n, 15)):
                    n, j = g; asked = time.time(); self.wfile.write(b"--f\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(j) + j + b"\r\n")
                    time.sleep(0.1)
            elif p == "/": self.send_response(302); self.send_header("Location", "http://cyclops.home/"); self.end_headers()
            else: self.answer(b'{"error": "not found", "docs": "http://cyclops.home/llms.txt"}', "application/json", 404)
        except (BrokenPipeError, ConnectionResetError, TimeoutError): pass

def keep(f):
    """Run one of the loops for ever: a mistake in it is written down, and it begins again."""
    while True:
        try: f()
        except Exception as e: print(f.__name__, repr(e), flush=True); time.sleep(1)

if __name__ == "__main__":
    for f in (up_loop, front_loop, up_tags, front_tags, hub_loop): threading.Thread(target=keep, args=(f,), daemon=True).start()
    s = ThreadingHTTPServer(("", PORT), Web); s.daemon_threads = True; print("eyes on port", PORT, "calibrated:", bool(up_model), bool(front_model), flush=True); s.serve_forever()
