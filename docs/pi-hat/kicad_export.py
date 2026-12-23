#!/usr/bin/env python3
"""Write kicad/pi-hat.kicad_sch from schematic.py, then have KiCad check it.

Run: python3 kicad_export.py
KiCad's own netlister reads the file back; its netlist must equal EXPECT in
schematic.py. The .kicad_sch is generated: hand edits are lost on the next run.
"""
import json, os, re, subprocess, sys, tempfile, uuid
import xml.etree.ElementTree as ET
from collections import defaultdict
import schematic as S

HERE = os.path.dirname(os.path.abspath(__file__)); K = f'{HERE}/kicad'
CLI = '/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli'
NS = uuid.UUID('6f1d1c1e-0000-4000-8000-70692d686174')
_n = 0
def uid(tag=''):
    global _n; _n += 1
    return str(uuid.uuid5(NS, f'{tag}{_n}'))
ROOT = str(uuid.uuid5(NS, 'root'))
U = 0.254                                    # mm per drawing unit: 10 units = 0.1 inch
f = lambda v: f'{round(v * U, 4):g}'
q = lambda t: '"' + str(t).replace('\\', '\\\\').replace('"', '\\"') + '"'

FP = {'J1': 'Connector_AMASS:AMASS_XT30PW-M_1x02_P2.50mm_Horizontal', 'J2': 'Connector_PinSocket_2.54mm:PinSocket_2x20_P2.54mm_Vertical',
      'J3': 'Connector_JST:JST_XH_B5B-XH-A_1x05_P2.50mm_Vertical', 'J4': 'Connector_JST:JST_PH_B4B-PH-K_1x04_P2.00mm_Vertical',
      'J5': 'Connector_JST:JST_XH_B4B-XH-A_1x04_P2.50mm_Vertical', 'J6': 'Connector_JST:JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal',
      'J7': 'Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical', 'J8': 'Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical',
      'J9': 'Connector_Molex:Molex_KK-396_A-41791-0002_1x02_P3.96mm_Vertical', 'JP1': 'Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical',
      'JP2': 'Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm', 'JP3': 'Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm',
      'D1': 'Diode_SMD:D_SMA', 'D2': 'Diode_SMD:D_SMA', 'LED1': 'LED_THT:LED_D3.0mm', 'LED2': 'LED_THT:LED_D3.0mm',
      'U1': '',  # Pololu module: footprint still to be drawn from Pololu's dimension drawing
      'U3': 'Package_TO_SOT_SMD:TSOT-23-6',
      'U4': 'Package_TO_SOT_SMD:SOT-23-6', 'U5': 'Package_TO_SOT_SMD:SOT-23-6', 'U6': 'pi-hat:ESP32-C6_SuperMini', 'U7': 'Package_TO_SOT_SMD:SOT-23-5',
      'Q1': 'Package_SO:SOIC-8_3.9x4.9mm_P1.27mm', 'Q3': 'Package_SO:SOIC-8_3.9x4.9mm_P1.27mm',
      'Q2': 'Package_TO_SOT_SMD:SOT-23', 'Q4': 'Package_TO_SOT_SMD:SOT-23'}
CAP_BIG = {'C2', 'C3', 'C8', 'C12', 'C16'}
def fp(ref):
    if ref in FP: return FP[ref]
    if ref in CAP_BIG: return 'Capacitor_THT:CP_Radial_D6.3mm_P2.50mm'
    return {'R': 'Resistor_SMD:R_0805_2012Metric', 'C': 'Capacitor_SMD:C_0805_2012Metric'}[ref[0]]

STROKE = '(stroke (width 0.254) (type default))'
def poly(pts, fill='none', dash=False):
    st = STROKE if not dash else '(stroke (width 0.15) (type dash))'
    return f'(polyline (pts {" ".join(f"(xy {f(x)} {f(-y)})" for x, y in pts)}) {st} (fill (type {fill})))'
