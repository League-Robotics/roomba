# Roomba Raspberry Interface board (Archie Systems, P/N 4700-0004D)

This note covers the adapter board that plugs onto a Raspberry Pi's 40-pin header and connects the Pi to a Roomba's serial port. Some of it is confirmed fact and some is inference. Each section says which.

## What is printed on the board

| Where | Marking |
|---|---|
| Front | "Roomba Raspberry Interface", Archie Systems, P/N 4700-0004D |
| Back | 01895Q-Y83951-170405 |
| Logic IC | 74LS126A |
| Power IC | MP24670N / FB771738 (as read off the chip) |
| Connectors | 40-pin Pi header socket; cable to a mini-DIN plug; P1, P2, P3 (keyed 8-pin IDC headers, 2×4) |

**Provenance:** No public listing, datasheet or schematic turned up for "Archie Systems" or P/N 4700-0004D. It looks like a small-batch or in-house board. The last field on the back, `170405`, reads like a date code (2017-04-05), which fits the Raspberry Pi 3 era.

## What the board does (summary)

The board does two jobs, the same two that every Pi-to-Roomba adapter has to do:

1. **Power.** It steps the Roomba's raw battery voltage (about 14–17 V) down to 5 V for the Pi.
2. **Logic levels.** It connects the Roomba Open Interface (OI) serial port, which uses 0–5 V TTL, to the Pi's UART, which uses 3.3 V and is not 5 V tolerant.

With this board, the Pi runs from the Roomba's battery and controls the Roomba over `/dev/serial0` using the iRobot Open Interface protocol.

## The Roomba side: the Open Interface mini-DIN port

This section is fact, from the iRobot Roomba 500/600 and Create 2 OI specs. The Roomba's port is a **7-pin female mini-DIN**. If the plug on our cable has 6 pins, one of them is probably just not populated.

| Mini-DIN pin | Name | Function |
|---|---|---|
| 1, 2 | Vpwr | Unregulated battery + (about 14.4 V nominal, higher while charging) |
| 3 | RXD | Serial **into** the Roomba, 0–5 V |
| 4 | TXD | Serial **out of** the Roomba, 0–5 V |
| 5 | BRC | Baud Rate Change. A low pulse wakes a sleeping Roomba or changes the baud rate. |
| 6, 7 | GND | Battery ground |

Default baud rate is **115200** 8N1 on 500/600-series and Create 2. Older 400-series and Roomba Discovery use 57600.

## Power section: MPS MP2467 buck converter (inferred)

No part called "MP24670N" exists. The marking is almost certainly **MP2467DN**, with "D" misread as "0". The MP2467DN is a Monolithic Power Systems **2.5 A, 36 V, 500 kHz step-down (buck) converter** in an SOIC-8 package with exposed pad. It takes 6–36 V in, and its output is set by a resistor divider. The second line, `FB771738`, is a lot/date code, not part of the part number.

That matches the job exactly: Roomba Vpwr in, 5 V out to the Pi's 5 V pins (header pins 2 and 4). Things to know:

- **Don't power the Pi from USB and the board at the same time.** On the Pi, the header 5 V and the USB 5 V are the same rail, so two supplies would fight each other.
- **Battery drain.** The Pi will slowly drain the Roomba's battery, including while the Roomba is "off". Unplug it when the robot is stored.
- **Current limit.** The Roomba's Vpwr pins are fused or current-limited inside the robot. A Pi 3 draws up to about 1 A at 5 V, which is about 0.4 A from the battery. That is within the buck's rating but may be at the Roomba port's limit. A Pi 4 or 5 with peripherals may brown out. If the Pi reboots at random, suspect power first.

## Logic section: 74LS126A quad tri-state buffer (partly inferred)

The 74LS126 contains four non-inverting buffers. Each has an **active-high** output enable; on the '125 the enable is active-low. Running from 5 V, it is a reasonable level translator in one direction:

- **Pi TX → Roomba RXD (fact).** The LS-TTL input threshold is about 2.0 V, so the Pi's 3.3 V output reads as a clean high. The buffer then drives the Roomba's RXD line with 5 V logic.
- **Roomba TXD → Pi RX (inferred).** An LS-TTL high output is only about 3.4–3.6 V, so a buffer could drive the Pi directly, with only a small margin above 3.3 V. More likely, the board uses a resistor divider or series resistor on this line. This needs tracing to confirm.
- **BRC (inferred).** One buffer channel probably drives BRC from a Pi GPIO. That lets software wake the Roomba (pulse BRC low) without anyone pressing a button.
- **The enable pins (inferred).** Tying an enable to a GPIO lets the Pi tri-state its lines, so the board stays quiet while the Pi boots. That matters because the Pi's UART pins send console output at power-up.

