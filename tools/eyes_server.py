#!/usr/bin/env python3
"""roomba-eyes: watches the ceiling camera and the HuskyLens all the time, works
out where the robot is, and shows both on a web page. Runs on the Pi as a service
(installed by ansible/playbooks/site.yml). View only: nothing here moves the robot.

    http://kjarr.home:8080/            the page
    /ceiling.mjpg  /frame.jpg          live ceiling video; the newest picture
    /state.json                        (?idle: without waking the camera) tags in view, robot pose, HuskyLens boxes, Clean button
    /husky.json                        recent HuskyLens sightings, with times
    /walls.json                        recent wall tag sightings, placed on the shop map
    /map.json                          shop outline, obstacles and tags

The HuskyLens runs our own firmware (firmware/huskylens, from HackyLens), which
reads 25h9 tags. It sends no pictures over its serial cable, only each tag's
printed number and box, so the page draws those. 115200 baud; its AprilTag app
must be running (Settings, Autostart on the lens).
"""
import collections, fcntl, json, math, os, struct, subprocess, threading, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import cv2, numpy as np, serial
import ceiling

HERE = os.path.dirname(os.path.abspath(__file__))
PORT, WIDTH, HEIGHT, FPS = 8080, 1536, 864, 4
KEEP_AWAKE_PERCENT = 25        # below this, off the dock, the robot is left to sleep
HUSKY_DEV, HUSKY_BAUD = "/dev/ttyUSB0", 115200
cv2.setNumThreads(2)                       # leave the Pi room to answer the page
model, mount = json.load(open(ceiling.MODEL)), json.load(open(ceiling.MOUNT))
HUSKY_MODEL = os.path.join(HERE, "husky_model.json")          # the up camera's lens and mount; "calibrated": false is a guess
husky_model = json.load(open(HUSKY_MODEL)) if os.path.exists(HUSKY_MODEL) else None
if husky_model: husky_model.update(tags=model["tags"], side=model["side"])
UP_IS_HUSKY = bool(husky_model and husky_model.get("calibrated"))      # the robot's position then comes from the HuskyLens, not the Pi camera
lock = threading.Condition(); asked = {"t": 0.0}; IDLE_AFTER = 30.0
frame = {"n": 0, "t": 0.0, "jpg": None}
state = {"camera": {"ok": False}, "pose": None, "last_pose": None, "husky": {"ok": False, "boxes": []},
         "robot": {"state": "unknown", "clean_presses": 0, "last_clean": None, "battery": None}}
WALLS = os.path.join(HERE, "wall_tags.json")                 # {id: [x, y, facing rad, height]}, surveyed by this robot
walls = json.load(open(WALLS))["tags"] if os.path.exists(WALLS) else {}
wall_log = collections.deque(maxlen=4000)      # every wall tag sighting made while a ceiling tag gave the position
husky_log = collections.deque(maxlen=2000)      # every HuskyLens reply that had a box
seen = {}                                   # ceiling tag id -> last time seen
front = json.load(open(ceiling.FRONT)) if os.path.exists(ceiling.FRONT) else None      # the forward camera's place on the robot
HUB_MAP = "http://robots.home/api/map"
hub_walls = {}                              # the Robot Hub's wall tags: id -> [x, y, z, nx, ny], shop frame

def hub_loop():
    """The wall tags as the hub has them, for placing the robot when no ceiling tag is in view. Kept for a start without the hub."""
    keep = os.path.join(os.environ.get("STATE_DIRECTORY", "/tmp"), "hub_wall_tags.json")
    try: hub_walls.update(json.load(open(keep)))
    except (OSError, ValueError): pass
    while True:
        try:
            got = {}
            for k in json.load(urllib.request.urlopen(HUB_MAP, timeout=5))["tags"]:
                kind, _, i = k["tag"].partition("-"); n = k.get("normal")
                if kind != "25h9" or i in model["tags"] or not n or abs(n[2]) > 0.3 or k.get("z") is None or k.get("disputed") or k.get("mobile") or k.get("frame") != "shop": continue
                d = math.hypot(n[0], n[1]); got[i] = [k["x"], k["y"], k["z"], n[0] / d, n[1] / d]
            if got:
                hub_walls.clear(); hub_walls.update(got)
                with open(keep + ".new", "w") as f: json.dump(got, f)
                os.replace(keep + ".new", keep)
        except Exception as e: print("no wall tags from the hub:", repr(e), flush=True)
        time.sleep(300)

def wanted():
    """The camera runs only while someone is asking for it, or the robot is being driven: it drains the robot's battery."""
    return time.time() - asked["t"] < IDLE_AFTER or state["robot"]["state"] == "driving"

