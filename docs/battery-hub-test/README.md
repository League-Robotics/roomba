# Battery and USB hub load test, 18 December 2026

Two 4-cell battery packs were discharged through the Waveshare industrial USB
hub to find out how long they can power it, and the hub's ports were swept to
find out how much current they deliver and at what voltage.

## Results

- **Both packs hold about 1 Ah, not 5 Ah.** Pack A ran the hub at 2 A for
  roughly 68 minutes in total; pack B ran it at 3.8 A for 46 minutes. Either
  figure works out to about 15 Wh. Four 5 Ah cells would hold about 70 Wh.
- **The packs give almost no warning before they are empty.** The voltage
  declines slowly to about 14.5 V, then falls from 14 V to 12 V in one to three
  minutes.
- **The hub's ports are good to 2.5 A each.** A port stays at 4.64 V or better
  up to 2.5 A and shuts off between 2.5 A and 2.75 A. It comes back by itself
  when the load is removed.
- **The thin USB cable loses more voltage than the hub does.** At 2.5 A the hub
  loses 0.32 V and the cable loses 0.76 V, leaving 3.88 V at the far end.

## Setup

![The bench: load tester, hub with USB tester, and pack A](bench.jpg)

| Item | What it did |
|---|---|
| Pack A | Four 18650 cells in series in a holder, labelled 9900 mAh. Started at 16.18 V. |
| Pack B | A second four-cell pack. Started at 16.59 V. |
| Waveshare industrial USB hub | Powered from the pack; its 5 V ports were the load on the pack. |
| ET5410 electronic load | Constant-current load on one hub port, through a thin USB cable. |
| Resistor USB load | Fixed load of about 1.8 A, used on a second port for pack B. |
| OWON XDM1041 multimeter | Pack voltage, logged every 5 seconds. |
| USB pass-through tester | Voltage and current at the hub port, read from camera photos. |
| lauren | Read the multimeter and the load over USB, ran the test scripts, and held the camera. |

The pack feeds the hub through a fuse and connectors. A direct comparison put
the loss across them at about 0.16 V at 2 A.

The test script switched the electronic load on, logged pack voltage, load
voltage and load current every 5 seconds, announced each volt of decline in the
shop, and switched the load off when the pack fell below 12.0 V (3.0 V per
cell).

## Discharge runs

![Pack voltage during discharge](discharge.svg)

| Run | Pack | Load on the hub | Start | Time to 12.0 V | Voltage when the load went off |
|---|---|---|---|---|---|
| 1 | A | 2.0 A on one port, then 2.0 A straight from the pack | 16.18 V resting | not reached | stopped by hand at 14.66 V |
| 2 | A, not recharged | 2.0 A on one port | 15.46 V resting | 30 min 27 s | 11.59 V |
| 3 | B | 2.0 A on one port and 1.8 A on another | 16.59 V resting | 46 min 0 s | 11.34 V |

| Voltage reached | Run 2 | Run 3 |
|---|---|---|
| Below 15 V | 9 min | 27 min |
| Below 14 V | 27 min | 44 min |
| Below 13 V | 29 min | 45 min |
| 12.0 V | 30 min | 46 min |

In both runs the pack was falling by about 0.2 V every 5 seconds at the end, so
it was below 12.0 V by the time the load switched off. A cutoff of 12.5 V would
keep the cells above 3.0 V each.

In run 3 the resistor load stayed at 1.82 A and 4.63 to 4.66 V for the whole
run (8.4 W), read from four photos of the USB tester. The tester's own counter
showed 1390 mAh and 6448 mWh at the end, and it warmed from 32 °C to 56 °C.

![The USB tester 22 minutes into run 3](mini-tester.jpg)

### Run 1

![Pack A, first run](run1.svg)

Run 1 is not a clean discharge. The load ran at 2 A through the hub for about
38 minutes, with short breaks for cable changes. Logging stopped for 20 of
those minutes when the load's data link dropped; the load itself kept running.
The load was then connected straight to the pack for 6 minutes, which took
2 A from the pack instead of the roughly 0.7 A the hub draws for the same
output. The pack sagged by 0.6 V at once.

### Capacity

Pack current was not measured, so capacity is worked back from the power
delivered at the USB ports, assuming the hub converts at about 90%.

| Pack | Delivered at the USB ports | Estimated from the pack |
|---|---|---|
| A | About 11 Wh over runs 1 and 2 and the sweeps, plus 3 Wh taken directly | About 15 Wh, or 1.0 Ah |
| B | About 14 Wh in run 3 | About 15 Wh, or 1.0 Ah |

Pack A's cells are printed "9900 mAh". No 18650 cell holds that much; about
3.5 Ah is the limit, and a measured 1 Ah is typical of cells sold with such
labels.

## Hub output against load

![Hub output voltage against load current](sweep.svg)

The electronic load was stepped from 0 to 3 A in 0.25 A steps on one port.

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

Where the voltage goes at 2.5 A:

| Section | Voltage lost | Resistance |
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
  0.01 V at every step, so the load tester's voltage reading can be trusted.
- A shorter cable and different test leads made no difference to the loss.

## Limits of this test

- Pack current was never measured. Capacity figures depend on the assumed 90%
  hub efficiency.
- Pack A was not recharged between runs, and run 1 mixed two loads, so there is
  no single clean discharge of pack A from full.
- With two ports loaded in run 3, the voltage at the electronic load's port was
  not measured; 4.6 V is assumed from the single-port sweep and the other
  port's reading.
- The 12.0 V cutoff was overshot by 0.4 to 0.7 V in both completed runs.

## Files

| File | Contents |
|---|---|
| [data/run1.csv](data/run1.csv), [run2.csv](data/run2.csv), [run3.csv](data/run3.csv) | Time, seconds since load on, pack volts, volts and amps at the load tester, every 5 seconds |
| [data/sweep1.csv](data/sweep1.csv), [sweep2.csv](data/sweep2.csv), [sweep3.csv](data/sweep3.csv) | The three sweeps. The `pack_v` column is the multimeter: on the pack in sweep 1, on the load tester's input in sweep 2, at the end of the USB cable in sweep 3 |
| [scripts/battery_monitor.py](scripts/battery_monitor.py) | The discharge monitor |
| [scripts/sweep.py](scripts/sweep.py) | The load sweep |

The scripts ran on lauren in `~/battery-test`, which also holds the photos of
the USB tester taken once a minute during run 3.
