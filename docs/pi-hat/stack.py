#!/usr/bin/env python3
"""Draw how the milled boards stack (stack.html). Heights in mm, to scale. Run: python3 stack.py"""
import os
HERE = os.path.dirname(os.path.abspath(__file__))
FR4, CU, TIN = '#d9c38a', '#c8641e', '#8d99a6'
T = 1.6                       # board thickness (our pick; Eric's blanks are 1.5 to 1.6)
RAISE = 3.0                   # Pi socket body stands this far off the board so its pins can be soldered
PI_BASE, PI_SOCK = 2.5, 8.5   # typical Pi header base and socket body: measure
CLIP, PIN = 2.5, 11.6         # typical 0.1" header: plastic clip, whole pin: measure

class View:
    def __init__(s, k, W, zlo, zhi, up=True, x0=0):
        s.k, s.W, s.zlo, s.zhi, s.up, s.x0, s.o = k, W, zlo, zhi, up, x0, []
    def y(s, z): return ((s.zhi - z) if s.up else (z - s.zlo)) * s.k
    def rect(s, x, z, w, h, c, st='#333', sw=1, rx=0, dash=''):
        y = min(s.y(z), s.y(z + h))
        s.o.append(f'<rect x="{(x-s.x0)*s.k:.1f}" y="{y:.1f}" width="{w*s.k:.1f}" height="{h*s.k:.1f}" fill="{c}" stroke="{st}" stroke-width="{sw}" rx="{rx}" {dash and f"stroke-dasharray={chr(34)}{dash}{chr(34)}"}/>')
    def poly(s, pts, c): s.o.append(f'<path d="M{"L".join(f"{(x-s.x0)*s.k:.1f} {s.y(z):.1f}" for x, z in pts)}z" fill="{c}" stroke="#555" stroke-width=".7"/>')
    def text(s, x, z, t, a='start', c='#111', b=False): s.o.append(f'<text x="{(x-s.x0)*s.k:.1f}" y="{s.y(z)+4:.1f}" text-anchor="{a}" fill="{c}" {"font-weight=700" if b else ""}>{t}</text>')
    def lead(s, x1, z1, x2, z2): s.o.append(f'<path d="M{(x1-s.x0)*s.k:.1f} {s.y(z1):.1f}L{(x2-s.x0)*s.k:.1f} {s.y(z2):.1f}" stroke="#666" stroke-width="1" fill="none"/><circle cx="{(x1-s.x0)*s.k:.1f}" cy="{s.y(z1):.1f}" r="2.4" fill="#666"/>')
    def svg(s, w=None):
        W, H = s.W * s.k, (s.zhi - s.zlo) * s.k
        return f'<svg viewBox="0 0 {W:.0f} {H:.0f}" style="width:{w or W:.0f}px;max-width:100%">{"".join(s.o)}</svg>'

def board(v, x, z, w):                                # copper is always on the underside (the Pi side)
    v.rect(x, z, w, T, FR4); v.rect(x, z - .25, w, .25, CU, CU, 0)
def joint(v, x, z): v.poly([(x - .95, z - .25), (x + .95, z - .25), (x + .35, z - 1.1), (x - .35, z - 1.1)], TIN)
def smd(v, x, z, w, h): v.rect(x, z - .25 - h, w, h, '#333'); v.rect(x - .6, z - .65, .6, .4, TIN, TIN); v.rect(x + w, z - .65, .6, .4, TIN, TIN)
def pin(v, x, lo, hi): v.rect(x - .32, lo, .64, hi - lo, '#e3b83a', '#8a6d12', .7)

PX = [27 + 2.54 * i for i in range(2)]
def pi_part(v):
    v.rect(4, -1.4, 85, 1.4, '#2f7d4a'); v.rect(72, 0, 17, 16, '#c9ced4'); v.rect(14, -0, 9, 2, '#333')
    v.rect(PX[0] - 1.27, 0, 5.08, PI_BASE, '#222')
    for x in PX: pin(v, x, -2.5, 8.5)
def lower(v, z):
    board(v, 4, z, 64)
    v.rect(PX[0] - 1.27, z - RAISE - PI_SOCK, 5.08, PI_SOCK, '#222')
    for x in PX: pin(v, x, z - RAISE, z + T + .6); joint(v, x, z)
