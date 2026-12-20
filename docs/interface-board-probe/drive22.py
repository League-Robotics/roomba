#!/usr/bin/env python3
"""On the Pi: drive GPIO22, 23, 24 high as outputs for a moment each (1 s apart), reading the pin back
while it is driven, then return each to an input with pull-down."""
import subprocess, sys, time
def run(*a): return subprocess.run(["pinctrl", *a], check=True, capture_output=True, text=True).stdout.strip()
time.sleep(1.0)
for g in [int(x) for x in sys.argv[1:]] or [22, 23, 24]:
    try:
        t = time.time(); run("set", str(g), "op", "dh"); back = run("get", str(g))
    finally:
        run("set", str(g), "ip", "pd")
    print(f"GPIO{g}: driven high {1000 * (time.time() - t):.0f} ms, read back: {back.split('//')[0].strip()}", flush=True)
    time.sleep(1.0)
