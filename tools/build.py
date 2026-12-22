# Turns raw/osm.json + raw/dem.tif into the game's map files:
#   public/data/city.json    buildings (with estimated heights and roof triangles), roads, areas,
#                            trees, street furniture, water colliders; all in local metres
#   public/data/terrain.bin  Int16 terrain heights (cm above data.terrain.min), row-major, north row first
# x points east and z points south (three.js convention); ORIGIN in tools/area.py is (0, 0).
# Usage: .venv/bin/python tools/build.py
import gzip, json, math, pathlib, re, sys, zlib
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
TERRAIN_STEP = 5.0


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

# Hand-checked landmarks, by OSM id. "model" replaces the generated building with a Blender model (tools/blender/props.py).
LANDMARKS = {
    12141980: dict(wall=17.5, tan=1.45, kind='church', extra=[('st_michael_tower', 0.0, -31.0, 0.0, 1.0)]),   # St. Michael's
    202370084: dict(model='cathedral', front=(-1, .25)),      # Orthodox cathedral, portico to the west
    202370085: dict(wall=17.0, flat=True, kind='public', front_model='theatre', front=(-.35, -1)),   # National Theatre
    16837461: dict(wall=9.0, kind='stone'),                   # Tailors' Bastion
}
# churches that get the generic Baroque tower: id -> (scale, number of towers)
TOWERS = {202294672: (.62, 1), 202393309: (.95, 2), 202393354: (.95, 1), 207480864: (1.0, 1), 237812560: (.9, 1)}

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


def facing(p, want):
    """Local frame of a footprint: centre, unit axis pointing to the end that looks most towards `want`, length, width."""
    q = list(p.minimum_rotated_rectangle.exterior.coords); best = None
    for a, b in ((0, 1), (1, 2)):
        dx, dz = q[b][0] - q[a][0], q[b][1] - q[a][1]; L = math.hypot(dx, dz); W = math.dist(q[(a + 1) % 4], q[(b + 1) % 4])
        for s in (1, -1):
            d = (s * dx / L * want[0] + s * dz / L * want[1]) / math.hypot(*want)
            if best is None or d > best[0]: best = (d, s * dx / L, s * dz / L, L, W)
    c = p.minimum_rotated_rectangle.centroid; return c.x, c.y, best[1], best[2], best[3], best[4]


