"""Independent check of the saved ../kicad/gateway.kicad_pcb: spacing, every net joined, pins on the right net, voltage lost in the copper.
uv run --with shapely --with numpy python check.py"""
import collections, math, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.dirname(HERE)]
import schematic as S, numpy as np
src = open(HERE + '/../../pi-hat/layout/check.py').read(); ns = {}
exec(src[src.index('from shapely'):src.index('bad = 0; items')].replace('from shapely', 'import re, math\nfrom shapely', 1), ns)   # the file reader and pad shapes, shared
sx, g, pad_shape, STRtree, LineString, Point = (ns[k] for k in ('sx', 'g', 'pad_shape', 'STRtree', 'LineString', 'Point'))
t = sx(open(HERE + '/../kicad/gateway.kicad_pcb').read()); items = []; wires = []; bad = 0
names = {n[1]: n[2] for n in t if isinstance(n, list) and n[0] == 'net' and len(n) > 2}; net = lambda n: (lambda v: names.get(v[-1], v[-1]) if v else '')(g(n, 'net'))
for f in t:
    if isinstance(f, list) and f[0] == 'footprint':
        ref = next(p[2] for p in f if isinstance(p, list) and p[0] == 'property' and p[1] == 'Reference'); at = [float(v) for v in g(f, 'at')[1:]]
        for p in f:
            if isinstance(p, list) and p[0] == 'pad' and p[2] != 'np_thru_hole':
                s, c = pad_shape(p, at[0], at[1], at[2] if len(at) > 2 else 0); items.append((net(p), f'{ref}.{p[1]}', s, 0, (c, c)))
                if [l for l in g(p, 'layers')[1:] if l.endswith('.Cu')] != ['B.Cu']: bad += 1; print('pad not underneath', ref)
    if isinstance(f, list) and f[0] == 'segment':
        a, b = (tuple(map(float, g(f, k)[1:3])) for k in ('start', 'end')); w = float(g(f, 'width')[1])
        items.append((net(f), 'track', LineString([a, b]).buffer(w / 2), w, (a, b))); bad += g(f, 'layer')[1] != 'B.Cu'
    if isinstance(f, list) and f[0] == 'gr_line' and g(f, 'layer')[1] == 'Dwgs.User': wires.append(tuple(tuple(map(float, g(f, k)[1:3])) for k in ('start', 'end')))
netat = lambda p: next(s[0] for s in items if s[1][0] == 'P' and s[1][1].isdigit() and math.dist(s[4][0], p) < 1e-3)
for a, b in wires:
    if netat(a) != netat(b): bad += 1; print('wire joins two nets', netat(a), netat(b))
wires = [(netat(a), a, b) for a, b in wires]
tree = STRtree([i[2] for i in items]); par = list(range(len(items) + 2 * len(wires))); mn = (9, '')
def find(a):
    while par[a] != a: a = par[a]
    return a
for i, s in enumerate(items):
    for j in tree.query(s[2].buffer(1)):
        if j <= i: continue
        q = items[j]; d = s[2].distance(q[2])
        if q[0] == s[0] and s[0]:
            if d < 1e-6: par[find(i)] = find(j)
        else:
            mn = min(mn, (round(d, 3), f'{s[1]} {s[0]} / {q[1]} {q[0]}'))
            if d < .39: bad += 1; print('too close', round(d, 3), s[:2], q[:2])
W = []
for k, (n, a, b) in enumerate(wires):
    for e, p in enumerate((a, b)): W.append((n, p, len(items) + 2 * k + e))
    par[find(len(items) + 2 * k)] = find(len(items) + 2 * k + 1)
for n, p, i in W:
    for j, s in enumerate(items):
        if s[2].distance(Point(p)) < 1e-6 and s[1][0] == 'P' and s[1][1].isdigit():
            if s[0] != n: bad += 1; print('wire on the wrong pad', n, s[:2])
            par[find(i)] = find(j)
    for m, q, j in W:
        if math.dist(p, q) < 1e-3 and m == n: par[find(i)] = find(j)
