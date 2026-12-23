#!/usr/bin/env python3
"""ESP32 gateway board: schematic and netlist check. Run: python3 schematic.py
Uses the drawing and checking code of ../pi-hat/schematic.py. Writes schematic.html, netlist.txt, bom.csv."""
import csv, html, importlib.util, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
_s = importlib.util.spec_from_file_location('pihat_schematic', os.path.join(HERE, '..', 'pi-hat', 'schematic.py')); K = importlib.util.module_from_spec(_s); _s.loader.exec_module(K)
K.PARTS.clear(); K.SHEETS.clear(); PARTS, SHEETS, Sheet = K.PARTS, K.SHEETS, K.Sheet
DROK = 'DROK 3 A buck module'

def npn(s, ref, x, y, note=''):
    """Base at (x,y), collector (x+50,y-30), emitter (x+50,y+30). TO-92 pins 1 E, 2 B, 3 C."""
    s.part(ref, '2N3904', note); s.pin(ref, '2 B', x, y); s.pin(ref, '3 C', x + 50, y - 30); s.pin(ref, '1 E', x + 50, y + 30)
    s.out.append(f'<circle cx="{x+38}" cy="{y}" r="22" fill="#fffbe6" stroke="#8a1c1c" stroke-width="1.6"/><path transform="translate({x} {y})" d="M0 0H30M30 -13V13M30 -6L50 -18V-30M30 6L50 18V30M47 9L50 18L40 17z" fill="none" stroke="#111" stroke-width="1.8"/>')
    s.text(x + 66, y - 2, ref, cls='r'); s.text(x + 66, y + 11, '2N3904', cls='v')

def buck(s, ref, x, y, note, en=True):
    s.box(ref, DROK, x, y, 130, 110, [('IN', 'IN+', 'l', y + 30), ('EN', 'EN', 'l', y + 80), ('VO', 'VO+', 'r', y + 30), ('GND', 'GND', 'r', y + 80)], note)
    s.wire((x + 150, y + 80), (x + 150, y + 100)); s.gnd(x + 150, y + 100)

# ------------------------------------------------ 1: always-on side, from the DIN plug
s = Sheet('1. Roomba plug and ESP32: on whenever the Roomba has a battery', 1300, 420)
s.box('J2', 'Roomba cable, XH 5 pins', 40, 70, 90, 160, [(1, 'Vpwr', 'r', 90), (2, 'GND', 'r', 120), (3, 'RXD', 'r', 150), (4, 'TXD', 'r', 180), (5, 'BRC', 'r', 210)], 'To the mini-DIN: 1 Vpwr (DIN 1, 2), 2 GND (DIN 6, 7), 3 RXD (DIN 3), 4 TXD (DIN 4), 5 BRC (DIN 5)')
s.wire((150, 90), (440, 90)); s.wire((150, 120), (190, 120)); s.gnd(190, 120)
for y, n in ((150, 'ROOMBA_RXD'), (180, 'ROOMBA_TXD'), (210, 'BRC')): s.wire((150, y), (175, y)); s.label(175, y, n)
s.two('CP', 'C1', '100µ 35V', 330, 90, 330, 160); s.gnd(330, 160)
buck(s, 'U1', 460, 60, 'Set to 5 V. Feeds only the ESP32, about 0.5 W, so the DIN plug (200 mA) can carry it', 0); s.noconn(440, 140)
s.wire((610, 90), (680, 90)); s.two('D', 'D1', '1N5817', 740, 90, 680, 90, 'Lets you plug USB into the ESP32 with the board on'); s.wire((740, 90), (850, 90))
L = [('TX', 'TX', 'ESP_TX'), ('RX', 'RX', 'ESP_RX'), ('0', '0', 'ROOMBA_TX3'), ('1', '1', 'RXD_ESP'), ('2', '2', 'EN_PER'), ('3', '3', 'EN_PI'), ('4', '4', 0), ('5', '5', 0), ('6', '6', 'SDA'), ('7', '7', 'SCL')]
Rr = [('5V', '5V', 0), ('GND', 'GND', 0), ('3V3', '3V3', '3V3'), ('20', '20', 'BUTTON'), ('19', '19', 0), ('18', '18', 'BRC_ESP'), ('15', '15', 0), ('14', '14', 0), ('9', '9', 0), ('8', '8', 0)]
s.box('U4', 'ESP32-C6 SuperMini', 870, 70, 170, 300, [(n, t, 'r', 90 + 29 * i) for i, (n, t, _) in enumerate(L)] + [(n, t, 'l', 90 + 29 * i) for i, (n, t, _) in enumerate(Rr)], 'On two 10-pin sockets, rows 15.24 mm apart. Drawn mirrored so 5 V is on the left')
for i, (n, _, net) in enumerate(L):
    y = 90 + 29 * i
    if net: s.wire((1060, y), (1085, y)); s.label(1085, y, net)
    else: s.noconn(1060, y)
