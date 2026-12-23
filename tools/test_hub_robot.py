#!/usr/bin/env python3
"""hub_robot.py's shutdown and where it starts docking from, without a robot or a broker. Turns nothing off.
  uv run --no-project --with pyserial python3 tools/test_hub_robot.py"""
import json, math, os, sys, tempfile, threading, time
import hub_robot as H

class Broker:
    def __init__(self): self.said = []
    def is_connected(self): return True
    def publish(self, topic, b, **_k): self.said.append((topic.split("/")[-1], json.loads(b)))

flag = os.path.join(tempfile.mkdtemp(), "off"); H.POWER_OFF = ["touch", flag]; H.HUB_MAP = "http://127.0.0.1:1/none"
def robot(claim=None): b = Broker(); r = H.Robot(b); r.claim = claim or {}; return r, b
def ask(r, b, i="a1", do="shutdown", **k): r.command({"id": i, "do": do, "sender": "announcer", "t": time.time(), **k}, False); time.sleep(0.4); return [d["state"] for t, d in b.said if t == "reply" and d["id"] == i]

r, b = robot(); assert ask(r, b) == ["accepted"] and os.path.exists(flag); assert ask(r, b) == ["accepted"]; print("ok  turns off, once")
assert ask(r, b, "a2", "goto", x=0, y=0) == ["refused"] and "turning off" in b.said[-1][1]["note"]; print("ok  takes no drive while it turns off")
os.remove(flag); busy = {"who": "roomba-dev", "why": "a test", "until": time.time() + 60}; r, b = robot(busy); assert ask(r, b) == ["refused"] and not os.path.exists(flag)
assert ask(r, b, "a2", override=True) == ["accepted"] and os.path.exists(flag); print("ok  claims count")
os.remove(flag); r, b = robot(); r.job = "goto"; order = []; r.cancel = lambda why: (order.append(why), threading.Timer(0.6, lambda: setattr(r, "job", None)).start())
assert ask(r, b) == [] and not os.path.exists(flag); time.sleep(0.6); assert os.path.exists(flag) and order == ["shutting down"]; print("ok  a drive ends first")
H.POWER_OFF = ["false"]; r, b = robot(); assert ask(r, b) == ["accepted", "failed"] and not r.leaving; print("ok  says so when it can't")
r, b = robot(); assert ask(r, b, expires=time.time() - 1) == []; print("ok  never late")

r, b = robot(); r.fresh_map = lambda: None; r.boxes = []; near = lambda p, q: math.dist(p, q) < 1e-6
assert near(r.dock_front((-1.0, 0.1, math.pi)), (-1.0 + H.DOCK_FRONT, 0.1)) and near(r.dock_front((1.4, 1.5, math.pi / 2)), (1.4, 1.5 - H.DOCK_FRONT)); print("ok  docks from straight in front, whichever way the dock faces")
r.boxes = [{"name": "bench", "corners": [[0, 0.6], [1.18, 0.6], [1.18, 1.5], [0, 1.5]]}]; d = (1.4, 1.5, math.pi / 2); p = r.dock_front(d); out, side = H.dock.ahead(p, d)
assert H.free(p, r.boxes, {}) >= H.CLEAR and out >= 0.7 and abs(side) <= 0.4 * out; print("ok  moves over for a bench beside the way in")
r.boxes = [{"name": "bench", "corners": [[-3, -3], [3, -3], [3, 3], [-3, 3]]}]; assert near(r.dock_front(d), (1.4, 1.5 - H.DOCK_FRONT)); print("ok  no room: the plain place, for the refusal to name what is there")

H.dock.known = lambda: (1.5, 1.5, 2.11); r, b = robot(); r.fresh_map = lambda: None; r.boxes = []
class M:
    def __init__(self, who, **d): self.topic, self.payload, self.retain = f"garage/robots/{who}/pose", json.dumps(d), True
r.message(None, None, M("golem", x=2.06, y=1.6, radius_m=0.24)); r.message(None, None, M("kraken", x=0.28, y=0.04, radius_m=0.24)); n = r.near()
assert n["golem"][3] == H.BESIDE and n["kraken"][3] == H.PARKED and not H.blocked_by((1.73, 1.11), n) and H.blocked_by((1.80, 1.35), n) == "golem"; print("ok  passes closely by robots that stand still, closest beside the dock")
r.message(None, None, M("golem", x=1.98, y=1.5)); n = r.near(); assert n["golem"][3] == H.APART and H.blocked_by((1.73, 1.11), n) == "golem"; assert n["kraken"][3] == H.PARKED; print("ok  keeps its distance once one moves")
aisle = [{"name": "saw", "corners": [[-1, -3.4], [1.7, -3.4], [1.7, -0.8], [-1, -0.8]]}, {"name": "cart", "corners": [[-1, 0.63], [1.18, 0.63], [1.18, 3], [-1, 3]]}]; c = {"cyclops": (-0.14, 0.05, 0.17, H.PARKED)}
way = H.plan((-0.75, -0.3), (1.6, 0.3), aisle, c); assert all(H.line_ok(a, b, aisle, c) for a, b in zip([(-0.75, -0.3)] + way, way)); print("ok  finds the way round one parked in the aisle")
try: H.plan((-0.75, -0.3), (1.6, 0.3), aisle, {"cyclops": (-0.14, 0.05, 0.17, H.APART)}); raise SystemExit("drove past a moving robot")
except H.Refused: print("ok  waits if that one is moving about")
p = (-0.22, -0.32); way = [p] + H.plan(p, (1.6, 0.3), aisle, c); g = [math.dist(q, c["cyclops"][:2]) for q in way]; assert H.blocked_by(p, c) and g[1] > g[0]; print("ok  gets away from one it stands too close to")
a, b = (0, 0), (2, 0); near = lambda p, q: math.dist(p, q) < 1e-6
assert near(H.drive.aim((1, 0.1), a, b), (1.25, 0)) and near(H.drive.aim((1.9, 0), a, b), b) and near(H.drive.aim((-0.1, 0), a, b), (0.25, 0)) and near(H.drive.aim((1, 1), b, b), b); print("ok  steers back onto the line")
