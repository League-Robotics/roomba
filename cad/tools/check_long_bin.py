"""Check the long bin and the add-on tray against the scan: solid, clear where it sits, clear all the way in.

uv run --python 3.12 --with trimesh,numpy,scipy,networkx python cad/tools/check_long_bin.py [part.stl ...]
"""
import sys
import numpy as np
import trimesh
from scipy.spatial import cKDTree

scan = trimesh.load('cad/scans/bin_bay_robot_frame.stl')
sp, f = trimesh.sample.sample_surface(scan, 1_500_000, seed=0)
sn = scan.face_normals[f]
tree = cKDTree(sp)


def depth(points):
    """How far each point is inside the robot's plastic (mm, negative = clear), within 5 mm."""
    d, i = tree.query(points, distance_upper_bound=5)
    ok = np.isfinite(d)
    out = np.full(len(points), -5.0)
    out[ok] = -((points[ok] - sp[i[ok]]) * sn[i[ok]]).sum(1)
    return out


for name in sys.argv[1:] or ['cad/print/bin_bottom_long.stl', 'cad/print/bin_addon.stl']:
    m = trimesh.load(name)
    print(f'{name}: {np.ptp(m.bounds, 0).round(1)}, {m.volume / 1000:.0f} cm3 solid, watertight {m.is_watertight}, pieces {m.body_count}')
    p, _ = trimesh.sample.sample_surface(m, 80_000, seed=0)
    new = p[p[:, 1] > -20]                       # the extension; the rest is as before
    for back in (0, 1, 2, 4, 8, 15, 30, 50, 70, 90):
        q = new - [0, back, 0]
        d = depth(q)
        bad = d > .3
        print(f'  {back:3d} mm out: deepest {d.max():5.2f}', '' if not bad.any() else
              f'{bad.sum()} points, x {q[bad][:, 0].min():.0f}..{q[bad][:, 0].max():.0f} y {q[bad][:, 1].min():.0f}..{q[bad][:, 1].max():.0f} z {q[bad][:, 2].min():.0f}..{q[bad][:, 2].max():.0f}')
    for dz in (-.4, -.8, -1.2, -2):
        print(f'  dropped {-dz}: hook overlaps tab by {depth(new + [0, 0, dz]).max():.2f}')
