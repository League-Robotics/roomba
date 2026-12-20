"""Put the scan of the Create 2's bin bay into our robot frame, and measure it.

Usage, from the repo root:
  uv run --python 3.12 --with trimesh,fast-simplification,numpy,scipy,networkx \
      python cad/tools/align_bay_scan.py [raw scan.stl] [out.stl]

Robot frame, as in scad/bin_bottom.scad: origin at the robot's centre, mm,
+x right, +y forward, +z up, z = 0 at the split between the bin's halves.
The robot was scanned upside down. Found from the scan itself:
  tilt       the big flat faces (chassis bottom, cavity roof) and side walls
  x          midway between the cavity's side walls
  y          axis of the cone that is the underside's sloped rim
  z          the same cone, taken as continued by the bin's rear rim
y and z rest on that assumption, and y on BIN_SEAT: good to 1 to 2 mm.
"""
import sys
import numpy as np
import trimesh
import fast_simplification
from scipy.optimize import least_squares

raw = sys.argv[1] if len(sys.argv) > 1 else 'cad/scans/create2_bin_bay_clean_20261216_mm_900k.stl'
out = sys.argv[2] if len(sys.argv) > 2 else 'cad/scans/bin_bay_robot_frame.stl'
FACES = 200_000
# bin's rear rim, scad/bin_bottom.scad rear_outer: radius 144.22 at z = -29, then out
# Our bin bottom clears the scan everywhere only when it sits 1 mm further back than
# the rim fit says (else its rear corner lips cut into the body), so move the scan 1 forward
BIN_SEAT = 1.0
BIN_R, BIN_Z, BIN_SLOPE = 144.22, -29.0, (160.99 - 144.22) / (29 - 19.32)


def unit(v):
    return v / np.linalg.norm(v)


m = trimesh.load(raw)
N, A = m.face_normals, m.area_faces
up = unit(np.array([.133, .649, .749]))        # starting guesses, from a plane search
x = np.array([.992, -.05, -.115])
for _ in range(6):
    q = N @ up > .995
    up = unit((N[q] * A[q, None]).sum(0))
for _ in range(6):
    x = unit(x - up * (x @ up))
    t = N @ x
    q = np.abs(t) > .99
    x = unit((N[q] * (A[q] * np.sign(t[q]))[:, None]).sum(0))
x = unit(x - up * (x @ up))
R = np.array([-x, np.cross(up, x), -up])       # upside down: scan up = robot down
V = np.asarray(m.vertices) @ R.T
N = N @ R.T
C = V[m.faces].mean(1)
V0 = np.array([(V[:, 0].min() + V[:, 0].max()) / 2, (V[:, 1].min() + V[:, 1].max()) / 2, V[:, 2].min()])
V, C = V - V0, C - V0                          # z = 0 at the lowest point, the wheels


def med(q, k):
    assert q.sum() > 500, 'too few triangles: is this the same scan?'
    return float(np.median(C[q, k]))


zb = med((N[:, 2] < -.99) & (C[:, 2] > 36) & (C[:, 2] < 42), 2)            # chassis bottom
cav = (C[:, 1] > -35) & (C[:, 1] < 38)


def walls(lo, hi):
    h = cav & (C[:, 2] > lo) & (C[:, 2] < hi)
    return (med(h & (N[:, 0] > .95) & (C[:, 0] < -90) & (C[:, 0] > -112), 0),
            med(h & (N[:, 0] < -.95) & (C[:, 0] > 90) & (C[:, 0] < 112), 0))


low, high = walls(42, 52), walls(70, 86)
cx = (sum(low) + sum(high)) / 4
r = np.hypot(C[:, 0] - cx, C[:, 1] - 13)
radial = (N[:, 0] * (C[:, 0] - cx) + N[:, 1] * (C[:, 1] - 13)) / r
q = ((r > 138) & (N[:, 2] < -.7) & (N[:, 2] > -.95) & (radial > .3) & (C[:, 2] > 41) & (C[:, 2] < 50)
     & ~((C[:, 0] > 60) & (C[:, 1] > 55)))     # leave out the side-brush dome
P = C[q]
s = least_squares(lambda p: np.hypot(P[:, 0] - cx, P[:, 1] - p[0]) - (p[1] + BIN_SLOPE * (P[:, 2] - zb)),
                  [13, 146], loss='soft_l1', f_scale=.3)
cy, rb = s.x
z0 = BIN_Z + (rb - BIN_R) / BIN_SLOPE
shift = np.array([cx, cy - BIN_SEAT, zb - z0])
V, C = V - shift, C - shift

roof = med((N[:, 2] < -.99) & (abs(C[:, 0]) < 98) & (C[:, 1] > -18) & (C[:, 1] < 25) & (C[:, 2] > 10), 2)
front = med((N[:, 1] < -.95) & (C[:, 1] > 22) & (C[:, 1] < 38) & (C[:, 2] > -15) & (C[:, 2] < 16) & (abs(C[:, 0]) < 98), 1)
rear_roof = med((N[:, 2] < -.99) & (abs(C[:, 0]) < 98) & (C[:, 1] < -85) & (C[:, 2] > roof + 8), 2)
step = med((N[:, 1] < -.9) & (abs(C[:, 0]) < 98) & (C[:, 1] > -90) & (C[:, 1] < -70) & (C[:, 2] > roof + 5), 1)
print(f'rim fit: {len(P)} triangles, median miss {np.median(np.abs(s.fun)):.2f}')
print(f'cavity width: {low[1] - low[0]:.1f} at the bottom, {high[1] - high[0]:.1f} at the top')
print(f'chassis bottom z {z0:.1f}; roof z {roof:.1f} (height {roof - z0:.1f}); behind y {step:.1f}: {rear_roof:.1f} ({rear_roof - z0:.1f})')
print(f'front wall y {front:.1f}; our bin\'s front wall is at y -20.5: {front + 20.46:.1f} free')

box = (abs(V[:, 0]) < 99) & (V[:, 1] > -20) & (V[:, 1] < front - 2)
p = V[box & (V[:, 2] < roof - 4) & (V[:, 2] > z0 + 1)]
print('in the free space, more than 4 below the roof:')
print('   from', p.min(0).round(1), 'to', p.max(0).round(1), f'({len(p)} points)')

v, f = fast_simplification.simplify(V.astype(np.float32), np.asarray(m.faces, np.int32), target_count=FACES)
small = trimesh.Trimesh(v, f)
small.export(out)
print(f'wrote {out}: {len(f)} triangles')
