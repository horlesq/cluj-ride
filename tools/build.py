# Shared parts of the map build: projection, terrain, polygons, building shapes, landmarks, road and area rules.
# The build itself: tools/tiles.py (and tools/city.py for the heavy geometry, tools/cook.mjs for street furniture).
# x points east and z points south (three.js convention); ORIGIN in tools/area.py is (0, 0).
import gzip, json, math, os, pathlib, re, sys, zlib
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
from area import BBOX, ORIGIN, TILE, I0, I1, J0, J1

OUT = ROOT / 'public' / 'data'
R = 6378137.0
LAT0, LON0 = ORIGIN
KX = R * math.cos(math.radians(LAT0)) * math.pi / 180
KZ = R * math.pi / 180
TERRAIN_STEP = 5.0


def proj(lat, lon):
    return ((lon - LON0) * KX, -(lat - LAT0) * KZ)


S, W, N, E = BBOX
XMIN, XMAX, ZMIN, ZMAX = I0 * TILE, I1 * TILE, J0 * TILE, J1 * TILE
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


def stretch(a, py, px):
    """Makes gentle relief stronger, so it can be felt on a screen: slopes up to 2 % grow 2.2 times, steep ones (10 % and more) only 1.25 times, so every street stays rideable.
    The new surface is the one whose slopes come closest to the wanted ones everywhere (Poisson equation, solved with cosine transforms)."""
    from scipy.fft import dctn, idctn
    s = np.hypot(*np.gradient(ndimage.gaussian_filter(a, 2.5), py, px)); k = np.clip((s - .02) / .08, 0, 1); g = 2.2 - .95 * k * k * (3 - 2 * k) - .2 * np.clip((s - .14) / .12, 0, 1); g = ndimage.gaussian_filter(g, 3)
    ux = np.diff(a, axis=1) / px * (g[:, 1:] + g[:, :-1]) / 2; uy = np.diff(a, axis=0) / py * (g[1:] + g[:-1]) / 2; div = np.zeros_like(a); div[:, :-1] += ux / px; div[:, 1:] -= ux / px; div[:-1] += uy / py; div[1:] -= uy / py
    n, m = a.shape; lam = (2 * np.cos(np.pi * np.arange(n) / n) - 2)[:, None] / py ** 2 + (2 * np.cos(np.pi * np.arange(m) / m) - 2)[None] / px ** 2; lam[0, 0] = 1; q = dctn(div, type=2) / lam; q[0, 0] = 0; return idctn(q, type=2)


GROUND = {}


def bare_ground(X, Z, real=False):
    """GEDTM30 bare-ground heights (OpenLandMap, CC BY 4.0) at local coordinates, smooth enough to ride on, with the relief stretched (real=True or RELIEF=0: true heights, needed for measuring in photos)."""
    if not GROUND:
        d = np.load(ROOT / 'raw' / 'gedtm.npz'); a, t = d['a'] / 10., d['t']
        py, px = 27.8, 19.0; gy, gx = np.gradient(ndimage.gaussian_filter(a, 5), py, px); w = np.clip((np.hypot(gx, gy) - .035) / .05, 0, 1)      # the model wobbles by a few metres where the city is flat: smooth more there, keep the hills
        a = ndimage.gaussian_filter(a, (2.6, 3.8)) * (1 - w) + ndimage.gaussian_filter(a, .9) * w; b = stretch(a, py, px) if os.environ.get('RELIEF') != '0' else a
        at = lambda q, x, z: ndimage.map_coordinates(q, [[(LAT0 - z / KZ - t[5]) / t[4] - .5], [(LON0 + x / KX - t[2]) / t[0] - .5]], order=3)[0]; b = b + at(a, 0, 0) - at(b, 0, 0); GROUND.update(t=t, real=a, game=b)      # Piata Unirii keeps its true altitude
    t = GROUND['t']; lon = LON0 + X / KX; lat = LAT0 - Z / KZ
    return ndimage.map_coordinates(GROUND['real' if real else 'game'], [(lat - t[5]) / t[4] - .5, (lon - t[2]) / t[0] - .5], order=3)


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
TILE_COL = ['#9c4a2e', '#8f432b', '#a5583a', '#874030', '#a35a3e', '#7a3b2b', '#5f4a44', '#6b6f70']
FLATROOF = ['#8c8a84', '#96938b', '#7f7d78', '#a19d93']

