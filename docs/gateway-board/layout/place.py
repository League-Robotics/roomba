"""ESP32 gateway board: where things sit. Millimetres, from above; copper is underneath. All parts go through the board."""
X0, Y0, X1, Y1 = 0, 0, 100, 80
P = 2.5
# ref: (x, y, rotation) of pin 1. FIXED parts are connectors and things that must sit at an edge.
FIXED = {
 'J1': (13.6, 61.5, 90), 'J2': (4.5, 20, 270), 'U4': (24, 2.3, 0), 'J3': (46, 76, 90),
 'J4': (61, 74.5, 0), 'W1': (61, 58, 0), 'J5': (61, 42, 0), 'J6': (82, 74.5, 0), 'W2': (82, 58, 0), 'J7': (82, 42, 0), 'SW1': (50, 4, 0), 'J8': (62, 4, 90)}
LOOSE = {
 'U1': (22, 38, 180), 'C1': (8, 36, 0), 'D1': (30, 34, 0), 'F1': (20, 56, 0), 'U2': (50, 56, 0), 'U3': (92, 18, 0), 'C2': (26, 48, 0), 'C3': (72, 20, 0), 'C4': (36, 70, 0), 'C5': (74, 30, 0), 'D2': (30, 74, 0),
 'Q1': (50, 40, 0), 'Q2': (50, 34, 0), 'Q3': (60, 18, 0), 'Q4': (60, 24, 0), 'JP1': (56, 46, 0), 'R1': (44, 48, 0), 'R2': (40, 30, 0), 'R3': (60, 12, 0), 'R4': (60, 30, 0), 'R5': (46, 66, 0), 'R6': (46, 62, 0),
 'R7': (10, 6, 0), 'R8': (10, 12, 0), 'R9': (10, 16, 0), 'R10': (10, 28, 0)}
HOLES = [(4, 4), (96, 4), (4, 76), (96, 76)]; HOLE = 3.2
WIDTH = {**dict.fromkeys(['VBAT_IN', 'VBAT_F', '5V_B', '5V_PI', '5V_PER', 'GND'], 2), **dict.fromkeys(['VPWR', '5V_A', 'ESP_5V'], 1)}
CLASSES = [0.8, 1.2, 2.0]; PENAL = {2.0: 1, 1.2: 1.7, .8: 3.5}
CLEAR = 0.45
GAP = 0.7
TETHER = ['C1.1 U1.IN 7', 'C2.1 U2.IN 7', 'C3.1 U3.IN 7', 'D1.2 U1.VO 8', 'F1.1 J1.2 12', 'Q1.3 U2.EN 10', 'Q3.3 U3.EN 10', 'D2.2 U2.VO 8', 'C4.1 J3.1 14']
import json as _j, os as _o
_f = _o.environ.get('GW_PLACED') or _o.path.join(_o.path.dirname(_o.path.abspath(__file__)), 'placed.json')
ALL = {**FIXED, **LOOSE}
if _o.path.exists(_f): ALL.update({k: tuple(v) for k, v in _j.load(open(_f)).items() if k in LOOSE})
TOP, UNDER, PEGS = ALL, {}, HOLES
