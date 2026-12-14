# Programming the iRobot Create 2

This note explains how software on the Pi drives the robot. The board doc,
[roomba-raspberry-interface-board.md](roomba-raspberry-interface-board.md),
covers how the Pi is wired to the robot. Everything here comes from iRobot's
Open Interface (OI) specs. Copies are in [reference/](reference/).

## Which robot we have

Our robots are **iRobot Create 2s**. iRobot sold the Create 2 from late 2014
to about 2023. Each one is a remanufactured **Roomba 600** with:

- a green faceplate printed as a drill template,
- a handle slot at the top of the faceplate,
- the debris-bin bay at the back (iRobot called it the cargo bay),
- a 7-pin mini-DIN serial port under the 1/2" (14 mm) circle on the
  faceplate. On ours that hole is already cut and the connector is exposed.

The 2013 copyright on the bottom label comes from the Roomba 600 chassis. Some
of our units still have the vacuum and bin, because the Create 2 kept the
vacuum motor and dropped only the brushes. Units with brushes fitted can still
drive them through the OI.

The original **Create** (2007–2014) is a different robot. It uses 57600 baud,
has a DB-25 cargo-bay connector, and its command set differs somewhat. It is
covered in the appendix at the end in case any turn up.

The spec for our robots is
[create2-open-interface-2021.pdf](reference/create2-open-interface-2021.pdf).
**When the doc and the spec disagree, the spec wins.**

### Check over serial (to do when we first probe)

1. Open `/dev/serial0` at **115200** 8N1 and send `7` (Reset). The robot
   prints a text banner that includes the firmware version, for example
   `r3_robot/tags/release-stm32-3.7.7`. Write the version down for each robot
   in the table at the end. Several bugs depend on it.
2. Send `128` (Start), then `142 35` (read the OI mode). Expect one byte: `1`
   (Passive).
3. If nothing comes back: the robot may be asleep (press Clean, or pulse
   BRC), the baud rate may have been set to 19200, or it may be an original
   Create (try 57600).

## Serial settings

- **115200 baud, 8 data bits, no parity, 1 stop bit, no flow control.**
- **Fallback to 19200.** Hold Clean while powering off until a descending
  tune plays (about 10 s), or pulse BRC low three times (50–500 ms each,
  2 s after power-on). We shouldn't need this.
- **Logic is 0–5 V TTL.** The robot accepts 3.3 V on RXD and BRC, but its TXD
  outputs 5 V. The Pi's RX needs protection, which the adapter board provides.
- **On the Pi**, use `/dev/serial0`. The `jtl` user is in `dialout`.
  `python3-serial` is installed by `ansible/playbooks/site.yml`.

### Mini-DIN pinout (looking down into the robot's socket)

| Pin | Name | Notes |
|---|---|---|
| 1, 2 | Vpwr | Battery + (about 14.4 V, higher on the charger). **200 mA PTC fuse.** |
| 3 | RXD | Into the robot, 0–5 V |
| 4 | TXD | Out of the robot, 5 V |
| 5 | BRC | Pulse low to wake the robot or change the baud rate |
| 6, 7 | GND | |

### Power: check this first

The spec says Vpwr goes through a **200 mA resettable fuse**. It allows
**200 mA continuous** and trips at **500 mA peak**. At about 14 V that is
roughly 2.8 W continuous. Our adapter board powers the Pi 3 from these pins
through its buck converter:

- **Idle:** a Pi 3 B draws about 1.5–2 W, about 0.12–0.15 A from the battery.
  That is under the limit.
- **Busy:** a Pi 3 B with Wi-Fi and the CPU loaded draws about 3.5–5 W,
  0.3–0.4 A from the battery. That is **over** the continuous rating. The
  fuse heats up and drops out, and the Pi browns out and reboots.

**What to do:**

- Keep the Pi's load modest: no HDMI, no USB peripherals.
- Measure the current on the bench at idle and under load.
- If the Pis reboot at random, the fuse is the first suspect.
- Two ways around it:
  - Take power straight from the battery or from the internal battery
    contacts, with an inline fuse.
  - Give the Pi a separate USB power bank.

**Battery drain.** Vpwr is connected to the battery all the time, so the Pi
keeps draining it even when the robot is "off". Unplug the board or pull the
battery for storage.

### Sleep, docking and the battery

- In **Passive** mode, the robot **sleeps after 5 minutes** idle off the dock.
  While asleep it ignores serial. To wake it, press Clean or pulse **BRC** low.
  Firmware older than `release-3.8.2` / `release-stm32-3.7.7` won't wake from
  BRC while docked.
- In **Safe** or **Full** mode it never sleeps, and it **doesn't charge even
  on the dock**. If left that way it will drain the battery deeply. When a
  program finishes, send `128` (back to Passive) or `173` (Stop).
