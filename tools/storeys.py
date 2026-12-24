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
A = np.array([b[1:] for b in B], float); X, Z, Y = A[:, 6], A[:, 7], A[:, 8].copy(); lat, lon = LAT0 - Z / KZ, LON0 + X / KX; d0 = diff(lat, lon); ring = np.stack([diff(lat + math.sin(k) * 28 / KZ, lon + math.cos(k) * 28 / KX) for k in np.arange(8) * math.pi / 4]); T = cKDTree(np.c_[X, Z]); big = np.where(A[:, 1] > 200, A[:, 1], 0); dens = np.array([big[i].sum() for i in T.query_ball_point(np.c_[X, Z], 90)])
# shadows on winter days (tools/shadows.py): brightness along the shadow's direction from the middle and from the edge of each building, against the surroundings
SH = np.zeros((len(X), 0)); f_ = ROOT / 'raw' / 'shadow.npz'
if f_.exists():
    q = np.load(f_); bx = q['b']; hh, ww = q['low'].shape; px = lambda x, z: [(bx[3] - (LAT0 - z / KZ)) / (bx[3] - bx[1]) * hh - .5, ((LON0 + x / KX) - bx[0]) / (bx[2] - bx[0]) * ww - .5]; col = []
    PO = {b[0]: b for b in B}; ext = {}
    for e in els:
        if e['id'] in PO and e['type'] != 'node':
            p = element_polygon(e)
            if p is not None: ext[e['id']] = np.array((p if p.geom_type == 'Polygon' else p.convex_hull).exterior.coords)
    for k in ('low', 'mid'):
        el, az = q[k + '_sun']; dx, dz = -math.sin(math.radians(az)), math.cos(math.radians(az)); reach = np.array([(ext[b[0]] @ [dx, dz]).max() - (x * dx + z * dz) if b[0] in ext else 6 for b, x, z in zip(B, X, Z)]); g = np.nan_to_num(np.log(np.clip(q[k], .1, 6))); n = np.nan_to_num(np.log(np.clip(q[k + '_nir'], .1, 6))); loc = ndimage.median_filter(g[::4, ::4], 15); loc = np.kron(loc, np.ones((4, 4)))[:hh, :ww]; loc = np.pad(loc, ((0, hh - loc.shape[0]), (0, ww - loc.shape[1])), 'edge'); at = lambda a, x, z: ndimage.map_coordinates(a, px(x, z), order=1, mode='nearest'); base = at(loc, X, Z)
        prof = np.stack([at(g, X + dx * (reach + d), Z + dz * (reach + d)) for d in (-6, 4, 12, 20, 30, 40, 52, 66, 80)], 1) - base[:, None]; cum = np.cumsum(prof, 1) / np.arange(1, prof.shape[1] + 1); col += [prof, cum[:, 2::2], np.stack([at(n, X + dx * (reach + d), Z + dz * (reach + d)) for d in (6, 18, 34, 54)], 1), base[:, None], prof.min(1)[:, None], (at(g, X - dx * (reach + 10), Z - dz * (reach + 10)) - base)[:, None]]
    SH = np.concatenate(col, 1)
    # identical blocks stand in groups: the mean shadow of up to eight neighbours of the same size and shape is less noisy
    tr_, la, lr = cKDTree(np.c_[X, Z]), np.log(A[:, 1]), np.log(A[:, 3] / np.maximum(A[:, 2], 1)); twin = np.zeros((len(X), 18)); cnt_ = np.zeros(len(X))
    for i in np.flatnonzero(A[:, 1] > 120):
        j = np.array(tr_.query_ball_point((X[i], Z[i]), 260)); j = j[(np.abs(la[j] - la[i]) < .14) & (np.abs(lr[j] - lr[i]) < .2)]; j = j[np.argsort((X[j] - X[i]) ** 2 + (Z[j] - Z[i]) ** 2)][:9]; w_ = SH.shape[1] // 2; twin[i] = np.r_[SH[j, :9].mean(0), SH[j, w_:w_ + 9].mean(0)]; cnt_[i] = len(j)
    SH = np.c_[SH, twin, cnt_]
def feats(known):
    k = np.flatnonzero(known); t2 = cKDTree(np.c_[X, Z][k]); d, j = t2.query(np.c_[X, Z], 9); out = []
    for i in range(len(X)):
        w = [(dd, k[jj]) for dd, jj in zip(d[i], j[i]) if k[jj] != i][:8]; ww = np.array([math.exp(-dd / 60) * math.exp(-abs(math.log(A[jj, 1] / A[i, 1])) * 1.2) * (1 if A[jj, 0] == A[i, 0] else .5) for dd, jj in w]); v = np.array([Y[jj] for _, jj in w]); s = min(w, key=lambda q: abs(math.log(A[q[1], 1] / A[i, 1])) + q[0] / 150)[1]; out.append([(ww * v).sum() / max(ww.sum(), 1e-9), ww.sum(), w[0][0], v[0], Y[s], v.std()])
    return np.c_[A[:, :6], d0, ring.max(0), ring.mean(0), dens, np.array(out), CORE_mask, X, Z, SH]
