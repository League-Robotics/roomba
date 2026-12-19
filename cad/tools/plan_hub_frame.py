"""Dimensioned picture of the hub frame: cad/hub_frame_plan.png (from above, and a cut along y through x = 20).

uv run --python 3.12 --with trimesh,numpy,scipy,networkx,shapely,matplotlib python cad/tools/plan_hub_frame.py
(after cad/viewer-src/build.sh hub_frame)
"""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import trimesh
from matplotlib.collections import LineCollection

D = 'cad/viewer-src/stl/hub_frame/'
frame, sheet = (trimesh.load(D + n + '.stl') for n in ('hub_frame', 'hub_sheet'))
BLUE, GREY, RED = '#1d5fa8', '#777', '#b3261e'


def cut(a, mesh, axis, at, color, lw):
    i, j = {0: (1, 2), 2: (0, 1)}[axis]
    n = [0, 0, 0]
    n[axis] = 1
    s = trimesh.intersections.mesh_plane(mesh, n, [at * k for k in n])
    if len(s):
        a.add_collection(LineCollection(s[:, :, [i, j]], colors=color, linewidths=lw))


def dim(a, p, q, text, off=(0, 0)):
    a.annotate('', p, q, arrowprops=dict(arrowstyle='<->', color=RED, lw=1.2))
    a.text((p[0] + q[0]) / 2 + off[0], (p[1] + q[1]) / 2 + off[1], text, color=RED, fontsize=10,
           ha='center', va='center', bbox=dict(fc='white', ec='none', pad=1))


fig, (a, b) = plt.subplots(1, 2, figsize=(16, 9), gridspec_kw=dict(width_ratios=[1, 1.1]))
# from above: the frame at three heights (beams' top face, connections, tabs) and the hub's sheet
for z, lw in ((2, 0.8), (7.0, 1.6), (9, 1.6)):
    cut(a, frame, 2, z, BLUE, lw)
cut(a, sheet, 2, 8.6, GREY, 1.0)
dim(a, (-20, 52), (0, 52), '20')
dim(a, (0, 52), (20, 52), '20')
dim(a, (-12, -40), (-12, 40), '80 = 10 units', (0, 14))
dim(a, (-35.8, -52), (35.8, -52), '71.6 (9 holes)')
dim(a, (44, -43.8), (44, 43.8), '87.6\n(11 rows)', (7, 0))
dim(a, (15.2, 33), (24.8, 33), 'tab 9.6 × 3.2', (0, -4))
a.text(0, 22, 'connections, 4 high,\non the underside', ha='center', fontsize=9, color=BLUE)
a.text(0, -7.5, 'middle beam: 9 pin holes', ha='center', fontsize=9, color=BLUE)
a.text(-32, 46.5, 'pin hole at\neach corner', ha='center', fontsize=9, color=BLUE)
a.text(16, -22, "grey: the hub's sheet\n(63 × 86.6 is a guess)", ha='center', fontsize=9, color=GREY)
a.set_xlim(-60, 62); a.set_ylim(-60, 60)
a.set_title('From above. Slots measured by Eric (2026-11-05): 10 × 3.6, 20 apart, rows 80 apart')
# side: cut through a tab at x = 20
cut(b, frame, 0, 20, BLUE, 1.6)
cut(b, frame, 0, 0, BLUE, 0.6)
cut(b, sheet, 0, 20, GREY, 1.2)
dim(b, (-50, 0), (-50, 7.6), '7.6', (-5, 0))
dim(b, (-20, 0), (-20, 4), '4', (-3, 0))
dim(b, (50, 7.6), (50, 12.6), 'tab 5', (7, 0))
dim(b, (15, 7.6), (15, 9.6), 'sheet 2 (estimate)', (0, 4))
b.text(40, 15.5, '3 above the sheet\nto melt down', ha='center', fontsize=9, color=RED)
b.text(0, -4, 'thin lines: cut through the middle (x = 0), the connection and a pin hole', ha='center', fontsize=9, color=BLUE)
b.set_xlim(-62, 62); b.set_ylim(-10, 22)
b.set_title('From the side, cut through a tab (x = 20). The hub lies on all three beams')
for x in (a, b):
    x.set_aspect('equal'); x.grid(alpha=0.25); x.set_xlabel('mm')
fig.suptitle('Hub frame for the Waveshare USB hub: first draft 2026-12-18, not printed', fontsize=13)
fig.tight_layout()
fig.savefig('cad/hub_frame_plan.png', dpi=110)
