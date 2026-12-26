# Downloads the raw data for the playable area into raw/ (not committed), all of it open:
#   raw/osm.json    every tagged node, every way and multipolygon in the box, cut out of Geofabrik's daily OpenStreetMap file (ODbL)
#   raw/gedtm.npz   GEDTM30 bare-ground heights (OpenLandMap, CC BY 4.0), also for the hills around the city
#   raw/dem.tif     Copernicus GLO-30 surface heights (only used to guess building heights)
# The canopy height tiles (Meta & WRI, CC BY 4.0) are listed in tools/trees_from_canopy.py.
# Usage: .venv/bin/python tools/fetch.py   (needs docker on the server in host.env for osmium-tool)
import json, pathlib, subprocess, sys, urllib.request
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parent.parent; RAW = ROOT / 'raw'; sys.path.insert(0, str(ROOT / 'tools'))
from area import BBOX
UA = {'User-Agent': 'cluj-ride-map-build'}; S, W, N, E = BBOX
FILES = {'romania.osm.pbf': 'https://download.geofabrik.de/europe/romania-latest.osm.pbf',
         'dem.tif': 'https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_N46_00_E023_00_DEM/Copernicus_DSM_COG_10_N46_00_E023_00_DEM.tif'}
GEDTM = 'https://s3.opengeohub.org/global/edtm/gedtm_rf_m_30m_s_20060101_20151231_go_epsg.4326.3855_v20250611.tif'


def get(name, url):
    f = RAW / name
    if f.exists(): return
    print('downloading', name, flush=True); t = f.with_suffix('.part')
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r, open(t, 'wb') as o:
        while b := r.read(1 << 20): o.write(b)
    t.rename(f)


def osm():
    """osmium-tool cuts the box out, pyosmium turns it into the same JSON the Overpass API gives (geometry inline)."""
    from host import HOST, REPO
    m = .002; host = REPO + '/raw'
    subprocess.run(['ssh', HOST, f"docker run --rm --name cluj-osmium -v {host}:/w debian:trixie-slim sh -c 'apt-get -qq update >/dev/null && apt-get -qq install -y osmium-tool >/dev/null 2>&1 && osmium extract -b {W - m},{S - m},{E + m},{N + m} -s smart --overwrite -o /w/city.osm.pbf /w/romania.osm.pbf'"], check=True)
    import osmium
    loc, ways, els = {}, {}, []; hit = lambda la, lo: S <= la <= N and W <= lo <= E
    for o in osmium.FileProcessor(str(RAW / 'city.osm.pbf')):
        t = dict(o.tags)
        if o.is_node():
            loc[o.id] = (round(o.lat, 7), round(o.lon, 7))
            if t and hit(o.lat, o.lon): els.append(dict(type='node', id=o.id, lat=loc[o.id][0], lon=loc[o.id][1], tags=t))
        elif o.is_way():
            ns = [n.ref for n in o.nodes if n.ref in loc]; g = ways[o.id] = [dict(lat=loc[n][0], lon=loc[n][1]) for n in ns]
            if t and any(hit(p['lat'], p['lon']) for p in g): els.append(dict(type='way', id=o.id, nodes=ns, geometry=g, tags=t))
        elif o.is_relation() and t.get('type') in ('multipolygon', 'building'):
            mem = [dict(type='way', ref=x.ref, role=x.role, geometry=ways[x.ref]) for x in o.members if x.type == 'w' and x.ref in ways]
            if any(hit(p['lat'], p['lon']) for x in mem for p in x['geometry']): els.append(dict(type='relation', id=o.id, members=mem, tags=t))
    (RAW / 'osm.json').write_text(json.dumps({'elements': els})); print('elements', len(els))


def heights():
    import rasterio
    from rasterio.windows import from_bounds
    m = .12
    with rasterio.open(GEDTM) as d: w = from_bounds(W - m, S - m, E + m, N + m, d.transform); np.savez(RAW / 'gedtm.npz', a=d.read(1, window=w), t=np.array(d.window_transform(w))[:6])


if __name__ == '__main__':
    RAW.mkdir(exist_ok=True); [get(k, v) for k, v in FILES.items()]; osm()
    if not (RAW / 'gedtm.npz').exists(): heights()
