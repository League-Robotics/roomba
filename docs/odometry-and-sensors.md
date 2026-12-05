# Odometry, docking and sensors (minotaur, 2026-12-04)

Measured on the main playfield with AprilCam (`angst-4`, tag 70) as ground
truth. Tools are in `tools/`; all run on the Mac and drive through
`roomba-drive-server` on the Pi.

## Odometry

Encoder counts (packets 43/44), integrated as arcs:
`ds = (kR*dR + kL*dL)/2`, `dθ = (kR*dR - kL*dL)/B`.

| | kL mm/count | kR mm/count | B mm | heading error per move (RMS) |
|---|---|---|---|---|
| Nominal (π·72/508.8, 235) | 0.4446 | 0.4446 | 235.0 | 1.5–1.9° |
| Fitted, run 1 (11 moves) | 0.4407 | 0.4463 | 235.5 | 1.34° |
| **Fitted, run 2 (30 moves, 8 m)** | **0.4395** | **0.4419** | **234.6** | **0.97°** |

The left wheel runs about 0.5–1.3 % short of the right; overall scale is
about 1 % under nominal. Position error per move is about 1.2 cm either way,
mostly camera noise.

**Laps** (`tools/odom_laps.py`, 3 laps of a 60 × 30 cm rectangle, 5.6 m,
odometry never corrected): heading stays within 4.2° (under 1°/m, not
growing steadily). Position error is about 6 cm at every visit to x=+30 and
about 2 cm at x=-30, lap after lap: a fixed error tied to the place, which
points at the camera's calibration (`angst-4` reports it stale) rather than
at odometry. Re-run after the camera is recalibrated.

How to dial it in again (new wheels, new floor):

```
python3 tools/odom_test.py --reps 3 -o run.json        # ~3 min, centre of field
uv run --with numpy python tools/odom_fit.py run.json  # prints kL kR B
uv run --with numpy python tools/odom_laps.py --kL .. --kR .. --B ..
```

Notes:
- The encoders count in the *commanded* direction; pushing the robot by
  hand gives wrong counts.
- AprilCam headings wrap at 360°; the fit unwraps spins with the model.
- Error is dominated by heading. Fuse a heading source (camera, or a gyro on
  the Pi) before relying on long dead-reckoned runs.

## Docking

The dock sits at the -x edge of the field, facing +x. Seek Dock (OI 143,
`seek` in the drive server) took the robot from the field centre onto the
dock in 11.8 s; packet 34 bit 1 (Home Base) confirms it. Docked pose:
centre (-46.4, -2.7) cm, heading 183°: **a repeatable pose fix**. Drive off:
`safe`, then reverse.

**The vacuum fan came on during the seek** (the Create's own docking
behaviour) and stayed on after switching to Safe. The drive server now
switches the brushes and vacuum off at start, after `seek` and `safe`, and at
exit. `m MAIN SIDE VAC` (PWM -127..127; vacuum 0..127) drives them on
purpose, so those outputs can be repurposed: main and side brush are
reversible PWM motor drivers; vacuum is one-direction.

IR codes seen (packets 17 omni, 52 left, 53 right): 172 red+green buoy (on
the dock's centreline), 168 red only, 164 green only, 161 force field
(about 0.5 m and closer).

## Sensor survey

All of group 100 reads sensibly (`stationary`, on wood):

| Sensor | Packets | Reading |
|---|---|---|
| Cliff signals L FL FR R | 28–31 | 2810–2885 (floor present) |
| Light bump signals L FL CL CR FR R | 46–51 | 0–20 with nothing near |
| Bump / wheel drop | 7 | 0 |
| Battery | 22–26 | 14.9 V, 2535/2696 mAh; Pi draws about 270 mA |
| Wall signal | 27 | 2 |

**Bumpers** (`tools/wall_test.py`): left and right switches report the side
of contact correctly (head-on at -5° heading: left; at +45°: right).

**Light bumpers as range sensors**, head-on to the field's low dark wooden
border (white walls will read much higher):

| gap to wall | 29 cm | 21 cm | 15 cm | 11 cm | 8 cm | 6 cm | 4 cm |
|---|---|---|---|---|---|---|---|
| centre-left (CL) | 17 | 33 | 59 | 90 | 124 | 172 | 201 |
| front-left (FL) | 25 | 39 | 59 | 73 | 75 | 113 | 268 |

The "object seen" bits (packet 45) turn on at about 6 cm (centre) and 4 cm
(front). Useful for slowing before contact and for wall following within
about 15 cm; not a range finder beyond that. The side sensors (L, R) read up
to 400 from walls beside the robot.

## Shop loop round the workbench (2026-12-04)

`tools/shop_loop.py`: start under the floor camera (AprilCam `buzzkill-7`,
whose playfield is the x-drive shop frame: metres, +x north, +y west; tag 70
registered on the buzzkill daemon too), drive round the METAL/WOOD bench
(x-drive `pis/slam/shop_model/model.json`) east first, past corner cameras
`angst-1` (laundry corner) and `angst-6` (B-S, tag 7), and back.

First run: all the way round, 14.1 m in 124 s, 6 bumps (4 in the south
aisle with the bench on the right, 1 at the WELD corner, 1 at the end on
the SAW bench). Back under the floor camera, odometry was **64.5 cm and
21° off** (camera (0.00, -0.61) m, heading -67°; odometry (0.09, 0.03),
-46°). About 1.5°/m of heading drift, worse than on the playfield board
(under 1°/m): concrete with cracks, and every bump (back off, turn, re-aim)
adds slip that the encoders count as motion.

To get back under the camera reliably, odometry needs fixes along the way:
follow the bench edge with the right-side light bumpers (it is on the right
the whole way round), and reset heading and the cross-aisle coordinate from
the known edges at each bump; calibrating the corner cameras to the floor
would give position fixes at the two far corners.
