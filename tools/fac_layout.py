# From labelled wall pictures to a layout per wall: storeys, columns of windows and balconies with their real places and widths, ground floor, balcony and accent colours
# -> raw/mly/layout.json {building id: {lv, fh, w: {"ring,edge": {c: [[centre m, width m, type]...], g: [[centre, width, type]...], v: seen share}}, bay, mix, bal: '#rrggbb'}}      types: 0 window, 1 balcony, 2 closed balcony, 3 door, 4 shop
# Usage: .venv/bin/python -W ignore tools/fac_layout.py [wall numbers to draw]
import sys, cv2, collections
from concurrent.futures import ProcessPoolExecutor
from mly_views import *
R = 10; UNDER, OVER, PPM = 1.0, 3.0, 32; X0 = json.loads((D / 'rect.json').read_text()); OSM = {}
S = json.loads((ROOT / 'raw/storeys.json').read_text())


def load(r, w):
    f = str(D / 'rect' / f"{r['k']}_{r['i']}"); g = cv2.imread(f + '_f.png', 0); lb = cv2.imread(f + '.png', 0)
    if g is None or lb is None: return None
    nx, ny = max(8, int(w['L'] * R)), int((w['wh'] + UNDER + OVER) * R); cl = lambda c: cv2.resize(np.isin(g, c).astype(np.float32), (nx, ny), interpolation=cv2.INTER_AREA); ok = cv2.resize(np.isin(lb, (2, 3)).astype(np.float32), (nx, ny), interpolation=cv2.INTER_AREA)
    return dict(win=cl((3, 8)), bal=cl((7,)), shop=cl((12,)), door=cl((4,)), ok=ok, q=r['good'] * min(1, r['dens'] / 40) * r['cos'], r=r)


def shift(a, dx, dy): return cv2.warpAffine(a, np.float32([[1, 0, dx], [0, 1, dy]]), (a.shape[1], a.shape[0]))


def fuse(V):
    V.sort(key=lambda v: -v['q'] * v['ok'].mean() ** .7); A = {k: V[0][k] * V[0]['ok'] * V[0]['q'] for k in ('win', 'bal', 'shop', 'door')}; W_ = V[0]['ok'] * V[0]['q']; used = 1
    for v in V[1:6]:
        ref = (A['win'] + A['bal']) / np.maximum(W_, .05); m = W_ > .1; best = None; t = v['win'] + v['bal']
        for dy in range(-8, 9, 2):
            for dx in range(-14, 15, 2):
                o = shift(v['ok'], dx, dy); mm = m & (o > .5)
                if mm.mean() < .12: continue
                a, b = ref[mm], shift(t, dx, dy)[mm]; a = a - a.mean(); b = b - b.mean(); c = float((a * b).sum() / np.sqrt((a * a).sum() * (b * b).sum() + 1e-6)) - .004 * (abs(dx) + abs(dy)) / 4
                if best is None or c > best[0]: best = (c, dx, dy)
        if best is None: sc, dx, dy = .2, 0, 0
        else: sc, dx, dy = best
        if sc < .22 and best is not None: continue      # shows something else
        o = shift(v['ok'], dx, dy) * v['q'] * max(.3, sc); W_ = W_ + o; used += 1
        for k in A: A[k] = A[k] + shift(v[k], dx, dy) * o
    return {k: A[k] / np.maximum(W_, 1e-3) for k in A}, W_, used


