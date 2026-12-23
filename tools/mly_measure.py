# Measures buildings in the labelled Mapillary photos: eave height (where wall meets sky), wall colour, and checks that each photo really looks at the building the map says.
# Writes raw/mly/measured.json {building id: {eave, n, spread, w, col, nc}} and prints how it compares with storeys recorded in OpenStreetMap.
# Usage: .venv/bin/python -W ignore tools/mly_measure.py
import collections, sys
from concurrent.futures import ProcessPoolExecutor
from mly_views import *
from PIL import Image
SKY, WALL, VEG = 10, (2, 3), 8; PLAN = json.loads((D / 'plan.json').read_text())


def photo(a):
    i, walls = a; c = CAM[i]; f = D / 'seg' / f'{i}.png'; out = []
    lab = np.asarray(Image.open(f)); H, W_ = lab.shape
    try: im = np.asarray(Image.open(D / 'img' / f'{i}.jpg').convert('RGB').resize((W_, H), Image.BILINEAR)).astype(np.float32)
    except Exception: return []
    sky = im[lab == SKY]; road = im[int(H * .55):][(lab[int(H * .55):] <= 1)]; ref = np.median(road, 0) if len(road) > 1500 else None      # asphalt and pavement are grey: they show the tint of the light and of the windscreen
    for k in walls:
        w = W[k]; n = int(clip(w['L'] / .6, 5, 90)); t = (np.arange(n) + .5)[:, None] / n; P = w['a'] + (w['e'] - w['a']) * t; v = P - c['c']; Ds = np.hypot(*v.T); cos = ((c['c'] - w['a']) @ w['n']) / Ds; vis = ~blocked(c['c'], P) & (cos > .17) & (Ds < 65)
        if vis.sum() < 3: continue
        y = np.arange(1.2, 46, .2); X = np.broadcast_to(P[:, None, 0], (n, len(y))); Z = np.broadcast_to(P[:, None, 1], (n, len(y))); u, vv, z = project(c, X, w['yt'] + y[None], Z); ok = (z > 0) & (u > .004) & (u < .996) & (vv > .004) & (vv < .996); L = np.where(ok, lab[np.clip((vv * H).astype(int), 0, H - 1), np.clip((u * W_).astype(int), 0, W_ - 1)], 254); wall = (L == 2) | (L == 3); hs = []; cols = []; seen = 0
        for j in np.flatnonzero(vis):
            l = L[j]; b = wall[j]
            if b[:40].mean() < .35: continue      # trees or cars in front, or the photo looks elsewhere
            seen += 1; s = np.flatnonzero(l == SKY)
            if len(s):
                q = s[0]      # the first sky going up the wall
                if q > 8 and b[max(0, q - 12):q].mean() > .8 and (l[q:q + 10] == SKY).mean() > .85: steep = y[q] / Ds[j]; hs.append((y[q], min(1, max(.04, (steep - .3) / .5)) * min(1, 30 / Ds[j])))
            m = b & (y > 2.6) & (y < 14) & ok[j]
            if m.sum() > 8: cols.append(np.median(im[np.clip((vv[j][m] * H).astype(int), 0, H - 1), np.clip((u[j][m] * W_).astype(int), 0, W_ - 1)], 0))
        if not seen: continue
        r = dict(k=k, i=i, seen=seen / vis.sum(), D=float(np.median(Ds[vis])), res=c['res'])
        if len(hs) >= 4: a_ = np.array(sorted(hs)); cw = np.cumsum(a_[:, 1]) / a_[:, 1].sum(); r.update(h=float(a_[np.searchsorted(cw, .5), 0]), s=float(a_[min(len(a_) - 1, np.searchsorted(cw, .84)), 0] - a_[np.searchsorted(cw, .16), 0]), w=float(a_[:, 1].sum()), nh=len(hs), part=len(hs) / vis.sum())
        if len(cols) >= 4 and seen / vis.sum() > .5 and ref is not None and ref.min() > 28:
            m_ = np.median(cols, 0); rel = float(m_.mean() / ref.mean())
            if m_.mean() > 48 and rel > .55: r['col'] = [float(x) for x in m_ / ref]; r['q'] = min(1.5, rel) * min(1, len(cols) / 10)
        out.append(r)
    return out


