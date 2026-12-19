import serial, time, subprocess, os
DMM = "/dev/serial/by-path/pci-0000:00:1a.7-usb-0:1.3:1.0-port0"
LOAD = "/dev/serial/by-path/pci-0000:00:1d.7-usb-0:1.3:1.0-port0"
def port(p):
    s = serial.Serial(); s.port, s.baudrate, s.timeout, s.dtr, s.rts = p, 115200, 1.5, False, False
    s.open(); time.sleep(0.3); s.reset_input_buffer(); return s
def ask(s, q):
    s.reset_input_buffer(); s.write((q + "\n").encode()); return s.readline().decode(errors="replace").strip()
num = lambda t: float(t.lstrip("R").strip())
dmm, load = port(DMM), port(LOAD)
os.makedirs("sweep", exist_ok=True)
out = open("sweep/sweep.csv", "w"); out.write("set_a,load_a,load_v,pack_v,photo\n")
steps = [i * 0.25 for i in range(0, 13)]
try:
    for i, a in enumerate(steps):
        if a == 0:
            print("off:", ask(load, "CH:SW OFF"))
        else:
            r = ask(load, f"CURR:CC {a:.2f}")
            back = ask(load, "CURR:CC?")
            if i == 1:
                print("set reply:", r, "readback:", back, "on:", ask(load, "CH:SW ON"))
            if abs(num(back) - a) > 0.01:
                print("setpoint not accepted:", r, back); break
        time.sleep(5)
        la, lv, pv = num(ask(load, "MEAS:CURR?")), num(ask(load, "MEAS:VOLT?")), float(ask(dmm, "MEAS?"))
        f = f"sweep/s{i:02d}_{a:.2f}A.jpg"
        subprocess.run(["v4l2-ctl", "-d", "/dev/video0", "--set-fmt-video=width=1920,height=1080,pixelformat=MJPG",
                        "--stream-mmap", "--stream-skip=45", "--stream-count=1", "--stream-to=" + f],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        la2, lv2 = num(ask(load, "MEAS:CURR?")), num(ask(load, "MEAS:VOLT?"))
        out.write(f"{a:.2f},{la2:.3f},{lv2:.2f},{pv:.3f},{f}\n"); out.flush()
        print(f"set {a:.2f} A: load {la:.3f}->{la2:.3f} A, {lv:.2f}->{lv2:.2f} V, pack {pv:.2f} V, photo {os.path.getsize(f)} B", flush=True)
        if a > 0 and la2 < 0.8 * a:
            print("current collapsed: hub shut down or limited; stopping sweep"); break
finally:
    print("off:", ask(load, "CH:SW OFF"), "restore:", ask(load, "CURR:CC 2.00"), ask(load, "CURR:CC?"), ask(load, "CH:SW?"))
