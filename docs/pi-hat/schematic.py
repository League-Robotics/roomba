#!/usr/bin/env python3
"""Draw the Pi hat schematic and check it. Run: python3 schematic.py

Each sheet is drawn from parts and wires at coordinates. The netlist is then
worked out from that geometry (touching wires, pins and same-named labels) and
compared with EXPECT below, so a wire that misses its pin is an error.
Writes schematic.html, netlist.txt and bom.csv next to this file.
"""
import csv, html, os, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
esc = html.escape
PARTS = {}      # ref -> (value, note)
SHEETS = []


class Sheet:
    def __init__(s, title, w, h):
        s.title, s.w, s.h = title, w, h
        s.out, s.wires, s.pins, s.labels, s.nc = [], [], [], [], []
        s.geo, s.flags, s.dots = [], [], []     # for kicad_export.py
        SHEETS.append(s)

    # --- drawing helpers
    def line(s, x1, y1, x2, y2, c='#111', w=1.6):
        s.out.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{c}" stroke-width="{w}"/>')

    def text(s, x, y, t, a='start', cls='t', c='#111'):
        s.out.append(f'<text x="{x}" y="{y}" text-anchor="{a}" class="{cls}" fill="{c}">{esc(t)}</text>')

    def path(s, d, fill='none', w=1.6):
        s.out.append(f'<path d="{d}" fill="{fill}" stroke="#111" stroke-width="{w}"/>')

    def part(s, ref, val, note=''):
        assert ref not in PARTS, ref
        PARTS[ref] = (val, note)

    def pin(s, ref, num, x, y):
        s.pins.append((f'{ref}.{num}', x, y))

    # --- connectivity
    def wire(s, *pts):
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            assert x1 == x2 or y1 == y2, (pts,)
            s.wires.append((x1, y1, x2, y2))
            s.line(x1, y1, x2, y2, '#0a6b2f', 1.8)

    def label(s, x, y, net, side='r'):
        """Net flag; the flag body lies to the right (r) or left (l) of the point, or above (u)."""
        s.labels.append((net, x, y)); s.flags.append((net, x, y, side))
        w = len(net) * 7.9 + 12
        col = '#b3261e' if net.startswith(('5V', '3V3', 'PI_3V3', 'VBAT_SW')) else '#1b4f9c'
        if side == 'u':
            s.out.append(f'<path d="M{x} {y}v-8" stroke="{col}" stroke-width="1.8"/>'
                         f'<path d="M{x-8} {y-8}h16" stroke="{col}" stroke-width="2.4"/>')
            s.text(x, y - 13, net, 'middle', 'n', col)
            return
        d = 1 if side == 'r' else -1
        s.out.append(f'<path d="M{x} {y}l{8*d} -9h{w*d}v18h{-w*d}z" fill="#fff" stroke="{col}" stroke-width="1.3"/>')
        s.text(x + d * (8 + w / 2), y + 4, net, 'middle', 'n', col)

    def gnd(s, x, y):
        s.labels.append(('GND', x, y)); s.flags.append(('GND', x, y, 'gnd'))
        s.line(x, y, x, y + 6)
        for i, hw in enumerate((10, 6.5, 3)):
            s.line(x - hw, y + 6 + 4 * i, x + hw, y + 6 + 4 * i)

    def noconn(s, x, y):
        s.nc.append((x, y))
        s.out.append(f'<path d="M{x-4} {y-4}l8 8M{x+4} {y-4}l-8 8" stroke="#888" stroke-width="1.6"/>')

    # --- parts
    def two(s, kind, ref, val, x1, y1, x2, y2, note='', tx=None):
        """Two-pin part from pin 1 (x1,y1) to pin 2 (x2,y2). Diodes: pin 1 = cathode, 2 = anode."""
        s.part(ref, val, note)
        s.pin(ref, 1, x1, y1); s.pin(ref, 2, x2, y2)
        s.geo.append(('two', kind, ref, val, x1, y1, x2, y2, tx))
        vert = x1 == x2
        L = (y2 - y1) if vert else (x2 - x1)
        g = 1 if L > 0 else -1
        half = {'R': 14, 'C': 3, 'CP': 3, 'D': 7, 'TVS': 7, 'LED': 7, 'JSW': 14, 'JP': 10}[kind]
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        a = f'<g transform="translate({mx} {my}) rotate({90*g if vert else (0 if g>0 else 180)})">'
        ln = lambda x, y, X, Y: f'<line x1="{x}" y1="{y}" x2="{X}" y2="{Y}" stroke="#111" stroke-width="1.7"/>'
        h = abs(L) / 2
        b = ln(-h, 0, -half, 0) + ln(half, 0, h, 0)
        if kind == 'R':
            b += '<rect x="-14" y="-6" width="28" height="12" fill="#fffbe6" stroke="#111" stroke-width="1.6"/>'
        elif kind in ('C', 'CP'):
            b += ln(-3, -10, -3, 10) + ln(3, -10, 3, 10)
            if kind == 'CP':
                b += ln(-12, -8, -6, -8) + ln(-9, -11, -9, -5)
        elif kind in ('D', 'TVS', 'LED'):
            b += '<path d="M7 -7L7 7L-6 0z" fill="#fffbe6" stroke="#111" stroke-width="1.6"/>' + ln(-7, -8, -7, 8)
            if kind == 'TVS':
                b += ln(-7, -8, -11, -8) + ln(-7, 8, -3, 8)
            if kind == 'LED':
                b += '<path d="M0 -10l-5 -7m0 4v-4h4M7 -11l-5 -7m0 4v-4h4" fill="none" stroke="#111"/>'
        elif kind == 'JSW':     # 2-pin header; the switch itself is off the board (dashed)
            b += ('<rect x="-20" y="-6" width="40" height="12" fill="#fffbe6" stroke="#8a1c1c" stroke-width="1.8"/>'
                  '<circle cx="-14" r="2.5"/><circle cx="14" r="2.5"/>'
                  '<path d="M-14 -6V-32M14 -6V-32M-14 -32L11 -43" fill="none" stroke="#111" stroke-width="1.5" stroke-dasharray="4 3"/>')
        elif kind == 'JP':
            b += '<circle cx="-8" r="4" fill="#fff" stroke="#111"/><circle cx="8" r="4" fill="#fff" stroke="#111"/>'
        s.out.append(a + b + '</g>')
        if vert:
            X = mx + (tx if tx is not None else 14)
            an = 'start' if X > mx else 'end'
            s.text(X, my - 1, ref, an, 'r'); s.text(X, my + 12, val, an, 'v')
        else:
            s.text(mx, my + 20 if kind == 'JSW' else my - 10, f'{ref}  {val}', 'middle', 'v')
            if kind == 'JSW':
                s.text(mx, my - 50, 'main switch, on the panel', 'middle', 'v')

    def box(s, ref, val, x, y, w, h, pins, note='', sub=''):
        """pins: (number, name, side l/r/t, coordinate along that side). Pins stick out 20."""
        s.part(ref, val, note)
        s.geo.append(('box', ref, val, x, y, w, h, pins))
        s.out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#fffbe6" stroke="#8a1c1c" stroke-width="2"/>')
        ty = y + h + 30 if any(p[2] == 't' for p in pins) else y - 8
        s.text(x + w / 2, ty - 14, ref, 'middle', 'r'); s.text(x + w / 2, ty, val, 'middle', 'v')
        if sub:
            s.text(x + w / 2, y + h + 15, sub, 'middle', 'v')
        for num, name, side, c in pins:
            if side == 'l':
                s.line(x - 20, c, x, c); s.pin(ref, num, x - 20, c)
                s.text(x + 5, c + 4, name, 'start', 'p'); s.text(x - 3, c - 3, str(num), 'end', 'q')
            elif side == 'r':
                s.line(x + w, c, x + w + 20, c); s.pin(ref, num, x + w + 20, c)
                s.text(x + w - 5, c + 4, name, 'end', 'p'); s.text(x + w + 3, c - 3, str(num), 'start', 'q')
            else:
                s.line(c, y - 20, c, y); s.pin(ref, num, c, y - 20)
                s.text(c, y + 14, name, 'middle', 'p'); s.text(c + 4, y - 5, str(num), 'start', 'q')

    def pmos(s, ref, val, x, y, note='', flip=False):
        """P-MOSFET lying on a horizontal line from (x,y) to (x+100,y), gate at (x+50,y+50). Drain left; flip = source left."""
        s.part(ref, val, note); s.geo.append(('pmos', ref, val, x, y, flip))
        d, so = (x + 100, x) if flip else (x, x + 100)
        s.pin(ref, '5-8 D', d, y); s.pin(ref, '4 G', x + 50, y + 50); s.pin(ref, '1-3 S', so, y)
        t = f'translate({x} {y})' if not flip else f'translate({x + 100} {y}) scale(-1 1)'
        s.out.append(f'<g transform="{t}"><path d="M0 0H30V22M70 22V0H100M22 22H36M43 22H57M64 22H78M28 30H72M50 30V50M50 22V8H70M44 22L50 14L56 22z'
                     'M30 0V-12H43M57 -12H70V0M43 -18V-6L57 -12zM57 -18V-6" fill="none" stroke="#111" stroke-width="1.6"/></g>')
        s.text(x + 50, y - 40, ref, 'middle', 'r'); s.text(x + 50, y - 26, val, 'middle', 'v')
        s.text(d + (4 if not flip else -4), y + 14, 'D', 'start' if not flip else 'end', 'q'); s.text(so + (-4 if not flip else 4), y + 14, 'S', 'end' if not flip else 'start', 'q')

    def nmos(s, ref, val, x, y, note=''):
        """N-MOSFET: gate at (x,y), drain at (x+50,y-30), source at (x+50,y+30)."""
        s.part(ref, val, note); s.geo.append(('nmos', ref, val, x, y, False))
        s.pin(ref, '1 G', x, y); s.pin(ref, '3 D', x + 50, y - 30); s.pin(ref, '2 S', x + 50, y + 30)
        s.out.append(f'<path transform="translate({x} {y})" d="M0 0H25M25 -14V14M31 -16V-8M31 -4V4M31 8V16M31 -12H50V-30M31 12H50V30M31 0H50V12M32 0L40 -4V4z" fill="none" stroke="#111" stroke-width="1.6"/>')
        s.text(x + 60, y - 3, ref, cls='r'); s.text(x + 60, y + 10, val, cls='v')

    # --- netlist
    def groups(s):
        on = lambda px, py, w: min(w[0], w[2]) <= px <= max(w[0], w[2]) and min(w[1], w[3]) <= py <= max(w[1], w[3])
        n = len(s.wires); par = list(range(n))
        def f(i):
            while par[i] != i: i = par[i]
            return i
        for i, a in enumerate(s.wires):
            for j, b in enumerate(s.wires):
                if i < j and any(on(*p, q) for p, q in ((a[:2], b), (a[2:], b), (b[:2], a), (b[2:], a))):
                    par[f(i)] = f(j)
        at = defaultdict(lambda: ([], []))
        def key(x, y):
            for i, w in enumerate(s.wires):
                if on(x, y, w): return f(i)
            return (x, y)
        for name, x, y in s.pins: at[key(x, y)][0].append(name)
        for net, x, y in s.labels: at[key(x, y)][1].append(net)
        ncs = {key(x, y) for x, y in s.nc}
        # junction dots
        ends = defaultdict(int)
        for w in s.wires:
            for p in (w[:2], w[2:]): ends[p] += 1
        for _, x, y in s.pins: ends[(x, y)] += 1
        for p in list(ends):
            thru = sum(1 for w in s.wires if on(*p, w) and p not in (w[:2], w[2:]))
            if ends[p] + 2 * thru >= 3 and any(on(*p, w) for w in s.wires):
                s.dots.append(p)
                s.out.append(f'<circle cx="{p[0]}" cy="{p[1]}" r="3.4" fill="#0a6b2f"/>')
        return at, ncs