def rect(x1, y1, x2, y2): return f'(rectangle (start {f(x1)} {f(-y1)}) (end {f(x2)} {f(-y2)}) {STROKE} (fill (type background)))'
def circ(x, y, r): return f'(circle (center {f(x)} {f(-y)}) (radius {f(r)}) {STROKE} (fill (type none)))'
def pin(num, name, x, y, ang, length, hide=False):
    return (f'(pin passive line (at {f(x)} {f(-y)} {ang}) (length {f(length)}){" (hide yes)" if hide else ""} '
            f'(name {q(name)} (effects (font (size 1.1 1.1)))) (number {q(num)} (effects (font (size 0.9 0.9)))))')

def two(kind, val, x1, y1, x2, y2):
    """Body in local coordinates, origin at pin 1, using the same shapes as the web drawing."""
    vert = x1 == x2; L = (y2 - y1) if vert else (x2 - x1); g = 1 if L > 0 else -1; h = abs(L)
    half = {'R': 14, 'C': 3, 'CP': 3, 'D': 7, 'TVS': 7, 'LED': 7, 'JSW': 20, 'JP': 12}[kind]
    c = h / 2
    T = (lambda x, y: (-g * y, g * x)) if vert else (lambda x, y: (g * x, g * y))
    P = lambda pts, **k: poly([T(c + x, y) for x, y in pts], **k)
    b = []
    if kind == 'R': b = [P([(-14, -6), (14, -6), (14, 6), (-14, 6), (-14, -6)], fill='background')]
    if kind in ('C', 'CP'): b = [P([(-3, -10), (-3, 10)]), P([(3, -10), (3, 10)])]
    if kind == 'CP': b += [P([(-12, -8), (-6, -8)]), P([(-9, -11), (-9, -5)])]
    if kind in ('D', 'TVS', 'LED'): b = [P([(7, -7), (7, 7), (-7, 0), (7, -7)], fill='background'), P([(-7, -8), (-7, 8)])]
    if kind == 'TVS': b += [P([(-7, -8), (-11, -8)]), P([(-7, 8), (-3, 8)])]
    if kind == 'LED': b += [P([(0, -10), (-5, -17)]), P([(7, -11), (2, -18)])]
    if kind == 'JP': b = [circ(*T(c - 8, 0), 4), circ(*T(c + 8, 0), 4)]
    if kind == 'JSW': b = [P([(-20, -6), (20, -6), (20, 6), (-20, 6), (-20, -6)], fill='background'), P([(-14, -6), (-14, -32), (11, -43)], dash=True), P([(14, -6), (14, -32)], dash=True)]
    a1 = {(True, 1): 270, (True, -1): 90, (False, 1): 0, (False, -1): 180}[(vert, g)]
    n1, n2 = ('K', 'A') if kind in ('D', 'TVS', 'LED') else ('1', '2')
    ex, ey = T(h, 0)
    return b, [pin(1, n1, 0, 0, a1, c - half), pin(2, n2, ex, ey, (a1 + 180) % 360, c - half)]

lib, items = {}, []
def symbol(name, ref_prefix, body, pins, hide_names=False, power=False):
    vis = '(pin_names (offset 0.5) (hide yes)) (pin_numbers (hide yes))' if hide_names else '(pin_names (offset 0.5))'
    lib[name] = (f'(symbol "pi-hat:{name}" {"(power) " if power else ""}{vis} (exclude_from_sim no) (in_bom {"no" if power else "yes"}) (on_board {"no" if power else "yes"}) '
        f'(property "Reference" {q(ref_prefix)} (at 0 0 0) (effects (font (size 1.27 1.27))))(property "Value" {q(name)} (at 0 0 0) (effects (font (size 1.27 1.27))))'
        f'(property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))(property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))'
        f'(symbol "{name}_0_1" {" ".join(body)}) (symbol "{name}_1_1" {" ".join(pins)}))')
