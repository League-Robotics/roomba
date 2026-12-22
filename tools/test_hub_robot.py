#!/usr/bin/env python3
"""hub_robot.py's shutdown, without a robot or a broker. Turns nothing off.
  uv run --no-project --with pyserial python3 tools/test_hub_robot.py"""
import json, os, sys, tempfile, threading, time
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
