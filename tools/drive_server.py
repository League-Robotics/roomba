#!/usr/bin/env python3
"""Runs on the Pi. Reads wheel-speed commands on stdin and drives the Create 2.

Each line is "RIGHT LEFT" in mm/s (-500..500). "q" or end of input stops the
robot and returns it to Passive mode. If no command arrives for WATCHDOG
seconds the wheels are stopped, so a dropped connection cannot leave the robot
driving. The robot runs in Safe mode (stops for cliffs and wheel drops).

    ssh jtl@jarl.home python3 - < tools/drive_server.py    # or copy it over
"""
import os, select, struct, sys, time
import serial

WATCHDOG = 0.5
s = serial.Serial("/dev/serial0", 115200, timeout=0.2)

def drive(r, l):
    r = max(-500, min(500, int(r))); l = max(-500, min(500, int(l)))
    s.write(struct.pack(">Bhh", 145, r, l))

s.write(bytes([128])); time.sleep(0.1)       # Start
s.write(bytes([131])); time.sleep(0.2)       # Safe
print("ready", flush=True)
# Read the raw fd and split lines ourselves: select() on a buffered stdin
# misses lines that arrived in the same read as the previous one.
fd = sys.stdin.fileno(); buf = b""
last = time.time(); moving = False; done = False
try:
    while not done:
        ready, _, _ = select.select([fd], [], [], 0.1)
        if ready:
            chunk = os.read(fd, 4096)
            if not chunk:
                break
            buf += chunk
            *lines, buf = buf.split(b"\n")
            for line in lines:
                parts = line.decode().split()
                if parts == ["q"]:
                    done = True; break
                if len(parts) == 2:
                    drive(float(parts[0]), float(parts[1]))
                    moving = parts != ["0", "0"]; last = time.time()
        if moving and time.time() - last > WATCHDOG:
            drive(0, 0); moving = False
finally:
    drive(0, 0); time.sleep(0.05)
    s.write(bytes([128]))                    # back to Passive
