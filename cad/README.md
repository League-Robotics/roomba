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

## Scan of the bin bay

Eric's scan of the robot's underside (2026-12-16), cleaning head out, bin out.

![Plan and side view of the bay](bin_bay_plan.png)

| File | What |
|---|---|
| `scans/create2_bin_bay_clean_20261216_mm_900k.stl` | The scan, in the scanner's frame, cut down from 2.4 M to 900,000 triangles (45 MB), within 0.4 mm of the original. The original is 119 MB, over GitHub's 100 MB file limit, so it is not in the repo |
| `scans/bin_bay_robot_frame.stl` | In our robot frame, cut down to 200,000 triangles. `tools/align_bay_scan.py` makes it and prints the sizes |

Ahead of our bin's front wall the old cleaning-head space is free: 51.9 to the
front wall, 204.5 wide at the narrowest, 49.1 from the chassis bottom to the
roof. It opens straight into the bin bay at the same width. Something hangs 18
from the roof at the robot's left front (about x -85 to -57, y -1 to the wall),
and two tabs stick out 4 low on the front wall. Positions front to back are good
to 1 to 2 mm: they rest on where the bin seats, not on a measurement.

Viewer: `http://127.0.0.1:8776/viewer/bin_bay.html`
(`viewer-src/build.sh bin_bay`); picture: `tools/plan_bin_bay.py`.

## Add-on tray (first draft, not printed)

![From above, side view, hook and pocket](bin_addon_plan.png)

`print/bin_addon.stl`, `part="addon"` in [scad/bin_bottom.scad](scad/bin_bottom.scad).
A small tray that fills the cleaning-head space and hooks onto a bin bottom
already printed, so those needn't be reprinted (Eric, 2026-12-16). For an OTOS
sensor or extra batteries; no mounts yet.

- Two hooks drop into openings in the bin's front wall and rest on their sills.
  The middle opening and half the right one stay free for cables.
- Two M3 holes in the back wall, to bolt it on for good: they guide the drill
  through the bin's wall. Or glue the walls together.
- Two pockets in the far wall go over the robot's two tabs, so that end can't drop.
- The far wall is open where the vacuum wires hang; they stay.

Print flat side down, supports on, from the plate only (for the hooks). If the
bin no longer latches with it on, lower `end_y`; if the tabs miss the pockets,
change `tab_z`.

First print (end wall at 29.6), taped tight to a bin and seated: 3.5 mm gap to
the ridge on the bay's front wall (Eric, 2026-12-18; his first, looser number
was 4). Second draft (2026-12-18, not printed): the end wall is 2.8 longer
(`end_y`), which keeps the 0.7 from the ridge that the first print had by the
scan; a toe 1.1 high at the bottom edge goes 1.7 further (`toe_y`) to close the
gap seen from below, and stays below the chassis. The pockets moved 2.8 with
the wall. So the scan's front wall is taken as 2.8 too far back (`bay_fix`).

## Long bin (third draft; the second was printed 2026-12-18)

![Plan, side view and the two pockets](bin_long_plan.png)

`print/bin_bottom_long.stl`, `long=true`: the same space as part of one tray,
226 × 199. Two LEGO 11 × 19 plates side by side, turned so the 19 runs front to
back (Eric, 2026-12-18): 176 × 152 together, flat on the floor. With iRobot's
back wall their rear corners would be 9 mm inside it, so below the lip the long
bin's back wall is steeper (Eric: "change the slope"): the floor's rear edge is
at radius 155 instead of 143.55 (`long_floor_r`, our pick), which leaves 1.4
at the corners and 1.35 to the tab pockets. The short bins keep iRobot's wall.
Twelve posts, six per plate: the corners, and at mid-length one hole in from
each long edge. The edge hole there is a sideways one and takes no post (Eric,
2026-12-18, found on the first print, which had them on the edge). Ø4
instead of 4.5 so plates go on more easily (Eric, 2026-12-18). No rib: the
plates lie where it was.

`tools/check_long_bin.py` checks both against the scan, seated and on the way
in. `tools/plan_addon.py` and `tools/plan_long_bin.py` draw the pictures.
Viewers: `http://127.0.0.1:8776/viewer/bin_addon.html`, `.../bin_long.html`.

