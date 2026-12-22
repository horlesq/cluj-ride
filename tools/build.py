# Turns raw/osm.json + raw/dem.tif into the game's map files:
#   public/data/city.json    buildings (with estimated heights and roof triangles), roads, areas,
#                            trees, street furniture, water colliders; all in local metres
#   public/data/terrain.bin  Int16 terrain heights (cm above data.terrain.min), row-major, north row first
# x points east and z points south (three.js convention); ORIGIN in tools/area.py is (0, 0).
# Usage: .venv/bin/python tools/build.py
import json, math, pathlib, re, sys, zlib
import numpy as np
import tifffile
import mapbox_earcut as earcut
from scipy import ndimage
from shapely.geometry import Polygon, MultiPolygon, LineString, Point, box
from shapely.ops import unary_union
from shapely.prepared import prep
from shapely.validation import make_valid

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
from area import BBOX, ORIGIN

OUT = ROOT / 'public' / 'data'
R = 6378137.0
LAT0, LON0 = ORIGIN
KX = R * math.cos(math.radians(LAT0)) * math.pi / 180
KZ = R * math.pi / 180
TERRAIN_STEP = 6.0


def proj(lat, lon):
    return ((lon - LON0) * KX, -(lat - LAT0) * KZ)


S, W, N, E = BBOX
XMIN, ZMAX = proj(S, W)
XMAX, ZMIN = proj(N, E)
PLAY = box(XMIN, ZMIN, XMAX, ZMAX)


def seed(i, salt=0):
    """Stable pseudo-random number in [0, 1) for an OSM id."""
    return (zlib.crc32(f'{i}:{salt}'.encode()) & 0xffffffff) / 2**32


def r2(v):
    return round(v, 2)


def flat(coords):
    out = []
    for x, z in coords:
        out += [r2(x), r2(z)]
    return out

# ---------------------------------------------------------------- terrain


def build_terrain():
    tif = tifffile.TiffFile(ROOT / 'raw' / 'dem.tif')
    dem = tif.pages[0].asarray().astype(np.float32)
    tags = {t.code: t.value for t in tif.pages[0].tags.values()}
    sx, sy = tags[33550][0], tags[33550][1]
    lon_tl, lat_tl = tags[33922][3], tags[33922][4]
    nx = int(math.ceil((XMAX - XMIN) / TERRAIN_STEP)) + 1
    nz = int(math.ceil((ZMAX - ZMIN) / TERRAIN_STEP)) + 1
    xs = XMIN + np.arange(nx) * TERRAIN_STEP
    zs = ZMIN + np.arange(nz) * TERRAIN_STEP
    X, Z = np.meshgrid(xs, zs)
    lon = LON0 + X / KX
    lat = LAT0 - Z / KZ
    col = (lon - lon_tl) / sx - 0.5
    row = (lat_tl - lat) / sy - 0.5
    h = ndimage.map_coordinates(dem, [row, col], order=1)
    # GLO-30 is a surface model: roofs and tree tops are in it. An opening (min then max filter)
    # wider than a city block removes them and keeps the valley and the hills; then smooth.
    k = int(140 / TERRAIN_STEP)
    h = ndimage.grey_opening(h, size=(k, k))
    h = ndimage.gaussian_filter(h, sigma=25 / TERRAIN_STEP)
    hmin = float(np.floor(h.min()))
    q = np.round((h - hmin) * 100).astype('<i2')
    (OUT / 'terrain.bin').write_bytes(q.tobytes())
    meta = {'x0': r2(XMIN), 'z0': r2(ZMIN), 'step': TERRAIN_STEP, 'nx': nx, 'nz': nz, 'min': hmin,
            'max': float(h.max())}
    return h, meta