# ====================================================== sheet 1: battery to 5 V
s = Sheet('1. Battery in, main switch, 5 V supply', 1240, 330)
s.box('J1', 'XT30 (male)', 50, 90, 70, 100, [(2, '+', 'r', 120), (1, '−', 'r', 170)], 'Pin 1 is minus, as in the KiCad footprint. Battery in; 3 A fuse stays at the battery tap')
s.wire((140, 170), (140, 200)); s.gnd(140, 200)
s.wire((140, 120), (180, 120))
s.two('JSW', 'J9', 'Molex .156", 2 pins', 180, 120, 240, 120, 'Latching 0.156 inch header; two wires to a panel switch rated 5 A at 24 V DC')
s.wire((240, 120), (600, 120))
s.label(335, 120, 'VBAT_SW', 'u')
s.two('TVS', 'D1', 'SMAJ24A', 280, 120, 280, 200, 'Clamps plug-in spikes below the regulator 50 V limit', tx=-14); s.gnd(280, 200)
s.two('R', 'R1', '100k 1%', 395, 120, 395, 180)
s.two('R', 'R2', '15k 1%', 395, 180, 395, 240); s.gnd(395, 240)
s.wire((395, 180), (460, 180)); s.wire((460, 180), (460, 190))
s.two('C', 'C1', '100n', 460, 190, 460, 240); s.gnd(460, 240)
s.wire((395, 180), (385, 180)); s.label(385, 180, 'VBAT_SENSE', 'l')
s.box('U1', 'Pololu D36V50F5', 620, 90, 140, 170,
      [('VIN', 'VIN', 'l', 120), ('VRP', 'VRP', 'l', 170), ('EN', 'EN', 'l', 230), ('VOUT', 'VOUT', 'r', 120), ('PG', 'PG', 'r', 170), ('GND', 'GND', 'r', 230)],
      '5 V 5.5 A module, #4091, 25.4 x 25.4 mm', 'EN open = always on')
