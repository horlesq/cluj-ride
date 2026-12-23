# Which Mapillary photos show which walls: raw/mly/plan.json {wall: {b, r, i, v: [photo ids, best first], q}} and the list of photos to fetch, raw/mly/fetch.json
# Shared with the measuring step: walls, camera projection, line of sight.
import json, math, pathlib, sys
import numpy as np
from scipy.spatial import cKDTree
ROOT = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / 'tools')); D = ROOT / 'raw/mly'
from build import Terrain
from area import TILE, I0, I1, J0, J1
T = Terrain(np.load(ROOT / 'build/terrain.npy'), dict(x0=I0 * TILE, z0=J0 * TILE, step=5., nx=(I1 - I0) * TILE // 5 + 1, nz=(J1 - J0) * TILE // 5 + 1, min=0.))
B = json.loads((ROOT / 'raw/buildings.json').read_text()); W = []; SEG = []
for bi, b in enumerate(B):
    for ri, r in enumerate([b['o'], *b['h']]):
        o = np.array(r).reshape(-1, 2)
        for i, (a, e) in enumerate(zip(o, np.roll(o, -1, 0))):
            L = math.dist(a, e); SEG.append((*a, *e, bi))
            if L > 2.5 and ri == 0: W.append(dict(b=bi, r=ri, i=i, a=a, e=e, L=L, n=np.array([(e[1] - a[1]) / L, -(e[0] - a[0]) / L]), wh=b['wh'], yt=b['yt']))
SEG = np.array(SEG); SM = cKDTree((SEG[:, :2] + SEG[:, 2:4]) / 2); SL = np.hypot(*(SEG[:, 2:4] - SEG[:, :2]).T); LONG = np.flatnonzero(SL > 60)
CAM = {k: v for k, v in json.loads((D / 'cams.json').read_text()).items() if v['res'] < .75 and v['n'] >= 25 and v['part'] > .3 and v['q'] > .22}
for c in CAM.values(): c['c'] = np.array(c['c']); c['R'] = np.array(c['R']).reshape(3, 3); c['Y'] = T.at(*c['c']) + c['y']      # height of the lens above the sea


def project(c, X, Y, Z):
    """world -> picture, u and v from 0 to 1 (the picture as the camera stored it), and depth"""
    d = np.stack(np.broadcast_arrays(X - c['c'][0], Y - c['Y'], Z - c['c'][1]), -1) @ c['R'].T; k = c['cam']; x, y, z = d[..., 0], d[..., 1], d[..., 2]; m = max(k['width'], k['height'])
    if k['projection_type'] in ('spherical', 'equirectangular'): return np.arctan2(x, z) / (2 * math.pi) + .5, np.arctan2(y, np.hypot(x, z)) / math.pi + .5, np.hypot(x, z)
    z_ = np.where(z > .1, z, .1); x, y = x / z_, y / z_; r2 = x * x + y * y; f = k.get('focal', k.get('focal_x', .85))
    if k['projection_type'] == 'fisheye': r = np.sqrt(r2) + 1e-9; th = np.arctan(r); q = th * (1 + th ** 2 * (k.get('k1', 0) + th ** 2 * k.get('k2', 0))) / r
    else: r2 = np.minimum(r2, 2.5); q = 1 + r2 * (k.get('k1', 0) + r2 * k.get('k2', 0))
    return f * q * x * m / k['width'] + .5, f * q * y * m / k['height'] + .5, np.where(z > .1, z, -1)


def blocked(c, P, r=70):
    s = SEG[np.union1d(SM.query_ball_point(c, r + 30), LONG).astype(int)]; d1 = P - c; q = s[:, None, :2] - c; d2 = (s[:, 2:4] - s[:, :2])[:, None]; den = d1[None, :, 0] * d2[..., 1] - d1[None, :, 1] * d2[..., 0]; den = np.where(np.abs(den) < 1e-9, 1e-9, den); t = (q[..., 0] * d2[..., 1] - q[..., 1] * d2[..., 0]) / den; u = (q[..., 0] * d1[None, :, 1] - q[..., 1] * d1[None, :, 0]) / den; return ((t > .02) & (t < .97) & (u > 0) & (u < 1)).any(0)


def cols(w): n = max(4, min(40, int(w['L'] / 1.8))); return (np.linspace(.5 / n, 1 - .5 / n, n)[:, None])


if __name__ == '__main__':
    ids = list(CAM); XY = np.array([CAM[i]['c'] for i in ids]); K = cKDTree(XY); print('photos', len(ids), 'walls', len(W)); plan = {}; count = {}
    for k, w in enumerate(W):
        m = (w['a'] + w['e']) / 2; near = K.query_ball_point(m, 62 + w['L'] / 2)
        if not near: continue
        near = np.array(near); d = (XY[near] - w['a']) @ w['n']; near = near[(d > 3) & (d < 60)]
        if not len(near): continue
        t = cols(w); P = w['a'] + (w['e'] - w['a']) * t; out = []
        for j in near:
            c = CAM[ids[j]]; v = P - c['c']; D_ = np.hypot(*v.T); cos = ((c['c'] - w['a']) @ w['n']) / D_; ok = (cos > .2) & (D_ < 62)
            if not ok.any(): continue
            sph = c['cam']['projection_type'] in ('spherical', 'equirectangular'); u0, v0, z0 = project(c, P[:, 0], w['yt'] + 2.5, P[:, 1]); ok &= (z0 > 0) & (sph | ((u0 > .02) & (u0 < .98) & (v0 > 0) & (v0 < 1)))
            if ok.sum() < 1: continue
            u1, v1, z1 = project(c, P[:, 0], w['yt'] + w['wh'], P[:, 1]); top = sph | ((u1 > .01) & (u1 < .99) & (v1 > .01) & (v1 < .99))
            px = max(c['cam']['width'], c['cam']['height']) / D_ * (1 / (2 * math.pi) if sph else c['cam'].get('focal', c['cam'].get('focal_x', .85))); out.append((ids[j], ok, top, D_, cos, px))
        if not out: continue
        # only now the slow part, the line of sight, for the most promising ones
        sc = lambda o: (o[1] * (1 + o[2]) * np.clip(o[4], 0, 1) * np.clip(o[5] / 45, .1, 1) * np.exp(-(np.log(o[3] / max(8, w['wh'] * 1.1))) ** 2)).sum(); out.sort(key=lambda o: -sc(o)); good = []
        for o in out[:14]:
            ok = o[1] & ~blocked(CAM[o[0]]['c'], P)
            if ok.sum() >= max(1, .12 * len(P)): good.append((o[0], ok, o[2], o[3], o[4], o[5]))
            if len(good) >= 7: break
        if good:
            good.sort(key=lambda o: -sc(o)); plan[k] = dict(b=w['b'], i=w['i'], L=round(w['L'], 1), v=[o[0] for o in good], q=[round(float(sc(o) / len(P)), 3) for o in good])
            for o in good: count[o[0]] = count.get(o[0], 0) + 1
        if k % 40000 == 0: print(k, len(plan), flush=True)
    print('walls', len(plan), 'buildings', len({p['b'] for p in plan.values()}), 'photos used', len(count))
    # fewest photos that still give every wall its best four
    need = {}
    for p in plan.values():
        for i, q in list(zip(p['v'], p['q']))[:4]: need[i] = need.get(i, 0) + q
    (D / 'plan.json').write_text(json.dumps(plan)); (D / 'fetch.json').write_text(json.dumps(sorted(need, key=lambda i: -need[i]))); print('to fetch', len(need))
