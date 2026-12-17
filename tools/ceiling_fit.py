#!/usr/bin/env python3
"""Fit the upward camera's lens and the ceiling tags' places and directions from saved pictures.

    uv run --no-project --with opencv-python-headless --with numpy --with scipy \\
        python tools/ceiling_fit.py PICTURE_DIR... [--write]

Every tag corner in every picture is used. Solved together: focal length,
centre, two distortion terms, the camera's tilt and distance to the ceiling, each
tag's (x, y, direction), each picture's (x, y, direction). x-drive's
ceiling_tags.json holds the tags near their surveyed places (10 cm), which sets
the shop frame. --write saves tools/ceiling_model.json. The last line of the
report is a check on pictures left out of the fit.
"""
import argparse, glob, json, math, os
import cv2, numpy as np
from scipy.optimize import least_squares
from scipy.sparse import lil_matrix
import ceiling
W, H = 2304, 1296
S = ceiling.SIDE / 2
OBJ = np.array([[-S, S], [S, S], [S, -S], [-S, -S]])     # seen from below; direction is free, so any fixed order works
NL = 8                                                    # f cx cy k1 k2 tilt_x tilt_y z

def corners(path):
    im = cv2.imread(path, 0)
    if im is None or im.shape != (H, W): return {}
    c, i, _ = ceiling._det.detectMarkers(im)
    return {} if i is None else {int(k): q[0].astype(float) for k, q in zip(i.ravel(), c) if int(k) in ceiling.TAGS}

def project(L, P):
    """Ceiling points relative to the camera (camera-turned, m) to pixels."""
    f, cx, cy, k1, k2, ax, ay, z = L
    X, Y = P[:, 0], P[:, 1]; Z = np.full(len(P), z)
    Y, Z = Y - ax * Z, Z + ax * Y
    X, Z = X + ay * Z, Z - ay * X
    u, v = X / Z, Y / Z; r = u * u + v * v; g = 1 + k1 * r + k2 * r * r
    return np.c_[f * u * g + cx, f * v * g + cy]