IX = [41, 43.54, 46.08]
def upper(v, z, parts=True, modules=True):
    board(v, 4, z, 64); top = z + T
    smd(v, 17, z, 4.9, 1.75); smd(v, 33, z, 2, 1.25); smd(v, 52, z, 2.9, 1.2)
    v.rect(6, top, 8, 7.5, '#e8b400', rx=2); pin(v, 8, z - 1, top); pin(v, 12, z - 1, top); joint(v, 8, z); joint(v, 12, z)
    v.rect(58, top, 8, 3.2, '#f4f4f4'); v.rect(58, top, 1.4, 11, '#f4f4f4')
    for x in (60.5, 64.4): pin(v, x, z - 1, top + 11); joint(v, x, z)
    for x in (18, 33.24): pin(v, x, z - 1, top + 1); joint(v, x, z); v.rect(x - 1.27, top, 2.54, 8.5, '#222')
    if modules: v.rect(16.6, top + 8.5, 18, 1.2, '#1b1f2a'); v.rect(22, top + 9.7, 7, 1.2, '#999'); v.rect(16.6 + 1.1, top + 5, .64, 3.5, '#e3b83a', '#8a6d12', .5)

def stack(v, gap, sock, z=PI_BASE + PI_SOCK + RAISE):
    lower(v, z); zu = z + T + gap
    for x in (4, 64.5): v.rect(x, z + T, 3.5, gap, '#5aa9e6')
    for x in IX:
        if sock:
            v.rect(x - 1.27, z + T, 2.54, PI_SOCK, '#222'); pin(v, x, z - 1, z + T); joint(v, x, z)
            pin(v, x, zu - 6 + 1.6, zu + T + CLIP + .3)
        else: pin(v, x, zu + T + CLIP - PIN, zu + T + CLIP); joint(v, x, z)
    upper(v, zu)
    for x in IX: joint(v, x, zu); v.rect(x - 1.27, zu + T, 2.54, CLIP, '#222')
    return z, zu

out = []
v = View(9, 128, -4, 37); z, zu = stack(v, 5, False); pi_part(v)
X = 94
for zz, yy, xx, t in [(zu + T + 9, 35, 34, 'ESP32 and Pololu modules plug in on top'), (zu + T + 7, 31.5, 65.5, 'switch, battery and other connectors on top'), (zu + T + 1.5, 28, IX[2] + 1, 'pin clips end up outside, on top'),
                      (zu + .8, 23.8, 67, '<tspan font-weight="700">top board</tspan>: power, ESP32, connectors'), (zu - 1.1, 20.9, 55, 'small parts hang in the gap'), (z + T + 1.6, 18.1, 67, 'printed spacer, 5 mm'),
                      (z + .8, 15.3, 67, '<tspan font-weight="700">lower board</tspan>: Pi header and crossings'), (z - .8, 12.4, PX[1] + .4, 'solder here: Pi socket stands 3 mm off the board'), (6, 7, PX[1] + .9, 'Pi socket on the Pi header'), (12, 9.7, 88, 'Pi USB jacks, 16 mm tall: boards stop here')]:
    v.lead(xx, zz, X - .6, yy); v.text(X, yy, t)
v.text(5, -3.2, 'Raspberry Pi 4', b=True)
out.append('<h2>Finished, on the Pi (permanent version: pins soldered at both boards)</h2><p>Orange is copper. It is on the <b>underside of both boards</b>.</p>' + v.svg())

steps = []
for i, t in enumerate(['1. Top board, copper up, in a printed holder. Drop connectors and pin headers in from below; solder everything from above.',
                       '2. Drop the printed spacer on.', '3. Drop the lower board over the pins, copper up. Solder the pins and the Pi socket.', '4. Turn the finished stack over, plug in the modules, and put it on the Pi.']):
    z = 14; zu = z + T + 5
    if i < 3:
        v = View(4.6, 70, 0, 36, up=False, x0=1); 
        v.rect(2, zu + T - .1, 3, 13.6, '#cfd8dc'); v.rect(67, zu + T - .1, 3, 13.6, '#cfd8dc')
        upper(v, zu, modules=False)
        for x in IX: pin(v, x, zu + T + CLIP - PIN, zu + T + CLIP); joint(v, x, zu); v.rect(x - 1.27, zu + T, 2.54, CLIP, '#222')
        if i >= 1:
            for x in (4, 64.5): v.rect(x, z + T, 3.5, 5, '#5aa9e6')
        if i >= 2:
            lower(v, z)
            for x in IX: joint(v, x, z)
    else:
        v = View(4.6, 90, -3, 38, x0=1); stack(v, 5, False); pi_part(v)
    steps.append(f'<div class="s">{v.svg()}<p>{t}</p></div>')
