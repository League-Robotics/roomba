"""Mac-side links to a Roomba: its pose from AprilCam, and the drive server on
its Pi (tools/drive_server.py, installed as roomba-drive-server).

    from roomba_link import Pose, Robot
    pose = Pose("angst-4", 70)          # .x .y (cm) .th (rad) .t .fresh()
    bot = Robot("kjarr.home")            # .drive(r, l) .cmd("seek") .sensors .log
    ...
    bot.close(); pose.close()
"""
import json, os, subprocess, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
# The garage fleet key (busboom-home-network, `dotconfig key load ansible`).
DEFAULT_KEY = os.path.join(HERE, "../../../home-projects/busboom-home-network/config/files/ansible")


class Pose:
    """Latest pose of one tag from the AprilCam stream, plus a log of all of them."""
    def __init__(self, camera="angst-4", tag=70):
        self.x = self.y = self.th = None; self.t = 0.0; self.log = []
        env = dict(os.environ, PYTHONUNBUFFERED="1")
        self.p = subprocess.Popen(["aprilcam", "camera", "tags", camera, "--follow", "--json"],
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=env)
        threading.Thread(target=self._read, args=(tag,), daemon=True).start()

    def _read(self, tag):
        for line in self.p.stdout:
            if not line.startswith("{"): continue
            for t in json.loads(line)["tags"]:
                if t["tag"]["family"] == "apriltag" and t["tag"]["number"] == tag:
                    self.x, self.y, self.th = t["world"]["x"], t["world"]["y"], t["yaw_rad"]
                    self.t = time.time()
                    self.log.append((self.t, self.x, self.y, self.th))

    def fresh(self, age=0.6):
        return self.x is not None and time.time() - self.t < age

    def wait(self, timeout=10):
        t0 = time.time()
        while not self.fresh():
            if time.time() - t0 > timeout: raise RuntimeError("tag not seen")
            time.sleep(0.05)

    def close(self):
        self.p.terminate()


class Robot:
    """The drive server over ssh. .sensors is the latest frame, .log all of them
    as (mac time, frame dict with int packet ids)."""
    def __init__(self, host=os.environ.get("ROOMBA_HOST", "kjarr.home"), user="ansible", key=DEFAULT_KEY):
        cmd = ["ssh"] + (["-i", key] if key and os.path.exists(key) else []) + \
              [f"{user}@{host}", "sudo -n roomba-drive-server"]
        if host == "localhost": cmd = ["roomba-drive-server"]          # on the Pi itself (hub_robot.py)
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        if self.p.stdout.readline().strip() != "ready":
            raise RuntimeError("drive server on the Pi did not start")
        self.sensors = {}; self.log = []
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in self.p.stdout:
            if line.startswith("s "):
                _, pi_t, js = line.split(" ", 2)
                f = {int(k): v for k, v in json.loads(js).items()}
                f["t"] = float(pi_t)                  # the Pi's clock, shared with roomba-eyes
                self.sensors = f; self.log.append((time.time(), f))

    def cmd(self, c):
        self.p.stdin.write(c + "\n"); self.p.stdin.flush()

    def drive(self, r, l):
        self.cmd(f"{r:.0f} {l:.0f}")

    def motors(self, main=0, side=0, vacuum=0):
        """Cleaning-motor PWM, -127..127 (vacuum 0..127)."""
        self.cmd(f"m {main:.0f} {side:.0f} {vacuum:.0f}")

    def raw(self, *b):
        """Send Open Interface bytes as they are."""
        self.cmd("raw " + " ".join(str(int(x)) for x in b))

    def song(self, notes, slot=0):
        """Define and play a song: notes = [(midi note, 1/64 s), ...] (max 16)."""
        self.raw(140, slot, len(notes), *[v for n in notes for v in n]); self.raw(141, slot)

    def close(self):
        try:
            self.drive(0, 0); self.cmd("q"); self.p.stdin.close()
        except Exception:
            pass
        try: self.p.wait(timeout=5)
        except subprocess.TimeoutExpired: self.p.kill()
