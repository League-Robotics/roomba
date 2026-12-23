"""Quick look at out/pads.json + out/routes.json, both layers seen from above: pic.py out.png"""
import json, sys, colorsys, os
from PIL import Image, ImageDraw, ImageFont
import place as PL; O = os.environ.get('PIHAT_OUT', 'out')
d = json.load(open(O+'/pads.json')); r = json.load(open(os.environ.get('R') or O+'/routes.json')) if os.path.exists(O+'/routes.json') else {'pins': [], 'tracks': []}
names = sorted({p['net'] for p in d['pads'] if p['net']}); K = 12; W = (PL.X1 - PL.X0) * K; H = (PL.Y1 - PL.Y0) * K
col = lambda n: tuple(int(255 * c) for c in colorsys.hsv_to_rgb(names.index(n) * .381 % 1, .75, .8)) if n in names else (150, 150, 150)
im = Image.new('RGB', (2 * W + 20, H), 'white'); g = ImageDraw.Draw(im); font = ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', 13)
def T(l, x, y): return ((x - PL.X0) * K + l * (W + 20), (y - PL.Y0) * K)
for l in (0, 1): g.rectangle([T(l, PL.X0, PL.Y0), T(l, PL.X1, PL.Y1)], outline='black')
for ref, u, a, b, c, e in d['bodies']: g.rectangle([T(0, a, b), T(0, c, e)], outline=(190, 190, 190) if u else (90, 90, 90))
for n, l, x1, y1, x2, y2, w in r['tracks']:
    g.line([T(l, x1, y1), T(l, x2, y2)], fill=col(n), width=int(w * K))
    for x, y in ((x1, y1), (x2, y2)): X, Y = T(l, x, y); q = w * K / 2; g.ellipse([X - q, Y - q, X + q, Y + q], fill=col(n))
for p in d['pads']: g.polygon([T(p['layer'], *q) for q in p['poly']], fill=col(p['net']), outline='black')
for l, x, y, q in d['holes']: X, Y = T(l, x, y); q *= K; g.ellipse([X - q, Y - q, X + q, Y + q], outline='black')
for n, x, y in r['pins']:
    for l in (0, 1): X, Y = T(l, x, y); q = .95 * K; g.ellipse([X - q, Y - q, X + q, Y + q], fill=col(n), outline='black'); g.ellipse([X - 5, Y - 5, X + 5, Y + 5], fill='white')
for ref, u, a, b, c, e in d['bodies']: g.text(T(0, a, b), ref, fill='black', font=font)
im.save(sys.argv[1])
