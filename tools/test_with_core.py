#!/usr/bin/env python3
"""Minotaur and Cyclops with Busbot Core on them: hub_robot.py and cyclops_hub.py beside core's own hub client, on a pretended Roomba, on the hub's own
code with a broker of its own. And the change from the old way to the new one and back. No robot.
    uv run -q --no-project python3 tools/test_with_core.py [minotaur] [cyclops]
Needs Docker (the robots run in a container: whoever drives is found by /proc), uv, x-drive beside this repository, and busbot-core (BUSBOT_CORE; see neighbours.py).
BB_ROBOT_JSON: a folder with <robot>.json as core makes it from the fleet's settings, to test those instead of the ones in here."""
import json, os, pathlib, shutil, signal, subprocess, sys, threading, time, traceback

HERE = pathlib.Path(__file__).resolve().parent; IMAGE = "ros:kilted-ros-base"                   # Ubuntu 24.04 with Python, which core's tests use too
MQTT, PORT = 18896, 18897

# ── in the container ──
RUN = {"minotaur": '''import sys; sys.path.insert(0, "/src/roomba/tools"); import hub_robot as H
H.HERE, H.EYES, H.HUB_MAP, H.ANNOUNCER = "/r/programs", "http://127.0.0.1:8080", "http://127.0.0.1:8080/nothing", "http://127.0.0.1:8080/announce"; H.POWER_OFF = ["touch", "/r/off"]; H.main()''',
       "cyclops": '''import sys, json; sys.path.insert(0, "/r/programs"); import cyclops_hub as H
def look(self):
    p = json.load(open("/r/place.json")); return self.place(p["corners"]) if p else None
H.Eye.look = look; H.REST = 0.5; H.main()'''}
DRIVE = '''import json, os, signal, sys, time; sys.path.insert(0, "/src/roomba/tools"); from roomba_link import Robot
def note(**k): open("/r/drives", "a").write(json.dumps(k) + "\\n")
what = os.path.basename(__file__); note(what=what, args=sys.argv[1:]); how = json.load(open("/r/how.json")); b = Robot(); end = time.time() + how.get(what, 1.0)
while time.time() < end and b.p.poll() is None: b.drive(60, 60); time.sleep(0.05)
if b.p.poll() is not None: sys.exit("STOPPED sensor stream stopped")
b.close()
if how.get("fails"): print("STOPPED bumped 6 times"); sys.exit(1)
if what in ("dock.py", "undock.py"): e = json.load(open("/r/eyes.json")); e["on_charger"] = what == "dock.py"; open("/r/eyes.new", "w").write(json.dumps(e).ljust(300)); os.replace("/r/eyes.new", "/r/eyes.json")
print({"dock.py": "DOCKED after 1 s", "undock.py": "undocked"}.get(what, "arrived"))'''


def inside(name, mqtt):
    """The robot: a pretended Create 2, core's hub client, the robot's own program, and what that asks. As systemd would, everything that ends is started again."""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    sys.path[:0] = ["/core/robot", "/lib"]; R = pathlib.Path("/r"); subprocess.run(["install", "-m", "755", "/src/roomba/tools/drive_server.py", "/usr/local/bin/roomba-drive-server"], check=True)
    port = "/dev/serial0" if name == "minotaur" else "/dev/ttyS0"; subprocess.Popen([sys.executable, "/src/roomba/tools/pretend_roomba.py", port, "/r/wheels"])
    class Eyes(BaseHTTPRequestHandler):
        """roomba-eyes and the announcer."""
        def log_message(self, *_a): pass
        def out(self, d): b = json.dumps(d).encode(); self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
        def do_GET(self):
            if self.path.startswith("/walls"): return self.out([])
            if not self.path.startswith("/state"): return self.send_error(404)
            e = json.loads((R / "eyes.json").read_text()); now = time.time(); p = e["at"] and {"t": now, "x": e["at"][0], "y": e["at"][1], "th": e["at"][2], "tags": [24], "fit_m": 0.01}
            self.out({"now": now, "pose": p, "last_pose": p, "husky": {"ok": True}, "robot": {"state": e.get("state", "awake"), "moving": False, "moving_t": now, "battery": {"percent": e["percent"], "on_charger": e["on_charger"]}}})
        def do_POST(self): d = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); open(R / "announced", "a").write(json.dumps(d) + "\n"); self.out({"id": "a1"})
        def do_DELETE(self): self.out({})
    if name == "minotaur": threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", 8080), Eyes).serve_forever, daemon=True).start()
    env = os.environ | {"PYTHONPATH": "/core/robot:/lib", "PYTHONDONTWRITEBYTECODE": "1", "BB_ETC": "/r/etc", "BB_VAR": "/r/var", "BB_CORE": "/core/robot", "STATE_DIRECTORY": "/r/var", "MQTT_HOST": "host.docker.internal", "MQTT_PORT": mqtt, "MQTT_MINOTAUR_PASSWORD": "none"}
    def keep(what, cmd, when=lambda: True):
        while True:
            while not when(): time.sleep(0.1)
            p = subprocess.Popen(cmd, env=env, stdout=open(R / f"{what}.log", "a"), stderr=subprocess.STDOUT, start_new_session=True)
            while p.poll() is None and when(): time.sleep(0.1)
            if p.poll() is None: p.terminate()
            code = p.wait()
            try: os.killpg(p.pid, signal.SIGTERM)                        # systemd ends what it had started, too
            except ProcessLookupError: pass
            open(R / "ends", "a").write(f"{what} {code}\n"); time.sleep(0.5)
    core = lambda: (R / "etc/robot.json").exists()                       # core's release.py starts and ends it with the settings
    threading.Thread(target=keep, args=("hub_client", [sys.executable, "-u", "-m", "bb.hub_client"], core), daemon=True).start(); keep("program", [sys.executable, "-u", "-c", RUN[name]])