def rot(a): c, s = math.cos(a), math.sin(a); return np.array([[c, -s], [s, c]])

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dirs", nargs="+"); ap.add_argument("--write", action="store_true"); a = ap.parse_args()
    pics = [(p, c) for d in a.dirs for p in sorted(glob.glob(os.path.join(d, "*.jpg"))) if (c := corners(p))]
    multi = [p for p in pics if len(p[1]) > 1]; print(len(pics), "pictures with tags,", len(multi), "with two or more")
    ids = sorted({i for _, c in pics for i in c}); ti = {i: n for n, i in enumerate(ids)}
    print("sightings:", {i: sum(i in c for _, c in pics) for i in ids})
    def solve(use, x0=None):
        NT = len(ids)
        if x0 is None:
            cams = []
            for _, c in use:
                see = {i: np.array([*((q.mean(0) - [W / 2, H / 2]) / ceiling.F * 2.5), 2.5]) for i, q in c.items()}
                cams.append(ceiling.cam_pose(see)[:3])
            yaw = {i: [] for i in ids}
            for (_, c), cam in zip(use, cams):
                for i, q in c.items():
                    e = q[1] - q[0]; yaw[i].append(math.atan2(e[1], e[0]) + cam[2])
            x0 = [ceiling.F, W / 2, H / 2, 0, 0, 0, 0, 2.5]
            for i in ids: x0 += [*ceiling.TAGS[i], math.atan2(np.mean(np.sin(yaw[i])), np.mean(np.cos(yaw[i]))) if yaw[i] else 0]
            for cam in cams: x0 += list(cam)
        scale = np.array([100, 20, 20, .1, .1, .05, .05, .1] + [.1, .1, .1] * NT + [.1, .1, .1] * len(use))
        rows = [(n, i) for n, (_, c) in enumerate(use) for i in c]
        def res(x):
            L = x[:NL]; T = x[NL:NL + 3 * NT].reshape(-1, 3); C = x[NL + 3 * NT:].reshape(-1, 3); out = []
            for n, i in rows:
                t, c = T[ti[i]], C[n]
                # Seen from below the map is mirrored in the picture's favour: cam_pose() uses a pure turn, so does this.
                P = ((OBJ * [1, -1]) @ rot(t[2]).T + t[:2] - c[:2]) @ rot(c[2])
                out.append((project(L, P) - use[n][1][i]).ravel() / 0.7)
            out.append(((T[:, :2] - np.array([ceiling.TAGS[i] for i in ids])) / 0.10).ravel())
            out.append([(L[0] - ceiling.F) / 60, (L[1] - W / 2) / 40, (L[2] - H / 2) / 40, L[3] / .2, L[4] / .2, L[5] / .1, L[6] / .1, (L[7] - 2.5) / .1])
            return np.concatenate(out)
        n = len(rows) * 8; sp = lil_matrix((n + 2 * NT + NL, len(x0)), dtype=int); sp[:n, :NL] = 1
        for k, (m, i) in enumerate(rows):
            sp[8 * k:8 * k + 8, NL + 3 * ti[i]:NL + 3 * ti[i] + 3] = 1; b = NL + 3 * NT + 3 * m; sp[8 * k:8 * k + 8, b:b + 3] = 1
        for k in range(NT): sp[n + 2 * k, NL + 3 * k] = sp[n + 2 * k + 1, NL + 3 * k + 1] = 1
        for k in range(NL): sp[n + 2 * NT + k, k] = 1
        r = least_squares(res, x0, x_scale=scale, jac_sparsity=sp, loss="soft_l1", max_nfev=300)
        e = res(r.x)[:n] * 0.7
        return r.x, e.reshape(-1, 8), rows
    def model(x):
        T = x[NL:NL + 3 * len(ids)].reshape(-1, 3)
        return {"lens": [float(v) for v in x[:NL]], "width": W, "height": H, "side": ceiling.SIDE,
                "tags": {str(i): [float(v) for v in T[ti[i]]] for i in ids}}
    x, e, rows = solve(multi)
    print("reprojection rms %.2f px, worst corner %.1f px" % (math.sqrt((e ** 2).mean()), abs(e).max()))
    print("lens f %.0f centre (%.0f, %.0f) k1 %.3f k2 %.3f tilt (%.1f, %.1f) deg, ceiling %.3f m above the camera" % (*x[:5], *np.degrees(x[5:7]), x[7]))
    m = model(x)
    for i in ids:
        t = m["tags"][str(i)]; o = ceiling.TAGS[i]
        print(f"  tag {i}: ({t[0]:+.3f}, {t[1]:+.3f}) dir {math.degrees(t[2]) % 360:5.1f}; moved {100*math.dist(t[:2], o):.0f} cm from the survey")
    # Left-out check: fit without every 4th picture, then on those compare one-tag poses with all-tag poses.
    x2, _, _ = solve([p for k, p in enumerate(multi) if k % 4]); m2 = model(x2); d = []; h = []
    for k, (p, c) in enumerate(multi):
        if k % 4: continue
        full = ceiling.fit_pose(c, m2)
        for i in c:
            one = ceiling.fit_pose({i: c[i]}, m2); d.append(math.dist(one[:2], full[:2])); h.append(abs(math.degrees(ceiling.wrap(one[2] - full[2]))))
    print("left-out pictures: one tag alone vs all tags: median %.1f cm, worst %.1f cm; heading median %.1f, worst %.1f deg (%d cases)" % (100 * np.median(d), 100 * max(d), np.median(h), max(h), len(d)))
    if a.write:
        m["date"] = __import__("time").strftime("%Y-%m-%d"); m["pictures"] = len(multi); json.dump(m, open(ceiling.MODEL, "w"), indent=1); print("wrote", ceiling.MODEL)
if __name__ == "__main__": main()
