#!/usr/bin/env python3
"""roomba-hub: minotaur on the Robot Hub (http://robots.home/llms.txt). Runs on the Pi as a service
(ansible/playbooks/site.yml): says where the robot is and what it does, and carries out four commands.

    stop                                     stops whatever it is doing
    goto  x, y [, heading_deg] [, frame]     plans a way round the mapped obstacles and drives it
    dock                                     goes to the front of the dock and docks
    shutdown                                 stops, then turns this Pi off. Only a person can start it again: a halted Pi 3 needs its power
                                             taken away and given back

Whoever has claimed the robot on the hub (garage/map/claims/minotaur) is the only one whose goto, dock and shutdown it takes;
stop is always obeyed. Each command is answered on garage/robots/minotaur/reply: accepted, then done or failed; or refused.
Charging comes first: with the battery at HUNGRY % it goes to its dock by itself as soon as it is idle, whoever
has claimed it, and refuses goto until it is back to FED %.
Driving is done by ceiling_drive.py, dock.py and undock.py as child programs. Ending one closes the drive
server's input, which stops the wheels, so neither this program nor the broker is needed for the robot to stop.
In a bind that only a person can get it out of (it can't see the ceiling, it is asleep, a drive failed, it can't
get to its dock to charge) it says so in the shop through the announcer (http://announcer.home/llms.txt).

With Busbot Core on the robot (bb_core.py) its hub client has the broker: it takes the commands, checks who may give them and until
when, stops the wheels, and turns the Pi off. This program then gets goto and dock from it (take), tells it where the robot is, what
it does and how its battery is, and hears from it where the others are. Everything else is the same.
"""
import heapq, json, math, os, queue, re, signal, subprocess, sys, threading, time, urllib.request
import bb_core, ceiling_drive as drive, dock

HERE, NAME = os.path.dirname(os.path.abspath(__file__)), "minotaur"
EYES, HUB_MAP = "http://localhost:8080", "http://robots.home/api/map"
ANNOUNCER = "http://announcer.home/api/announce"
LENS_OUT = 120                                 # s without an answer from the HuskyLens before it says so in the shop
INFO = {"type": "Roomba, ceiling camera", "ip": "192.168.4.108", "web": "http://minotaur.home:8080", "radius_m": 0.17,
        "wears": ["36h11-3", "36h11-70"], "accepts": ["stop", "goto", "dock", "shutdown"], "cameras": {"ceiling (wakes it)": "http://minotaur.home:8080/frame.jpg"}}
SIGMA = 0.15                                   # m: single tags still differ from the hub's by up to 20 cm
INSIDE = (-3.55, 2.15, -2.95, 2.70)            # x, y limits for the robot's centre: not out of either door (a step at the south one)
STEP, CLEAR, ROOMY = 0.05, 0.13, 0.30          # grid, least clearance, clearance beyond which more is no better (m)
DOCK_FRONT = 0.71                              # m in front of the docked robot: where dock.py starts from
HUNGRY, FED = 35, 60                           # %: at HUNGRY it goes to charge by itself, and takes no goto until it is back to FED
POWER_OFF = ["systemctl", "poweroff"]         # this service runs as root
APART = 0.35                                   # m kept between this robot's edge and another's, if that one moves about
PARKED, STILL = 0.12, 60                       # m kept from one that has not moved for STILL s, so as to get round it: the aisle past the saw is 1.4 m wide
THINK_S, TOLD_S = 40, 1.5                      # s: the longest it thinks about a move before it answers core; how long after a driving program ended it waits to hear that this was a stop
BESIDE, NEXT_TO = 0.08, 0.9                    # m kept from one parked within NEXT_TO m of the dock (Golem's place, 2026-12-22)

class Refused(Exception): pass
class Bind(Refused): pass                      # refused for something a person in the shop must put right

def blocked_by(p, others):
    """Name of the robot this place is too near to, if any. others: {name: (x, y, radius, m to keep from it)}"""
    return next((n for n, (x, y, r, keep) in others.items() if math.hypot(p[0] - x, p[1] - y) < r + drive.RADIUS + keep), None)

