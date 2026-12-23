"""Try many placements at once: move the loose parts, route, tidy, keep the neatest.
run.py <seconds placing> <seconds routing> <temperature> [base folder]   Result: out/best -> placed.json, routes.json"""
import json, math, os, subprocess, sys, shutil
from concurrent.futures import ThreadPoolExecutor
import place as PL
sec, rsec, T0 = sys.argv[1:4]; base = sys.argv[4] if len(sys.argv) > 4 else None; N = 14; SITE = int(os.environ.get("SITE", 45))
d = json.load(open((base or 'out') + '/pads.json')); body = {b[0]: b for b in d['bodies']}; names = sorted({p['net'] for p in d['pads'] if p['net']}); ix = {n: i for i, n in enumerate(names)}
A = {**PL.ALL, **({k: tuple(v) for k, v in json.load(open(base + '/placed.json')).items()} if base else {})}
pw = {'VBAT_IN': 3, 'VBAT_F': 2.5, '5V_B': 3, '5V_PI': 2.5, '5V_PER': 2, 'GND': .7, 'VPWR': 1.5}
L = [f'{PL.X0} {PL.Y0} {PL.X1} {PL.Y1} {PL.GAP} {len(names)}'] + [f"{pw.get(n, 1)} {14 if n == 'GND' else 40}" for n in names] + [str(len(A))]; order = list(A); pins = {}
for r, (x, y, a) in A.items():
    b = body[r]; ps = [p for p in d['pads'] if p['id'].split('.')[0] == r]; pins[r] = [p['id'].split('.')[1] for p in ps]
    L.append(f'0 {int(r in PL.LOOSE)} {x} {y} 0 {b[2]-x-.15} {b[3]-y-.15} {b[4]-x+.15} {b[5]-y+.15} {len(ps)}')
    for p in ps:
        X = [q[0] for q in p['poly']]; Y = [q[1] for q in p['poly']]; L.append(f"{ix.get(p['net'], -1)} {(min(X)+max(X))/2-x:.3f} {(min(Y)+max(Y))/2-y:.3f} {max(X)-min(X):.3f} {max(Y)-min(Y):.3f}")
ob = [(x - 3.4, y - 3.4, x + 3.4, y + 3.4, -1) for x, y in PL.HOLES]; L += [str(len(ob))] + [' '.join(map(str, o)) for o in ob] + [str(len(PL.TETHER))]
for t in PL.TETHER: a, b, m = t.split(); (a, p), (b, q) = a.split('.'), b.split('.'); L.append(f'{order.index(a)} {pins[a].index(p)} {order.index(b)} {pins[b].index(q)} {m}')
open('out/an.txt', 'w').write('\n'.join(L)); X = os.environ
for n in ('route', 'anneal'):
    if not os.path.exists('out/' + n) or os.path.getmtime('out/' + n) < os.path.getmtime(n + '.cpp'): subprocess.run(f'c++ -O3 -std=c++17 -w {n}.cpp -o out/{n}', shell=True, check=True)
def job(s):
    w = f'out/{X.get("TAG", "w")}{s}'; os.makedirs(w, exist_ok=True); log = subprocess.run(['out/anneal', 'out/an.txt', w + '/a.txt', str(s), sec, T0], capture_output=True, text=True).stderr.strip()
    P = {r: [round(float(a), 2), round(float(b), 2), (A[r][2] + 90 * int(c)) % 360] for r, l in zip(A, open(w + '/a.txt').read().splitlines()[1:]) for a, b, c in [l.split()]}
    json.dump(P, open(w + '/placed.json', 'w'), indent=0); o = subprocess.run(['./kpy.sh', 'boards.py', 'pads', w], env={**X, 'GW_PLACED': w + '/placed.json'}, capture_output=True, text=True).stdout.strip()
    e = json.load(open(w + '/pads.json')); bod = e['bodies']; sites = []
    for i in range(1, int((PL.X1 - 2) / 1.27)):
        for j in range(1, int((PL.Y1 - 2) / 1.27)):
            x, y = i * 1.27 + 1, j * 1.27 + 1
            if x > PL.X1 - 2 or y > PL.Y1 - 2 or any(b[2] - 1 < x < b[4] + 1 and b[3] - 1 < y < b[5] + 1 for b in bod): continue
            sites.append((x, y))
    with open(w + '/in.txt', 'w') as f:
        print(.1, PL.X0, PL.Y0, PL.X1, PL.Y1, PL.CLEAR, .8, file=f); print(4, *PL.CLASSES, 2.3, file=f); print(len(names), *(PL.WIDTH.get(n, 0) for n in names), file=f); print(len(e['pads']), file=f)
        for p in e['pads']: print(ix.get(p['net'], -1), 0, 0, len(p['poly']), *(f'{c:.4f}' for q in p['poly'] for c in q), file=f)
        print(len(e['holes']), file=f); [print(*h, file=f) for h in e['holes']]; print(len(sites), file=f); [print(*q, SITE, file=f) for q in sites]
    r = subprocess.run(['out/route', w + '/in.txt', w + '/r.txt', str(s), '400', rsec], capture_output=True, text=True).stderr.strip().splitlines()[-1]
    R = [l.split() for l in open(w + '/r.txt')]; score = int(R[0][0]); v = {(names[int(l[1])], float(l[2]), float(l[3])) for l in R if l[0] == 'V'}
    json.dump({'pins': sorted(v), 'tracks': [[names[int(l[1])], int(l[2]), *map(float, l[3:])] for l in R if l[0] == 'T']}, open(w + '/routes.json', 'w'))
    t = ''; q = 9e9
    if score == 0:
        t = subprocess.run(['uv', 'run', '-q', '--with', 'shapely', 'python', 'tidy.py', w], capture_output=True, text=True); t = (t.stdout or t.stderr).strip()[-330:]
        if os.path.exists(w + '/tidy.json'): q = json.load(open(w + '/tidy.json'))['score']
    return q, w, log[log.index('cost'):], o, r, len(v) / 2, t
if __name__ == '__main__':
    for f in os.listdir('out'):
        if f.startswith(X.get('TAG', 'w')) and os.path.exists(f'out/{f}/tidy.json'): os.remove(f'out/{f}/tidy.json')
    with ThreadPoolExecutor(N) as ex: res = sorted(ex.map(job, range(1, N + 1)))
    for r in res: print(*r[1:5], 'wires', r[5], '|', r[6][:200])
    print('best', res[0][:2])