s.noconn(600, 230); s.noconn(780, 170)
s.wire((600, 170), (570, 170)); s.two('CP', 'C2', '100µ 35V', 570, 170, 570, 230, 'Electrolytic, after the reverse protection', tx=-14); s.gnd(570, 230)
s.wire((780, 230), (780, 245)); s.gnd(780, 245)
s.wire((780, 120), (1090, 120)); s.label(1090, 120, '5V_AON')
s.two('CP', 'C3', '100µ 10V', 850, 120, 850, 200); s.gnd(850, 200)
s.two('C', 'C4', '100n', 940, 120, 940, 200); s.gnd(940, 200)
s.two('R', 'R3', '2k2', 1020, 120, 1020, 170); s.two('LED', 'LED1', 'green, 5 V on', 1020, 220, 1020, 170); s.gnd(1020, 220)
# LED1 pin 1 = cathode (bottom), pin 2 = anode (top)

# ====================================================== sheet 2: switched supplies
s = Sheet('2. Switched supplies (ESP32 turns each on and off)', 1240, 820)
y = 100
s.label(60, y, '5V_AON', 'u')
s.wire((60, y), (340, y))
s.two('C', 'C5', '1µ', 110, y, 110, y + 45); s.gnd(110, y + 45)
s.pmos('Q3', 'DMP2022LSS', 340, y, 'Pi power switch: P-MOSFET, 16 mΩ at 4.5 V, SO-8', flip=True)
s.two('C', 'C6', '100n', 250, y, 250, y + 70, 'Slows turn-on to limit inrush'); s.two('R', 'R21', '100k', 310, y, 310, y + 70, 'Keeps the Pi off by default')
s.wire((250, y + 70), (390, y + 70)); s.wire((390, y + 50), (390, y + 70)); s.two('R', 'R22', '10k', 390, y + 70, 390, 220)
s.nmos('Q4', 'BSS138', 340, 250, 'N-MOSFET, SOT-23: turns Q3 on'); s.gnd(390, 280)
s.wire((440, y), (570, y))
s.label(90, 250, 'EN_PI', 'l'); s.two('R', 'R4', '1k', 90, 250, 150, 250); s.wire((150, 250), (340, 250))
s.wire((180, 250), (180, 240)); s.two('JP', 'JP1', 'PI ON', 180, 190, 180, 240, '2-pin header; fit a jumper to force the Pi on without ESP32 firmware', tx=-14)
s.wire((180, 190), (185, 190)); s.label(185, 190, '3V3_ESP')
s.two('C', 'C7', '10µ', 210, 250, 210, 310, 'Holds the Pi on about 2 s through an ESP32 reset'); s.gnd(210, 310)
s.two('R', 'R5', '220k', 285, 250, 285, 310); s.gnd(285, 310)
s.pmos('Q1', 'DMP2022LSS', 570, y, 'Ideal diode: P-MOSFET, 16 mΩ at 4.5 V, SO-8')
s.box('U3', 'LTC4412', 570, 200, 100, 90,
      [(1, 'VIN', 'l', 230), (3, 'CTL', 'l', 270), (5, 'GATE', 't', 620), (6, 'SENSE', 'r', 230), (4, 'STAT', 'r', 250), (2, 'GND', 'r', 270)],
      'Ideal diode controller, ThinSOT-6')
