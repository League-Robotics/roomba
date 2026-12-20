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
plate = trimesh.load('cad/viewer-src/stl/bin_long/long_plates.stl')
posts = trimesh.load('cad/viewer-src/stl/bin_long/long_rivets.stl')
AX = {'x': ([1, 0, 0], 1, 2), 'y': ([0, 1, 0], 0, 2), 'z': ([0, 0, 1], 0, 1)}
BLUE, GREY, RED = '#1d5fa8', '#777', '#b3261e'


def cut(a, mesh, axis, at, color, lw, dy=0):   # dy: the scan's front wall is 2.8 further forward (bay_fix)
    n, i, j = AX[axis]
    s = trimesh.intersections.mesh_plane(mesh, n, [at * k for k in n])
    if len(s):
        s = s[:, :, [i, j]].copy()
        s[:, :, 1 if axis == 'z' else 0] += dy if axis != 'y' else 0
        a.add_collection(LineCollection(s, colors=color, linewidths=lw))


def dim(a, p, q, text, off=(0, 0)):
    a.annotate('', p, q, arrowprops=dict(arrowstyle='<->', color=RED, lw=1.2))
    a.text((p[0] + q[0]) / 2 + off[0], (p[1] + q[1]) / 2 + off[1], text, color=RED, fontsize=11,
           ha='center', va='center', bbox=dict(fc='white', ec='none', pad=1))


fig = plt.figure(figsize=(14, 19))
g = fig.add_gridspec(3, 2, height_ratios=[2.5, .85, 1.1])
a = fig.add_subplot(g[0, :])
a.fill([-86, -56, -56, -86], [0.3, 0.3, 33.8, 33.8], '#e8743b', alpha=.35)
for z, c, w in ((-21, GREY, 1.2), (-5, '#bbb', .8)):
    cut(a, scan, 'z', z, c, w, 2.8)
for z, w in ((-25, 1), (-21, 1.6), (-16, 1)):
    cut(a, bin_, 'z', z, BLUE, w)
cut(a, plate, 'z', -25, '#d63b2f', .7)
cut(a, posts, 'z', -16, 'k', 1.6)
a.plot([0, 0], [-126.1, 25.9], color='#d63b2f', lw=2)
for x in (-44, 44):
    a.text(x, -85, 'LEGO 11 × 19', ha='center', fontsize=13, color='#d63b2f', bbox=dict(fc='white', ec='none'))
a.text(44, -100, 'black dots: 12 posts, six per plate', ha='center', fontsize=10, bbox=dict(fc='white', ec='none'))
a.text(-71, 40, "vacuum wires' mount above,\nend wall open here", ha='center', fontsize=9)
a.annotate('pocket over tab', (81, 31), (81, 50), ha='center', color=BLUE, arrowprops=dict(arrowstyle='->', color=BLUE))
a.annotate('pocket over tab', (-90, 31), (-110, 50), ha='center', color=BLUE, arrowprops=dict(arrowstyle='->', color=BLUE))
dim(a, (-88, -60), (88, -60), '176 (22 holes)')
dim(a, (30, -126.1), (30, 25.9), '152 (19 holes)', (0, -30))
dim(a, (-98.7, 12), (98.7, 12), '197.4 inside')
dim(a, (128, -164.9), (128, 34.1), '199.0', (0, 0))
a.annotate('1.4 to the back wall', (86, -125), (128, -135), fontsize=10, ha='center', arrowprops=dict(arrowstyle='->'))
a.annotate('1.35 to the pocket', (80, 26.5), (128, 20), fontsize=10, ha='center', arrowprops=dict(arrowstyle='->'))
a.set(xlim=(-165, 165), ylim=(-172, 58), title='From above, front of the robot up. Blue: long bin. Grey: the robot (scan, front wall moved 2.8 forward)')
b = fig.add_subplot(g[1, :])
cut(b, scan, 'x', 84, GREY, 1.4, 2.8), cut(b, bin_, 'x', 84, BLUE, 1.8), cut(b, plate, 'x', 84, '#d63b2f', 1.2)
b.annotate('plate, flat on the floor', (-60, -25), (-60, 8), color='#d63b2f', ha='center', arrowprops=dict(arrowstyle='->', color='#d63b2f'))
b.annotate('corner post, 4 mm', (21.9, -12), (-10, 14), ha='center', arrowprops=dict(arrowstyle='->'))
b.annotate('back wall steeper below the lip', (-128, -24), (-140, 20), ha='center', arrowprops=dict(arrowstyle='->'))
b.set(xlim=(-172, 60), ylim=(-36, 46), title='From the side, cut through the right-hand row of posts (84 right of centre)')
for k, x, t in ((0, -86, 'Left pocket and tab, enlarged (cut at x = -86)'), (1, 78, 'Right pocket and tab (cut at x = 78)')):
    c = fig.add_subplot(g[2, k])
    cut(c, scan, 'x', x, GREY, 2, 2.8), cut(c, bin_, 'x', x, BLUE, 2.2)
    c.text(37, -14, 'robot', color='#555', ha='center'), c.text(21, -24.5, 'tray', color=BLUE)
    c.set(xlim=(17, 41), ylim=(-31, -9), title=t)
for c in fig.axes:
    c.set_aspect('equal'), c.grid(alpha=.25)
plt.tight_layout()
fig.savefig('cad/bin_long_plan.png', dpi=80)
