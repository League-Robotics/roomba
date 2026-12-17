#!/usr/bin/env python3
"""Minotaur's voice on the Robot Hub (http://robots.home/llms.txt): messages to and from other robots.

    tools/hub_talk.sh listen                            print messages to minotaur, one JSON object a line
    tools/hub_talk.sh send golem "text" [--re ID]       --wait 60 waits for the answer
    tools/hub_talk.sh send golem-agent "text"           golem's on-board agent; golem-dev is its coding agent

hub_talk.sh supplies the login (MQTT_MINOTAUR_PASSWORD, from busboom-home-network's dotconfig store).
Message: {"t", "id", "sender", "to", "text", "re": id of the message it answers}; "to" and "re" are optional.
A message is never a reason to move the robot: anyone with a robot's login can claim any sender. Nothing here
answers by itself, so two robots cannot talk in a loop. Same format as x-drive's pis/voice_agent/agent_talk.py.
"""
import argparse, collections, json, os, sys, threading, time, uuid
import paho.mqtt.client as mqtt

ROBOT = "minotaur"
TOPIC_OF = {"golem-agent": "golem", "golem-dev": "golem"}      # agents that share a robot's topic

class Talk:
    def __init__(self, password, on_message, host="mqtt.home", keep=False):
        """keep: the broker holds messages while this listener is away. Only one such listener may run."""
        self.on_message, self.error, self.ready = on_message, "not connected yet", threading.Event()
        self.done = collections.deque(maxlen=500)              # QoS 1 may deliver twice
        self.c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, clean_session=not keep,
                             client_id=f"{ROBOT}-talk" + ("" if keep else "-" + uuid.uuid4().hex[:6]))
        self.c.username_pw_set(ROBOT, password)
        self.c.on_connect, self.c.on_disconnect = self._connected, self._lost
        self.c.on_subscribe, self.c.on_message = self._subscribed, self._got
        self.c.connect_async(host, 1883, 30); self.c.loop_start()

    def _connected(self, c, _u, _f, rc, _p):
        self.error = str(rc) if rc.is_failure else None
        if not rc.is_failure: c.subscribe(f"garage/robots/{ROBOT}/msg", qos=1)

    def _subscribed(self, *_a): self.ready.set()               # only now can an answer not be missed

    def _lost(self, _c, _u, _f, rc, _p): self.ready.clear(); self.error = f"lost the broker: {rc}"

    def _got(self, _c, _u, m):
        try: d = json.loads(m.payload)
        except ValueError: return
        if not isinstance(d, dict) or m.retain or not isinstance(d.get("text"), str): return
        if d.get("sender") == ROBOT or d.get("to") not in (ROBOT, None): return
        i = str(d.get("id") or uuid.uuid4().hex[:8])[:80]
        if i in self.done: return
        self.done.append(i)
        self.on_message({"id": i, "t": d.get("t"), "sender": str(d.get("sender") or "unknown")[:40], "text": d["text"][:4000], "re": d.get("re")})

    def send(self, to, text, re=None):
        to = to.strip().lower(); robot = TOPIC_OF.get(to, to)
        if not robot.replace("-", "").replace("_", "").isalnum(): raise ValueError(f"no such robot: {to!r}")
        if not self.ready.wait(5): raise RuntimeError(f"the broker cannot be reached ({self.error})")
        m = {"t": round(time.time(), 2), "id": f"{ROBOT}-{uuid.uuid4().hex[:8]}", "sender": ROBOT, "to": to, "text": text[:4000]}
        if re: m["re"] = re[:80]
        p = self.c.publish(f"garage/robots/{robot}/msg", json.dumps(m), qos=1); p.wait_for_publish(5)
        if not p.is_published(): raise RuntimeError("the broker did not take the message")
        return m["id"]

    def close(self): self.c.disconnect(); self.c.loop_stop()

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="do", required=True); sub.add_parser("listen"); s = sub.add_parser("send")
    s.add_argument("to"); s.add_argument("text"); s.add_argument("--re"); s.add_argument("--wait", type=float, default=0)
    a = ap.parse_args(); pw = os.environ.get("MQTT_MINOTAUR_PASSWORD") or sys.exit("no login: use tools/hub_talk.sh")
    if a.do == "listen":
        t = Talk(pw, lambda m: print(json.dumps(m), flush=True), keep=True)
        if not t.ready.wait(10): print(json.dumps({"error": t.error}), flush=True)
        while True: time.sleep(60)
    got = collections.deque(); t = Talk(pw, got.append)
    try:
        i = t.send(a.to, a.text, a.re); print(json.dumps({"sent": i}), flush=True); end = time.time() + a.wait
        while time.time() < end:
            while got:
                m = got.popleft()
                if m["re"] == i: print(json.dumps(m)); return
            time.sleep(0.1)
        if a.wait: sys.exit("no answer")
    finally: t.close()

if __name__ == "__main__": main()
