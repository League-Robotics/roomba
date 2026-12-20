#!/usr/bin/env python3
"""On the Pi: flip each free GPIO's internal pull N times (N = its place in the list), inputs only,
so an analyzer on the interface board's headers can tell which header pin is which GPIO.
GPIO14/15 (the robot's serial port) are left alone. Pulls are put back to the Pi's defaults."""
import subprocess, time
GPIOS = [g for g in range(0, 28) if g not in (14, 15)]
def pull(g, p): subprocess.run(["pinctrl", "set", str(g), "ip", p], check=True)
time.sleep(1.0)
for n, g in enumerate(GPIOS, 1):
    rest, other = ("pu", "pd") if g <= 8 else ("pd", "pu")
    for _ in range(n):
        pull(g, other); time.sleep(0.008); pull(g, rest); time.sleep(0.008)
    print(g, n, flush=True); time.sleep(0.25)
