"""Build the two KiCad boards. Run with KiCad's own Python (layout.sh does).

boards.py pads            place parts, write pads.json for the router
boards.py final           place parts, add the router's tracks and pins, save both boards
"""
import json, os, sys
import wx; _app = wx.App(False)
import pcbnew
from pcbnew import FromMM, ToMM, VECTOR2I
OUT = os.environ.get('PIHAT_OUT', 'out')
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.dirname(HERE)]
import place as PL
import schematic as S
sys.argv, argv = sys.argv[:1], sys.argv
SHARE = '/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/'
KDIR = os.path.join(os.path.dirname(HERE), 'kicad')
OFF = 100                                  # drawing offset on the KiCad page
V = lambda x, y: VECTOR2I(FromMM(x + OFF), FromMM(y + OFF))
B = pcbnew.B_Cu

def footprints():                          # the same table the schematic uses
    src = open(os.path.join(os.path.dirname(HERE), 'kicad_export.py')).read()
    ns = {}; a = src.index('FP = {'); b = src.index("STROKE = "); exec('S=None\n' + src[a:b], ns); return ns['fp']
fpname = footprints()
NET = {}
for net, pins in S.EXPECT.items():
    for p in pins.split():
        ref, num = p.split('.', 1); num = num.split('_')[0]
        a, _, b = num.partition('-')
        for n in (range(int(a), int(b) + 1) if b else [num]): NET[f'{ref}.{n}'] = net

def new_board():
    b = pcbnew.BOARD(); b.SetCopperLayerCount(2); b.nets = {}
    for n in S.EXPECT:
        ni = pcbnew.NETINFO_ITEM(b, n); b.Add(ni); b.nets[n] = ni
    ds = b.GetDesignSettings(); ds.m_TrackMinWidth = FromMM(0.5); ds.m_MinClearance = FromMM(0.3); ds.m_CopperEdgeClearance = FromMM(0.8)
    ds.m_HoleClearance = FromMM(0.25); ds.m_SolderMaskMinWidth = 0; ds.m_MinSilkTextHeight = 0
    r = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_RECT); r.SetStart(V(PL.X0, PL.Y0)); r.SetEnd(V(PL.X1, PL.Y1)); r.SetLayer(pcbnew.Edge_Cuts); r.SetWidth(FromMM(0.1)); b.Add(r)
    for i, (x, y) in enumerate(PL.PEGS):
        f = pcbnew.FOOTPRINT(b); f.SetReference(f'H{i+1}'); f.Reference().SetVisible(False); f.SetAttributes(pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_BOARD_ONLY)
        pad(f, '', 0, 0, PL.PEG_HOLE, PL.PEG_HOLE, PL.PEG_HOLE, npth=True); f.SetPosition(V(x, y)); b.Add(f)
    return b

def pad(f, num, x, y, w, h, drill, npth=False, shape=None):
    p = pcbnew.PAD(f); p.SetNumber(str(num)); p.SetAttribute(pcbnew.PAD_ATTRIB_NPTH if npth else pcbnew.PAD_ATTRIB_PTH)
    p.SetShape(shape or (pcbnew.PAD_SHAPE_CIRCLE if w == h else pcbnew.PAD_SHAPE_OVAL)); p.SetSize(VECTOR2I(FromMM(w), FromMM(h))); p.SetDrillSize(VECTOR2I(FromMM(drill), FromMM(drill)))
    ls = pcbnew.LSET()
    if npth: ls.AddLayer(pcbnew.F_Mask); ls.AddLayer(pcbnew.B_Mask)
    else: ls.AddLayer(B); ls.AddLayer(pcbnew.B_Mask)
    p.SetLayerSet(ls); p.SetPosition(VECTOR2I(FromMM(x), FromMM(y))); f.Add(p); return p

