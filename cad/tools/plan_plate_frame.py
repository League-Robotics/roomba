# /// script
# dependencies = ["matplotlib", "numpy", "trimesh", "shapely", "scipy", "networkx"]
# ///
"""Labelled plan of the plate frame under each panel arrangement.

    uv run cad/tools/plan_plate_frame.py      # -> cad/plate_frame_plan.png

Renders the three parts from plate_frame.scad and draws their sections (rails
at 2 mm, islands at 10 mm), the pin holes from OpenSCAD's echo, and the
robot's top, so the picture is always the model.
"""
import re, subprocess, pathlib, tempfile, math
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, Wedge, Polygon as MPoly
import trimesh
from shapely.geometry import Polygon, LineString

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCAD = ROOT / "cad/scad/plate_frame.scad"
O = "/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD"
num = r"(-?[\d.]+)"
PARTS = {"left": "#d9c58f", "middle": "#8fb0d6", "right": "#d9c58f"}

meshes = {}
with tempfile.TemporaryDirectory() as d:
    for p in PARTS:
        log = subprocess.run([O, "--backend=manifold", "-D", f'part="{p}"', "-o", f"{d}/{p}.stl", str(SCAD)],
                             capture_output=True, text=True, check=True).stderr
        meshes[p] = trimesh.load(f"{d}/{p}.stl")
cells = {p: [(float(a), float(b)) for a, b in re.findall(rf"\[{num}, {num}\]", re.search(rf"cells_{p} = (\[.*?\]\])", log).group(1))] for p in PARTS}
links = [(float(x), float(y)) for _, x, y in re.findall(rf"\[{num}, {num}, {num}\]", re.search(r"ECHO: links = (\[.*\])", log).group(1))]

src = SCAD.read_text()
def pt(name): return tuple(map(float, re.search(rf"^{name}\s*=\s*\[{num}, {num}\]", src, re.M).groups()))
def val(name): return float(re.search(rf"^{name}\s*=\s*{num}", src, re.M).group(1))
def pts(name): return [tuple(map(float, m)) for m in re.findall(rf"\[\s*{num}, {num}\]", re.search(rf"^{name} = (\[.*?\]\]);", src, re.M | re.S).group(1))]
marks, body = pts("marks"), pts("body_screws")
mid = [tuple(map(float, m)) for m in re.findall(rf"\[{num}, {num}\]", re.search(r"^channel = \[serial_at, (.*?), grommet_at\];", src, re.M).group(1))]
chan = LineString([pt("serial_at"), *mid, pt("grommet_at")]).buffer(val("channel_w") / 2, 32)
outline = [tuple(map(float, p)) for p in re.findall(rf"\[{num}, {num}\]", (ROOT / "cad/scad/faceplate_data.scad").read_text())]
left_hole, left_d = pt("left_hole_at"), val("left_hole_d")
ring_r, slot_x = val("ring_r"), val("slot_x")
u, front = 8, val("plate_front")

def section(mesh, z):
    f = Polygon()
    for loop in mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1]).discrete:
        f = f.symmetric_difference(Polygon(loop[:, :2]).buffer(0))
    return f
def draw(ax, poly, **kw):   # polygons with their holes
    from matplotlib.path import Path
    from matplotlib.patches import PathPatch
    for g in getattr(poly, "geoms", [poly]):
        rings = [g.exterior, *g.interiors]
        verts = [c for r in rings for c in r.coords]
        codes = [c for r in rings for c in [Path.MOVETO] + [Path.LINETO] * (len(r.coords) - 1)]
        ax.add_patch(PathPatch(Path(verts, codes), **kw))
low = {p: section(m, 2.0) for p, m in meshes.items()}
high = {p: section(m, 10.0) for p, m in meshes.items()}

def panel(x0, x1, y0, y1):   # hole-centre span -> (edge rectangle, hole set)
    return (x0 - 4, y1 - 4, x1 - x0 + 8, y0 - y1 + 8), {(x, y) for x in range(int(x0), int(x1) + 1, u) for y in range(int(y1), int(y0) + 1, u)}
configs = [
    ("Three panels, 33 × 19", [panel(-128, -48, front - 4, front - 148), panel(-40, 40, front - 4, front - 148), panel(48, 128, front - 4, front - 148)]),
    ("One panel, middle", [panel(-40, 40, front - 4, front - 148)]),
    ("One panel sideways, front", [panel(-72, 72, front - 4, front - 84)]),
    ("One panel sideways, rear", [panel(-72, 72, -48, -128)]),
]