## P1, P2, P3 (unknown)

These are three keyed 2×4 IDC headers. Nothing published identifies them. Here are some likely uses, roughly from most to least likely:

- Breakouts of spare Pi GPIO, I²C or 3.3 V/5 V/GND, for adding sensors or bumper add-ons.
- A ribbon-cable connection to a second board, such as a display, a sensor deck or a second robot interface.
- Alternate or pass-through connections for the Roomba serial signals.

The bench procedure below will settle it in about ten minutes.

## Bench procedure to confirm the pinout

Do all of this with the board **off the Pi** and a multimeter in continuity mode, unless a step says otherwise.

1. **Mini-DIN → board.** Find which board nets the cable's pins land on: Vpwr, GND, RXD, TXD, BRC.
2. **Buck output.** Check continuity from the buck's output (the inductor/output-capacitor node) to Pi header pins 2/4. Check GND to pins 6/9/14/20/25/30/34/39.
3. **UART.** Check continuity from Pi header pin 8 (GPIO14, TXD) and pin 10 (GPIO15, RXD) to the 74LS126 pins or to resistors. In the 74LS126 pinout, the buffer inputs are 2/5/9/12, the outputs are 3/6/8/11, the enables are 1/4/10/13, Vcc is 14 and GND is 7.
4. **Enables.** Trace each enable pin. If it goes to 5 V, that buffer is always on. If it goes to a header pin, write down the GPIO number; the software will need to drive it high.
5. **BRC.** Find which buffer output, or which header pin, reaches mini-DIN pin 5.
6. **P1–P3.** Check each pin for continuity to the Pi header pins and to the power rails.
7. **Powered test.** Plug into the Roomba with the Pi **removed**. Measure the buck output: it should be 5.0–5.2 V. Only then fit the Pi.

Record the results in the table below.

| Signal | Pi header pin / GPIO | Notes |
|---|---|---|
| Roomba RXD (from Pi TX) | 8 / GPIO14 (expected) | |
| Roomba TXD (to Pi RX) | 10 / GPIO15 (expected) | |
| BRC | ? | |
| Buffer enable(s) | ? | Not found. No free GPIO other than GPIO22-24 (the header inputs) is loaded by the board. |
| 5 V from buck | 2, 4 (expected) | |
| P1, P2, P3 | P1 = GPIO22 (header pin 15), P2 = GPIO23 (pin 16), P3 = GPIO24 (pin 18) | Three identical headers; on the board P2 is left, P1 middle, P3 right. Pins 1, 2, 3, 5, 7: ground (meter, spare board). Pin 6: 3.3 V, pin 8: 5 V (analyzer, approximate: no ground lead at the time). Pin 4: input to the Pi. With all three pin 4s tied to pin 6, GPIO22, 23 and 24 all went from low to high (2026-12-20). Driving the GPIOs high does not move pin 4, so it works as an input only. Header-to-GPIO order found by unplugging the pin 4 links one at a time, P1 then P2 then P3: GPIO22, 23, 24 dropped in that order. |

### Read from a photo of the silkscreen (2026-12-20)

Photo: `Ifcard-20261220-093606.jpg` in the Roomba project on photos.home.

- **H holes.** A row of plated holes beside the 40-pin socket breaks out unused Pi pins. The number after H is the Pi header pin:
  H3 = GPIO2, H5 = GPIO3, H7 = GPIO4, H8 = GPIO14 (TXD), H10 = GPIO15 (RXD), H19 = GPIO10, H21 = GPIO9, H23 = GPIO11, H26 = GPIO7,
  H27 = GPIO0, H29 = GPIO5, H31 = GPIO6, H33 = GPIO13, H35 = GPIO19, H37 = GPIO26, H38 = GPIO20, H40 = GPIO21.
  More may be hidden under the cable. GND3 and GND4 are at the two ends of the row.
- **Pins 11, 12 and 13 (GPIO17, 18, 27)** have traces that run into the board beside those of 15, 16 and 18. Destination unknown;
  one could be BRC. Don't use them for anything else until traced.
