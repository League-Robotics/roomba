#!/usr/bin/env python3
"""cyclops-hub: Cyclops on the Robot Hub (http://robots.home/llms.txt). Runs on its Pi, heimdall (ansible/playbooks/cyclops.yml).

Cyclops can't see: the shop's floor camera (buzzkill, camera 4) sees the tag on its back. This takes that camera's pictures, works
out where the robot is and says so on the hub, with its battery. Every 20 s while it stands still, about 3 times a second when it moves.

It takes one command, stop. It never drives: tools/floor_drive.py does that, through tools/blind_legs.py on this Pi. Both hold
/run/lock/roomba-serial.lock while they use the robot. When blind_legs.py lets go of it, however it ended, this stops the wheels:
nothing else would, if it had died in a move.

Its own web page, http://cyclops.home, is served from here too: cyclops_web.py.

With Busbot Core on the robot (bb_core.py) its hub client has the broker and takes the hub's stop. This program then tells it where the robot is
and how its battery is; everything else is the same, the page's stop button and "the driving program is gone: wheels off" too.

The camera's place is in welding_table.json ("check_camera"), and table.py reads it (neighbours.py says where both come from).
If the plate with the tag is moved on the robot, measure MOUNT again.
"""
import fcntl, json, math, os, select, signal, struct, sys, termios, threading, time
import cv2, numpy as np
from datetime import datetime
from zoneinfo import ZoneInfo
import bb_core, cyclops_web
from table import Unsure, picture, room                      # the hub's own way of reading its cameras

NAME, TAG = "cyclops", 73                                    # 36h11
MOUNT = {"ahead": -2.2, "left": 2.8, "up": 13.0, "turn": -91.2}      # cm from the turning centre to the tag, and degrees from the way the
                                                             # tag's top edge runs to straight ahead. From the drive of 2026-12-22
INFO = {"type": "Roomba, no front sensors: it can't feel or see what it meets", "ip": "192.168.4.105", "radius_m": 0.17,
        "wears": [f"36h11-{TAG}"], "accepts": ["stop"]}
LOCK, PORT = os.environ.get("ROOMBA_LOCK", "/run/lock/roomba-serial.lock"), os.environ.get("ROOMBA_PORT", "/dev/ttyS0")
CAMERA_HOST = os.environ.get("APRILCAM", "buzzkill-rg.home:5280")
REST, KEEP, SAY = 20, 20, 60                                 # s: between looks at rest; of quick looks after a move; at most between two words on the hub
LOW = 25                                                     # %: says that it wants its dock

class Eye:
    """Where the robot is, from one picture of the floor camera."""
    def __init__(self, cam):
        self.cam, self.K, self.D, self.H = cam, np.array(cam["matrix"]), np.array(cam["distortion"]), np.array(cam["homography"])
        self.shot = None                                     # the last picture: when, the picture, the tag's corners in it or None
        self.dot = (0.094, 0.008, 0.0)                       # the yellow dot in the shop frame; the hub says if that changes
        self.find = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11))
        p = self.find.getDetectorParameters(); p.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX; self.find.setDetectorParameters(p)
    def floor(self, px, up=0.0):
        """Pixels of things `up` cm above the floor -> cm north and west of the yellow dot."""
        u = cv2.undistortPoints(np.array(px, float).reshape(-1, 1, 2), self.K, self.D, P=self.K).reshape(-1, 2)
        q = np.c_[u, np.ones(len(u))] @ self.H.T; q = q[:, :2] / q[:, 2:]; under = np.array(self.cam["under_it_cm"])
        return room(under + (q - under) * (1 - up / self.cam["height_cm"]), self.cam)
    def place(self, corners):
        """The tag's corners -> (x, y in m, heading in degrees) of the robot in the shop frame."""
        c = self.floor(corners, MOUNT["up"]); d = c[1] + c[2] - c[0] - c[3]; th = math.atan2(d[1], d[0]) + math.radians(MOUNT["turn"])
        C, S = math.cos(th), math.sin(th); n, w = (c.mean(0) - [C * MOUNT["ahead"] - S * MOUNT["left"], S * MOUNT["ahead"] + C * MOUNT["left"]]) / 100
        x, y, t = self.dot; return x + math.cos(t) * n - math.sin(t) * w, y + math.sin(t) * n + math.cos(t) * w, math.degrees(math.remainder(th + t, 2 * math.pi))
    def look(self):
        im = picture(CAMERA_HOST, self.cam["name"], "jpeg")
        if im is None or [im.shape[1], im.shape[0]] != self.cam["size"]: raise Unsure("the floor camera gives another picture size than it was measured at")
        c, i, _ = self.find.detectMarkers(im); at = [v[0] for k, v in zip([] if i is None else i.ravel(), c) if k == TAG]
        self.shot = (time.time(), im, at[0].round(1).tolist() if len(at) == 1 else None)
        return self.place(at[0]) if len(at) == 1 else None

