#!/usr/bin/env python3
"""Demo: a tune, a star across the field, a spin, dock, undock, a tune.

    python3 tools/demo.py [--no-dock]

Holds the robot in Safe mode throughout, so it does not fall asleep.
Ctrl-C stops it.
"""
import argparse, math, time
from roomba_link import Pose, Robot
from goto import goto, turn_to

HELLO = [(72, 12), (76, 12), (79, 12), (84, 24)]          # C E G C
BYE = [(84, 12), (79, 12), (76, 12), (72, 24)]
STAR = [(35, 0), (-25, 20), (10, -22), (10, 22), (-25, -20), (35, 0)]

ap = argparse.ArgumentParser(); ap.add_argument("--no-dock", action="store_true")
a = ap.parse_args()
pose = Pose(); pose.wait(); bot = Robot(); time.sleep(0.3)
def say(m): print(f"{time.strftime('%H:%M:%S')}  {m}", flush=True)
try:
    bot.song(HELLO); say("hello"); time.sleep(1.2)
    say("star")
    for x, y in STAR:
        goto(bot, pose, x, y)
    say("spin")
    goto(bot, pose, 0, 0)
    t0 = time.time()
    while time.time() - t0 < 4.0:
        bot.drive(150, -150); time.sleep(0.05)
    bot.drive(0, 0); time.sleep(0.5)
    if not a.no_dock:
        say("seek dock"); goto(bot, pose, 0, 0); turn_to(bot, pose, math.pi)
        bot.cmd("seek"); t0 = time.time()
        while time.time() - t0 < 60 and not (bot.sensors.get(34, 0) & 2):
            time.sleep(0.1)
        say("docked" if bot.sensors.get(34, 0) & 2 else "did not dock")
        time.sleep(2.0)
        bot.cmd("safe"); time.sleep(0.2)
        t0 = time.time()
        while time.time() - t0 < 3.0:
            bot.drive(-100, -100); time.sleep(0.05)
        bot.drive(0, 0); say("off the dock")
    bot.song(BYE); time.sleep(1.2); say("done")
finally:
    bot.close(); pose.close()
