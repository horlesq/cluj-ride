# Downloads the raw map data for the playable area into raw/ (not committed).
#   raw/osm.json  every tagged node, every way and multipolygon in the box (Overpass, ODbL)
#   raw/dem.tif   Copernicus GLO-30 elevation tile N46 E023 (AWS open data)
# Usage: .venv/bin/python tools/fetch.py
import json, pathlib, sys, time, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / 'raw'
sys.path.insert(0, str(ROOT / 'tools'))
from area import BBOX  # (south, west, north, east)

ENDPOINTS = ['https://overpass.kumi.systems/api/interpreter',
             'https://overpass.private.coffee/api/interpreter',
             'https://overpass-api.de/api/interpreter']
UA = {'User-Agent': 'cluj-ride/0.1 (one-off map download)'}
DEM_URL = ('https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_N46_00_E023_00_DEM/'
           'Copernicus_DSM_COG_10_N46_00_E023_00_DEM.tif')


def overpass(query):
    for url in ENDPOINTS:
        for attempt in range(2):
            try:
                req = urllib.request.Request(url, data=urllib.parse.urlencode({'data': query}).encode(), headers=UA)
                with urllib.request.urlopen(req, timeout=300) as r:
                    body = json.load(r)
                if 'remark' in body and 'error' in body['remark'].lower():
                    raise RuntimeError(body['remark'][:200])
                print('overpass ok from', url.split('/')[2], file=sys.stderr)
                return body
            except Exception as e:
                print('overpass', url.split('/')[2], 'failed:', e, file=sys.stderr)
                time.sleep(5)
    raise SystemExit('all Overpass servers failed')


def main():
    RAW.mkdir(exist_ok=True)
    s, w, n, e = BBOX
    b = f'{s},{w},{n},{e}'
    q = f"""[out:json][timeout:240];
(
  node({b})(if:count_tags() > 0);
  way({b});
  relation({b})[type=multipolygon];
  relation({b})[type=building];
);
out body geom;"""
    data = overpass(q)
    (RAW / 'osm.json').write_text(json.dumps(data))
    print('elements', len(data['elements']))
    dem = RAW / 'dem.tif'
    if not dem.exists():
        with urllib.request.urlopen(urllib.request.Request(DEM_URL, headers=UA), timeout=300) as r:
            dem.write_bytes(r.read())
    print('dem bytes', dem.stat().st_size)


if __name__ == '__main__':
    main()