```bash
$O --backend=manifold -D 'part="addon"' -o cad/print/bin_addon.stl cad/scad/bin_bottom.scad
$O --backend=manifold -D long=true -D 'electronics="lego"' -o cad/print/bin_bottom_long.stl cad/scad/bin_bottom.scad
```

## Plate frame (third draft, not printed)

[scad/plate_frame.scad](scad/plate_frame.scad): three printed parts (left,
middle, right) joined by 2L pins, that hold LEGO 11 × 19 panels (39369) on
2L pins: 20 mm islands with pin holes, joined by 4 mm rails.
Viewer: `http://127.0.0.1:8776/viewer/plate_frame.html`; plan of the four
panel arrangements: `http://127.0.0.1:8776/cad/plate_frame_plan.png`.

What Eric asked for (2026-12-15), in order: three panels side by side, the
19 side along the robot (33 × 19 holes), reaching just past the centre to the
CLEAN button; or one panel in the middle; or one turned sideways in the
middle. Panels' underside 20 up (he said 15 first). Screws up from under the
faceplate through the drill marks, all the same, so the parts print flat.
Room for the serial cable. Then: the button panel is flat, so cross it,
keeping off the SPOT/CLEAN/DOCK ring (over SCHEDULE/CLOCK is fine); three
parts pinned together; screws also over the robot's three body bosses behind
SCHEDULE/CLOCK. Then: a completely clear cable channel, open from above, so
the plug can be pushed down the grommet when the bin comes out; about 30 % of
the holes, in islands at the panels' ends joined by rails about 4 high.

Rejected the same day: heat-set rivets; one piece kept off the button panel
(the middle panel almost unsupported); screws down from above into the body
bosses (Eric meant only another screw spot); full-height beams everywhere
with arches for the cable (the plug could not get out).

- 80 pin holes (the second draft had 206) in islands under the front and
  rear ends of every arrangement: 80 under three panels, 20 under the middle
  one, 37 sideways at the front, 22 sideways at the rear.
- The parts meet at x = ±52. Four horizontal 2L pins join each side to the
  middle, through the joint islands 6 mm up.
- 12 screws, all #4 × 3/8 self-tapping (Eric's; 0.12 in across the threads)
  up from under the faceplate into Ø2.5 pilots 10 deep: 9 drill marks (the
  tenth, (-89.24, -95.25), is cut by the existing left cable hole) and 3
  over the body bosses at (±51.82, -66) and (0, -78) (spec p. 6). Drill the
  faceplate 9/64 in. Mark positions are the Open Interface spec's: Eric
  measured the outer marks at y = 0 as 223 apart (spec 222.94); the PDF
  template is drawn 0.8 % small.
- Cable channel 17 wide (plug Ø12.5) from the serial hole back along x = 75
  and across to the grommet. Nothing over 4 mm crosses it. The plug stands 13
  (Eric), so it clears a rail under the 20 mm panels.
- The middle crosses the button panel behind the ring, 5 clear of it (r 28),
  cut back 1.5 underneath over SCHEDULE/CLOCK. The panel is taken as flush.
- Grommet (46.5, -100.4), left hole (-75.4, -97.8), the ring and the
  SCHEDULE/CLOCK slot (r 53 to 65, |x| < 35) come from the Cabledeck photo
  fitted to the printed drill marks (±1; ±2 on the panel, which stands proud).
- Panels' front edge at y = +12 (front row of holes at y = 8).
- Left 64 × 104, middle 113 × 136, right 64 × 112, 20 high: about 18 g,
  24 g and 18 g. Each fits the A1 bed flat, no supports.
  `print/plate_frame_{left,middle,right}.stl`.

[tools/faceplate_from_template.py](tools/faceplate_from_template.py) makes
`scad/faceplate_data.scad` (the outline) from the drill template.
[tools/check_plate_frame.py](tools/check_plate_frame.py) checks the parts
(each one body that fits the bed; on the faceplate or panel, clear of the
buttons and holes; islands out of the cable channel; not touching each other) and prints the lattice map.
[tools/plan_plate_frame.py](tools/plan_plate_frame.py) draws the plan.
`viewer-src/build.sh` also writes the print files. It needs cad-cam-models
(`proj/CAD/gears`) beside `robot-projects` for the LEGO fits and the panel
model.

## Hub frame (first draft, printed, not yet tried on the hub)

![From above and from the side](hub_frame_plan.png)

