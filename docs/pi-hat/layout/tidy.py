"""Redraw the router's tracks as few straight 0/45/90 degree runs. tidy.py <folder>: routes.json -> tidy.json.
A new run is used only if it keeps the full spacing to every other net, holes and the board edge."""
import json, math, sys, collections
from shapely.geometry import LineString, Point, Polygon, box; from shapely.strtree import STRtree
import place as PL
O = sys.argv[1]; d = json.load(open(f'{O}/pads.json')); r = json.load(open(f'{O}/routes.json')); GAP = .30; BEND = 2.5; WCH = 3
inner = box(PL.X0 + .8, PL.Y0 + .8, PL.X1 - .8, PL.Y1 - .8)
paths = []
for n, l, a, b, x, y, w in r['tracks']:
    if paths and paths[-1]['n'] == n and paths[-1]['l'] == l and math.dist(paths[-1]['p'][-1], (a, b)) < 1e-6: paths[-1]['p'].append((x, y))
    else: paths.append({'n': n, 'l': l, 'p': [(a, b), (x, y)]})
fixed = [[], []]                                                       # pads, pins and holes: they stay
for p in d['pads']: fixed[p['layer']].append((p['net'], Polygon(p['poly']), tuple(p['xy']), GAP))
for n, x, y in r['pins']:
    for l in (0, 1): fixed[l].append((n, Point(x, y).buffer(.95), (x, y), GAP))
for l, x, y, q in d['holes']: fixed[l].append(('hole', Point(x, y).buffer(q), (x, y), .35))
for l in (0, 1):                                                       # offset pads: aim for the middle of the copper
    fixed[l] = [(n, g, (g.centroid.x, g.centroid.y) if n != 'hole' else c, m) for n, g, c, m in fixed[l]]
FT = [STRtree([f[1] for f in fixed[l]]) for l in (0, 1)]
def home(n, l, q):                                                     # the pad an end sits in
    for i in FT[l].query(Point(q)):
        if fixed[l][i][0] == n and fixed[l][i][1].distance(Point(q)) < .02: return fixed[l][i][2]
# split at junctions, which stay put
def key(q): return (round(q[0], 2), round(q[1], 2))
ends = collections.defaultdict(set)
for p in paths:
    for q in (p['p'][0], p['p'][-1]):
        if not home(p['n'], p['l'], q): ends[p['n'], p['l']].add(q)
work = []
for p in paths:
    pts = [p['p'][0]]; cuts = []
    for a, b in zip(p['p'], p['p'][1:]):
        mid = sorted((math.dist(a, j), j) for j in ends[p['n'], p['l']] if LineString([a, b]).distance(Point(j)) < .03 and math.dist(a, j) > .03 and math.dist(b, j) > .03)
        for _, j in mid: pts.append(j)
        pts.append(b)
    cur = [pts[0]]
    for q in pts[1:]:
        cur.append(q)
        if any(math.dist(q, j) < .03 for j in ends[p['n'], p['l']]) and q is not pts[-1]: work.append({**p, 'p': cur}); cur = [q]
    work.append({**p, 'p': cur})
for p in work:
    for e in (0, -1):
        h = home(p['n'], p['l'], p['p'][e])
        if h: p['p'].insert(0, h) if e == 0 else p['p'].append(h)
    p['w'] = None
work = [p for p in work if LineString(p['p']).length > .05]
Wd = lambda n: [w for w in PL.CLASSES[::-1] if w <= PL.CLASSES[PL.WIDTH.get(n, 0)]]
orig = {}
for n, l, a, b, x, y, w in r['tracks']: orig.setdefault((n, l), []).append(LineString([(a, b), (x, y)]).buffer(w / 2))
from shapely.ops import unary_union
def shape(p): return p['g'] if 'g' in p else p.setdefault('g', unary_union([LineString(s).buffer(w / 2) for *s, w in p['s']]))
# the starting shape is the router's own copper near each path
allo = {k: STRtree(v) for k, v in orig.items()}
for p in work:
    k = (p['n'], p['l']); ls = LineString(p['p']); near = [orig[k][i] for i in allo[k].query(ls)]; p['g'] = unary_union([g for g in near if g.centroid.distance(ls) < .06] or near)
def octi(a, b):                                                        # the one or two bend shapes between two points
    dx, dy = b[0] - a[0], b[1] - a[1]; m = min(abs(dx), abs(dy)); s, t = math.copysign(1, dx), math.copysign(1, dy)
    if m < 1e-6 or abs(abs(dx) - abs(dy)) < 1e-6: return [[a, b]]
    return [[a, (a[0] + s * m, a[1] + t * m), b], [a, (b[0] - s * m, b[1] - t * m), b]]
