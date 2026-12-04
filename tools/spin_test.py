#!/usr/bin/env python3
"""Spin the robot in place and measure how far its reported centre wanders.

With the tag's mount registered correctly, the reported centre of a robot
turning in place stays still. Any leftover offset error e (robot frame) makes
it trace a circle: reported = centre + R(heading) * e. This fits e, so the
corrected mount is (registered x + e_x, registered y + e_y).

    tools/spin_test.py                 two turns counter-clockwise
    tools/spin_test.py --turns 2 --cw  clockwise
"""
import argparse, math, subprocess, sys, time
import numpy as np
from goto import Pose, DEFAULT_KEY

ap = argparse.ArgumentParser()
ap.add_argument("--turns", type=float, default=2.0)
ap.add_argument("--cw", action="store_true")
ap.add_argument("--speed", type=float, default=60.0, help="wheel speed, mm/s")
ap.add_argument("--tag", type=int, default=70)
ap.add_argument("--camera", default="angst-4")
ap.add_argument("--host", default="jarl.home")
a = ap.parse_args()

pose = Pose(a.camera, a.tag)
pi = subprocess.Popen(["ssh", "-i", DEFAULT_KEY, f"ansible@{a.host}", "sudo -n roomba-drive-server"],
                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
assert pi.stdout.readline().strip() == "ready", "drive server did not start"
def send(r, l): pi.stdin.write(f"{r:.0f} {l:.0f}\n"); pi.stdin.flush()

t0 = time.time()
while not pose.fresh():
    if time.time() - t0 > 10: sys.exit("tag not seen")
    time.sleep(0.05)
time.sleep(1.0)
log = []; last_t = 0; total = 0.0; prev = pose.th
sgn = -1 if a.cw else 1
try:
    t_start = time.time()
    while abs(total) < a.turns * 2 * math.pi:
        if time.time() - t_start > 120: print("timeout"); break
        send(sgn * a.speed, -sgn * a.speed)
        if pose.t != last_t:
            last_t = pose.t
            d = (pose.th - prev + math.pi) % (2 * math.pi) - math.pi
            total += d; prev = pose.th
            log.append((pose.t, pose.x, pose.y, pose.th))
        time.sleep(0.05)
finally:
    send(0, 0); pi.stdin.write("q\n"); pi.stdin.close()
    try: pi.wait(timeout=5)
    except subprocess.TimeoutExpired: pi.kill()
    pose.p.terminate()

a_ = np.array(log)
xy = a_[:, 1:3]; th = a_[:, 3]
c = xy.mean(0); dev = np.hypot(*(xy - c).T)
print(f"{len(a_)} poses over {math.degrees(total):.0f} deg in {a_[-1,0]-a_[0,0]:.1f} s")
print(f"reported centre: mean ({c[0]:.2f}, {c[1]:.2f}); wander max {dev.max():.2f} cm, rms {np.sqrt((dev**2).mean()):.2f} cm, "
      f"x range {np.ptp(xy[:,0]):.2f}, y range {np.ptp(xy[:,1]):.2f}")
A = []; b = []
for (x, y), t in zip(xy, th):
    co, si = math.cos(t), math.sin(t)
    A += [[1, 0, co, -si], [0, 1, si, co]]; b += [x, y]
sol, *_ = np.linalg.lstsq(np.array(A), np.array(b), rcond=None)
res = np.array(A) @ sol - np.array(b)
print(f"fit: centre ({sol[0]:.2f}, {sol[1]:.2f}), offset error e = ({sol[2]:+.2f}, {sol[3]:+.2f}) cm robot frame, "
      f"residual rms {np.sqrt((res**2).mean()):.2f} cm")
