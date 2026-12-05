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

### What the bench looks like to the sensors

The bench faces do not show to the light bumpers: driving along the north
face 5-15 cm away, every light signal stayed at 10 or below
(`tools/bench_probe.py`); they are dark and absorb the IR. The bumper does
find them: a slow touch test put the north face at x = -1.18 m (map -1.19).
So the bench can only be sensed by touching it.

### Touch following (`tools/bench_follow.py`): did not work

Steering slightly into the face so the robot touched it every few tens of
cm, each touch resetting the cross-aisle coordinate. In practice it bumped
over and over at the same places (each bump turned it a little, the next
push turned it back), and got stuck at the bench's NW corner.

### Straight lines and deliberate taps (`tools/bench_loop.py`): works

Each side is a straight line 20 cm clear of the face at 200 mm/s on
odometry. Twice per side the robot stops, turns 45 deg toward the face,
creeps in at 80 mm/s until the bumper touches (up to 70 cm of creep), and
backs out the same way. A touch puts the centre one bumper radius (17.3 cm)
from a face that is in the map, so it resets the cross-side coordinate; the
drift between two touches of one face gives odometry's heading error,
which is corrected. An unplanned bench bump counts as a touch too, and the
robot turns a full 45 deg away (turning only 20 deg left it pushing back
into the bench). Back under the floor camera, the camera drove the last
stretch home.

| run | taps | other bumps | time | odometry error at home |
|---|---|---|---|---|
| 10 cm clear, 30 deg taps, max 40 cm creep | 7 (2 missed) | stream froze at the NW corner | - | - |
| resumed from the west face by hand | 2 | 53 (20 deg turn-away) | 149 s | 85 cm, 49 deg |
| 20 cm clear, 45 deg taps, max 45 cm creep | 6 (4 missed) | 1 | 205 s | **21 cm, 12 deg** (then 1 cm by camera) |
| as above, max 70 cm creep | 5, none missed | 1 | stream stopped on the south side | - |

The misses in the third run were margin: 45 cm of creep at 45 deg reaches
32 cm across, and the line is 20 cm out, so odometry only had 3.5 cm of
slack. With 70 cm of creep every tap landed; the first taps found odometry
3-13 cm off across the side, and heading corrections were 1-2 deg on the
first two sides.

The stream from the robot stopped twice in mid-run. It was not the battery:
the Pi's Wi-Fi had power saving on, the access point dropped it as inactive
(reason 4) about every 5 minutes, and one drop during a run took 25 minutes
to recover, taking the ssh link to the drive server with it. The playbook
now turns Wi-Fi power saving off (NetworkManager `wifi.powersave = 2`).
`bench_loop.py` also stops when no encoder frame has arrived for 0.5 s
instead of driving on a frozen pose.

The shop cameras have since been taken down. Next: start from a known
pose found by touch (for example square up on tag 5's face) instead of the
floor camera, and finish on odometry and taps alone.
