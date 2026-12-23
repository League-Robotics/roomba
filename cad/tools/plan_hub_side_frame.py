"""Dimensioned picture of the hub side frame: cad/hub_side_frame_plan.png (from above, and from the end).

uv run --python 3.12 --with trimesh,numpy,scipy,networkx,shapely,matplotlib python cad/tools/plan_hub_side_frame.py
(after cad/viewer-src/build.sh hub_side_frame)
"""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import trimesh
from matplotlib.collections import LineCollection

D = 'cad/viewer-src/stl/hub_side_frame/'
frame, sheet, body = (trimesh.load(D + n + '.stl') for n in ('hub_side_frame', 'hub_sheet', 'hub_body'))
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


fig, (a, b) = plt.subplots(1, 2, figsize=(16, 9), gridspec_kw=dict(width_ratios=[1, 1]))
# from above: the plate cut through the tabs, and the hub's sheet and body cut higher up
cut(a, frame, 2, 4.1, BLUE, 1.6)
cut(a, frame, 2, 0.3, BLUE, 0.6)
cut(a, sheet, 2, 20, GREY, 1.4)
cut(a, body, 2, 20, GREY, 1.4)
dim(a, (-35.8, -46), (35.8, -46), '71.6 (9 holes)')
dim(a, (-46, -39.6), (-46, 0), '39.6\n(5 holes)', (-8, 0))
dim(a, (-20, 9), (0, 9), '20')
dim(a, (0, 9), (20, 9), '20')
dim(a, (46, 0), (46, 5), 'tab 5', (8, 0))
a.text(0, -31, "grey: the hub's body, standing on the plate\n(66 × 25 is a guess)", ha='center', fontsize=9, color=GREY,
       bbox=dict(fc='white', ec='none', pad=1))
a.text(-41, -12, 'ports', ha='center', fontsize=11, color=RED)
a.text(41, -12, 'ports', ha='center', fontsize=11, color=RED)
a.text(0, 14, "the hub's sheet, against the plate's edge", ha='center', fontsize=9, color=GREY)
a.set_xlim(-62, 62); a.set_ylim(-54, 22)
a.set_title('From above. Slots measured by Eric (2026-11-05): 10 × 3.6, 20 apart, rows 80 apart')
# from the end: cut through the middle tab (x = 0)
cut(b, frame, 0, 0, BLUE, 1.6)
cut(b, sheet, 0, 0, GREY, 1.2)
cut(b, sheet, 0, 10, GREY, 0.6)
cut(b, body, 0, 10, GREY, 1.0)
dim(b, (-46, 0), (-46, 7.6), '7.6', (-5, 0))
dim(b, (9, 0), (9, 4.1), "4.1 to the tabs' middle (from guesses)", (25, 0))
dim(b, (16, 0.8), (16, 7.6), "ear 6.8 (guess)", (14, 6))
dim(b, (0, -5), (5, -5), 'tab 5: 3 beyond the sheet, to melt down', (30, 0))
b.text(-12, 46, "hub's body:\nits end rests on\nthe plate's top", ha='center', fontsize=11, color=GREY)
b.text(22, 60, 'the high row of slots,\n80 up, is not used', ha='center', fontsize=9, color=GREY)
b.set_xlim(-52, 62); b.set_ylim(-10, 94)
b.set_title('From the end, cut through the middle tab (x = 0)')
for x in (a, b):
    x.set_aspect('equal'); x.grid(alpha=0.25); x.set_xlabel('mm')
fig.suptitle('Hub side frame for the Waveshare USB hub: third draft 2026-12-21, not printed', fontsize=13)
fig.tight_layout()
fig.savefig('cad/hub_side_frame_plan.png', dpi=110)
