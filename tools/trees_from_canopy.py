# Finds single trees in the 1 m canopy height map (Meta & WRI CHMv2, CC BY 4.0): local maxima = tops, how far the canopy stays high = crown.
# Writes raw/trees.json [[x, z, height, crown radius, conifer, mapped], ...]; mapped OSM trees are matched to the nearest crown and kept where they are.
import json, math, pathlib, sys, urllib.request
import numpy as np, tifffile
from scipy import ndimage
from scipy.spatial import cKDTree
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); from build import *
URL = 'https://dataforgood-fb-data.s3.amazonaws.com/forests/v2/global/dinov3_global_chm_v2_ml3/chm/%s.tif'; FILES = {'canopy_w.tif': '1203202012', 'canopy.tif': '1203202013'}
for f, k in FILES.items():
    if not (ROOT / 'raw' / f).exists(): urllib.request.urlretrieve(URL % k, ROOT / 'raw' / f)
r = 1.194328566955889; ox, oy = 2622095.818294686, 5909499.530783546; R_ = 6378137; mx = lambda lon: math.radians(lon) * R_; my = lambda lat: math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)) * R_
SH = (7, 2); px = r * math.cos(math.radians(LAT0))   # metres per pixel on the ground; the map sits about 6 m too far north here (checked against OSM trees and buildings), hence SH
c0, c1, r0, r1 = int((mx(W) - ox) / r), int((mx(E) - ox) / r), int((oy - my(N)) / r), int((oy - my(S)) / r); H = np.zeros((r1 - r0, c1 - c0), np.uint8)
for f, off in (('canopy_w.tif', -32768), ('canopy.tif', 0)):
    a = tifffile.imread(ROOT / 'raw' / f); y0, y1 = max(0, r0 - SH[0]), r1 - SH[0]; x0, x1 = max(0, c0 - SH[1] - off), min(32768, c1 - SH[1] - off); H[y0 + SH[0] - r0:y1 + SH[0] - r0, x0 + off + SH[1] - c0:x1 + off + SH[1] - c0] = a[y0:y1, x0:x1]; del a
print('canopy', H.shape, 'covered with trees', round(float((H > 2).mean()), 3), flush=True); np.save(ROOT / 'raw' / 'canopy_crop.npy', H)
out = []; B = 1500; M = 24; D8 = [(math.cos(k * math.pi / 4), math.sin(k * math.pi / 4)) for k in range(8)]
for by in range(0, H.shape[0], B):
    for bx in range(0, H.shape[1], B):
        ya, xa = max(0, by - M), max(0, bx - M); h = H[ya:by + B + M, xa:bx + B + M].astype(np.float32); s = ndimage.gaussian_filter(h, .7); taken = np.zeros(h.shape, bool)
        rows, cols = np.nonzero((s > 2.6) & (s == ndimage.maximum_filter(s, size=3)))
        for i in np.argsort(-s[rows, cols]):
            y, x = rows[i], cols[i]
            if taken[y, x]: continue
            t = float(h[max(0, y - 1):y + 2, max(0, x - 1):x + 2].max()); rad = []
            for dx, dy in D8:
                d = 1
                while d < 9:
                    yy, xx = int(round(y + dy * d)), int(round(x + dx * d))
                    if not (0 <= yy < h.shape[0] and 0 <= xx < h.shape[1]) or s[yy, xx] < .5 * s[y, x] or s[yy, xx] > s[y, x] + .3: break
                    d += 1
                rad.append(d)
            q = min(max(1.0, float(np.median(rad)) * px), .8 + .34 * t); n = max(2, int(q * .72 / px)); yy, xx = np.ogrid[-n:n + 1, -n:n + 1]; m = xx * xx + yy * yy <= n * n; y0, y1, x0, x1 = max(0, y - n), min(h.shape[0], y + n + 1), max(0, x - n), min(h.shape[1], x + n + 1); taken[y0:y1, x0:x1] |= m[y0 - y + n:y1 - y + n, x0 - x + n:x1 - x + n]
            if by <= ya + y < by + B and bx <= xa + x < bx + B: out.append([xa + x, ya + y, t, q])
    print(by, len(out), flush=True)
C = np.array(out); lon = np.degrees((ox + (c0 + C[:, 0] + .5) * r) / R_); lat = np.degrees(2 * np.arctan(np.exp((oy - (r0 + C[:, 1] + .5) * r) / R_)) - math.pi / 2); C[:, 0] = (lon - LON0) * KX; C[:, 1] = -(lat - LAT0) * KZ
els = json.loads((ROOT / 'raw' / 'osm.json').read_text())['elements']; O = np.array([(*proj(e['lat'], e['lon']), (e['tags'].get('leaf_type') == 'needleleaved') * 1) for e in els if e['type'] == 'node' and (e.get('tags') or {}).get('natural') == 'tree'])
xx0, zz = proj(N, W); at = lambda x, z, k: float(H[max(0, int((z - zz) / px) - k):int((z - zz) / px) + k + 1, max(0, int((x - xx0) / px) - k):int((x - xx0) / px) + k + 1].max(initial=0)); res = []
for x, z, con in O: t = at(x, z, 2); res.append([round(x, 2), round(z, 2), round(t, 1) if t > 2.5 else 0, round(min(5.5, .8 + .3 * t), 1) if t > 2.5 else 0, int(con), 1])
d = cKDTree(O[:, :2]).query(C[:, :2])[0]; keep = d >= np.maximum(2.4, C[:, 3] * .9); res += [[round(float(c[0]), 2), round(float(c[1]), 2), round(float(c[2]), 1), round(float(c[3]), 1), 0, 0] for c in C[keep]]
(ROOT / 'raw' / 'trees.json').write_text(json.dumps(res)); print('trees', len(res), 'mapped', len(O), 'of these with a height', sum(1 for t in res if t[5] and t[2]))
