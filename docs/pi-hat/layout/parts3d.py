"""Write cad/scad/pi_hat_data.scad: the boards as laid out, and a spacer checked to clear every pin and part."""
import json, math, os
from shapely.geometry import Point, LineString, Polygon, box; from shapely.ops import unary_union
import place as PL
d = json.load(open('out/pads.json')); r = json.load(open('routes.json')); F = lambda x, y: [round(x, 2), round(-y, 2)]       # y up for the 3D world
WEB, POST, BOSS = 2.4, 1.6, 3.0                                                  # rib width; the thin web is POST tall, bosses the full gap
bd = box(PL.X0, PL.Y0, PL.X1, PL.Y1); pins = unary_union([Point(x, y).buffer(.32 * 1.42 + .5) for _, x, y in r['pins']])
hang = unary_union([box(*b[2:]).buffer(-.1) for b in d['bodies'] if b[1]] + [Polygon(p['poly']).buffer(.5) for p in d['pads'] if p['layer'] == 0] + [Point(h[1:3]).buffer(h[3] + .4) for h in d['holes'] if h[0] == 0 and tuple(h[1:3]) not in PL.PEGS]
                   + [Point(x, y).buffer(1.5) for _, x, y in r['pins']])
i = 1.5; ring = [(PL.X0 + i, PL.Y0 + i), (PL.X1 - i, PL.Y0 + i), (PL.X1 - i, PL.Y1 - i), (PL.X0 + i, PL.Y1 - i)]
ribs = [list(p) for p in zip(ring, ring[1:] + ring[:1])]; xl, xr, yb = PL.X0 + i, PL.X1 - i, PL.Y1 - i
def rib(a, b): return LineString([a, b]).buffer(WEB / 2)
for p, ends in ((PL.PEGS[0], [(xl, y / 4) for y in range(-20, 60)]), (PL.PEGS[2], [(x / 4, yb) for x in range(-20, 60)])):          # shortest clear way from a boss to the ring
    ok = [e for e in ends if not rib(p, e).intersects(pins)]; assert ok, ('no way out for the boss at', p); ribs.append((p, min(ok, key=lambda e: math.dist(p, e))))
ribs += [(PL.PEGS[1], (xr, PL.PEGS[1][1])), (PL.PEGS[3], (xr, PL.PEGS[3][1]))]
web = unary_union([rib(*q) for q in ribs]).intersection(bd); assert not web.intersects(pins), 'web hits a pin'
boss = unary_union([Point(p).buffer(BOSS) for p in PL.PEGS]).intersection(bd); assert boss.intersection(hang).area < .01, ('boss hits a part', boss.intersection(hang).bounds)
post = []
for (a, b) in ribs[:4]:
    L = LineString([a, b]); n = 3
    for k in range(n + 1):
        near = sorted((abs(t / 40 - k / n), t / 40) for t in range(41)); c = [L.interpolate(t, normalized=True) for dd, t in near if dd < .2 and not L.interpolate(t, normalized=True).buffer(1.4).intersects(hang)]
        if c and all(c[0].distance(Point(q)) > 8 for q in post + PL.PEGS): post.append((c[0].x, c[0].y))
full = unary_union([boss] + [Point(q).buffer(1.2) for q in post]); print(len(post), 'extra posts; spacer in', len(getattr(web.union(boss), 'geoms', [0])), 'piece')
H = {'U1': 14.5, 'J1': 10.5, 'J9': 13, 'U6': 12, 'J3': 7, 'J5': 7, 'J4': 6, 'J7': 11.5, 'J8': 11.5, 'JP1': 8.5, 'C2': 11, 'C3': 7, 'C8': 7, 'C12': 7, 'C16': 7, 'LED1': 5, 'LED2': 5}
h2 = lambda n: 1.75 if n in ('Q1', 'Q3') else 2.4 if n[0] == 'D' else 2.9 if n == 'J6' else 1.2
o = ['// Written by docs/pi-hat/layout/parts3d.py from the KiCad layout. Do not edit.', f'edge = [{F(PL.X0, PL.Y1)}, {F(PL.X1, PL.Y0)}];', f'pegs = {[F(*p) for p in PL.PEGS]};', f'pins = {[F(x, y) for _, x, y in r["pins"]]};',
     f'ribs = {[[F(*a), F(*b)] for a, b in ribs]};', f'posts = {[F(*p) for p in post]};', f'rib_w = {WEB}; web_t = {POST}; boss_r = {BOSS};',
     'on_top = ' + json.dumps([[*F(b[2] + .25, b[5] - .25), *F(b[4] - .25, b[3] + .25), H[b[0]], b[0]] for b in d['bodies'] if not b[1]]) + ';', 'under = ' + json.dumps([[*F(b[2] + .25, b[5] - .25), *F(b[4] - .25, b[3] + .25), h2(b[0])] for b in d['bodies'] if b[1]]) + ';',
     'tracks = ' + json.dumps([[t[1], *F(*t[2:4]), *F(*t[4:6]), t[6]] for t in r['tracks'] if math.dist(t[2:4], t[4:6]) > .15]) + ';', 'pads = ' + json.dumps([[p['layer'], [F(*q) for q in p['poly']]] for p in d['pads']]) + ';',
     'holes = ' + json.dumps([[h[0], *F(*h[1:3]), h[3]] for h in d['holes']]) + ';']
open('../../../cad/scad/pi_hat_data.scad', 'w').write('\n'.join(o) + '\n')
