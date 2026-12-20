#!/usr/bin/env python3
"""Battery discharge monitor: OWON XDM1041 (pack volts) + ET5410 load (USB volts/amps).

Logs a CSV line every few seconds, announces on announcer.home as the pack
voltage crosses each threshold, and stops at the cutoff voltage.
"""
import argparse, json, sys, time, urllib.request
import serial

DMM = "/dev/serial/by-path/pci-0000:00:1a.7-usb-0:1.3:1.0-port0"
LOAD = "/dev/serial/by-path/pci-0000:00:1d.7-usb-0:1.3:1.0-port0"

p = argparse.ArgumentParser()
p.add_argument("--cutoff", type=float, default=12.0)
p.add_argument("--warn", type=float, default=12.5)
p.add_argument("--steps", default="16,15,14,13")
p.add_argument("--interval", type=float, default=5)
p.add_argument("--csv", default="battery_test.csv")
p.add_argument("--load-off-at-cutoff", action="store_true")
p.add_argument("--t0", type=float, default=0, help="epoch the load came on (resume)")
p.add_argument("--status-every", type=float, default=0)
p.add_argument("--dry", type=int, default=0, help="take N samples, no announcements")
a = p.parse_args()


def port(path):
    s = serial.Serial()
    s.port, s.baudrate, s.timeout, s.dtr, s.rts = path, 115200, 1.5, False, False
    s.open()
    time.sleep(0.3)
    s.reset_input_buffer()
    return s


def ask(s, q):
    s.reset_input_buffer()
    s.write((q + "\n").encode())
    return s.readline().decode(errors="replace").strip()


def num(txt):
    return float(txt.lstrip("R").strip())


def say(text, chime="notice", urgent=False):
    print("ANNOUNCE:", text, flush=True)
    if a.dry:
        return
    body = json.dumps({"from": "battery-test", "text": text, "chime": chime, "urgent": urgent}).encode()
    try:
        urllib.request.urlopen(urllib.request.Request(
            "http://announcer.home/api/announce", body, {"Content-Type": "application/json"}), timeout=10)
    except Exception as e:
        print("announce failed:", e, flush=True)


def hms(sec):
    sec = int(sec)
    h, m = sec // 3600, sec % 3600 // 60
    return (f"{h} hour{'s' if h != 1 else ''} " if h else "") + f"{m} minute{'s' if m != 1 else ''}"


dmm = load = None
load_bad = 0
load_told = False
steps = sorted((float(x) for x in a.steps.split(",")), reverse=True)
t0 = a.t0 or time.time()
log = open(a.csv, "a")
if not log.tell():
    log.write("iso_time,elapsed_s,pack_v,usb_v,usb_a\n")
next_status = a.status_every
below = {}          # threshold -> consecutive samples below
done = set()
load_seen = 0 if a.t0 else None
load_lost = None
n = 0
while True:
    try:
        if dmm is None:
            dmm = port(DMM)
        v = float(ask(dmm, "MEAS?"))
    except Exception as e:
        print("multimeter read error:", e, flush=True)
        try:
            dmm.close()
        except Exception:
            pass
        dmm = None
        time.sleep(a.interval)
        continue
    try:
        if load is None:
            load = port(LOAD)
        uv, ua = num(ask(load, "MEAS:VOLT?")), num(ask(load, "MEAS:CURR?"))
        if load_bad:
            print("load link back", flush=True)
        load_bad, load_told = 0, False
    except Exception as e:
        try:
            load.close()
        except Exception:
            pass
        load, uv, ua = None, float("nan"), float("nan")
        load_bad += 1
        if load_bad == 1:
            print("load link error:", e, flush=True)
        if load_bad >= 12 and not load_told and not a.dry:
            load_told = True
            say("Battery test: I lost the data link to the load tester. I can still see the pack voltage, "
                "but I can not switch the load off.", "alert")
    el = time.time() - t0
    log.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S')},{el:.0f},{v:.4f},{uv:.2f},{ua:.3f}\n")
    log.flush()
    n += 1
    if n % 12 == 1:
        print(f"{hms(el)}: pack {v:.2f} V, USB {uv:.2f} V {ua:.2f} A", flush=True)
    if a.dry:
        if n >= a.dry:
            break
        time.sleep(1)
        continue

    if ua >= 1.9:
        if load_seen is None:
            load_seen = el
            print(f"LOAD ON at {el:.0f}s, pack {v:.2f} V", flush=True)
        below["load"] = 0
    elif load_seen is not None and load_lost is None:
        below["load"] = below.get("load", 0) + 1
        if below["load"] >= 36:
            load_lost = el
            say(f"Battery test: the load current dropped to {ua:.1f} amps after {hms(el - load_seen)}. "
                f"Pack is at {v:.1f} volts.", "alert")
            print(f"RESULT: load lost after {el - load_seen:.0f}s under load, pack {v:.3f} V", flush=True)
            break

    if a.status_every and el >= next_status:
        next_status += a.status_every
        say(f"Battery test status: {hms(el)} in, pack at {v:.1f} volts, load drawing {ua:.1f} amps.", "ding")

    for th in steps + [a.warn, a.cutoff]:
        if th in done:
            continue
        below[th] = below.get(th, 0) + 1 if v < th else 0
        if below[th] < 3:
            continue
        done.add(th)
        if th == a.cutoff:
            ran = el - (load_seen or 0)
            off = False
            if a.load_off_at_cutoff:
                for _ in range(5):
                    try:
                        if load is None:
                            load = port(LOAD)
                        ask(load, "CH:SW OFF")
                        off = ask(load, "CH:SW?") == "OFF"
                    except Exception as e:
                        print("load off failed:", e, flush=True)
                        load = None
                    if off:
                        break
                    time.sleep(2)
                print("load off confirmed:", off, flush=True)
            say(f"Battery test: pack is critically low at {v:.1f} volts after {hms(ran)} at 2 amps. "
                + ("The main load is switched off. Unplug the mini load now." if off else "I could not switch the load off. Turn off the load now."),
                "alert", urgent=True)
            print(f"RESULT: cutoff {a.cutoff} V reached after {ran:.0f}s under load ({el:.0f}s total), pack {v:.3f} V",
                  flush=True)
            # keep watching: other loads may still be draining the pack
            last_v, last_t, calm = v, time.time(), 0
            while calm < 10:
                time.sleep(a.interval)
                try:
                    v = float(ask(dmm, "MEAS?"))
                except Exception:
                    continue
                log.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S')},{time.time() - t0:.0f},{v:.4f},nan,nan\n")
                log.flush()
                if v < 2.0:
                    print("pack disconnected; watch ended", flush=True)
                    sys.exit(0)
                if time.time() - last_t >= 60:
                    if v < last_v - 0.02 or v < a.cutoff:
                        calm = 0
                        say(f"Battery test: the pack is still draining. It is at {v:.1f} volts. "
                            "Unplug the mini load now.", "alert", urgent=True)
                    else:
                        calm += 1
                    last_v, last_t = v, time.time()
            print(f"pack steady at {v:.2f} V; watch ended", flush=True)
            sys.exit(0)
        elif th == a.warn:
            say(f"Battery test: pack is getting low, {v:.1f} volts, after {hms(el)}. Cutoff is {a.cutoff:g} volts.", "notice")
        else:
            say(f"Battery test: pack is below {th:g} volts after {hms(el)}.", "ding")
    time.sleep(a.interval)
