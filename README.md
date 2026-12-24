# Roomba robots

League robots built on iRobot Create 2 bases (the programmable Roomba 600),
driven over serial by a Raspberry Pi 3 Model B riding on top, through an
interface board on the Pi's header. The garage's overhead AprilCam cameras
give their position.

Names follow the Busboom network's naming schemes. The **robot** has a
monster name and address (192.168.4.100–.119 on the Robot_Garage Wi-Fi), for
robot things such as its web page. The **Pi** has its own machine name, a
Norse god; use that for ssh and Ansible. The Pi answers on both addresses.

| Robot | Robot address | Pi | Pi address | Notes |
|---|---|---|---|---|
| minotaur | 192.168.4.108 | kjarr (3 Model B) | 192.168.4.158 | first robot; named kjarr 2026-12-15 (was jarl) |
| cyclops | 192.168.4.105 | heimdall (4 Model B, Ubuntu) | 192.168.4.155 | new base 2026-12-23, all its sensors work; a camera looking up and one looking forward; wears tag 36h11-100; set up with `playbooks/cyclops.yml`, not `site.yml` |

What is true of every one of them (size, speeds, battery floor) is in [robot-class.yaml](robot-class.yaml),
for Busbot Core (League-Robotics/busbot-core). It is copied from the programs here: change both.

### With Busbot Core on the robot

Core's `bb-hub-client` then speaks for the robot on the Robot Hub, takes the hub's commands, stops the wheels and turns the
Pi off. `roomba-hub` and `cyclops-hub` go on running: they know what core doesn't. Minotaur's plans a way, docks, goes to
charge by itself and calls for help; Cyclops's finds its place from the floor camera and serves its page. They notice
by themselves whether core is there ([tools/bb_core.py](tools/bb_core.py)), and do as before when it isn't. The test
for both ways, and for the change from one to the other, needs Docker but no robot:

```bash
uv run -q --no-project python3 tools/test_with_core.py
```

## Making an SD card

Needs a Mac, Ansible (`ansible-inventory`), `jq`, this repo's `.env`
(`dotconfig load`: `DEFAULT_USER` and `DEFAULT_PASSWORD`, the shared login),
and a checkout of `busboom-home-network` next to this repo (for the Wi-Fi
password and the fleet `ansible` key):

```
proj/robot-projects/roomba
proj/home-projects/busboom-home-network      # run `dotconfig load` there once
```

1. **Build the image** (no sudo, no card; about 10 s after the first download):

   ```bash
   image/build-image.sh kjarr            # -> build/kjarr.img
   ```

   It takes Raspberry Pi OS Lite 64-bit (downloaded once to `~/Downloads`,
   checksum verified) and writes cloud-init files onto the boot partition, so
   the first boot sets up:

   - hostname `kjarr`, static address on `Robot_Garage` Wi-Fi plus the robot's
     address (minotaur); Ethernet on DHCP
   - SSH on, password logins allowed
   - user **`jtl`** with the shared school password (`DEFAULT_PASSWORD`), in
     `sudo` and `dialout` (serial port access)
   - user **`ansible`**, fleet key only, passwordless sudo, for updates

   Preview the cloud-init files without building:
   `image/build-image.sh kjarr --render-only /tmp/kjarr-boot`

2. **Write the card:**

   ```bash
   image/write-card.sh --detect                                  # find the card
   image/write-card.sh kjarr -d /dev/diskN --confirm /dev/diskN
   ```

   It refuses internal disks, anything over 130 GB, and a `--confirm` that
   does not repeat `-d`. The write needs sudo.

3. **Boot it.** First boot takes 2–3 minutes (resizes the filesystem, reboots).
   Then:

   ```bash
   ssh jtl@kjarr.home                                 # or jtl@minotaur.home
   cd ansible
   ansible kjarr -m ping                              # as the ansible user
   ansible-playbook playbooks/site.yml --limit kjarr
   ```

   For Ansible, decrypt the fleet key once in busboom-home-network:
   `dotconfig key load ansible`.

`build/` holds the Wi-Fi password in clear text inside the image; it is
gitignored. Never commit an image or `.env`.

## Adding a robot

1. In `busboom-home-network/docs/naming-schemes.md`, take a free monster
   name for the robot and a Norse name for its Pi (or keep the Pi's existing
   name), and record both there and in its DNS hosts file.
2. Add the Pi to `ansible/inventory/hosts.ini` and
   `ansible/inventory/host_vars/<pi>.yml` (`pi_model`, `robot_name`, `robot_ip`).
