"""Independent check of the two saved boards: reads the .kicad_pcb files back, nothing from the router.
1 spacing between nets, 2 every net joined across both boards, 3 pins line up, 4 voltage lost in the copper."""
import sys, os, re, math, collections, json
sys.path[:0] = ['..']; import schematic as S
from shapely.geometry import LineString, Point, Polygon; from shapely import affinity; from shapely.strtree import STRtree
def sx(t):
    out = []; st = [out]
    for m in re.finditer(r'"((?:[^"\\]|\\.)*)"|([()])|([^\s()"]+)', t):
        if m[2] == '(': n = []; st[-1].append(n); st.append(n)
        elif m[2] == ')': st.pop()
        else: st[-1].append(m[1] if m[1] is not None else m[3])
    return out[0]
g = lambda n, k: next((c for c in n if isinstance(c, list) and c and c[0] == k), None)
def pad_shape(p, fx, fy, fa):
    at = [float(v) for v in g(p, 'at')[1:]]; w, h = map(float, g(p, 'size')[1:3]); a = at[2] if len(at) > 2 else 0; t = math.radians(-fa)
    x = fx + at[0] * math.cos(t) - at[1] * math.sin(t); y = fy + at[0] * math.sin(t) + at[1] * math.cos(t); off = (0, 0); d = g(p, 'drill')
    if d and g(d, 'offset'): off = tuple(map(float, g(d, 'offset')[1:3]))
    k = p[3]; r = {'circle': min(w, h) / 2, 'oval': min(w, h) / 2, 'roundrect': float((g(p, 'roundrect_rratio') or [0, 0])[1]) * min(w, h)}.get(k, 0)
    if k == 'custom':
        s = Point(0, 0).buffer(w / 2) if g(p, 'options') and g(g(p, 'options'), 'anchor')[1] == 'circle' else Polygon([(-w/2, -h/2), (w/2, -h/2), (w/2, h/2), (-w/2, h/2)])
        for q in g(p, 'primitives')[1:]:
            if q[0] == 'gr_poly': s = s.union(Polygon([tuple(map(float, c[1:3])) for c in g(q, 'pts')[1:]]))
            if q[0] == 'gr_circle': c = tuple(map(float, g(q, 'center')[1:3])); e = tuple(map(float, g(q, 'end')[1:3])); s = s.union(Point(c).buffer(math.dist(c, e)))
    elif w == h and k == 'circle': s = Point(0, 0).buffer(r)
    else: x2, y2 = w / 2 - r, h / 2 - r; s = LineString([(-x2, -y2), (x2, -y2), (x2, y2), (-x2, y2), (-x2, -y2)]).buffer(r).union(Polygon([(-x2 - .001, -y2 - .001), (x2 + .001, -y2 - .001), (x2 + .001, y2 + .001), (-x2 - .001, y2 + .001)])) if r else Polygon([(-x2, -y2), (x2, -y2), (x2, y2), (-x2, y2)])
    return affinity.translate(affinity.rotate(affinity.translate(s, *off), -a, origin=(0, 0)), x, y), (x, y)
bad = 0; items = []; allpads = collections.defaultdict(set); pins = [set(), set()]
for li, nm in enumerate(('top', 'lower')):
    t = sx(open(f'../kicad/{nm}.kicad_pcb').read()); names = {n[1]: n[2] for n in t if isinstance(n, list) and n[0] == 'net' and len(n) > 2}
    net = lambda n: (lambda v: names.get(v[-1], v[-1]) if v else '')(g(n, 'net'))
    for f in t:
        if not isinstance(f, list): continue
        if f[0] == 'footprint':
            ref = next(p[2] for p in f if isinstance(p, list) and p[0] == 'property' and p[1] == 'Reference'); at = [float(v) for v in g(f, 'at')[1:]]
            for p in f:
                if isinstance(p, list) and p[0] == 'pad' and p[2] != 'np_thru_hole':
                    s, c = pad_shape(p, at[0], at[1], at[2] if len(at) > 2 else 0); cu = [l for l in g(p, 'layers')[1:] if l.endswith('.Cu')]
                    if cu != ['B.Cu']: print('pad on the wrong side', nm, ref, p[1], cu); bad += 1
                    items.append((li, net(p), f'{ref}.{p[1]}', s, 0, c)); allpads[net(p)].add(f'{ref}.{p[1]}')
                    if re.match(r'P\d+$', ref): pins[li].add((net(p), round(c[0], 2), round(c[1], 2)))
        if f[0] == 'segment':
            a, b = (tuple(map(float, g(f, k)[1:3])) for k in ('start', 'end')); w = float(g(f, 'width')[1])
            if g(f, 'layer')[1] != 'B.Cu': bad += 1; print('track on the wrong side')
            items.append((li, net(f), 'track', LineString([a, b]).buffer(w / 2), w, (a, b)))
tree = STRtree([i[3] for i in items]); par = list(range(len(items))); mn = (9, 0)
def find(a):
    while par[a] != a: par[a] = par[par[a]]; a = par[a]
    return a
for i, s in enumerate(items):
    for j in tree.query(s[3].buffer(.3)):
        q = items[j]
        if j <= i or q[0] != s[0]: continue
        dd = s[3].distance(q[3])
        if q[1] == s[1] and s[1]:
            if dd < 1e-6: par[find(i)] = find(j)
        else:
            jp = s[2][:2] == 'JP' and q[2].split('.')[0] == s[2].split('.')[0]
            if not jp: mn = min(mn, (round(dd, 3), s[1] + ' / ' + q[1]))
            if dd < (.28 if not jp else .25): bad += 1; print('too close', round(dd, 3), s[:3], q[:3])
