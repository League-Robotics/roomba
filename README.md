# Roomba robots

League robots built on old iRobot Create bases (about 2013), driven over
serial by a Raspberry Pi 3 Model B riding on top.

Names follow the Busboom network's naming schemes. The **robot** has a
monster name and address (192.168.4.100–.119 on the Robot_Garage Wi-Fi), for
robot things such as its web page. The **Pi** has its own machine name, a
Norse god; use that for ssh and Ansible. The Pi answers on both addresses.

| Robot | Robot address | Pi | Pi address | Notes |
|---|---|---|---|---|
| minotaur | 192.168.4.108 | jarl (3 Model B) | 192.168.4.154 | first robot; card flashed 2026-12-04 |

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
   image/build-image.sh jarl            # -> build/jarl.img
   ```

   It takes Raspberry Pi OS Lite 64-bit (downloaded once to `~/Downloads`,
   checksum verified) and writes cloud-init files onto the boot partition, so
   the first boot sets up:

   - hostname `jarl`, static address on `Robot_Garage` Wi-Fi plus the robot's
     address (minotaur); Ethernet on DHCP
   - SSH on, password logins allowed
   - user **`jtl`** with the shared school password (`DEFAULT_PASSWORD`), in
     `sudo` and `dialout` (serial port access)
   - user **`ansible`**, fleet key only, passwordless sudo, for updates

   Preview the cloud-init files without building:
   `image/build-image.sh jarl --render-only /tmp/jarl-boot`

2. **Write the card:**

   ```bash
   image/write-card.sh --detect                                  # find the card
   image/write-card.sh jarl -d /dev/diskN --confirm /dev/diskN
   ```

   It refuses internal disks, anything over 130 GB, and a `--confirm` that
   does not repeat `-d`. The write needs sudo.

3. **Boot it.** First boot takes 2–3 minutes (resizes the filesystem, reboots).
   Then:

   ```bash
   ssh jtl@jarl.home                                 # or jtl@minotaur.home
   cd ansible
   ansible jarl -m ping                              # as the ansible user
   ansible-playbook playbooks/site.yml --limit jarl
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
| `tools/goto.py` | Drive a robot through field waypoints, steering by AprilCam (runs on the Mac) |
| `tools/spin_test.py` | Spin in place and fit the AprilCam tag's mount offset |
| `tools/drive_server.py` | On the Pi (as `roomba-drive-server`): wheel speeds from stdin, with a stop watchdog |
| `ansible/` | Inventory (the list of robots and their Pis) and playbooks, run as the `ansible` user |
| `config/` | dotconfig store; `dotconfig load` makes `.env` (gitignored) |