3. `image/build-image.sh <pi>`, then write the card.

## Layout

| Path | What |
|---|---|
| `image/build-image.sh` | Build `build/<pi>.img`: stock Pi OS plus the Pi's cloud-init seed |
| `image/write-card.sh` | Write an image to an SD card, with safety checks |
| `image/common.sh` | Network settings, secret lookup, inventory lookup |
| `tools/drive_server.py` | On the Pi (as `roomba-drive-server`): drive, seek dock and motor commands in, sensor stream out, stop watchdog |
| `tools/roomba_link.py` | Mac side: `Robot` (the drive server over ssh) and `Pose` (AprilCam tag stream) |
| `tools/hub_robot.py` | On the Pi (service `roomba-hub`): minotaur on the [Robot Hub](http://robots.home); takes `stop`, `goto`, `dock` |
| `tools/cyclops_hub.py` | On heimdall (service `cyclops-hub`): cyclops on the Robot Hub, placed by the floor camera, or by its own up camera where that one does not see it; keeps the robot awake off its dock; takes `stop` only |
| `tools/cyclops_eyes.py` | On heimdall (service `cyclops-eyes`, port 8080): its two cameras, the tags they see and its place from the ceiling tags, in the same form as minotaur's `eyes_server.py`, so `ceiling_drive.py --host cyclops.home` drives it |
| `tools/cyclops_calib.py` | Measure cyclops's cameras: `drive` turns and moves it under the floor camera, `fit --write` makes `tools/cyclops_up.json` and, from the wall tags seen, `cyclops_front.json`. The runs so far are in `docs/cyclops/`. The front camera is only used where no ceiling tag is seen, by a wall tag. A knock may tip it: `cyclops_eyes.py` finds its tilt in each picture (`nod_deg`). Turned sideways or moved, it needs a new run |
| `tools/cyclops_web.py`, `tools/cyclops.html` | Its web page, http://cyclops.home, served by `cyclops_hub.py`: how it is, its two cameras, the floor camera's picture, a stop button |
| `tools/hub_talk.sh` | Messages to and from other robots on the [Robot Hub](http://robots.home) |
| `tools/goto.py` | Drive through field waypoints, steering by AprilCam |
| `tools/floor_drive.py`, `tools/blind_legs.py` | Drive cyclops under the shop's floor camera, in short hops inside a fence, without using its own sensors (written when its old base's were dead) |
| `tools/cyclops_dock.py` | Drive cyclops in front of its dock by the floor camera, then let the Roomba's own Seek Dock put it on; `--undock` backs it off |
| `tools/spin_test.py` | Spin in place and fit the AprilCam tag's mount offset |
| `tools/odom_test.py`, `odom_fit.py`, `odom_laps.py` | Odometry calibration run, fit, and lap drift test |
| `tools/demo.py` | Demo: tune, star across the field, spin, dock, undock, tune |
| `tools/wall_test.py` | Creep at a wall: bumpers and light-bumper range |
| `ansible/` | Inventory (the list of robots and their Pis) and playbooks, run as the `ansible` user |
| `config/` | dotconfig store; `dotconfig load` makes `.env` (gitignored) |
| `viewer/` | Built 3D viewer pages for our parts; open with `cad/serve.sh` |
| `cad/` | Models and templates for making parts: bin, faceplate, body ([cad/README.md](cad/README.md)) |
| `docs/` | Notes, below; `docs/reference/` holds the iRobot manuals and app note |

## Docs

- [Programming the Create 2](docs/programming-the-create.md): protocol, commands, sensor packets, libraries
- [Interface board](docs/roomba-raspberry-interface-board.md): the Archie Systems Pi adapter
- [minotaur](docs/minotaur.md): the first robot: AprilCam tag mount, serial link, history
- [Odometry, docking and sensors](docs/odometry-and-sensors.md): measured constants, docking, sensor survey

## Driving

`ansible-playbook playbooks/site.yml` sets the Pi up for the Create (serial
port on the interface board, `roomba-drive-server`). Then, from `tools/` on
the Mac, with the robot awake (press Clean if it has been idle about 5
minutes):

```bash
python3 goto.py 30,-15 30,15 -30,15 -30,-15 0,0     # field cm, AprilCam-steered
```

From Python, `roomba_link.Robot` drives (`drive(right, left)` in mm/s,
`cmd("seek")` to dock, `motors(...)`) and streams sensors (`.sensors`).
