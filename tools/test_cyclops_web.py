#!/usr/bin/env python3
"""cyclops_web.py without a robot: the page, its picture, and that its stop button stops. A few seconds.
  uv run --no-project --with numpy --with opencv-python-headless --with grpcio python3 tools/test_cyclops_web.py
Needs busboom-home-network beside this repo's folder. `--keep` leaves the page up on http://localhost:8097 for ten minutes, with the real floor camera's picture."""
import json, os, sys, time, types, urllib.error, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); HUB = os.path.join(HERE, "../../../home-projects/busboom-home-network/services/robot-hub")
sys.path[:0] = [HERE, os.path.join(HUB, "tools")]
import cv2, numpy as np
import cyclops_hub as H, cyclops_web as W
PORT = int(os.environ.get("TEST_PORT", 8097)); U = f"http://127.0.0.1:{PORT}"

def ask(p, method="GET"):
    try:
        with urllib.request.urlopen(urllib.request.Request(U + p, method=method), timeout=5) as r: return r.status, r.headers["Content-Type"], r.read()
    except urllib.error.HTTPError as e: return e.code, e.headers["Content-Type"], e.read()

with open(os.path.join(HUB, "map/welding_table.json")) as f: eye = H.Eye(json.load(f)["check_camera"])
stops = []
def stop(): stops.append(1); return answer
answer = (True, "was not moving"); body = types.SimpleNamespace(state="unknown", last=None, stop=stop)
hub = H.Hub(types.SimpleNamespace(is_connected=lambda: False, publish=lambda *a, **k: None), eye, body); s = W.start(hub, PORT); assert s
state = lambda: json.loads(ask("/state.json")[2])
c, k, b = ask("/"); assert c == 200 and "html" in k and b"Cyclops" in b
q = state(); assert q["battery"] is q["place"] is q["picture"] is None and q["doing"] == "unknown" and ask("/floor.jpg")[0] == 503; print("ok  the page is there before anything is known")

im = np.full((800, 1280, 3), 200, np.uint8); tag = cv2.aruco.generateImageMarker(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11), H.TAG, 40); im[380:420, 640:680] = tag[..., None]; real, H.picture = H.picture, lambda *a: im
body.state, body.last = "idle", {"t": time.time(), "percent": 50, "volts": 16.0, "ma": -300, "dock": False}; hub.step(time.time()); hub.activity(False); q = state(); x, y, h = eye.place(np.array(q["tag"]))
assert np.abs(np.mean(q["tag"], 0) - [660, 400]).max() < 2 and q["battery"]["percent"] == 50 and q["doing"] == "idle"
assert abs(q["place"]["north_m"] - (x - eye.dot[0])) < .01 and abs(q["place"]["west_m"] - (y - eye.dot[1])) < .01 and abs(q["place"]["heading_deg"] - h) < 1; print("ok  battery, place from the yellow dot, and the tag in the picture")
c, k, b = ask("/floor.jpg"); assert c == 200 and k == "image/jpeg" and cv2.imdecode(np.frombuffer(b, np.uint8), 1).shape == im.shape; print("ok  the picture")
time.sleep(1.1); H.picture = lambda *a: np.full_like(im, 200); hub.step(time.time()); hub.activity(False); q = state(); assert q["tag"] is None and q["place"] and "does not see me" in q["note"]; print("ok  out of the picture: its last place stays, and it says so")

assert ask("/stop")[0] == 404 and not stops; c, _, b = ask("/stop", "POST"); assert c == 200 and json.loads(b) == {"ok": True, "note": "was not moving"} and len(stops) == 1
answer = (False, "it did not end"); c, _, b = ask("/stop", "POST"); assert c == 500 and json.loads(b)["note"] == "it did not end"
def stop(): raise OSError("no port")
body.stop = stop; c, _, b = ask("/stop", "POST"); assert c == 500 and "no port" in json.loads(b)["note"]; print("ok  stop: only by POST, and it says so when it failed")
assert ask("/llms.txt")[2].startswith(b"# Cyclops\n\n> ") and ask("/../cyclops_hub.py")[0] == ask("/nothing")[0] == ask("/", "POST")[0] == 404; print("ok  llms.txt, and nothing else is served")
assert W.start(hub, PORT) is None; print("ok  the port is taken: no page, and no crash\nALL OK")
if "--keep" in sys.argv:
    H.picture = real; body.stop = lambda: (True, "was not moving")
    for _ in range(120):
        try: hub.step(time.time())
        except Exception as e: hub.blind = "can't read the floor camera"; print(repr(e), flush=True)
        body.last["t"] = time.time(); hub.activity(False); time.sleep(5)