# ── here ──
def main(want):
    sys.path.insert(0, str(HERE)); import neighbours; core = pathlib.Path(neighbours.CORE).resolve(); sys.path.insert(0, str(core / "robot/tests")); from hub_here import Hub, until
    lib = pathlib.Path(os.environ.get("TMPDIR", "/tmp")) / "roomba-with-core-lib"
    if not (lib / "done").exists():
        subprocess.run(["uv", "pip", "install", "-q", "--target", str(lib), "--python-version", "3.12", "--python-platform", f"{os.uname().machine.replace('arm64', 'aarch64')}-manylinux_2_28", "--only-binary", ":all:", "paho-mqtt==2.1.0", "pyserial", "numpy", "opencv-python-headless==5.1.0.*", "grpcio"], check=True); (lib / "done").touch()
    serial = lambda port, **k: {"how": "serial", "serial": port, "lock": "/run/lock/roomba-serial.lock", "stop_bytes": "91 00 00 00 00 80", **k}
    ROBOTS = {"minotaur": {"accepts": ["stop", "goto", "dock", "shutdown"], "battery": {"unit": "%", "low": 35}, "drive": {"link": "local", "today": serial("/dev/serial0", programs=["roomba-drive-server"], moves="http://127.0.0.1:8094/move")}},
              "cyclops": {"accepts": ["stop"], "battery": {"unit": "%", "low": 25}, "drive": {"link": "local", "today": serial("/dev/ttyS0", programs=["blind_legs.py"])}}}

    class Robot:
        def __init__(self, hub, n):
            self.hub, self.n, self.d, self.box = hub, n, hub.folder / n, f"{hub.name}-{n}"
            for f in ("etc", "var", "programs"): (self.d / f).mkdir(parents=True)
            j = {"name": n, "about": "a test", "address": "127.0.0.1", "computer": "pi", "computers": {"pi": {"address": "127.0.0.1", "jobs": ["base", "front"]}}, **ROBOTS[n]}
            if made := os.environ.get("BB_ROBOT_JSON"): j = json.loads((pathlib.Path(made) / f"{n}.json").read_text()); j["without"] = [w for w in j.get("without") or [] if w != "hub-client"]; print("    ", n, "as in", made, flush=True)
            self.json = j | {"mqtt": {"host": "host.docker.internal", "port": hub.mqtt}}
            for f in ("ceiling_drive.py", "dock.py", "undock.py"): (self.d / "programs" / f).write_text(DRIVE)
            if n == "cyclops":
                for f in ("cyclops_hub.py", "cyclops_web.py", "cyclops.html", "bb_core.py", "blind_legs.py", pathlib.Path(neighbours.TOOLS) / "table.py", neighbours.WELDING_TABLE): shutil.copy(HERE / f, self.d / "programs")
            else: self.eyes(at=[-0.6, 0.1, 0.0], percent=80, on_charger=False); self.write("how.json", {})
        def begin(self):
            hub = self.hub; hub.docker("run", "-d", "--name", self.box, "--add-host", "host.docker.internal:host-gateway", "-v", f"{self.d}:/r", "-v", f"{HERE.parents[1]}:/src:ro", "-v", f"{core}:/core:ro", "-v", f"{lib}:/lib312:ro", IMAGE,
                       "bash", "-c", f"cp -rs /lib312/. /usr/local/lib/python3.12/dist-packages/; exec python3 -B /src/roomba/tools/test_with_core.py inside {self.n} {hub.mqtt}")
        def end(self): subprocess.run(["docker", "rm", "-f", self.box], capture_output=True)
        def write(self, f, d): (self.d / "new").write_text(json.dumps(d).ljust(300)); os.replace(self.d / "new", self.d / f)
        # always as long: a container on a Mac may see a new file's words with the old one's length
        def eyes(self, **k): f = self.d / "eyes.json"; self.write("eyes.json", (json.loads(f.read_text()) if f.exists() else {}) | k)
        def lines(self, f): p = self.d / f; return p.read_text().splitlines() if p.exists() else []
        def drives(self): return [json.loads(l)["what"] for l in self.lines("drives")]
        def wheels(self): w = self.lines("wheels"); return tuple(map(int, w[-1].split()[1:])) if w else (0, 0)
        def seen(self): return self.hub.robot(self.n)
        def doing(self, what, s=8): return until(lambda: (a := self.seen()["activity"])["doing"] == what and a, f"{self.n} is {what}, not {self.seen().get('activity')}", s)
        def send(self, do, who="ann", **k): return self.hub.send(self.n, do, who, **k)
        def answer(self, i, want, s=10): return self.hub.answer(self.n, i, want, s)
        def ask(self, path, body=None):
            """To the hub client, from the robot itself."""
            return json.loads(hub_exec(self.box, "import sys; sys.path.insert(0, '/core/robot'); from bb import web; import json; print(json.dumps(web.ask('http://127.0.0.1:8095" + path + "', " + repr(body) + ")))"))
        def way(self, new):
            """An update brings core, or takes it away."""
            f = self.d / "etc/robot.json"; was = f.exists(); n = self.lines("ends").count("program 0"); self.write("etc/robot.json", self.json) if new else f.unlink(missing_ok=True)
            if was != new: until(lambda: self.lines("ends").count("program 0") > n, f"{self.n}'s program starts again by itself", 15)
            t = time.time(); until(lambda: self.seen()["pose"]["t"] > t, f"{self.n}'s program says where it is", 15)
            until(lambda: self.seen()["status"]["online"] and bool(self.seen()["info"].get("release")) == new, f"{self.n} on the hub, {'with' if new else 'without'} core", 30)

    def hub_exec(box, py): return subprocess.run(["docker", "exec", box, "python3", "-c", py], check=True, capture_output=True, text=True).stdout
    say = lambda *a: print("ok ", *a, flush=True)
    def other(hub, topic, **body): hub.docker("exec", hub.name, "mosquitto_pub", "-h", "127.0.0.1", "-u", topic.split("/")[0], "-t", "garage/robots/" + topic, "-q", "1", "-r", "-m", json.dumps({"t": time.time(), **body}))

    def minotaur(r):
        hub = r.hub; r.way(False); r.doing("idle"); assert "goto" in r.seen()["info"]["accepts"] and r.seen()["activity"]["battery_percent"] == 80; i = r.send("goto", x=0.5, y=0.1); r.answer(i, "accepted"); r.answer(i, "done"); n = len(r.lines("ends"))
        assert r.wheels() == (0, 0) and not r.lines("announced"); say("minotaur: the old way, as ever")
        r.way(True); v = r.seen(); assert sorted(v["info"]["accepts"]) == ["dock", "goto", "shutdown", "stop"] and len(r.lines("ends")) == n + 1; a = r.doing("idle"); assert until(lambda: r.seen()["activity"].get("battery_percent") == 80, "its battery"); until(lambda: abs(r.seen()["pose"]["x"] + 0.6) < 0.01 and r.seen()["pose"]["from"] == ["25h9-24"], "its place")
        say("minotaur: core comes: its program starts again by itself, and the hub knows its place, battery and doing through the hub client")
        r.write("how.json", {"ceiling_drive.py": 2.0}); i = r.send("goto", x=0.5, y=0.1); assert "leg" in r.answer(i, "accepted"); r.doing("driving"); assert "arrived" in r.answer(i, "done") and [s for s, _ in hub.answers(r.n, i)] == ["accepted", "done"] and r.wheels() == (0, 0); r.doing("idle"); say("minotaur: goto: a way, driving, there")
        other(hub, "golem/info", radius_m=0.24); other(hub, "golem/pose", x=0.5, y=0.1); time.sleep(1.5); assert "golem is there" in r.answer(r.send("goto", x=0.5, y=0.1), "refused"); assert "outside the shop" in r.answer(r.send("goto", x=5, y=0), "refused"); other(hub, "golem/pose", x=1.9, y=1.6); time.sleep(1.5); say("minotaur: knows where the others are, and which places it may not go to")
        r.write("how.json", {"ceiling_drive.py": 20.0}); i = r.send("goto", x=0.5, y=0.1); r.answer(i, "accepted"); until(lambda: r.wheels()[0] == 60, "the wheels turn"); assert "busy with goto" in r.answer(r.send("dock"), "refused"); assert r.wheels()[0] == 60
        t0 = time.time(); k = r.send("stop", "ben"); r.answer(k, "done"); took = time.time() - t0; assert r.wheels() == (0, 0) and took < 3 and "by ben" in r.answer(i, "failed"), (took, r.wheels()); time.sleep(3); assert r.wheels() == (0, 0) and not r.lines("announced") and len(hub.answers(r.n, i)) == 2; r.doing("idle"); say(f"minotaur: stop, in {took:.1f} s: wheels still, the drive is over, and nobody in the shop is called for that")
        i = r.send("goto", x=0.5, y=0.1); r.answer(i, "accepted"); until(lambda: r.wheels()[0] == 60, "the wheels turn"); assert r.ask("/stop", {"by": "a page"}) == {"ok": True, "note": "ended roomba-drive-server"} and r.wheels() == (0, 0); r.answer(i, "failed"); time.sleep(2); assert not r.lines("announced"); say("minotaur: the same stop from a program on the robot")
        r.write("how.json", {"ceiling_drive.py": 0.5, "fails": 1}); i = r.send("goto", x=0.5, y=0.1); assert "bumped" in r.answer(i, "failed"); until(lambda: any("could not go where it was sent: bumped" in l for l in r.lines("announced")), "it calls for help"); r.write("how.json", {})
        r.eyes(at=None); i = r.send("goto", x=0.5, y=0.1); time.sleep(12); assert not hub.answers(r.n, i); assert "no ceiling tag" in r.answer(i, "refused", 25); until(lambda: any("no ceiling tag" in l for l in r.lines("announced")), "and again"); say("minotaur: calls for help in the shop when a drive fails or it can't see; core waits while it looks")
        i = r.send("goto", x=0.5, y=0.1); time.sleep(1); k = r.send("stop"); r.answer(k, "done", 3); r.answer(i, "failed", 3); r.eyes(at=[-0.6, 0.1, 0.0]); time.sleep(1.5); assert r.wheels() == (0, 0); say("minotaur: a stop while it is still looking")
        n = len(r.lines("drives")); r.eyes(percent=30); time.sleep(3); assert len(r.lines("drives")) == n and "needs to charge" in r.doing("idle")["note"]; assert "charging comes first" in r.answer(r.send("goto", x=0.5, y=0.1), "refused"); say("minotaur: low, but told to stand still a moment ago: it waits. No goto then")
        i = r.send("goto", x=0.5, y=0.1, override=True); r.answer(i, "accepted"); r.answer(i, "done"); i = r.send("dock"); r.answer(i, "accepted"); assert "DOCKED" in r.answer(i, "done", 15) and r.drives()[-1] == "dock.py"; a = r.doing("charging"); assert "charging first" in a["note"]; say("minotaur: a goto all the same when that is asked for; dock, and it charges")
        i = r.send("dock"); assert "already" in r.answer(i, "done"); r.eyes(percent=70); time.sleep(1); i = r.send("goto", x=0.5, y=0.1); assert "leaving the dock" in r.answer(i, "accepted"); r.answer(i, "done", 15); assert r.drives()[-2:] == ["undock.py", "ceiling_drive.py"]; say("minotaur: already on the dock; backs off it for a goto")
        m = len(hub.replies(r.n)); subprocess.run(["docker", "exec", r.box, "pkill", "-f", "hub_robot"], check=True); time.sleep(4); r.write("how.json", {"ceiling_drive.py": 1.5, "dock.py": 1.5}); n = len(r.lines("drives")); r.eyes(percent=30); r.doing("docking", 12); a = r.doing("charging", 15); assert r.drives()[n:][-1] == "dock.py" and len(hub.replies(r.n)) == m; say("minotaur: goes to its dock by itself when its battery is low, and answers nobody for that")
        r.eyes(percent=70, on_charger=False); r.write("how.json", {"ceiling_drive.py": 20.0}); time.sleep(1); i = r.send("goto", x=0.5, y=0.1); r.answer(i, "accepted"); until(lambda: r.wheels()[0] == 60, "the wheels turn"); subprocess.run(["docker", "exec", r.box, "pkill", "-9", "-f", "hub_robot"], check=True); until(lambda: r.wheels() == (0, 0), "its program dies: wheels off", 3); assert "started again" in r.answer(i, "failed", 15); say("minotaur: its program dies in a drive: the wheels stop, and the hub hears that the move is over")
        r.way(False); r.write("how.json", {}); i = r.send("goto", x=0.5, y=0.1); r.answer(i, "accepted"); r.answer(i, "done"); r.answer(r.send("stop"), "done"); say("minotaur: core goes: the old way again, by itself")

    def cyclops(r):
        hub = r.hub; P = lambda dx=0: {"corners": [[x + dx, y] for x, y in ((700.3, 329.6), (700.6, 347.1), (682.8, 346.9), (683.25, 329.4))]}; r.write("place.json", P())
        r.way(False); r.doing("idle", 15); old = until(lambda: r.seen().get("pose"), "its place"); assert r.seen()["activity"]["battery_percent"] == 50; say("cyclops: the old way, as ever")
        r.way(True); v = r.seen(); assert v["info"]["accepts"] == ["stop"]; r.doing("idle"); until(lambda: r.seen()["activity"].get("battery_percent") == 50, "its battery"); r.write("place.json", P(60)); new = until(lambda: abs((p := r.seen()["pose"])["y"] - old["y"]) + abs(p["x"] - old["x"]) > 0.05 and p, "its new place"); assert new["from"] == ["camera"]; say("cyclops: core comes: place, battery and doing go through the hub client")
        page = lambda: json.loads(hub_exec(r.box, "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1/state.json').read().decode())")); until(lambda: page()["doing"] == "idle", "it knows that the Roomba is awake", 20); q = page(); assert q["hub"] is True and q["doing"] == "idle" and q["battery"]["percent"] == 50 and q["place"]; say("cyclops: its page is as before")
        r.write("place.json", None); until(lambda: "does not see me" in r.seen()["activity"]["note"], "it isn't seen"); r.write("place.json", P())
        legs = lambda: subprocess.Popen(["docker", "exec", "-i", r.box, "bash", "-c", "exec 3> >(exec python3 -u /r/programs/blind_legs.py /dev/ttyS0 >> /r/legs.log); sleep 0.6; echo $! > /r/legs.pid; (echo h; echo go 300; while sleep 0.15; do echo h; done) >&3"])
        for k, what in enumerate(("the hub", "its page", "a program on the robot")):
            p = legs(); until(lambda: r.wheels()[0] > 50, "it is driven", 8); r.doing("driving"); t0 = time.time()
            if k == 0: r.answer(r.send("stop"), "done")
            elif k == 1: assert json.loads(hub_exec(r.box, "import urllib.request; print(urllib.request.urlopen(urllib.request.Request('http://127.0.0.1/stop', method='POST')).read().decode())"))["ok"]
            else: assert r.ask("/stop", {"by": "a test"})["ok"]
            took = time.time() - t0; assert r.wheels() == (0, 0) and took < 3, (what, took, r.wheels()); p.wait(5); r.doing("idle"); say(f"cyclops: stop from {what} ends the drive, in {took:.1f} s")
        legs(); until(lambda: r.wheels()[0] > 50, "it is driven", 8); subprocess.run(["docker", "exec", r.box, "pkill", "-9", "-f", "blind_legs"], check=True); until(lambda: r.wheels() == (0, 0), "the driving program dies: wheels off", 3); say("cyclops: the driving program dies in a move: wheels off")
        assert "does not take" in r.answer(r.send("goto", x=0, y=0), "refused"); r.write("place.json", P(30)); r.way(False); r.answer(r.send("stop"), "done"); say("cyclops: core goes: the old way again, by itself")

    bad = []
    def one(k, n):
        """Each with a hub of its own: they would be in each other's way."""
        try:
            with Hub(f"bb-p4-roomba-{n}", MQTT + 2 * k, PORT + 2 * k) as hub:
                r = Robot(hub, n)
                try: r.begin(); until(lambda: (r.d / "program.log").exists(), "the robot is up", 30); {"minotaur": minotaur, "cyclops": cyclops}[n](r)
                finally: r.end()
        except BaseException: bad.append(f"{n}: {traceback.format_exc()[-1500:]}")
    ts = [threading.Thread(target=one, args=x) for x in enumerate(want)]; [t.start() for t in ts]; [t.join() for t in ts]
    if bad: raise SystemExit("\n".join(bad))
    print("ALL OK")


if __name__ == "__main__": inside(*sys.argv[2:]) if sys.argv[1:2] == ["inside"] else main(sys.argv[1:] or ["minotaur", "cyclops"])
