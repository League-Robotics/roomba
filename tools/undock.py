#!/usr/bin/env python3
"""Back minotaur off its dock by itself: python3 tools/undock.py

On the dock the robot refuses Safe mode, so this uses Full mode for the few seconds it
takes to back out 45 cm, then goes to Safe. There is no bumper at the back.
"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from roomba_link import Robot

def undock(bot, secs=4.5, speed=-100):
    """True if it left the dock. The robot must be awake (on the dock it stays awake)."""
    bot.raw(132); time.sleep(0.4); t = time.time()                 # Full
    while time.time() - t < secs:
        f = bot.sensors
        if time.time() - bot.log[-1][0] > 0.8 or f.get(35) != 3 or f.get(7, 0) & 12: break
        bot.drive(speed, speed); time.sleep(0.05)
    bot.drive(0, 0); time.sleep(0.3); bot.raw(131); time.sleep(0.4)  # Safe
    return not bot.sensors.get(34)

if __name__ == "__main__":
    b = Robot(); time.sleep(1)
    if not b.sensors: b.close(); raise SystemExit("no answer: asleep?")
    if not b.sensors.get(34): b.close(); raise SystemExit("not on the dock")
    ok = undock(b); b.close(); print("off the dock" if ok else "STILL ON THE DOCK"); sys.exit(not ok)