- **Header inputs.** R1-R3 are 1k and R4, R5 are 2k, which looks like a 1k/2k divider on each pin 4 (5 V in gives 3.3 V at the GPIO).
  Not confirmed: with a plain divider, driving the GPIO high should have moved pin 4, and it did not in the 2026-12-20 test.
- A 1k and a 2k also sit next to J1 (the robot cable), probably the same divider on the robot's TXD.

### Hat pin map (from photos, 2026-12-20; not yet checked by Eric)

A 5x7 cm perf board (0.1 inch grid, 24 columns by 18 rows) sits on top of the interface board on female headers.
Photos: `Ifcard-hat-20261220-114245.jpg` and `-114300.jpg`. Seen from above with the column letters upright, row 1 is the
row nearest the letters. Column 24 is printed "D" (a second D); it is called X here.

| Row 16 column | D | E | F | G | H | I | J | K | L | M | R | S | T | U |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| H hole (Pi header pin) | 37 | 35 | 33 | 31 | 29 | 27 | 26 | 23 | 21 | 19 | 10 | 7 | 5 | 3 |
| GPIO | 26 | 19 | 13 | 6 | 5 | 0 | 7 | 11 | 9 | 10 | 15 (RXD) | 4 | 3 | 2 |

C16 is H40 (GPIO21), with no pin fitted. N16 to Q16 have no H hole under them.

| | Column | Row 1 | Row 2 | Row 3 | Row 4 |
|---|---|---|---|---|---|
| P3 | F | pin 2, ground | pin 4, GPIO24 | pin 6, 3.3 V | pin 8, 5 V |
| P1 | L | pin 2, ground | pin 4, GPIO22 | pin 6, 3.3 V | pin 8, 5 V |
| P2 | S | pin 2, ground | pin 4, GPIO23 | pin 6, 3.3 V | pin 8, 5 V |

The odd pins (1, 3, 5, 7: ground) are one column to the left (E, K, R), with nothing fitted. Pin 2 is put at row 1 because the
traces from R1 and R3, which go to pin 4, point at row 2. Check that with a meter before applying power.

## Pi software setup

- In `/boot/firmware/config.txt` (older images: `/boot/config.txt`), set `enable_uart=1`. On Pi 3, 4 and Zero W, also add `dtoverlay=disable-bt` (or `miniuart-bt`). That puts the full PL011 UART on GPIO14/15 and keeps Bluetooth off it.
- Turn off the serial login console (`raspi-config` → Interface → Serial: login shell **no**, hardware **yes**). Otherwise the console sends output to the Roomba at boot.
- Open `/dev/serial0` at 115200 8N1. Here is a minimal smoke test, which puts the OI in Safe mode and plays a beep:

  ```python
  import serial, time
  s = serial.Serial("/dev/serial0", 115200, timeout=1)
  s.write(bytes([128]))          # Start
  time.sleep(0.1)
  s.write(bytes([131]))          # Safe mode
  s.write(bytes([140, 0, 1, 72, 32, 141, 0]))  # define song 0 (one note), play it
  ```

- If the Roomba doesn't respond, it may be asleep. Press Clean, or pulse BRC low for about 500 ms once you know which GPIO drives it.

## References

- iRobot Create 2 / Roomba 600 Open Interface spec (connector pinout, BRC, commands): https://anrg.usc.edu/ee579/spring2016/Roomba/iRobot_Roomba_600_Open_Interface_Spec.pdf
- MP2467DN (2.5 A, 36 V, 500 kHz buck) datasheet mirror: https://www.alldatasheet.net/html-pdf/552112/MPS/MP2467DN/116/2/MP2467DN.html
- Create2Pi, an open-source HAT with the same architecture (buck + level shifter): https://github.com/OYTIS/Create2Pi
- Create 2 serial to 3.3 V logic (iRobot app note): https://cdn.hackaday.io/files/1835247851890816/Create_2_Serial_to_33V_Logic.pdf
- TU Ilmenau, a simple 5 V serial interface for a Pi on a Roomba (resistor-divider approach): https://www.tu-ilmenau.de/en/university/departments/department-of-electrical-engineering-and-information-technology/profile/institutes-and-groups/applied-media-systems-group/research-and-study-projects/research-projects/raspberry-pi-serial-interface-for-roomba-robots
- Roomba DIN pinout: https://pinouts.ru/Electronics/irobot_roomba_serial.shtml