def camera_loop():
    """Split rpicam-vid's motion-JPEG stream into pictures; restart it if it dies, rest when not wanted."""
    cmd = ["rpicam-vid", "-n", "-t", "0", "--mode", "2304:1296", "--width", str(WIDTH), "--height", str(HEIGHT), "--framerate", str(FPS),
           "--codec", "mjpeg", "-q", "70", "--flush", "--exposure", "sport", "--autofocus-mode", "manual", "--lens-position", "0.4", "-o", "-"]
    while True:
        if not wanted():
            with lock:
                state["camera"] = {"ok": False, "resting": True}; frame["jpg"] = None
                if not UP_IS_HUSKY: state["pose"] = None
            while not wanted(): time.sleep(0.3)
            state["camera"] = {"ok": False, "error": "starting"}
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL); buf = b""
        while True:
            d = os.read(p.stdout.fileno(), 1 << 16)
            if not d: break
            if not wanted(): p.terminate(); break
            t = time.time(); buf += d
            while (e := buf.find(b"\xff\xd9")) >= 0:
                b = buf.find(b"\xff\xd8"); jpg, buf = buf[b:e + 2], buf[e + 2:]
                if b < 0 or b > e: continue
                with lock: frame.update(n=frame["n"] + 1, t=t, jpg=jpg); lock.notify_all()
            if len(buf) > 4_000_000: buf = b""
        p.wait()
        if not wanted(): continue
        state["camera"] = {"ok": False, "error": f"rpicam-vid exited ({p.returncode}); restarting"}; time.sleep(3)

def tag_loop():
    n = 0; rate = 0.0; last = time.time()
    while True:
        with lock:
            while frame["n"] == n: lock.wait()
            n, t, jpg = frame["n"], frame["t"], frame["jpg"]
        if jpg is None: continue
        try:
            im = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_GRAYSCALE)
            found = ceiling.corners(im) if im is not None else {}
            # Since 2026-12-17 this camera looks forward and the HuskyLens up: with a measured husky_model.json the position is husky_loop's
            r = None if UP_IS_HUSKY else ceiling.robot_pose(found, model, mount); source = "ceiling"
            for i, q in found.items():
                if str(i) in model["tags"]: continue
                v = ceiling.wall_view(q, model)
                if v and r and r[3] < 0.04:
                    a = r[2] + mount["yaw"]; c, s = math.cos(a), math.sin(a); cr, sr = math.cos(r[2]), math.sin(r[2]); u = v[0]
                    wall_log.append({"t": t, "id": i, "x": round(r[0] + cr * mount["x"] - sr * mount["y"] + c * u[0] - s * u[1], 3),
                                     "y": round(r[1] + sr * mount["x"] + cr * mount["y"] + s * u[0] + c * u[1], 3), "up": round(float(u[2]), 3),
                                     "facing_deg": round(math.degrees(ceiling.wrap(a + v[1])), 1), "range": round(float(np.linalg.norm(u)), 2),
                                     "robot": [round(k, 3) for k in r[:3]],
                                     "tags": sorted(k for k in found if str(k) in model["tags"])})      # what placed the robot
            used = [i for i in found if str(i) in model["tags"]]
            # No ceiling tag: the mapped wall tags in front say where it is
            if not r and front and (w := ceiling.front_pose(found, dict(hub_walls), model, front)): r = w; source = "wall"; used = w[4]
        except Exception as e:
            state["camera"] = {"ok": False, "error": repr(e)}; continue
        now = time.time(); rate += 0.2 * (1 / max(now - last, 1e-3) - rate); last = now
        for i in found: seen[i] = t
        k = WIDTH / ceiling.W
        pose = r and {"t": t, "x": round(r[0], 4), "y": round(r[1], 4), "th": round(r[2], 4), "fit_m": round(r[3], 4), "source": source, "tags": sorted(used)}
        with lock:
            if frame["jpg"] is None: continue        # the camera went to rest meanwhile
            state["camera"] = {"ok": True, "t": t, "n": n, "rate_hz": round(rate, 1), "width": WIDTH, "height": HEIGHT,
                               "tags": {str(i): (q * k).round(1).tolist() for i, q in found.items()}}
            if UP_IS_HUSKY:                                 # the lens above comes first; without a ceiling tag, the wall tags
                if pose and source == "wall" and (state["pose"] or {}).get("source") != "husky": state["pose"] = state["last_pose"] = pose
                continue
            old = state["pose"]; state["pose"] = pose
            # "driving" only says a drive session has the serial port; this says whether it moves, and when that was seen
            if pose and old and t > old["t"]: state["robot"].update(moving=math.hypot(pose["x"] - old["x"], pose["y"] - old["y"]) > 0.03 * (t - old["t"]) + 0.01
                                                                    or abs(ceiling.wrap(pose["th"] - old["th"])) > 0.1 * (t - old["t"]) + 0.02, moving_t=t)
            if pose: state["last_pose"] = pose