def main():
    import city as C
    import shapely
    from shapely.strtree import STRtree
    OUT.mkdir(parents=True, exist_ok=True)
    els = json.loads((ROOT / 'raw' / 'osm.json').read_text())['elements']
    h0, tm = build_terrain()
    play_big = PLAY.buffer(60)
    CAR = {'primary', 'primary_link', 'secondary', 'secondary_link', 'tertiary', 'tertiary_link', 'residential', 'living_street', 'unclassified', 'service', 'motorway', 'trunk'}
    # ---- water first: it shapes the terrain
    areas = []
    for el in els:
        tags = el.get('tags') or {}
        k = area_kind(tags) if el['type'] != 'node' else None
        if not k or tags.get('building') or tags.get('tunnel') == 'culvert': continue
        g = element_polygon(el)
        if g is None: continue
        for p in polys_of(g.intersection(play_big)):
            p = p.simplify(0.25, preserve_topology=True)
            if p.area >= 4: areas.append((k, p))
    water = [p for k, p in areas if k == 'water']
    h, level = C.carve(h0, tm, water)
    dry = ~shapely.contains_xy(shapely.union_all(water).buffer(6), *np.meshgrid(tm['x0'] + np.arange(tm['nx']) * tm['step'], tm['z0'] + np.arange(tm['nz']) * tm['step']))
    hb = ndimage.gaussian_filter(np.where(dry, h, 0), 5) / np.maximum(ndimage.gaussian_filter(dry.astype(float), 5), 1e-6); hb = np.where(dry, h, hb)
    tm['min'] = float(np.floor(h.min())); tm['max'] = float(h.max()); q = np.round((h - tm['min']) * 100).astype('<i2'); h = q / 100. + tm['min']; (OUT / 'terrain.bin').write_bytes(gzip.compress(q.tobytes(), 9))
    ter = Terrain(h, tm); tb = Terrain(hb, tm); dr = C.Drape(h, tm); print('terrain', tm)
    # ---- buildings
    B = []
    for el in els:
        tags = el.get('tags') or {}
        if 'building' not in tags or tags['building'] == 'no' or el['type'] == 'node' or tags.get('building:part'): continue
        for p in polys_of(element_polygon(el)):
            p = p.simplify(0.2, preserve_topology=True)
            if p.area < 8 or not play_big.intersects(p): continue
            p = max(polys_of(p.buffer(0)) or [None], key=lambda q: q.area if q else 0)
            if p: B.append((el, tags, p))
    tree = STRtree([b[2] for b in B]); kept = set(); swapped = 0
    for i in sorted(range(len(B)), key=lambda i: -B[i][2].area):
        p = B[i][2]
        dup = [j for j in tree.query(p) if j in kept and p.intersection(B[j][2]).area > .8 * min(p.area, B[j][2].area)]
        if not dup: kept.add(i)
        elif len(dup) == 1 and p.interiors and not B[dup[0]][2].interiors and Polygon(p.exterior).area > .8 * B[dup[0]][2].area: kept.discard(dup[0]); kept.add(i); swapped += 1   # mapped twice: keep the version with the courtyard
    print('courtyards restored', swapped); B = [B[i] for i in sorted(kept)]; bp = [b[2] for b in B]; tree = STRtree(bp)
    # ---- roads
    roads, graph_w = [], []
    for el in els:
        tags = el.get('tags') or {}
        if el['type'] != 'way': continue
        if tags.get('railway') == 'tram' and len(el['geometry']) > 1: roads.append({'p': flat(way_coords(el)), 'w': 1.435, 't': 'tram', 'n': '', 'c': 0, 's': '', 'o': 0, 'l': 0}); continue
        if 'highway' not in tags: continue
        info = road_info(tags); pts = way_coords(el)
        if not info or len(pts) < 2 or not play_big.intersects(LineString(pts)): continue
        r = {'p': flat(pts), 'w': info['w'], 't': info['t'], 'n': tags.get('name', ''), 'c': info['cyc'], 's': info['s'], 'o': int(info['ow']), 'l': info['lanes'], '_id': el['id'], '_nodes': el['nodes']}
        if tags.get('trolley_wire') == 'yes': r['tw'] = 1
        if tags.get('bridge', 'no') != 'no': r['b'] = [r2(tb.at(*pts[0])), r2(tb.at(*pts[-1]))]
        if num(tags.get('layer')) and not r.get('b'): r['ly'] = int(num(tags['layer']))
        roads.append(r)
    core = CORE; surf, road_p, raised = C.streets(roads, areas, bp, water, PLAY, CAR, core)
    chunks, covered = C.ground_mesh(surf, road_p, raised, dr, PLAY)
    # water surface, following the valley
    wt = unary_union(water).buffer(.8).intersection(PLAY); P, T = C.Drape(level, tm).cells(wt, None); y = C.Drape(level, tm).y(P, T); W3 = np.concatenate([P[..., :1], y[..., None], P[..., 1:]], -1).reshape(-1, 3); W3 = W3.reshape(-1, 3, 3); nn = np.cross(W3[:, 1] - W3[:, 0], W3[:, 2] - W3[:, 0]); fl = nn[:, 1] < 0; W3[fl] = W3[fl][:, [0, 2, 1]]
    C.pack(OUT / 'ground.bin', chunks + [dict(water=1, p=W3.astype('<f4').ravel())], dict(layers=C.LAYERS, covered=''.join('1' if c else '0' for c in covered.ravel()) if False else None))
    (OUT / 'covered.bin').write_bytes(np.packbits(covered.ravel()).tobytes())
    # ---- building records: heights, facade edges, roofs
    street = unary_union([road_p, raised.intersection(core.buffer(60))]); shapely.prepare(street); out, jobs, landmarks, solids = [], [], [], []
    stats = {}
    for (el, tags, p) in B:
        sh = building_shape(el, tags, p); lm = LANDMARKS.get(el['id'], {}); cx, cz = p.centroid.x, p.centroid.y
        if lm.get('wall'): sh.update(wall=lm['wall'], kind=lm['kind'], roof='flat' if lm.get('flat') else 'hip', lv=max(1, round(lm['wall'] / sh['fh'])))
        if lm.get('kind') == 'stone': sh.update(col='#b9ab90')
        pts = list(p.exterior.coords); ys = [ter.at(x, z) for x, z in pts]
        for n, x, z, rot, k in lm.get('extra', []): landmarks.append(dict(m=n, x=x, z=z, y=r2(ter.at(x, z)), r=rot, k=k, c=5.6))
        if lm.get('model'):
            x, z, dx, dz, L, W = facing(p, lm['front']); landmarks.append(dict(m=lm['model'], x=r2(x), z=r2(z), y=r2(max(ys) - .4), r=round(math.atan2(dx, dz), 4), k=round(min(L / 46, W / 24) * 1.02, 3))); solids.append((p, max(ys) + 18)); out.append(dict(id=el['id'], hide=1, o=flat(ring_list(p)[0]), h=[], y=r2(min(ys)), yt=r2(max(ys)), wh=18, k='church')); jobs.append(None); continue
        if lm.get('front_model'):
            x, z, dx, dz, L, W = facing(p, lm['front']); landmarks.append(dict(m=lm['front_model'], x=r2(x + dx * (L / 2 + .7)), z=r2(z + dz * (L / 2 + .7)), y=r2(ter.at(x + dx * L / 2, z + dz * L / 2)), r=round(math.atan2(dx, dz), 4), k=round(W / 34.5, 3), front=1))
        if el['id'] in TOWERS:
            k, n = TOWERS[el['id']]; r0 = min((r for r in roads if r['t'] in CAR | {'pedestrian'}), key=lambda r: LineString(list(zip(r['p'][::2], r['p'][1::2]))).distance(p)); q = LineString(list(zip(r0['p'][::2], r0['p'][1::2]))); q = q.interpolate(q.project(Point(cx, cz))); x, z, dx, dz, L, W = facing(p, (q.x - cx, q.y - cz)); f = L / 2 - 3.6 * k
            if W > L: pass
            for sgn in ((0,) if n == 1 else (1, -1)): o = sgn * (W / 2 - 3.7 * k); tx, tz = x + dx * f - dz * o, z + dz * f + dx * o; landmarks.append(dict(m='church_tower', x=r2(tx), z=r2(tz), y=r2(ter.at(tx, tz)), r=round(math.atan2(dx, dz), 4), k=k, c=3.7 * k))
        ext, holes = ring_list(p); fl = []
        for ring in [ext, *holes]:
            e = ''
            for a, b in zip(ring, ring[1:] + ring[:1]):
                dx, dz = b[0] - a[0], b[1] - a[1]; L = math.hypot(dx, dz) or 1; mx, mz = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2; nx, nz = dz / L, -dx / L; pt = Point(mx + nx * .5, mz + nz * .5)
                party = any(bp[j] is not p and bp[j].contains(pt) for j in tree.query(pt)); e += '2' if party else '0' if street.distance(Point(mx + nx, mz + nz)) < 9 else '1'
            fl.append(e)
        yt = sum(ys) / len(ys); rec = dict(id=el['id'], o=flat(ext), h=[flat(x) for x in holes], y=r2(min(ys)), yt=r2(yt), wh=r2(sh['wall']), lv=sh['lv'], fh=sh['fh'], k=sh['kind'], c=sh['col'], rc=sh['rcol'], e=fl)
        if tags.get('name'): rec['n'] = tags['name']
        roof = sh['roof']; tan = lm.get('tan') or {'core': .72, 'church': 1.0, 'house': .62, 'mid': .6}.get(sh['kind'], .55); short = min(facing(p, (1, 0))[4:])
        if roof == 'hip': tan = min(tan, 11 / max(short / 2, 1)) if not lm.get('tan') else tan; s = p.simplify(.35); s = s if s.is_valid and s.geom_type == 'Polygon' and len(s.exterior.coords) > 3 else p; e2, h2 = ring_list(s); jobs.append([round(tan, 3), sh['kind'] in ('house', 'core', 'mid', 'church') and seed(el['id'], 9) < (.75 if sh['kind'] != 'core' else .5), flat(e2) if Polygon(e2).exterior.is_ccw else flat(e2[::-1]), [flat(x if not Polygon(x).exterior.is_ccw else x[::-1]) for x in h2]]); rec['t'] = round(tan, 3)
        else: jobs.append(None); rec['f'] = 1 if roof == 'flat' else 2
        solids.append((p, yt + sh['wall'] + (short / 4 * tan if roof == 'hip' else 0))); out.append(rec); stats[sh['kind']] = stats.get(sh['kind'], 0) + 1
    R = C.roofs([j for j in jobs if j]); it = iter(R); verts, faces, gab, off = [], [], [], []
    for rec, j in zip(out, jobs):
        r = next(it) if j else None
        if j and r is None: rec['f'] = 1; rec.pop('t')
        if not r:
            if rec.get('hide'): rec['ri'] = [0, 0, 0, 0]; off.append(0); continue
            p = Polygon(list(zip(rec['o'][::2], rec['o'][1::2])), [list(zip(x[::2], x[1::2])) for x in rec['h']]); v, ix = triangulate(p); r = dict(v=[c for x, z in v for c in (x, z, 0)], f=[ix[i:i + 3] for i in range(0, len(ix), 3)], g=[])
        v0, f0 = len(verts) // 3, len(faces); ox, oz = rec['o'][0], rec['o'][1]; V = r['v']; verts += [c for i in range(0, len(V), 3) for c in (round((V[i] - ox) * 50), round((V[i + 1] - oz) * 50), round(V[i + 2] * 100))]
        for f in r['f']:
            if len(f) == 3: faces += f
            else:
                # triangulate the (possibly concave) roof face in plan
                a = np.array([[V[k * 3], V[k * 3 + 1]] for k in f]); ix = earcut.triangulate_float64(a, np.array([len(f)], np.uint32)); faces += [f[int(k)] for k in ix]
        n = len(faces) - f0
        for f in r['g']: faces += f
        rec['ri'] = [v0, f0, n, len(faces) - f0 - n]
    C.pack(OUT / 'roofs.bin', [dict(v=np.array(verts, '<i2'), f=np.array(faces, '<u2'))], {}); print('buildings', len(out), stats, 'landmarks', [(l['m'], l['x'], l['z'], l['k']) for l in landmarks])
    # ---- trees
    bun = unary_union(bp).buffer(2.2); shapely.prepare(bun); hard = unary_union([road_p, unary_union([LineString(list(zip(r['p'][::2], r['p'][1::2]))).buffer(r['w'] / 2 + .6) for r in roads if r['t'] not in CAR]), unary_union(water).buffer(1)]); shapely.prepare(hard); trees = []; mapped = 0
    for el in els:
        tags = el.get('tags') or {}
        if el['type'] == 'node' and tags.get('natural') == 'tree':
            x, z = proj(el['lat'], el['lon'])
            if PLAY.contains(Point(x, z)) and not shapely.contains_xy(road_p, x, z): trees.append([r2(x), r2(z), round(.62 + seed(el['id']) * .5, 2), 1 if tags.get('leaf_type') == 'needleleaved' else 0]); mapped += 1
        elif el['type'] == 'way' and tags.get('natural') == 'tree_row':
            l = LineString(way_coords(el)); n = max(1, int(l.length / 8))
            for i in range(n + 1): pt = l.interpolate(i / n, normalized=True); trees.append([r2(pt.x), r2(pt.y), round(.65 + seed(el['id'], i) * .35, 2), 0]) if PLAY.contains(pt) else None
    rng = np.random.default_rng(7); have = STRtree([Point(t[0], t[1]) for t in trees]); extra = []
    for k, p in areas:
        sp = {'park': 12, 'wood': 7.5, 'grass': 25}.get(k)
        if not sp or p.area < sp * sp * 1.5: continue
        p = p.intersection(PLAY); x0, z0, x1, z1 = p.bounds if not p.is_empty else (0, 0, 0, 0)
        for x in np.arange(x0, x1, sp):
            for z in np.arange(z0, z1, sp):
                a, b = x + rng.uniform(-.45, .45) * sp, z + rng.uniform(-.45, .45) * sp
                if k == 'grass' and rng.random() < .55 or not shapely.contains_xy(p, a, b) or shapely.contains_xy(bun, a, b) or shapely.contains_xy(hard, a, b) or len(have.query(Point(a, b), 'dwithin', 5)): continue
                extra.append([r2(a), r2(b), round(.65 + rng.random() * .55, 2), 1 if k == 'wood' and rng.random() < .3 else 0])
    trees += extra; C.light((XMIN, ZMIN, XMAX, ZMAX), dr, solids, trees)
    # ---- surface height classes for the wheels, 0.8 m per pixel
    s8 = C.raster([(raised, 200), (road_p, 60)], (XMIN, ZMIN, XMAX, ZMAX), .8, 0); from PIL import Image; Image.fromarray(s8).save(OUT / 'surf.webp', lossless=True, method=6)
    # ---- things on the street
    node_way = {n: (r, i) for r in roads if r['t'] in CAR for i, n in enumerate(r.get('_nodes', []))}; props = {k: [] for k in ('bench', 'lamp', 'crossing', 'signal', 'art', 'stop', 'bin', 'bikepark')}; shops = []
    for el in els:
        if el['type'] != 'node' or not el.get('tags'): continue
        tags = el['tags']; x, z = proj(el['lat'], el['lon'])
        if not PLAY.contains(Point(x, z)): continue
        hw, am = tags.get('highway'), tags.get('amenity'); ang, wd = 0., 7
        if el['id'] in node_way: r, i = node_way[el['id']]; P_ = list(zip(r['p'][::2], r['p'][1::2])); a, b = P_[max(0, i - 1)], P_[min(len(P_) - 1, i + 1)]; ang = math.atan2(b[1] - a[1], b[0] - a[0]); wd = r['w']
        if hw == 'crossing' and el['id'] in node_way: props['crossing'].append([r2(x), r2(z), round(ang, 3), wd, int(tags.get('crossing') == 'traffic_signals' or tags.get('crossing:signals') == 'yes')])
        elif hw == 'traffic_signals' and el['id'] in node_way: props['signal'].append([r2(x), r2(z), round(ang, 3), wd])
        elif hw == 'street_lamp': props['lamp'].append([r2(x), r2(z)])
        elif hw == 'bus_stop' or tags.get('railway') == 'tram_stop': props['stop'].append([r2(x), r2(z), tags.get('name', '')])
        elif am == 'bench': props['bench'].append([r2(x), r2(z), round(math.radians(num(tags['direction'])), 2) if num(tags.get('direction')) is not None else None])
        elif am == 'waste_basket': props['bin'].append([r2(x), r2(z)])
        elif am == 'bicycle_parking': props['bikepark'].append([r2(x), r2(z)])
        elif (tags.get('tourism') == 'artwork' and tags.get('artwork_type') in ('statue', 'bust', 'sculpture')) or tags.get('historic') in ('memorial', 'monument') and tags.get('memorial') not in ('plaque', 'stolperstein', 'stone'): props['art'].append([r2(x), r2(z), tags.get('name', ''), tags.get('artwork_type', tags.get('memorial', ''))])
        kind = tags.get('shop') or (am if am in ('restaurant', 'cafe', 'bar', 'pub', 'fast_food', 'pharmacy', 'bank', 'ice_cream') else None)
        if tags.get('name') and kind: shops.append([r2(x), r2(z), tags['name'][:26], kind])
    landmarks.append(dict(m='matei_corvin', x=24, z=35, y=r2(ter.at(24, 35)), r=0, k=1.0, c=4.4)); props['art'] = [a for a in props['art'] if math.dist(a[:2], (24, 35)) > 12]
    # ---- parked cars
    cross = STRtree([Point(c[0], c[1]) for c in props['crossing']]); cnt = {}
    for r in roads:
        if r['t'] in CAR:
            for n in set(r['_nodes']): cnt[n] = cnt.get(n, 0) + 1
    junc = STRtree([Point(r['p'][2 * i], r['p'][2 * i + 1]) for r in roads if r['t'] in CAR for i, n in enumerate(r['_nodes']) if cnt[n] > 1]); parked = []; pr = np.random.default_rng(11); placed = []
    def park(x, z, a):
        if any(math.dist((x, z), q) < 4.6 for q in placed[-6:]) or not PLAY.contains(Point(x, z)): return
        placed.append((x, z)); parked.append([r2(x), r2(z), round(a, 3), int(pr.choice(4, p=[.42, .27, .23, .08]))])
    for r in roads:
        if r['t'] not in ('residential', 'unclassified', 'tertiary', 'living_street') or r['w'] < 6 or r.get('b') or r.get('ly', 0) < 0: continue
        l = LineString(list(zip(r['p'][::2], r['p'][1::2]))); sides = [1] if r['w'] < 8.6 else [1, -1]; sides = [-s for s in sides] if seed(r['_id'], 3) < .5 and not r['o'] else sides
        for sd in sides:
            d = 7.
            while d < l.length - 7:
                d += 5.5 + pr.random() * .5
                if pr.random() > .66 or d > l.length - 7: continue
                a, b = l.interpolate(d - .5), l.interpolate(d + .5); dx, dz = b.x - a.x, b.y - a.y; n = math.hypot(dx, dz) or 1; dx, dz = dx / n, dz / n; o = (r['w'] / 2 - 1.02) * sd; x, z = a.x - dz * o, a.y + dx * o; pt = Point(x, z)
                if len(junc.query(pt, 'dwithin', 9)) or len(cross.query(pt, 'dwithin', 7)) or not road_p.contains(pt.buffer(.7)): continue
                park(x, z, math.atan2(dx * sd, dz * sd) if not r['o'] else math.atan2(dx, dz))
    for el in els:
        tags = el.get('tags') or {}
        if tags.get('amenity') != 'parking' or el['type'] == 'node' or tags.get('building') or tags.get('parking') in ('underground', 'multi-storey'): continue
        g = element_polygon(el)
        for p in polys_of(g):
            x, z, dx, dz, L, W = facing(p, (1, .3)); inner = p.buffer(-.4)
            for u in np.arange(-L / 2 + 2, L / 2 - 1, 2.6):
                for v in np.arange(-W / 2 + 2.6, W / 2 - 2, 8.2 if W > 14 else 6):
                    a, b = x + dx * u - dz * v, z + dz * u + dx * v
                    if pr.random() < .62 and inner.contains(Point(a, b)) and not bun.contains(Point(a, b)): placed.append((a, b)); parked.append([r2(a), r2(b), round(math.atan2(-dz, dx) + (math.pi if pr.random() < .5 else 0), 3), int(pr.choice(4, p=[.42, .27, .25, .06]))]) if PLAY.contains(Point(a, b)) else None
    # ---- road graph for traffic and routes: split the ways at shared nodes
    nid, nodes, edges = {}, [], []
    def node(n, x, z):
        if n not in nid: nid[n] = len(nodes); nodes.append([r2(x), r2(z)])
        return nid[n]
    allcnt = {}
    for r in roads:
        for n in r.get('_nodes', []): allcnt[n] = allcnt.get(n, 0) + 1
    for ri, r in enumerate(roads):
        if r['t'] == 'tram': continue
        P_ = list(zip(r['p'][::2], r['p'][1::2])); s0 = 0
        for i in range(1, len(P_)):
            if i == len(P_) - 1 or allcnt[r['_nodes'][i]] > 1: edges.append([node(r['_nodes'][s0], *P_[s0]), node(r['_nodes'][i], *P_[i]), ri, s0, i]); s0 = i
    for r in roads: r.pop('_id', None); r.pop('_nodes', None)
    waters = []; bridges = unary_union([LineString(list(zip(r['p'][::2], r['p'][1::2]))).buffer(r['w'] / 2 + .4, cap_style='square') for r in roads if r.get('b')])
    for p in polys_of(unary_union(water).buffer(1.2).difference(bridges)):
        p = p.simplify(.6)
        if p.area > 10: waters.append({'o': flat(ring_list(p)[0]), 'h': [flat(x) for x in ring_list(p)[1]]})
    city = {'about': 'Cluj-Napoca city centre. Map data (c) OpenStreetMap contributors, ODbL. Elevation: Copernicus GLO-30.', 'origin': ORIGIN, 'bounds': [r2(XMIN), r2(ZMIN), r2(XMAX), r2(ZMAX)], 'terrain': tm, 'sun': [C.SUN_AZ, C.SUN_EL], 'core': flat(ring_list(CORE)[0]), 'landmarks': landmarks,
            'buildings': out, 'roads': roads, 'areas': [{'k': k, 'o': flat(ring_list(p)[0]), 'h': [flat(x) for x in ring_list(p)[1]]} for k, p in areas], 'water': waters, 'trees': trees, 'props': props, 'shops': shops, 'parked': parked, 'nodes': nodes, 'edges': edges}
    (OUT / 'city.bin').write_bytes(gzip.compress(json.dumps(city, separators=(',', ':'), ensure_ascii=False).encode(), 9)); (OUT / 'city.json').unlink(missing_ok=True); print('trees', len(trees), 'of them mapped', mapped, 'parked', len(parked), 'graph', len(nodes), len(edges), {k: len(v) for k, v in props.items()}, 'shops', len(shops)); print('city.bin', round((OUT / 'city.bin').stat().st_size / 1e6, 2), 'MB')


if __name__ == '__main__':
    main()
