# True-colour satellite picture (Copernicus Sentinel-2, free with attribution) for the ground far away: raw/sentinel.npz
import json, pathlib, sys, urllib.request
import numpy as np, rasterio
from rasterio.warp import reproject, Resampling
from rasterio.transform import from_bounds
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); from area import BBOX
RAW = pathlib.Path(__file__).resolve().parent.parent / 'raw'; S, W, N, E = BBOX; m = (.07, .1)
q = {'collections': ['sentinel-2-l2a'], 'bbox': [W, S, E, N], 'datetime': '2025-05-15T00:00:00Z/2026-09-30T00:00:00Z', 'query': {'eo:cloud_cover': {'lt': 4}}, 'limit': 100, 'sortby': [{'field': 'properties.eo:cloud_cover', 'direction': 'asc'}]}
r = json.load(urllib.request.urlopen(urllib.request.Request('https://earth-search.aws.element84.com/v1/search', json.dumps(q).encode(), {'Content-Type': 'application/json', 'User-Agent': 'cluj-ride-map-build'}), timeout=60))
L = [f for f in r['features'] if f['properties'].get('s2:nodata_pixel_percentage', 0) < 5]; [print(f['id'], f['properties']['eo:cloud_cover'], f['properties'].get('s2:nodata_pixel_percentage')) for f in L[:12]]
# the city lies where two picture tiles meet: take a day that has both
day = lambda f: f['properties']['datetime'][:10]; tile = lambda f: f['id'].split('_')[1]; days = {}
for f in L: days.setdefault(day(f), {})[tile(f)] = f
both = [(sum(f['properties']['eo:cloud_cover'] for f in v.values()) + (0 if k[5:7] in ('05', '06', '07') else 1), k) for k, v in days.items() if {'34TFS', '34TGS'} <= set(v)]; print(sorted(both)[:5]); D = min(both)[1]; print('using', D)
b = (W - m[1], S - m[0], E + m[1], N + m[0]); w = 3800; h = int(w * (b[3] - b[1]) / (b[2] - b[0]) * 1.46); out = np.zeros((3, h, w), np.uint8)
from rasterio.vrt import WarpedVRT
for t in ('34TFS', '34TGS'):
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR'), rasterio.open(days[D][t]['assets']['visual']['href']) as d, WarpedVRT(d, crs='EPSG:4326', transform=from_bounds(*b, w, h), width=w, height=h, resampling=Resampling.cubic) as v: a = v.read([1, 2, 3]); gap = out.sum(0) < 3; out[:, gap] = a[:, gap]
f = days[D]['34TFS']
np.savez_compressed(RAW / 'sentinel.npz', a=out, b=b, id=f['id'], date=f['properties']['datetime']); from PIL import Image; Image.fromarray(out.transpose(1, 2, 0)).resize((w // 3, h // 3)).save(RAW.parent / 'build' / 'sentinel.jpg'); print(out.shape, (out.sum(0) == 0).mean())
