# Battery pack discharge curves and USB hub load test, 18 December 2026

Five battery packs were discharged through the Waveshare industrial USB hub to
see how long each can power it, and the hub's ports were swept to find how much
current they deliver and at what voltage.

## Battery curves

![Discharge curves of all five packs](all-packs.svg)

Every pack powered the hub while 3.8 A was drawn from two of its ports: 2.0 A
by the electronic load and 1.8 A by a resistor load. That is about 18 W at the
ports and about 20 W from the pack. The electronic load switched off when the
pack fell to its cutoff voltage.

| Pack | Label | Start, resting | Run time | Estimated energy from the pack | Share of label |
|---|---|---|---|---|---|
| Makita 18 V lithium | 36 Wh | 19.62 V, about two-thirds charged | 1 h 0 min 44 s | 20 Wh | 55%, from a partial charge |
| REV Slim 12 V NiMH | 3.0 Ah, 36 Wh | 14.76 V | 1 h 10 min 54 s | 23 Wh, 1.9 Ah | 62% |
| Tetrix 12 V NiMH | 3.0 Ah, 36 Wh | 14.35 V | 1 h 1 min 47 s | 20 Wh, 1.7 Ah | 57% |
| Cheap 18650 lithium, 4 cells | 9.9 Ah | 16.59 V | 46 min 0 s | 15 Wh, 1.0 Ah | 10% |
| Cheap 12 V NiMH, 10 cells | 2.0 Ah, 24 Wh | 12.61 V | 23 min 19 s | 7.6 Wh, 0.7 Ah | 35% |

- **The Makita pack is the only one consistent with its label.** It started
  about two-thirds charged and gave a little over half its rated energy.
- **The REV and Tetrix packs give about 60% of their label at this load.** The
  pack supplies about 1.7 A, a hard discharge for nickel metal hydride; a
  gentler load would get more out of them.
- **The cheap packs are far short.** The lithium cells are printed "9900 mAh",
  which no 18650 can hold (about 3.5 Ah is the limit), and delivered 1.0 Ah.
- **Every pack ends abruptly.** The voltage declines slowly for most of the
  run, then falls to the cutoff within one to seven minutes.

Pack current was not measured. Energy is worked back from the power delivered
at the USB ports, assuming the hub converts at about 90%.

### How each run ended

| Pack | Cutoff | Voltage 5 minutes before the end | Voltage when the load went off | Cells at the end |
|---|---|---|---|---|
| Makita 18 V lithium | 15.0 V | 16.9 V | 14.73 V | 2.95 V each |
| REV Slim 12 V NiMH | 10.0 V | 11.7 V | 8.66 V | 0.87 V each |
| Tetrix 12 V NiMH | 10.0 V | 11.7 V | 9.98 V | 1.00 V each |
| Cheap 18650 lithium | 12.0 V | 14.6 V | 11.34 V | 2.83 V each |
| Cheap 12 V NiMH | 10.0 V | 11.0 V | 9.28 V | 0.93 V each |

The load switches off only after three readings in a row below the cutoff,
which takes 10 to 15 seconds. Packs that are falling fast overshoot in that
time. A cutoff 0.5 V higher would keep every pack above its floor.

- The Tetrix pack dropped 1.4 V in a minute and a half, then levelled off at
  10.0 V. A step of that size followed by a new flat stretch suggests one of
  its ten cells ran empty before the others.
- The cheap 12 V NiMH pack sat at 11.0 V under load, 1.1 V per cell, and
  rested at only 1.26 V per cell before the run. It may not have been fully
  charged.
- After the Makita run the resistor load was left connected and drained the
  pack to 4 V. The cutoff only switches the electronic load.

### The first cheap lithium pack

A second pack of the same cheap 18650 cells ("pack A") was tested earlier in
the day at a lighter load, 2.0 A from one hub port.

![Pack A second run and pack B](discharge.svg)

| Run | Load | Start | Result |
|---|---|---|---|
| 1 | 2.0 A from one port for about 38 minutes, then 2.0 A straight from the pack for 6 minutes | 16.18 V resting | Stopped by hand at 14.66 V |
| 2 | 2.0 A from one port, pack not recharged | 15.46 V resting | 30 min 27 s to 12.0 V; 11.59 V when the load went off |
| 4 | 2.0 A from one port, pack B rested after its run, not recharged | 13.49 V resting | 17 seconds to 12.0 V |

Runs 1 and 2 together put pack A at about 15 Wh, or 1.0 Ah, the same as
pack B. Run 4 shows that the voltage a spent pack recovers to at rest is not
stored charge.

![Pack A, first run](run1.svg)

Run 1 is not a clean discharge. Logging stopped for 20 minutes when the load's
data link dropped; the load itself kept running. Connecting the load straight
to the pack took 2 A from it instead of the roughly 0.7 A the hub draws for the
same output, and the pack sagged by 0.6 V at once.

## Hub output against load

![Hub output voltage against load current](sweep.svg)

The electronic load was stepped from 0 to 3 A in 0.25 A steps on one port.

- **A port is good to 2.5 A.** It stays at 4.64 V or better up to 2.5 A and
  shuts off between 2.5 A and 2.75 A. It comes back by itself when the load is
  removed.
