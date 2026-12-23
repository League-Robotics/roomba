"""Build the KiCad board (run with ./kpy.sh). boards.py pads <folder> | boards.py final"""
import json, os, sys
import wx; _app = wx.App(False)
import pcbnew; from pcbnew import FromMM, ToMM, VECTOR2I
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.dirname(HERE)]
import place as PL, schematic as S
SHARE = '/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/'; OFF = 60; B = pcbnew.B_Cu
V = lambda x, y: VECTOR2I(FromMM(x + OFF), FromMM(y + OFF))
R, C, Q = 'Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal', 'Capacitor_THT:CP_Radial_D8.0mm_P3.50mm', 'Package_TO_SOT_THT:TO-92_Inline_Wide'
FP = {'J1': 'Connector_AMASS:AMASS_XT30PW-M_1x02_P2.50mm_Horizontal', 'F1': 'Fuse:Fuseholder_Blade_Mini_Keystone_3568', 'D1': 'Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal', 'D2': 'Diode_THT:D_DO-201AD_P15.24mm_Horizontal',
      'SW1': 'Button_Switch_THT:SW_PUSH_6mm', 'JP1': 'Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical', 'J3': 'Connector_PinHeader_2.54mm:PinHeader_1x05_P2.54mm_Vertical', 'J8': 'Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical',
      **dict.fromkeys(['J2', 'J4', 'J5'], 'Connector_JST:JST_XH_B5B-XH-A_1x05_P2.50mm_Vertical'), **dict.fromkeys(['J6', 'J7'], 'Connector_JST:JST_XH_B4B-XH-A_1x04_P2.50mm_Vertical')}
SIZE = {'J3': (1.8, 1.8), 'J8': (1.8, 1.8), 'JP1': (1.8, 1.8), 'U4': (1.8, 1.8), 'R': (2.2, 2.2), 'Q': (1.6, 2.4), 'C': (2.0, 2.4), 'J2': (1.8, 2.6), 'J4': (1.8, 2.6), 'J5': (1.8, 2.6), 'J6': (1.8, 2.6), 'J7': (1.8, 2.6), 'SW1': (2.4, 2.4), 'D1': (2.4, 2.4)}

def pad(f, num, x, y, w, h, drill, npth=False):
    p = pcbnew.PAD(f); p.SetNumber(str(num)); p.SetAttribute(pcbnew.PAD_ATTRIB_NPTH if npth else pcbnew.PAD_ATTRIB_PTH); p.SetShape(pcbnew.PAD_SHAPE_CIRCLE if w == h else pcbnew.PAD_SHAPE_OVAL)
    p.SetSize(VECTOR2I(FromMM(w), FromMM(h))); p.SetDrillSize(VECTOR2I(FromMM(drill), FromMM(drill))); ls = pcbnew.LSET()
    for l in ((pcbnew.F_Mask, pcbnew.B_Mask) if npth else (B, pcbnew.B_Mask)): ls.AddLayer(l)
    p.SetLayerSet(ls); p.SetPosition(VECTOR2I(FromMM(x), FromMM(y))); f.Add(p); return p
def rect(f, x1, y1, x2, y2):
    for l in (pcbnew.F_SilkS, pcbnew.F_CrtYd):
        r = pcbnew.PCB_SHAPE(f, pcbnew.SHAPE_T_RECT); r.SetStart(VECTOR2I(FromMM(x1), FromMM(y1))); r.SetEnd(VECTOR2I(FromMM(x2), FromMM(y2))); r.SetLayer(l); r.SetWidth(FromMM(.12)); f.Add(r)

def load(b, ref):
    if ref in ('U1', 'U2', 'U3'):                    # DROK module lying flat, parts up: scaled from the maker's sheet (pins 2.54 apart), about 19.5 x 10.7
        f = pcbnew.FOOTPRINT(b)
        for i, n in enumerate(('VO', 'GND', 'IN', 'EN')): pad(f, n, 0, 2.54 * i, 2.2 if n != 'EN' else 1.8, 1.8, 1.0)
        rect(f, -18.3, -1.7, 1.6, 9.3)
    elif ref in ('W1', 'W2'):
        n = 5 if ref == 'W1' else 4; f = pcbnew.FOOTPRINT(b)
        for i in range(n): pad(f, f'a{i+1}', 2.5 * i, 7.6, 1.8, 2.6, 1.0); pad(f, f'b{i+1}', 2.5 * i, 0, 1.8, 2.6, 1.0)
        rect(f, -1.4, -1.8, 2.5 * n - 1.1, 9.4)
    else:
        name = FP.get(ref) or {'R': R, 'C': C, 'Q': Q}.get(ref[0])
        lib, n = ('pi-hat', 'ESP32-C6_SuperMini') if ref == 'U4' else name.split(':')
        f = pcbnew.FootprintLoad(HERE + '/../../pi-hat/kicad/pi-hat.pretty' if ref == 'U4' else SHARE + lib + '.pretty', n)
        for p in f.Pads():
            if p.GetNumber() == '': p.SetAttribute(pcbnew.PAD_ATTRIB_NPTH); p.SetSize(p.GetDrillSize()); continue
            z = SIZE.get(ref) or SIZE.get(ref[0])
            if z: p.SetShape(pcbnew.PAD_SHAPE_CIRCLE if z[0] == z[1] else pcbnew.PAD_SHAPE_OVAL); p.SetSize(VECTOR2I(FromMM(z[0]), FromMM(z[1])))
            ls = pcbnew.LSET(); ls.AddLayer(B); ls.AddLayer(pcbnew.B_Mask); p.SetLayerSet(ls)
    f.SetReference(ref); f.SetValue(S.PARTS[ref][0]); f.Value().SetVisible(False); return f

