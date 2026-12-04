# Roomba robots

League robots built on old iRobot Create bases (about 2013), driven over
serial by a Raspberry Pi 3 Model B riding on top.

Each robot has a monster name from the Busboom network's
robot names block
(192.168.4.100–.119 on the Robot_Garage Wi-Fi). The Pi's hostname is the
robot's name.

| Robot | Address | Pi | Notes |
|---|---|---|---|
| minotaur | 192.168.4.108 | 3 Model B | first robot, 2026-12-04 |

## Making an SD card

Needs a Mac, Ansible (`ansible-inventory`), `jq`, and a checkout of
`busboom-home-network` next to this repo (for the Wi-Fi password, the shared
`jtl` password and the fleet `ansible` key):

```
proj/robot-projects/roomba
proj/home-projects/busboom-home-network      # run `dotconfig load` there once
```

1. **Build the image** (no sudo, no card; about 10 s after the first download):

   ```bash
   image/build-image.sh minotaur        # -> build/minotaur.img
   ```

   It takes Raspberry Pi OS Lite 64-bit (downloaded once to `~/Downloads`,
   checksum verified) and writes cloud-init files onto the boot partition, so
   the first boot sets up:

   - hostname `minotaur`, static address on `Robot_Garage` Wi-Fi; Ethernet on DHCP
   - SSH on, password logins allowed
   - user **`jtl`** with the shared school password (`PI_JTL_PASSWORD`), in
     `sudo` and `dialout` (serial port access)
   - user **`ansible`**, fleet key only, passwordless sudo, for updates

   Preview the cloud-init files without building:
   `image/build-image.sh minotaur --render-only /tmp/minotaur-boot`

2. **Write the card:**

   ```bash
   image/write-card.sh --detect                                  # find the card
   image/write-card.sh minotaur -d /dev/diskN --confirm /dev/diskN
   ```

   It refuses internal disks, anything over 130 GB, and a `--confirm` that
   does not repeat `-d`. The write needs sudo.

3. **Boot it.** First boot takes 2–3 minutes (resizes the filesystem, reboots).
   Then:

   ```bash
   ssh jtl@minotaur.home
   cd ansible
   ansible minotaur -m ping                          # as the ansible user
   ansible-playbook playbooks/site.yml --limit minotaur
   ```

   For Ansible, decrypt the fleet key once in busboom-home-network:
   `dotconfig key load ansible`.

`build/` holds the Wi-Fi password in clear text inside the image; it is
gitignored. Never commit an image.

## Adding a robot

1. Take the next free monster name and its address from
   `busboom-home-network/docs/naming-schemes.md` (Robot names), and record
   there that it is now this robot.
2. Add it to `ansible/inventory/hosts.ini` and
   `ansible/inventory/host_vars/<name>.yml` (`pi_model`).
3. `image/build-image.sh <name>`, then write the card.

## Layout

| Path | What |
|---|---|
| `image/build-image.sh` | Build `build/<name>.img`: stock Pi OS plus the robot's cloud-init seed |
| `image/write-card.sh` | Write an image to an SD card, with safety checks |
| `image/common.sh` | Network settings, secret lookup, inventory lookup |
| `ansible/` | Inventory (the list of robots) and playbooks, run as the `ansible` user |