class Terrain:
    def __init__(self, h, meta):
        self.h, self.m = h, meta

    def at(self, x, z):
        m = self.m
        fx = min(max((x - m['x0']) / m['step'], 0), m['nx'] - 1.001)
        fz = min(max((z - m['z0']) / m['step'], 0), m['nz'] - 1.001)
        ix, iz = int(fx), int(fz)
        tx, tz = fx - ix, fz - iz
        h = self.h
        a = h[iz, ix] * (1 - tx) + h[iz, ix + 1] * tx
        b = h[iz + 1, ix] * (1 - tx) + h[iz + 1, ix + 1] * tx
        return float(a * (1 - tz) + b * tz)

# ---------------------------------------------------------------- geometry helpers


def way_coords(el):
    return [proj(p['lat'], p['lon']) for p in el.get('geometry', []) if p]


def join_rings(parts):
    """Joins member ways (lists of points) into closed rings."""
    parts = [list(p) for p in parts if len(p) >= 2]
    rings = []
    while parts:
        cur = parts.pop(0)
        changed = True
        while cur[0] != cur[-1] and changed:
            changed = False
            for i, p in enumerate(parts):
                if p[0] == cur[-1]:
                    cur += p[1:]
                elif p[-1] == cur[-1]:
                    cur += p[::-1][1:]
                elif p[-1] == cur[0]:
                    cur = p[:-1] + cur
                elif p[0] == cur[0]:
                    cur = p[::-1][:-1] + cur
                else:
                    continue
                parts.pop(i)
                changed = True
                break
        if len(cur) >= 4 and cur[0] == cur[-1]:
            rings.append(cur)
    return rings


def element_polygon(el):
    """Polygon or MultiPolygon for a closed way or a multipolygon relation, else None."""
    if el['type'] == 'way':
        pts = way_coords(el)
        if len(pts) < 4 or el['geometry'][0] != el['geometry'][-1]:
            return None
        g = Polygon(pts)
    elif el['type'] == 'relation':
        outers = join_rings([way_coords(m) for m in el.get('members', []) if m['type'] == 'way' and m.get('role') == 'outer'])
        inners = join_rings([way_coords(m) for m in el.get('members', []) if m['type'] == 'way' and m.get('role') == 'inner'])
        if not outers:
            return None
        polys = []
        inner_polys = [Polygon(r) for r in inners]
        for o in outers:
            op = Polygon(o)
            holes = [ip.exterior.coords for ip in inner_polys if op.contains(ip.representative_point())]
            polys.append(Polygon(o, holes))
        g = MultiPolygon(polys) if len(polys) > 1 else polys[0]
    else:
        return None
    if not g.is_valid:
        g = make_valid(g)
        g = unary_union([p for p in getattr(g, 'geoms', [g]) if isinstance(p, (Polygon, MultiPolygon))])
    return g if not g.is_empty else None


def polys_of(g):
    if g is None or g.is_empty:
        return []
    if isinstance(g, Polygon):
        return [g]
    return [p for p in getattr(g, 'geoms', []) if isinstance(p, Polygon) and not p.is_empty]


def ring_list(p):
    ext = list(p.exterior.coords)[:-1]
    if not Polygon(ext).exterior.is_ccw:  # CCW in x/z (as seen from below) = clockwise seen from above
        ext = ext[::-1]
    holes = []
    for h in p.interiors:
        c = list(h.coords)[:-1]
        if Polygon(c).exterior.is_ccw:
            c = c[::-1]
        holes.append(c)
    return ext, holes


def triangulate(p):
    """earcut a shapely polygon -> (verts [(x,z)], indices)."""
    ext, holes = ring_list(p)
    verts = ext + [v for h in holes for v in h]
    ends = [len(ext)]
    for h in holes:
        ends.append(ends[-1] + len(h))
    idx = earcut.triangulate_float64(np.array(verts, dtype=np.float64), np.array(ends, dtype=np.uint32))
    return verts, [int(i) for i in idx]


def num(v):
    if v is None:
        return None
    m = re.match(r'\s*([0-9]+(?:\.[0-9]+)?)', str(v).replace(',', '.'))
    return float(m.group(1)) if m else None

# ---------------------------------------------------------------- buildings