- **The thin USB cable loses more than the hub.** At 2.5 A the hub loses
  0.32 V and the cable and USB tester lose 0.76 V, leaving 3.88 V at the far
  end.

| Load (A) | At the hub port (V) | At the end of the USB cable (V) | At the load tester (V) |
|---|---|---|---|
| 0.00 | 4.96 | 4.96 | 4.97 |
| 0.25 | 4.97 | 4.88 | 4.89 |
| 0.50 | 4.93 | 4.75 | 4.77 |
| 0.75 | 4.90 | 4.64 | 4.64 |
| 1.00 | 4.86 | 4.53 | 4.52 |
| 1.25 | 4.83 | 4.42 | 4.40 |
| 1.50 | 4.79 | 4.32 | 4.28 |
| 1.75 | 4.76 | 4.20 | 4.16 |
| 2.00 | 4.72 | 4.10 | 4.04 |
| 2.25 | 4.68 | 4.00 | 3.93 |
| 2.50 | 4.64 | 3.88 | 3.81 |
| 2.75 | off | | 0.01 |

The port column was read from photos of the USB tester during the first sweep.
The cable-end column is the multimeter during the third sweep. The load tester
column is from the first sweep; it repeated to within 0.03 V on the other two.

| Section, at 2.5 A | Voltage lost | Resistance |
|---|---|---|
| Inside the hub | 0.32 V | 0.13 Ω |
| USB tester and thin USB cable | 0.76 V | 0.30 Ω |
| Leads from the cable to the load tester | 0.06 V | 0.025 Ω |

- The hub port is within the USB 3 limit (4.45 V at the port) at every load up
  to 2.5 A, and above 4.75 V up to 1.75 A.
- At the end of this cable the voltage is below the Raspberry Pi's
  under-voltage warning (about 4.63 V) from 1 A upward. A Pi drawing 2 A needs
  a cable with thicker power wires.
- With the multimeter on the load tester's input, the two meters agreed to
  0.01 V at every step.
- A shorter cable and different test leads made no difference to the loss.
- With two ports loaded during the discharge runs, the resistor load's port
  held 4.62 to 4.68 V at 1.8 A.

## Setup

![The bench: load tester, hub with USB tester, and pack A](bench.jpg)

| Item | What it did |
|---|---|
| Waveshare industrial USB hub | Powered from the pack; its 5 V ports were the load on the pack. |
| ET5410 electronic load | Constant 2.0 A on one hub port, through a thin USB cable. Switched by the test script. |
| Resistor USB load | Fixed load of about 1.8 A on a second port, plugged in by hand. |
| OWON XDM1041 multimeter | Pack voltage, logged every 5 seconds. |
| USB pass-through tester | Voltage, current and energy at the resistor load's port, read from camera photos. |
| lauren | Read the multimeter and the load over USB, ran the test scripts, and held the camera. |

The pack feeds the hub through a fuse and connectors, which lose about 0.16 V
at 2 A.

The test script switches the electronic load on, logs pack voltage, load
voltage and load current every 5 seconds, announces each volt of decline in the
shop, and switches the load off at the cutoff. Since run 7 it keeps announcing
every minute after the cutoff for as long as the pack is still draining.

![The USB tester 22 minutes into run 3](mini-tester.jpg)

## Limits of this test

- Pack current was never measured. Energy and capacity figures depend on the
  assumed 90% hub efficiency.
- The voltage at the electronic load's port was not measured with two ports
  loaded; 4.62 V is assumed from the other port's reading.
- The Makita pack and the cheap NiMH pack did not start from a full charge.
- The REV run's last ten minutes were in the dark and the USB tester could not
  be read; its energy for that stretch is extended from the last clear
  reading, 12 minutes before the end.
- Each pack was run once.

## Files

| File | Contents |
|---|---|
| [data/run1.csv](data/run1.csv) to [run8.csv](data/run8.csv) | Time, seconds since load on, pack volts, volts and amps at the load tester, every 5 seconds. Rows with `nan` are after the load switched off |
| [data/sweep1.csv](data/sweep1.csv), [sweep2.csv](data/sweep2.csv), [sweep3.csv](data/sweep3.csv) | The three sweeps. The `pack_v` column is the multimeter: on the pack in sweep 1, on the load tester's input in sweep 2, at the end of the USB cable in sweep 3 |
| [scripts/battery_monitor.py](scripts/battery_monitor.py) | The discharge monitor |
| [scripts/sweep.py](scripts/sweep.py) | The load sweep |
| [scripts/allpacks.py](scripts/allpacks.py), [charts.py](scripts/charts.py) | Draw the graphs from the data |

| Run | Pack | Load on the hub |
|---|---|---|
| 1, 2 | Cheap 18650 lithium, pack A | 2.0 A |
| 3 | Cheap 18650 lithium, pack B | 3.8 A |
| 4 | Pack B again, rested, not recharged | 2.0 A |
| 5 | Cheap 12 V NiMH | 3.8 A |
| 6 | Makita 18 V | 3.8 A |
| 7 | Tetrix 12 V NiMH | 3.8 A |
| 8 | REV Slim 12 V NiMH | 3.8 A |

The scripts ran on lauren in `~/battery-test`, which also holds the photos of
the USB tester taken once a minute during runs 3 and 5 to 8.
