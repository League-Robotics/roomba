"""Dimensioned picture of the long bin in the scanned robot: cad/bin_long_plan.png.

uv run --python 3.12 --with trimesh,numpy,scipy,networkx,matplotlib python cad/tools/plan_long_bin.py
"""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import trimesh
from matplotlib.collections import LineCollection

scan = trimesh.load('cad/scans/bin_bay_robot_frame.stl')
bin_ = trimesh.load('cad/print/bin_bottom_long.stl')
plate = trimesh.load('cad/viewer-src/stl/bin_long/lego_plate.stl')
AX = {'x': ([1, 0, 0], 1, 2), 'y': ([0, 1, 0], 0, 2), 'z': ([0, 0, 1], 0, 1)}
BLUE, GREY, RED = '#1d5fa8', '#777', '#b3261e'


def cut(a, mesh, axis, at, color, lw):
    n, i, j = AX[axis]
    s = trimesh.intersections.mesh_plane(mesh, n, [at * k for k in n])
    if len(s):
        a.add_collection(LineCollection(s[:, :, [i, j]], colors=color, linewidths=lw))


def dim(a, p, q, text, off=(0, 0)):
    a.annotate('', p, q, arrowprops=dict(arrowstyle='<->', color=RED, lw=1.2))
    a.text((p[0] + q[0]) / 2 + off[0], (p[1] + q[1]) / 2 + off[1], text, color=RED, fontsize=11,
           ha='center', va='center', bbox=dict(fc='white', ec='none', pad=1))


fig = plt.figure(figsize=(14, 19))
g = fig.add_gridspec(3, 2, height_ratios=[2.5, .85, 1.1])
a = fig.add_subplot(g[0, :])
a.fill([-86, -56, -56, -86], [-2.5, -2.5, 31, 31], '#e8743b', alpha=.35)
for z, c, w in ((-21, GREY, 1.2), (-5, '#bbb', .8)):
    cut(a, scan, 'z', z, c, w)
for z, w in ((-25, 1), (-21, 1.6), (-16, 1)):
    cut(a, bin_, 'z', z, BLUE, w)
cut(a, plate, 'z', -24, '#d63b2f', .7)
a.text(0, -75, 'LEGO 19 × 11', ha='center', fontsize=13, color='#d63b2f', bbox=dict(fc='white', ec='none'))
a.text(15, 2, 'OTOS, batteries', ha='center', fontsize=13, color=BLUE)
a.text(-71, 7, "vacuum wires' mount,\nend wall open here", ha='center', fontsize=9)
a.text(0, -29, 'rib', ha='center', va='center', fontsize=10, color=BLUE)
a.annotate('pocket over tab', (81, 28), (81, 48), ha='center', color=BLUE, arrowprops=dict(arrowstyle='->', color=BLUE))
a.annotate('pocket over tab', (-90, 28), (-97, 48), ha='center', color=BLUE, arrowprops=dict(arrowstyle='->', color=BLUE))
dim(a, (45, -20.5), (45, 27.1), '47.6', (9, 0))
dim(a, (-98.7, -12), (98.7, -12), '197.4 inside')
dim(a, (128, -164.9), (128, 29.6), '194.5', (0, 0))
a.set(xlim=(-165, 165), ylim=(-172, 56), title='From above, front of the robot up. Blue: long bin. Grey: the robot (scan)')
b = fig.add_subplot(g[1, :])
cut(b, scan, 'x', 30, GREY, 1.4), cut(b, bin_, 'x', 30, BLUE, 1.8), cut(b, plate, 'x', 28, '#d63b2f', .8)
dim(b, (5, -26.5), (5, 21.3), '47.8', (7, 0))
dim(b, (-33, -26.5), (-33, -14), '12.5 rib', (-13, 3))
b.set(xlim=(-172, 60), ylim=(-36, 46), title='From the side, cut 30 right of centre')
for k, x, t in ((0, -86, 'Left pocket and tab, enlarged (cut at x = -86)'), (1, 78, 'Right pocket and tab (cut at x = 78)')):
    c = fig.add_subplot(g[2, k])
    cut(c, scan, 'x', x, GREY, 2), cut(c, bin_, 'x', x, BLUE, 2.2)
    c.text(33.6, -14, 'robot', color='#555', ha='center'), c.text(19, -24.5, 'tray', color=BLUE)
    c.set(xlim=(14, 38), ylim=(-31, -9), title=t)
for c in fig.axes:
    c.set_aspect('equal'), c.grid(alpha=.25)
plt.tight_layout()
fig.savefig('cad/bin_long_plan.png', dpi=80)
