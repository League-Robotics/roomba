#!/usr/bin/env python3
"""On the Pi: read each free GPIO with its pull up, then down (inputs only). Restores default pulls."""
import subprocess, time
def run(*a): return subprocess.run(["pinctrl", *a], check=True, capture_output=True, text=True).stdout
def level(g): return "hi" if "| hi" in run("get", str(g)) else "lo"
for g in [x for x in range(0, 28) if x not in (14, 15)]:
    run("set", str(g), "ip", "pu"); time.sleep(0.05); up = level(g)
    run("set", str(g), "ip", "pd"); time.sleep(0.05); dn = level(g)
    run("set", str(g), "ip", "pu" if g <= 8 else "pd")
    kind = {"hilo": "follows the pull (nothing driving it)", "hihi": "held high", "lolo": "held low", "lohi": "?"}[up + dn]
    print(f"GPIO{g}: pull-up {up}, pull-down {dn}: {kind}")
