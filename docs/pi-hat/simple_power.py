#!/usr/bin/env python3
"""Sketch of the simpler power design with DROK modules (simple-power.html). Run: python3 simple_power.py"""
o = []
def box(x, y, w, h, t, sub=(), c='#fff', dash=''):
    o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="5" fill="{c}" stroke="#222" stroke-width="1.6" {dash}/><text x="{x+w/2}" y="{y+23}" text-anchor="middle" font-weight="700">{t}</text>')
    for i, s in enumerate(sub): o.append(f'<text x="{x+w/2}" y="{y+42+i*17}" text-anchor="middle" font-size="13">{s}</text>')
def line(p, c, w=4, arrow=True): o.append(f'<path d="M{"L".join(f"{a} {b}" for a, b in p)}" fill="none" stroke="{c}" stroke-width="{w}" {'marker-end="url(#%s)"' % {"#c0392b": "r", "#e67e22": "o", "#2f6fb3": "b"}[c] if arrow else ""}/>')
def text(x, y, t, a='start', c='#111', s=13): o.append(f'<text x="{x}" y="{y}" text-anchor="{a}" fill="{c}" font-size="{s}">{t}</text>')
R, O, B = '#c0392b', '#e67e22', '#2f6fb3'
box(10, 215, 110, 62, 'Battery', ['XT30, fused']); box(155, 215, 110, 62, 'Panel switch')
line([(120, 246), (151, 246)], R); line([(265, 246), (320, 246)], R, arrow=False); line([(320, 75), (320, 440)], R, arrow=False)
for y in (75, 246, 440): line([(320, y), (366, y)], R)
for y in (75, 246, 440):                             # 100 uF from each IN+ to ground
    o.append(f'<path d="M345 {y}V{y+22}M333 {y+22}H357M333 {y+28}H357M345 {y+28}V{y+42}M336 {y+42}H354M340 {y+46}H350" stroke="#222" stroke-width="2" fill="none"/>'); text(330, y + 62, '100 µF')
g = '#dff0e3'
box(370, 40, 170, 70, 'Module A: 5 V', ['always on'], g); box(370, 211, 170, 70, 'Module B: 5.4 V', ['about 1.2 A, Pi 4 at work'], g); box(370, 405, 170, 70, 'Module C: 5 V', ['about 0.5 A'], g)
box(720, 30, 190, 90, 'ESP32-C6', ['stays on whenever', 'the switch is on']); line([(540, 75), (716, 75)], O)
box(720, 206, 190, 80, 'Raspberry Pi', ['about 5.0 V at its pins']); line([(540, 246), (588, 246)], O, arrow=False)
o.append(f'<path d="M588 232L588 260L614 246z" fill="#222"/><path d="M615 232V260" stroke="#222" stroke-width="3"/>'); line([(616, 246), (716, 246)], O); text(602, 224, 'one diode', 'middle')
box(720, 395, 190, 90, 'LiDAR + HuskyLens', ['go on and off together', '']); line([(540, 440), (716, 440)], O)
line([(790, 120), (790, 145), (640, 145), (640, 325), (459, 325), (459, 285)], B, 2.5); line([(840, 120), (840, 165), (690, 165), (690, 519), (459, 519), (459, 479)], B, 2.5)
for y in (325, 519): o.append(f'<circle cx="550" cy="{y}" r="17" fill="#fff" stroke="{B}" stroke-width="2"/><text x="550" y="{y+5}" text-anchor="middle" font-size="13" font-weight="700">Q</text>')
text(550, 360, 'transistor pulls EN low = off', 'middle', B); text(715, 535, 'its own wire', 'start', B, 12); text(467, 305, 'EN', 'start', B); text(467, 499, 'EN', 'start', B)
gone = 'the Pololu, 2 power MOSFETs, the ideal-diode chip, both load switches, a transistor, 8 resistors, 13 capacitors, the spike clamp, both LEDs and the force-on jumper'
open('simple-power.html', 'w').write(f'''<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Minotaur Pi hat: simpler power</title>
<style>body{{font:15px/1.5 system-ui;margin:22px;max-width:960px;color:#111;background:#fff}}h1{{font-size:21px}}h2{{font-size:16px;margin:20px 0 4px}}svg{{width:100%;height:auto;background:#fafafa;border:1px solid #ccc}}svg text{{font-family:system-ui}}td,th{{border:1px solid #ccc;padding:4px 10px;text-align:left}}table{{border-collapse:collapse}}</style>
<h1>Simpler power: three DROK modules, switched by their enable pins (sketch, 2026-12-21)</h1>
<svg viewBox="0 0 925 550" font-size="15"><defs>{"".join(f'<marker id="{i}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="{m}" markerHeight="{m}" orient="auto"><path d="M0 0L10 5L0 10z" fill="{c}"/></marker>' for i, c, m in (("r", R, 3.4), ("o", O, 3.4), ("b", B, 4.5)))}</defs>{"".join(o)}</svg>
<p><b style="color:{R}">Red</b>: battery. <b style="color:{O}">Orange</b>: 5 V. <b style="color:{B}">Blue</b>: on/off from the ESP32. Ground and data lines are left out; the data side does not change.</p>
<h2>Parts</h2><p>66 becomes about 44. Gone: {gone}. New: 3 modules with a 100 µF capacitor across each input, 2 small transistors with a resistor each, 1 diode.</p>
<h2>With two modules instead</h2><table><tr><th>LiDAR and HuskyLens on</th><th>What happens</th></tr><tr><td>Module A, with the ESP32</td><td>They stay powered whenever the switch is on</td></tr><tr><td>Module B, with the Pi</td><td>They go off with the Pi. About 1.7 A, over the 1.5 A the sheet allows without cooling</td></tr></table>
<p>Load currents are estimates, except the LiDAR's, which is from its datasheet.</p>''')
