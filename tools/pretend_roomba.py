#!/usr/bin/env python3
"""A Create 2 that isn't there, on a serial port that isn't either, for tests: its mode, wheels, battery and dock, as far as this repository's programs ask.
    pretend_roomba.py LINK LOG      LINK leads to the port. Every change of the wheels goes into LOG: seconds, right and left in mm/s"""
import os, pty, select, struct, sys, threading, time, tty


class Roomba(threading.Thread):
    """Answers like a Create 2 off its dock. Wheels keep turning until told otherwise."""
    daemon = True; mode, v, enc, dock, awake = 0, (0, 0), [0.0, 0.0], 0, True
    def __init__(self, changed=lambda v: None): super().__init__(); self.fd, self.sl = pty.openpty(); tty.setraw(self.sl); self.port, self.changed = os.ttyname(self.sl), changed
    def run(self):
        m, b, t = self.fd, b"", time.time()
        while True:
            n = time.time(); self.enc = [e + v * (n - t) / 0.4446 for e, v in zip(self.enc, self.v)]; t = n; was = self.v
            if select.select([m], [], [], 0.005)[0]: b += os.read(m, 4096)
            while b:
                k = {140: 3 + 2 * b[2] if b[0] == 140 and len(b) > 2 else 3, 141: 2, 142: 2, 144: 4, 145: 5, 148: 2 + b[1] if b[0] == 148 and len(b) > 1 else 2, 150: 2, 138: 2}.get(b[0], 1)
                if len(b) < k: break
                q, b = b[:k], b[k:]
                if q[0] in (128, 173): self.mode = int(q[0] == 128); self.v = (0, 0)
                elif q[0] in (131, 132): self.mode = q[0] - 129
                elif q[0] == 145 and self.mode >= 2: self.v = struct.unpack(">hh", q[1:])
                elif q[0] == 142 and self.awake:
                    r = bytearray(80); r[0] = 3; r[17:26] = struct.pack(">HhbHH", 16000, -300, 25, 1348, 2696); r[39], r[40] = self.dock, self.mode
                    r[52:56] = struct.pack(">HH", int(self.enc[1]) & 65535, int(self.enc[0]) & 65535); os.write(m, bytes(r))
            if self.v != was: self.changed(self.v)


if __name__ == "__main__":
    link, log = sys.argv[1], open(sys.argv[2], "a", buffering=1); r = Roomba(lambda v: log.write(f"{time.time():.3f} {v[0]} {v[1]}\n"))
    if os.path.lexists(link): os.unlink(link)
    os.symlink(r.port, link); r.start(); print("up", flush=True); r.join()