s.wire((620, 150), (620, 180)); s.wire((550, 230), (550, 100)); s.wire((690, 230), (690, 100))
s.wire((550, 270), (550, 290)); s.gnd(550, 290); s.wire((690, 270), (690, 290)); s.gnd(690, 290); s.noconn(690, 250)
s.wire((670, 100), (1090, 100)); s.label(1090, 100, '5V_PI')
s.two('CP', 'C8', '100µ 10V', 790, 100, 790, 180); s.gnd(790, 180)
s.two('C', 'C9', '100n', 890, 100, 890, 180); s.gnd(890, 180)
s.two('R', 'R6', '2k2', 980, 100, 980, 150); s.two('LED', 'LED2', 'blue, Pi on', 980, 200, 980, 150); s.gnd(980, 200)
s.text(790, 262, 'Q1 + U3 pass current only toward the Pi, so USB-C on the', cls='v')
s.text(790, 277, 'Pi cannot push current back into this board.', cls='v')


def small(s, y, u, en, out, c0, r0):
    s.label(60, y, '5V_AON', 'u'); s.wire((60, y), (320, y))
    s.two('C', f'C{c0}', '1µ', 150, y, 150, y + 45); s.gnd(150, y + 45)
    s.box(u, 'TPS22918', 340, y - 20, 120, 130,
          [(1, 'VIN', 'l', y), (3, 'ON', 'l', y + 80), (6, 'VOUT', 'r', y), (5, 'QOD', 'r', y + 25), (4, 'CT', 'r', y + 55), (2, 'GND', 'r', y + 85)],
          'Load switch, 2 A, SOT-23-6')
    s.label(210, y + 80, en, 'l'); s.wire((210, y + 80), (320, y + 80))
    s.two('R', f'R{r0}', '10k', 260, y + 80, 260, y + 130); s.gnd(260, y + 130)
    s.wire((480, y), (480, y + 25)); s.wire((480, y), (1090, y)); s.label(1090, y, out)
    s.wire((480, y + 55), (540, y + 55)); s.two('C', f'C{c0+1}', '1n', 540, y + 55, 540, y + 105); s.gnd(540, y + 105)
    s.wire((480, y + 85), (480, y + 100)); s.gnd(480, y + 100)
    s.two('CP', f'C{c0+2}', '100µ 10V', 790, y, 790, y + 80, 'Near the connector'); s.gnd(790, y + 80)
    s.two('C', f'C{c0+3}', '100n', 890, y, 890, y + 80); s.gnd(890, y + 80)