[scad/hub_frame.scad](scad/hub_frame.scad), `print/hub_frame.stl`: a LEGO
frame the Waveshare USB hub is riveted to, so the hub pins onto a LEGO plate.
Viewer: `http://127.0.0.1:8776/viewer/hub_frame.html`
(`viewer-src/build.sh hub_frame`); picture: `tools/plan_hub_frame.py`.

What Eric asked for (2026-12-18): three LEGO beams joined by thin connections
(2 or 4 high, about three), not a full plate; "9 by whatever". The outer beams
go under the hub's two slotted rails, flat on top, with oval tabs up through
the slots that he melts down.

- **Measured by Eric** (2026-11-05, for the Carvera's USB hub rack,
  `carvera/design/usb-hub-rack`): six obround slots 10 × 3.6, 20 apart along
  a row, the two rows 80 apart; the hub's sheet about 2 thick (his estimate).
- 80 is ten LEGO units, so the outer beams are rows 1 and 11: 9 × 11 holes,
  71.6 × 87.6, beams 7.6 high.
- **Our picks:** three connections 4 high and one cell wide at x = −32, 0, 32,
  on the underside so the part prints flat with the tabs up. Tabs 9.6 × 3.2
  (0.2 clear each side, as the Carvera rack's hooks), 5 tall: 3 above the
  sheet to melt. Pin holes: all nine in the middle beam, and only the end
  cells of the outer beams (`outer_hole_cols`), so no hole is near a tab.
- **Guessed:** the hub's outline (63 × 86.6 sheet, 66 × 73 × 25 body), from
  the photo used for the Carvera rack. Only for the viewer.
- Print as it stands, no supports.
- **Printed 2026-12-18** on verlet: Generic PLA, 0.20 mm Standard, yellow,
  48 min, 13.2 g. Not yet tried on the hub.

## Hub side frame (third draft, printed, not yet tried on the hub)

![From above and from the end](hub_side_frame_plan.png)

[scad/hub_side_frame.scad](scad/hub_side_frame.scad),
`print/hub_side_frame.stl`: a LEGO plate with three tabs on one 7.6 edge. The
Waveshare USB hub stands on end on the plate, the ear of its sheet hanging
down that edge over the tabs.
Viewer: `http://127.0.0.1:8776/viewer/hub_side_frame.html`
(`viewer-src/build.sh hub_side_frame`); picture:
`tools/plan_hub_side_frame.py`.

What Eric asked for (2026-12-21): "another one, which mounts on the side, and
has LEGO pin holes." Of the first draft: "the mount tabs are up and down, not
on the sides. You are basically making a LEGO plate with three mounting tabs
on the 7.6 mm side. The ports need to be on the sides, you have them on the
top and bottom." Of the second: "rotate the hub so its body is over the plate,
the tab is hanging off the side, and the body of the hub is resting on the top
of the plate."

- **So:** the plate lies flat and pins down. The hub stands on it, its body's
  end face on the plate's top. Its sheet stands against the plate's edge; the
  sheet's ear, longer than the body, hangs down the edge, and its three slots
  go over the three tabs. The high row of slots is not used. The ports are on
  the hub's two long faces, which face left and right.
- **Measured by Eric** (2026-11-05): the slots, as for the hub frame.
- **Our picks:** plate 9 × 5 holes, 71.6 × 39.6 × 7.6, 38 pin holes: every
  cell but the seven beside the tabs. Tabs 9.6 × 3.2, 5 long.
- **Guessed, and it matters:** the tabs are 4.1 above the plate's underside,
  3.5 below its top. That comes from two guesses: the sheet 86.6 long against
  a body 73 (an ear of 6.8), and the slots' middle 3.3 from the sheet's end.
  Measure from the body's end face to the middle of the slots before printing;
  it must be between 2.4 and 5.2 for the tabs to stay within the edge.
- Print standing on the back edge, tabs up; no supports. The corners are
  square so that edge sits flat on the bed. The long way goes along y, the
  way an A1's bed moves, with a 5 brim.
- **Printed 2026-12-21** on catmull: Generic PLA, 0.20 mm Standard, green,
  5 brim, 1 h 7 min, 13.6 g, before the body-to-slots distance was measured.
  Not yet tried on the hub.
- **Rejected (2026-12-21):** the first draft, an upright wall 11 × 11 with a
  foot, slot rows left and right (ports up and down). The second, this plate
  with the hub's body out beyond the edge and off the plate.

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
