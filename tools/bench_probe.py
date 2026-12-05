#!/usr/bin/env python3
"""Probe what the light bumpers see along the bench's north face (x = -1.19).
Pass 1 heading east at x = -0.85 (gap ~17 cm, bench on the right); pass 2
heading west at x = -0.98 (gap ~4 cm, bench on the left). Logs signals 46-51."""
import json, math, sys, time
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from shop_loop import camera_fix, Odom, drive_to, fmt, wrap
from roomba_link import Robot

def turn_to(bot, od, th):
    while True:
        err = wrap(th - od.get()[2])
        if abs(err) < math.radians(3): break
        w = max(-1.0, min(1.0, 2.5 * err)); w = math.copysign(max(abs(w), 0.3), w)
        bot.drive(w * 117.5, -w * 117.5); time.sleep(0.05)
    bot.drive(0, 0); time.sleep(0.3)

fix = camera_fix(); x0, y0, th0, n = fix; print("start", fmt(fix[:3]), n)
bot = Robot(); time.sleep(0.5); od = Odom(bot, x0, y0, th0); rows = []; log = []
def pass_(x, y_from, y_to):
    drive_to(bot, od, x, y_from, log); turn_to(bot, od, math.atan2(y_to - y_from, 0))
    i0 = len(bot.log); drive_to(bot, od, x, y_to, log)
    for t, f in bot.log[i0:]:
        if 46 in f: rows.append({"pass": x, "t": t, **{str(k): f[k] for k in range(46, 52)}, "bump": f[7]})
    sig = {k: max(f.get(k, 0) for _, f in bot.log[i0:]) for k in range(46, 52)}
    med = {k: sorted(f.get(k, 0) for _, f in bot.log[i0:])[len(bot.log[i0:]) // 2] for k in range(46, 52)}
    print(f"pass at x={x}: max L FL CL CR FR R = {[sig[k] for k in range(46,52)]}  median {[med[k] for k in range(46,52)]}  at {fmt(od.get())}")
try:
    drive_to(bot, od, -0.85, 0.0, log)
    pass_(-0.85, 0.0, -1.2)
    pass_(-0.98, -1.2, 0.0)
finally:
    bot.close()
json.dump(rows, open("/private/tmp/claude-501/s/641099495884/scratchpad/bench_probe.json", "w"))
print("bumps:", [e for e in log if e.get("event") == "bump"])