for i, (n, _, net) in enumerate(Rr):
    y = 90 + 29 * i
    if n == '5V': continue
    if n == 'GND': s.wire((850, y), (815, y)); s.gnd(815, y); continue
    if net: s.wire((850, y), (825, y)); s.label(825, y, net, 'l')
    else: s.noconn(850, y)
for i, (r, v, a, b, note) in enumerate([('R7', '1k', 'RXD_ESP', 'ROOMBA_RXD', 'The Roomba takes 3.3 V here'), ('R10', '1k', 'BRC_ESP', 'BRC', 'Wake line; firmware must drive it low or let go, never high'), ]):
    y = 290 + 45 * i; s.label(170, y, a, 'l'); s.wire((170, y), (185, y)); s.two('R', r, v, 185, y, 245, y, note); s.wire((245, y), (260, y)); s.label(260, y, b)
s.label(480, 290, 'ROOMBA_TXD', 'l'); s.wire((480, 290), (495, 290)); s.two('R', 'R8', '10k', 495, 290, 555, 290, 'With R9: 5 V down to 3.3 V'); s.wire((555, 290), (620, 290)); s.label(620, 290, 'ROOMBA_TX3')
s.two('R', 'R9', '20k', 585, 290, 585, 350); s.gnd(585, 350)

# ------------------------------------------------ 2: battery side, two switched supplies
s = Sheet('2. Battery, fuse and the two supplies the ESP32 switches', 1300, 670)
s.box('J1', 'XT30 (male)', 40, 80, 70, 90, [(2, '+', 'r', 100), (1, '−', 'r', 150)], 'Battery. The two big holes also take bare wires')
s.wire((130, 150), (130, 175)); s.gnd(130, 175); s.wire((130, 100), (170, 100))
s.box('F1', 'mini blade fuse, 5 A', 190, 80, 80, 40, [(1, '', 'l', 100), (2, '', 'r', 100)], 'Holder for a small car fuse. Keep the fuse at the battery end too: this one cannot protect the cable'); s.wire((290, 100), (330, 100)); s.label(330, 100, 'VBAT_F')
def channel(y, u, c, ra, rb, qa, qb, en, out, tag, force):
    s.wire((90, y), (640, y)); s.label(90, y, 'VBAT_F', 'l')
    s.two('R', ra, '100k', 260, y, 260, y + 70, f'Keeps {tag} off until the ESP32 says so'); s.wire((260, y + 70), (260, y + 110)); s.wire((260, y + 110), (400, y + 110))
    s.label(75, y + 140, en, 'l'); s.wire((75, y + 140), (90, y + 140)); s.two('R', rb, '10k', 90, y + 140, 150, y + 140); s.wire((150, y + 140), (210, y + 140))
    npn(s, qb, 210, y + 140, 'Turns the one below off'); s.gnd(260, y + 170)
    npn(s, qa, 400, y + 110, 'Holds EN low = off'); s.gnd(450, y + 140); s.wire((450, y + 80), (450, y + 50), (640, y + 50))
    if force: s.wire((350, y + 110), (350, y + 130)); s.two('JP', 'JP1', 'FORCE ON', 350, y + 130, 350, y + 170, 'Jumper fitted: Pi stays on, whatever the ESP32 does', tx=12); s.gnd(350, y + 170)
    buck(s, u, 660, y - 30, f'{tag}')
    return y
y = channel(250, 'U2', 'C2', 'R1', 'R2', 'Q1', 'Q2', 'EN_PI', '5V_PI', 'the Pi', True)
s.wire((810, 250), (860, 250)); s.two('D', 'D2', '1N5822', 930, 250, 860, 250, 'A Pi powered by its own plug cannot feed back. Set U2 to about 5.4 V to make up for it'); s.wire((930, 250), (1090, 250)); s.label(1090, 250, '5V_PI')
s.two('CP', 'C4', '100µ 35V', 1010, 250, 1010, 320); s.gnd(1010, 320)
y = channel(470, 'U3', 'C3', 'R3', 'R4', 'Q3', 'Q4', 'EN_PER', '5V_PER', 'the peripherals', False)
s.wire((810, 470), (1090, 470)); s.label(1090, 470, '5V_PER'); s.two('CP', 'C5', '100µ 35V', 1010, 470, 1010, 540); s.gnd(1010, 540)
for i, c in enumerate(('C2', 'C3')):
    x = 480 + 130 * i; s.label(x - 5, 60, 'VBAT_F', 'l'); s.wire((x - 5, 60), (x + 10, 60)); s.two('CP', c, '100µ 35V', x + 10, 60, x + 10, 130, f'Right at the input of U{i+2}'); s.gnd(x + 10, 130)

