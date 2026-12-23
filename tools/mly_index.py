# Lists every Mapillary photo in the playable area (positions, dates, camera; no pictures) -> raw/mly/index.json
# Photos are CC BY-SA 4.0 by their contributors. Needs a free client token in ~/.secrets/mapillary_read (never printed).
# Usage: .venv/bin/python tools/mly_index.py
import json, pathlib, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
ROOT = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / 'tools'))
from area import BBOX
TOKEN = (pathlib.Path.home() / '.secrets/mapillary_read').read_text().strip()
FIELDS = 'id,captured_at,is_pano,camera_type,sequence,width,height,compass_angle,computed_compass_angle,computed_geometry,geometry,quality_score,creator'
LIMIT = 2000


def get(url, tries=5):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'Authorization': 'OAuth ' + TOKEN}), timeout=90) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 403): raise RuntimeError(f'{e.code} {e.read()[:200].decode(errors="replace").replace(TOKEN, "***")}') from None
            time.sleep(3 * 2 ** k)
        except Exception: time.sleep(3 * 2 ** k)
    return None


def cell(b, depth=0):
    """all photos in a box; a full or failing answer means the box is cut in four"""
    d = get(f'https://graph.mapillary.com/images?fields={FIELDS}&limit={LIMIT}&bbox=' + ','.join(f'{v:.6f}' for v in b), 2 if depth < 5 else 5)
    if d is not None and len(d['data']) < LIMIT * .95: return d['data'], 0
    if depth >= 6: return (d['data'] if d else []), 1
    w, s, e, n = b; x, y = (w + e) / 2, (s + n) / 2; out, bad = [], 0
    for q in ((w, s, x, y), (x, s, e, y), (w, y, x, n), (x, y, e, n)): a, k = cell(q, depth + 1); out += a; bad += k
    return out, bad


if __name__ == '__main__':
    S, W, N, E = BBOX; nx, ny = 22, 14
    boxes = [(W + (E - W) * i / nx, S + (N - S) * j / ny, W + (E - W) * (i + 1) / nx, S + (N - S) * (j + 1) / ny) for i in range(nx) for j in range(ny)]
    found, bad = {}, 0
    with ThreadPoolExecutor(4) as ex:
        for k, (a, q) in enumerate(ex.map(cell, boxes)):
            bad += q; found.update((x['id'], x) for x in a)
            if k % 40 == 39: print(k + 1, 'of', len(boxes), 'boxes,', len(found), 'photos', flush=True)
    (ROOT / 'raw/mly/index.json').write_text(json.dumps(list(found.values()))); print('photos', len(found), 'incomplete boxes', bad)