def rows(P, ok, wh, lv0, kind):
    """storey height and the height of the first row of windows above the ground"""
    ny = P.shape[0]; w = (ok > .08); pr = np.where(w.sum(1) > .1 * P.shape[1], (P * w).sum(1) / np.maximum(w.sum(1), 1), np.nan); y = OVER + wh - (np.arange(ny) + .5) / R; best = None; lo, hi = (2.6, 3.1) if kind == 'block' else (2.6, 4.6) if kind in ('core', 'public') else (2.6, 3.8)
    f = lambda yy: np.interp(yy, y[::-1], pr[::-1], left=np.nan, right=np.nan)
    if np.isfinite(pr).mean() < .25: return None
    pr = np.where(np.isfinite(pr), pr, np.nan)
    for p in np.arange(lo, hi + .01, .05):
        for o in np.arange(.9 + p * .1, .9 + p * 1.15, .1):
            c = np.arange(o + p, wh - .6, p); g = c - p / 2
            if len(c) < 2: continue
            a = np.nanmean([f(c + d) for d in (-.35, 0, .35)]); b = np.nanmean([f(g + d) for d in (-.2, 0, .2)])
            if not np.isfinite(a + b): continue
            sc = a - b
            if best is None or sc > best[0]: best = (float(sc), float(p), float(o), len(c) + 1)
    return best


def runs(p, th, lo):
    out = []; on = p > th; i = 0
    while i < len(p):
        if on[i]:
            j = i
            while j < len(p) and on[j]: j += 1
            if j - i >= lo: out.append((i, j, float(p[i:j].mean())))
            i = j
        else: i += 1
    return out