# ------------------------------------------------ 3: Pi, button, display
s = Sheet('3. Pi, button and display', 1300, 230)
s.box('J3', 'Pi cable, 0.1", 5 pins', 60, 50, 110, 150, [(1, '5V', 'r', 70), (2, '5V', 'r', 98), (3, 'GND', 'r', 126), (4, 'Pi TXD', 'r', 154), (5, 'Pi RXD', 'r', 182)], 'Straight to Pi header pins 2, 4, 6, 8, 10')
s.wire((190, 70), (230, 70)); s.wire((190, 98), (230, 98)); s.wire((230, 70), (230, 98)); s.wire((230, 70), (250, 70)); s.label(250, 70, '5V_PI'); s.wire((190, 126), (330, 126)); s.gnd(330, 126)
for yy, r, n in ((154, 'R6', 'ESP_RX'), (182, 'R5', 'ESP_TX')): s.wire((190, yy), (230, yy)); s.two('R', r, '1k', 230, yy, 290, yy); s.wire((290, yy), (360, yy)); s.label(360, yy, n)
s.label(560, 90, 'BUTTON', 'l'); s.wire((560, 90), (600, 90)); s.box('SW1', 'push button', 620, 70, 80, 40, [(1, '', 'l', 90), (2, '', 'r', 90)], 'Press: Pi on, or a gentle shutdown. Set in firmware'); s.wire((720, 90), (750, 90)); s.gnd(750, 90)
s.box('J8', 'display, 0.1", 4 pins', 980, 50, 110, 130, [(1, 'GND', 'l', 70), (2, '3V3', 'l', 98), (3, 'SDA', 'l', 126), (4, 'SCL', 'l', 154)], 'Spare, for a small I2C display later')
s.wire((960, 70), (900, 70)); s.gnd(900, 70)
for yy, n in ((98, '3V3'), (126, 'SDA'), (154, 'SCL')): s.wire((960, yy), (940, yy)); s.label(940, yy, n, 'l')

# ------------------------------------------------ 4: pass-throughs
s = Sheet('4. Pass-throughs: plug in, plug out, and a row of holes on each wire so you can cut and rewire', 1300, 400)
def through(x, dev, w, host, names, nets, vi, gi, title, dn, hn):
    n = len(names); ys = [80 + 42 * i for i in range(n)]
    s.box(dev, dn, x, 50, 90, 42 * n + 20, [(i + 1, t, 'r', ys[i]) for i, t in enumerate(names)], title + ', to the device')
    s.box(host, hn, x + 450, 50, 90, 42 * n + 20, [(i + 1, t, 'l', ys[i]) for i, t in enumerate(names)], title + ', to the Pi side')
    s.part(w, f'2 rows of {n} holes', 'Cut the trace between the two holes and solder a wire where you want it')
    for i, yy in enumerate(ys):
        a, b = x + 210, x + 330
        s.pin(w, f'a{i+1}', a, yy); s.pin(w, f'b{i+1}', b, yy)
        if i == vi:
            s.wire((x + 110, yy), (a, yy)); s.wire((b, yy), (x + 430, yy)); s.wire((a, yy), (a, yy - 25)); s.label(a, yy - 25, '5V_PER')
        else: s.wire((x + 110, yy), (x + 430, yy))
        if i == gi: s.wire((x + 150, yy), (x + 150, yy + 14)); s.gnd(x + 150, yy + 14)
        for q in (a, b): s.out.append(f'<circle cx="{q}" cy="{yy}" r="6" fill="#fff" stroke="#111" stroke-width="2"/>')
        if i != vi: s.out.append(f'<path d="M{(a+b)/2-6} {yy+10}l12 -20" stroke="#b3261e" stroke-width="2"/>')
    s.text(x + 270, 42 * n + 85, f'{w}: red slash = cut here to rewire', 'middle', 'v')
through(60, 'J4', 'W1', 'J5', ['VCC', 'TX', 'RX', 'GND', 'spare'], ['', '', '', '', ''], 0, 3, 'LiDAR', 'LiDAR, XH 5 pins', 'to the Pi, XH 5 pins')
through(700, 'J6', 'W2', 'J7', ['T', 'R', '−', '+'], ['', '', '', ''], 3, 2, 'HuskyLens', 'HuskyLens, XH 4 pins', 'to the Pi, XH 4 pins')