if pins[0] != pins[1]: bad += 1; print('pins do not line up', pins[0] ^ pins[1])
at = collections.defaultdict(list)
for i, s in enumerate(items):
    if re.match(r'P\d+\.', s[2]): at[(s[1], round(s[5][0], 2), round(s[5][1], 2))].append(i)
for v in at.values():
    for k in v[1:]: par[find(k)] = find(v[0])
import boards_nets as BN
want = BN.NET; n = 0
for k, netname in want.items():
    have = [i for i in items if i[2] == k]
    if not have or any(i[1] != netname for i in have): bad += 1; print('pad missing or on the wrong net:', k, netname)
for netname in S.EXPECT:
    gs = {find(i) for i, s in enumerate(items) if s[1] == netname}
    if len(gs) != 1: bad += 1; print('net in', len(gs), 'pieces:', netname)
    n += 1
print(f'{n} nets, {len(want)} part pins, {len(pins[0])} joining pins, closest two nets {mn[0]} mm ({mn[1]}): {bad} problems')
# voltage drop: 35 um copper, 0.49 mohm per square, 1 mohm per joining pin with its two solder joints
import numpy as np
def drop(netname, srcs, sinks):
    ids = [i for i, s in enumerate(items) if s[1] == netname]; nodes = {}; E = []
    def nd(k): return nodes.setdefault(k, len(nodes))
    for i in ids:
        s = items[i]
        if s[4]:
            pts = sorted({0.0, 1.0} | {round(LineString(s[5]).project(Point(items[j][5]), True), 4) for j in ids if items[j][0] == s[0] and not items[j][4] and items[j][3].intersects(LineString(s[5]))} | {round(LineString(s[5]).project(Point(e), True), 4) for j in ids if j != i and items[j][0] == s[0] and items[j][4] for e in items[j][5] if LineString(s[5]).distance(Point(e)) < s[4] / 2 - .01})
            P = [LineString(s[5]).interpolate(v, True) for v in pts]; K = [nd((s[0], round(p.x * 5), round(p.y * 5))) for p in P]
            for a, b, p, q in zip(K, K[1:], P, P[1:]): E.append((a, b, max(p.distance(q), .02) / s[4] * .49e-3, s, p))
            for j in ids:
                if items[j][0] == s[0] and not items[j][4]:
                    for a, p in zip(K, P):
                        if items[j][3].distance(p) < .01: E.append((nd(items[j][2] + str(items[j][0])), a, 1e-5, None, None))
            for j in ids:
                if j != i and items[j][0] == s[0] and items[j][4]:
                    for e in items[j][5]:
                        if LineString(s[5]).distance(Point(e)) < s[4] / 2 - .01:
                            p = LineString(s[5]).interpolate(LineString(s[5]).project(Point(e))); k = min(range(len(P)), key=lambda z: P[z].distance(p)); E.append((K[k], nd((s[0], round(e[0] * 5), round(e[1] * 5))), 2e-5, None, None))
    for v in at.values():
        if items[v[0]][1] == netname: E.append((nd(items[v[0]][2] + '0'), nd(items[v[1]][2] + '1'), 1e-3, None, None))
    m = len(nodes); A = np.zeros((m, m)); I = np.zeros(m); tot = sum(sinks.values())
    for a, b, r, *_ in E:
        if a != b: A[a, a] += 1 / r; A[b, b] += 1 / r; A[a, b] -= 1 / r; A[b, a] -= 1 / r
    f = lambda p: nodes[p + ('1' if p[:3] == 'J2.' else '0')]
    big = 1e5
    for p in srcs: A[f(p), f(p)] += big
    for p, i in sinks.items(): I[f(p)] -= i
    V = np.linalg.lstsq(A + np.eye(m) * 1e-9, I, rcond=None)[0]
    worst = max(((abs(V[a] - V[b]) / r / s[4], abs(V[a] - V[b]) / r, s[4], round(p.x - 100, 1), round(p.y - 100, 1), s[0]) for a, b, r, s, p in E if s and a != b), default=None)
    k = min(sinks, key=lambda p: V[f(p)]); print(f'{netname:9s} {tot:.1f} A: loses {-min(V[f(p)] for p in sinks) * 1000:5.1f} mV at {k}; hardest-worked track {worst[1]:.2f} A in {worst[2]} mm at x {worst[3]}, y {worst[4]}, {"lower" if worst[5] else "top"} board')
drop('VBAT_IN', ['J1.2'], {'J9.1': 2}); drop('VBAT_SW', ['J9.2'], {'U1.VIN': 2})
drop('5V_AON', ['U1.VOUT'], {'Q3.1': 1, 'Q3.2': 1, 'Q3.3': 1, 'U4.1': .3, 'U5.1': .3, 'D2.2': .2})
drop('PI_SW', ['Q3.5', 'Q3.6', 'Q3.7', 'Q3.8'], {'Q1.5': .75, 'Q1.6': .75, 'Q1.7': .75, 'Q1.8': .75}); drop('5V_PI', ['Q1.1', 'Q1.2', 'Q1.3'], {'J2.2': 1.5, 'J2.4': 1.5})
G = {'J2.6': .5, 'J2.9': .5, 'J2.14': .5, 'J2.20': .3, 'J2.25': .3, 'J2.30': .3, 'J2.34': .3, 'J2.39': .3, 'J3.4': .3, 'J4.3': .3, 'U6.GND': .2}
drop('GND', ['U1.GND'], G); drop('GND', ['J1.1'], {'U1.GND': 2})
sys.exit(bad > 0)