def place(name, ref, val, x, y, rx, ry, vx, vy, just='', footprint='', note='', pins=(), hidden=False):
    J = f' (justify {just})' if just else ''; H = ' (hide yes)' if hidden else ''
    pw = ref.startswith('#')
    items.append(f'(symbol (lib_id "pi-hat:{name}") (at {f(x)} {f(y)} 0) (unit 1) (exclude_from_sim no) (in_bom {"no" if pw else "yes"}) (on_board {"no" if pw else "yes"}) (dnp no) (uuid "{uid(ref)}") '
        f'(property "Reference" {q(ref)} (at {f(rx)} {f(ry)} 0) (effects (font (size 1.27 1.27) bold){J}{" (hide yes)" if pw else ""})) '
        f'(property "Value" {q(val)} (at {f(vx)} {f(vy)} 0) (effects (font (size 1.1 1.1)){J}{H})) '
        f'(property "Footprint" {q(footprint)} (at {f(x)} {f(y)} 0) (effects (font (size 1.27 1.27)) (hide yes))) '
        f'(property "Datasheet" "" (at {f(x)} {f(y)} 0) (effects (font (size 1.27 1.27)) (hide yes))) '
        + (f'(property "Note" {q(note)} (at {f(x)} {f(y)} 0) (effects (font (size 1.27 1.27)) (hide yes))) ' if note else '')
        + f'(instances (project "pi-hat" (path "/{ROOT}" (reference {q(ref)}) (unit 1)))))')

symbol('GND', '#PWR', [poly([(0, 0), (0, 6)]), poly([(-10, 6), (10, 6)]), poly([(-6.5, 10), (6.5, 10)]), poly([(-3, 14), (3, 14)])],
       ['(pin power_in line (at 0 0 270) (length 0) (name "GND" (effects (font (size 1 1)))) (number "1" (effects (font (size 1 1)))))'], True, True)
symbol('PWR_FLAG', '#FLG', [poly([(0, 0), (0, -5), (-5, -9), (0, -13), (5, -9), (0, -5)])],
       ['(pin power_out line (at 0 0 90) (length 0) (name "~" (effects (font (size 1 1)))) (number "1" (effects (font (size 1 1)))))'], True, True)

OFF, y0 = [], 90
for i, sh in enumerate(S.SHEETS):
    if i == 3: y0 = 90
    OFF.append((70 if i < 3 else 1350, y0)); y0 += (sh.h + 9) // 10 * 10 + 50
