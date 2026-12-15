# Create 2 models and templates

Reference geometry for designing parts, downloaded 2026-12-14. All in mm
except `body/create_2.dae` (metres).

| Path | What | Source and licence |
|---|---|---|
| `bin/c2binbottom*` | Whole bin bottom, with a rear caster mount or without (`withoutcaster`) | iRobot, [Thingiverse 687854](https://www.thingiverse.com/thing:687854), CC BY-SA |
| `bin/c2caster{left,right}*`, `bin/c2withoutcaster{left,right}*` | The same in two halves, for small printers; `bplus` has the Pi B+ holes | same |
| `bin/c2binlatch.stl` | Bin latch, to go with a printed bin bottom | same |
| `bin/c600binbottomnocasterraspbplus.stl` | Bin bottom, no caster, Pi B+/2/3 B holes | iRobot, [MyMiniFactory 41832](https://www.myminifactory.com/object/3d-print-irobot-create-bin-for-arduino-with-raspberry-pi-a-b-or-2-41832); licence not recorded |
| `faceplate/create2-drill-template.pdf` | Faceplate outline and holes, 1:1. Print at 100 % | iRobot, [CreateDocs](https://github.com/iRobotSTEM/CreateDocs) |
| `faceplate/create2-faceplate-modification-tips.pdf` | How to drill it and fit 4-40 captive nuts | same |
| `body/create_2.dae` | Outer shell only (no bin bay); for clearance and looks, not fits | [AutonomyLab/create_robot](https://github.com/AutonomyLab/create_robot), BSD |

Use the `.stp` files for design work. The `[1` that Thingiverse put in the
file names is removed, and the `c600*.stp` copies, byte for byte the same as
the `c2*.stp` files, are left out.

## See it in 3D

```bash
cad/serve.sh        # prints http://127.0.0.1:8776/viewer/bin_bottom.html
```

Parts on, ghosted or off, explode, section, measure. The fit test is linked at
the top of the page. `cad/viewer-src/build.sh` rebuilds `viewer/` after a
model change; it follows the garage's
[3D Viewer Reference](http://robot-garage.home/cad-design-projects/3d-viewer).
`views.png` is the dimensioned four-view picture.

## Our own versions

[scad/bin_bottom.scad](scad/bin_bottom.scad) is a parametric rebuild of
iRobot's bin bottom (CC BY-SA, like the original). The dimensions that make it
fit are in one block; the standoffs, which are ours to change, in another.
With iRobot's standoffs, 95 % of its surface is within 0.05 mm of iRobot's
no-caster model; small fillets are left out.

| File | What | Bambu A1, 0.2 mm, PLA |
|---|---|---|
| `print/bin_fit_test.stl` | Top 9.5 mm only: outline, rear curve, six screws, two sockets | 36 g, 1 h 10, no supports |
| `print/bin_bottom_pi.stl` | Whole bin bottom with Pi 3 B standoffs (M2.5 into plastic) | 104 g, 3 h 27, no supports: the slicer would put them up the six screw recesses. The back slope underneath is 60° from vertical and prints without |
| `print/bin_latch.stl` | iRobot's latch (`bin/c2binlatch.stl`), turned to print the way it is installed. Holds the release button in once the vacuum module is out | 18.5 g, 1 h 20, supports on, from the plate only |

Print them as they load: the bin parts flat side down, the latch top up. The six screws enter from below; a
0.25 mm skin closes each recess so it bridges, so push the screw through it.
If screws or pegs are tight, raise `hole_comp` (0.1 adds 0.2 mm to diameters).
The fit test fitted the real top half (December 2026).

Rebuild (or open the file and use the Customizer):

```bash
O=/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD
$O --backend=manifold -D 'part="fit_test"' -o cad/print/bin_fit_test.stl cad/scad/bin_bottom.scad
$O --backend=manifold -o cad/print/bin_bottom_pi.stl cad/scad/bin_bottom.scad
```

`caster=true` adds iRobot's rear caster housing. In our files +x is the
robot's **right**, +y forward, +z up; iRobot's files below differ.

## Bin bottom, measured from the models

The bin files use the robot's own coordinates: origin at the robot's centre,
**+y up, +z forward, +x to the robot's left**. y = 0 is where the bin's top
and bottom halves meet, not the floor.

| | mm |
|---|---|
| Overall | 226.3 wide, 145 front to back, 29 high |
| Inside width | 200.5, narrowing to 185 at the rear (z = -110) |
| Inside depth on the centreline, no caster | 137 (z = -22.5 to -160), at y = -15 |
| Inside floor to the split | 26.5 |
| Caster housing (caster version) | takes up the middle of the bin behind z = -89 |
| Pi holes (`c600...raspbplus`) | x = -68, -19; z = -46.75, -104.75 (49 x 58) |

There is no model of the bin's top half, so the full inside height is not
known from here. Measure it on the robot. None of this has been test-fitted.

## Mounting points on top

Positions from the robot's centre, from the
[Open Interface spec](../docs/reference/create2-open-interface-2021.pdf),
pages 5 and 6.

- **Faceplate holes** (drill 4 mm, faceplate only): 89.24 to each side at
  44.45, 69.85 and 95.25 back; 111.47 to each side at 0 and 69.85 back.
- **Body screws under the faceplate** (side, fore-aft): (±30, +127),
  (±109, +88), (±76, +50.46), (±51.82, -66), (0, -78), (±113.5, -78). Can be
  replaced by #4-40 or M3 standoffs. Never drill the robot itself.