out.append('<h2>Building it: every joint is soldered from above</h2><p>Drawn as it sits on the bench, upside down until step 4.</p><div class="g">' + ''.join(steps) + '</div>')

v = View(9, 128, -4, 41); z, zu = stack(v, 8.5, True); pi_part(v)
for zz, yy, xx, t in [(zu + .8, 27.5, 67, 'top board: same board, same pins'), (z + T + 5, 21, IX[2] + 1.2, '<tspan font-weight="700">sockets</tspan> soldered to the lower board'), (z + T + 3, 18, 67, 'taller printed spacer, 8.5 mm'), (z + .8, 15.2, 67, 'lower board: same board')]:
    v.lead(xx, zz, X - .6, yy); v.text(X, yy, t)
out.append('<h2>Mock-up version: pulls apart for rework</h2><p>The boards are identical. Only the sockets and the spacer change.</p>' + v.svg())

NOTES = '''<h2>Why the copper faces down</h2><ul>
<li>A through-hole part can only be soldered from the side opposite its body. With copper down, the switch, battery and module connectors sit on top and are soldered while the board lies copper up on the bench.</li>
<li>If the copper faced up instead, every one of those connectors would cover its own solder joints.</li>
<li>One part ends up on the copper side: the 40-pin Pi socket. It gets long pins and stands 3 mm off the board, so an iron can reach both rows, one from each side.</li></ul>
<h2>Numbers</h2><table><tr><th>What</th><th>Value</th><th>From</th></tr>
<tr><td>Board thickness</td><td>1.6 mm</td><td>standard FR4; the blanks are "about 1.5"</td></tr>
<tr><td>Pin header</td><td>11.6 mm pin, 2.5 mm clip</td><td>typical; please measure one (Eric)</td></tr>
<tr><td>Gap, permanent</td><td>5 mm</td><td>about the most an 11.6 mm pin allows, with its short end pushed flush into the clip: 11.6 − 2.5 clip − 1.6 − 1.6 − 0.9 for the solder joint</td></tr>
<tr><td>Tallest part in the gap</td><td>about 2.4 mm (diode)</td><td>typical for its package</td></tr>
<tr><td>Gap, mock-up</td><td>8.5 mm</td><td>height of a standard 0.1" socket</td></tr>
<tr><td>Pi socket standoff</td><td>3 mm</td><td>our pick</td></tr></table>
<h2>Limits for milling</h2><ul>
<li>30° V-bit with a 0.2 mm tip cuts about 0.25 mm wide. The tightest parts are the two TPS22918 and the LTC4412, with pins 0.95 mm apart, and the Qwiic socket at 1.0 mm.</li>
<li>No solder mask, and loose copper is cleared, as in the garage guidelines. The guideline's 4 mm pads and 1.2 mm gaps cannot fit 0.1" headers, so those get pads of about 1.9 mm. Everything else gets the big sizes where there is room.</li>
<li>Both boards fit side by side in one 150 × 100 mm blank if each stays under about 72 × 95 mm.</li></ul>'''
css = 'body{font:15px sans-serif;margin:16px;color:#111;background:#fff;max-width:1200px}h1{font-size:20px}h2{font-size:17px;margin:26px 0 6px}svg{display:block;background:#f7f9fb;border:1px solid #bbb}svg text{font:12.5px sans-serif}.g{display:flex;flex-wrap:wrap;gap:14px}.s{width:420px}.s p{margin:6px 0 10px}table{border-collapse:collapse}td,th{border:1px solid #bbb;padding:3px 9px;text-align:left}th{background:#eee}li{margin:5px 0;max-width:900px}'
open(f'{HERE}/stack.html', 'w').write(f'<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>Minotaur Pi hat: board stack</title><style>{css}</style><h1>Minotaur Pi hat: how the milled boards stack (2026-12-21)</h1>'
    '<p>Side view, to scale. <a href="schematic.html">Schematic</a> · <a href="layout.html">Board layout</a> · <a href="../viewer/pi_hat.html">3D view with legs</a></p>' + ''.join(out) + NOTES + '</html>\n')
