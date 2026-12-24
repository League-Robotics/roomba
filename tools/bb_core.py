"""Busbot Core's hub client (League-Robotics/busbot-core, robot/README.md) speaks for a robot on the Robot Hub. Where it runs, this
repository's programs tell it what they know, and leave the broker to it. Where it doesn't, they speak themselves, as they did before.

    hub = bb_core.hub_client()      # None: the old way
    bb_core.watch(leave)            # an update brought core, or took it away: leave(), and the service starts the program again

The same file is in x-drive (pis/) and in roomba (tools/). BB_ETC and BB_CORE: other folders, for tests."""
import json, os, sys, threading, time

LOOK_S = 2.0
_was = None


def here():
    """Is there a hub client on this robot? Its file says so, which core brings along."""
    try:
        with open(os.path.join(os.environ.get("BB_ETC", "/etc/bb"), "robot.json")) as f: return "hub-client" not in (json.load(f).get("without") or [])
    except (OSError, ValueError, AttributeError, TypeError): return False


def hub_client():
    """The way to it (core's robot/bb/program.py), or None."""
    global _was
    _was = here()
    if not _was: return None
    sys.path.append(os.environ.get("BB_CORE", "/opt/bb/current"))
    try:
        from bb import program
        return program.HubClient()
    except Exception as e: print("Busbot Core is here but can't be used, so without it:", repr(e), flush=True); return None


def watch(leave):
    was = here() if _was is None else _was
    def look():
        n = 0
        while n < 2: time.sleep(LOOK_S); n = n + 1 if here() != was else 0          # twice: not one that is just being written
        print("Busbot Core's hub client is", "gone" if was else "here", "now: starting again the other way", flush=True); leave()
    threading.Thread(target=look, daemon=True).start()