def build():
    b = pcbnew.BOARD(); b.SetCopperLayerCount(2); b.nets = {}
    for n in S.EXPECT: ni = pcbnew.NETINFO_ITEM(b, n); b.Add(ni); b.nets[n] = ni
    ds = b.GetDesignSettings(); ds.m_TrackMinWidth = FromMM(.5); ds.m_MinClearance = FromMM(.4); ds.m_CopperEdgeClearance = FromMM(.8); ds.m_SolderMaskMinWidth = 0
    r = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_RECT); r.SetStart(V(PL.X0, PL.Y0)); r.SetEnd(V(PL.X1, PL.Y1)); r.SetLayer(pcbnew.Edge_Cuts); r.SetWidth(FromMM(.1)); b.Add(r)
    for i, (x, y) in enumerate(PL.HOLES):
        f = pcbnew.FOOTPRINT(b); f.SetReference(f'H{i+1}'); f.Reference().SetVisible(False); f.SetAttributes(pcbnew.FP_BOARD_ONLY); pad(f, '', 0, 0, PL.HOLE, PL.HOLE, PL.HOLE, True); f.SetPosition(V(x, y)); b.Add(f)
    assert set(PL.ALL) == set(S.PARTS), set(PL.ALL) ^ set(S.PARTS)
    for ref, (x, y, a) in PL.ALL.items():
        f = load(b, ref); b.Add(f); f.SetPosition(V(x, y)); f.SetOrientationDegrees(a); seen = set()
        for p in f.Pads():
            n = S.NET.get(f'{ref}.{p.GetNumber()}'); seen.add(f'{ref}.{p.GetNumber()}')
            if n: p.SetNet(b.nets[n])
        want = {k for k in S.NET if k.split('.')[0] == ref}; assert want <= seen, (ref, want - seen)
    return b
def poly(p):
    ps = pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(ps, B, 0, FromMM(.005), pcbnew.ERROR_OUTSIDE); o = ps.Outline(0)
    return [[ToMM(o.CPoint(i).x) - OFF, ToMM(o.CPoint(i).y) - OFF] for i in range(o.PointCount())]
if __name__ == '__main__':
    b = build()
    if sys.argv[1] == 'pads':
        out = {'pads': [], 'holes': [], 'bodies': []}
        for f in b.GetFootprints():
            for p in f.Pads():
                c = p.GetPosition(); xy = [ToMM(c.x) - OFF, ToMM(c.y) - OFF]
                if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH: out['holes'].append([0, *xy, ToMM(p.GetDrillSize().x) / 2])
                else: out['pads'].append({'id': f'{f.GetReference()}.{p.GetNumber()}', 'layer': 0, 'net': p.GetNetname(), 'xy': xy, 'poly': poly(p)})
            c = f.GetCourtyard(pcbnew.F_CrtYd)
            if c.OutlineCount(): bb = c.BBox(); out['bodies'].append([f.GetReference(), 0, *(round(ToMM(v) - OFF, 3) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom()))])
        json.dump(out, open(f'{sys.argv[2]}/pads.json', 'w')); bs = out['bodies']; n = 0
        for i, p in enumerate(bs):
            if p[2] < PL.X0 - 1.2 or p[3] < PL.Y0 - 1.2 or p[4] > PL.X1 + 1.2 or p[5] > PL.Y1 + 1.2: print('off the board:', p); n += 1
            for h in PL.HOLES:
                if p[2] - 3 < h[0] < p[4] + 3 and p[3] - 3 < h[1] < p[5] + 3: print('too near a screw:', p[0], h); n += 1
            for q in bs[i + 1:]:
                if min(p[4], q[4]) - max(p[2], q[2]) > .05 and min(p[5], q[5]) - max(p[3], q[3]) > .05: print('bodies overlap:', p[0], q[0]); n += 1
        print(len(out['pads']), 'pads;', n, 'placement problems')
    else:
        r = json.load(open(f'{HERE}/routes.json'))
        for i, (net, x, y) in enumerate(r['pins']):
            f = pcbnew.FOOTPRINT(b); f.SetReference(f'P{i+1}'); f.Reference().SetVisible(False); f.SetAttributes(pcbnew.FP_BOARD_ONLY); p = pad(f, 1, 0, 0, 2.2, 2.2, 1.0); b.Add(f); f.SetPosition(V(x, y)); p.SetNet(b.nets[net])
        ends = {}
        for net, x, y in r['pins']: ends.setdefault(net, []).append((x, y))
        for net, e in ends.items():                       # jumper wires: drawn on a drawing layer, not copper
            assert len(e) == 2, net
            q = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_SEGMENT); q.SetStart(V(*e[0])); q.SetEnd(V(*e[1])); q.SetLayer(pcbnew.Dwgs_User); q.SetWidth(FromMM(.6)); b.Add(q)
        for net, l, x1, y1, x2, y2, w in r['tracks']:
            if l: continue
            k = pcbnew.PCB_TRACK(b); k.SetStart(V(x1, y1)); k.SetEnd(V(x2, y2)); k.SetWidth(FromMM(w)); k.SetLayer(pcbnew.F_Cu if l else B); k.SetNet(b.nets[net]); b.Add(k)
        os.makedirs(HERE + '/../kicad', exist_ok=True); pcbnew.SaveBoard(HERE + '/../kicad/gateway.kicad_pcb', b); print('saved')
