# minotaur (Pi: jarl)

The first Roomba robot. iRobot Create 2 with the Archie Systems interface
board ([notes](roomba-raspberry-interface-board.md)); Raspberry Pi 3 Model B
`jarl`, 192.168.4.154, also answering as `minotaur` 192.168.4.108.

## AprilCam tag

| | |
|---|---|
| Tag | AprilTag 70 (36h11), on the robot's **left** side |
| Camera | `angst-4` (main playfield); registered on the angst daemon |
| Mount | `x=0.3 y=8.3 z=7.62 yaw=-90deg` (cm; robot frame, +x forward, +y left) |

```
aprilcam -d angst.home tags mount register apriltag 70 --x 0.3 --y 8.3 --z 7.62 --yaw-deg -90
```

How it was measured (2026-12-04). Height 3 in, given. The rest from driving:

- **Front/side:** drove forward 15 cm; the motion went at 116 deg while the
  reported heading was 117-120 deg, so the tag is on the left and yaw -90 is
  right.
- **Offset:** spun in place in 8 stops of about 45 deg and fitted the
  wander of the reported centre (fit RMS 0.11 cm). That moved the offset from
  a first image-only estimate of `y=10.9` (rim circle fit; the raised rim
  skews it) to `x=0.3 y=8.3`. Re-checked with a 110 deg spin: the reported
  centre stays within about 0.5 cm (was 3.3 cm).

## Serial link

Works: `/dev/serial0` (PL011 on GPIO14/15; Bluetooth off it, no serial
console, see `ansible/playbooks/site.yml`), 115200 8N1, iRobot Create 2 Open
Interface. GPIO22/23/24 need no driving (left as inputs, held low by the
board).

**The robot sleeps.** On 2026-12-04 nothing answered until Clean was
pressed; after that, Start (128) got a reply right away. A Create 2 in
Passive mode on battery sleeps after about 5 minutes. Waking it from the Pi
needs a BRC pulse; which GPIO drives BRC through this board is not traced
yet.

First readings: battery 15.28 V, 2657/2696 mAh, -266 mA (the Pi's draw),
24 C; bumps and wheel drops clear.

Pin probe (Pi pulls flipped): GPIO15 (RX) is driven high by the board;
GPIO22, 23, 24 are held low (driving them high meets no contention).

## SD card is failing

The card (SA16G, made 08/2013) gives read timeouts around sectors
4825312–4835576, inside the root filesystem. Boots stall about 3 minutes and
files there may be unreadable. Replace it: `image/build-image.sh jarl`, then
`image/write-card.sh`, then `ansible-playbook playbooks/site.yml --limit jarl`.