EXPECT = {
 'VPWR': 'J2.1 C1.1 U1.IN', '5V_A': 'U1.VO D1.2', 'ESP_5V': 'D1.1 U4.5V', '3V3': 'U4.3V3 J8.2',
 'ROOMBA_RXD': 'J2.3 R7.2', 'RXD_ESP': 'R7.1 U4.1', 'ROOMBA_TXD': 'J2.4 R8.1', 'ROOMBA_TX3': 'R8.2 R9.1 U4.0', 'BRC': 'J2.5 R10.2', 'BRC_ESP': 'R10.1 U4.18',
 'VBAT_IN': 'J1.2 F1.1', 'VBAT_F': 'F1.2 R1.1 U2.IN C2.1 R3.1 U3.IN C3.1',
 'EN_PI': 'U4.3 R2.1', 'Q2_B': 'R2.2 Q2.2_B', 'OFF_PI': 'R1.2 Q2.3_C Q1.2_B JP1.1', 'EN_U2': 'Q1.3_C U2.EN',
 'EN_PER': 'U4.2 R4.1', 'Q4_B': 'R4.2 Q4.2_B', 'OFF_PER': 'R3.2 Q4.3_C Q3.2_B', 'EN_U3': 'Q3.3_C U3.EN',
 '5V_B': 'U2.VO D2.2', '5V_PI': 'D2.1 C4.1 J3.1 J3.2', '5V_PER': 'U3.VO C5.1 J4.1 W1.a1 J6.4 W2.a4',
 'PI_TXD': 'J3.4 R6.1', 'ESP_RX': 'R6.2 U4.RX', 'PI_RXD': 'J3.5 R5.1', 'ESP_TX': 'R5.2 U4.TX', 'BUTTON': 'U4.20 SW1.1', 'SDA': 'U4.6 J8.3', 'SCL': 'U4.7 J8.4',
 'L_V': 'W1.b1 J5.1', 'L_TX': 'J4.2 W1.a2 W1.b2 J5.2', 'L_RX': 'J4.3 W1.a3 W1.b3 J5.3', 'L_5': 'J4.5 W1.a5 W1.b5 J5.5',
 'H_T': 'J6.1 W2.a1 W2.b1 J7.1', 'H_R': 'J6.2 W2.a2 W2.b2 J7.2', 'H_V': 'W2.b4 J7.4',
 'GND': 'J1.1 J2.2 C1.2 U1.GND U4.GND R9.2 Q1.1_E Q2.1_E Q3.1_E Q4.1_E JP1.2 U2.GND U3.GND C2.2 C3.2 C4.2 C5.2 J3.3 SW1.2 J8.1 J4.4 W1.a4 W1.b4 J5.4 J6.3 W2.a3 W2.b3 J7.3'}
K.EXPECT = EXPECT; K.NC_OK = {'U1.EN', 'U4.4', 'U4.5', 'U4.19', 'U4.15', 'U4.14', 'U4.9', 'U4.8'}
NET = {p.split('_')[0]: n for n, v in EXPECT.items() for p in v.split()}

if __name__ == '__main__':
    err, want = K.check()
    for e in err: print('ERROR', e)
    open(f'{HERE}/netlist.txt', 'w').write(''.join(f'{k}: {" ".join(sorted(v))}\n' for k, v in sorted(want.items())))
    with open(f'{HERE}/bom.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['ref', 'value', 'note'])
        for r in sorted(PARTS, key=lambda r: (r.rstrip('0123456789'), int(''.join(c for c in r if c.isdigit())))): w.writerow([r, *PARTS[r]])
    css = 'body{font:15px/1.45 system-ui;margin:18px;color:#111;background:#fff;max-width:1500px}h1{font-size:21px}h2{font-size:16px;margin:24px 0 6px}svg{border:1px solid #999;width:100%;display:block;background:#fff}svg text{font-family:sans-serif}.r{font-size:12px;font-weight:700}.v{font-size:11.5px}.p{font-size:11.5px}.q{font-size:9.5px}.n{font-size:11.5px;font-weight:600}a{color:#0b57d0}'
    open(f'{HERE}/schematic.html', 'w').write(f'<!DOCTYPE html><meta charset="utf-8"><title>ESP32 gateway board: schematic</title><style>{css}</style><h1>ESP32 gateway board: schematic, draft 1 (2026-12-21)</h1><p><a href="./">Board</a> · <a href="bom.csv">Parts list</a>. Flags with the same name are connected.</p>' + ''.join(f'<h2>{html.escape(q.title)}</h2><svg viewBox="0 0 {q.w} {q.h}">{"".join(q.out)}</svg>' for q in SHEETS))
    print(len(PARTS), 'parts', len(want), 'nets', len(err), 'errors'); sys.exit(bool(err))
