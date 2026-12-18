"""Dimensioned picture of the scanned bin bay with our bin in it: cad/bin_bay_plan.png.

uv run --python 3.12 --with trimesh,numpy,scipy,networkx,matplotlib python cad/tools/plan_bin_bay.py
Run align_bay_scan.py and viewer-src/build.sh bin_bay first.
"""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import trimesh
from matplotlib.collections import LineCollection

scan = trimesh.load('cad/scans/bin_bay_robot_frame.stl')
D = 'cad/viewer-src/stl/bin_bay/'
part = {n: trimesh.load(D + n + '.stl') for n in ('shell', 'free_space', 'keepout')}
fig, ax = plt.subplots(2, 1, figsize=(13, 15), height_ratios=[2.6, 1.15])


def cut(a, mesh, n, o, i, j, color, lw, ls='-'):
    s = trimesh.intersections.mesh_plane(mesh, n, o)
    a.add_collection(LineCollection(s[:, :, [i, j]], colors=color, linewidths=lw, linestyles=ls))


def dim(a, p, q, text, off=(0, 0)):
    a.annotate('', p, q, arrowprops=dict(arrowstyle='<->', color='#b3261e', lw=1.3))
    a.text((p[0] + q[0]) / 2 + off[0], (p[1] + q[1]) / 2 + off[1], text, color='#b3261e', fontsize=12,
           ha='center', va='center', bbox=dict(fc='white', ec='none', pad=1.5))


a = ax[0]
a.fill([-101.5, 101.5, 101.5, -101.5], [-20.5, -20.5, 27, 27], '#3fd35a', alpha=.3)
a.fill([-86, -56, -56, -86], [-2.5, -2.5, 27, 27], '#e8743b', alpha=.6)
cut(a, scan, [0, 0, 1], [0, 0, 8], 0, 1, '#444', 1.3)
cut(a, scan, [0, 0, 1], [0, 0, -21], 0, 1, '#999', 1)
cut(a, part['shell'], [0, 0, 1], [0, 0, -15], 0, 1, '#1d5fa8', 1.5)
a.plot(0, 0, '+', color='k', ms=14)
a.text(3, -4, "robot's centre", fontsize=10)
dim(a, (-102, 45), (102.5, 45), '204.5 between the walls (207.8 at the bottom edge)')
dim(a, (40, -20.5), (40, 31.4), '51.9', (10, 0))
a.text(-71, 12, 'hangs 18\nfrom roof', ha='center', va='center', fontsize=9)
a.text(0, 12, 'FREE', ha='center', fontsize=15, color='#14702a')
a.text(0, -75, 'our bin bottom, where it sits now', ha='center', fontsize=12, color='#1d5fa8')
a.set_title('From above, front of the robot up. Dark grey: scan 8 mm above the bin split. Light grey: scan low down')
a.set_xlim(-180, 180), a.set_ylim(-172, 60)
b = ax[1]
b.fill([-20.5, 27, 27, -20.5], [-27.9, -27.9, 20.3, 20.3], '#3fd35a', alpha=.3)
cut(b, scan, [1, 0, 0], [20, 0, 0], 1, 2, '#444', 1.5)
cut(b, part['shell'], [1, 0, 0], [20, 0, 0], 1, 2, '#1d5fa8', 1.8)
dim(b, (12, -27.9), (12, 21.3), '49.1', (6, 0))
dim(b, (-20.5, -36), (31.4, -36), '51.9')
dim(b, (-100, -29), (-100, 40), '69', (6, -15))
b.axhline(0, color='#1d5fa8', lw=.6, ls=':')
b.text(-168, -8, 'dotted: split between\nthe bin halves', fontsize=9, color='#1d5fa8')
b.set_title('From the side, cut 20 mm right of centre. Front of the robot to the right')
b.set_xlim(-172, 80), b.set_ylim(-46, 52)
for c in ax:
    c.set_aspect('equal'), c.grid(alpha=.25), c.set_xlabel('mm')
plt.tight_layout()
fig.savefig('cad/bin_bay_plan.png', dpi=90)