for pin, n in S.NET.items():
    h = [i for i in items if i[1] == pin]
    if not h or any(i[0] != n for i in h): bad += 1; print('pin wrong', pin, n)
for n in S.EXPECT:
    k = len({find(i) for i, s in enumerate(items) if s[0] == n})
    if k != 1: bad += 1; print('net in', k, 'pieces', n)
    used = {s[1] for s in items if s[0] == n and s[1] != 'track' and not re.match(r'P\d', s[1])}
    if used != set(S.EXPECT[n].split()) and {u.replace(' ', '_') for u in used} != {re.sub(r'_.*', '', v) for v in S.EXPECT[n].split()}: bad += 1; print('pins differ', n)
print(f'{len(S.EXPECT)} nets, {len(S.NET)} pins, {len([1 for i in items if re.match(r"P[0-9]", i[1])]) // 2} wire jumpers; closest {mn}; {bad} problems')
def drop(n, src, sinks):      # 35 um copper, 0.49 mohm a square; a wire jumper counts as 1.5 mohm
    idx = {}; E = []; nd = lambda k: idx.setdefault(k, len(idx)); I = [(i, s) for i, s in enumerate(items) if s[0] == n]
    for i, s in I:
        if not s[3]: continue
        L = LineString(s[4]); pts = {0., 1.}
        for j, q in I:
            if j != i:
                for e in q[4]:
                    if L.distance(Point(e)) < s[3] / 2: pts.add(round(L.project(Point(e), normalized=True), 4))
        pts = sorted(pts); P = [L.interpolate(v, normalized=True) for v in pts]
        for a, b in zip(range(len(P)), range(1, len(P))): E.append((nd((i, a)), nd((i, b)), max(P[a].distance(P[b]), .02) / s[3] * .49e-3, s[3]))
        for j, q in I:
            if j != i:
                for ei, e in enumerate(q[4]):
                    if L.distance(Point(e)) < s[3] / 2:
                        a = min(range(len(P)), key=lambda z: P[z].distance(Point(e))); E.append((nd((i, a)), nd(('p', q[1])) if not q[3] else nd(('q', j, ei)), 1e-5, 0))
        for ei, e in enumerate(s[4]): E.append((nd(('q', i, ei)), nd((i, 0 if ei == 0 else len(P) - 1)), 1e-6, 0))
    for m, a, b in wires:
        if m == n:
            f = lambda p: next((nd(('p', s[1])) for _, s in I if s[1][0] == 'P' and math.dist(s[4][0], p) < 1e-3), nd(('w', p))); E.append((f(a), f(b), 1.5e-3, 0))
    m = len(idx); A = np.eye(m) * 1e-9; J = np.zeros(m)
    for a, b, r, _ in E:
        if a != b: A[a, a] += 1 / r; A[b, b] += 1 / r; A[a, b] -= 1 / r; A[b, a] -= 1 / r
    A[idx[('p', src)], idx[('p', src)]] += 1e5
    for p, i in sinks.items(): J[idx[('p', p)]] -= i
    V = np.linalg.solve(A, J); top = max(((abs(V[a] - V[b]) / r / w, abs(V[a] - V[b]) / r, w) for a, b, r, w in E if w), default=0)
    print(f'{n:8s} {sum(sinks.values()):.1f} A: loses {-min(V[idx[("p", p)]] for p in sinks) * 1000:.0f} mV; hardest-worked track {top[1]:.1f} A in {top[2]} mm')
drop('VBAT_IN', 'J1.2', {'F1.1': 3}); drop('VBAT_F', 'F1.2', {'U2.IN': 1.6, 'U3.IN': .8}); drop('5V_B', 'U2.VO', {'D2.2': 3}); drop('5V_PI', 'D2.1', {'J3.1': 1.5, 'J3.2': 1.5}); drop('5V_PER', 'U3.VO', {'J4.1': .8, 'J6.4': .4}); drop('GND', 'J1.1', {'J3.3': 3, 'J4.4': .8, 'J6.3': .4, 'U4.GND': .2})
sys.exit(bad > 0)
