# Turns the photo measurements into heights and colours for the map build: raw/mly/final.json {building id: {wall: metres, col: '#rrggbb'}}
# A height counts when two photos agree or the 3D points on the wall confirm it; on houses the photos see the ridge, so those are converted to storeys first.
# Usage: .venv/bin/python -W ignore tools/mly_apply.py     then tools/storeys.py (learns from them) and tools/tiles.py
import json, pathlib
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parent.parent; D = ROOT / 'raw/mly'; M = json.loads((D / 'measured.json').read_text()); Q = json.loads((D / 'wallpts.json').read_text()); B = {str(b['id']): b for b in json.loads((ROOT / 'raw/buildings.json').read_text())}; out = {}; why = {}


def paint(v, sure):
    """wall against the grey of the street -> paint colour; strong colours only when several photos agree"""
    v = np.array(v, float); m = v.mean(); c = v / m - 1; s = float(np.abs(c).max()); lim = .26 if sure else .08; c *= min(1, lim / max(s, 1e-6)) * (.85 if sure else .7); L = np.interp(m, [.6, .9, 1.15, 1.5, 2.1], [164, 178, 192, 206, 220]); w = L * (1 + c) * (1.03, 1., .955); return '#%02x%02x%02x' % tuple(int(x) for x in np.clip(w, 60, 238))


for k, m in M.items():
    b = B.get(k); r = {}
    if not b or b['k'] in ('church', 'stone') or b.get('hide'): continue
    if 'eave' in m and b['k'] != 'small':
        e, q = m['eave'], Q.get(k); two = m['n'] >= 2 and m['agree'] > .6 and m['w'] > .6; pts = q and q[1] > 60 and abs(q[0] - e) < max(1.5, .2 * e); lim = {'house': (3, 15), 'industrial': (3, 22)}.get(b['k'], (3.4, 45))
        if (two or pts) and lim[0] < e < lim[1]:
            if b['k'] == 'house': e = float(np.clip(round((e - 3.65) / 2.27), 1, 4)) * 3 + .6
            r['wall'] = round(e, 1); why[b['k']] = why.get(b['k'], 0) + 1
    if 'col' in m: r['col'] = paint(m['col'], m['nc'] >= 3 and m['sd'] < .045)
    if r: out[k] = r
(D / 'final.json').write_text(json.dumps(out)); d = [(o['wall'], B[k]['wh']) for k, o in out.items() if 'wall' in o]; a = np.array(d); print('heights', len(d), why, '| colours', sum('col' in o for o in out.values()), '| the game was off by', np.abs(a[:, 0] - a[:, 1]).mean().round(1), 'm on average on these')
