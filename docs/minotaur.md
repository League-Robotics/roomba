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
needs a BRC pulse; which GPIO drives BRC through this board is not traced
yet.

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
| + | 5V |

Check: send `55 AA 11 00 2C 3C`, expect `55 AA 11 00 2E 3E`.

**Plug it in with the Pi shut down.** Plugging it into the running Pi pulled
the 5 V supply low for about 6 s (`Undervoltage detected!`). Steady running is
fine: no low voltage in 30 s of polling.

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
