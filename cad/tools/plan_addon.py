"""Dimensioned picture of the add-on tray on a printed bin: cad/bin_addon_plan.png.

uv run --python 3.12 --with trimesh,numpy,scipy,networkx,matplotlib python cad/tools/plan_addon.py
"""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import trimesh
from matplotlib.collections import LineCollection

scan = trimesh.load('cad/scans/bin_bay_robot_frame.stl')
D = 'cad/viewer-src/stl/bin_addon/'
add, tray, plate = (trimesh.load(D + n + '.stl') for n in ('addon', 'shell', 'lego_plate'))
GREEN, BLUE, GREY, RED = '#14852f', '#1d5fa8', '#777', '#b3261e'


def cut(a, mesh, axis, at, color, lw):
    i, j = {0: (1, 2), 2: (0, 1)}[axis]
    n = [0, 0, 0]
    n[axis] = 1
    s = trimesh.intersections.mesh_plane(mesh, n, [at * k for k in n])
    if len(s):
        a.add_collection(LineCollection(s[:, :, [i, j]], colors=color, linewidths=lw))


def dim(a, p, q, text, off=(0, 0)):
    a.annotate('', p, q, arrowprops=dict(arrowstyle='<->', color=RED, lw=1.2))
    a.text((p[0] + q[0]) / 2 + off[0], (p[1] + q[1]) / 2 + off[1], text, color=RED, fontsize=11,
           ha='center', va='center', bbox=dict(fc='white', ec='none', pad=1))


fig = plt.figure(figsize=(14, 18))
g = fig.add_gridspec(3, 2, height_ratios=[1.5, 1.3, 1.1])
a = fig.add_subplot(g[0, :])
cut(a, scan, 2, -21, GREY, 1.2), cut(a, plate, 2, -24, '#d63b2f', .7)
for z in (-21, -17.5, -8):
    cut(a, tray, 2, z, BLUE, 1.2), cut(a, add, 2, z, GREEN, 1.6)
a.text(0, 5, 'ADD-ON', ha='center', fontsize=14, color=GREEN)
a.text(0, -56, 'bin you already have', ha='center', fontsize=12, color=BLUE, bbox=dict(fc='white', ec='none'))
for x, y, t, tx in ((-82, -24, 'hook', -118), (61, -24, 'hook', 118)):
    a.annotate(t, (x, y), (tx, -38), color=GREEN, ha='center', arrowprops=dict(arrowstyle='->', color=GREEN))
for x in (-30, 35):
    a.annotate('M3 hole', (x, -19), (x, -10), color=GREEN, ha='center', arrowprops=dict(arrowstyle='->', color=GREEN))
a.text(-65, 34, 'open for the wires', ha='center', fontsize=10)
dim(a, (-98.7, 16), (98.7, 16), '197.4 inside')
lo, hi = add.bounds
dim(a, (115, -19.9), (115, hi[1]), f'{hi[1] + 19.9:.1f}', (0, 0))
a.set(xlim=(-140, 140), ylim=(-70, 42), title='From above, front of the robot up. Green: add-on. Blue: printed bin. Grey: the robot (scan)')
b = fig.add_subplot(g[1, :])
cut(b, scan, 0, 60, GREY, 1.4), cut(b, tray, 0, 60, BLUE, 1.6), cut(b, add, 0, 60, GREEN, 2)
b.set(xlim=(-60, 45), ylim=(-33, 24), title='From the side, through the right hook (60 right of centre)')
for k, x, (x0, z0), t in ((0, 60, (-32, -31), 'Hook over the bin\'s wall, enlarged'), (1, 78, (14, -31), 'Pocket over the robot\'s tab, enlarged (x = 78)')):
    c = fig.add_subplot(g[2, k])
    cut(c, scan, 0, x, GREY, 2), cut(c, tray, 0, x, BLUE, 2), cut(c, add, 0, x, GREEN, 2.2)
    c.set(xlim=(x0, x0 + 24), ylim=(z0, z0 + 22), title=t)
for c in fig.axes:
    c.set_aspect('equal'), c.grid(alpha=.25)
plt.tight_layout()
fig.savefig('cad/bin_addon_plan.png', dpi=80)