- Our software needs to know which Pi GPIO drives BRC. The board doc's bench
  procedure finds it.

## How the protocol works

It is a **binary** protocol. Every command is a 1-byte **opcode** followed by
a fixed number of data bytes. 16-bit values are sent **high byte first**, as
two's complement when signed (Python: `struct.pack('>h', v)`).

> If you send fewer data bytes than a command needs, the robot waits forever
> for the rest and seems to have died. Always send the full command.

| Mode | How to enter | What it allows |
|---|---|---|
| Off | Power-up or battery change | Listens only for Start |
| Passive | `128` Start, or Clean/Spot/Dock/Max | Read sensors, clean, charge. **No driving.** Sleeps after 5 min. |
| Safe | `131` | Full control, but a cliff (while moving forward), a wheel drop or the charger stops the motors and drops back to Passive |
| Full | `132` | Full control, no safety stops. The robot **will** drive off a table. |

Use **Safe** for students. Sensors update every **15 ms**. Polling faster
than that gains nothing.

## Create 2 command reference

Opcodes are decimal.

| Command | Opcode | Data bytes | Notes |
|---|---|---|---|
| Start | 128 | — | Always first. Puts the robot in Passive. |
| Reset | 7 | — | Same as pulling the battery. Prints the firmware banner. |
| Stop | 173 | — | Stops the OI. The robot stops responding until the next Start. |
| Baud | 129 | code | 11 = 115200, 10 = 57600, 7 = 19200. Wait 100 ms after it. |
| Safe | 131 | — | |
| Full | 132 | — | |
| Power | 133 | — | Powers the robot down |
| Clean / Spot / Max / Seek Dock | 135 / 134 / 136 / 143 | — | Built-in behaviors; switch to Passive. Seek Dock drives home to charge. |
| Schedule / Set Day-Time | 167 / 168 | 15 / 3 | Cleaning schedule and clock |
| **Drive** | 137 | velocity (int16, −500…500 mm/s), radius (int16, −2000…2000 mm) | Radius 32768 (0x8000) = straight, −1 = spin clockwise, 1 = spin counter-clockwise. Positive radius turns left. |
| **Drive Direct** | 145 | right vel, left vel (int16 mm/s) | Usually the easiest way to drive. Speeds come in steps of about 28.5 mm/s. |
| Drive PWM | 146 | right PWM, left PWM (int16, −255…255) | Raw motor power, no speed control |
| Motors | 138 | bits | bit0 side brush, bit1 vacuum, bit2 main brush, bit3 side brush clockwise, bit4 main brush outward |
| PWM Motors | 144 | main brush (−127…127), side brush (−127…127), vacuum (0…127) | Variable speed |
| LEDs | 139 | bits, power color, power intensity | bits: 0 Debris, 1 Spot, 2 Dock, 3 Check Robot. Color 0 = green … 255 = red. |
| Scheduling LEDs / Digit LEDs raw / ASCII | 162 / 163 / 164 | | For models with a display. Our faceplate has Day/Hour/Minute/Schedule/Clock buttons, so these may work. 163 is known to be broken. |
| Buttons | 165 | bits | Presses buttons from software |
| Song | 140 | song # (0–4), length (1–16), then note/duration pairs | MIDI notes 31–127; duration in 1/64 s |
| Play | 141 | song # | Safe/Full only |
| **Sensors** | 142 | packet ID | One reply |
| Query List | 149 | N, ID1…IDN | One reply holding several packets |
| **Stream** | 148 | N, ID1…IDN | A packet every 15 ms: `19, n, [id, data]…, checksum`. At 115200 baud, at most 172 bytes fit in each 15 ms. |
| Pause/Resume Stream | 150 | 0 or 1 | |

**Not on the Create 2** (they were Create 1 only): scripts and waits
(152–158), digital outputs (147), Send IR (151), demos (136 is now Max), and
the cargo-bay inputs.

## Create 2 sensor packets