# Historic centre (inside the old city walls, roughly): tall 19th-century plastered houses, tile roofs.
CORE = Polygon([proj(46.7746, 23.5822), proj(46.7746, 23.5965), proj(46.7712, 23.5990),
                proj(46.7655, 23.5985), proj(46.7655, 23.5815)])
CORE_P = prep(CORE)

PASTEL = ['#dcc08a', '#e8dcc0', '#d9a07e', '#e6d08f', '#c7c9a2', '#bcc6c8', '#dcaea2', '#ece6d8',
          '#d4b48c', '#e1c9a8', '#cfd3bf', '#e8c98d', '#c9a27e', '#d8cdb8']
BLOCK = ['#cfc8b8', '#c4bdae', '#d8d2c4', '#bdb8ad', '#d6c9ae', '#c9cfcf']
HOUSE = ['#ece6d8', '#e6d6b4', '#dcc59a', '#d7c3b0', '#e2d9c2', '#c9c3a6', '#e8dcc4', '#d3b9a0']
MODERN = ['#d8d8d4', '#bfc3c4', '#e3e1da', '#a9adae', '#cfc6b6']
TILE = ['#9c4a2e', '#8f432b', '#a5583a', '#874030', '#a35a3e', '#7a3b2b', '#5f4a44', '#6b6f70']
FLATROOF = ['#8c8a84', '#96938b', '#7f7d78', '#a19d93']

SMALL = {'garage', 'garages', 'shed', 'kiosk', 'carport', 'hut', 'roof', 'toilets', 'container', 'transformer_tower'}
HOUSES = {'house', 'detached', 'semidetached_house', 'terrace', 'bungalow', 'villa'}
FLATS = {'apartments', 'residential', 'dormitory'}
PUBLIC = {'university', 'school', 'hospital', 'college', 'public', 'civic', 'government', 'office',
          'commercial', 'hotel', 'kindergarten', 'train_station', 'museum', 'theatre'}
LOW_FLAT = {'retail', 'industrial', 'warehouse', 'supermarket', 'service', 'sports_hall', 'parking'}
CHURCH = {'church', 'cathedral', 'chapel', 'synagogue', 'mosque', 'temple', 'religious', 'monastery'}


def pick(lst, s):
    return lst[int(s * len(lst)) % len(lst)]


