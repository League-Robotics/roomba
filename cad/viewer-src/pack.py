"""Pack the viewer STLs into the HTML template (from usb-power-switch, design/viewer).

Usage: python pack.py <stl dir> <variant> <template.html> <out.html>

Each STL is deduplicated, quantized to a 0.006 mm grid (+-196 mm in int16), and
embedded as base64. Orbit target, grid and section ranges come from the bounds.
"""
import base64, json, os, struct, sys
import numpy as np

stl_dir, variant, template, out_html = sys.argv[1:5]
Q = 0.006
meshes, lo_all, hi_all = {}, {}, {}
for f in sorted(os.listdir(stl_dir)):
    if not f.endswith('.stl'):
        continue
    b = open(os.path.join(stl_dir, f), 'rb').read()
    n = struct.unpack('<I', b[80:84])[0]
    rec = np.dtype([('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')])
    v = np.frombuffer(b[84:84 + n * 50], dtype=rec)['v'].reshape(-1, 3).astype(np.float64)
    q = np.round(v / Q).astype(np.int32)
    if np.abs(q).max() >= 32767:
        sys.exit(f'{f}: coordinates too large for int16 at {Q} mm')
    uniq, inv = np.unique(q, axis=0, return_inverse=True)
    tri = inv.reshape(-1, 3)
    tri = tri[(tri[:, 0] != tri[:, 1]) & (tri[:, 1] != tri[:, 2]) & (tri[:, 0] != tri[:, 2])]
    idx = tri.reshape(-1).astype(np.uint16 if len(uniq) < 65536 else np.uint32)
    name = f[:-4]
    meshes[name] = {'p': base64.b64encode(uniq.astype('<i2').tobytes()).decode(),
                    'i': base64.b64encode(idx.tobytes()).decode(),
                    'w': 2 if idx.dtype == np.uint16 else 4}
    lo_all[name], hi_all[name] = v.min(0), v.max(0)

main, title, sub = {
    'bin_bottom': ('shell', 'Create 2 bin bottom, Pi version',
                   'Our printable bin bottom, with a Raspberry Pi 3 B on its standoffs. Not printed yet.'),
    'bin_lego': ('shell', 'Create 2 bin bottom, Lego version',
                 'Four posts through the corner holes of a 19 x 11 hole Lego plate (8 mm grid, no studs), 11 mm proud to melt into rivets.'),
    'plate_frame': ('frame_middle', 'Plate frame: LEGO panels on the faceplate',
                    'Three printed parts pinned together: 20 mm islands with LEGO pin holes, joined by 4 mm rails, screwed up from under the faceplate. A clear channel takes the serial cable to the grommet. 2L pins in the islands hold 11 x 19 panels: three side by side, one in the middle, or one turned sideways. Third draft, not printed.'),
    'bin_bay': ('free_space', 'The free space ahead of the bin',
                'Scan of the Create 2 underside (2026-12-16) with our bin bottom in place. Green is free: it runs straight into the bin bay, so a longer bin can slide in from the rear. Size shown is the green block.'),
    'bin_long': ('long_shell', 'Long bin bottom, for two Lego plates',
                 'The tray runs on 50 mm into the empty cleaning-head space. Two 11 x 19 Lego plates side by side, flat on the floor, on twelve posts. The back wall is steeper than iRobot\'s below the lip, so the plates\' rear corners fit. End wall open at the vacuum wires, with two pockets that hook over the robot\'s tabs. Second draft, not printed.'),
    'bin_addon': ('addon', 'Add-on tray for the printed bins',
                  'A small tray for the empty cleaning-head space. It hooks onto the front wall of a bin bottom you already have, and over the robot\'s two tabs at the other end. First draft, not printed. Size shown is the add-on alone.'),
    'hub_frame': ('hub_frame', 'Hub frame: the Waveshare USB hub on LEGO',
                  'Three 9-hole beams, 11 rows deep, joined by three 4 mm connections underneath. Six oval tabs on the outer beams go up through the hub\'s slots, to be melted down. 13 pin holes. First draft, not printed. Size shown is the frame with its tabs.'),
    'pi_hat': ('spacer', 'Pi hat: the milled stack and what holds it up',
               'Two single-sided boards, copper down, joined by header pins. Four printed legs stand on the Pi: a cup in each foot drops over the Pi\'s own screw head. Nothing fixes it to the Pi; it lifts straight off. First draft, nothing made yet. Size shown is the spacer.'),
    'hub_side_frame': ('hub_side_frame', 'Hub side frame: the Waveshare USB hub standing on a LEGO plate',
                       'A LEGO plate, 9 x 5 holes, with three oval tabs on one 7.6 mm edge. The hub stands on end on the plate; the ear of its sheet hangs down that edge with its three slots over the tabs, which are melted down. Its ports face left and right. 38 pin holes. Third draft, not printed. Size shown is the plate with its tabs.'),
    'bin_fit_test': ('fit_test', 'Create 2 bin fit test',
                     'The top 9.5 mm of the bin bottom: print this first, and screw it to the real top half.'),
}[variant]
lo, hi = lo_all[main], hi_all[main]
view = {'variant': variant, 'title': title, 'sub': sub,
        'dims': ' × '.join(f'{d:.1f}' for d in hi - lo) + ' mm (W × D × H)',
        'target': [round(float(c), 1) for c in (lo + hi) / 2],
        'floor': round(float(min(a[2] for a in lo_all.values())) - 0.3, 2),
        'range': {a: [float(np.floor(min(l[k] for l in lo_all.values()) - 1)),
                      float(np.ceil(max(h[k] for h in hi_all.values()) + 1))] for k, a in enumerate('xyz')}}
data = 'const MESH_Q=%g;const VIEW=%s;const MESHES=%s;' % (
    Q, json.dumps(view, ensure_ascii=False), json.dumps(meshes, separators=(',', ':')))
page = open(template).read().replace('/*TITLE*/', title).replace('/*DATA*/', data)
open(out_html, 'w').write(page)
print(f'{out_html}: {len(meshes)} parts, {os.path.getsize(out_html) // 1024} KB, {view["dims"]}')