small(s, 400, 'U4', 'EN_LIDAR', '5V_LIDAR', 10, 7)
small(s, 630, 'U5', 'EN_HUSKY', '5V_HUSKY', 14, 8)

# ====================================================== sheet 3: ESP32
# Pins in physical order, seen from the component side with USB-C at the top (Eric's photos, 2026-12-21).
s = Sheet('3. Power manager: ESP32-C6 SuperMini (always on)', 1240, 470)
Y = lambda i: 90 + 35 * i
L = ['TX', 'RX', '0', '1', '2', '3', '4', '5', '6', '7']
R = ['5V', 'GND', '3V3', '20', '19', '18', '15', '14', '9', '8']
s.box('U6', 'ESP32-C6 SuperMini', 520, 65, 180, 365,
      [(n, n if n in ('TX', 'RX') else 'GPIO' + n, 'l', Y(i)) for i, n in enumerate(L)] +
      [(n, 'GPIO' + n if n.isdigit() else n, 'r', Y(i)) for i, n in enumerate(R)],
      'On two 10-pin sockets, rows 15.24 mm apart. Not the C3 version', 'USB-C at the top, seen from the component side')
for i in (0, 1, 6, 7): s.noconn(500, Y(i))
s.wire((500, Y(2)), (390, Y(2))); s.label(390, Y(2), 'VBAT_SENSE', 'l')
s.wire((500, Y(3)), (450, Y(3))); s.two('R', 'R10', '1k', 390, Y(3), 450, Y(3)); s.wire((390, Y(3)), (180, Y(3))); s.label(180, Y(3), 'PI_HALTED', 'l')
s.two('R', 'R11', '100k', 210, Y(3), 210, Y(3) + 50); s.gnd(210, Y(3) + 50)
s.wire((500, Y(4)), (390, Y(4))); s.label(390, Y(4), 'EN_LIDAR', 'l')
s.wire((500, Y(5)), (390, Y(5))); s.label(390, Y(5), 'EN_PI', 'l')
for i, jp, net in ((8, 'JP2', 'I2C_SDA'), (9, 'JP3', 'I2C_SCL')):
    s.wire((500, Y(i)), (440, Y(i))); s.two('JP', jp, 'solder, open', 440, Y(i), 380, Y(i), 'Close JP2 and JP3 to let the Pi read battery state over I2C')
    s.wire((380, Y(i)), (330, Y(i))); s.label(330, Y(i), net, 'l')
s.two('D', 'D2', 'SS14', 720, Y(0), 800, Y(0), 'Lets you plug USB into the ESP32 with the hat on'); s.wire((800, Y(0)), (830, Y(0))); s.label(830, Y(0), '5V_AON')
s.wire((720, Y(1)), (760, Y(1)), (760, Y(1) + 5)); s.gnd(760, Y(1) + 5)
s.wire((720, Y(2)), (830, Y(2))); s.label(830, Y(2), '3V3_ESP')
s.wire((720, Y(5)), (770, Y(5))); s.two('R', 'R9', '1k', 830, Y(5), 770, Y(5)); s.label(830, Y(5), 'SHUTDOWN_REQ')
s.wire((720, Y(7)), (830, Y(7))); s.label(830, Y(7), 'EN_HUSKY')
for i in (3, 4, 6, 8, 9): s.noconn(720, Y(i))
for i, t in ((6, 'on-board LED, boot pin: left alone'), (8, 'BOOT button: left alone'), (9, 'on-board colour LED, boot pin: left alone')):
    s.text(745, Y(i) + 4, t, cls='v')

# ====================================================== sheet 4: Pi header
s = Sheet('4. Raspberry Pi 4 header (40 pins)', 1240, 530)
names = ['3V3', '5V', 'GPIO2', '5V', 'GPIO3', 'GND', 'GPIO4', 'GPIO14', 'GND', 'GPIO15', 'GPIO17', 'GPIO18', 'GPIO27', 'GND',
         'GPIO22', 'GPIO23', '3V3', 'GPIO24', 'GPIO10', 'GND', 'GPIO9', 'GPIO25', 'GPIO11', 'GPIO8', 'GND', 'GPIO7', 'GPIO0', 'GPIO1',
         'GPIO5', 'GND', 'GPIO6', 'GPIO12', 'GPIO13', 'GND', 'GPIO19', 'GPIO16', 'GPIO26', 'GPIO20', 'GND', 'GPIO21']
use = {1: 'PI_3V3', 17: 'PI_3V3', 2: '5V_PI', 4: '5V_PI', 3: 'I2C_SDA', 5: 'I2C_SCL', 7: 'PI>LIDAR', 29: 'LIDAR>PI', 8: 'PI>ROOMBA', 10: 'ROOMBA>PI',
       11: 'BRC_PULL', 13: 'SHUTDOWN_REQ', 37: 'PI_HALTED', 32: 'PI>HUSKY', 33: 'HUSKY>PI', 24: 'PI>SPARE', 21: 'SPARE>PI'}