SHOP = ZoneInfo("America/Los_Angeles")         # the Pi's own clock is on UTC
LAST = os.environ.get("CYCLOPS_LAST", "/run/cyclops-hub.last")          # the last battery reading, for when this program starts and the robot sleeps
def keep(s):
    try:
        with open(LAST, "w") as f: json.dump(s, f)
    except OSError: pass
def kept():
    try:
        with open(LAST) as f: return json.load(f)
    except (OSError, ValueError): return None

class Body:
    """The Roomba's serial port, when no driving program has it."""
    def __init__(self):
        self.lock = os.open(LOCK, os.O_RDWR | os.O_CREAT, 0o644); self.fd = os.open(PORT, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        a = termios.tcgetattr(self.fd); a[0] = a[1] = a[3] = 0; a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL; a[4] = a[5] = termios.B115200
        termios.tcsetattr(self.fd, termios.TCSANOW, a); self.mine = threading.Lock(); self.state, self.last, self.misses = "unknown", kept(), 0
    def take(self):
        try: fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB); return True
        except BlockingIOError: return False
    def give(self): fcntl.flock(self.lock, fcntl.LOCK_UN)
    def driver(self):
        """Process number of the driving program that has the port, or None."""
        try:
            pid = int(os.pread(self.lock, 20, 0).split()[0])
            with open(f"/proc/{pid}/cmdline", "rb") as f: return pid if b"blind_legs" in f.read() else None
        except (OSError, ValueError, IndexError): return None
    def still(self):
        """Wheels off, whatever mode it is in; then Passive."""
        for _ in range(3): os.write(self.fd, struct.pack(">Bhh", 145, 0, 0)); time.sleep(0.02)
        os.write(self.fd, bytes([128]))
    def read(self):
        os.write(self.fd, bytes([128])); time.sleep(0.05); termios.tcflush(self.fd, termios.TCIFLUSH); os.write(self.fd, bytes([142, 100])); r = b""; end = time.time() + 0.2
        while time.time() < end and len(r) < 80:
            if select.select([self.fd], [], [], 0.05)[0]: r += os.read(self.fd, 4096)
        if len(r) != 80 or b"bat:" in r or r[40] > 3: return None
        mv, ma, _, left, full = struct.unpack(">HhbHH", r[17:26])
        return {"t": time.time(), "percent": min(100, round(100 * left / full)), "volts": mv / 1000, "ma": ma, "dock": bool(r[39])} if full else None
    def watch(self):
        """For ever: is it driven, awake, charging?"""
        driven, due = False, 0.0
        while True:
            with self.mine:
                if not self.take(): self.state = "driving"; driven = True
                else:
                    try:
                        if driven: self.still(); driven = False; due = 0.0; print("the driving program is gone: wheels off", flush=True)
                        if time.time() >= due:
                            s = self.read(); self.misses = 0 if s else self.misses + 1; due = time.time() + (10 if s or self.misses > 3 else 1)
                            if s: self.last = s; self.state = "charging" if s["dock"] else "idle"; keep(s)
                            elif self.misses > 3: self.state = "asleep"
                    except OSError as e: self.state = "unknown"; print("serial port:", repr(e), flush=True)
                    finally: self.give()
            time.sleep(0.5)
    def stop(self):
        """Ends the driving program and stops the wheels. (True if all is still, what it did)"""
        pid = self.driver() if not self.take() else self.give()
        if pid: os.kill(pid, signal.SIGTERM)                 # once: it stops the wheels as it leaves
        end = time.time() + 1.5
        while not (free := self.take()) and time.time() < end: time.sleep(0.05)
        try: self.still()                                    # even if the program hangs
        finally:
            if free: self.give()
        return free, ("stopped the driving program" if pid else "was not moving") if free else "sent the wheels stop, but the driving program did not end"

