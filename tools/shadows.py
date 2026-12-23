# Shadow map of the city from free Sentinel-2 pictures (Copernicus): how much darker every spot is on clear days with a low sun than in summer.
# Tall blocks throw long shadows, so this tells heights where no street photo exists. Writes raw/shadow.npz {low, mid (brightness against summer, 5 m grid), sun angles}
# Usage: .venv/bin/python -W ignore tools/shadows.py
import json, pathlib, sys, urllib.request
import numpy as np, rasterio
from concurrent.futures import ThreadPoolExecutor
from rasterio.warp import Resampling
from rasterio.transform import from_bounds
from rasterio.vrt import WarpedVRT
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); from area import *
from area import _kx, _kz
RAW = pathlib.Path(__file__).resolve().parent.parent / 'raw'; S, W, N, E = BBOX; m = 250; b = (W - m / _kx, S - m / _kz, E + m / _kx, N + m / _kz); w, h = int((b[2] - b[0]) * _kx / 5), int((b[3] - b[1]) * _kz / 5)
def find(dates, cc):
    q = {'collections': ['sentinel-2-l2a'], 'bbox': [W, S, E, N], 'datetime': dates, 'query': {'eo:cloud_cover': {'lt': cc}}, 'limit': 250}
    return json.load(urllib.request.urlopen(urllib.request.Request('https://earth-search.aws.element84.com/v1/search', json.dumps(q).encode(), {'Content-Type': 'application/json', 'User-Agent': 'cluj-ride-map-build'}), timeout=90))['features']
NDVI = {}
def read(f):
    out = []
    for k in ('blue', 'green', 'red', 'nir'):
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR', GDAL_HTTP_MAX_RETRY=4, GDAL_HTTP_RETRY_DELAY=2), rasterio.open(f['assets'][k]['href']) as d, WarpedVRT(d, crs='EPSG:4326', transform=from_bounds(*b, w, h), width=w, height=h, resampling=Resampling.cubic) as v: out.append(v.read(1).astype(np.float32))
    a = np.stack(out); a[:, a.min(0) <= 0] = np.nan; NDVI[f['id']] = (a[3] - a[2]) / (a[3] + a[2]); return a
def stack(L):
    P = lambda f: f['properties']
    with ThreadPoolExecutor(4) as ex: A = list(ex.map(read, L))
    ok = []
    for f, a in zip(L, A):
        g = np.isfinite(a[0]).mean()
        if g > .97: a /= np.nanmedian(a.reshape(4, -1), 1)[:, None, None]; ok.append(a); print(f['id'], round(P(f)['view:sun_elevation'], 1), 'cloud', round(P(f)['eo:cloud_cover'], 1), 'snow', round(P(f).get('s2:snow_ice_percentage', 0), 1), flush=True)
    return ok
P = lambda f: f['properties']; F = [f for y in range(2018, 2027) for f in find(f'{y}-01-01T00:00:00Z/{y}-12-31T00:00:00Z', 16) if '34TFS' in f['id'] and all(f['assets'][k]['href'].startswith('http') for k in ('blue', 'green', 'red', 'nir')) and P(f).get('s2:snow_ice_percentage', 0) < 13]; seen = set(); F = [f for f in F if not (P(f)['datetime'][:10] in seen or seen.add(P(f)['datetime'][:10]))]
low = sorted([f for f in F if P(f)['view:sun_elevation'] < 23.8], key=lambda f: P(f)['eo:cloud_cover'] + P(f).get('s2:snow_ice_percentage', 0))[:14]; mid = sorted([f for f in F if 25.5 < P(f)['view:sun_elevation'] < 30 and P(f).get('s2:snow_ice_percentage', 0) < 2], key=lambda f: P(f)['eo:cloud_cover'])[:14]; summer = sorted([f for f in F if P(f)['view:sun_elevation'] > 58 and P(f)['eo:cloud_cover'] < 3], key=lambda f: P(f)['eo:cloud_cover'])[:8]; print(len(low), len(mid), len(summer), flush=True)
SUM = stack(summer); s = np.nanmedian(np.stack(SUM), 0); R = {}
for k, L in (('low', low), ('mid', mid)):
    A = stack(L); r = np.nanmedian(np.stack([np.nanmean(a[:3] / s[:3], 0) for a in A]), 0); n = np.nanmedian(np.stack([a[3] for a in A]), 0); R[k] = r.astype(np.float32); R[k + '_nir'] = n.astype(np.float32); R[k + '_sun'] = np.array([np.mean([P(f)['view:sun_elevation'] for f in L]), np.mean([P(f)['view:sun_azimuth'] for f in L])])
R['ndvi'] = np.nanmedian(np.stack([NDVI[f['id']] for f in summer if f['id'] in NDVI]), 0).astype(np.float32)      # how green every spot is in summer
np.savez_compressed(RAW / 'shadow.npz', b=np.array(b), **R); print({k: (v.tolist() if v.size < 5 else [round(float(q), 2) for q in np.nanpercentile(v, [2, 25, 50, 75, 98])]) for k, v in R.items()}, 'missing', np.isnan(R['low']).mean())
from PIL import Image; a = R['low']; Image.fromarray((np.clip((np.nan_to_num(a, nan=1) - .3) / 1.1, 0, 1) * 255).astype(np.uint8)).save(RAW.parent / 'build/shadow.png')