def free(p, boxes, others):
    """Clearance at p in m; CLEAR or more where the robot may be. As near to another robot as is allowed counts as CLEAR."""
    if not (INSIDE[0] <= p[0] <= INSIDE[1] and INSIDE[2] <= p[1] <= INSIDE[3]): return -1.0
    return min([drive.clearance(p, boxes)[0]] + [math.hypot(p[0] - x, p[1] - y) - r - drive.RADIUS - keep + CLEAR for x, y, r, keep in others.values()])

def line_ok(a, b, boxes, others):
    n = max(1, int(math.dist(a, b) / 0.03))
    return all(free((a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n), boxes, others) >= CLEAR for i in range(n + 1))

def plan(start, goal, boxes, others):
    """Waypoints from start to goal (A* on a grid, then straightened), or Refused."""
    if not (INSIDE[0] <= goal[0] <= INSIDE[1] and INSIDE[2] <= goal[1] <= INSIDE[3]): raise Refused("outside the shop floor I may use")
    if n := blocked_by(goal, others): raise Refused(f"{n} is there")
    c, what = drive.clearance(goal, boxes)
    if c < CLEAR: raise Refused(f"too close to {what}" if c > 0 else f"{what} is there")
    if line_ok(start, goal, boxes, others): return [goal]
    memo = {}
    def cost(k):
        if k not in memo: memo[k] = free((k[0] * STEP, k[1] * STEP), boxes, others)
        return memo[k]
    cell = lambda p: (round(p[0] / STEP), round(p[1] / STEP)); s, g = cell(start), cell(goal)
    best, came, heap = {s: 0.0}, {}, [(0.0, s)]
    while heap:
        _, k = heapq.heappop(heap)
        if k == g: break
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            q = (k[0] + dx, k[1] + dy); c = cost(q)
            # From a tight place, each step must gain clearance until it is clear.
            if c < CLEAR and not (c > 0 and c > cost(k) + 0.002) and q != g: continue
            d = best[k] + math.hypot(dx, dy) * (1 + 3 * max(0.0, ROOMY - c))
            if d < best.get(q, 1e9): best[q] = d; came[q] = k; heapq.heappush(heap, (d + math.dist(q, g), q))
    else: raise Refused("no way there that keeps clear of the mapped obstacles" + (" and " + ", ".join(others) if others else ""))
    cells = [g]
    while cells[-1] != s: cells.append(came[cells[-1]])
    pts = [start] + [(k[0] * STEP, k[1] * STEP) for k in cells[-2:0:-1]] + [goal]; out, i = [], 0
    while i < len(pts) - 1:
        j = next((j for j in range(len(pts) - 1, i + 1, -1) if line_ok(pts[i], pts[j], boxes, others)), i + 1)
        out.append(pts[j]); i = j
    return out

