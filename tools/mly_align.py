# Puts Mapillary's 3D street reconstructions exactly on the map: their points on walls are matched to the building outlines.
# Each reconstruction is cut in pieces of ~30 m that may move, turn and scale a little, but only together with their neighbours.
# Writes raw/mly/cams.json {photo id: {c: [x, z], y: camera height above the street, R: 9 numbers (world x east, y up, z south -> camera), cam: lens, res, n, k: reconstruction}}
# and raw/mly/points/<id>.npz (aligned points: x, height above the street, z, colour)
# Usage: .venv/bin/python tools/mly_align.py
import collections, json, math, pathlib, sys, zlib
from concurrent.futures import ProcessPoolExecutor
import numpy as np, cv2, shapely
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
ROOT = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / 'tools')); D = ROOT / 'raw/mly'
from area import ORIGIN, _kx, _kz, BBOX
from build import Terrain
from area import TILE, I0, I1, J0, J1
T = Terrain(np.load(ROOT / 'build/terrain.npy'), dict(x0=I0 * TILE, z0=J0 * TILE, step=5., nx=(I1 - I0) * TILE // 5 + 1, nz=(J1 - J0) * TILE // 5 + 1, min=0.))
E = []; H_ = []
for b in json.loads((ROOT / 'raw/buildings.json').read_text()):
    H_.append(shapely.Polygon(np.array(b['o']).reshape(-1, 2)).buffer(0))
    for r in [b['o'], *b['h']]:
        o = np.array(r).reshape(-1, 2); q = np.roll(o, -1, 0)
        for a, e in zip(o, q):
            L = math.dist(a, e)
            if L > 1: t = (np.arange(0, L, .5) + min(L, .5) / 2)[:, None] / L; E.append(np.c_[a + (e - a) * t, np.broadcast_to([(e[1] - a[1]) / L, -(e[0] - a[0]) / L], (len(t), 2))])
E = np.vstack(E); EN = [np.flatnonzero((np.round(np.arctan2(E[:, 3], E[:, 2]) / (math.pi / 4)).astype(int) % 8) == k) for k in range(8)]; TREE = cKDTree(E[:, :2]); HOUSES = shapely.STRtree(H_); DEEP = shapely.STRtree([h.buffer(-1.5) for h in H_])
FLIP = np.array([[1., 0, 0], [0, 0, 1], [0, -1, 0]])       # east, north, up -> x, y (up), z (south)


def street(cx, h, pts):
    """how high the camera was above the road: the densest level below it among points close to the track"""
    d, i = cKDTree(cx).query(pts[:, [0, 2]]); below = h[i] - pts[:, 1]; m = (d < 7) & (below > .7) & (below < 4.2)
    if m.sum() < 25: return None
    c, e = np.histogram(below[m], 70, (.7, 4.2)); c = np.convolve(c, [1, 2, 3, 2, 1], 'same'); return float(e[c.argmax()] + .025)


def one(a):
    key, sh = a; r = json.loads(zlib.decompress((D / 'sfm' / f'{key}.json.z').read_bytes())); r = r[0] if isinstance(r, list) else r; ref = r['reference_lla']; ox, oz = (ref['longitude'] - ORIGIN[1]) * _kx, -(ref['latitude'] - ORIGIN[0]) * _kz
    P = np.array([p['coordinates'] for p in r['points'].values()]); col = np.array([p['color'] for p in r['points'].values()], float)
    if len(P) < 200: return {}, 'few points'
    P = P @ FLIP.T + [ox, 0, oz]; ids, C, R, cam = [], [], [], []
    for s in sorted(r['shots'].values(), key=lambda s: s['capture_time']):
        i = sh.get(f"{s['skey']} {round(s['capture_time'] * 1000)}")
        if i is None: continue
        q = cv2.Rodrigues(np.array(s['rotation'], float))[0]; ids.append(i); C.append(FLIP @ (-q.T @ np.array(s['translation'])) + [ox, 0, oz]); R.append(q @ FLIP.T); cam.append({**r['cameras'][s['camera']], 'ori': s.get('orientation', 1)})
    if len(ids) < 4: return {}, 'few shots'
    C, R = np.array(C), np.array(R); h = street(C[:, [0, 2]], C[:, 1], P); hc = h if h else 1.6
    # pieces of ~30 m along the way
    st = np.r_[0, np.cumsum(np.hypot(*np.diff(C[:, [0, 2]], axis=0).T))]; pc = (st // 30).astype(int); _, pc = np.unique(pc, return_inverse=True); n = pc.max() + 1; mid = np.array([C[pc == k][:, [0, 2]].mean(0) for k in range(n)]); where = np.array([st[pc == k].mean() for k in range(n)])
    d, i = cKDTree(C[:, [0, 2]]).query(P[:, [0, 2]]); up = P[:, 1] - C[i, 1] + hc; w = (up > 2.2) & (up < 26) & (d > 2.5) & (d < 45); rng = np.random.default_rng(1); W = np.flatnonzero(w)
    if len(W) < 80: return {}, 'few wall points'
    # wall-like spots: several heights in the same 40 cm
    ck = np.round(P[W][:, [0, 2]] / .4).astype(int); _, inv = np.unique(ck, axis=0, return_inverse=True); inv = inv.ravel(); lo = np.full(inv.max() + 1, 1e9); hi = -lo; np.minimum.at(lo, inv, up[W]); np.maximum.at(hi, inv, up[W]); tall = (hi - lo)[inv]; pr = .15 + np.clip(tall / 3, 0, 1); sel = rng.random(len(W)) < pr / pr.max() * max(1, 1500 * n / pr.sum()); W, pr = W[sel], pr[sel]; pw = pc[i[W]]; X = P[W][:, [0, 2]]; view = C[i[W]][:, [0, 2]] - X; view /= np.linalg.norm(view, axis=1)[:, None] + 1e-9; dist = d[W]
    res = np.full(n, 9.); X0, pw0, view0, dist0, pr0 = X, pw, view, dist, pr; road = C[:, [0, 2]]
    def move(X, k, o): q = X - mid[k]; c, s = np.cos(o[k, 2]), np.sin(o[k, 2]); f = np.exp(o[k, 3]); return mid[k] + o[k, :2] + np.c_[c * q[:, 0] - s * q[:, 1], s * q[:, 0] + c * q[:, 1]] * f[:, None]
    def fit(o, gates, X, pw, view, dist, pr):
        for g in gates:
            Y = move(X, pw, o); dd, j = TREE.query(Y, 12, distance_upper_bound=g); j = np.where(np.isfinite(dd), j, 0); face = (E[j, 2] * view[:, None, 0] + E[j, 3] * view[:, None, 1] > .15) & np.isfinite(dd); f = face.argmax(1); ok = face.any(1); j = j[np.arange(len(j)), f]; nn = E[j, 2:]; r_ = ((Y - E[j, :2]) * nn).sum(1); ok &= np.abs(r_) < g
            cnt = np.bincount(pw[ok], minlength=n); sig = .25 + .008 * dist[ok]; soft = max(.35, g / 4); ww = pr[ok] ** .5 / sig / np.sqrt(1 + (r_[ok] / soft) ** 2) / np.sqrt(np.maximum(1, cnt[pw[ok]] / 60)); q = Y[ok] - mid[pw[ok]] - o[pw[ok], :2]; N = nn[ok]; m = ok.sum(); rows = np.arange(m)
            if m < 25: return o, None, None, -1
            J = [N[:, 0], N[:, 1], -q[:, 1] * N[:, 0] + q[:, 0] * N[:, 1], (q * N).sum(1)]; I_ = [rows] * 4; K_ = [4 * pw[ok] + c for c in range(4)]; V = [v * ww for v in J]; B_ = [-r_[ok] * ww]; row = m
            for c, s in ((0, 5.), (1, 5.), (2, .06), (3, .035)):
                I_.append(row + np.arange(n)); K_.append(4 * np.arange(n) + c); V.append(np.full(n, 1 / s)); B_.append(-o[:, c] / s); row += n
                if n > 1: s2 = np.array([.05, .05, .0009, .0008])[c] * np.maximum(5, np.diff(where)) ** .85; I_ += [row + np.arange(n - 1)] * 2; K_ += [4 * np.arange(n - 1) + c, 4 * np.arange(1, n) + c]; V += [1 / s2, -1 / s2]; B_.append(np.diff(o[:, c]) / s2); row += n - 1
            A = coo_matrix((np.concatenate(V), (np.concatenate(I_), np.concatenate(K_))), (row, 4 * n)).tocsr(); o = o + spsolve((A.T @ A).tocsc(), A.T @ np.concatenate(B_)).reshape(n, 4)
        # how believable: share of wall points on walls, minus cameras inside houses and points that stand inside houses, minus the distance from the GPS
        c2 = move(road, pc, o); inside = HOUSES.query(shapely.points(c2), predicate='within').shape[1] / len(c2); Y = move(X, pw, o); hid = len(np.unique(DEEP.query(shapely.points(Y), predicate='within')[0])) / len(Y)
        return o, ok, r_, float((pr * (np.abs(r_) < .6) * ok).sum() / pr.sum()) - 1.5 * inside - .8 * hid - .006 * float(np.hypot(*o[:, :2].T).mean())
    sub = rng.random(len(X)) < min(1, 220 * n / len(X)); best = (-9,)
    for sx, sz in ((0, 0), (5, 0), (-5, 0), (0, 5), (0, -5), (4, 4), (-4, 4), (4, -4), (-4, -4)):
        o0 = np.zeros((n, 4)); o0[:, 0] = sx; o0[:, 1] = sz; o1, ok, r_, q = fit(o0, [4, 3.5, 3, 2.6, 2.2, 1.8, 1.5], X[sub], pw[sub], view[sub], dist[sub], pr[sub])
        if q > best[0]: best = (q, o1)
    if best[0] < 0: return {}, 'no match'
    o, ok, r_, q = fit(best[1], [2, 1.7, 1.4, 1.2, 1.1, 1.], X, pw, view, dist, pr)
    if q < 0: return {}, 'no match'
    cnt = np.bincount(pw[ok], minlength=n)
    for k in range(n): v = np.abs(r_[(pw == k) & ok]); res[k] = np.median(v) if len(v) > 12 else 9; 
    allw = np.bincount(pw, minlength=n); f = np.exp(o[:, 3]); c2 = move(C[:, [0, 2]], pc, o); out = {}
    for m, i_ in enumerate(ids):
        k = pc[m]; a_ = o[k, 2]; Q = np.array([[math.cos(a_), 0, -math.sin(a_)], [0, 1, 0], [math.sin(a_), 0, math.cos(a_)]]); out[i_] = dict(c=[round(float(v), 2) for v in c2[m]], y=round(float(hc * f[k]), 2), R=[round(float(v), 5) for v in (R[m] @ Q.T).ravel()], cam=cam[m], res=round(float(res[k]), 2), n=int(cnt[k]), part=round(float(cnt[k] / max(1, allw[k])), 2), sh=round(float(np.hypot(*o[k, :2])), 1), k=key, q=round(q, 2), h=h is not None)
    pk = pc[i]; near = d < 60; Y = move(P[:, [0, 2]], pk, o); (D / 'points').mkdir(exist_ok=True); np.savez_compressed(D / 'points' / f'{key}.npz', p=np.c_[Y[:, 0], up * f[pk], Y[:, 1]][near].astype(np.float32), c=col[near].astype(np.uint8), g=C[i][near][:, 1] * 0, s=i[near].astype(np.int16), cam=np.c_[c2, np.full(len(c2), hc) * f[pc]].astype(np.float32)); return out, 'ok'


if __name__ == '__main__':
    S = json.loads((D / 'shots.json').read_text()); by = collections.defaultdict(dict)
    for i, s in S.items():
        if s.get('sfm_cluster'): by[s['sfm_cluster']['id']][f"{s['sequence']} {s['captured_at']}"] = i
    jobs = [(k, v) for k, v in by.items() if len(v) >= 4 and (D / 'sfm' / f'{k}.json.z').exists()]; jobs = jobs[:int(sys.argv[1])] if len(sys.argv) > 1 else jobs; out = {}; why = collections.Counter()
    with ProcessPoolExecutor(5) as ex:
        for n, (o, w) in enumerate(ex.map(one, jobs, chunksize=4)):
            out.update(o); why[w] += 1
            if n % 200 == 199: print(n + 1, 'of', len(jobs), dict(why), len(out), flush=True)
    (D / 'cams.json').write_text(json.dumps(out)); r = np.array([o['res'] for o in out.values()]); c = np.array([o['n'] for o in out.values()]); print(dict(why), 'photos', len(out), 'residual percentiles 25/50/75', np.percentile(r[r < 9], [25, 50, 75]), 'good', int(((r < .6) & (c > 40)).sum()), 'moved by', np.percentile([o['sh'] for o in out.values()], [50, 90]))