npwr = 0
for sh, (ox, oy) in zip(S.SHEETS, OFF):
    sh.dots.clear(); sh.groups()
    items.append(f'(text {q(sh.title)} (exclude_from_sim no) (at {f(ox)} {f(oy - 10)} 0) (effects (font (size 2.5 2.5) bold) (justify left)) (uuid "{uid("t")}"))')
    items.append(f'(rectangle (start {f(ox)} {f(oy)}) (end {f(ox + sh.w)} {f(oy + sh.h)}) (stroke (width 0.15) (type default)) (fill (type none)) (uuid "{uid("r")}"))')
    for g in sh.geo:
        if g[0] == 'two':
            _, kind, ref, val, x1, y1, x2, y2, tx = g
            body, pins = two(kind, val, x1, y1, x2, y2)
            symbol(ref, ref.rstrip('0123456789'), body, pins, True)
            mx, my = ox + (x1 + x2) / 2, oy + (y1 + y2) / 2
            if x1 == x2:
                d = tx if tx is not None else 14; j = 'left' if d > 0 else 'right'
                place(ref, ref, val, ox + x1, oy + y1, mx + d, my - 5, mx + d, my + 7, j, fp(ref), S.PARTS[ref][1])
            else:
                yy = my + (16 if kind == 'JSW' else -24)
                place(ref, ref, val, ox + x1, oy + y1, mx, yy, mx, yy + 11, '', fp(ref), S.PARTS[ref][1])
        elif g[0] == 'box':
            _, ref, val, x, y, w, h, pins = g
            X0, Y0 = x - 20, y                      # symbol origin, on the grid
            ps = []
            for num, name, side, c in pins:
                ps.append(pin(num, name, *{'l': (x - 20 - X0, c - Y0, 0), 'r': (x + w + 20 - X0, c - Y0, 180), 't': (c - X0, -20, 270)}[side], 20))
            symbol(ref, ref.rstrip('0123456789'), [rect(20, 0, 20 + w, h)], ps)
            top = any(p[2] == 't' for p in pins); cy = oy + y + (h + 14 if top else -24)
            place(ref, ref, val, ox + X0, oy + Y0, ox + x + w / 2, cy, ox + x + w / 2, cy + 12, '', fp(ref), S.PARTS[ref][1])
        else:
            kind, ref, val, gx, gy, flip = g
            if kind == 'pmos':
                m = (lambda x, y: (100 - x, y)) if flip else (lambda x, y: (x, y))
                P = lambda pts, *a: poly([m(*p) for p in pts], *a)
                body = [P([(20, 0), (30, 0), (30, 22)]), P([(70, 22), (70, 0), (80, 0)]), P([(22, 22), (36, 22)]), P([(43, 22), (57, 22)]), P([(64, 22), (78, 22)]),
                        P([(28, 30), (72, 30)]), P([(50, 22), (50, 8), (70, 8)]), P([(44, 22), (50, 14), (56, 22), (44, 22)], 'outline'),
                        P([(30, 0), (30, -12), (43, -12)]), P([(57, -12), (70, -12), (70, 0)]), P([(43, -18), (43, -6), (57, -12), (43, -18)], 'outline'), P([(57, -18), (57, -6)])]
                (dx, da), (sx, sa) = ((100, 180), (0, 0)) if flip else ((0, 0), (100, 180))
                pins = [pin(n, 'D', dx, 0, da, 20, n != 5) for n in (5, 6, 7, 8)] + [pin(4, 'G', 50, 50, 90, 20)] + [pin(n, 'S', sx, 0, sa, 20, n != 1) for n in (1, 2, 3)]
                symbol(ref, 'Q', body, pins, True); place(ref, ref, val, ox + gx, oy + gy, ox + gx + 50, oy + gy - 44, ox + gx + 50, oy + gy - 30, '', fp(ref), S.PARTS[ref][1])
            else:
                body = [poly([(25, -14), (25, 14)]), poly([(31, -16), (31, -8)]), poly([(31, -4), (31, 4)]), poly([(31, 8), (31, 16)]), poly([(31, -12), (50, -12), (50, -20)]),
                        poly([(31, 12), (50, 12), (50, 20)]), poly([(31, 0), (50, 0), (50, 12)]), poly([(32, 0), (40, -4), (40, 4), (32, 0)], 'outline')]
                pins = [pin(1, 'G', 0, 0, 0, 25), pin(3, 'D', 50, -30, 270, 10), pin(2, 'S', 50, 30, 90, 10)]
                symbol(ref, 'Q', body, pins, True); place(ref, ref, val, ox + gx, oy + gy, ox + gx + 62, oy + gy - 6, ox + gx + 62, oy + gy + 6, 'left', fp(ref), S.PARTS[ref][1])
    for x1, y1, x2, y2 in sh.wires:
        if (x1, y1) != (x2, y2):
            items.append(f'(wire (pts (xy {f(ox+x1)} {f(oy+y1)}) (xy {f(ox+x2)} {f(oy+y2)})) (stroke (width 0) (type default)) (uuid "{uid("w")}"))')
    for x, y in sh.dots: items.append(f'(junction (at {f(ox+x)} {f(oy+y)}) (diameter 0) (color 0 0 0 0) (uuid "{uid("j")}"))')
    for x, y in sh.nc: items.append(f'(no_connect (at {f(ox+x)} {f(oy+y)}) (uuid "{uid("n")}"))')
    for net, x, y, side in sh.flags:
        if side == 'gnd':
            npwr += 1; place('GND', f'#PWR{npwr:03}', 'GND', ox + x, oy + y, ox + x, oy + y, ox + x, oy + y + 24, hidden=True)
            if npwr == 1: place('PWR_FLAG', '#FLG01', 'PWR_FLAG', ox + x, oy + y, ox + x, oy + y, ox + x, oy + y, hidden=True)
        else:
            a, j = {'r': (0, 'left'), 'l': (180, 'right'), 'u': (90, 'left')}[side]
            items.append(f'(global_label {q(net)} (shape passive) (at {f(ox+x)} {f(oy+y)} {a}) (fields_autoplaced yes) (effects (font (size 1.27 1.27)) (justify {j})) (uuid "{uid("l")}"))')