SMALL = {'garage', 'garages', 'shed', 'kiosk', 'carport', 'hut', 'roof', 'toilets', 'container', 'transformer_tower'}
HOUSES = {'house', 'detached', 'semidetached_house', 'terrace', 'bungalow', 'villa'}
FLATS = {'apartments', 'residential', 'dormitory'}
PUBLIC = {'university', 'school', 'hospital', 'college', 'public', 'civic', 'government', 'office',
          'commercial', 'hotel', 'kindergarten', 'train_station', 'museum', 'theatre'}
LOW_FLAT = {'retail', 'industrial', 'warehouse', 'supermarket', 'service', 'sports_hall', 'parking', 'manufacture', 'hangar', 'sports_centre', 'storage_tank'}
HALL_SHOP = {'supermarket', 'wholesale', 'doityourself', 'furniture', 'car', 'mall', 'car_repair', 'trade'}      # often tagged building=yes only
CHURCH = {'church', 'cathedral', 'chapel', 'synagogue', 'mosque', 'temple', 'religious', 'monastery'}


def pick(lst, s):
    return lst[int(s * len(lst)) % len(lst)]


_st = ROOT / 'raw' / 'storeys.json'; STOREYS = json.loads(_st.read_text()) if _st.exists() else {}      # tools/storeys.py