def building_shape(el, tags, poly):
    """-> dict(levels, floor, wall, kind, roof, colour, roof colour)."""
    t = tags.get('building', 'yes')
    if tags.get('building:part'):
        t = tags.get('building', 'yes')
    area = poly.area
    c = poly.centroid
    core = CORE_P.contains(c)
    s1, s2, s3, s4 = (seed(el['id'], k) for k in range(4))
    lv_tag = num(tags.get('building:levels'))
    h_tag = num(tags.get('height'))
    kind = 'core' if core else 'mid'
    fh = 3.9 if core else 3.0
    if t in SMALL:
        lv, fh, kind = 1, 3.0, 'small'
    elif t in CHURCH:
        lv, fh, kind = 4, 4.2, 'church'
    elif t in HOUSES:
        kind = 'core' if core else 'house'
        lv = 2 if core else (1 if area < 75 else (2 if s1 < 0.55 or area > 160 else 1))
    elif t in FLATS:
        if core:
            lv = 3 + (s1 < 0.4)
        elif area > 450:
            lv, kind = pick([4, 4, 8, 10, 10, 4], s1), 'block'
        else:
            lv = 3 + (s1 < 0.5)
    elif t in PUBLIC:
        lv = (3 if s1 < 0.6 else 4) + (0 if core else int(s2 * 2))
        kind = 'core' if core else 'public'
    elif t in LOW_FLAT:
        lv, fh, kind = 1 + (s1 < 0.3 and t == 'retail'), 5.0 if t in ('industrial', 'warehouse') else 4.0, 'industrial'
    elif t == 'construction':
        lv, kind = 2, 'industrial'
    else:  # building=yes and everything else
        if core:
            lv = 2 if area < 90 else (2 if s1 < 0.35 else (3 if s1 < 0.88 else 4))
        elif area < 90:
            lv, kind = 1 + (s1 < 0.45), 'house'
        elif area < 260:
            lv, kind = (2 if s1 < 0.7 else 1), 'house'
        elif area < 900:
            lv = 2 + int(s1 * 2.2)
        else:
            lv = 3 + int(s1 * 3)
    if lv_tag:
        lv = max(1, int(round(lv_tag)))
    wall = lv * fh + 0.6
    if h_tag:
        wall = max(3.0, h_tag - (num(tags.get('roof:height')) or 0))
        lv = max(1, round(wall / fh))
    # roof
    shape = tags.get('roof:shape')
    if shape:
        roof = 'flat' if shape == 'flat' else ('pyramid' if shape in ('pyramidal', 'cone', 'dome', 'onion') else 'hip')
    elif kind in ('block', 'industrial', 'small') or lv >= 5 or area > 2500:
        roof = 'flat'
    elif kind == 'public' and area > 900:
        roof = 'flat'
    else:
        roof = 'hip'
    if kind == 'core' or kind == 'church':
        col = pick(PASTEL, s2) if kind == 'core' else pick(['#e9e2d0', '#d9cfb6', '#cdbf9e'], s2)
    elif kind == 'block':
        col = pick(BLOCK, s2)
    elif kind in ('house', 'small'):
        col = pick(HOUSE, s2)
    elif kind == 'industrial':
        col = pick(MODERN, s2)
    else:
        col = pick(PASTEL + MODERN, s2)
    rcol = pick(TILE, s3) if roof != 'flat' else pick(FLATROOF, s3)
    if tags.get('building:colour', '').startswith('#'):
        col = tags['building:colour']
    if tags.get('roof:colour', '').startswith('#'):
        rcol = tags['roof:colour']
    return dict(lv=lv, fh=fh, wall=wall, kind=kind, roof=roof, col=col, rcol=rcol, core=core)


def roof_mesh(poly, roof, pitch, cap=9.0):
    """Roof triangles relative to the eaves: ([x,y,z,...], [i,...], ridge height)."""
    if roof == 'flat':
        verts, idx = triangulate(poly)
        return [c for x, z in verts for c in (r2(x), 0, r2(z))], idx, 0.0
    if roof == 'pyramid':
        ext, _ = ring_list(poly)
        c = poly.centroid
        rad = math.sqrt(poly.area / math.pi)
        rh = rad * 1.6
        v = [c for x, z in ext for c in (r2(x), 0, r2(z))] + [r2(c.x), r2(rh), r2(c.y)]
        n = len(ext)
        idx = []
        for i in range(n):
            idx += [i, (i + 1) % n, n]
        return v, idx, rh
    # hip: shrink the footprint until it almost disappears and slope up to it
    mrr = poly.minimum_rotated_rectangle
    xs = list(mrr.exterior.coords)
    short = min(math.dist(xs[0], xs[1]), math.dist(xs[1], xs[2]))
    d = short / 2
    inset = None
    for f in (0.97, 0.88, 0.75, 0.6, 0.45, 0.3):
        g = poly.buffer(-d * f, join_style=2, mitre_limit=4)
        if not g.is_empty and g.area > 0.4:
            inset, d = g, d * f
            break
    if inset is None:
        return roof_mesh(poly, 'flat', pitch)
    inset = inset.simplify(0.05)
    rh = min(d * math.tan(pitch), cap)
    band = poly.difference(inset)
    edge = inset.boundary
    v, idx = [], []
    for part in polys_of(band.buffer(0)):
        if part.area < 0.05:
            continue
        pv, pi = triangulate(part)
        base = len(v) // 3
        for x, z in pv:
            y = rh if edge.distance(Point(x, z)) < 0.02 else 0
            v += [r2(x), r2(y), r2(z)]
        idx += [base + i for i in pi]
    for part in polys_of(inset):
        pv, pi = triangulate(part)
        base = len(v) // 3
        for x, z in pv:
            v += [r2(x), r2(rh), r2(z)]
        idx += [base + i for i in pi]
    return v, idx, rh