| ID | Name | Bytes | Meaning |
|---|---|---|---|
| 7 | Bumps & wheel drops | 1 | bit0 bump right, bit1 bump left, bit2 drop right, bit3 drop left |
| 8 | Wall | 1 | 0/1. Deprecated; use 45. |
| 9–12 | Cliff L, FL, FR, R | 1 each | 0/1 |
| 13 | Virtual wall | 1 | 0/1 |
| 14 | Overcurrents | 1 | bit0 side brush, bit2 main brush, bit3 right wheel, bit4 left wheel |
| 15 | Dirt detect | 1 | 0–255 |
| 17 | IR character (omni) | 1 | 0 = none. Remote: 129 left, 130 forward, 131 right, 137 stop, … Dock: 160–173. |
| 52 / 53 | IR character left / right | 1 each | |
| 18 | Buttons | 1 | bit0 Clean, 1 Spot, 2 Dock, 3 Minute, 4 Hour, 5 Day, 6 Schedule, 7 Clock |
| 19 | Distance | 2 signed | mm since last read. **Wrong before firmware 3.3.0.** |
| 20 | Angle | 2 signed | degrees since last read, counter-clockwise positive. **Wrong up to 3.4.0** (divide by 0.324056). |
| 21 | Charging state | 1 | 0 not charging, 1 reconditioning, 2 full, 3 trickle, 4 waiting, 5 fault |
| 22 | Voltage | 2 | mV |
| 23 | Current | 2 signed | mA (negative = discharging) |
| 24 | Battery temperature | 1 signed | °C |
| 25 / 26 | Charge / capacity | 2 each | mAh |
| 27 | Wall signal | 2 | 0–1023. Deprecated; use 51. |
| 28–31 | Cliff signals L, FL, FR, R | 2 each | 0–4095 |
| 34 | Charging sources | 1 | bit0 internal charger, bit1 Home Base (dock) |
| 35 | OI mode | 1 | 0 Off, 1 Passive, 2 Safe, 3 Full |
| 36 / 37 | Song number / song playing | 1 each | |
| 38 | Number of stream packets | 1 | |
| 39–42 | Requested velocity, radius, right vel, left vel | 2 each | |
| **43 / 44** | **Left / right encoder counts** | 2 signed | Cumulative; rolls over after about 14.5 m. Counts are not quadrature (see below). |
| **45** | **Light bumper** | 1 | bit0 L, 1 FL, 2 CL, 3 CR, 4 FR, 5 R. Infrared proximity: sees obstacles before contact. |
| 46–51 | Light bump signals L, FL, CL, CR, FR, R | 2 each | 0–4095 |
| 54 / 55 | Left / right wheel motor current | 2 signed | mA |
| 56 / 57 | Main / side brush current | 2 signed | mA |
| 58 | Stasis | 1 | 1 = making forward progress. 2 = caster too dirty to read. |

**Groups:**

| Group ID | Packets | Size |
|---|---|---|
| 0 | 7–26 | 26 B |
| 1 | 7–16 | 10 B |
| 2 | 17–20 | 6 B |
| 3 | 21–26 | 10 B |
| 4 | 27–34 | 14 B |
| 5 | 35–42 | 12 B |
| 6 | 7–42 | 52 B |
| **100** | **7–58 (everything)** | **80 B** |
| 101 | 43–58 | 28 B |
| 106 | 46–51 | 12 B |
| 107 | 54–58 | 9 B |

The bit layouts for packets 7, 14, 18 and 45, and for LEDs and Motors, appear
only as figures in the PDF. They are written here from the standard Create 2
layout. **Check them against the PDF figures, or on a robot, before
relying on them.**

### Odometry from the encoders

Use packets 43/44 rather than 19/20.

- distance per count = π × 72.0 mm / 508.8 ≈ **0.4446 mm**
- wheelbase ≈ **235 mm**, so heading change (radians) = (Δright − Δleft) / 235
- The encoders are **not quadrature**. They count in whatever direction the
  wheels were *commanded* to turn. If you push the robot by hand, the count
  is wrong.
- Handle 16-bit rollover: take the difference of two readings and wrap it
  into −32768…32767.

## Minimal Python example

Not yet tested on our robots.

```python
import serial, struct, time

ser = serial.Serial("/dev/serial0", 115200, timeout=0.5)

def send(*b): ser.write(bytes(b))

send(128); time.sleep(0.1)          # Start -> Passive
send(131); time.sleep(0.1)          # Safe

send(142, 35); print("mode", ser.read(1)[0])   # expect 2 (Safe)

send(140, 0, 1, 72, 16); send(141, 0)          # beep: song 0 = one note, play it

def drive_direct(right_mm_s, left_mm_s):
    ser.write(struct.pack(">Bhh", 145, right_mm_s, left_mm_s))

def encoders():
    send(149, 2, 43, 44)
    return struct.unpack(">hh", ser.read(4))

l0, r0 = encoders()
drive_direct(200, 200); time.sleep(1.0)   # forward ~20 cm
drive_direct(0, 0)
l1, r1 = encoders()
mm = lambda d: ((d + 32768) % 65536 - 32768) * 0.4446
print("left", mm(l1 - l0), "mm  right", mm(r1 - r0), "mm")

send(149, 2, 7, 45)                       # bumpers + light bumper
bumps, light = ser.read(2)
print("bumps", bin(bumps), "light", bin(light))

send(128)                                 # back to Passive: motors stop, can charge
```

For a real program, use **Stream** (148) with a small reader thread. Resync on
the header byte `19`, and drop any packet whose bytes don't sum to 0 mod 256.
Group 100 gives everything in 80 bytes, which fits in each 15 ms slot.

## Libraries