W, H = f(1350 + 1240 + 70), f(max(oy + sh.h for sh, (_, oy) in zip(S.SHEETS, OFF)) + 110)
with open(f'{K}/pi-hat.kicad_sch', 'w') as o:
    o.write(f'(kicad_sch (version 20250114) (generator "pi_hat_export") (generator_version "9.0") (uuid "{ROOT}") (paper "User" {W} {H})\n'
            f'(title_block (title "Minotaur Pi hat") (date "2026-12-21") (rev "draft 3") (comment 1 "Generated by docs/pi-hat/kicad_export.py"))\n(lib_symbols\n')
    o.write('\n'.join(lib.values()) + '\n)\n' + '\n'.join(items) + f'\n(sheet_instances (path "/" (page "1")))\n(embedded_fonts no))\n')
def sym_lib():   # the same symbols as a project library, so KiCad can edit them
    return '(kicad_symbol_lib (version 20241209) (generator "pi_hat_export") (generator_version "9.0")\n' + '\n'.join(v.replace('(symbol "pi-hat:', '(symbol "', 1) for v in lib.values()) + '\n)\n'
open(f'{K}/pi-hat.kicad_sym', 'w').write(sym_lib())
open(f'{K}/sym-lib-table', 'w').write('(sym_lib_table (version 7) (lib (name "pi-hat")(type "KiCad")(uri "${KIPRJMOD}/pi-hat.kicad_sym")(options "")(descr "")))\n')
stock = sorted({fp(r).split(':')[0] for r in S.PARTS if fp(r)} - {'pi-hat'})
open(f'{K}/fp-lib-table', 'w').write('(fp_lib_table (version 7)\n (lib (name "pi-hat")(type "KiCad")(uri "${KIPRJMOD}/pi-hat.pretty")(options "")(descr ""))\n'
    + ''.join(f' (lib (name "{n}")(type "KiCad")(uri "${{KICAD10_FOOTPRINT_DIR}}/{n}.pretty")(options "")(descr ""))\n' for n in stock) + ')\n')
if not os.path.exists(f'{K}/pi-hat.kicad_pro'):
    json.dump({'meta': {'filename': 'pi-hat.kicad_pro', 'version': 3}}, open(f'{K}/pi-hat.kicad_pro', 'w'), indent=2)

# ESP32-C6 SuperMini: two rows of 10, 2.54 mm pitch, 15.24 mm apart; board 18 x 25.56 mm, seen from the top, USB at the top
left = ['TX', 'RX', '0', '1', '2', '3', '4', '5', '6', '7']; right = ['5V', 'GND', '3V3', '20', '19', '18', '15', '14', '9', '8']
o = ['(footprint "ESP32-C6_SuperMini" (version 20241229) (generator "pi_hat_export") (layer "F.Cu") (descr "ESP32-C6 SuperMini on two 1x10 sockets, rows 15.24 mm apart. Origin: pin TX") (attr through_hole)',
     '(property "Reference" "REF**" (at 7.62 -3.6 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))', '(property "Value" "ESP32-C6_SuperMini" (at 7.62 26 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))']