clip = lambda v, a, b: max(a, min(b, v))
if __name__ == '__main__':
    SH = json.loads((D / 'shots.json').read_text()); by = collections.defaultdict(list)
    for k, p in PLAN.items():
        for i in p['v']:
            if (D / 'seg' / f'{i}.png').exists(): by[i].append(int(k))
    print('photos', len(by), flush=True); R = []
    with ProcessPoolExecutor(3) as ex:
        for n, r in enumerate(ex.map(photo, by.items(), chunksize=16)): R += r
    (D / 'raw_measures.json').write_text(json.dumps(R)); print('wall views', len(R), 'with an eave', sum('h' in r for r in R)); B_ = collections.defaultdict(list)
    for r in R: B_[W[r['k']]['b']].append(r)
    osm = {}
    for e in json.loads((ROOT / 'raw/osm.json').read_text())['elements']:
        t = e.get('tags', {})
        if 'building' in t and (t.get('building:levels') or t.get('height')): osm[e['id']] = (t.get('building:levels'), t.get('height'))
    out = {}
    for bi, rs in B_.items():
        hv = [(r['h'], r['w'] / (1 + r['s'])) for r in rs if 'h' in r and r['s'] < 4 and r['part'] > .2]; m = {}
        if hv:
            a = np.array(sorted(hv)); cw = np.cumsum(a[:, 1]) / a[:, 1].sum(); e = float(a[np.searchsorted(cw, .5), 0]); near = (np.abs(a[:, 0] - e) < max(1.2, .12 * e)); m.update(eave=round(e, 1), n=len({r['i'] for r in rs if 'h' in r}), agree=round(float((a[:, 1] * near).sum() / a[:, 1].sum()), 2), w=round(float(a[:, 1].sum()), 1))
        cs = sorted([(SH[r['i']]['captured_at'] / 3.156e10 + 1970, r['col']) for r in rs if 'col' in r], key=lambda q: -q[0])
        if cs: new = np.array([c for y, c in cs if y > cs[0][0] - 2.5]); ch = new / new.mean(1, keepdims=True); m.update(col=[round(float(x), 3) for x in np.median(new, 0)], nc=len(new), sd=round(float(np.abs(ch - np.median(ch, 0)).mean()), 3), year=int(cs[0][0]))      # the newest pictures: many blocks were insulated and repainted
        if m: out[str(B[bi]['id'])] = m
    (D / 'measured.json').write_text(json.dumps(out)); print('buildings', len(out), 'with eave', sum('eave' in m for m in out.values()), 'with colour', sum('col' in m for m in out.values()))
    for name, f in (('all', lambda m: 1), ('2+ photos, agreeing', lambda m: m['n'] >= 2 and m['agree'] > .6), ('3+ photos, agreeing', lambda m: m['n'] >= 3 and m['agree'] > .7 and m['w'] > 3)):
        x = []
        for b, m in out.items():
            if 'eave' in m and int(b) in osm and f(m):
                try: lv = float(osm[int(b)][0]); x.append((m['eave'], lv, b))
                except (TypeError, ValueError): pass
        if len(x) < 8: print(name, 'too few', len(x)); continue
        a = np.array([[p, q] for p, q, _ in x]); fh = np.median(a[:, 0] / a[:, 1]); est = np.round((a[:, 0] - .6) / 2.95); print(f'{name}: {len(x)} buildings with recorded storeys, metres per storey {fh:.2f}, mean error {np.abs(est - a[:, 1]).mean():.2f} storeys, median {np.median(np.abs(est - a[:, 1])):.1f}, within one {(np.abs(est - a[:, 1]) < 1.5).mean():.0%}')
        big = a[:, 1] >= 5; print('   5+ storeys:', big.sum(), 'mean error', np.abs(est - a[:, 1])[big].mean().round(2) if big.any() else '-')
