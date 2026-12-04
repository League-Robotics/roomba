#!/usr/bin/env python3
"""Runs on the Mac. Drives a Roomba through field waypoints using AprilCam.

Pose comes from the AprilCam tag stream (the tag's mount is registered, so it
is the robot's centre and heading, in field cm). Wheel speeds go to
tools/drive_server.py on the Pi over ssh.

    tools/goto.py 25,-15 25,15 -25,15 -25,-15
    tools/goto.py --tag 70 --camera angst-4 --host jarl.home 0,0

Options: --tag N, --camera NAME, --host HOST, --user U, --ssh-key FILE.
Default login: the `ansible` account with the fleet key (sudo for the serial port).
Ctrl-C stops the robot.
"""
import argparse, json, math, os, subprocess, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
# The garage fleet key (busboom-home-network, `dotconfig key load ansible`).
DEFAULT_KEY = os.path.join(HERE, "../../../home-projects/busboom-home-network/config/files/ansible")
WHEELBASE = 235.0       # mm, Create 2
V_MAX = 120.0           # mm/s forward
W_MAX = 1.2             # rad/s turning
ARRIVE_CM = 3.0
SPIN_FIRST = math.radians(25)   # turn in place until heading error is under this

def wrap(a): return (a + math.pi) % (2 * math.pi) - math.pi

class Pose:
    def __init__(self, camera, tag):
        self.x = self.y = self.th = None; self.t = 0.0
        cmd = ["aprilcam", "camera", "tags", camera, "--follow", "--json"]
        env = dict(os.environ, PYTHONUNBUFFERED="1")
        self.p = subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True, env=env)
        threading.Thread(target=self._read, args=(tag,), daemon=True).start()
    def _read(self, tag):
        for line in self.p.stdout:
            if not line.startswith("{"): continue
            for t in json.loads(line)["tags"]:
                if t["tag"]["family"] == "apriltag" and t["tag"]["number"] == tag:
                    self.x, self.y = t["world"]["x"], t["world"]["y"]
                    self.th = t["yaw_rad"]; self.t = time.time()
    def fresh(self): return self.x is not None and time.time() - self.t < 0.6

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("waypoints", nargs="+", help="x,y in field cm")
    ap.add_argument("--tag", type=int, default=70)
    ap.add_argument("--camera", default="angst-4")
    ap.add_argument("--host", default="jarl.home")
    ap.add_argument("--user", default="ansible")
    ap.add_argument("--ssh-key", default=DEFAULT_KEY if os.path.exists(DEFAULT_KEY) else None)
    ap.add_argument("--timeout", type=float, default=30.0, help="seconds per waypoint")
    a = ap.parse_args()
    wps = [tuple(map(float, w.split(","))) for w in a.waypoints]

    pose = Pose(a.camera, a.tag)
    ssh = ["ssh"] + (["-i", a.ssh_key] if a.ssh_key else []) + [f"{a.user}@{a.host}", "sudo -n roomba-drive-server"]
    pi = subprocess.Popen(ssh, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
    if pi.stdout.readline().strip() != "ready":
        raise SystemExit("drive server on the Pi did not start")
    def send(r, l):
        pi.stdin.write(f"{r:.0f} {l:.0f}\n"); pi.stdin.flush()

    t0 = time.time()
    while not pose.fresh():
        if time.time() - t0 > 5: send(0, 0); raise SystemExit(f"tag {a.tag} not seen on {a.camera}")
        time.sleep(0.05)
    print(f"start  x={pose.x:6.1f} y={pose.y:6.1f} hdg={math.degrees(pose.th):6.1f}")
    try:
        for wx, wy in wps:
            t_wp = time.time()
            while True:
                if not pose.fresh():
                    send(0, 0); time.sleep(0.05)
                    if time.time() - pose.t > 3: raise SystemExit("lost the tag; stopped")
                    continue
                dx, dy = wx - pose.x, wy - pose.y
                dist = math.hypot(dx, dy)
                if dist < ARRIVE_CM: break
                if time.time() - t_wp > a.timeout: print("  timeout"); break
                err = wrap(math.atan2(dy, dx) - pose.th)
                w = max(-W_MAX, min(W_MAX, 2.5 * err))
                v = 0.0 if abs(err) > SPIN_FIRST else min(V_MAX, 40 + 8 * dist) * math.cos(err)
                send(v + w * WHEELBASE / 2, v - w * WHEELBASE / 2)
                time.sleep(0.05)
            send(0, 0); time.sleep(0.4)
            print(f"at ({wx:5.1f},{wy:5.1f})  x={pose.x:6.1f} y={pose.y:6.1f} miss={math.hypot(wx-pose.x, wy-pose.y):4.1f} cm")
    finally:
        try: send(0, 0); pi.stdin.write("q\n"); pi.stdin.close()
        except Exception: pass
        try: pi.wait(timeout=5)
        except subprocess.TimeoutExpired: pi.kill()
        pose.p.terminate()

if __name__ == "__main__":
    main()
