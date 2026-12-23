# Camera data for the Mapillary photos that can see a building -> raw/mly/shots.json, and the 3D street reconstructions they belong to -> raw/mly/sfm/<id>.json.z
# Usage: .venv/bin/python tools/mly_get.py   (after tools/mly_index.py; the photos themselves are fetched by tools/mly_photos.py)
import json, math, pathlib, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from scipy.spatial import cKDTree
from mly_index import get, ROOT
from area import ORIGIN, _kx, _kz
D = ROOT / 'raw/mly'; P = json.loads((D / 'index.json').read_text()); B = json.loads((ROOT / 'raw/buildings.json').read_text())
F = 'camera_parameters,camera_type,computed_rotation,computed_altitude,atomic_scale,sfm_cluster,make,model,exif_orientation,computed_geometry,captured_at,sequence,width,height,quality_score,creator'
mids = []
for b in B:
    o = np.array(b['o']).reshape(-1, 2); q = np.roll(o, -1, 0); L = np.hypot(*(q - o).T); mids.append(((o + q) / 2)[L > 4])
T = cKDTree(np.vstack(mids)); xy = [((p.get('computed_geometry') or p['geometry'])['coordinates']) for p in P]; XZ = np.array([((x - ORIGIN[1]) * _kx, -(y - ORIGIN[0]) * _kz) for x, y in xy]); near = T.query(XZ)[0] < 45
ids = [p['id'] for p, n in zip(P, near) if n]; f = D / 'shots.json'; have = json.loads(f.read_text()) if f.exists() else {}; todo = [i for i in ids if i not in have]; print('photos near buildings', len(ids), 'to ask', len(todo), flush=True)


def ask(q):
    d = get(f"https://graph.mapillary.com/?ids={','.join(q)}&fields={F}")
    if d is None and len(q) > 1: a, b = ask(q[:len(q) // 2]), ask(q[len(q) // 2:]); return {**a, **b}
    return d or {}


with ThreadPoolExecutor(4) as ex:
    for k, d in enumerate(ex.map(ask, [todo[i:i + 50] for i in range(0, len(todo), 50)])):
        have.update(d)
        if k % 100 == 99: f.write_text(json.dumps(have)); print(len(have), flush=True)
f.write_text(json.dumps(have)); (D / 'sfm').mkdir(exist_ok=True); url = {}
for s in have.values():
    c = s.get('sfm_cluster') or {}
    if c.get('url'): url[c['id']] = c['url']
print('photos', len(have), 'reconstructions', len(url), flush=True)


def load(kv):
    g = D / 'sfm' / f'{kv[0]}.json.z'
    if g.exists(): return g.stat().st_size
    try: b = urllib.request.urlopen(kv[1], timeout=180).read(); g.write_bytes(b); return len(b)
    except Exception as e: return 0


with ThreadPoolExecutor(6) as ex: z = list(ex.map(load, url.items()))
print('reconstructions saved', sum(v > 0 for v in z), 'MB', sum(z) // 2 ** 20)