# Hand-checked landmarks, by OSM id: wall height, roof pitch/cap, and extra parts drawn by src/landmarks.js.
LANDMARKS = {
    # St. Michael's: Gothic hall church, neo-Gothic tower (1837-1862, 76 m + cross) on the north side
    12141980: dict(wall=19.0, pitch=56, cap=17.0, kind='church',
                   extra=[dict(type='gothic_tower', x=0.0, z=-31.0, w=11.0, h=50.0, top=80.0)]),
}

# ---------------------------------------------------------------- roads

ROAD_W = {'motorway': 14, 'trunk': 14, 'primary': 13, 'primary_link': 8, 'secondary': 11, 'secondary_link': 7,
          'tertiary': 9, 'tertiary_link': 6, 'residential': 7, 'living_street': 6, 'unclassified': 7,
          'service': 4.5, 'pedestrian': 6, 'footway': 2.6, 'path': 2.0, 'cycleway': 2.4, 'steps': 2.6,
          'track': 3, 'bridleway': 2}


def road_info(tags):
    t = tags['highway']
    if t not in ROAD_W or tags.get('area') == 'yes' or tags.get('tunnel') in ('yes', 'building_passage'):
        return None
    w = ROAD_W[t]
    lanes = num(tags.get('lanes'))
    if num(tags.get('width')):
        w = num(tags.get('width'))
    elif lanes and t not in ('footway', 'path', 'cycleway', 'steps', 'pedestrian'):
        w = max(lanes * 3.2 + (1.5 if t in ('primary', 'secondary') else 0.6), 5)
    if t == 'service' and tags.get('service') in ('parking_aisle', 'driveway', 'alley'):
        w = 3.6
    cyc = 0
    for side, bit in (('right', 1), ('left', 2), ('both', 3)):
        if tags.get('cycleway:' + side) in ('lane', 'track', 'opposite_lane'):
            cyc |= bit
    if tags.get('cycleway') in ('lane', 'track', 'opposite_lane'):
        cyc = 3
    surf = tags.get('surface', '')
    s = 'cobble' if surf in ('sett', 'cobblestone', 'unhewn_cobblestone') else (
        'paving' if surf in ('paving_stones', 'concrete:plates', 'bricks') else (
            'dirt' if surf in ('dirt', 'ground', 'gravel', 'fine_gravel', 'grass', 'unpaved', 'compacted') else ''))
    return dict(t=t, w=round(w, 1), cyc=cyc, s=s, ow=tags.get('oneway') == 'yes', lanes=int(lanes or 0))

# ---------------------------------------------------------------- areas


def area_kind(tags):
    g = lambda k: tags.get(k)
    if g('natural') == 'water' or g('waterway') in ('riverbank', 'dock') or g('landuse') in ('reservoir', 'basin'):
        return 'water'
    if g('leisure') == 'pitch' or g('leisure') == 'track':
        return 'pitch'
    if g('leisure') == 'playground':
        return 'playground'
    if g('natural') in ('wood', 'scrub') or g('landuse') == 'forest':
        return 'wood'
    if g('leisure') in ('park', 'garden', 'dog_park') or g('landuse') in (
            'grass', 'meadow', 'village_green', 'recreation_ground', 'cemetery', 'allotments', 'orchard',
            'flowerbed') or g('natural') in ('grassland', 'heath') or g('amenity') == 'grave_yard':
        return 'grass' if g('leisure') not in ('park',) else 'park'
    if g('place') == 'square':
        return 'square'
    if (g('highway') in ('pedestrian', 'footway') and (g('area') == 'yes' or g('type') == 'multipolygon')) or g(
            'area:highway') in ('pedestrian', 'footway') or g('amenity') == 'marketplace':
        return 'plaza'
    if g('amenity') in ('parking',) or g('area:highway') in ('primary', 'secondary', 'tertiary', 'residential', 'service'):
        return 'asphalt'
    if g('landuse') in ('construction', 'brownfield'):
        return 'dirt'
    return None