def ang(a, b): return math.atan2(b[1] - a[1], b[0] - a[0])
def turn(a, b, c): t = abs((ang(b, c) - ang(a, b) + math.pi) % (2 * math.pi) - math.pi); return 0 if t < .01 else BEND if t < .8 else BEND * 1.6 if t < 1.6 else BEND * 6
def redo(p):
    n, l = p['n'], p['l']; others = [q for q in work if q is not p and q['l'] == l and q['n'] != n]
    ob = [(f[1], f[3]) for f in fixed[l] if f[0] != n] + [(shape(q), GAP) for q in others]; tr = STRtree([o[0] for o in ob]); memo = {}
    def clear(a, b):
        k = (key(a), key(b)); k = min(k, k[::-1])
        if k not in memo:
            ls = LineString([a, b]); D = min([ob[i][0].distance(ls) - ob[i][1] for i in tr.query(ls.buffer(1.4))] + [9.]); D = min(D, inner.exterior.distance(ls) if inner.contains(ls) else 0)
            memo[k] = next((w for w in Wd(n) if w / 2 <= D + 1e-6), None)
        return memo[k]
    ls = LineString(p['p']); L = ls.length; ts = sorted({0, L} | {round(k * L / max(1, int(L / .5)), 3) for k in range(int(L / .5) + 1)} | {round(ls.project(Point(q)), 3) for q in p['p']})
    if len(ts) > 130: ts = [ts[0]] + ts[1:-1][::max(1, len(ts) // 110)] + [ts[-1]]
    P = [ls.interpolate(t).coords[0] for t in ts]; P[0], P[-1] = p['p'][0], p['p'][-1]; pref = Wd(n)[0]; pen = {1.6: 1, 1.0: 1.7 if pref > 1 else 1, .5: 4 if pref > .5 else 1}
    best = [None] * len(P); best[0] = (0, None, None)
    for j in range(1, len(P)):
        for i in range(j):
            if best[i] is None or math.dist(P[i], P[j]) < 1e-6: continue
            for sh in octi(P[i], P[j]):
                c = best[i][0]
                if best[j] and c + math.dist(P[i], P[j]) >= best[j][0]: break
                wm = [clear(a, b) for a, b in zip(sh, sh[1:])]
                if None in wm: continue
                prev = best[i][2][1][-1] if best[i][2] else None; ws = wm
                if prev and prev < wm[0]: ws = [min(prev, x) for x in wm] if (wm[0] != wm[-1] or math.dist(P[i], P[j]) * (pen[prev] - 1) < WCH) else wm
                elif len(set(wm)) > 1 and math.dist(P[i], P[j]) * (pen[min(wm)] - pen[max(wm)]) < WCH: ws = [min(wm)] * len(wm)
                c += sum(math.dist(a, b) * pen[w] for a, b, w in zip(sh, sh[1:], ws)) + (turn(*sh) if len(sh) == 3 else 0) + (WCH if len(set(ws)) > 1 else 0)
                if best[i][2]: q = best[i][2]; c += turn(q[0][-2], P[i], sh[1]) + (WCH if q[1][-1] != ws[0] else 0)
                if best[j] is None or c < best[j][0]: best[j] = (c, i, (sh, ws)); p['c'] = c
    if best[-1] is None: return False
    s, j = [], len(P) - 1
    while j: _, i, (sh, ws) = best[j]; s = [(a, b, w) for a, b, w in zip(sh, sh[1:], ws)] + s; j = i
    m = [s[0]]
    for a, b, w in s[1:]:
        if m[-1][2] == w and turn(m[-1][0], a, b) == 0: m[-1] = (m[-1][0], b, w)
        else: m.append((a, b, w))
    p['s'] = m; p['p'] = [m[0][0]] + [q[1] for q in m]; p['g'] = unary_union([LineString([a, b]).buffer(w / 2) for a, b, w in m]); return True
last = None
for it in range(6):
    bad = [p for p in sorted(work, key=lambda p: -LineString(p['p']).length) if not redo(p)]
    tot = (sum(len(p.get('s', [])) for p in work), round(sum(math.dist(a, b) for p in work for a, b, _ in p.get('s', []))))
    if tot == last: break
    last = tot
out = [[p['n'], p['l'], *map(lambda v: round(v, 4), (*a, *b)), w] for p in work for a, b, w in p.get('s', [])]
# widen the heavy runs into free space beside them, one straight run at a time, supply path first
HEAVY = ['5V_AON', 'PI_SW', '5V_PI', 'VBAT_SW', 'VBAT_IN', 'GND']
for big in (2.0, 2.5, 3.0):
    for n in HEAVY:
        for p in [p for p in work if p['n'] == n and p.get('s')]:
            l = p['l']; near = [(f[1], f[3]) for f in fixed[l] if f[0] != n] + [(LineString([a, b]).buffer(w / 2), GAP) for q in work if q['l'] == l and q['n'] != n for a, b, w in q.get('s', [])]
            tr = STRtree([o[0] for o in near]); new = []
            for a, b, w in p['s']:
                ls = LineString([a, b]); D = min([near[i][0].distance(ls) - near[i][1] for i in tr.query(ls.buffer(2.2))] + [9., inner.exterior.distance(ls)])
                new.append((a, b, big if big / 2 <= D and ls.length > 1.2 else max([w] + [x for x in (1.0, 1.3, 1.6, 2.0, 2.5) if x < big and x / 2 <= D])))
            p['s'] = new; p['g'] = unary_union([LineString([a, b]).buffer(w / 2) for a, b, w in new])
out = [[p['n'], p['l'], *map(lambda v: round(v, 4), (*a, *b)), w] for p in work for a, b, w in p.get('s', [])]
nb = sum(turn(a[0], a[1], b[1]) > 0 for p in work for a, b in zip(p.get('s', []), p.get('s', [])[1:])); nw = sum(a[2] != b[2] for p in work for a, b in zip(p.get('s', []), p.get('s', [])[1:]))
json.dump({'score': round(tot[1] / 5 + nb + 3 * nw + 4 * len(r['pins']) + 500 * len(bad), 1), 'pins': r['pins'], 'tracks': out}, open(f'{O}/tidy.json', 'w'))
print(O, 'router segments', len(r['tracks']), '->', len(out), 'length', tot[1], 'bends', nb, 'width changes', nw, 'pins', len(r['pins']), 'pieces with no clean path:', [(p['n'], p['l'], p['p'][0]) for p in bad])
