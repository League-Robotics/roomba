"""Turn out/pads.json and place.py into the router's input, run several seeds at once, keep the best."""
import json, math, subprocess, sys, os
O = os.environ.get('PIHAT_OUT', 'out')
from concurrent.futures import ThreadPoolExecutor
import place as PL
d = json.load(open(f'{O}/pads.json')); names = sorted({p['net'] for p in d['pads'] if p['net']}); ix = {n: i for i, n in enumerate(names)}
circ = lambda x, y, r: [[x + r * math.cos(a * math.pi / 12), y + r * math.sin(a * math.pi / 12)] for a in range(24)]
pads = [(ix.get(p['net'], -1), 1 if p['net'] == '5V_PI' and p['layer'] else 0, p['layer'], p['poly']) for p in d['pads']]
fixed = [(n, PL.GX[0] + PL.P * (k + 6), y) for n, v in PL.FIXED.items() for k, y in v]
for n, x, y in fixed:
    for l in (0, 1): pads.append((ix[n], 1 if n == '5V_PI' and l else 0, l, circ(x, y, .95)))
rect = lambda b, x, y, m: b[0] - m < x < b[2] + m and b[1] - m < y < b[3] + m
sites = []; ys = sorted({round(r + PL.P * k, 3) for r in (-2.54,) for k in range(-12, 25)})
for y in ys:
    for x in PL.GX:
        if any(rect(b[2:], x, y, 1.27 if not b[1] else 1.15) for b in d['bodies']): continue        # clip on top, joint underneath
        if rect((7.1, .96, 57.9, 6.04), x, y, 1.6): continue                                       # the Pi socket
        if any(math.dist((x, y), p) < 5 for p in PL.PEGS) or any(math.dist((x, y), f[1:]) < 2.5 for f in fixed): continue
        near = [c for r, c in PL.SITE_ROWS.items() if abs(r - y) < .01]
        sites.append((x, y, near[0] if near else PL.ROW_COST))
with open(f'{O}/in.txt', 'w') as f:
    print(.1, PL.X0, PL.Y0, PL.X1, PL.Y1, PL.CLEAR, .8, file=f); print(4, *PL.CLASSES, 1.98, file=f)
    print(len(names), *(PL.WIDTH.get(n, 0) for n in names), file=f); print(len(pads), file=f)
    for n, g, l, po in pads: print(n, g, l, len(po), *(f'{c:.4f}' for q in po for c in q), file=f)
    print(len(d['holes']), file=f); [print(*h, file=f) for h in d['holes']]
    print(len(sites), file=f); [print(*s, file=f) for s in sites]
print(len(names), 'nets', len(pads), 'pads', len(sites), 'possible pin places')
if not os.path.exists('out/route') or os.path.getmtime('out/route') < os.path.getmtime('route.cpp'): subprocess.run('c++ -O3 -std=c++17 -w route.cpp -o out/route', shell=True, check=True)
seeds = range(1, 1 + int(os.environ.get('SEEDS', 8))); it = sys.argv[1] if len(sys.argv) > 1 else '200'; sec = sys.argv[2] if len(sys.argv) > 2 else '60'
with ThreadPoolExecutor(8) as ex: logs = list(ex.map(lambda s: subprocess.run(['out/route', f'{O}/in.txt', f'{O}/r{s}.txt', str(s), it, sec], capture_output=True, text=True).stderr, seeds))
def load(s):
    L = [l.split() for l in open(f'{O}/r{s}.txt')]; T = [t for t in L if t[0] == 'T']
    return int(L[0][0]), len([v for v in L if v[0] == 'V']) * 5 + sum(math.dist((float(t[3]), float(t[4])), (float(t[5]), float(t[6]))) for t in T) / 10, s, L
rs = sorted((load(s) for s in seeds), key=lambda r: r[:2])
for r in rs: print('seed', r[2], 'score', r[0], 'cost %.0f' % r[1], logs[r[2] - 1].strip().splitlines()[-1])
snap = lambda x, y: min(sites, key=lambda q: math.dist(q[:2], (x, y)))[:2]
good = [x for x in rs if x[0] == 0]
for _, _, s, L in good or rs[:1]:                 # every clean result goes on to tidy.py
    w = f'{O}/s{s}'; os.makedirs(w, exist_ok=True); json.dump(d, open(f'{w}/pads.json', 'w'))
    v = {(names[int(l[1])], *snap(float(l[2]), float(l[3]))) for l in L if l[0] == 'V'}
    json.dump({'pins': sorted(fixed) + sorted(v), 'tracks': [[names[int(l[1])], int(l[2]), *map(float, l[3:])] for l in L if l[0] == 'T']}, open(f'{w}/routes.json', 'w'))
if not good: print('problem nets:', {names[int(l[1])] for l in rs[0][3] if l[0] in 'UC'}); sys.exit(1)
T = [f'{O}/s{x[2]}' for x in good]
with ThreadPoolExecutor(8) as ex: res = list(ex.map(lambda w: subprocess.run(['uv', 'run', '-q', '--with', 'shapely', 'python', 'tidy.py', w], capture_output=True, text=True), T))
for x in res: print((x.stdout or x.stderr).strip()[-300:])
ok = [(json.load(open(f'{w}/tidy.json'))['score'], w) for w, x in zip(T, res) if x.returncode == 0]
import shutil; sc, w = min(ok); shutil.copy(f'{w}/tidy.json', f'{O}/routes.json'); print('kept', w, 'score', sc)
