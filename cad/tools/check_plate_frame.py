# /// script
# dependencies = ["numpy", "trimesh", "shapely", "manifold3d", "scipy", "networkx"]
# ///
"""Check the plate frame (cad/scad/plate_frame.scad) against the robot's top.

    uv run cad/tools/check_plate_frame.py

Renders each of the three parts, then asserts: each is one watertight body
that fits the A1's 256 x 256 bed; its footprint is on the faceplate or the
button panel, 1.5 mm in from the outer edges, clear of the SPOT/CLEAN/DOCK
ring, the serial plug and the cable holes; above the 4 mm rails nothing is
in the cable channel; the parts don't overlap. Prints the lattice map (L, M,
R: island cells of each part; # channel; + a cell that would fit; . no room)
and the masses.
"""
import re, subprocess, sys, tempfile, pathlib
import numpy as np, trimesh
from shapely.geometry import Polygon, Point, box

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCAD = ROOT / "cad/scad/plate_frame.scad"
O = "/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD"
num = r"(-?[\d.]+)"
PARTS = ["left", "middle", "right"]

meshes, log = {}, ""
with tempfile.TemporaryDirectory() as d:
    for p in PARTS:
        stl = pathlib.Path(d) / f"{p}.stl"
        out = subprocess.run([O, "--backend=manifold", "-D", f'part="{p}"', "-o", str(stl), str(SCAD)],
                             capture_output=True, text=True).stderr
        if "WARNING" in out or "ERROR" in out:
            sys.exit(out)
        meshes[p], log = trimesh.load(stl), out

def echo_cells(name):
    return [(float(a), float(b)) for a, b in re.findall(rf"\[{num}, {num}\]", re.search(rf"cells_{name} = (\[.*?\]\])", log).group(1))]
cells = {p: echo_cells(p) for p in PARTS}
src = SCAD.read_text()
def pt(name): return tuple(map(float, re.search(rf"^{name}\s*=\s*\[{num}, {num}\]", src, re.M).groups()))
def val(name): return float(re.search(rf"^{name}\s*=\s*{num}", src, re.M).group(1))
outline = [tuple(map(float, p)) for p in re.findall(rf"\[{num}, {num}\]", (ROOT / "cad/scad/faceplate_data.scad").read_text())]

margin = 1.5
top = Polygon(outline).union(Point(0, 0).buffer(val("button_r") + 1, 256))   # faceplate + button panel (overlapping the seam)
from shapely.geometry import LineString
keep_low = top.buffer(-margin).difference(Point(0, 0).buffer(val("ring_r") + 5, 128))
holes = [(pt("serial_at"), val("serial_clear"), "serial plug (from the hole's centre)"),
         (pt("grommet_at"), val("grommet_d") / 2 + margin, "grommet"),
         (pt("left_hole_at"), val("left_hole_d") / 2 + margin, "left cable hole")]
for c, r, _ in holes[1:]:
    keep_low = keep_low.difference(Point(c).buffer(r, 128))
keep_low = keep_low.difference(Point(pt("serial_at")).buffer(12.5 / 2 + 1, 64))     # the plug itself
mid = [tuple(map(float, m)) for m in re.findall(rf"\[{num}, {num}\]", re.search(r"^channel = \[serial_at, (.*?), grommet_at\];", src, re.M).group(1))]
chan = LineString([pt("serial_at"), *mid, pt("grommet_at")]).buffer(val("channel_w") / 2, 64)
keep_in = keep_low.difference(Point(pt("serial_at")).buffer(val("serial_clear"), 128)).difference(chan)

ok = True
def check(cond, msg):
    global ok
    print(("ok    " if cond else "FAIL  ") + msg)
    ok &= bool(cond)

def footprint(mesh, z=2.0):   # a section (2: rails and islands, above the slot relief; 10: islands)
    f = Polygon()
    for loop in mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1]).discrete:
        f = f.symmetric_difference(Polygon(loop[:, :2]).buffer(0))
    return f

feet = {}
for p in PARTS:
    m = meshes[p]
    size = m.bounds[1] - m.bounds[0]
    check(len(m.split(only_watertight=False)) == 1 and m.is_watertight,
          f"{p}: one watertight body, {size[0]:.1f} x {size[1]:.1f} x {size[2]:.1f}, fits the bed: {max(size[:2]) <= 250}")
    ok &= max(size[:2]) <= 250
    feet[p] = footprint(m)
    out = feet[p].difference(keep_low).area
    check(out < 0.5, f"{p}: footprint on the faceplate or panel, clear of the buttons, plug and holes (outside: {out:.2f} mm²)")
    out = footprint(m, 10).difference(keep_in).area
    check(out < 0.5, f"{p}: islands clear of the cable channel and the plug (outside: {out:.2f} mm²)")
for a, b in [("left", "middle"), ("middle", "right")]:
    gap = feet[a].distance(feet[b])
    check(feet[a].intersection(feet[b]).area < 0.01 and gap > 0.2, f"{a} and {b} don't touch (gap {gap:.2f})")
allfeet = feet["left"].union(feet["middle"]).union(feet["right"])
high = footprint(meshes["right"], 10).union(footprint(meshes["middle"], 10))
print(f"      islands to the cable channel's edge: {high.distance(LineString([pt('serial_at'), *mid, pt('grommet_at')])) - val('channel_w') / 2:.1f} mm")
print(f"      to the ring's edge: {allfeet.distance(Point(0, 0)) - val('ring_r'):.1f} mm")
for c, r, n in holes:
    d = allfeet.distance(Point(c))
    print(f"      to the {n}: {d if 'centre' in n else d - (r - margin):.1f} mm")

u = 8
print("\n        x: " + "".join("|" if i == 0 else ("+" if i % 5 == 0 else " ") for i in range(-16, 17)))
mark = {(round(x / u), round(y / u)): p[0].upper() for p in PARTS for x, y in cells[p]}
for j in range(4, -18, -1):
    row = ""
    for i in range(-16, 17):
        fits = keep_in.contains(box(i * u - 3.8, j * u - 3.8, i * u + 3.8, j * u + 3.8))
        inch = chan.contains(Point(i * u, j * u))
        row += mark.get((i, j), "#" if inch else "+" if fits else ".")
    print(f"  y {j * u:5d}  {row}")
bad = [c for p in PARTS for c in cells[p] if not keep_in.contains(box(c[0] - 3.8, c[1] - 3.8, c[0] + 3.8, c[1] + 3.8))]
check(not bad, f"every cell fits ({bad})")

print()
for p in PARTS:
    v = meshes[p].volume / 1000
    print(f"{p:7s} {v:6.1f} cm³, about {v * 1.24 * 0.5:3.0f} g at 15 % infill, {len(cells[p])} pin holes")
sys.exit(0 if ok else 1)