class Robot:
    def __init__(self, client, core=None):
        self.core, self.asking = core, {}      # asking: {id: where the first answer to a move from core goes}
        self.c, self.lock, self.job, self.proc, self.why = client, threading.Lock(), None, None, None
        self.boxes = []; self.map = drive.MODEL; self.fresh_map(); self.others, self.handled = {}, {}
        self.claim = {}; self.frames = {"shop": (0.0, 0.0, 0.0)}; self.state = {}; self.pose_t = self.walls_t = 0.0; self.said = {}
        self.hungry = False; self.feed_after = 0.0; self.note = ""; self.asked = {}; self.lens_out = None; self.leaving = False; self.taken = None

    def fresh_map(self):
        """The hub's map of the benches, kept for the driving programs too. Without the hub: the last one it gave, else the installed one."""
        keep = os.path.join(os.environ.get("STATE_DIRECTORY", "/tmp"), "hub_map.json")
        try:
            boxes = [{"name": b["name"], "corners": b["corners"]} for b in json.load(urllib.request.urlopen(HUB_MAP, timeout=4))["boxes"]]
            if len(boxes) < 20 or any(len(b["corners"]) < 3 for b in boxes): raise ValueError("too little in it")
            with open(keep + ".new", "w") as f: json.dump({"boxes": boxes}, f)
            os.replace(keep + ".new", keep)
        except Exception as e: print("no new map from the hub:", repr(e), flush=True)
        for m in (keep, drive.MODEL):
            try: self.boxes = json.load(open(m))["boxes"]; self.map = m; return
            except (OSError, ValueError, KeyError): pass
        raise SystemExit("no shop map")

    # ── speaking ──
    def say(self, kind, body, retain=True, qos=1):
        if self.core:
            if kind in ("pose", "activity", "tags"): self.core.say(**{kind: body})
        elif self.c.is_connected(): self.c.publish(f"garage/robots/{NAME}/{kind}", json.dumps({"t": time.time(), **body}), qos=qos, retain=retain)
    def reply(self, i, state, note=""):
        print("reply", i, state, note, flush=True)
        if self.core: return self.answer(i, state, note)
        self.say("reply", {"id": i, "state": state, "note": note[:200]}, retain=False)
    def answer(self, i, state, note):
        """To core: whether it takes the move, then how that ended. Nobody asked for its own trips to the dock."""
        if q := self.asking.pop(i, None):
            q.put(("accepted" if state in ("accepted", "done") else "refused", note)); self.taken = i if state in ("accepted", "done") else None
            if state != "done": return
        if i == self.taken: self.taken = None; self.core.moved(i, "done" if state == "done" else "failed", note)
    def connected(self, c, _u, _f, rc, _p):
        print("broker:", rc, flush=True)
        if rc.is_failure: return
        self.said = {}; self.say("status", {"online": True}); self.say("info", INFO)
        c.subscribe([(f"garage/robots/{NAME}/cmd", 1), (f"garage/robots/{NAME}/status", 1), ("garage/robots/+/pose", 0), ("garage/robots/+/info", 0), ("garage/map/info", 0), (f"garage/map/claims/{NAME}", 1)])

    def help(self, key, text, again=20):
        """Say in the shop what a person must put right. The same trouble is not said twice within `again` seconds."""
        now = time.time(); was = self.asked.get(key)
        if was and now - was["t"] < again: return
        a = self.asked[key] = {"t": now, "id": None}; print("announcing:", text, flush=True)
        def post():
            try:
                q = urllib.request.Request(ANNOUNCER, json.dumps({"from": NAME, "text": text[:300], "chime": "notice"}).encode(), {"Content-Type": "application/json"})
                a["id"] = json.load(urllib.request.urlopen(q, timeout=10)).get("id")
            except Exception as e: print("announcer:", repr(e), flush=True); a["t"] = now - again + 60      # not heard: may be said again in a minute
        threading.Thread(target=post, daemon=True).start()
    def settled(self, *keys):
        """That trouble is over: take back what nobody has heard yet."""
        for a in [self.asked.pop(k) for k in keys if k in self.asked]:
            if not a["id"]: continue
            def take(i=a["id"]):
                try: urllib.request.urlopen(urllib.request.Request(f"{ANNOUNCER}/{i}", method="DELETE"), timeout=10).read()
                except Exception: pass                             # played already, or the announcer is away
            threading.Thread(target=take, daemon=True).start()

    # ── listening ──
    def message(self, _c, _u, m):
        try:
            if m.topic == f"garage/map/claims/{NAME}": self.claim = json.loads(m.payload) if m.payload else {}; return
            d = json.loads(m.payload); who, kind = m.topic.split("/")[-2:]
            if kind == "cmd": self.command(d, m.retain)
            elif who == NAME and kind == "status":
                if d.get("online") is False: self.said = {}; self.say("status", {"online": True}); self.say("info", INFO)      # another program's last will: we are here
            elif m.topic == "garage/map/info":
                for n, f in (d.get("frames") or {}).items(): self.frames[n] = (float(f["x"]), float(f["y"]), math.radians(f.get("turn_deg", 0)))
            elif who != NAME: self.heard(who, d)
        except (ValueError, KeyError, TypeError, AttributeError) as e: print("bad message on", m.topic, repr(e), flush=True)
    def heard(self, who, d):
        """Where another robot is, or how big."""
        o = self.others.setdefault(who, {"radius_m": 0.3}); o.update({k: d[k] for k in ("x", "y", "radius_m") if isinstance(d.get(k), (int, float))})
        if "x" in o and "y" in o and math.dist(o.setdefault("at", (o["x"], o["y"])), (o["x"], o["y"])) > 0.05: o["at"], o["moved"] = (o["x"], o["y"]), time.time()
    def near(self):
        """Where other robots are, and how far to keep from each. One that has gone offline counts where it was last."""
        home, now = dock.known()[:2], time.time()
        keep = lambda o: APART if now - o.get("moved", 0) < STILL else BESIDE if math.dist((o["x"], o["y"]), home) < NEXT_TO else PARKED
        return {n: (o["x"], o["y"], o["radius_m"], keep(o)) for n, o in list(self.others.items()) if "x" in o and "y" in o}

    def command(self, d, retained):
        i = d.get("id"); now = time.time(); ends = d.get("expires", d.get("t", 0) + 10)
        if retained or not isinstance(i, str) or not i or i in self.handled or not isinstance(ends, (int, float)) or now > ends: return
        i = i[:80]; self.handled = dict(list(self.handled.items())[-200:]) | {i: 1}; do = d.get("do"); print("command", json.dumps(d)[:300], flush=True)
        if do == "stop":
            self.feed_after = now + 600          # someone wants it still: not off to the dock by itself just yet
            was = self.job; self.cancel(f"stopped by {str(d.get('sender') or 'someone')[:40]}")
            return self.reply(i, "done", f"stopped {was}" if was else "was not moving")
        try:
            if do not in INFO["accepts"]: raise Refused(f"minotaur does not accept {str(do)[:40]!r}")
            k = self.claim; left = k.get("until", 0) - now
            if left > 0 and d.get("sender") != k.get("who") and d.get("override") is not True:
                raise Refused(f"claimed by {k.get('who')} for another {left / 60:.0f} min: {k.get('why')}")
            if self.leaving: raise Refused("turning off")
            if do == "shutdown":
                self.leaving = True; threading.Thread(target=self.power_off, args=(i,), daemon=True).start(); return
            self.begin(i, do, self.goal(d) if do == "goto" else None, d)
        except Refused as e: return self.reply(i, "refused", str(e))
    def begin(self, i, do, goal, d):
        if goal and self.hungry and d.get("override") is not True: raise Refused(f"charging comes first: no goto until the battery is at {FED}%")
        with self.lock:
            if self.job: raise Refused(f"busy with {self.job}: send stop first")
            self.job, self.why = do, None
        threading.Thread(target=self.work, args=(i, do, goal), daemon=True).start()
    def take(self, d):
        """A move from core, which knows who asks and until when, and gives places in the shop's frame. Answers when it has a way, or a reason against it."""
        i, do = str(d.get("id"))[:80], d.get("do"); print("core:", json.dumps(d)[:300], flush=True); q = self.asking[i] = queue.Queue()
        try:
            if do not in ("goto", "dock"): raise Refused(f"minotaur does not accept {str(do)[:40]!r}")
            if self.leaving: raise Refused("turning off")
            self.begin(i, do, (float(d["x"]), float(d["y"]), d.get("heading_deg")) if do == "goto" else None, d); return q.get(timeout=THINK_S)
        except (Refused, KeyError, TypeError, ValueError) as e: self.asking.pop(i, None); return "refused", str(e)
        except queue.Empty: self.asking.pop(i, None); self.cancel("it took too long to find a way"); return "refused", "it took too long to find a way"
    def told_to_stop(self, why):
        """By core, which has stopped the wheels."""
        self.feed_after = time.time() + 600; self.cancel(f"stopped {why}")      # someone wants it still: not off to the dock by itself just yet
    def goal(self, d):
        n = lambda k: float(d[k]) if isinstance(d.get(k), (int, float)) and not isinstance(d[k], bool) and math.isfinite(d[k]) else None
        x, y, h = n("x"), n("y"), n("heading_deg"); f = self.frames.get(d.get("frame") or "shop")
        if x is None or y is None: raise Refused("goto needs numbers x and y")
        if "heading_deg" in d and d["heading_deg"] is not None and h is None: raise Refused("heading_deg must be a number")
        if not f: raise Refused(f"unknown frame {str(d['frame'])[:20]!r}")
        c, s = math.cos(f[2]), math.sin(f[2])
        return f[0] + c * x - s * y, f[1] + s * x + c * y, None if h is None else math.remainder(h + math.degrees(f[2]), 360)

    # ── doing ──
    def cancel(self, why):
        with self.lock:
            if not self.job or self.why: return
            self.why = why; p = self.proc
        if p:
            p.terminate()
            threading.Timer(2.0, lambda: p.poll() is None and p.kill()).start()      # only the child: the drive server then stops the wheels itself
    def child(self, *args):
        """Run one of the driving programs; its last line. Raises if it fails or was told to stop."""
        with self.lock:
            if self.why: raise RuntimeError(self.why)
            p = self.proc = subprocess.Popen([sys.executable, "-u", *args], cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                             env={**os.environ, "ROOMBA_HOST": "localhost", "SHOP_MODEL": self.map})
        last = ""
        for line in p.stdout:
            if line.strip(): last = line.strip(); print("  ", last, flush=True)
        rc = p.wait(); self.proc = None; end = time.time() + TOLD_S
        while rc and self.core and not self.why and time.time() < end: time.sleep(0.05)      # core stops the wheels itself, and says why at the same time
        if self.why: raise RuntimeError(self.why)
        if rc: raise RuntimeError(re.sub(r"^STOPPED:? *", "", last))
        return last
    def eyes(self, q="?idle"): return json.load(urllib.request.urlopen(f"{EYES}/state.json{q}", timeout=5))
    def ready(self, least):
        """A fresh position and a robot that is awake and charged enough; or Refused."""
        t0 = time.time(); s = {}
        while time.time() - t0 < 25 and not self.why:            # the camera rests when nobody asks: give it time to start
            s = self.eyes(""); p = s.get("pose")
            if p and s["now"] - p["t"] < 2: break
            time.sleep(0.5)
        else:
            if self.why: raise Refused(self.why)
            if (s.get("husky") or {}).get("ok") is False: raise Bind("my HuskyLens is not answering, so I don't know where I am: its power bank may be flat")
            raise Bind("no ceiling tag in view: I don't know where I am")
        r = s["robot"]; b = r.get("battery") or {}; self.settled("blind")
        if r.get("state") == "asleep": raise Bind("asleep: press Clean")
        self.settled("asleep")
        if b.get("percent") is None: raise Refused("battery level not known yet")
        if b["percent"] < least: raise Refused(f"battery at {b['percent']}%")
        return (p["x"], p["y"]), bool(b.get("on_charger"))
    def drive_to(self, i, goal, least, heading=None, tell=True):
        self.fresh_map(); at, charging = self.ready(least); others = self.near()
        if charging:
            # It backs out 45 cm with nothing behind to feel with: never towards another robot.
            p = self.eyes()["pose"] or {}; th = p.get("th", math.pi); out = [(at[0] - k * math.cos(th), at[1] - k * math.sin(th)) for k in (0.1, 0.2, 0.3, 0.45)]; back = out[-1]
            if n := next(filter(None, (blocked_by(q, others) for q in out)), None): raise Refused(f"{n} is too near my dock to back out")
            plan(back, goal, self.boxes, others)                 # refuse before leaving the dock
            if tell: self.reply(i, "accepted", "leaving the dock first")
            self.child("undock.py"); time.sleep(1.5); at, _ = self.ready(least)
        way = plan(at, goal, self.boxes, others)
        if tell and not charging: self.reply(i, "accepted", f"{len(way)} leg{'s' * (len(way) > 1)}, {sum(math.dist(a, b) for a, b in zip([at] + way, way)):.1f} m")
        extra = [] if heading is None else ["--heading", f"{heading:.1f}"]
        return self.child("ceiling_drive.py", "--host", "localhost", "--speed", "110", "--min-battery", str(least), "--out", os.environ.get("STATE_DIRECTORY", "/tmp"),
                          *extra, "--", *(f"{x:.3f},{y:.3f}" for x, y in way))
    def dock_front(self, d):
        """Where dock.py is to start from: straight out in front of the docked place d (x, y, heading) if there is room for the robot,
        else the nearest place to that which has room and still looks into the dock's front."""
        self.fresh_map(); others = self.near(); c, s = math.cos(d[2]), math.sin(d[2]); spots = []
        for out in (DOCK_FRONT + 0.05 * k for k in range(9)):
            for side in (0.05 * k for k in range(-9, 10)):
                if abs(side) <= 0.4 * out: spots.append((out - DOCK_FRONT + abs(side), (d[0] - out * c - side * s, d[1] - out * s + side * c)))
        return next((p for _, p in sorted(spots) if free(p, self.boxes, others) >= CLEAR), min(spots)[1])      # none: drive_to says what is in the way
    def work(self, i, do, goal):
        own = i.startswith(f"{NAME}-charge-"); what = "go where it was sent" if do == "goto" else "dock"      # own: its own trip to charge, nobody waits for the reply
        try:
            if do == "goto": self.reply(i, "done", self.drive_to(i, goal[:2], drive.MIN_BATTERY, goal[2]))
            else:
                if self.ready(8)[1]: self.reply(i, "done", "already on the dock"); return
                front = self.dock_front(dock.known())
                if math.dist(self.ready(8)[0], front) > 0.10: self.drive_to(i, front, 8)
                else: self.reply(i, "accepted", "in front of the dock already")
                self.reply(i, "done", self.child("dock.py"))
        except Refused as e:
            self.reply(i, "refused", str(e))
            if own: self.help("charge", f"Minotaur's battery is low and it can't go to its dock: {e}. Please put it on the dock.", 1800)
            elif isinstance(e, Bind): self.help("asleep" if "asleep" in str(e) else "blind", f"Minotaur can't {what}: {e}.")
        except Exception as e:
            stopped = self.why; self.reply(i, "failed", str(e) or repr(e))
            if own: self.help("charge", f"Minotaur's battery is low and it didn't reach its dock: {e}. Please put it on the dock.", 1800)
            elif not stopped: self.help("failed", f"Minotaur could not {what}: {str(e) or repr(e)}.")       # told to stop is no bind
        finally:
            with self.lock: self.job = self.proc = self.why = None

    def feed(self, r, b, p):
        """Go and charge when the battery is low and nothing else is using the robot."""
        pct, now = b.get("percent"), time.time()
        if pct is None: return
        if pct <= HUNGRY: self.hungry = True
        elif pct >= FED: self.hungry = False
        if not self.hungry or b.get("on_charger"): self.note = f"charging first, to {FED}%" if self.hungry else ""; return
        self.note = "battery low: needs to charge"
        # "driving" without a job: somebody's own program has the wheels. On a bench the ceiling is nearer and the fit poor: stay put.
        if self.job or self.leaving or now < self.feed_after or r.get("state") != "awake": return
        if p and now - p["t"] < 5 and p["fit_m"] > 0.03: return
        with self.lock:
            if self.job: return
            self.job, self.why = "dock", None
        self.feed_after = now + 300                                # if it fails, not again at once
        print("battery at", pct, "%: going to charge", flush=True); threading.Thread(target=self.work, args=(f"{NAME}-charge-{int(now)}", "dock", None), daemon=True).start()

    def power_off(self, i):
        """The Pi only: the Roomba itself stays on its dock and charges. Done has nobody left to say it: minotaur goes offline."""
        self.cancel("shutting down"); end = time.time() + 4
        while self.job and time.time() < end: time.sleep(0.1)      # the wheels stop when the driving program ends
        self.reply(i, "accepted", "turning off. To start it again, unplug the Pi's cable from the Roomba and plug it back in")
        try: subprocess.run(POWER_OFF, check=True, capture_output=True, timeout=20)
        except (OSError, subprocess.SubprocessError) as e: self.leaving = False; self.reply(i, "failed", f"could not turn off: {e}")

    # ── reporting ──
    def poll(self):
        s = self.eyes(); r = s["robot"]; b = r.get("battery") or {}; now = time.time(); p = s.get("last_pose"); job = self.job
        self.feed(r, b, p); job = self.job
        if b.get("on_charger"): self.settled("charge")
        if (s.get("husky") or {}).get("ok") is False:              # the lens is its only way to know where it is
            self.lens_out = self.lens_out or now
            if now - self.lens_out > LENS_OUT: self.help("lens", "Minotaur's HuskyLens has stopped answering, so it can't tell where it is and won't drive. Its power bank may be flat.", 1e9)
        else: self.lens_out = None; self.settled("lens")
        fresh = r.get("moving_t") and now - r["moving_t"] < 5
        doing = {"goto": "driving", "dock": "docking"}.get(job) or ("asleep" if r["state"] == "asleep" else "charging" if b.get("on_charger") else
                 "driving" if r["state"] == "driving" and (r.get("moving") or not fresh) else "idle")
        body = {"doing": doing, "moving": r.get("moving") if fresh else None, "note": self.note, "battery_percent": b.get("percent")}
        t, old = self.said.get("activity", (0, None))
        if self.core:
            self.say("activity", {k: body[k] for k in ("doing", "moving", "note")}); self.core.base(state="charging" if b.get("on_charger") else "ready", battery=b.get("percent"))
            for o in self.core.robots(): self.heard(o["name"], {"radius_m": (o.get("info") or {}).get("radius_m"), **(o.get("pose") or {})})
        elif body != old and now - t > 1 or now - t > 60: self.said["activity"] = (now, body); self.say("activity", body)
        me = lambda x, y, th, src: {"x": round(x, 3), "y": round(y, 3), "heading_deg": round(math.degrees(th), 1), "sigma_m": SIGMA, "sigma_deg": 3, "from": src}
        if p and p["t"] > self.pose_t:
            self.pose_t = p["t"]; self.say("pose", {"t": p["t"], **me(p["x"], p["y"], p["th"], [f"25h9-{k}" for k in p["tags"]])}, qos=0)
        if job and p and now - p["t"] < 3:
            for n, (x, y, rad, keep) in self.near().items():     # another robot came close while driving
                d = math.hypot(p["x"] - x, p["y"] - y) - rad - drive.RADIUS; was = self.gap[n] = max(d, self.gap.get(n, d))      # the furthest since it set off: it may start out close
                if d < (0.25 if keep == APART else keep / 2) and d < was - 0.02: self.cancel(f"{n} is {max(d, 0):.2f} m away")
        else: self.gap = {}
        if now > self.said.get("walls", 0) + 5:
            self.said["walls"] = now; last = None
            for k in json.load(urllib.request.urlopen(f"{EYES}/walls.json", timeout=5)):
                if k["t"] <= self.walls_t or last and k["t"] - last < 0.5: continue
                last = self.walls_t = k["t"]; a = math.radians(k["facing_deg"])
                self.say("tags", {"t": k["t"], "robot": me(*k["robot"], [f"25h9-{n}" for n in k.get("tags", [])] or ["camera"]),
                                  "tags": [{"tag": f"25h9-{k['id']}", "x": k["x"], "y": k["y"], "normal": [round(math.cos(a), 3), round(math.sin(a), 3), 0],
                                            "sigma_m": round(math.hypot(SIGMA, 0.03 + 0.03 * k["range"]), 3), "sigma_deg": 8}]}, retain=False)
    def run(self):
        self.gap, self.walls_t, bad = {}, time.time(), 0
        while True:
            try: self.poll(); bad = 0
            except Exception as e:
                bad += 1
                if bad in (5, 500): print("roomba-eyes:", repr(e), flush=True)
            time.sleep(0.25 if self.job else 0.5)