def outline(f, x1, y1, x2, y2, layer=pcbnew.F_SilkS):
    r = pcbnew.PCB_SHAPE(f, pcbnew.SHAPE_T_RECT); r.SetStart(VECTOR2I(FromMM(x1), FromMM(y1))); r.SetEnd(VECTOR2I(FromMM(x2), FromMM(y2))); r.SetLayer(layer); r.SetWidth(FromMM(0.12)); f.Add(r)

def load(b, ref):
    if ref == 'U1':                        # Pololu D36V50Fx drawing 0J1732, top view, pin edge down, origin at the centre
        f = pcbnew.FOOTPRINT(b); xs = [-6.35, -3.81, -1.27, 1.27, 3.81]
        for n, x in zip(['VOUT', 'GND', 'GND', 'VIN', 'VRP'], xs):
            for y in (8.89, 11.43): pad(f, n, x, y, 1.9, 1.9, 1.0)
        pad(f, 'PG', 6.35, 8.89, 1.9, 1.9, 1.0); pad(f, 'EN', 6.35, 11.43, 1.9, 1.9, 1.0)
        outline(f, -12.7, -12.7, 12.7, 12.7); outline(f, -12.7, -12.7, 12.7, 12.7, pcbnew.F_CrtYd)
    else:
        lib, n = fpname(ref).split(':')
        f = pcbnew.FootprintLoad(f'{KDIR}/pi-hat.pretty' if lib == 'pi-hat' else SHARE + lib + '.pretty', n)
    f.SetReference(ref); f.SetValue(S.PARTS[ref][0]); f.Value().SetVisible(False)
    return f

def tune(ref, f):
    """Bigger pads for hand soldering on bare milled copper, copper on the underside only."""
    for p in f.Pads():
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD: continue
        if p.GetNumber() == '': p.SetAttribute(pcbnew.PAD_ATTRIB_NPTH); p.SetSize(p.GetDrillSize()); continue
        w, h = ToMM(p.GetSize().x), ToMM(p.GetSize().y)
        size = {'J3': (1.8, 2.5), 'J5': (1.8, 2.5), 'J4': (1.3, 2.4), 'U6': (1.9, 1.9), 'J7': (1.9, 1.9), 'J8': (1.9, 1.9), 'JP1': (1.9, 1.9)}.get(ref) or ((1.75, 2.0) if ref[0] == 'C' else (w, h))
        p.SetShape(pcbnew.PAD_SHAPE_CIRCLE if size[0] == size[1] else pcbnew.PAD_SHAPE_OVAL); p.SetSize(VECTOR2I(FromMM(size[0]), FromMM(size[1])))
        ls = pcbnew.LSET(); ls.AddLayer(B); ls.AddLayer(pcbnew.B_Mask); p.SetLayerSet(ls)

def nets(b, ref, f):
    for p in f.Pads():
        n = NET.get(f'{ref}.{p.GetNumber()}')
        if n: p.SetNet(b.nets[n])