| Library | Language | Notes |
|---|---|---|
| [pycreate2](https://pypi.org/project/pycreate2/) ([GitHub](https://github.com/MomsFriendlyRobotCompany/pycreate2)) | Python 3 | Written for the Create 2 and used in university robotics classes. A single `Create2(port, baud)` class with drive, songs, LEDs, and sensor parsing through group 100. The quickest way to get started. |
| [libcreate](https://github.com/AutonomyLab/libcreate) (AutonomyLab) | C++ | Maintained. Supports `CREATE_2` (and Create 1). Odometry and threaded serial. The basis of [create_robot](https://github.com/AutonomyLab/create_robot) for ROS 1/2. |
| [create-serial](https://pypi.org/project/create-serial/) | Python 3 | Small. Includes a terminal and a pygame teleop. |
| [yarc](https://pypi.org/project/yarc/) | Python 3 | Generic OI |

For students: start with pycreate2. Or write a small module of our own from
the tables above if we want them to see the bytes.

## Reference files

| File | What |
|---|---|
| [create2-open-interface-2021.pdf](reference/create2-open-interface-2021.pdf) | **Our spec.** Create 2 / Roomba 600 OI, last updated 2021-04-13. Commands, sensors, dimensions, screw bosses, the changes from Create 1 (Appendix A) and firmware bugs (Appendix B). |
| [create2-serial-to-3v3-logic.pdf](reference/create2-serial-to-3v3-logic.pdf) | iRobot app note: level shifter and buck converter for powering a Pi from the robot |
| [create2-anatomy.pdf](reference/create2-anatomy.pdf) | iRobot: modules, sensors, screw bosses |
| [create2-battery-power.pdf](reference/create2-battery-power.pdf) | iRobot: power from the serial port (2 W) and from the brush and vacuum motor outputs (6.5–17 W) |
| [create1-open-interface-v2.pdf](reference/create1-open-interface-v2.pdf) | Original Create OI spec (2006) |
| [create1-users-manual.pdf](reference/create1-users-manual.pdf) | Original Create manual |
| [create1-command-module-manual-v2.pdf](reference/create1-command-module-manual-v2.pdf) | Original Create's AVR Command Module. Background only. |

Sources:
[Create 2 OI spec (Hackaday mirror)](https://cdn.hackaday.io/files/1835247851890816/2021-04-13_iRobot_Roomba_600_Open_Interface_Spec-3.pdf),
[iRobot Education: Create 2 OI spec](https://edu.irobot.com/learning-library/create-2-oi-spec),
[Create 2 serial to 3.3 V app note](https://cdn.hackaday.io/files/1835247851890816/Create_2_Serial_to_33V_Logic.pdf),
[IEEE Spectrum: Create 2 announcement (Dec 2014)](https://spectrum.ieee.org/irobot-announces-create-2-an-updated-hackable-roomba),
[Electronic Design: Running the Create 2](https://www.electronicdesign.com/blog/running-irobot-create-2),
[Create OI v2 (Berkeley mirror)](https://chess.eecs.berkeley.edu/eecs124/iRobotDocs/CreateOpenInterface_v2.pdf),
[Wikipedia: iRobot Create](https://en.wikipedia.org/wiki/IRobot_Create).

## Per-robot facts (fill in when probing)

| Robot | Firmware (from Reset banner) | Vacuum/bin? | Pi current idle / load | Notes |
|---|---|---|---|---|
| minotaur | | | | |

---

## Appendix: the original Create (Create 1)

This is for reference only. **None of our robots is a Create 1.** It is a
400-series Roomba body with no vacuum. Its open cargo bay has a **DB-25**
connector at the front, and the mini-DIN sits at the rear right under a
snap-off guard. Its buttons are Play and Advance.

- **57600 baud** by default.
- The same modes and core opcodes: 128, 131, 132, 137, 139, 140, 141, 142,
  145, 148, 149, 150.
- **Songs:** 0–15.
- **Demos:** opcode 136, demos 0–9.
- **Scripts stored on the robot:** 152 Script, 153 Play, 154 Show, and waits
  155 time, 156 distance, 157 angle, 158 event.
- **Cargo bay:** digital outputs (147), low side drivers (138/144), Send IR
  (151), digital inputs (packet 32) and an analog input (packet 33).
- **Sensors:** packets 0–42 only. No encoders and no light bumper. Bumps
  packet 7 adds bit4 for the caster wheel drop.
- **Power:** the DB-25 provides Vpwr at 0.5 A on pin 9 and switched Vpwr at
  1.5 A on pins 10–12, plus a regulated 5 V at 100 mA on pin 8.
- **Libraries:** libcreate (`CREATE_1`); the Harvey Mudd / Rose-Hulman
  `create.py`. **Not** pycreate2.

The full details are in
[create1-open-interface-v2.pdf](reference/create1-open-interface-v2.pdf).
