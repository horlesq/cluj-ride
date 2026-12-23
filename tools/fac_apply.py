# Measured wall layouts -> raw/mly/layout.json, read by tools/tiles.py: {building id: {lv, fh, g0, w: [[ring, edge, [x, width, type, ...] in cm, [ground floor the same way]]], st: [bay cm, share of balcony columns %, '#balcony colour']}}
# Blocks nobody photographed take the rhythm (st) of the nearest measured block with a similar number of storeys.   Usage: .venv/bin/python -W ignore tools/fac_apply.py
import collections
from mly_views import *
Z = json.loads((D / 'layout_walls.json').read_text()); by = collections.defaultdict(list); out = {}; med = lambda v: float(np.median(v)); used = 0
for k, z in Z.items():
    w = W[int(k)]; b = B[w['b']]
    if z['sc'] < .135 or abs(z['n'] - b['lv']) > (1 if z['sc'] < .3 else 2) or (z['used'] < 2 and z['sc'] < .2) or z['v'] < .22: continue
    by[w['b']].append((k, z, w))
hexc = lambda v: '#%02x%02x%02x' % tuple(int(np.clip(round(x), 0, 255)) for x in v); rgb = lambda h: np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)
for bi, L in by.items():
    b = B[bi]; best = max(L, key=lambda q: q[1]['sc'] * q[1]['v'] * min(1, q[1]['used'] / 2 + .3)); p, o = best[1]['p'], best[1]['o']; q = {}; walls = []; sps, wid, nb, nc = [], [], 0, 0
    for k, z, w in L:
        if abs(z['p'] - p) > .25: continue
        C = [c for c in z['c'] if .35 < c[1] and .15 < c[0] < w['L'] - .15]; x = sorted(c[0] for c in C)
        if not C: continue
        d = np.diff(x); d = d[(d > 1.4) & (d < 5.5)]; sp = med(d) if len(d) else 3.3; sps.append(sp); wid += [c[1] for c in C if c[2] == 0]; nb += sum(c[2] > 0 for c in C); nc += len(C); un = np.array(z['seen']) == 0; Lw = w['L']
        # where trees or the edge of the photo hid the wall, the rhythm goes on
        i = 0
        while i < 40:
            if un[i]:
                j = i
                while j < 40 and un[j]: j += 1
                a, e = i * Lw / 40, j * Lw / 40; near = min(x, key=lambda v: min(abs(v - a), abs(v - e))); s = near
                cand = [near + sp * m for m in range(-60, 61)]; C += [[v, med([c[1] for c in C]) if len(C) > 2 else 1.4, 0] for v in cand if a - .2 < v < e + .2 and .7 < v < Lw - .7 and all(abs(v - c[0]) > sp * .55 for c in C)]; i = j
            else: i += 1
        C.sort(); edge = [0] + [q[0] for q in C] + [Lw]      # a long blank stretch in a long wall means something hid it
        if Lw > 17:
            for a_, e_ in zip(edge, edge[1:]):
                if e_ - a_ > max(6.5, 2.4 * sp): m_ = max(1, int(round((e_ - a_) / sp)) - 1); C += [[a_ + (e_ - a_) * (t_ + 1) / (m_ + 1), med([c[1] for c in C if c[2] == 0] or [1.4]), 0] for t_ in range(m_)]
        lo_ = .95 if b['k'] == 'block' else .8; C = [[c[0], max(lo_, c[1]), c[2]] for c in C]
        C.sort(); G = [g for g in z['g'] if .3 < g[0] < Lw - .3] if z['gv'] > .5 else []
        walls.append([w['r'], w['i'], [int(round(v * (100 if n < 2 else 1))) for c in C for n, v in enumerate(c)], [int(round(v * (100 if n < 2 else 1))) for c in sorted(G) for n, v in enumerate(c)]])
    if not walls: continue
    col = [c for _, z, _ in L for c in z['col']]; bal = None
    if col: r = np.median(col, 0); bal = hexc(np.clip(rgb(b['c']) * np.clip(r, .25, 1.5), 28, 245))
    bd = [q for _, z, _ in L for q in z.get('bands', []) if q[3] < .3]; band = None
    if bd:
        g_ = [q for q in bd if q[4] >= 3 and q[3] < .22] or bd; top = max(g_, key=lambda q: np.abs(np.array(q[:3]) - 1).max() * min(1, q[4] / 4)); r = np.array(top[:3])      # the clearest view, not an average of bands and shadows
        d0 = r - 1; same = [q for q in bd if float(np.dot(np.array(q[:3]) - 1, d0)) > .55 * np.linalg.norm(np.array(q[:3]) - 1) * np.linalg.norm(d0) and np.abs(np.array(q[:3]) - 1).max() > .1]
        if np.abs(d0).max() > .2 and (len(same) >= max(2, .5 * len(bd)) or len(bd) == 1 and top[3] < .1 and top[4] >= 4) and not (r[2] >= r[0] + .06): band = hexc(np.clip(rgb(b['c']) * np.clip(r, .3, 1.6), 24, 248)); nband = globals().get('nband', 0) + 1; globals()['nband'] = nband
    g0 = o + p - .55 * p; lv = 1 + int((b['wh'] - g0) / p + .25); out[b['id']] = dict(lv=lv, fh=round(p, 2), g0=round(g0, 2), w=walls, st=[int(100 * np.clip(med(sps), 2.5, 4.4)), int(100 * nb / max(1, nc)), bal or '', int(100 * med(wid)) if wid else 150]); out[b['id']].update(bd=band) if band else None; used += len(walls)
print('walls used', used, 'buildings', len(out), 'with bands', globals().get('nband', 0))
C_ = {b['id']: np.array(b['o']).reshape(-1, 2).mean(0) for b in B}; src = [(i, C_[i], next(b for b in B if b['id'] == i)) for i in out if next(b for b in B if b['id'] == i)['k'] == 'block'] if False else []
idx = {b['id']: b for b in B}; src = [i for i in out if idx[i]['k'] == 'block']; K = cKDTree([C_[i] for i in src]); lent = 0
for b in B:
    if b['k'] != 'block' or b['id'] in out: continue
    d, j = K.query(C_[b['id']], k=6, distance_upper_bound=420); c = [(d_ * (1 + .5 * abs(idx[src[j_]]['lv'] - b['lv'])), src[j_]) for d_, j_ in zip(d, j) if np.isfinite(d_) and abs(idx[src[j_]]['lv'] - b['lv']) <= 3]
    if c: s = out[min(c)[1]]['st']; out[b['id']] = dict(st=s); lent += 1
(D / 'layout.json').write_text(json.dumps({str(k): v for k, v in out.items()})); print('blocks with a borrowed rhythm', lent, 'of', sum(b['k'] == 'block' for b in B))