# ---------------------------------------------------------------- main


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    els = json.loads((ROOT / 'raw' / 'osm.json').read_text())['elements']
    hgrid, tmeta = build_terrain()
    ter = Terrain(hgrid, tmeta)
    print('terrain', tmeta['nx'], 'x', tmeta['nz'], 'min', tmeta['min'], 'max', round(tmeta['max'], 1))

    node_way = {}
    for el in els:
        if el['type'] == 'way' and 'highway' in el.get('tags', {}):
            for i, nid in enumerate(el.get('nodes', [])):
                node_way.setdefault(nid, (el, i))

    buildings, roads, areas, landmarks = [], [], [], []
    bpolys = []
    bridges = []
    stats = {'roof': {}, 'kind': {}}
    play_big = PLAY.buffer(60)
    for el in els:
        tags = el.get('tags', {})
        if not tags:
            continue
        if 'building' in tags and tags.get('building') not in ('no',) and el['type'] in ('way', 'relation') \
                and not tags.get('building:part'):
            g = element_polygon(el)
            for p in polys_of(g):
                p = p.simplify(0.2, preserve_topology=True)
                if p.area < 8 or not play_big.intersects(p):
                    continue
                p = polys_of(p.buffer(0))
                if not p:
                    continue
                p = max(p, key=lambda q: q.area)
                sh = building_shape(el, tags, p)
                pitch = math.radians(38 if sh['kind'] in ('core', 'church') else 30)
                cap = 9.0
                lm = LANDMARKS.get(el['id'])
                if lm:
                    sh.update(wall=lm['wall'], kind=lm['kind'], roof='hip', lv=max(1, round(lm['wall'] / sh['fh'])))
                    pitch, cap = math.radians(lm['pitch']), lm['cap']
                    for ex in lm.get('extra', []):
                        landmarks.append(dict(ex, y=ter.at(ex['x'], ex['z'])))
                try:
                    rv, ri, rh = roof_mesh(p, sh['roof'], pitch, cap)
                except Exception as e:  # odd footprints: fall back to a flat roof
                    rv, ri, rh = roof_mesh(p, 'flat', pitch)
                ext, holes = ring_list(p)
                pts = list(p.exterior.coords)
                ys = [ter.at(x, z) for x, z in pts]
                buildings.append({
                    'id': el['id'], 'o': flat(ext), 'h': [flat(hh) for hh in holes],
                    'y': r2(min(ys)), 'yt': r2(sum(ys) / len(ys)), 'wh': r2(sh['wall']), 'lv': sh['lv'],
                    'fh': sh['fh'], 'k': sh['kind'], 'c': sh['col'], 'rc': sh['rcol'], 'r': sh['roof'],
                    'rv': rv, 'ri': ri, 'n': tags.get('name', '')})
                bpolys.append(p)
                stats['roof'][sh['roof']] = stats['roof'].get(sh['roof'], 0) + 1
                stats['kind'][sh['kind']] = stats['kind'].get(sh['kind'], 0) + 1
            continue
        if el['type'] == 'way' and 'highway' in tags:
            info = road_info(tags)
            pts = way_coords(el)
            if info and len(pts) >= 2 and play_big.intersects(LineString(pts)):
                r = {'p': flat(pts), 'w': info['w'], 't': info['t'], 'n': tags.get('name', ''),
                     'c': info['cyc'], 's': info['s'], 'o': int(info['ow']), 'l': info['lanes']}
                if tags.get('bridge') and tags['bridge'] != 'no':
                    y0, y1 = ter.at(*pts[0]), ter.at(*pts[-1])
                    r['b'] = [r2(y0), r2(y1)]
                    bridges.append(LineString(pts).buffer(info['w'] / 2 + 1.5))
                if tags.get('layer'):
                    r['ly'] = int(num(tags['layer']) or 0)
                roads.append(r)
        if el['type'] == 'way' and tags.get('railway') == 'tram':
            pts = way_coords(el)
            if len(pts) >= 2:
                roads.append({'p': flat(pts), 'w': 1.435, 't': 'tram', 'n': '', 'c': 0, 's': '', 'o': 0, 'l': 0})
        k = area_kind(tags)
        if k and el['type'] in ('way', 'relation'):
            g = element_polygon(el)
            if g is not None:
                g = g.intersection(play_big)
                for p in polys_of(g):
                    p = p.simplify(0.3, preserve_topology=True)
                    if p.area < 4:
                        continue
                    ext, holes = ring_list(p)
                    a = {'k': k, 'o': flat(ext), 'h': [flat(h) for h in holes]}
                    if k == 'water':
                        ys = sorted(ter.at(x, z) for x, z in list(p.exterior.coords)[::3] + [(p.centroid.x, p.centroid.y)])
                        a['y'] = r2(ys[len(ys) // 10] - 0.6)
                    areas.append(a)

    # drop duplicate footprints (a way and a relation for the same building, or two overlapping
    # outlines): identical walls z-fight. Keep the bigger outline.
    from shapely.strtree import STRtree
    tree = STRtree(bpolys)
    order = sorted(range(len(buildings)), key=lambda i: -bpolys[i].area)
    kept = set()
    for i in order:
        p = bpolys[i]
        dup = any(j in kept and p.intersection(bpolys[j]).area > 0.8 * min(p.area, bpolys[j].area)
                  for j in tree.query(p))
        if not dup:
            kept.add(i)
    print('duplicates dropped', len(buildings) - len(kept))
    buildings = [buildings[i] for i in sorted(kept)]
    bpolys = [bpolys[i] for i in sorted(kept)]

    # water you cannot ride into: water minus bridges
    water = unary_union([Polygon(list(zip(a['o'][::2], a['o'][1::2]))) for a in areas if a['k'] == 'water'])
    wcol = water.difference(unary_union(bridges)) if bridges else water
    water_coll = []
    for p in polys_of(wcol.buffer(-1.0)):
        p = p.simplify(0.8)
        if p.area > 10:
            ext, holes = ring_list(p)
            water_coll.append({'o': flat(ext), 'h': [flat(h) for h in holes]})

    # trees: mapped trees + tree rows + scattered trees in parks and woods
    bunion = prep(unary_union(bpolys).buffer(2.5))
    paths = prep(unary_union([LineString(list(zip(r['p'][::2], r['p'][1::2]))).buffer(r['w'] / 2 + 1.2)
                              for r in roads]))
    trees = []
    for el in els:
        tags = el.get('tags', {})
        if el['type'] == 'node' and tags.get('natural') == 'tree':
            x, z = proj(el['lat'], el['lon'])
            if PLAY.contains(Point(x, z)):
                trees.append([r2(x), r2(z), round(0.8 + seed(el['id']) * 0.5, 2), 0])
        elif el['type'] == 'way' and tags.get('natural') == 'tree_row':
            line = LineString(way_coords(el))
            n = max(1, int(line.length / 8))
            for i in range(n + 1):
                pt = line.interpolate(i / n, normalized=True)
                trees.append([r2(pt.x), r2(pt.y), round(0.75 + seed(el['id'], i) * 0.4, 2), 0])
    rng = np.random.default_rng(7)
    occupied = [Point(t[0], t[1]).buffer(4) for t in trees]
    taken = prep(unary_union(occupied)) if occupied else None
    for a in areas:
        if a['k'] not in ('park', 'wood', 'grass'):
            continue
        p = Polygon(list(zip(a['o'][::2], a['o'][1::2])), [list(zip(h[::2], h[1::2])) for h in a['h']])
        if not p.is_valid:
            p = p.buffer(0)
        spacing = {'park': 11, 'wood': 7, 'grass': 26}[a['k']]
        if p.area < spacing * spacing * 1.5:
            continue
        pp = prep(p)
        minx, minz, maxx, maxz = p.bounds
        for x in np.arange(minx, maxx, spacing):
            for z in np.arange(minz, maxz, spacing):
                jx, jz = x + rng.uniform(-0.45, 0.45) * spacing, z + rng.uniform(-0.45, 0.45) * spacing
                pt = Point(jx, jz)
                if not pp.contains(pt) or bunion.contains(pt) or paths.contains(pt) or (taken and taken.contains(pt)):
                    continue
                if a['k'] == 'grass' and rng.random() < 0.5:
                    continue
                kind = 1 if (a['k'] == 'wood' and rng.random() < 0.3) else 0
                trees.append([r2(jx), r2(jz), round(0.8 + rng.random() * 0.7, 2), kind])

    # street furniture and points of interest
    props = {'bench': [], 'lamp': [], 'crossing': [], 'signal': [], 'art': [], 'stop': [], 'bin': [], 'bikepark': [],
             'shop': []}
    for el in els:
        if el['type'] != 'node':
            continue
        tags = el.get('tags', {})
        x, z = proj(el['lat'], el['lon'])
        if not PLAY.contains(Point(x, z)):
            continue
        hw, am = tags.get('highway'), tags.get('amenity')
        ang = 0.0
        if el['id'] in node_way:
            w, i = node_way[el['id']]
            pts = way_coords(w)
            a, b = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]
            ang = math.atan2(b[1] - a[1], b[0] - a[0])
        if hw == 'crossing' and el['id'] in node_way and node_way[el['id']][0]['tags']['highway'] not in ('footway', 'path', 'cycleway', 'steps', 'pedestrian'):
            info = road_info(node_way[el['id']][0]['tags'])
            props['crossing'].append([r2(x), r2(z), round(ang, 3), info['w'] if info else 7])
        elif hw == 'traffic_signals':
            props['signal'].append([r2(x), r2(z), round(ang, 3)])
        elif hw == 'street_lamp':
            props['lamp'].append([r2(x), r2(z)])
        elif hw == 'bus_stop' or tags.get('railway') == 'tram_stop':
            props['stop'].append([r2(x), r2(z), tags.get('name', '')])
        elif am == 'bench':
            props['bench'].append([r2(x), r2(z), round(seed(el['id']) * 6.28, 2)])
        elif am == 'waste_basket':
            props['bin'].append([r2(x), r2(z)])
        elif am == 'bicycle_parking':
            props['bikepark'].append([r2(x), r2(z)])
        elif tags.get('tourism') == 'artwork' or tags.get('historic') in ('memorial', 'monument'):
            props['art'].append([r2(x), r2(z), tags.get('name', ''), tags.get('artwork_type', tags.get('memorial', ''))])
        if tags.get('name') and (tags.get('shop') or am in ('restaurant', 'cafe', 'bar', 'pub', 'fast_food', 'pharmacy', 'bank', 'ice_cream')):
            props['shop'].append([r2(x), r2(z), tags['name'][:28], tags.get('shop') or am])

    city = {
        'about': 'Cluj-Napoca city centre. Map data (c) OpenStreetMap contributors, ODbL. Elevation: Copernicus GLO-30.',
        'origin': ORIGIN, 'bounds': [r2(XMIN), r2(ZMIN), r2(XMAX), r2(ZMAX)], 'terrain': tmeta,
        'core': flat(ring_list(CORE)[0]), 'landmarks': landmarks,
        'buildings': buildings, 'roads': roads, 'areas': areas, 'water': water_coll, 'trees': trees, 'props': props,
    }
    (OUT / 'city.json').write_text(json.dumps(city, separators=(',', ':'), ensure_ascii=False))
    print('buildings', len(buildings), stats, 'roads', len(roads), 'areas', len(areas), 'trees', len(trees),
          {k: len(v) for k, v in props.items()}, 'water colliders', len(water_coll))
    print('city.json', round((OUT / 'city.json').stat().st_size / 1e6, 2), 'MB')


if __name__ == '__main__':
    main()