py = lambda n: 80 + 20 * ((n - 1) // 2)
s.box('J2', '2×20 socket, 0.1"', 520, 60, 200, 420, [(n, names[n-1], 'l' if n % 2 else 'r', py(n)) for n in range(1, 41)], 'Stacks on the Pi')
for n in range(1, 41):
    x, d = (500, -1) if n % 2 else (740, 1)
    if n in use:
        s.wire((x, py(n)), (x + 50 * d, py(n))); s.label(x + 50 * d, py(n), use[n], 'r' if d > 0 else 'l')
    elif names[n-1] == 'GND':
        far = x + 215 * d
        s.wire((x, py(n)), (far, py(n)))
    else:
        s.noconn(x, py(n))
s.wire((285, py(9)), (285, py(39) + 5)); s.gnd(285, py(39) + 5)
s.wire((955, py(6)), (955, py(34) + 25)); s.gnd(955, py(34) + 25)

# ====================================================== sheet 5: connectors
s = Sheet('5. Connectors to the LiDAR, HuskyLens, Roomba and spares', 1240, 640)
s.box('J3', 'LiDAR: XH 2.54 mm, 5 pins', 430, 70, 90, 140, [(i + 1, n, 'l', 90 + 25 * i) for i, n in enumerate(['VCC', 'TX', 'RX', 'GND', '–'])], 'RPLIDAR C1; order from datasheet fig. 2-5')
s.label(330, 90, '5V_LIDAR', 'l'); s.wire((330, 90), (410, 90))
s.wire((410, 115), (240, 115)); s.two('R', 'R12', '1k', 180, 115, 240, 115); s.wire((180, 115), (170, 115)); s.label(170, 115, 'LIDAR>PI', 'l')
s.wire((410, 140), (250, 140), (250, 165)); s.two('R', 'R13', '1k', 190, 165, 250, 165); s.label(190, 165, 'PI>LIDAR', 'l')
s.wire((410, 165), (380, 165), (380, 200)); s.gnd(380, 200); s.noconn(410, 190)

s.box('J4', 'HuskyLens: PH 2.0 mm, 4 pins', 430, 300, 90, 115, [(i + 1, n, 'l', 320 + 25 * i) for i, n in enumerate(['TX', 'RX', 'GND', 'VCC'])], 'Order from DFRobot SEN0305 wiki')
s.wire((410, 320), (350, 320)); s.two('R', 'R14', '1k', 290, 320, 350, 320); s.wire((290, 320), (170, 320)); s.label(170, 320, 'HUSKY>PI', 'l')
s.wire((410, 345), (250, 345), (250, 370)); s.two('R', 'R15', '1k', 190, 370, 250, 370); s.label(190, 370, 'PI>HUSKY', 'l')
s.wire((410, 370), (350, 370), (350, 380)); s.gnd(350, 380)
s.wire((410, 395), (395, 395), (395, 430), (330, 430)); s.label(330, 430, '5V_HUSKY', 'l')

# Roomba
s.box('U7', '74AHCT1G126', 760, 80, 100, 110, [(1, 'OE', 'l', 105), (2, 'A', 'l', 135), (3, 'GND', 'l', 165), (5, 'VCC', 'r', 105), (4, 'Y', 'r', 135)], '3.3 V to 5 V buffer, SOT-23-5')
s.wire((740, 105), (550, 105)); s.label(640, 105, 'PI_3V3', 'u'); s.two('R', 'R16', '100k', 550, 105, 550, 155, 'Buffer off while the Pi is off'); s.gnd(550, 155)
s.wire((740, 135), (690, 135)); s.label(690, 135, 'PI>ROOMBA', 'l')
s.wire((740, 165), (740, 180)); s.gnd(740, 180)
s.wire((880, 105), (930, 105)); s.label(930, 105, '5V_AON', 'u');
s.wire((930, 105), (1130, 105)); s.two('C', 'C18', '100n', 1130, 105, 1130, 140); s.gnd(1130, 140)
s.box('J5', 'Roomba: XH, 4 pins', 1110, 195, 90, 105, [(1, 'RXD', 'l', 205), (2, 'TXD', 'l', 230), (3, 'BRC', 'l', 255), (4, 'GND', 'l', 280)], 'Cable to mini-DIN pins 3, 4, 5, 6. Leave Vpwr (1, 2) unwired')
s.wire((880, 135), (930, 135)); s.two('R', 'R17', '330', 930, 135, 990, 135); s.wire((990, 135), (1050, 135), (1050, 205), (1090, 205))
s.wire((1090, 230), (930, 230)); s.two('R', 'R18', '10k', 870, 230, 930, 230); s.wire((870, 230), (760, 230)); s.label(760, 230, 'ROOMBA>PI', 'l')
s.two('R', 'R19', '20k', 820, 230, 820, 290); s.gnd(820, 290)
s.wire((1090, 280), (1070, 280), (1070, 300)); s.gnd(1070, 300)
s.nmos('Q2', 'BSS138', 930, 360, 'N-MOSFET, SOT-23. GPIO17 high pulls BRC low (wakes the Roomba)')
s.wire((980, 330), (980, 255), (1090, 255)); s.gnd(980, 390)
s.wire((930, 360), (760, 360)); s.label(760, 360, 'BRC_PULL', 'l'); s.two('R', 'R20', '100k', 860, 360, 860, 410); s.gnd(860, 410)

# spares along the bottom
def spare(ref, val, x, rows, note):
    s.box(ref, val, x, 500, 80, 115, [(i + 1, n, 'l', 520 + 25 * i) for i, (n, _) in enumerate(rows)], note)
    for i, (n, net) in enumerate(rows):
        yy = 520 + 25 * i
        s.wire((x - 20, yy), (x - 45, yy)); s.label(x - 45, yy, net, 'l')
spare('J6', 'Qwiic (JST SH, 4 pins)', 240, [('GND', 'GND'), ('3V3', 'PI_3V3'), ('SDA', 'I2C_SDA'), ('SCL', 'I2C_SCL')], 'Standard Qwiic order')
spare('J7', 'I2C header, 0.1"', 560, [('GND', 'GND'), ('3V3', 'PI_3V3'), ('SDA', 'I2C_SDA'), ('SCL', 'I2C_SCL')], 'Same order as J6')
spare('J8', 'Spare UART header, 0.1"', 880, [('GND', 'GND'), ('3V3', 'PI_3V3'), ('TX', 'PI>SPARE'), ('RX', 'SPARE>PI')], '3.3 V signals only')

# ====================================================== what should connect
EXPECT = {
 'VBAT_IN': 'J1.2 J9.1', 'VBAT_SW': 'J9.2 D1.1 R1.1 U1.VIN', 'VBAT_SENSE': 'R1.2 R2.1 C1.1 U6.0', 'VRP': 'U1.VRP C2.1',
 '5V_AON': 'U1.VOUT C3.1 C4.1 R3.1 Q3.1-3_S C6.1 R21.1 C5.1 U4.1 C10.1 U5.1 C14.1 D2.2 U7.5 C18.1', 'LED1_A': 'R3.2 LED1.2',
 'EN_PI': 'U6.3 R4.1', 'EN_PI_RC': 'R4.2 JP1.2 C7.1 R5.1 Q4.1_G', '3V3_ESP': 'U6.3V3 JP1.1',
 'PI_SW': 'Q3.5-8_D Q1.5-8_D U3.1', 'GATE3': 'Q3.4_G C6.2 R21.2 R22.1', 'Q4_D': 'R22.2 Q4.3_D', 'GATE': 'Q1.4_G U3.5',
 '5V_PI': 'Q1.1-3_S U3.6 C8.1 C9.1 R6.1 J2.2 J2.4', 'LED2_A': 'R6.2 LED2.2',
 'EN_LIDAR': 'U6.2 U4.3 R7.1', 'EN_HUSKY': 'U6.14 U5.3 R8.1', 'CT_L': 'U4.4 C11.1', 'CT_H': 'U5.4 C15.1',
 '5V_LIDAR': 'U4.6 U4.5 C12.1 C13.1 J3.1', '5V_HUSKY': 'U5.6 U5.5 C16.1 C17.1 J4.4',
 'ESP_5V': 'U6.5V D2.1', 'SHUTDOWN_REQ': 'R9.1 J2.13', 'SHDN_ESP': 'R9.2 U6.18', 'PI_HALTED': 'J2.37 R11.1 R10.1', 'HALT_ESP': 'R10.2 U6.1',
 'SDA_ESP': 'U6.6 JP2.1', 'SCL_ESP': 'U6.7 JP3.1', 'I2C_SDA': 'JP2.2 J2.3 J6.3 J7.3', 'I2C_SCL': 'JP3.2 J2.5 J6.4 J7.4',
 'PI_3V3': 'J2.1 J2.17 U7.1 R16.1 J6.2 J7.2 J8.2',
 'PI>LIDAR': 'J2.7 R13.1', 'LIDAR_RX': 'R13.2 J3.3', 'LIDAR>PI': 'J2.29 R12.1', 'LIDAR_TX': 'R12.2 J3.2',
 'PI>HUSKY': 'J2.32 R15.1', 'HUSKY_RX': 'R15.2 J4.2', 'HUSKY>PI': 'J2.33 R14.1', 'HUSKY_TX': 'R14.2 J4.1',
 'PI>ROOMBA': 'J2.8 U7.2', 'BUF_Y': 'U7.4 R17.1', 'ROOMBA_RXD': 'R17.2 J5.1', 'ROOMBA_TXD': 'J5.2 R18.2', 'ROOMBA>PI': 'R18.1 R19.1 J2.10',
 'BRC_PULL': 'J2.11 Q2.1_G R20.1', 'BRC': 'Q2.3_D J5.3', 'PI>SPARE': 'J2.24 J8.3', 'SPARE>PI': 'J2.21 J8.4',
 'GND': 'J1.1 D1.2 R2.2 C1.2 C2.2 U1.GND C3.2 C4.2 LED1.1 C5.2 Q4.2_S C7.2 R5.2 U3.2 U3.3 C8.2 C9.2 LED2.1 '
        'U4.2 R7.2 C10.2 C11.2 C12.2 C13.2 U5.2 R8.2 C14.2 C15.2 C16.2 C17.2 U6.GND R11.2 '
        'J2.6 J2.9 J2.14 J2.20 J2.25 J2.30 J2.34 J2.39 J3.4 J4.3 U7.3 R16.2 C18.2 R19.2 J5.4 Q2.2_S R20.2 J6.1 J7.1 J8.1',
}
NC_OK = {'U1.EN', 'U1.PG', 'U3.4', 'U6.TX', 'U6.RX', 'U6.4', 'U6.5', 'U6.20', 'U6.19', 'U6.15', 'U6.9', 'U6.8', 'J3.5'} | {f'J2.{n}' for n in range(1, 41) if n not in use and names[n-1] != 'GND'}


def check():
    nets, anon, ncpins, err = defaultdict(set), [], set(), []
    for sh in SHEETS:
        at, ncs = sh.groups()
        for k, (pins, labs) in at.items():
            pins = {p.replace(' ', '_') for p in pins}
            if len(set(labs)) > 1: err.append(f'{sh.title}: labels shorted: {set(labs)}')
            if k in ncs: ncpins |= pins; continue
            if labs: nets[labs[0]] |= pins
            else: anon.append(pins)
    got = {frozenset(v) for v in list(nets.values()) + anon}
    want = {k: frozenset(v.split()) for k, v in EXPECT.items()}
    for k, v in want.items():
        if v not in got:
            near = max(got, key=lambda g: len(g & v))
            err.append(f'{k}: missing {sorted(v - near)} extra {sorted(near - v)}')
    for g in got - set(want.values()): err.append(f'drawn but not expected: {sorted(g)}')
    if ncpins != NC_OK: err.append(f'no-connects differ: {sorted(ncpins ^ NC_OK)}')
    allp = [p for v in want.values() for p in v]
    if len(allp) != len(set(allp)): err.append('a pin is in two nets')
    return err, want


def main():
    err, want = check()
    for e in err: print('ERROR', e)
    with open(f'{HERE}/netlist.txt', 'w') as f:
        for k in sorted(want): f.write(f'{k}: {" ".join(sorted(want[k]))}\n')
    with open(f'{HERE}/bom.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['ref', 'value', 'note'])
        for r in sorted(PARTS, key=lambda r: (r.rstrip('0123456789'), int(''.join(c for c in r if c.isdigit())))): w.writerow([r, *PARTS[r]])
    STYLE = '''body{font:15px sans-serif;margin:16px;color:#111;background:#fff}h1{font-size:20px}h2{font-size:16px;margin:26px 0 6px}
    svg{border:1px solid #999;width:100%;max-width:1700px;display:block;background:#fff}svg text{font-family:sans-serif}
    .r{font-size:12px;font-weight:700}.v{font-size:11.5px}.p{font-size:11.5px}.q{font-size:9.5px}.n{font-size:11.5px;font-weight:600}
    table{border-collapse:collapse}td,th{border:1px solid #bbb;padding:3px 9px;text-align:left;font-size:13.5px}th{background:#eee}li{margin:5px 0;max-width:900px}'''
    with open(f'{HERE}/notes.html') as f: notes = f.read()
    with open(f'{HERE}/schematic.html', 'w') as f:
        f.write(f'<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>Minotaur Pi hat: schematic (draft 3)</title><style>{STYLE}</style>'
                '<h1>Minotaur Pi hat: schematic, draft 3 (2026-12-21)</h1><p>Flags with the same name are connected, also across sheets. '
                'Red flags are supplies, blue are signals; “PI&gt;LIDAR” means the Pi talks and the LiDAR listens. '
                '<a href="./">Block diagram</a> · <a href="stack.html">how the boards stack</a> · <a href="pi-hat-kicad.pdf">KiCad version (PDF)</a> · <a href="bom.csv">parts list</a> · <a href="netlist.txt">netlist</a></p>')
        for sh in SHEETS:
            f.write(f'<h2>{esc(sh.title)}</h2><svg viewBox="0 0 {sh.w} {sh.h}">{"".join(sh.out)}</svg>\n')
        f.write(notes + '</html>\n')
    print(f'{len(PARTS)} parts, {len(want)} nets, {len(err)} errors')
    sys.exit(bool(err))


if __name__ == '__main__':
    main()
