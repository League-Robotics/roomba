# minotaur (Pi: kjarr)

The first Roomba robot. iRobot Create 2 with the Archie Systems interface
board ([notes](roomba-raspberry-interface-board.md)); Raspberry Pi 3 Model B
`kjarr`, 192.168.4.158, also answering as `minotaur` 192.168.4.108.

## AprilCam tag

| | |
|---|---|
| Tag | AprilTag 70 (36h11), on the robot's **left** side |
| Camera | `angst-4` (main playfield); registered on the angst daemon |
| Mount | `x=0.2 y=9.6 z=7.62 yaw=-90deg` (cm; robot frame, +x forward, +y left) |

```
aprilcam -d angst.home tags mount register apriltag 70 --x 0.2 --y 9.6 --z 7.62 --yaw-deg -90
```

How it was measured (2026-12-04). Height 3 in, given. The rest from driving:

- **Front/side:** drove forward 15 cm; the motion went at 116 deg while the
  reported heading was 117-120 deg, so the tag is on the left and yaw -90 is
  right.
- **Offset:** `tools/spin_test.py` spins the robot two full turns and fits
  how the reported centre wanders. With `y=8.3` (from an earlier 8-stop fit
  over only about 170 deg) the centre wandered 1.9 cm (clockwise) and 1.5 cm
  (counter-clockwise); both directions put the tag about 1.3 cm farther out.
  With `x=0.2 y=9.6` two turns stay within 0.8 cm (0.5 cm RMS), leftover
  error under 0.1 cm. (A first image-only estimate, `y=10.9`, came from a
  rim circle fit, which the raised rim skews.)

To recheck after the tag is moved or re-stuck:

```
cd tools && uv run --with numpy python spin_test.py --turns 2
```

Add the printed `e` to the registered x and y.

## Serial link

Works: `/dev/serial0` (PL011 on GPIO14/15; Bluetooth off it, no serial
console, see `ansible/playbooks/site.yml`), 115200 8N1, iRobot Create 2 Open
Interface. GPIO22/23/24 need no driving (left as inputs, held low by the
board).

**The robot sleeps.** On 2026-12-04 nothing answered until Clean was
pressed; after that, Start (128) got a reply right away. A Create 2 in
Passive mode on battery sleeps after about 5 minutes. Waking it from the Pi
needs a BRC pulse. With the robot asleep (2026-12-15), pulling each of GPIO4-13
and 16-27 low for 0.6 s with the Pi's internal pull-downs did not wake it.
That pull is probably too weak for the board's buffer inputs, so the BRC pin is
still unknown (GPIO22-24 may be buffer enables). Three-pulse baud tests on
2026-12-16 also found nothing, but they only count within 2 s of power-on.

**So it is kept from sleeping (2026-12-16).** On the dock it stayed awake
overnight by itself. Off the dock `roomba-eyes` touches Safe mode once a minute
while the wheels are still, down to 25 % battery. Tested: 12 minutes idle off the
dock, awake throughout. `tools/undock.py` backs it off the dock (Full mode) and
`tools/dock.py` puts it back, so nobody needs to press Clean.