for x, col in ((0, left), (15.24, right)):
    for i, n in enumerate(col):
        o.append(f'(pad "{n}" thru_hole {"rect" if n == "TX" else "circle"} (at {x} {round(2.54*i, 2)}) (size 1.7 1.7) (drill 1) (layers "*.Cu" "*.Mask"))')
        o.append(f'(fp_text user "{n}" (at {x + (2.1 if x == 0 else -2.1)} {round(2.54*i, 2)} 0) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.12))))')
x1, x2, y1, y2 = 7.62 - 9, 7.62 + 9, 11.43 - 12.78, 11.43 + 12.78
for lay, d, wd in (('F.SilkS', 0.11, 0.12), ('F.Fab', 0, 0.1), ('F.CrtYd', 0.5, 0.05)):
    o.append(f'(fp_rect (start {x1-d:.2f} {y1-d:.2f}) (end {x2+d:.2f} {y2+d:.2f}) (stroke (width {wd}) (type solid)) (fill no) (layer "{lay}"))')
o.append('(fp_text user "USB" (at 7.62 0.3 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))\n)')
open(f'{K}/pi-hat.pretty/ESP32-C6_SuperMini.kicad_mod', 'w').write('\n'.join(o))

# ---- KiCad reads it back
def cli(*a):
    r = subprocess.run([CLI, *a], capture_output=True, text=True)
    if r.returncode: sys.exit(f'kicad-cli {" ".join(a[:3])}: {r.stdout}{r.stderr}')
    return r.stdout
bad = 0
with tempfile.TemporaryDirectory() as t:
    cli('sch', 'export', 'netlist', '--format', 'kicadxml', '-o', f'{t}/n.xml', f'{K}/pi-hat.kicad_sch')
    got = {}
    for n in ET.parse(f'{t}/n.xml').iter('net'):
        got[n.get('name')] = frozenset(f'{p.get("ref")}.{p.get("pin")}' for p in n.iter('node'))
    real = {}
    for ref in S.PARTS:
        if ref[0] == 'Q':
            real.update({f'{ref}.5-8_D': [f'{ref}.{n}' for n in (5, 6, 7, 8)], f'{ref}.4_G': [f'{ref}.4'], f'{ref}.1-3_S': [f'{ref}.{n}' for n in (1, 2, 3)],
                         f'{ref}.1_G': [f'{ref}.1'], f'{ref}.3_D': [f'{ref}.3'], f'{ref}.2_S': [f'{ref}.2']})
    want = {k: frozenset(x for p in v.split() for x in real.get(p, [p])) for k, v in S.EXPECT.items()}
    multi = {v for v in got.values() if len(v) > 1}
    for k, v in want.items():
        if v not in multi: bad += 1; print('KiCad netlist differs at', k, sorted(max(multi, key=lambda g: len(g & v)) ^ v))
    for v in multi - set(want.values()): bad += 1; print('KiCad has an extra net', sorted(v))
    single = {next(iter(v)) for v in got.values() if len(v) == 1}
    if single != S.NC_OK: bad += 1; print('no-connects differ', sorted(single ^ S.NC_OK))
    cli('sch', 'erc', '--format', 'json', '--severity-all', '-o', f'{t}/erc.json', f'{K}/pi-hat.kicad_sch')
    viol = [v for s in json.load(open(f'{t}/erc.json'))['sheets'] for v in s['violations']]
    kinds = defaultdict(int)
    for v in viol: kinds[(v['severity'], v['type'])] += 1
    for (sev, typ), n in sorted(kinds.items()): print(f'ERC {sev}: {typ} x{n}')
    if '-v' in sys.argv:
        for v in viol[:40]: print(v['type'], v['description'], [i['description'] for i in v['items']])
cli('sch', 'export', 'pdf', '--no-background-color', '-o', f'{HERE}/pi-hat-kicad.pdf', f'{K}/pi-hat.kicad_sch')
print(f'KiCad netlist: {len(want)} nets compared, {bad} differences; ERC: {len(viol)} messages')
sys.exit(bool(bad))
