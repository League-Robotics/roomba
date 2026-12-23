"""Draw the board -> ../index.html"""
import html, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.dirname(HERE)]
import place as PL, schematic as S
d = json.load(open('out/pads.json')); r = json.load(open('routes.json')); K = 10; e = html.escape
def col(n): return '#d9480f' if n in ('VBAT_IN', 'VBAT_F', 'VPWR') else '#e03131' if n in ('5V_A', 'ESP_5V', '5V_B', '5V_PI', '5V_PER', 'L_V', 'H_V') else '#5c7a5c' if n == 'GND' else '#3b6fb5' if n else '#aaa'
WC = ['#7b2cbf', '#0b7285', '#c2255c', '#5f3dc4', '#e67700', '#2b8a3e', '#1864ab', '#862e9c']
NAME = {'J1': 'XT30 battery', 'F1': 'Fuse 5 A', 'U1': 'DROK for the ESP32 (5 V)', 'U2': 'DROK for the Pi', 'U3': 'DROK, peripherals (optional)', 'U4': 'ESP32-C6', 'J2': 'Roomba', 'J3': 'Pi: 5V 5V GND TX RX', 'J4': 'LiDAR', 'W1': 'cut / rewire', 'J5': 'to Pi', 'J6': 'HuskyLens', 'W2': 'cut / rewire', 'J7': 'to Pi', 'SW1': 'Button', 'J8': 'Display', 'JP1': 'Force on', 'D2': 'D2'}
def copper(op):
    o = [f'<line x1="{a*K:.1f}" y1="{b*K:.1f}" x2="{c*K:.1f}" y2="{f*K:.1f}" stroke="{col(n)}" stroke-width="{w*K:.1f}" stroke-linecap="round"/>' for n, l, a, b, c, f, w in r['tracks'] if not l]
    o += [f'<polygon points="{" ".join(f"{x*K:.1f},{y*K:.1f}" for x, y in p["poly"])}" fill="{col(p["net"])}"/>' for p in d['pads']]
    o += [f'<circle cx="{x*K}" cy="{y*K}" r="11" fill="{col(n)}"/>' for n, x, y in r['pins']]
    return f'<g opacity="{op}">{"".join(o)}</g>' + ''.join(f'<circle cx="{p["xy"][0]*K:.1f}" cy="{p["xy"][1]*K:.1f}" r="5" fill="#fff"/>' for p in d['pads']) + ''.join(f'<circle cx="{x*K}" cy="{y*K}" r="5" fill="#fff"/>' for n, x, y in r['pins']) + ''.join(f'<circle cx="{x*K}" cy="{y*K}" r="{PL.HOLE/2*K}" fill="#fff" stroke="#111" stroke-width="2"/>' for x, y in PL.HOLES)
def T(x, y, t, s, rot=0, c='#111', bold=1): return f'<text transform="translate({x:.0f} {y:.0f}) rotate({rot})" text-anchor="middle" dominant-baseline="middle" font-size="{s:.0f}" fill="{c}" font-weight="{700 if bold else 500}" paint-order="stroke" stroke="#fff" stroke-width="6" stroke-linejoin="round">{e(t)}</text>'
edge = f'<rect width="{PL.X1*K}" height="{PL.Y1*K}" rx="4" fill="#fbf6e6" stroke="#111" stroke-width="3"/>'
top = [edge, copper(.38)]; tx = []
for ref, _, a, b, c, f in d['bodies']:
    if ref not in S.PARTS: continue
    top.append(f'<rect x="{a*K:.0f}" y="{b*K:.0f}" width="{(c-a)*K:.0f}" height="{(f-b)*K:.0f}" rx="3" fill="#fff" fill-opacity=".45" stroke="#222" stroke-width="2.2"/>')
    w, h = (c - a) * K, (f - b) * K; t = NAME.get(ref, ref); v = S.PARTS[ref][0] if ref[0] in 'RCQ' or ref[0] == 'D' else ''; v = v.replace('100µ 35V', '100µ')
    t = f'{ref} {v}' if v else f'{ref} {t}'; vert = h > w * 1.25; L = max(w, h); s = max(13, min(24, L / (len(t) * .56), min(w, h) * .75)); tx.append(T((a + c) / 2 * K, (b + f) / 2 * K, t, s, -90 if vert else 0))
wr = {}
for n, x, y in r['pins']: wr.setdefault(n, []).append((x, y))
for i, (n, ((a, b), (c, f))) in enumerate(sorted(wr.items())):
    top.append(f'<line x1="{a*K}" y1="{b*K}" x2="{c*K}" y2="{f*K}" stroke="{WC[i]}" stroke-width="5" stroke-dasharray="14 7"/>' + ''.join(f'<circle cx="{x*K}" cy="{y*K}" r="12" fill="{WC[i]}" stroke="#fff" stroke-width="2"/>' + T(x * K, y * K + 1, str(i + 1), 15, c='#111') for x, y in ((a, b), (c, f))))
under = [edge, copper(1)]
tbl = ''.join(f'<tr><td><b style="color:{WC[i]}">{i+1}</b></td><td>{e(n)}</td><td>{((p[0][0]-p[1][0])**2+(p[0][1]-p[1][1])**2)**.5:.0f} mm</td></tr>' for i, (n, p) in enumerate(sorted(wr.items())))
svg = lambda body, extra='': f'<svg viewBox="-6 -6 {PL.X1*K+12} {PL.Y1*K+12}"{extra}>{body}</svg>'
css = 'body{font:16px/1.5 system-ui;margin:18px auto;padding:0 16px;color:#111;background:#fff;max-width:1250px}h1{font-size:23px;margin:0}h2{font-size:18px;margin:26px 0 6px}svg{width:100%;display:block}svg text{font-family:system-ui,sans-serif}td{padding:2px 14px 2px 0}a{color:#0b57d0}.k b{padding:0 6px;border-radius:3px;color:#fff}'
open('../index.html', 'w').write(f'''<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>Minotaur ESP32 gateway board</title><style>{css}</style>
<h1>Minotaur ESP32 gateway board, draft 1</h1><p>{PL.X1} × {PL.Y1} mm, copper on one side, {len(S.PARTS)} parts, {len(wr)} jumper wires. <a href="schematic.html">Schematic</a> · <a href="bom.csv">parts list</a> · <a href="kicad/gateway.kicad_pcb">KiCad board</a></p>
<p class="k"><b style="background:#d9480f">battery</b> <b style="background:#e03131">5 V</b> <b style="background:#5c7a5c">ground</b> <b style="background:#3b6fb5">signals</b> &nbsp; dashed, numbered = jumper wire</p>
<h2>From above, parts side (copper shows through from underneath)</h2>{svg("".join(top) + "".join(tx))}
<h2>Jumper wires (insulated; take any path around the parts)</h2><table>{tbl}</table>
<h2>Copper side, as you see it with the board turned over</h2>{svg(f'<g transform="translate({PL.X1*K} 0) scale(-1 1)">' + "".join(under) + '</g>')}</html>''')
