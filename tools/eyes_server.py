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

The original HuskyLens never sends pictures over its serial cable, only the boxes
it has recognised, so the page draws those. Its ids are the order tags were
taught in (0 = not taught), not the printed numbers. Keep it on 9600 baud.
"""
import collections, fcntl, json, math, os, struct, subprocess, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import cv2, numpy as np, serial
import ceiling

HERE = os.path.dirname(os.path.abspath(__file__))
PORT, WIDTH, HEIGHT, FPS = 8080, 1536, 864, 4
KEEP_AWAKE_PERCENT = 25        # below this, off the dock, the robot is left to sleep
HUSKY_DEV = "/dev/ttyUSB0"
cv2.setNumThreads(2)                       # leave the Pi room to answer the page
model, mount = json.load(open(ceiling.MODEL)), json.load(open(ceiling.MOUNT))
lock = threading.Condition(); asked = {"t": 0.0}; IDLE_AFTER = 30.0
frame = {"n": 0, "t": 0.0, "jpg": None}
state = {"camera": {"ok": False}, "pose": None, "last_pose": None, "husky": {"ok": False, "boxes": []},
         "robot": {"state": "unknown", "clean_presses": 0, "last_clean": None, "battery": None}}
WALLS = os.path.join(HERE, "wall_tags.json")                 # {id: [x, y, facing rad, height]}, surveyed by this robot
walls = json.load(open(WALLS))["tags"] if os.path.exists(WALLS) else {}
wall_log = collections.deque(maxlen=4000)      # every wall tag sighting made while a ceiling tag gave the position
husky_log = collections.deque(maxlen=2000)      # every HuskyLens reply that had a box
seen = {}                                   # ceiling tag id -> last time seen

def wanted():
    """The camera runs only while someone is asking for it, or the robot is being driven: it drains the robot's battery."""
    return time.time() - asked["t"] < IDLE_AFTER or state["robot"]["state"] == "driving"

def camera_loop():
    """Split rpicam-vid's motion-JPEG stream into pictures; restart it if it dies, rest when not wanted."""
    cmd = ["rpicam-vid", "-n", "-t", "0", "--mode", "2304:1296", "--width", str(WIDTH), "--height", str(HEIGHT), "--framerate", str(FPS),
           "--codec", "mjpeg", "-q", "70", "--flush", "--exposure", "sport", "--autofocus-mode", "manual", "--lens-position", "0.4", "-o", "-"]
    while True:
        if not wanted():
            with lock: state["camera"] = {"ok": False, "resting": True}; state["pose"] = None; frame["jpg"] = None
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
            r = ceiling.robot_pose(found, model, mount); source = "ceiling"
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
            if not r and (w := ceiling.wall_pose(found, walls, model, mount)): r = w; source = f"wall {w[4]}"
        except Exception as e:
            state["camera"] = {"ok": False, "error": repr(e)}; continue
        now = time.time(); rate += 0.2 * (1 / max(now - last, 1e-3) - rate); last = now
        for i in found: seen[i] = t
        k = WIDTH / ceiling.W
        pose = r and {"t": t, "x": round(r[0], 4), "y": round(r[1], 4), "th": round(r[2], 4), "fit_m": round(r[3], 4), "source": source, "tags": sorted(i for i in found if str(i) in model["tags"] or str(i) in walls)}
        with lock:
            if frame["jpg"] is None: continue        # the camera went to rest meanwhile
            state["camera"] = {"ok": True, "t": t, "n": n, "rate_hz": round(rate, 1), "width": WIDTH, "height": HEIGHT,
                               "tags": {str(i): (q * k).round(1).tolist() for i, q in found.items()}}
            old = state["pose"]; state["pose"] = pose
            # "driving" only says a drive session has the serial port; this says whether it moves, and when that was seen
            if pose and old and t > old["t"]: state["robot"].update(moving=math.hypot(pose["x"] - old["x"], pose["y"] - old["y"]) > 0.03 * (t - old["t"]) + 0.01
                                                                    or abs(ceiling.wrap(pose["th"] - old["th"])) > 0.1 * (t - old["t"]) + 0.02, moving_t=t)
            if pose: state["last_pose"] = pose

def husky_frame(s, cmd, data=b""):
    f = bytes([0x55, 0xAA, 0x11, len(data), cmd]) + data; s.write(f + bytes([sum(f) & 255]))

def husky_read(s):
    """One (command, data) reply, or None."""
    h = s.read(5)
    while len(h) == 5 and h[:3] != b"\x55\xaa\x11": h = h[1:] + s.read(1)
    if len(h) < 5: return None
    d = s.read(h[3] + 1)
    return (h[4], d[:-1]) if len(d) == h[3] + 1 and (sum(h) + sum(d[:-1])) & 255 == d[-1] else None

def husky_loop():
    while True:
        try:
            with serial.Serial(HUSKY_DEV, 9600, timeout=0.4) as s:
                s.reset_input_buffer(); husky_frame(s, 0x2D, struct.pack("<H", 5)); r = husky_read(s)      # 5 = tag recognition
                tag_mode = bool(r and r[0] == 0x2E); last_seen = None
                while True:
                    s.reset_input_buffer(); husky_frame(s, 0x20); r = husky_read(s)
                    if not r or r[0] != 0x29: raise IOError("no answer from the HuskyLens")
                    n, learned = struct.unpack("<HH", r[1][:4]); boxes = []
                    for _ in range(min(n, 20)):
                        b = husky_read(s)
                        if b and b[0] == 0x2A: boxes.append(dict(zip(("x", "y", "w", "h", "id"), struct.unpack("<5H", b[1][:10]))))
                    if boxes: last_seen = time.time(); husky_log.append({"t": last_seen, "boxes": boxes})
                    state["husky"] = {"ok": True, "t": time.time(), "tag_mode_accepted": tag_mode, "learned": learned, "boxes": boxes, "last_seen": last_seen}
                    time.sleep(0.15)
        except Exception as e:
            state["husky"] = {"ok": False, "error": str(e), "boxes": []}; time.sleep(2)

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
    for f in (camera_loop, tag_loop, husky_loop, button_loop): threading.Thread(target=f, daemon=True).start()
    s = ThreadingHTTPServer(("", PORT), Page); s.daemon_threads = True; s.serve_forever()