def wall(a):
    k, V = a; w = W[k]; b = B[w['b']]; V = [v for v in (load(r, w) for r in V) if v is not None]
    if not V: return None
    P, W_, used = fuse(V); ok = W_ > .1; body = slice(int(OVER * R), int((OVER + w['wh']) * R)); wb = np.maximum(P['win'], P['bal']); r = rows(np.where(ok, wb, np.nan_to_num(wb)), W_, w['wh'], b['lv'], b['k'])
    if r is None or r[0] < .1: return None
    sc, p, o, n = r; ny, nx = wb.shape; yi = lambda y: int(np.clip((OVER + w['wh'] - y) * R, 0, ny - 1)); up = [o + p * i for i in range(1, int((w['wh'] - o) / p + .8)) if o + p * i < w['wh'] - .3]
    if not up: return None
    num = np.zeros((3, nx)); den = np.zeros(nx)
    for c in up:
        s1 = slice(yi(c + .55), yi(c - .55) + 1); s2 = slice(yi(c - .45), yi(c - 1.25) + 1); m = (W_[s1] > .1).mean(0) * np.minimum(1, W_[s1].mean(0) * 3); num[0] += P['win'][s1].mean(0) * m; num[1] += P['bal'][s2].mean(0) * m; num[2] += P['bal'][s1].mean(0) * m; den += m
    seen = den > .35; q = num / np.maximum(den, .2); q[:, ~seen] = 0
    if seen.mean() < .2 or seen.sum() < 45: return None
    k3 = np.ones(3) / 3; win, bal, balu = (np.convolve(v, k3, 'same') for v in q); C = []
    B_ = runs(bal, .26, 9); taken = np.zeros(nx, bool)
    for i, j, m in B_: C.append([(i + j) / 2 / R, (j - i) / R, 1 if win[i:j].mean() < .62 else 2]); taken[max(0, i - 2):j + 2] = True
    ww = np.where(taken, 0, win); th = max(.22, min(.42, .5 * np.percentile(ww[seen], 92)))
    for i, j, m in runs(ww, th, 5):
        L = (j - i) / R
        if L > 3.6:      # a band of windows: cut at the weak spots, or evenly
            cut = max(2, round(L / 2.6)); [C.append([(i + (j - i) * (z + .5) / cut) / R, L / cut * .94, 0]) for z in range(cut)]
        else: C.append([(i + j) / 2 / R, L, 0])
    C.sort()
    if not C: return None
    gs = slice(yi(2.7), yi(.4) + 1); gm = (W_[gs] > .1).mean(0) > .4; G = {t: np.where(gm, np.convolve(P[t][gs].mean(0), k3, 'same'), 0) for t in ('win', 'shop', 'door')}; g = []; shopshare = float((G['shop'][gm] + .6 * G['win'][gm] > .45).mean()) if gm.any() else 0
    if gm.mean() > .3:
        for i, j, m in runs(np.maximum(G['shop'], G['win'] * .8), .34, 8): g.append([(i + j) / 2 / R, (j - i) / R, 4 if G['shop'][i:j].mean() > .25 or (j - i) / R > 2.6 else 0])
        for i, j, m in runs(G['door'], .25, 6): g.append([(i + j) / 2 / R, (j - i) / R, 3])
    cols = []
    for v in V[:4]:
        im = cv2.imread(str(D / 'rect' / f"{k}_{v['r']['i']}.jpg")); im = cv2.resize(im, (nx, ny), interpolation=cv2.INTER_AREA).reshape(-1, 3)[:, ::-1].astype(float); bm = (v['bal'].ravel() > .8) & (v['ok'].ravel() > .8); fm = (v['ok'].ravel() > .95) & (v['win'].ravel() < .05) & (v['bal'].ravel() < .05) & (v['shop'].ravel() < .05); fm.reshape(ny, nx)[:int(OVER * R) + 6] = 0; fm.reshape(ny, nx)[yi(3):] = 0
        if bm.sum() > 60 and fm.sum() > 200: cols.append((np.median(im[bm], 0) / np.maximum(np.median(im[fm], 0), 25)).tolist())
    # coloured bands at the floor lines, against the wall beside the windows
    bands = []
    for v in V[:5]:
        im = cv2.imread(str(D / 'rect' / f"{k}_{v['r']['i']}.jpg")); im = cv2.resize(im, (nx, ny), interpolation=cv2.INTER_AREA)[:, :, ::-1].astype(float); ok_ = (v['ok'] > .95) & (v['win'] < .05) & (v['bal'] < .05) & (v['shop'] < .05) & (v['door'] < .05); rr = []
        for c in up:
            b0 = c - .55 * p; z1, z2 = slice(yi(b0 + .12), yi(b0 - .22) + 1), slice(yi(c + .45), yi(c - .45) + 1); m1, m2 = ok_[z1], ok_[z2]
            if m1.sum() < .25 * m1.size or m2.sum() < .15 * m2.size or m1.sum() < 30: continue
            rr.append(np.median(im[z1][m1], 0) / np.maximum(np.median(im[z2][m2], 0), 25))
        if len(rr) >= 2: q_ = np.median(rr, 0); bands.append([*q_.round(3).tolist(), float(np.std(rr, 0).max().round(3)), len(rr)])
    return k, dict(sc=round(sc, 3), p=round(p, 2), o=round(o, 2), n=n, used=used, v=round(float(seen.mean()), 2), c=[[round(a, 2), round(b_, 2), t] for a, b_, t in C], g=[[round(a, 2), round(b_, 2), t] for a, b_, t in g], gv=round(float(gm.mean()), 2), shop=round(shopshare, 2), col=cols, bands=bands, seen=[int(seen[int(z * nx / 40)]) for z in range(40)])


if __name__ == '__main__':
    by = collections.defaultdict(list)
    for r in X0: by[r['k']].append(r)
    print('walls', len(by), flush=True); Rz = {}
    with ProcessPoolExecutor(5) as ex:
        for v in ex.map(wall, by.items(), chunksize=6):
            if v: Rz[v[0]] = v[1]
    (D / 'layout_walls.json').write_text(json.dumps(Rz)); print('walls with a layout', len(Rz), 'buildings', len({W[k]['b'] for k in Rz})); print('contrast', np.percentile([v['sc'] for v in Rz.values()], [10, 25, 50, 75, 90]).round(2)); d = [v['n'] - B[W[k]['b']]['lv'] for k, v in Rz.items()]; print('rows against storeys', collections.Counter(d).most_common(9)); print('spacing', np.percentile([v['p'] for v in Rz.values()], [10, 50, 90])); print(collections.Counter(c[2] for v in Rz.values() for c in v['c']))