class Hub:
    core = None                                              # the way to Busbot Core's hub client, if that has the broker
    def __init__(self, client, eye, body): self.c, self.eye, self.body, self.handled, self.said, self.blind, self.at = client, eye, body, {}, {}, "", None
    def on_the_hub(self): return self.core.connected() if self.core else self.c.is_connected()
    def say(self, kind, body, retain=True, qos=1):
        if self.core: self.core.say(**{kind: body})          # pose and activity: it says the rest itself
        elif self.c.is_connected(): self.c.publish(f"garage/robots/{NAME}/{kind}", json.dumps({"t": time.time(), **body}), qos=qos, retain=retain)
    def hello(self): self.said = {}; self.say("status", {"online": True}); self.say("info", INFO)
    def connected(self, c, _u, _f, rc, _p):
        print("broker:", rc, flush=True)
        if not rc.is_failure: self.hello(); c.subscribe([(f"garage/robots/{NAME}/cmd", 1), (f"garage/robots/{NAME}/status", 1), ("garage/map/info", 0)])
    def message(self, _c, _u, m):
        try:
            d = json.loads(m.payload)
            if m.topic == "garage/map/info": f = d["frames"]["dot"]; self.eye.dot = (float(f["x"]), float(f["y"]), math.radians(f.get("turn_deg", 0)))
            elif m.topic.endswith("/status"):
                if d.get("online") is False: self.hello()    # an earlier connection's last will: we are here
            elif m.topic.endswith("/cmd") and not m.retain: threading.Thread(target=self.command, args=(d,), daemon=True).start()
        except (ValueError, KeyError, TypeError, AttributeError) as e: print("bad message on", m.topic, repr(e), flush=True)
    def command(self, d):
        i, ends = d.get("id"), d.get("expires", d.get("t", 0) + 10)
        if not isinstance(i, str) or not i or i in self.handled or not isinstance(ends, (int, float)) or time.time() > ends: return
        self.handled = dict(list(self.handled.items())[-200:]) | {i: 1}; print("command", json.dumps(d)[:300], flush=True)
        if d.get("do") == "stop": ok, note = self.body.stop(); state = "done" if ok else "failed"
        else: state, note = "refused", f"cyclops only takes stop, not {str(d.get('do'))[:40]!r}: it has no front sensors, and is driven with tools/floor_drive.py"
        print("reply", i[:80], state, note, flush=True); self.say("reply", {"id": i[:80], "state": state, "note": note}, retain=False)
    def activity(self, moving):
        b, s = self.body.last, self.body.state; notes = [self.blind] if self.blind else []
        if s == "asleep":                                    # on its dock it always goes silent a minute after docking (2026-12-22)
            notes.append(("on its dock, asleep" if b and b["dock"] else "asleep: press Clean to wake it") + (datetime.fromtimestamp(b["t"], SHOP).strftime("; battery as it was at %H:%M") if b else ""))
        if b and b["percent"] <= LOW and not b["dock"]: notes.append("battery low: it needs its dock")
        body = {"doing": s, "moving": moving, "note": "; ".join(notes), "battery_percent": b and b["percent"]}; t, old = self.said.get("activity", (0, None))
        if self.core:                                        # said every time: it passes on what is new, and forgets what isn't said again
            self.said["activity"] = (time.time(), body); self.say("activity", {k: body[k] for k in ("doing", "moving", "note")}); self.core.base(state="charging" if b and b["dock"] else "ready", battery=b and b["percent"])
            if f := (self.core.state().get("frames") or {}).get("dot"): self.eye.dot = (f["x"], f["y"], math.radians(f["turn_deg"]))
        elif body != old and time.time() - t > 1 or time.time() - t > SAY: self.said["activity"] = (time.time(), body); self.say("activity", body)
    def step(self, now):
        """One look. True if it has moved since the last one."""
        try: p = self.eye.look(); self.blind = "" if p else "the floor camera does not see me"
        except Unsure as e: p = None; self.blind = str(e)[:120]
        if not p: return False                               # no place, no pose
        self.at = (now, *p)
        t, x, y, h = self.said.get("pose", (0, 9e9, 0, 0)); moved = math.hypot(p[0] - x, p[1] - y) > 0.01 or abs(math.remainder(p[2] - h, 360)) > 1.5
        if moved or now - t > SAY:
            self.said["pose"] = (now, *p); self.say("pose", {"t": round(now, 3), "x": round(p[0], 3), "y": round(p[1], 3), "heading_deg": round(p[2], 1), "sigma_m": 0.03, "sigma_deg": 3, "from": ["camera"]}, qos=0)
        return moved and x < 9e8
    def run(self):
        threading.Thread(target=self.body.watch, daemon=True).start(); moved, looked = 0.0, 0.0
        while True:
            now = time.time(); quick = self.body.state == "driving" or now - moved < KEEP
            if now - looked >= (0.3 if quick else REST):
                looked = now
                try: moved = now if self.step(now) else moved
                except Exception as e: self.blind = "can't read the floor camera"; print("camera:", repr(e), flush=True)
            self.activity(now - moved < 2); time.sleep(0.05 if quick else 0.5)

def with_core(core, cam):
    hub = Hub(None, Eye(cam), Body()); hub.core = core; print("with Busbot Core's hub client, at", core.at, flush=True)
    bb_core.watch(lambda: os._exit(0)); cyclops_web.start(hub); hub.run()

def main():
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "welding_table.json")) as f: cam = json.load(f)["check_camera"]
    if core := bb_core.hub_client(): return with_core(core, cam)
    import paho.mqtt.client as mqtt
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="cyclops-robot"); hub = Hub(c, Eye(cam), Body()); c.username_pw_set(NAME); c.on_connect, c.on_message = hub.connected, hub.message
    if cyclops_web.start(hub): INFO["web"] = cyclops_web.URL  # no page, no address
    c.will_set(f"garage/robots/{NAME}/status", json.dumps({"online": False}), qos=1, retain=True)
    def leave(*_a): c.publish(f"garage/robots/{NAME}/status", json.dumps({"t": time.time(), "online": False}), qos=1, retain=True); time.sleep(0.5); os._exit(0)
    signal.signal(signal.SIGTERM, leave); bb_core.watch(leave); c.connect_async(os.environ.get("MQTT_HOST", "mqtt.home"), int(os.environ.get("MQTT_PORT", 1883)), 20); c.loop_start(); hub.run()

if __name__ == "__main__": main()