def main():
    if core := bb_core.hub_client(): return with_core(core)
    import paho.mqtt.client as mqtt
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="minotaur-robot"); r = Robot(c)
    c.username_pw_set(NAME, os.environ["MQTT_MINOTAUR_PASSWORD"]); c.on_connect, c.on_message = r.connected, r.message
    c.will_set(f"garage/robots/{NAME}/status", json.dumps({"online": False}), qos=1, retain=True)
    def leave(*_a):
        r.cancel("roomba-hub is shutting down"); p = r.c.publish(f"garage/robots/{NAME}/status", json.dumps({"t": time.time(), "online": False}), qos=1, retain=True)
        time.sleep(0.5); os._exit(0)
    signal.signal(signal.SIGTERM, leave); bb_core.watch(leave)
    c.connect_async(os.environ.get("MQTT_HOST", "mqtt.home"), int(os.environ.get("MQTT_PORT", 1883)), 20); c.loop_start(); r.run()

def with_core(core):
    r = Robot(None, core); print("with Busbot Core's hub client, at", core.at, flush=True)
    def leave(*_a):
        r.leaving = True; r.cancel("roomba-hub is shutting down"); end = time.time() + 4
        while r.job and time.time() < end: time.sleep(0.05)       # the wheels stop when the driving program ends
        time.sleep(0.5); os._exit(0)                              # core has heard how the move ended
    signal.signal(signal.SIGTERM, lambda *_a: threading.Thread(target=leave).start()); bb_core.watch(leave)
    if not core.serve(r.take, r.told_to_stop): print("the robot's file has no drive.today.moves: no goto and no dock from the hub", flush=True)
    r.run()

if __name__ == "__main__": main()