def husky_crc(data):
    c = 0xFFFF
    for x in data:
        c ^= x << 8
        for _ in range(8): c = ((c << 1) ^ 0x1021 if c & 0x8000 else c << 1) & 0xFFFF
    return c

def husky_ask(s, kind, payload=b""):
    """One request to the lens's firmware (firmware/huskylens/docs/EXTERNAL_LINK_PROTOCOL.md); its reply's payload, or None."""
    body = bytes([1, kind]) + struct.pack("<HH", 1, len(payload)) + payload
    s.reset_input_buffer(); s.write(b"HK" + body + struct.pack("<H", husky_crc(body)))
    h = s.read(8)
    while len(h) == 8 and h[:2] != b"HK": h = h[1:] + s.read(1)
    if len(h) < 8: return None
    n = struct.unpack("<H", h[6:8])[0]; d = s.read(n + 2)
    ok = len(d) == n + 2 and h[3] == kind | 0x80 and husky_crc(h[2:] + d[:n]) == struct.unpack("<H", d[n:])[0]
    return d[:n] if ok else None

def husky_loop():
    while True:
        try:
            with serial.Serial(HUSKY_DEV, HUSKY_BAUD, timeout=0.4) as s:
                last_seen = None; scan = None; moved = time.time()
                while True:
                    r = husky_ask(s, 4)                                   # GET_TAGS: ours, each tag with its four corners
                    if r is None or len(r) < 10: raise IOError("no answer from the HuskyLens")
                    n_scan, n, units, w, h = struct.unpack("<IBBHH", r[:10]); boxes = []
                    if n_scan != scan: scan = n_scan; moved = time.time()
                    running = time.time() - moved < 3                      # the scan count stands still when its AprilTag app is closed
                    for k in range(min(n, (len(r) - 10) // 22) if running else 0):
                        tag, ham, _, conf = struct.unpack("<HBBH", r[10 + 22 * k:16 + 22 * k])
                        q = [[v / units for v in struct.unpack("<hh", r[16 + 22 * k + 4 * c:20 + 22 * k + 4 * c])] for c in range(4)]
                        xs, ys = [c[0] for c in q], [c[1] for c in q]
                        boxes.append({"id": tag, "x": sum(xs) / 4, "y": sum(ys) / 4, "w": max(xs) - min(xs), "h": max(ys) - min(ys),
                                      "corners": q, "hamming": ham, "confidence": conf})
                    if boxes: last_seen = time.time(); husky_log.append({"t": last_seen, "boxes": boxes})
                    pose = None
                    if boxes and husky_model:
                        # the lens gives corners in the other turn than OpenCV, and counts pixels from their edge
                        r = ceiling.robot_pose({b["id"]: np.array(b["corners"])[[1, 0, 3, 2]] - 0.5 for b in boxes}, husky_model, husky_model["mount"])
                        if r: pose = {"t": last_seen, "x": round(r[0], 4), "y": round(r[1], 4), "th": round(r[2], 4), "fit_m": round(r[3], 4),
                                      "calibrated": bool(husky_model.get("calibrated")), "tags": sorted(b["id"] for b in boxes if str(b["id"]) in model["tags"])}
                    if UP_IS_HUSKY:
                        with lock:
                            old = state["pose"]; fresh = pose if pose and pose["tags"] else None
                            if fresh: state["pose"] = {**fresh, "source": "husky"}
                            elif old and (old.get("source") == "husky" or time.time() - old["t"] > 2): state["pose"] = None     # a wall-tag position stands while it is new
                            if fresh:
                                state["last_pose"] = state["pose"]
                                if old and fresh["t"] > old["t"]:
                                    dt = fresh["t"] - old["t"]
                                    state["robot"].update(moving=math.hypot(fresh["x"] - old["x"], fresh["y"] - old["y"]) > 0.03 * dt + 0.02
                                                          or abs(ceiling.wrap(fresh["th"] - old["th"])) > 0.1 * dt + 0.03, moving_t=fresh["t"])
                    state["husky"] = {"ok": True, "t": time.time(), "tag_app": running, "scan": n_scan, "size": [w, h], "boxes": boxes, "last_seen": last_seen, "pose": pose}
                    time.sleep(0.1)
        except Exception as e:
            state["husky"] = {"ok": False, "error": str(e), "boxes": []}
            if UP_IS_HUSKY and (state["pose"] or {}).get("source") != "wall": state["pose"] = None
            time.sleep(2)

def button_loop():
    """Notice presses of the Clean button. Asleep, the robot answers nothing until
    Clean wakes it, so the first answer is a press. Awake, it reports the button.
    While a drive session (roomba-drive-server) has the port this only watches."""
    r = state["robot"]; lockf = open("/run/lock/roomba-serial.lock", "w"); down = False; misses = 0; next_batt = next_keep = 0.0; wheels = None
    s = serial.Serial("/dev/serial0", 115200, timeout=0.06)
    def ask(pid, n=1):
        s.reset_input_buffer(); s.write(bytes([142, pid])); b = s.read(n); return b if len(b) == n else None
    def pressed(how):
        r["clean_presses"] += 1; r["last_clean"] = time.time(); print("Clean pressed:", how, flush=True)
    while True:
        try: fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError: r["state"] = "driving"; down = False; time.sleep(0.5); continue
        try:
            b = ask(18)
            if b is None and misses >= 4:                   # the interface may just need opening
                s.write(bytes([128])); time.sleep(0.05); b = ask(18)
            if b is None:
                misses += 1
                if misses >= 5: r["state"] = "asleep"; down = False
            else:
                if r["state"] == "asleep":
                    time.sleep(0.3); src = ask(34); down = True
                    if src == b"\0": pressed("woke up")        # going on the charger wakes it too
                    next_batt = 0.0
                elif b[0] & 1 and not down: pressed("button"); down = True
                elif not b[0] & 1: down = False
                misses = 0; r["state"] = "awake"
                # Off the dock the robot sleeps after 5 idle minutes and then only Clean wakes it.
                # Touching Safe mode restarts that clock; on the dock it stays awake by itself.
                if time.time() > next_keep and (w := ask(43, 2)) and (src := ask(34)):
                    still = w == wheels; wheels = w; next_keep = time.time() + (60 if still else 5)
                    if still and src == b"\0" and r.get("battery", {}).get("percent", 0) >= KEEP_AWAKE_PERCENT and not b[0] & 1:
                        s.write(bytes([131])); time.sleep(0.05); s.write(bytes([128])); time.sleep(0.05); r["kept_awake"] = time.time()
                if time.time() > next_batt and (g := ask(3, 10)) and (src := ask(34)):
                    c, mv, ma, _, left, full = struct.unpack(">BHhbHH", g); next_batt = time.time() + 10
                    if full: r["battery"] = {"t": time.time(), "percent": round(100 * left / full), "mah": left, "full_mah": full, "volts": mv / 1000, "ma": ma,
                                             "on_charger": src != b"\0", "charging": {1: "reconditioning", 2: "full", 3: "trickle", 4: "waiting", 5: "fault"}.get(c)}
        finally: fcntl.flock(lockf, fcntl.LOCK_UN)
        time.sleep(0.5 if r["state"] == "asleep" else 0.1)

def shop_map():
    m = json.load(open(os.path.join(HERE, "shop_model.json"))); w = json.load(open(os.path.join(HERE, "site_map.json")))
    walls = {}
    for k in w["marks"]:
        if k["kind"] == "tag" and (k["tape"] or k["found"]): walls[k["mark"].split()[1]] = (k["tape"] or k["found"])[:2]
    return {"outline": m["garage_outline"], "boxes": [{"name": b["name"], "corners": b["corners"]} for b in m["boxes"]],
            "ceiling": {i: v[:2] for i, v in model["tags"].items()}, "wall": walls}

class Page(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, body, kind):
        self.send_response(200); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        try:
            p, _, query = self.path.partition("?")
            if p in ("/", "/state.json", "/frame.jpg", "/ceiling.mjpg") and query != "idle": asked["t"] = time.time()
            if p == "/": self.send(open(os.path.join(HERE, "eyes.html"), "rb").read(), "text/html; charset=utf-8")
            elif p == "/map.json": self.send(json.dumps(shop_map()).encode(), "application/json")
            elif p == "/state.json":
                with lock: b = json.dumps({"now": time.time(), **state, "seen": seen}).encode()
                self.send(b, "application/json")
            elif p == "/frame.jpg" and frame["jpg"]: self.send(frame["jpg"], "image/jpeg")
            elif p == "/walls.json": self.send(json.dumps(list(wall_log)).encode(), "application/json")
            elif p == "/husky.json": self.send(json.dumps(list(husky_log)).encode(), "application/json")
            elif p == "/ceiling.mjpg":
                self.send_response(200); self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=f"); self.end_headers(); n = 0
                while True:
                    with lock:
                        while frame["n"] == n: lock.wait()
                        n, j = frame["n"], frame["jpg"]; asked["t"] = time.time()
                    if j is None: continue
                    self.wfile.write(b"--f\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(j) + j + b"\r\n")
            else: self.send_error(404)
        except (BrokenPipeError, ConnectionResetError): pass

if __name__ == "__main__":
    for f in (camera_loop, tag_loop, husky_loop, button_loop, hub_loop): threading.Thread(target=f, daemon=True).start()
    s = ThreadingHTTPServer(("", PORT), Page); s.daemon_threads = True; s.serve_forever()
