#!/usr/bin/env python3
"""Fit odometry constants from an odom_test.py run.

    uv run --with numpy python tools/odom_fit.py odom-run.json

Model, per move (robot frame of the start pose, distances in mm):
    heading change  dth = (kR*dR - kL*dL) / B
    path length     ds  = (kR*dR + kL*dL) / 2
with kL, kR the mm per encoder count of each wheel and B the effective
wheelbase. Fitted to the camera's change in heading and in position between
stops. Prints nominal vs fitted error per move, and what dead reckoning over
the whole run would have drifted with each set of constants.
"""
import json, math, sys
import numpy as np

NOMINAL = {"kL": math.pi * 72.0 / 508.8, "kR": math.pi * 72.0 / 508.8, "B": 235.0}

def wrap(a): return (a + math.pi) % (2 * math.pi) - math.pi

def predict(c, dL, dR, th0):
    """Pose change in field frame (mm, rad), integrating the arc exactly."""
    dsL, dsR = c["kL"] * dL, c["kR"] * dR
    ds, dth = (dsR + dsL) / 2, (dsR - dsL) / c["B"]
    if abs(dth) < 1e-6:
        return ds * math.cos(th0), ds * math.sin(th0), dth
    R = ds / dth
    return (R * (math.sin(th0 + dth) - math.sin(th0)),
            -R * (math.cos(th0 + dth) - math.cos(th0)), dth)

def errors(c, stops):
    out = []
    for p, s in zip(stops, stops[1:]):
        dx, dy, dth = predict(c, s["d_l"], s["d_r"], p["th"])
        out.append((10 * (s["x"] - p["x"]) - dx, 10 * (s["y"] - p["y"]) - dy,
                    wrap(s["th"] - p["th"] - dth)))  # camera heading wraps; compare mod 2pi
    return np.array(out)

def fit(stops, iters=20):
    """Gauss-Newton on (kL, kR, B) over every move: position error in mm plus
    heading error weighted as 100 mm per radian. Starts from NOMINAL."""
    keys = ("kL", "kR", "B"); x = np.array([NOMINAL[k] for k in keys])
    def resid(v):
        e = errors(dict(zip(keys, v)), stops)
        return np.concatenate([e[:, 0], e[:, 1], 100 * e[:, 2]])
    for _ in range(iters):
        r = resid(x); J = np.empty((len(r), 3))
        for i in range(3):
            h = np.zeros(3); h[i] = 1e-6 * max(abs(x[i]), 1)
            J[:, i] = (resid(x + h) - r) / h[i]
        step, *_ = np.linalg.lstsq(J, -r, rcond=None)
        x = x + step
        if np.abs(step / x).max() < 1e-9: break
    return dict(zip(keys, x))

def dead_reckon(c, stops):
    x, y, th = 10 * stops[0]["x"], 10 * stops[0]["y"], stops[0]["th"]
    worst = 0.0; path = 0.0
    for p, s in zip(stops, stops[1:]):
        dx, dy, dth = predict(c, s["d_l"], s["d_r"], th)
        x += dx; y += dy; th += dth
        path += abs(c["kL"] * s["d_l"] + c["kR"] * s["d_r"]) / 2
        worst = max(worst, math.hypot(x - 10 * s["x"], y - 10 * s["y"]))
    end = math.hypot(x - 10 * stops[-1]["x"], y - 10 * stops[-1]["y"])
    return end / 10, worst / 10, math.degrees(wrap(th - stops[-1]["th"])), path / 10

def main():
    run = json.load(open(sys.argv[1] if len(sys.argv) > 1 else "odom-run.json"))
    stops, moves = run["stops"], run["moves"]
    c = fit(stops)
    print(f"nominal: kL={NOMINAL['kL']:.4f} kR={NOMINAL['kR']:.4f} mm/count  B={NOMINAL['B']:.1f} mm")
    print(f"fitted:  kL={c['kL']:.4f} kR={c['kR']:.4f} mm/count  B={c['B']:.1f} mm  "
          f"(L/R ratio {c['kL']/c['kR']:.4f}, scale {(c['kL']+c['kR'])/2/NOMINAL['kL']:.4f} x nominal)")
    for label, cc in (("nominal", NOMINAL), ("fitted", c)):
        e = errors(cc, stops)
        print(f"\n{label}: per-move error   position mm   heading deg")
        for m, (ex, ey, eth) in zip(moves, e):
            print(f"  {m['name']:9s}   {math.hypot(ex, ey):8.1f}   {math.degrees(eth):8.2f}")
        rms_p = math.sqrt(np.mean(e[:, 0] ** 2 + e[:, 1] ** 2)); rms_h = math.degrees(math.sqrt(np.mean(e[:, 2] ** 2)))
        end, worst, hd, path = dead_reckon(cc, stops)
        print(f"  rms {rms_p:.1f} mm, {rms_h:.2f} deg.  Dead reckoning over the whole run "
              f"({path:.0f} cm of travel): end error {end:.1f} cm, worst {worst:.1f} cm, heading {hd:+.1f} deg")
    print(json.dumps({k: round(v, 5) for k, v in c.items()}))

if __name__ == "__main__":
    main()