First readings: battery 15.28 V, 2657/2696 mAh, -266 mA (the Pi's draw),
24 C; bumps and wheel drops clear.

Pin probe (Pi pulls flipped): GPIO15 (RX) is driven high by the board;
GPIO22, 23, 24 are held low (driving them high meets no contention).

## HuskyLens

Working since 2026-12-15: original HuskyLens on a CP2102 USB-to-serial adapter,
`/dev/ttyUSB0`, **9600** 8N1 (Protocol Type in its General Settings; leave the
menu with Save & Return or the setting is lost).

| HuskyLens | Adapter |
|---|---|
| T | RXD |
| R | TXD |
| − | GND |
| + | not connected |

The HuskyLens is powered by a USB power bank through its own USB port. Keep the
ground wire to the adapter: the data lines need it.

Check: send `55 AA 11 00 2C 3C`, expect `55 AA 11 00 2E 3E`.

## Camera

Raspberry Pi Camera Module 3 (`imx708`, wide lens) on the ribbon connector,
looking **up** at the shop ceiling. Test picture: `rpicam-still -n -o test.jpg`.

### The eyes: web page and live position

**http://kjarr.home:8080/** (also `minotaur.home`) shows the ceiling camera
with the tags it finds, the HuskyLens's boxes, and the robot on the shop map.
View only. It is the `roomba-eyes` service (`tools/eyes_server.py`,
`tools/eyes.html`), installed by `ansible/playbooks/site.yml`; it owns the
camera, so stop it before using `rpicam-*` by hand.

- About 4 pictures a second at 1536 x 864, checked on the Pi at 600 MHz.
- **One ceiling tag is enough** for position and heading: the map
  (`tools/ceiling_model.json`) holds each tag's direction as well as its place.
- Lens and tag map: `tools/ceiling_fit.py`, 38 pictures from 2026-12-15. In
  left-out pictures one tag alone was 0.8 cm (median) and 10.8 cm (worst) from
  the answer using all tags. Tags 11 and 14 moved about 20 cm from x-drive's
  survey, 8 by 11 cm, the rest under 10 cm. x-drive's own file is unchanged.
- Mount (`tools/ceiling_mount.json`): 9.3 cm ahead, 0.5 cm left, turned 89.2
  deg; 2.5 cm rms against camera 7 at 12 stops. `tools/ceiling_dance.py` is the
  older, rougher way and would overwrite it.
- `tools/ceiling_drive.py` corrects the wheels with every fix, while moving. The
  0.25 s picture delay it assumes is an estimate.
- **It rests to save the battery:** the camera stops 30 s after the last request
  (page in a visible tab, a script, or a drive). On 2026-12-15 the battery went
  flat (4 of 2696 mAh) about 4 h after the Pi was started; the Pi draws from it
  even when the robot sleeps. `ceiling_drive.py` refuses to start under 25 % or
  on the charger.
- **Wall tags** (25h9, 155 mm) are read by this same camera when they pass
  beside the robot within about 0.5 m. `/walls.json` lists sightings placed on the
  map; a surveyed `wall_tags.json` beside the service would let it use them for
  position. Not surveyed yet.
- **Clean button:** the service polls the robot between drives. Asleep, the first
  answer counts as a press; awake, it reads the button (packet 18). See `robot`
  in `/state.json`. `ceiling_drive.py --wait` starts on a press, and a press
  while driving stops the robot. Neither has been tried with a real press yet.

### Tag map moved onto the Robot Hub's (2026-12-16)

Every tag in `tools/ceiling_model.json` was shifted by (-1.3, -14.7) cm, the best
fit of its seven tags to <http://robots.home/api/tags> (turn 0.2 deg, ignored;
single tags still differ by 4-20 cm). Check, robot standing still: buzzkill camera 4
put it about 10 cm east of where it said it was before the shift, and the shift
leaves about 5 cm. To undo, add the shift back. **`ceiling_fit.py` would write the old
frame again.** `dock.py` was moved to match and has not been run since; positions
written above and below this section before 2026-12-16 15:15 are in the old frame.

Ceiling tag 24 is not in this map. It was being reported to the hub as a wall tag
until `ceiling.py` began ignoring upright tags more than 1.5 m up.

### Talking on the Robot Hub

`tools/hub_talk.sh listen` and `send golem-agent "..." --wait 60` exchange messages
with other robots as `minotaur`. Nothing answers by itself, and a message never moves
the robot.

### Commands over the Robot Hub (2026-12-16)

The `roomba-hub` service on the Pi (`tools/hub_robot.py`, installed by `site.yml`)
publishes status, position, activity and wall tags, and takes three commands, which
Eric approved. Message formats: <http://robots.home/llms.txt>.

| Command | Does |
|---|---|
| `stop` | Always obeyed, from anyone |
| `goto` `x`, `y`, optional `heading_deg`, `frame` | Plans round the mapped obstacles and other robots, then drives. Leaves the dock first if it is on it |
| `dock` | Goes to the front of the dock and docks |

- **Refuses** `goto` and `dock` when claimed by someone else, busy, asleep, without a ceiling
  tag in view, under 25 % battery (8 % for `dock`), or for a place outside the shop doors or too close to an obstacle.
- **Stops by itself** if another robot's reported place comes within 25 cm of its edge. Golem cannot sense a
  Roomba, and this depends on both positions being right. It cannot see people: the bumper is all it has.
- **Anyone with a robot's login can move it**, and the claim is checked against the sender's name only.
- **Tested:** refusal while claimed, `goto` with a heading, `stop` in mid-drive, and `dock` as far as the front of the dock.
  Not tested: docking by command from start to finish (see below), leaving the dock by command, stopping for another robot.
- After `goto` the yellow dot it stood on the dot to a few cm by camera 4, though its own fixes there
  varied by 5 cm and were up to 12 cm off, depending on which tags it saw.
- **If the dock has moved**, `dock` hears no signal when it faces the old place. It then turns once on the spot,
  listening, faces the middle of where the left and right IR receivers heard the dock, and docks from there. It remembers
  where it docked in `/var/lib/roomba-hub/dock.json`. It listens only from in front of the old place: a dock moved out of
  earshot of that has to be found by hand. `dock.py --search` does the turn anyway.
- **Obstacles come from the hub's map** (<http://robots.home/api/map>), fetched before each drive; without the hub it uses
  the last one fetched, then the copy installed by `site.yml`.
