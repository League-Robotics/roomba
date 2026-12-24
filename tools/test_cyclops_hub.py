#!/usr/bin/env python3
"""cyclops_hub.py and blind_legs.py without a robot, a camera or a broker: where it says it is, and that stop stops.
  uv run --no-project --with numpy --with opencv-python-headless --with grpcio python3 tools/test_cyclops_hub.py
Needs busbot-core and busboom-home-network beside robot-projects, or see neighbours.py. The stop tests need Linux (/proc) for finding the driving program; on a Mac that is stood in for."""
import json, math, os, subprocess, sys, tempfile, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import neighbours; from pretend_roomba import Roomba
sys.path.append(neighbours.TOOLS); r = Roomba(); os.environ["ROOMBA_LOCK"], os.environ["ROOMBA_PORT"] = os.path.join(tempfile.mkdtemp(), "lock"), r.port
import cyclops_hub as H
import numpy as np

class Broker:
    said = []
    def is_connected(self): return True
    def publish(self, topic, b, **_k): self.said.append((topic.split("/")[-1], json.loads(b)))
    def last(self, kind): return [d for k, d in self.said if k == kind][-1]
def until(f, s=5):
    end = time.time() + s
    while time.time() < end:
        if f(): return True
        time.sleep(0.02)

with open(neighbours.WELDING_TABLE) as f: eye = H.Eye(json.load(f)["check_camera"])
assert np.abs(eye.floor([(665, 423)])).max() < 1; print("ok  the yellow dot is where it is")
now, H.MOUNT = H.MOUNT, {"ahead": -2.2, "left": 2.8, "up": 13.0, "turn": -91.2}             # as tag 73 sat on the first base
x, y, h = eye.place([[700.3, 329.6], [700.6, 347.1], [682.8, 346.9], [683.25, 329.4]])      # the end of the tour of 2026-12-22: at pixel 683,327, facing the saw bench's far side (east)
assert math.dist((x, y), (-0.143, 0.051)) < 0.02 and abs(h + 90) < 2; print(f"ok  the end of the first tour: {x:.3f}, {y:.3f}, {h:.0f} deg"); H.MOUNT = now

r.start(); body = H.Body(); body.driver = lambda: legs.pid; b = Broker(); hub = H.Hub(b, eye, body); threading.Thread(target=body.watch, daemon=True).start()
assert until(lambda: body.state == "idle") and body.last["percent"] == 50; hub.activity(False); assert b.last("activity")["battery_percent"] == 50; print("ok  battery")
eye.look = lambda: (x, y, h); assert hub.step(time.time()) is False and b.last("pose")["heading_deg"] == round(h, 1); eye.look = lambda: (x + .1, y, h); assert hub.step(time.time()); n = len(b.said); assert not hub.step(time.time()) and len(b.said) == n
eye.look = lambda: None; hub.step(time.time()); assert len(b.said) == n and hub.blind; hub.blind = ""; print("ok  a pose when it moves, none when it isn't seen")
def drive():
    global legs
    legs = subprocess.Popen([sys.executable, "-u", os.path.join(HERE, "blind_legs.py"), os.environ["ROOMBA_PORT"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
    assert legs.stdout.readline().startswith("ready"); legs.stdin.write("h\ngo 300\n"); assert until(lambda: r.v[0] > 50 and body.state == "driving")
def beat():
    try:
        while legs.poll() is None: legs.stdin.write("h\n"); time.sleep(0.15)
    except (OSError, ValueError): pass
ask = lambda i, do, **k: hub.command({"id": i, "do": do, "t": time.time(), **k})
drive(); threading.Thread(target=beat, daemon=True).start(); t = time.time(); ask("a1", "stop"); took = time.time() - t
assert r.v == (0, 0) and b.last("reply")["state"] == "done" and legs.wait(2) == 0 and "told to stop" in legs.stdout.read(); print(f"ok  stop ends a drive, in {took:.2f} s")
assert until(lambda: body.state == "idle"); drive(); legs.kill(); legs.wait(); assert r.v[0] > 50 or body.state != "driving"; assert until(lambda: r.v == (0, 0), 1.5); print("ok  the driving program killed in a move: wheels off")
assert until(lambda: body.state == "idle"); drive(); threading.Thread(target=beat, daemon=True).start(); os.kill(legs.pid, 17 if sys.platform == "darwin" else 19); ask("a2", "stop")
assert r.v == (0, 0) and b.last("reply")["state"] == "failed"; legs.kill(); legs.wait(); print("ok  the driving program hangs: wheels off all the same, and it says so")
ask("a3", "goto", x=0, y=0); assert b.last("reply")["state"] == "refused"; n = len(b.said); ask("a3", "stop"); ask("a4", "stop", expires=time.time() - 1); assert len(b.said) == n; print("ok  refuses to drive; nothing twice, nothing late")
r.awake = False; assert until(lambda: body.state == "asleep", 20); hub.activity(False); assert "asleep" in b.last("activity")["note"]; r.awake, r.dock = True, 2; assert until(lambda: body.state == "charging", 12); r.awake = False; assert until(lambda: body.state == "asleep", 60); hub.activity(False); assert "on its dock, asleep" in b.last("activity")["note"], b.last("activity"); print("ok  asleep, on its dock, and asleep there")
