"""Draw the two boards for layout.html, from the routed layout. Run: python3 page.py"""
import json, math, os
import place as PL
d = json.load(open('out/pads.json')); r = json.load(open('routes.json')); K = 9; W, H = PL.X1 - PL.X0, PL.Y1 - PL.Y0
COL = {'GND': '#7d8790', 'VBAT_IN': '#c0392b', 'VBAT_SW': '#c0392b', '5V_AON': '#e67e22', 'PI_SW': '#e67e22', '5V_PI': '#e67e22', '5V_LIDAR': '#e67e22', '5V_HUSKY': '#e67e22', 'ESP_5V': '#e67e22', 'VRP': '#c0392b'}
NAME = {'U1': 'Pololu 5 V module', 'J1': 'XT30 battery', 'J9': 'panel switch', 'U6': 'ESP32-C6 SuperMini', 'J7': 'I2C', 'J5': 'Roomba', 'J8': 'spare UART', 'J3': 'LiDAR', 'J4': 'HuskyLens', 'JP1': 'Pi on', 'J6': 'Qwiic'}
def draw(l, copper):
    X = (lambda x: (PL.X1 - x) * K) if copper else (lambda x: (x - PL.X0) * K); Y = lambda y: (y - PL.Y0) * K; o = []
    o.append(f'<rect x="0" y="0" width="{W*K}" height="{H*K}" fill="#f3e6c0" stroke="#333"/>')
    c = lambda n: COL.get(n, '#2f6fb3')
    for n, li, a, b, x, y, w in r['tracks']:
        if li == l: o.append(f'<path d="M{X(a):.1f} {Y(b):.1f}L{X(x):.1f} {Y(y):.1f}" stroke="{c(n)}" stroke-width="{w*K:.1f}" stroke-linecap="round"/>')
    for p in d['pads']:
        if p['layer'] == l: o.append(f'<path d="M{"L".join(f"{X(a):.1f} {Y(b):.1f}" for a, b in p["poly"])}z" fill="{c(p["net"]) if p["net"] else "#b9b9b9"}" stroke="#222" stroke-width=".7"><title>{p["id"]} {p["net"]}</title></path>')
    for li, x, y, q in d['holes']:
        if li == l: o.append(f'<circle cx="{X(x):.1f}" cy="{Y(y):.1f}" r="{q*K:.1f}" fill="#fff" stroke="#222"/>')
    for n, x, y in r['pins']: o.append(f'<circle cx="{X(x):.1f}" cy="{Y(y):.1f}" r="{.95*K:.1f}" fill="{c(n)}" stroke="#111" stroke-width="1.4"><title>joining pin: {n}</title></circle><circle cx="{X(x):.1f}" cy="{Y(y):.1f}" r="{.5*K:.1f}" fill="#fff" pointer-events="none"/>')
    if l == 0:
        for ref, u, a, b, x, y in d['bodies']:
            if bool(u) == copper:
                x1, x2 = sorted((X(a + .25), X(x - .25))); y1, y2 = Y(b + .25), Y(y - .25); big = ref in NAME
                o.append(f'<rect x="{x1:.1f}" y="{y1:.1f}" width="{x2-x1:.1f}" height="{y2-y1:.1f}" fill="{"#fff" if not u else "none"}" fill-opacity=".45" stroke="#111" stroke-width="{1.6 if big else 1}" pointer-events="none"/>')
                t = NAME.get(ref, ref); size = 15 if big and x2 - x1 > 60 else 11; ty = y1 + size + 2 if not copper or big else y1 - 2
                if ref == 'J4' : size = 13
                o.append(f'<text x="{(x1+x2)/2:.1f}" y="{ty:.1f}" font-size="{size}" text-anchor="middle" class="{"b" if big else ""}">{t}</text>')
    else:
        a, b = sorted((X(7.1), X(57.9))); o.append(f'<rect x="{a:.1f}" y="{Y(.96):.1f}" width="{b-a:.1f}" height="{5.08*K:.1f}" fill="none" stroke="#111" stroke-width="1.6" stroke-dasharray="5 3"/><text x="{(a+b)/2:.0f}" y="{Y(-6):.1f}" font-size="15" text-anchor="middle" class="b">Pi socket, on this side</text>' if copper else f'<rect x="{a:.1f}" y="{Y(.96):.1f}" width="{b-a:.1f}" height="{5.08*K:.1f}" fill="none" stroke="#111" stroke-width="1.6" stroke-dasharray="5 3"/><text x="{(a+b)/2:.0f}" y="{Y(-6):.1f}" font-size="15" text-anchor="middle" class="b">Pi socket, underneath</text>')
    for x, y in PL.PEGS: o.append(f'<text x="{X(x):.1f}" y="{Y(y)+4:.1f}" font-size="10" text-anchor="middle">leg</text>')
    return f'<svg viewBox="-1 -1 {W*K+2} {H*K+2}">{"".join(o)}</svg>'
fig = lambda l, c, t: f'<figure><figcaption>{t}</figcaption>{draw(l, c)}</figure>'
n = len(r['pins']); small = sum(1 for b in d['bodies'] if b[1])
open('../layout.html', 'w').write(f'''<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Minotaur Pi hat: board layout</title>
<style>body{{font:15px/1.45 system-ui;margin:20px;max-width:1420px;color:#111;background:#fff}}h1{{font-size:21px;margin:0 0 4px}}h2{{font-size:17px;margin:26px 0 4px}}.g{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,440px),1fr));gap:22px}}figure{{margin:0}}figcaption{{margin:6px 0;font-weight:600}}svg{{width:100%;height:auto;display:block}}svg text{{font-family:system-ui;paint-order:stroke;stroke:#fff;stroke-width:3px}}svg text.b{{font-weight:700}}i{{display:inline-block;width:14px;height:14px;vertical-align:-2px;margin:0 5px 0 14px;border:1px solid #222}}a{{color:#0b57d0}}li{{margin:3px 0}}</style>
<h1>Minotaur Pi hat: board layout, draft 1 (2026-12-21)</h1>
<p><a href="../viewer/pi_hat.html">3D view with legs and spacer</a> · <a href="stack.html">How it stacks</a> · <a href="schematic.html">Schematic</a> · KiCad: <a href="kicad/top.kicad_pcb">top</a>, <a href="kicad/lower.kicad_pcb">lower</a></p>
<p>Each board is {W} × {H} mm. <i style="background:#c0392b"></i>battery <i style="background:#e67e22"></i>5 V <i style="background:#7d8790"></i>ground <i style="background:#2f6fb3"></i>signals. Ringed white dots are the {n} joining pins. Point at a pad for its name.</p>
<h2>Seen from above the finished stack</h2><p>The copper is on the underside, drawn as if the board were clear. The Pi's USB jacks are off to the right.</p>
<div class="g">{fig(0, False, 'Top board: modules and connectors')}{fig(1, False, 'Lower board: Pi header and crossings')}</div>
<h2>Copper side up, as you solder it</h2><p>Mirrored left to right. This is also how the boards lie on the Carvera.</p>
<div class="g">{fig(0, True, f'Top board: {small} small parts go on this side')}{fig(1, True, 'Lower board: only the Pi socket goes on this side')}</div>''')
print('layout.html', n, 'pins')