fig, axs = plt.subplots(2, 2, figsize=(16, 13.5))
for ax, (title, panels) in zip(axs.flat, configs):
    ax.add_patch(MPoly(outline, closed=True, fc="#dcebb8", ec="#6c8a2a", lw=1))
    ax.add_patch(Circle((0, 0), val("button_r"), fc="#555", ec="#333", lw=0.8))
    ax.add_patch(Circle((0, 0), ring_r, fc="#c4c7ca", ec="#333"))
    a0 = math.degrees(math.asin(slot_x / 65))
    for c in (-90, 90):
        ax.add_patch(Wedge((0, 0), 65, c - a0, c + a0, width=12, fc="#9a9da0", ec="#333", lw=0.6))
    draw(ax, chan, fc="#f6c9a8", ec="#e8743b", lw=1, ls="--", alpha=0.8)
    ax.add_patch(Circle(pt("serial_at"), val("serial_hole_d") / 2, fc="white", ec="k", lw=0.8))
    ax.add_patch(Circle(pt("grommet_at"), val("grommet_d") / 2, fc="#333", ec="k"))
    ax.add_patch(Circle(pt("grommet_at"), 9.5, fc="white", ec="k"))
    ax.add_patch(Circle(left_hole, left_d / 2, fc="white", ec="k", lw=0.8))
    for p, col in PARTS.items():
        draw(ax, low[p], fc=col, ec="#6d6250", lw=0.6, alpha=0.55)     # rails, 4 high
        draw(ax, high[p], fc=col, ec="#4a4232", lw=0.9)                # islands, 20 high
    holes = set().union(*(h for _, h in panels))
    pinned = 0
    for p in PARTS:
        for x, y in cells[p]:
            on = (round(x), round(y)) in holes
            pinned += on
            ax.add_patch(Circle((x, y), 2.4, fc="#d62f2f" if on else "white", ec="#555", lw=0.5))
    for m in marks + body:
        used = math.hypot(m[0] - left_hole[0], m[1] - left_hole[1]) > left_d / 2 + 4
        ax.plot(*m, "+" if used else "x", color="#1f6fd1" if used else "#999", ms=11, mew=2)
    for l in links:
        ax.plot([l[0] - 6, l[0] + 6], [l[1], l[1]], color="#1f6fd1", lw=3, solid_capstyle="butt")
    for (rx, ry, w, h) in (r for r, _ in panels):
        ax.add_patch(Rectangle((rx, ry), w, h, fc="none", ec="#e0a800", lw=2.2))
    ax.axhline(0, color="#aaa", lw=0.6, ls="-."); ax.axvline(0, color="#aaa", lw=0.6, ls="-.")
    ax.set_title(f"{title}: {pinned} frame holes under the panel{'s' if len(panels) > 1 else ''}", fontsize=13)
    ax.set_xlim(-150, 150); ax.set_ylim(-160, 90); ax.set_aspect("equal")
    ax.set_xticks(range(-144, 145, 24)); ax.set_yticks(range(-144, 81, 24)); ax.grid(True, lw=0.3)
    ax.text(0, 84, "FRONT", ha="center", fontsize=10, color="#555")
    ax.text(100, -14, "serial", fontsize=8, ha="center"); ax.text(46.5, -122, "grommet", fontsize=8, ha="center")
    ax.text(left_hole[0], -118, "cable hole", fontsize=8, ha="center")
fig.suptitle("Plate frame in three parts, from above (mm, robot centre at 0,0, +x the robot's right).  Solid: 20 mm islands with pin holes (red if under a panel); pale: 4 mm rails.\n"
             "Tan: side parts, blue: middle.  Blue bars: 2L pins joining the parts.  Blue +: #4 screw up from below (9 drill marks, 3 over the body bosses); grey ×: mark cut by the cable hole.\n"
             "Orange: the cable channel, open from above.  Yellow: panel edges.  Grey: button panel, SPOT/CLEAN/DOCK ring, SCHEDULE/CLOCK (relieved underneath)", fontsize=11.5)
fig.tight_layout(rect=(0, 0, 1, 0.93))
out = ROOT / "cad/plate_frame_plan.png"
fig.savefig(out, dpi=90)
print(out)
