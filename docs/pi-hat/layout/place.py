"""Where everything sits. Millimetres, seen from above the finished stack.

x runs from the Pi's SD-card end to its USB jacks, y from the GPIO edge to the HDMI edge;
(0, 0) is the Pi's corner. The copper of both boards is on the underside.
"""
X0, Y0, X1, Y1 = -8, -32, 64, 60          # both boards; the Pi's jacks begin near x = 66
PEGS = [(3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5)]   # over the Pi's mounting holes
PEG_HOLE = 3.2
P = 2.54
GX = [round(8.37 + P * k, 3) for k in range(-6, 22)]          # pin sites line up with the Pi header
SITE_ROWS = {-2.54: 6, 10.16: 6}                              # preferred strips: row y -> cost in mm of track
ROW_COST = 16                                                 # any other place on the 0.1 inch grid
FIXED = {'5V_PI': [(-1, -2.54), (0, -2.54), (1, -2.54)], 'GND': [(2, -2.54), (8, -2.54)]}

# ref: (x, y, rotation). Through-hole parts sit on top; the others hang under the top board.
TOP = {
 'U1': (6, -18.8, 0), 'J1': (58, -18.4, 0), 'J9': (41, -24, 180), 'JP1': (23, -9, 0), 'C2': (22, -14.5, 0),
 'C8': (10, 3, 0), 'LED2': (19, 3, 0), 'LED1': (26, 3, 0), 'C3': (23, 19, 0),
 'U6': (-6.2, 32, 90), 'J7': (-5, 57, 90), 'J5': (8, 55, 0), 'J8': (21, 57, 90), 'J3': (34, 55, 0), 'J4': (50.5, 55, 0),
 'C12': (38, 45, 0), 'C16': (53, 44, 0),
}
UNDER = {
 'Q3': (0, -16.5, 180), 'Q1': (-4, -2, 0), 'U3': (-4.5, 5, 90), 'Q4': (9, -15.5, 0), 'R22': (6, -20, 0), 'R21': (0, -21, 0), 'C6': (0, -23.5, 0),
 'C7': (14.5, -15, 90), 'R5': (14.5, -19.5, 90), 'R4': (14.5, -24, 90), 'C5': (-5, -17, 90), 'C4': (-5, -9, 90),
 'D1': (31, -17, 90), 'R1': (28, -25, 0), 'R2': (28, -22, 0), 'C1': (-3, 36.5, 0),
 'C9': (12, 6.5, 0), 'R6': (17.5, 6.5, 0), 'R3': (31.5, 5, 0),
 'D2': (-3.5, 13.2, 0), 'R9': (9, 13.5, 0), 'R10': (2, 36.5, 0), 'R11': (7, 36.5, 0), 'JP2': (13, 36, 90), 'JP3': (17.5, 36, 90),
 'J6': (-4.7, 44, 90),
 'U7': (8.5, 45, 90), 'C18': (3.5, 45.5, 90), 'R16': (12.5, 41, 0), 'R17': (8, 50, 90), 'R18': (10.7, 50, 90), 'R19': (13.4, 50, 90), 'Q2': (17.5, 49, 0), 'R20': (21.5, 49, 90),
 'U4': (31, 42, 90), 'C10': (26.5, 41, 90), 'R7': (26.5, 45.5, 90), 'C11': (31, 46.5, 0), 'C13': (32, 50, 90), 'R12': (36, 50, 90), 'R13': (39, 50, 90),
 'U5': (47, 41, 90), 'C14': (43.5, 38, 0), 'R8': (43.5, 41, 90), 'C15': (47.5, 45, 0), 'C17': (57, 49.5, 90), 'R14': (50.5, 50, 90), 'R15': (53, 50, 90),
}
WIDTH = {**dict.fromkeys(['VBAT_IN', 'VBAT_SW', '5V_AON', 'PI_SW', '5V_PI', 'GND'], 2), **dict.fromkeys(['5V_LIDAR', '5V_HUSKY', 'VRP', 'ESP_5V'], 1)}
CLASSES = [0.5, 1.0, 1.6]      # track widths, mm
CLEAR = 0.32                   # never less than this between nets: the V-bit cuts 0.25
# keep these pads together: from, to, millimetres allowed for free
TETHER = ['C10.1 U4.1 3', 'C14.1 U5.1 3', 'C18.1 U7.5 3', 'C5.1 Q3.1 4', 'C4.1 U1.VOUT 5', 'C3.1 U1.VOUT 12', 'C2.1 U1.VRP 8', 'C1.1 U6.0 6', 'C9.1 Q1.1 8',
          'C8.1 Q1.1 12', 'C12.1 J3.1 12', 'C13.1 J3.1 5', 'C16.1 J4.4 12', 'C17.1 J4.4 5', 'C6.1 Q3.1 6', 'C11.1 U4.4 3', 'C15.1 U5.4 3', 'D1.1 J9.2 12', 'U3.6 Q1.3 5', 'U3.5 Q1.4 3', 'R22.1 Q3.4 8']
GAP = 0.9                      # room left between small parts
import json as _j, os as _o    # anneal.py's result replaces the starting places above
_f = _o.environ.get('PIHAT_PLACED') or _o.path.join(_o.path.dirname(_o.path.abspath(__file__)), 'placed.json')
if _o.path.exists(_f):
    for _r, _v in _j.load(open(_f)).items(): (TOP if _r in TOP else UNDER)[_r] = tuple(_v)
