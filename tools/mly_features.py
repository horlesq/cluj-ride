# Things Mapillary recognised in its street photos, with their places: traffic signs, lamps, poles, bins, benches ... -> raw/mly/features.json [[x, z, kind, direction, last seen], ...]
# Usage: .venv/bin/python -W ignore tools/mly_features.py
import collections, json, time
from concurrent.futures import ThreadPoolExecutor
from mly_index import get, ROOT
import sys; sys.path.insert(0, str(ROOT / 'tools'))
from build import *
X0, X1, Z0, Z1 = XMIN, XMAX, ZMIN, ZMAX; lon = lambda x: LON0 + x / KX; lat = lambda z: LAT0 - z / KZ; seen = {}


def cell(q, depth=0):
    x0, z0, x1, z1 = q; d = get(f'https://graph.mapillary.com/map_features?fields=id,object_value,geometry,aligned_direction,last_seen_at&limit=2000&bbox={lon(x0):.6f},{lat(z1):.6f},{lon(x1):.6f},{lat(z0):.6f}') or {}; L = d.get('data', [])
    if len(L) >= 1990 and depth < 4: xm, zm = (x0 + x1) / 2, (z0 + z1) / 2; return [f for c in ((x0, z0, xm, zm), (xm, z0, x1, zm), (x0, zm, xm, z1), (xm, zm, x1, z1)) for f in cell(c, depth + 1)]
    return L


if __name__ == '__main__':
    S = 620; C = [(x, z, x + S, z + S) for x in np.arange(X0, X1, S) for z in np.arange(Z0, Z1, S)]; print('cells', len(C), flush=True)
    with ThreadPoolExecutor(4) as ex:
        for k, L in enumerate(ex.map(cell, C)):
            for f in L: seen[f['id']] = f
            if k % 60 == 59: print(k + 1, len(seen), flush=True)
    out = []
    for f in seen.values(): x, z = proj(f['geometry']['coordinates'][1], f['geometry']['coordinates'][0]); out.append([round(x, 2), round(z, 2), f['object_value'], f.get('aligned_direction'), f.get('last_seen_at')])
    (ROOT / 'raw/mly/features.json').write_text(json.dumps(out)); print('features', len(out)); print(collections.Counter(o[2] for o in out).most_common(60))
