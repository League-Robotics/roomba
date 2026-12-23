#!/usr/bin/env python3
"""Cyclops's own web page, http://cyclops.home: how it is, what its two cameras and the floor camera see, and a stop button.
Runs inside cyclops_hub.py, on its Pi. Whatever goes wrong here must not keep that program from stopping the robot.

    /              the page (cyclops.html)
    /state.json    what the page shows
    /floor.jpg     the floor camera's last picture, taken for finding the robot (every 20 s; 3 times a second when it moves)
    POST /stop     ends the driving program and stops the wheels, like the hub's command. Works without the hub
    /llms.txt      this, for language models
The robot's own cameras are served by another program, cyclops_eyes.py on port 8080; the page fetches them from there.
"""
import json, math, os, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import cv2

HERE, URL, PORT = os.path.dirname(os.path.abspath(__file__)), "http://cyclops.home", int(os.environ.get("CYCLOPS_WEB_PORT", 80))
LLMS = f"""# Cyclops

> A Roomba in the Robot Garage with a Raspberry Pi on it, a camera looking forward and one looking up. It knows where it is from the tags on the ceiling; a camera over the shop floor sees the tag on its back too. This page shows what it sees and how it is, and can stop it; nothing here drives it.

## Read it

- [State]({URL}/state.json): `doing` (idle, driving, charging, asleep, unknown), `note`, `battery`, `place` (metres north and west of the yellow dot on the shop floor, heading in degrees anticlockwise from north), and the floor camera's last picture: `picture` is when it was taken, `tag` the four corners of the robot's tag in it, or null when the robot is not in it. Times are Unix seconds; `now` is the robot's own clock
- [Picture]({URL}/floor.jpg): that picture, 1280 x 800
- [Front camera]({URL}:8080/front.jpg) and [up camera]({URL}:8080/up.jpg): the newest picture of each; `.mjpg` in place of `.jpg` is live video. Asking wakes a camera (a second or two); they rest 30 s after the last question
- [What they see]({URL}:8080/state.json): `cameras.up.tags` and `cameras.front.tags`, 25h9 tag number to its four corners in the picture; `pose`, where the robot is by them (x north and y west in the shop frame, m; `th` anticlockwise from north, rad), null when they can't tell. Add `?idle` to look without waking the cameras

## Stop it

- `POST {URL}/stop`: ends the driving program and stops the wheels. Answers `ok` and `note`. No name or login. Not a safety stop: it depends on Wi-Fi

## Optional

- [Cyclops on the Robot Hub](http://robots.home/robots/cyclops): the map, messages, and who is using it
- [Robot Hub](http://robots.home/llms.txt): how to talk to all the robots
"""

def state(hub):
    doing, shot, last, at = hub.said.get("activity", (0, None))[1] or {}, hub.eye.shot, hub.body.last, hub.at
    s = {"now": time.time(), "doing": hub.body.state, "moving": doing.get("moving"), "note": doing.get("note", ""), "hub": hub.c.is_connected(), "place": None, "picture": None, "tag": None,
         "battery": last and {k: last.get(k) for k in ("t", "percent", "volts", "ma", "dock")}}
    if at:
        t, x, y, h = at; dx, dy, turn = hub.eye.dot; x, y = x - dx, y - dy; c, n = math.cos(turn), math.sin(turn)
        s["place"] = {"t": t, "north_m": round(c * x + n * y, 3), "west_m": round(c * y - n * x, 3), "heading_deg": round(math.degrees(math.remainder(math.radians(h) - turn, 2 * math.pi)), 1)}
    if shot: t, im, tag = shot; s |= {"picture": t, "size": [im.shape[1], im.shape[0]], "tag": tag}
    return s

def start(hub, port=PORT):
    """The server, or None if the port can't be had: the robot then does without its page."""
    made = (None, b""); making = threading.Lock()
    def jpeg():
        nonlocal made
        with making:                                         # several people looking: one picture is made once
            shot = hub.eye.shot
            if shot and made[0] != shot[0]: made = (shot[0], cv2.imencode(".jpg", shot[1], [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes())
            return made[1] if shot else None
    class Web(BaseHTTPRequestHandler):
        timeout = 10                                         # s: nobody holds a thread for ever
        def log_message(self, *_a): pass
        def answer(self, code, body, kind="application/json"):
            b = body if isinstance(body, bytes) else body.encode() if isinstance(body, str) else json.dumps(body).encode()
            self.send_response(code); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(b))); self.send_header("Cache-Control", "no-store")
            self.send_header("Access-Control-Allow-Origin", "*"); self.end_headers(); self.wfile.write(b)
        def do_GET(self):
            p = self.path.split("?")[0]
            if p == "/":
                with open(os.path.join(HERE, "cyclops.html"), "rb") as f: return self.answer(200, f.read(), "text/html; charset=utf-8")
            if p == "/state.json": return self.answer(200, state(hub))
            if p == "/llms.txt": return self.answer(200, LLMS, "text/plain; charset=utf-8")
            if p == "/floor.jpg": b = jpeg(); return self.answer(200, b, "image/jpeg") if b else self.answer(503, {"error": "no picture from the floor camera yet"})
            self.answer(404, {"error": "not found", "docs": URL + "/llms.txt"})
        def do_POST(self):
            if self.path != "/stop": return self.answer(404, {"error": "not found", "docs": URL + "/llms.txt"})
            try: ok, note = hub.body.stop()
            except Exception as e: ok, note = False, f"could not reach the wheels: {e!r}"
            print("stop from the page,", self.client_address[0], ok, note, flush=True); self.answer(200 if ok else 500, {"ok": ok, "note": note})
    try: s = ThreadingHTTPServer(("", port), Web)
    except OSError as e: print("no web page:", repr(e), flush=True); return None
    s.daemon_threads = True; threading.Thread(target=s.serve_forever, daemon=True).start(); print("web page on port", s.server_address[1], flush=True); return s
