# Finds single trees in the 1 m canopy height map (Meta & WRI CHMv2, CC BY 4.0): local maxima = tops, watershed-like radius = crown size.
# Writes raw/trees.json [[x, z, height, crown radius, source], ...]; mapped OSM trees are matched to the nearest crown and kept where they are.
import json, math, pathlib, sys
import numpy as np, tifffile
from scipy import ndimage
from scipy.spatial import cKDTree
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); from build import *
r = 1.194328566955889; ox, oy = 2622095.818294686, 5909499.530783546; R_ = 6378137
a = tifffile.imread(ROOT / 'raw' / 'canopy.tif'); mx = lambda lon: math.radians(lon) * R_; my = lambda lat: math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)) * R_
c0, c1, r0, r1 = int((mx(W) - ox) / r), int((mx(E) - ox) / r), int((oy - my(N)) / r), int((oy - my(S)) / r); SH = (7, 2); h = a[r0 - SH[0]:r1 - SH[0], c0 - SH[1]:c1 - SH[1]].astype(np.float32); px = r * math.cos(math.radians(LAT0))     # metres per pixel on the ground
s = ndimage.gaussian_filter(h, .7)   # the map sits about 6 m too far north here (checked against OSM trees and buildings), hence SH
out = []; taken = np.zeros(h.shape, bool)
rows, cols = np.nonzero((s > 2.6) & (s == ndimage.maximum_filter(s, size=3))); order = np.argsort(-s[rows, cols])
for i in order:
    y, x = rows[i], cols[i]; t = float(h[max(0, y - 1):y + 2, max(0, x - 1):x + 2].max())
    if taken[y, x]: continue
    # crown radius: how far the canopy stays above half the top height, averaged over 8 directions
    rad = [];
    for k in range(8):
        dx, dy = math.cos(k * math.pi / 4), math.sin(k * math.pi / 4); d = 1
        while d < 9:
            yy, xx = int(round(y + dy * d)), int(round(x + dx * d))
            if not (0 <= yy < h.shape[0] and 0 <= xx < h.shape[1]) or s[yy, xx] < .5 * s[y, x] or s[yy, xx] > s[y, x] + .3: break
            d += 1
        rad.append(d)
    q = min(max(1.0, float(np.median(rad)) * px), .8 + .34 * t); n = max(2, int(q * .72 / px)); yy, xx = np.ogrid[-n:n + 1, -n:n + 1]; m = xx * xx + yy * yy <= n * n; y0, y1, x0, x1 = max(0, y - n), min(h.shape[0], y + n + 1), max(0, x - n), min(h.shape[1], x + n + 1); taken[y0:y1, x0:x1] |= m[y0 - y + n:y1 - y + n, x0 - x + n:x1 - x + n]
    lon = math.degrees((ox + (c0 + x + .5) * r) / R_); lat = math.degrees(2 * math.atan(math.exp((oy - (r0 + y + .5) * r) / R_)) - math.pi / 2); X, Z = proj(lat, lon); out.append([X, Z, t, q])
C = np.array(out); print('crowns', len(C), 'height median', np.median(C[:, 2]), 'radius median', round(float(np.median(C[:, 3])), 1))
els = json.loads((ROOT / 'raw' / 'osm.json').read_text())['elements']; osm = [(*proj(e['lat'], e['lon']), (e['tags'].get('leaf_type') == 'needleleaved') * 1) for e in els if e['type'] == 'node' and (e.get('tags') or {}).get('natural') == 'tree']; O = np.array(osm)
T = cKDTree(C[:, :2]); d, j = T.query(O[:, :2]); print('OSM trees', len(O), 'within 3 m of a crown', int((d < 3).sum()), 'within 5 m', int((d < 5).sum()), 'offset of matches', np.round(np.median(C[j[d < 6], :2] - O[d < 6, :2], 0), 2))
res = []
at = lambda x, z, k: float(h[max(0, int((z - zz) / px) - k):int((z - zz) / px) + k + 1, max(0, int((x - xx0) / px) - k):int((x - xx0) / px) + k + 1].max(initial=0)); (xx0, zz) = proj(N, W)
for x, z, con in osm: t = at(x, z, 2); res.append([round(x, 2), round(z, 2), round(t, 1) if t > 2.5 else 0, round(min(5.5, .8 + .3 * t), 1) if t > 2.5 else 0, int(con), 1])
near = cKDTree(O[:, :2])
for c in C:
    if near.query(c[:2])[0] < max(2.4, c[3] * .9): continue
    res.append([round(float(c[0]), 2), round(float(c[1]), 2), round(float(c[2]), 1), round(float(c[3]), 1), 0, 0])
print('mapped trees with a height', sum(1 for t in res if t[5] and t[2]), 'of', len(osm))
(ROOT / 'raw' / 'trees.json').write_text(json.dumps(res)); print('trees', len(res), 'mapped', len(osm))