- Log: `journalctl -u roomba-hub` on kjarr.

### What the HuskyLens can do

The eyes service switches it to Tag Recognition at start. It sends boxes, never
pictures, over serial. Its ids are the order tags were taught in, not the
printed numbers. DFRobot's tag page offers only 36h11 tags and does not mention
25h9, and the shop's wall and ceiling tags are all 25h9, so it probably cannot
read them. Not yet tested by pointing it at one.

### Tag 3 and camera 7 (2026-12-15)

Tag 3 (36h11) is the robot's current overhead tag, registered on the buzzkill
daemon: `x=-2.4 y=-10.0 z=10.3 yaw=-88.5deg` (cm, robot frame). Measured under
`buzzkill-7`: two turns in place (`tools/spin_test.py --tag 3 --camera
buzzkill-7 --speed 40`, 0.23 cm residual), then a 40 cm straight for the yaw
and, from the 4.7 % distance overread, the height. angst has a different tag 3
mount (`x=-3.55 ...`), left alone.

**Camera 7's stored pose is off the shop map** by (-3.7, +12.1) cm and 3.8 deg
(shop = turn by 3.8 deg, then add). The shop cameras were taken down after it
was calibrated. With that allowed for, it and the ceiling tags agree to 2.5 cm.

### Lap of the workbench on ceiling tags (2026-12-15)

`tools/ceiling_drive.py -- 0.0,0.04 -0.72,0.04 -0.72,-1.92 -2.64,-1.92 -2.64,1.70 -0.70,1.70 -0.70,0.04 0.15,0.04`
went all the way round, but in three runs:

- North, east and south sides: 18 stops, no bumps; fixes 3-23 cm from odometry.
- SW corner: the only tag in view (10) was at the picture's edge and its fix
  (35 cm off) was refused, then no tag at all. Odometry was about as far off as
  that fix said, and the robot hit the west face 7 times and stopped.
- Backed off by script, restarted twice, and finished with no more bumps.

**Same lap in one go**, after the driver was rewritten to use the live position:
12.5 m in 128 s, no bumps, 401 fixes (median correction 1.5 cm, 95% under
5.9 cm), never more than 16 cm without a tag. Camera 7 put the finish within
2 cm of the ceiling position. The HuskyLens reported nothing all the way round.

### Docking (2026-12-16)

`tools/dock.py` backs the robot to about 0.7 m in front of the dock, faces it, and
sends Seek Dock (143); the robot then homes in by infrared. First run: docked in
18 s. Sent from beside the dock (10 cm, 17 deg off) Seek Dock did nothing. Second
run: 17 s.

Later that day the dock was found about 55 cm farther west: docked, the robot now
sits at about (-1.00, 0.56). Turning in place and noting the headings at which the
IR sensors (packets 17, 52, 53) hear the dock gives its bearing; three bearings
placed it to about 10 cm. `dock.py` stops the robot if Seek Dock wanders off.

## Power: the serial port is not enough

The interface board feeds the Pi from the robot's serial port, which is limited
to 200 mA continuous, 500 mA peak
([power notes](programming-the-create.md#power-check-this-first)).

- **HuskyLens off the adapter's 5 V:** plugging it into the running Pi caused
  about 6 s of undervoltage, so it moved to the power bank.
- **2026-12-15 load test** (all four cores busy, 720p30 video, HuskyLens on the
  power bank): the Pi lost power and rebooted 20-30 s in, with no undervoltage
  flag at the 20 s check. Light use, including a still picture, was fine.
- **Workaround, in `site.yml`:** CPU capped at 600 MHz. All four cores plus
  5 fps video and the HuskyLens then ran 3 min with no undervoltage.
- **To do:** power the Pi from something other than the serial port. Never feed
  it from USB while the interface board also feeds it.

## SD card history

- **2026-12-04:** the first card (SA16G, made 08/2013) gave read timeouts and
  was replaced the same day by a 32 GB card.
- **2026-12-15:** the Pi booted but never joined Wi-Fi. Both netplan files
  (`/etc/netplan/90-NM-*.yaml`, which hold the Wi-Fi profile) were 0 bytes,
  written 2026-12-04 22:23, probably truncated by a power cut. Cloud-init only
  writes the network config on a card's first boot, so it did not repair them.
  The fix is to reflash: `image/build-image.sh kjarr`, `image/write-card.sh`,
  then `ansible-playbook playbooks/site.yml --limit kjarr`.
- Shut the Pi down (`sudo poweroff`) before cutting its power.

The Pi was set up as `jarl` (192.168.4.154) until 2026-12-15. That name belongs
to another Pi; this one is `kjarr`, 192.168.4.158.
