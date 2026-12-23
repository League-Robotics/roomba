"""Improve the loose parts' places: anneal.py [seconds]. Reads out/pads.json, writes placed.json (place.py loads it)."""
import json, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import place as PL
d = json.load(open('out/pads.json')); names = sorted({p['net'] for p in d['pads'] if p['net']}); body = {b[0]: b for b in d['bodies']}
MOVE_TOP = {'JP1', 'C2', 'C8', 'LED2', 'LED1', 'C3', 'C12', 'C16'}
al = {**PL.TOP, **PL.UNDER}; pw = {'VBAT_IN': 2, 'VBAT_SW': 3, '5V_AON': 2.5, 'PI_SW': 5, '5V_PI': 4, '5V_LIDAR': 1.5, '5V_HUSKY': 1.5, 'GND': .6, 'GATE': 2}
pi = {p['net'] for p in d['pads'] if p['id'].startswith('J2.')}
L = [f"{PL.X0} {PL.Y0} {PL.X1} {PL.Y1} {PL.GAP} {len(names)}"]
L += [f"{pw.get(n, 1)} {6 if n == 'GND' else 30 if n in pw else 22 if n in pi else 28}" for n in names] + [str(len(al))]
for r, (x, y, a) in al.items():
    b = body[r]; ps = [p for p in d['pads'] if p['layer'] == 0 and p['id'].split('.')[0] == r]
    L.append(f"{b[1]} {int((r in PL.UNDER and r != 'J6') or r in MOVE_TOP)} {x} {y} 0 {b[2]-x} {b[3]-y} {b[4]-x} {b[5]-y} {len(ps)}")
    for p in ps:
        X = [q[0] for q in p['poly']]; Y = [q[1] for q in p['poly']]
        L.append(f"{names.index(p['net']) if p['net'] else -1} {(min(X)+max(X))/2-x:.3f} {(min(Y)+max(Y))/2-y:.3f} {max(X)-min(X):.3f} {max(Y)-min(Y):.3f}")
order = list(al); pins = {}
for r in al: pins[r] = [p['id'].split('.')[1] for p in d['pads'] if p['layer'] == 0 and p['id'].split('.')[0] == r]
fx = [(n, PL.GX[0] + PL.P * (k + 6), y) for n, v in PL.FIXED.items() for k, y in v]      # the fixed pins count as ends of their nets
L[2 if False else 1 + len(names)] = str(len(al) + 1)
L.append(f"0 0 0 0 0 -90 -90 -89 -89 {len(fx)}"); L += [f"{names.index(n)} {x} {y} 1.9 1.9" for n, x, y in fx]
def tether(t):
    a, b, m = t.split(); (a, p), (b, q) = a.split('.'), b.split('.'); return f"{order.index(a)} {pins[a].index(p)} {order.index(b)} {pins[b].index(q)} {m}"
ob = [(x - 4, y - 4, x + 4, y + 4, -1) for x, y in PL.PEGS] + [(-7, -4.2, 63, -.9, -1)]     # peg bosses, the main pin strip
L += [str(len(ob))] + [' '.join(map(str, o)) for o in ob]
L += [str(len(PL.TETHER))] + [tether(t) for t in PL.TETHER]
open('out/an_%s.txt' % (sys.argv[4].replace('/', '_') if len(sys.argv) > 4 else ''), 'w').write('\n'.join(L))
if sys.argv[1] != '0' : subprocess.run('c++ -O3 -ffast-math -std=c++17 -w anneal.cpp -o out/anneal', shell=True, check=True)
sec = sys.argv[1] if len(sys.argv) > 1 else '50'
import os, shutil, itertools
n = 14; sec2 = sys.argv[2]; temps = [float(t) for t in sys.argv[3].split(',')]; bases = sys.argv[4].split(',') if len(sys.argv) > 4 else ['']
if __name__ == '__main__':
    env0 = dict(os.environ)
    if bases != [''] and 'PIHAT_PLACED' not in os.environ:             # write one optimiser input per base, in a child each
        for b in bases:
            shutil.copy(f'{b}/pads.json', 'out/pads.json')
            subprocess.run([sys.executable, 'anneal.py', '0', '0', '0', b], env={**env0, 'PIHAT_PLACED': f'{b}/placed.json'}, check=True)
        k0 = max([int(x[1:]) for x in os.listdir('out') if x[0] == 'w' and x[1:].isdigit()] + [0]) + 1
        jobs = [(k0 + i, bases[i % len(bases)], temps[i // len(bases) % len(temps)]) for i in range(n)]
        with ThreadPoolExecutor(n) as ex:
            AL = {**PL.TOP, **PL.UNDER}
            # rotations are counted from the base, so read them from there
            BASE = {b: json.load(open(f'{b}/placed.json')) for b in bases}
            def run(k):
                s, base, T = k; w = f'out/w{s}'; os.makedirs(w, exist_ok=True)
                log = subprocess.run(['out/anneal', f'out/an_{base.replace("/", "_")}.txt', f'{w}/a.txt', str(s), sec, str(T)], capture_output=True, text=True).stderr.strip()
                out = {r: [round(float(a), 2), round(float(b), 2), (BASE[base][r][2] + 90 * int(c)) % 360] for r, l in zip(AL, open(f'{w}/a.txt').read().splitlines()[1:]) for a, b, c in [l.split()]}
                json.dump(out, open(f'{w}/placed.json', 'w'), indent=0); env = {**os.environ, 'PIHAT_PLACED': f'{w}/placed.json', 'PIHAT_OUT': w, 'SEEDS': '1'}
                a = subprocess.run(['./kpy.sh', 'boards.py', 'pads'], env=env, capture_output=True, text=True).stdout.strip()
                b = subprocess.run([sys.executable, 'route.py', '400', sec2], env=env, capture_output=True, text=True).stdout.strip().splitlines()
                return w, base, T, log, a, b
            for w, base, T, log, a, b in ex.map(run, jobs): print(w, 'from', base, 'T', T, log[log.index('cost'):], '|', a[11:], '|', *(b[1:2] + b[-2:]) if len(b) > 2 else b)