def building_shape(el, tags, poly):
    """-> dict(levels, floor, wall, kind, roof, colour, roof colour)."""
    t = tags.get('building', 'yes')
    if tags.get('building:part'):
        t = tags.get('building', 'yes')
    area = poly.area
    c = poly.centroid
    if t == 'yes' and tags.get('tourism') == 'hotel' and area > 350: t = 'hotel'      # no balconies with washing on a hotel
    core = CORE_P.contains(c)
    s1, s2, s3, s4 = (seed(el['id'], k) for k in range(4))
    lv_tag = num(tags.get('building:levels'))
    h_tag = num(tags.get('height'))
    kind = 'core' if core else 'mid'
    fh = 4.2 if core else 3.0      # storey height of the old town, from the measured eaves
    if t in SMALL:
        lv, fh, kind = 1, 3.0 if t != 'roof' else 4.4 if area > 70 else 2.6, 'canopy' if t == 'roof' else 'garages' if t in ('garage', 'garages', 'carport') else 'small'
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
    elif t in LOW_FLAT and not (core and t == 'retail' and area < 700):      # shops of the old town are houses
        lv, fh, kind = 1 + (s1 < 0.3 and t == 'retail'), 5.0 if t in ('industrial', 'warehouse') else 4.0, 'industrial'
    elif t == 'greenhouse': lv, fh, kind = 1, 3.4, 'greenhouse'
    elif t == 'construction':
        lv, kind = 2, 'industrial'
    elif not core and not tags.get('tourism') and not (lv_tag and lv_tag > 2) and (tags.get('shop') in HALL_SHOP and area > 500 or area > 900 and sum(q.area for q in polys_of(poly.buffer(-9))) > .2 * area):
        lv, fh, kind = 1, 4.6 if area < 2500 else 6.0 if area < 8000 else 7.5, 'industrial'      # deeper than any block of flats (10-16 m): a hall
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
    elif str(el['id']) in STOREYS and kind not in ('small', 'church', 'industrial', 'canopy', 'garages', 'greenhouse'):
        lv = STOREYS[str(el['id'])] if not core else max(1, min(5, STOREYS[str(el['id'])]))
        kind = 'block' if lv >= 4 and not core and kind != 'public' and area > 160 else kind
    if lv >= 4 and not core and kind in ('mid', 'house') and not h_tag: kind = 'block'      # flats mapped staircase by staircase are small, but blocks all the same
    if core and lv_tag and lv >= 6 and kind == 'core': kind, fh = 'block', 3.0      # the modernist blocks in the centre
    wall = lv * fh + 0.6
    if h_tag:
        wall = max(3.0, h_tag - (num(tags.get('roof:height')) or 0))
        lv = max(1, round(wall / fh))
    # roof
    shape = tags.get('roof:shape')
    if shape:
        roof = 'flat' if shape == 'flat' else ('pyramid' if shape in ('pyramidal', 'cone', 'dome', 'onion') else 'hip')
    elif kind in ('block', 'industrial', 'small', 'canopy', 'garages', 'greenhouse') or lv >= 5 or area > 2500:
        roof = 'flat'
    elif kind == 'public' and area > 900:
        roof = 'flat'
    else:
        roof = 'hip'
    if kind == 'core' or kind == 'church':
        col = pick(PASTEL, s2) if kind == 'core' else pick(['#e9e2d0', '#d9cfb6', '#cdbf9e'], s2)
    elif kind == 'block':
        col = pick(BLOCK, s2)
    elif kind in ('house', 'small', 'garages'):
        col = pick(HOUSE, s2)
    elif kind == 'industrial':
        col = pick(MODERN, s2)
    else:
        col = pick(PASTEL + MODERN, s2)
    rcol = pick(TILE_COL, s3) if roof != 'flat' else pick(FLATROOF, s3)
    hx = lambda v: v if re.fullmatch(r'#[0-9a-fA-F]{6}', v) else '#' + ''.join(c * 2 for c in v[1:]) if re.fullmatch(r'#[0-9a-fA-F]{3}', v) else None
    col = hx(tags.get('building:colour', '')) or col
    rcol = hx(tags.get('roof:colour', '')) or rcol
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
    12141980: dict(wall=19.5, tan=1.3, kind='church', extra=[('st_michael_tower', 0.0, -31.0, 0.12, 1.0, 0)]),   # St. Michael's
    202370084: dict(model='cathedral', front=(.2, 1), at=(521, -231.5, 1.05)),                                   # Orthodox cathedral, entrance to the square in the south
    202370085: dict(wall=15.0, flat=True, kind='public', front_model='theatre', front=(-.35, -1), width=28.5),   # National Theatre
    202393354: dict(wall=15.0, tan=.95, kind='church', front_model='transfiguration', front=(-.25, -1), width=0),    # Transfiguration church on Bulevardul Eroilor
    202367434: dict(wall=16.4, kind='core', extra=[('palace_dome', 85.6, -21.8, 0.3, 1.0, 16.4)]),            # Status palaces: heights and domes measured in photos
    15427152: dict(wall=16.4, kind='core', extra=[('palace_dome', 78.2, -39.0, 0.3, 1.0, 16.4)]),
    15427153: dict(wall=16.4, kind='core'), 8383426: dict(wall=16.4, kind='core'), 8383117: dict(wall=16.4, kind='core'),
    15410724: dict(wall=15.5, kind='core', extra=[('corner_tower', 11.2, 148.6, 0.35, 1.0, 0)]),                # Continental
    210654887: dict(wall=18.0, kind='industrial', flat=True), 701237800: dict(wall=22.0, kind='public', flat=True),      # BT Arena, Banca Transilvania
    2717239: dict(wall=21.0, kind='core'), 202393373: dict(wall=21.0, kind='core'),                             # Palatul Sebestyen, National Bank
    3660933: dict(wall=19.0, kind='core'), 202367431: dict(wall=15.8, kind='core'),                             # Palace of Justice, east front of the square
    169044366: dict(wall=24.0, kind='public', flat=True), 171275133: dict(wall=13.0, kind='public', flat=True),   # Cluj Arena, sports hall
    155043344: dict(wall=15.0, kind='public', flat=True), 155042320: dict(wall=17.0, kind='public', flat=True),   # Iulius Mall, Sigma
    223357634: dict(wall=26.0, kind='block', flat=True), 236828685: dict(wall=27.0, kind='block', flat=True), 276703619: dict(wall=9.0, kind='stone'),   # Belvedere, Napoca, observatory
    16837461: dict(wall=9.0, kind='stone'),                                                                 # Tailors' Bastion
}
# churches that get the generic Baroque tower: id -> (scale, number of towers)
TOWERS = {202294672: (.62, 1), 202393309: (.95, 2), 207480864: (1.0, 1), 237812560: (.9, 1)}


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
    if s == 'dirt' and not num(tags.get('width')) and not lanes and t not in ('footway', 'path', 'cycleway', 'steps', 'pedestrian', 'track'): w = min(w, 4.6)      # an earth lane, not a street
    # pavements (bit 1 right, 2 left), grass strips and parking on each side; what the map does not say stays as a pavement on both sides
    g = tags.get; sw = {'no': 0, 'none': 0, 'right': 1, 'left': 2}.get(g('sidewalk', ''), 3 if s != 'dirt' or g('sidewalk') else 0); vg = {'both': 3, 'right': 1, 'left': 2}.get(g('verge', ''), 0); pk = [None, None]
    for bit, k in ((1, 'right'), (2, 'left')):
        v = g('sidewalk:' + k) or g('sidewalk:both')
        if v: sw = sw & ~bit if v in ('no', 'none') else sw | bit
        p = g('parking:' + k) or g('parking:both') or g('parking:lane:' + k) or g('parking:lane:both')
        if p: o = g(f'parking:{k}:orientation') or g('parking:both:orientation') or p; pk[bit - 1] = 0 if p in ('no', 'none', 'no_parking', 'no_stopping', 'separate') else {'diagonal': 2, 'perpendicular': 3}.get(o, 1)
    if g('junction') in ('roundabout', 'circular'): sw, vg = sw & ~2, vg & ~2      # traffic keeps the island on its left: no pavement there
    x = dict(sep=1) if 'separate' in (g('sidewalk'), g('sidewalk:both'), g('sidewalk:left'), g('sidewalk:right')) else {}
    if t not in ('motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'residential', 'living_street', 'unclassified'): sw, vg = 3, 0
    return dict(t=t, w=round(w, 1), cyc=cyc, s=s, ow=tags.get('oneway') == 'yes', lanes=int(lanes or 0), side=dict(x, **({'sw': sw} if sw != 3 else {}), **({'vg': vg} if vg else {}), **({'pk': pk} if pk != [None, None] else {})))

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
    if g('surface') in ('sett', 'cobblestone', 'unhewn_cobblestone') and (g('highway') in ('pedestrian', 'footway') or g('place') == 'square'):
        return 'sett'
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


def height_of(el, tags, sh, real, eub):
    """Eave height from the best source: OSM height, measured in photos, recorded storeys, statistical estimate, own guess."""
    if num(tags.get('height')): return 'osm height', sh['wall']
    if sh['kind'] == 'church': return 'guess', sh['wall']
    good = sorted((m['eave'], m['strong'] * m['L'] if 'L' in m else m['strong']) for m in real if m.get('eave') and m['strong'] > 2.5 and m['spread'] < 3.5 and 2.5 < m['eave'] < 45)
    if good: w = sum(g[1] for g in good); c = 0; return 'photo', next(h for h, k in good if (c := c + k) >= w / 2)
    if num(tags.get('building:levels')): return 'osm storeys', sh['wall']
    if eub and sh['kind'] not in ('small', 'church', 'industrial') and EUB: a, b = EUB; h = a + b * eub[0]; return 'estimate', max(2.8, min(38, .5 * h + .5 * sh['wall'] if sh['kind'] == 'core' else h))
    return 'guess', sh['wall']


EUB = None      # EUBUCCO's estimates were tested against 69 eaves measured in photos and are worse than our own guess (5.0 m against 3.4 m mean error), so they stay off


def facing(p, want):
    """Local frame of a footprint: centre, unit axis pointing to the end that looks most towards `want`, length, width."""
    q = list(p.minimum_rotated_rectangle.exterior.coords); best = None
    for a, b in ((0, 1), (1, 2)):
        dx, dz = q[b][0] - q[a][0], q[b][1] - q[a][1]; L = math.hypot(dx, dz); W = math.dist(q[(a + 1) % 4], q[(b + 1) % 4])
        for s in (1, -1):
            d = (s * dx / L * want[0] + s * dz / L * want[1]) / math.hypot(*want)
            if best is None or d > best[0]: best = (d, s * dx / L, s * dz / L, L, W)
    c = p.minimum_rotated_rectangle.centroid; return c.x, c.y, best[1], best[2], best[3], best[4]
