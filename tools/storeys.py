# Estimates the number of storeys of buildings without that tag, learned from the ~2,700 buildings that have it.
# Clues: footprint size and shape, type, how far the satellite surface (GLO-30) stands above the bare ground (GEDTM30), and mapped buildings around.
# Writes raw/storeys.json {osm id: storeys} and prints how good it is on parts of the city it has not seen.
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); from build import *
from sklearn.ensemble import HistGradientBoostingRegressor
from scipy.spatial import cKDTree
els = json.loads((ROOT / 'raw' / 'osm.json').read_text())['elements']
z = np.load(ROOT / 'raw' / 'gedtm.npz'); a, t = z['a'] / 10., z['t']; tif = tifffile.TiffFile(ROOT / 'raw' / 'dem.tif'); dem = tif.pages[0].asarray().astype(float); tg = {x.code: x.value for x in tif.pages[0].tags.values()}; sx, sy = tg[33550][:2]; lo, la = tg[33922][3:5]
diff = lambda lat, lon: ndimage.map_coordinates(dem, [(la - lat) / sy - .5, (lon - lo) / sx - .5], order=1) - ndimage.map_coordinates(a, [(lat - t[5]) / t[4] - .5, (lon - t[2]) / t[0] - .5], order=1)
KIND = {'house': 0, 'detached': 0, 'semidetached_house': 0, 'terrace': 0, 'yes': 1, 'residential': 2, 'apartments': 3, 'dormitory': 3}; B = []
for e in els:
    g = e.get('tags', {})
    if e['type'] == 'node' or 'building' not in g or g['building'] in SMALL: continue
    p = element_polygon(e)
    if p is None or p.area < 20: continue
    q = list(p.minimum_rotated_rectangle.exterior.coords); s, l = sorted((math.dist(q[0], q[1]), math.dist(q[1], q[2]))); B.append((e['id'], KIND.get(g['building'], 4), p.area, s, l, p.area / max(1, s * l), p.length, p.centroid.x, p.centroid.y, num(g.get('building:levels')) or np.nan))
A = np.array([b[1:] for b in B], float); X, Z, Y = A[:, 6], A[:, 7], A[:, 8]; lat, lon = LAT0 - Z / KZ, LON0 + X / KX; d0 = diff(lat, lon); ring = np.stack([diff(lat + math.sin(k) * 28 / KZ, lon + math.cos(k) * 28 / KX) for k in np.arange(8) * math.pi / 4]); T = cKDTree(np.c_[X, Z]); big = np.where(A[:, 1] > 200, A[:, 1], 0); dens = np.array([big[i].sum() for i in T.query_ball_point(np.c_[X, Z], 90)])
def feats(known):
    k = np.flatnonzero(known); t2 = cKDTree(np.c_[X, Z][k]); d, j = t2.query(np.c_[X, Z], 9); out = []
    for i in range(len(X)):
        w = [(dd, k[jj]) for dd, jj in zip(d[i], j[i]) if k[jj] != i][:8]; ww = np.array([math.exp(-dd / 60) * math.exp(-abs(math.log(A[jj, 1] / A[i, 1])) * 1.2) * (1 if A[jj, 0] == A[i, 0] else .5) for dd, jj in w]); v = np.array([Y[jj] for _, jj in w]); s = min(w, key=lambda q: abs(math.log(A[q[1], 1] / A[i, 1])) + q[0] / 150)[1]; out.append([(ww * v).sum() / max(ww.sum(), 1e-9), ww.sum(), w[0][0], v[0], Y[s], v.std()])
    return np.c_[A[:, :6], d0, ring.max(0), ring.mean(0), dens, np.array(out), CORE_mask, X, Z]
CORE_mask = np.array([CORE_P.contains(Point(x, z)) for x, z in zip(X, Z)], float); has = np.isfinite(Y); fold = (np.floor(X / 300) * 7 + np.floor(Z / 300) * 13).astype(int) % 5; P = np.full(len(X), np.nan)
mk = lambda: HistGradientBoostingRegressor(loss='absolute_error', max_iter=220, learning_rate=.05, max_leaf_nodes=15, min_samples_leaf=12, random_state=1)
for f in range(5): tr = has & (fold != f); F = feats(tr); m = mk().fit(F[tr], np.minimum(Y[tr], 14)); te = has & (fold == f); P[te] = m.predict(F[te])
old = np.array([building_shape(dict(id=b[0]), {'building': {0: 'house', 1: 'yes', 2: 'residential', 3: 'apartments', 4: 'public'}[b[1]]}, Point(b[7], b[8]).buffer(math.sqrt(b[2] / math.pi)))['lv'] if has[i] else np.nan for i, b in enumerate(B)])
for n, s in (('all', has), ('over 200 m2', has & (A[:, 1] > 200)), ('5 storeys or more', has & (Y >= 5)), ('9 or more', has & (Y >= 9))): e = np.abs(P[s] - Y[s]); print(f'{n}: {s.sum()} buildings, mean error {e.mean():.2f} storeys (old guess {np.abs(old[s] - Y[s]).mean():.2f}), within one storey {(e < 1.5).mean():.0%} (old {(np.abs(old[s] - Y[s]) < 1.5).mean():.0%})')
F = feats(has); m = mk().fit(F[has], np.minimum(Y[has], 14)); y = m.predict(F); (ROOT / 'raw' / 'storeys.json').write_text(json.dumps({str(b[0]): int(max(1, round(v))) for b, v, h in zip(B, y, has) if not h})); print('estimated', int((~has).sum()), 'distribution', np.bincount(np.round(y[~has]).astype(int)))