CORE_mask = np.array([CORE_P.contains(Point(x, z)) for x, z in zip(X, Z)], float); osm = np.isfinite(Y); f_ = ROOT / 'raw/mly/final.json'; meas = json.loads(f_.read_text()) if f_.exists() else {}
for i, b in enumerate(B):      # heights measured in street photos (tools/mly_apply.py) teach it too
    if not osm[i] and 'wall' in meas.get(str(b[0]), {}): Y[i] = max(1, round((meas[str(b[0])]['wall'] - .6) / (4.2 if CORE_mask[i] else 3.0)))
import fixes      # storeys counted by eye in street photos go before everything else
seen_ = np.array([(q.get('lv') if fixes.witnessed(q) else None) or np.nan for b in B for q in [fixes.FIX['buildings'].get(str(b[0]), {})]], float); Y = np.where(np.isfinite(seen_), seen_, Y); print('counted by eye', int(np.isfinite(seen_).sum()))
has = np.isfinite(Y); print('recorded', osm.sum(), 'measured', (has & ~osm).sum()); fold = (np.floor(X / 300) * 7 + np.floor(Z / 300) * 13).astype(int) % 5; P = np.full(len(X), np.nan)
from sklearn.ensemble import HistGradientBoostingClassifier, ExtraTreesRegressor
class Model:
    """tall or not first (Cluj's blocks are either 4-5 or 8-11 storeys), then the number within that group"""
    def fit(self, F, y):
        F = np.nan_to_num(F); big = y >= 7; et = lambda: ExtraTreesRegressor(300, min_samples_leaf=3, max_features=.4, random_state=1, n_jobs=6)
        self.c = [HistGradientBoostingClassifier(max_iter=160, learning_rate=.06, max_leaf_nodes=12, min_samples_leaf=15, l2_regularization=1., random_state=r).fit(F, big) for r in (1, 2)]; self.low = [HistGradientBoostingRegressor(loss='absolute_error', max_iter=220, learning_rate=.05, max_leaf_nodes=15, min_samples_leaf=12, random_state=1).fit(F[~big], y[~big]), et().fit(F[~big], y[~big])]; self.high = et().fit(F[big], y[big]); return self
    def prob(self, F): return np.mean([c.predict_proba(np.nan_to_num(F))[:, 1] for c in self.c], 0)
    def predict(self, F): F = np.nan_to_num(F); return np.where(self.prob(F) > CUT, self.high.predict(F), np.mean([m.predict(F) for m in self.low], 0))
CUT = float(__import__('os').environ.get('CUT', .45)); mk = Model
for f in range(5): tr = has & (fold != f); F = feats(tr); m = mk().fit(F[tr], np.minimum(Y[tr], 14)); te = has & (fold == f); P[te] = m.predict(F[te])
old = np.array([building_shape(dict(id=b[0]), {'building': {0: 'house', 1: 'yes', 2: 'residential', 3: 'apartments', 4: 'public'}[b[1]]}, Point(b[7], b[8]).buffer(math.sqrt(b[2] / math.pi)))['lv'] if has[i] else np.nan for i, b in enumerate(B)])
for n, s in (('all recorded', osm), ('over 200 m2', osm & (A[:, 1] > 200)), ('5 storeys or more', osm & (Y >= 5)), ('9 or more', osm & (Y >= 9)), ('measured in photos', has & ~osm), ('old town', has & (CORE_mask > 0))): e = np.abs(P[s] - Y[s]); print(f'{n}: {s.sum()} buildings, mean error {e.mean():.2f} storeys (old guess {np.abs(old[s] - Y[s]).mean():.2f}), within one storey {(e < 1.5).mean():.0%} (old {(np.abs(old[s] - Y[s]) < 1.5).mean():.0%})')
F = feats(has); m = mk().fit(F[has], np.minimum(Y[has], 14)); y = m.predict(F); (ROOT / 'raw' / 'storeys.json').write_text(json.dumps({str(b[0]): int(max(1, round(Y[i] if h else v))) for i, (b, v, h) in enumerate(zip(B, y, has)) if not osm[i]})); pt = m.prob(F); print('tall (7+):', int((np.nan_to_num(Y)[osm] >= 7).sum()), 'recorded; predicted among the rest', int((pt[~has] > CUT).sum())); print('estimated', int((~has).sum()), 'distribution', np.bincount(np.round(y[~has]).astype(int)))