def pi_header(b):
    f = pcbnew.FOOTPRINT(b); f.SetReference('J2'); f.SetValue('2x20 stacking socket, 3 mm off the board'); f.Value().SetVisible(False)
    for n in range(1, 41):
        x = 8.37 + PL.P * ((n - 1) // 2); y = 4.77 if n % 2 else 2.23
        if f'J2.{n}' in NET:               # pads reach outward, where the iron comes from
            p = pad(f, n, x, y, 1.75, 2.5, 1.0); p.SetOffset(VECTOR2I(0, FromMM(0.35 if n % 2 else -0.35)))
        else: pad(f, '', x, y, 1.0, 1.0, 1.0, npth=True)
    outline(f, 7.1, 0.96, 57.9, 6.04, pcbnew.B_SilkS); b.Add(f); f.SetPosition(V(0, 0)); nets(b, 'J2', f)

def build():
    t, a = new_board(), new_board()
    for table, under in ((PL.TOP, 0), (PL.UNDER, 1)):
        for ref, (x, y, rot) in table.items():
            f = load(t, ref); t.Add(f); tune(ref, f)
            if under: f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
            f.SetPosition(V(x, y)); f.SetOrientationDegrees(rot); nets(t, ref, f)
    pi_header(a)
    miss = set(S.PARTS) - set(PL.TOP) - set(PL.UNDER) - {'J2'}
    assert not miss, miss
    return t, a

def pins(b, sites):
    for i, (net, x, y) in enumerate(sites):
        f = pcbnew.FOOTPRINT(b); f.SetReference(f'P{i+1}'); f.Reference().SetVisible(False); f.SetValue(net); f.Value().SetVisible(False); f.SetAttributes(pcbnew.FP_BOARD_ONLY | pcbnew.FP_EXCLUDE_FROM_BOM)
        p = pad(f, 1, 0, 0, 1.9, 1.9, 1.0); b.Add(f); f.SetPosition(V(x, y)); p.SetNet(b.nets[net])

def poly(p):
    ps = pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(ps, B, 0, FromMM(0.005), pcbnew.ERROR_OUTSIDE)
    o = ps.Outline(0); return [[ToMM(o.CPoint(i).x) - OFF, ToMM(o.CPoint(i).y) - OFF] for i in range(o.PointCount())]

if __name__ == '__main__':
    t, a = build()
    if argv[1] == 'pads':
        out = {'pads': [], 'holes': [], 'bodies': []}
        for li, b in enumerate((t, a)):
            for f in b.GetFootprints():
                for p in f.Pads():
                    c = p.GetPosition(); xy = [ToMM(c.x) - OFF, ToMM(c.y) - OFF]
                    if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH: out['holes'].append([li, *xy, ToMM(p.GetDrillSize().x) / 2])
                    else: out['pads'].append({'id': f'{f.GetReference()}.{p.GetNumber()}', 'layer': li, 'net': p.GetNetname(), 'xy': xy, 'poly': poly(p)})
                layer = pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd
                c = f.GetCourtyard(layer)
                if li == 0 and c.OutlineCount():
                    bb = c.BBox(); out['bodies'].append([f.GetReference(), int(f.IsFlipped()), *(round(ToMM(v) - OFF, 3) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom()))])
        json.dump(out, open(f'{HERE}/{OUT}/pads.json', 'w'))
        # bodies that hit each other: same side only
        bs = out['bodies']; n = 0
        for i, p in enumerate(bs):
            if p[2] < PL.X0 - 1.2 or p[3] < PL.Y0 - 1.2 or p[4] > PL.X1 + 1.2 or p[5] > PL.Y1 + 1.2: print('off the board:', p); n += 1
            for q in bs[i + 1:]:
                if p[1] == q[1] and min(p[4], q[4]) - max(p[2], q[2]) > .05 and min(p[5], q[5]) - max(p[3], q[3]) > .05: print('bodies overlap:', p[0], q[0]); n += 1
        print(len(out['pads']), 'pads;', n, 'placement problems')
    else:
        r = json.load(open(f'{HERE}/routes.json'))
        for li, (b, name) in enumerate(((t, 'top'), (a, 'lower'))):
            pins(b, r['pins'])
            for net, l, x1, y1, x2, y2, w in r['tracks']:
                if l != li: continue
                k = pcbnew.PCB_TRACK(b); k.SetStart(V(x1, y1)); k.SetEnd(V(x2, y2)); k.SetWidth(FromMM(w)); k.SetLayer(B); k.SetNet(b.nets[net]); b.Add(k)
            tx = pcbnew.PCB_TEXT(b); tx.SetText(f'Minotaur Pi hat: {name} board'); tx.SetPosition(V(28, 59 if li else 11.5)); tx.SetLayer(pcbnew.F_SilkS); tx.SetTextSize(VECTOR2I(FromMM(1.2), FromMM(1.2))); b.Add(tx)
            pcbnew.SaveBoard(f'{KDIR}/{name}.kicad_pcb', b)
        print('saved', KDIR)
