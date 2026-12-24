# Second half of the map build: everything that needs heavy geometry. Called by build.py.
import json, math, pathlib, subprocess, struct, gzip
import numpy as np
import shapely
from shapely.geometry import Polygon, MultiPolygon, LineString, Point, box, MultiLineString
from shapely.ops import unary_union
from shapely.strtree import STRtree
import mapbox_earcut as earcut
from scipy import ndimage
from PIL import Image, ImageDraw
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'public' / 'data'
SUN_AZ, SUN_EL = 238, 36          # late afternoon, from the south-west; src/world.js uses the same numbers
LAYERS = ['asphalt', 'paving', 'cobble', 'kerb', 'bike', 'square']   # texture layers of the street surface (src/ground.js)
KERB = .13

def polys(g):
    if g is None or g.is_empty: return []
    return [g] if isinstance(g, Polygon) else [p for x in getattr(g, 'geoms', []) for p in polys(x)]

def split(g, bounds, size):
    """Cuts a big polygon into tiles, hierarchically (much faster than cutting it by every tile)."""
    x0, z0, x1, z1 = bounds; out = {}
    def rec(g, x, z, s):
        if g.is_empty: return
        try: g = shapely.clip_by_rect(g, x, z, x + s, z + s)
        except shapely.errors.GEOSException: g = g.intersection(box(x, z, x + s, z + s))
        g = shapely.make_valid(g) if not g.is_empty and not g.is_valid else g
        if g.is_empty or g.area < .01: return
        if s <= size * 1.001: out[(round((x - x0) / size), round((z - z0) / size))] = g; return
        h = s / 2
        for i in (0, 1):
            for j in (0, 1): rec(g, x + i * h, z + j * h, h)
    s = size
    while s < max(x1 - x0, z1 - z0): s *= 2
    rec(g, x0, z0, s); return out

class Drape:
    """Lays polygons exactly onto the triangulated terrain (same diagonal as src/ground.js)."""
    def __init__(self, h, m): self.h, self.m = h, m
    def cells(self, g, tile):
        """triangles (n, 3, 2) of polygon g and the matching terrain triangle for each"""
        m = self.m; st = m['step']; V, T = [], []
        for p in polys(g):
            x0, z0, x1, z1 = p.bounds; i0, i1 = int((x0 - m['x0']) // st), int((x1 - m['x0']) // st); j0, j1 = int((z0 - m['z0']) // st), int((z1 - m['z0']) // st); shapely.prepare(p)
            I, J = np.meshgrid(np.arange(max(0, i0), min(m['nx'] - 1, i1 + 1)), np.arange(max(0, j0), min(m['nz'] - 1, j1 + 1))); I, J = I.ravel(), J.ravel()
            if not len(I): continue
            X, Z = m['x0'] + I * st, m['z0'] + J * st
            for half in (0, 1):
                tri = np.stack([np.stack([X, Z], -1), np.stack([X, Z + st], -1), np.stack([X + st, Z], -1)], 1) if half == 0 else np.stack([np.stack([X + st, Z], -1), np.stack([X, Z + st], -1), np.stack([X + st, Z + st], -1)], 1)
                G = shapely.polygons(tri); inside = shapely.contains_properly(p, G); V.append(tri[inside]); T.append(np.stack([I[inside], J[inside], np.full(inside.sum(), half)], -1))
                cut = ~inside & shapely.intersects(p, G)
                for g2, i, j in zip(shapely.intersection(G[cut], p), I[cut], J[cut]):
                    for q in polys(g2):
                        if q.area < .004: continue
                        c = np.asarray(q.exterior.coords)[:-1]; ends = [len(c)]; cs = [c]
                        for r in q.interiors: rc = np.asarray(r.coords)[:-1]; cs.append(rc); ends.append(ends[-1] + len(rc))
                        c = np.concatenate(cs); ix = earcut.triangulate_float64(c, np.array(ends, np.uint32)).reshape(-1, 3)
                        if len(ix): V.append(c[ix]); T.append(np.tile([i, j, half], (len(ix), 1)))
        if not V: return np.zeros((0, 3, 2)), np.zeros((0, 3), int)
        return np.concatenate(V), np.concatenate(T).astype(int)
    def y(self, P, T):
        """height of points (n, 3, 2) on the planes of terrain triangles T"""
        m = self.m; h = self.h; i, j, k = T.T; fx = (P[..., 0] - m['x0']) / m['step'] - i[:, None]; fz = (P[..., 1] - m['z0']) / m['step'] - j[:, None]; a, b, c, d = h[j, i], h[j, i + 1], h[j + 1, i], h[j + 1, i + 1]
        lo = a[:, None] + fx * (b - a)[:, None] + fz * (c - a)[:, None]; hi = d[:, None] + (1 - fx) * (c - d)[:, None] + (1 - fz) * (b - d)[:, None]; return np.where(k[:, None] == 0, lo, hi)

def carve(h, m, water, street, cars):
    """Digs rivers and lakes: flat water that follows the valley, with sloping banks (not where a street runs). Returns new heights and the water level grid."""
    wet = shapely.union_all(water); shapely.prepare(wet); xs, zs = m['x0'] + np.arange(m['nx']) * m['step'], m['z0'] + np.arange(m['nz']) * m['step']; near = np.zeros(h.shape, bool); out = np.full(h.shape, 99.); inside = near.copy(); edge = np.zeros(h.shape)
    for p in water:
        x0, z0, x1, z1 = p.bounds; i = slice(*np.searchsorted(xs, (x0 - 60, x1 + 60))); j = slice(*np.searchsorted(zs, (z0 - 60, z1 + 60))); X, Z = np.meshgrid(xs[i], zs[j])
        if not X.size: continue
        P = shapely.points(X.ravel(), Z.ravel()); shapely.prepare(p); n_ = shapely.dwithin(p, P, 60); near[j, i] |= n_.reshape(X.shape); o_ = np.full(len(P), 99.); o_[n_] = shapely.distance(P[n_], p); out[j, i] = np.minimum(out[j, i], o_.reshape(X.shape)); a = shapely.contains(p, P); d = np.zeros(len(P)); d[a] = shapely.distance(P[a], p.boundary); inside[j, i] |= a.reshape(X.shape); edge[j, i] = np.maximum(edge[j, i], d.reshape(X.shape))
    lo = ndimage.minimum_filter(np.where(near, h, 1e6), size=11); lo = np.where(lo > 1e5, h, lo); sm = ndimage.gaussian_filter(np.where(near, lo, 0), 9) / np.maximum(ndimage.gaussian_filter(near.astype(float), 9), 1e-3)
    level = np.where(near, sm - 2.4, h - 20); h = h.copy()
    for p in water:      # a lake is level from end to end; rivers (long and thin) follow their valley
        if p.area < 300 or 4 * math.pi * p.area / p.length ** 2 < .16: continue
        x0, z0, x1, z1 = p.bounds; i = slice(*np.searchsorted(xs, (x0 - 40, x1 + 40))); j = slice(*np.searchsorted(zs, (z0 - 40, z1 + 40))); X, Z = np.meshgrid(xs[i], zs[j]); P = shapely.points(X.ravel(), Z.ravel()); n_ = shapely.dwithin(p, P, 25).reshape(X.shape); a = n_ & inside[j, i]
        ring = n_ & ~inside[j, i]; ring &= out[j, i] < 14
        if a.any() and ring.any(): w_ = float(np.percentile(h[j, i][ring], 12)) - .75; level[j, i] = np.where(n_, w_, level[j, i]); h[j, i] = np.where(ring, np.maximum(h[j, i], w_ + .45), h[j, i])      # just under its shore, not sunk like a river
    k = np.clip(out / 9, 0, 1); k = np.maximum(k * k * (3 - 2 * k), street); h = np.where(near & ~inside, np.minimum(h, (level + .5) * (1 - k) + h * k), h); s = np.clip(cars * 2 - 1, 0, 1); return np.where(inside, np.minimum(h, level - .3 - np.minimum(edge * .25, 1.4)) * (1 - s) + h * s, h), level, inside & (s < .5)   # a street that is no bridge crosses on solid ground (a culvert)   # only inside the water outline, so paths along the bank stay level

def streets(roads, areas, buildings, water, play, CAR, core, bed=None, shopf=()):
    """Street surface polygons by layer: (layer, polygon, height above the terrain)."""
    ln = lambda r: LineString(list(zip(r['p'][::2], r['p'][1::2])))
    side = {'primary': 3.2, 'secondary': 3.0, 'tertiary': 2.6, 'residential': 1.9, 'living_street': 1.6, 'unclassified': 1.8, 'primary_link': 2.2, 'secondary_link': 2.2, 'tertiary_link': 2}
    ok = [r for r in roads if r['t'] != 'tram' and not r.get('b') and r.get('ly', 0) >= 0]
    car = [r for r in ok if r['t'] in CAR]
    cap = lambda r, d: ln(r).buffer(d, cap_style='round' if r['t'] != 'service' else 'flat', join_style='round', quad_segs=4)
    # each side of a street on its own: parking bay, grass strip, pavement (sw, vg, pk from tools/build.py; bit 1 = right-hand side, 2 = left)
    one = lambda l, d: shapely.make_valid(l.buffer(d, single_sided=True, join_style='mitre', mitre_limit=2)); plain = lambda r: r.get('sw', 3) == 3 and not r.get('vg') and not any((k or 0) > 1 for k in r.get('pk', ())); BAY = {2: 4.3, 3: 4.9}
    def bays(r): return [one(ln(r), g * (r['w'] / 2 + BAY[k])) for g, k in ((1, r['pk'][0]), (-1, r['pk'][1])) if (k or 0) > 1] if r.get('pk') else []
    def paved(r):
        w, d, l = r['w'] / 2, side[r['t']], ln(r)
        if plain(r): return [cap(r, w + d)]
        out = []
        for g, bit in ((1, 1), (-1, 2)):
            e = w + BAY.get(r.get('pk', (0, 0))[bit - 1] or 0, 0); v = e + (1.9 if r.get('vg', 0) & bit else 0)
            if r.get('sw', 3) & bit: out.append(one(l, g * (v + d)).difference(one(l, g * v)) if v > e else one(l, g * (e + d)))
            if v > e: out.append(one(l, g * (e + .3)))
        return out
    asph = unary_union([cap(r, r['w'] / 2) for r in car if r['s'] not in ('cobble', 'paving', 'dirt')] + [b for r in car for b in bays(r)] + [p for k, p in areas if k == 'asphalt']); cob = unary_union([cap(r, r['w'] / 2) for r in car if r['s'] in ('cobble', 'paving')]).difference(asph); lane = unary_union([cap(r, r['w'] / 2) for r in car if r['s'] == 'dirt']).difference(unary_union([asph, cob])); road = unary_union([asph, cob, lane]).buffer(0)
    B = unary_union(buildings).buffer(.02); W = unary_union([unary_union(water).buffer(1.5)] + ([bed.buffer(.35)] if bed is not None and not bed.is_empty else []))
    plaza = unary_union([p for k, p in areas if k in ('plaza', 'square', 'sett')]); setts = unary_union([p for k, p in areas if k == 'sett'] + [cap(r, r['w'] / 2 + .4) for r in ok if r['t'] in ('pedestrian', 'footway') and r['s'] == 'cobble']); green = unary_union([p for k, p in areas if k in ('grass', 'park', 'pitch', 'wood')])
    ped = unary_union([cap(r, r['w'] / 2 + .4) for r in ok if r['t'] == 'pedestrian']); walk = unary_union([cap(r, max(r['w'] / 2, 1.1)) for r in ok if r['t'] in ('footway', 'steps')])
    pave = unary_union([g for r in car if r['t'] in side for g in paved(r)])
    core_pave = core.intersection(unary_union([road, ped, plaza]).buffer(9)).difference(green)      # the old town is paved up to the house walls
    walkway = walk.difference(green.buffer(-2))
    if shopf:      # in front of shops and in rows of town houses the pavement reaches the wall: narrow strips in between are paved too
        S_ = unary_union(shopf); near_ = unary_union([road, pave, ped, plaza]); gap = near_.buffer(4.6).intersection(S_.buffer(4.6)).difference(near_).difference(S_); core_pave = unary_union([core_pave, gap.buffer(-.15).buffer(.2).difference(unary_union([p for k, p in areas if k in ('park', 'pitch', 'wood')]))])
        holes = [q for p in polys(unary_union([near_, core_pave, S_]).buffer(.3)) for r in p.interiors for q in [Polygon(r)] if q.area < 70 and q.distance(S_) < 1.5]; core_pave = unary_union([core_pave, *[q.buffer(.4) for q in holes]]) if holes else core_pave      # no scraps of lawn between paving and walls
    side_ = unary_union([pave, core_pave, walkway]).difference(unary_union([road, W])); sq = unary_union([plaza, ped]).difference(unary_union([road, W, green]))
    side_ = side_.difference(sq); bike = [(r.get('cg'), r['s'], cap(r, max(r['w'], 1.8) / 2)) for r in ok if r['t'] == 'cycleway']; cyc = unary_union([p for g, _, p in bike if g]).difference(unary_union([road, W])); cya = unary_union([p for g, s, p in bike if not g and s != 'paving']).difference(unary_union([road, W, cyc])); side_ = unary_union([side_, unary_union([p for g, s, p in bike if not g and s == 'paving']).difference(unary_union([road, W]))]); side_, sq = (q.difference(cyc).difference(cya) for q in (side_, sq))      # green in the centre, plain asphalt or slabs elsewhere
    mp = lambda g: shapely.make_valid(unary_union(polys(g))) if polys(g) else Polygon(); clean = lambda g, a=.6: mp(mp(unary_union([p for p in polys(mp(g).buffer(-.04, join_style='mitre').buffer(.04, join_style='mitre')) if p.area > a])).difference(B).intersection(play)); setts = mp(setts)
    road_c = mp(road.difference(B).intersection(play)); side_, sq, cyc, cya = clean(side_), clean(sq), clean(cyc), clean(cya); st = clean(unary_union([side_, sq]).intersection(setts)); side_, sq = clean(side_.difference(st)), clean(sq.difference(st)); cob = mp(cob.intersection(road_c)); lane = mp(lane.intersection(road_c)); asph = mp(road_c.difference(unary_union([cob, lane])))
    raised = mp(unary_union([side_, sq, cyc, cya, st])); lip = road_c.buffer(.17, quad_segs=3); kerb = mp(raised.intersection(lip)); side_, sq, cyc, cya, st = (mp(g.difference(lip)) for g in (side_, sq, cyc, cya, st))
    road_c, raised = MultiPolygon(polys(road_c)), shapely.make_valid(MultiPolygon(polys(raised)))
    return [(0, asph, .02), (2, cob, .02), (8, lane, .02), (1, side_, .02 + KERB), (5, sq, .02 + KERB), (2, st, .02 + KERB), (3, kerb, .02 + KERB), (4, cyc, .02 + KERB), (0, cya, .02 + KERB)], road_c, raised

def pack(path, chunks, meta):
    """Small container: uint32 header length, JSON header, then the arrays (each 4-byte aligned)."""
    blob = bytearray(); head = dict(meta, chunks=[])
    for c in chunks:
        e = {}
        for k, a in c.items():
            if isinstance(a, np.ndarray): e[k] = [len(blob), a.size, a.dtype.str[1:]]; blob += a.tobytes(); blob += b'\0' * (-len(blob) % 4)
            else: e[k] = a
        head['chunks'].append(e)
    j = json.dumps(head, separators=(',', ':')).encode(); j += b' ' * (-len(j) % 4); raw = struct.pack('<I', len(j)) + j + bytes(blob); path.write_bytes(gzip.compress(raw, 9, mtime=0)); return len(raw)

Q = 80.      # map meshes are stored as whole numbers, 1/80 m, measured from the middle of their tile

def ground_mesh(surf, road, raised, dr, play, O, size=280.):
    """Merged meshes (four per tile) for all street surfaces, plus the kerb faces. O = middle of the tile."""
    raised, road = MultiPolygon(polys(raised)), MultiPolygon(polys(road))
    b = play.bounds; tiles = {}; m = dr.m; cover = np.zeros((m['nz'] - 1, m['nx'] - 1), np.float32); n_ = round((b[2] - b[0]) / size)
    for layer, g, lift in surf:
        for key, t in split(g, b, size).items():
            if not (0 <= key[0] < n_ and 0 <= key[1] < n_): continue
            P, T = dr.cells(t, key)
            if not len(P): continue
            y = dr.y(P, T) + lift; tiles.setdefault(key, []).append((np.concatenate([P[..., :1], y[..., None], P[..., 1:]], -1), layer)); a = np.abs((P[:, 1, 0] - P[:, 0, 0]) * (P[:, 2, 1] - P[:, 0, 1]) - (P[:, 2, 0] - P[:, 0, 0]) * (P[:, 1, 1] - P[:, 0, 1])) / 2; np.add.at(cover, (T[:, 1], T[:, 0]), a)
    # kerb faces: where raised ground meets the road
    edge = shapely.intersection(shapely.boundary(raised), road.buffer(.03)); segs = []
    for l in (edge.geoms if hasattr(edge, 'geoms') else [edge]):
        if l.geom_type != 'LineString' or l.is_empty: continue
        c = np.asarray(l.segmentize(3).coords); segs += [(c[i], c[i + 1]) for i in range(len(c) - 1)]
    if segs:
        shapely.prepare(road); h = lambda x, z: height(dr, x, z)
        A, B_ = np.array([s[0] for s in segs]), np.array([s[1] for s in segs]); d = B_ - A; L = np.hypot(*d.T); ok = L > .02; A, B_, d, L = A[ok], B_[ok], d[ok], L[ok]; n = np.stack([-d[:, 1], d[:, 0]], -1) / L[:, None]; mid = (A + B_) / 2; flip = shapely.contains_xy(road, *(mid - n * .06).T); A2, B2 = np.where(flip[:, None], B_, A), np.where(flip[:, None], A, B_)
        ya, yb = h(*A2.T), h(*B2.T); lo, hi = -.02, .02 + KERB
        q = lambda P, y: np.stack([P[:, 0], y, P[:, 1]], -1); a0, b0, a1, b1 = q(A2, ya + lo), q(B2, yb + lo), q(A2, ya + hi), q(B2, yb + hi); K = np.concatenate([np.stack([a0, b0, b1], 1), np.stack([a0, b1, a1], 1)]); c = K.mean(1); kx, kz = np.floor((c[:, 0] - b[0]) / size).astype(int), np.floor((c[:, 2] - b[1]) / size).astype(int)
        for key in set(zip(kx.tolist(), kz.tolist())):
            if 0 <= key[0] < n_ and 0 <= key[1] < n_: tiles.setdefault(key, []).append((K[(kx == key[0]) & (kz == key[1])], 3 + 16))
    chunks = []
    for (i, j), L in sorted(tiles.items()):
        P = np.concatenate([p for p, _ in L]).astype(np.float64); lay = np.concatenate([np.full(len(p), k, np.uint8) for p, k in L]); nn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); fl = (nn[:, 1] < 0) & (lay < 16); P[fl] = P[fl][:, [0, 2, 1]]
        V = np.round((P - O) * Q).astype(np.int32).reshape(-1, 3); key = np.c_[V, np.repeat(lay, 3)]; u, inv = np.unique(key, axis=0, return_inverse=True); ix = inv.ravel().reshape(-1, 3); ix = ix[(ix[:, 0] != ix[:, 1]) & (ix[:, 1] != ix[:, 2]) & (ix[:, 0] != ix[:, 2])]
        if len(ix): chunks.append(dict(kind='street', p=u[:, :3].astype('<i2').ravel(), l=u[:, 3].astype(np.uint8), i=ix.astype('<u2' if len(u) < 65536 else '<u4').ravel()))
    # ground hidden for good: cells that lie completely under the surfaces together (their areas overlap, so adding them up is not enough)
    hid = cover > .985 * m['step'] ** 2; jj, ii = np.nonzero(hid)
    if len(ii): U = shapely.union_all([g.buffer(0) for _, g, _ in surf if not g.is_empty]).buffer(.03); shapely.prepare(U); x, z, st = m['x0'] + ii * m['step'], m['z0'] + jj * m['step'], m['step']; hid[jj, ii] = shapely.covers(U, shapely.box(x, z, x + st, z + st))
    return chunks, hid

def height(dr, x, z):
    m = dr.m; h = dr.h; fx = np.clip((np.asarray(x) - m['x0']) / m['step'], 0, m['nx'] - 1.001); fz = np.clip((np.asarray(z) - m['z0']) / m['step'], 0, m['nz'] - 1.001); i, j = fx.astype(int), fz.astype(int); fx, fz = fx - i, fz - j; a, b, c, d = h[j, i], h[j, i + 1], h[j + 1, i], h[j + 1, i + 1]
    return np.where(fx + fz <= 1, a + fx * (b - a) + fz * (c - a), d + (1 - fx) * (c - d) + (1 - fz) * (b - d))

def raster(polys_vals, bounds, res, fill=0, mode='L'):
    x0, z0, x1, z1 = bounds; W, H = int(math.ceil((x1 - x0) / res)), int(math.ceil((z1 - z0) / res)); im = Image.new(mode, (W, H), fill); d = ImageDraw.Draw(im)
    for g, v in polys_vals:
        for p in polys(g):
            holes = [list(r.coords) for r in p.interiors]
            if holes:
                bx = p.bounds; ax, az = int((bx[0] - x0) / res) - 1, int((bx[1] - z0) / res) - 1; w, h = int((bx[2] - bx[0]) / res) + 4, int((bx[3] - bx[1]) / res) + 4; mk = Image.new('1', (w, h)); dm = ImageDraw.Draw(mk); dm.polygon([((x - x0) / res - ax, (z - z0) / res - az) for x, z in p.exterior.coords], fill=1); [dm.polygon([((x - x0) / res - ax, (z - z0) / res - az) for x, z in r], fill=0) for r in holes]; im.paste(v, (ax, az), mk)
            else: d.polygon([((x - x0) / res, (z - z0) / res) for x, z in p.exterior.coords], fill=v)
    return np.asarray(im)

def light(bounds, dr, builds, trees, n, margin=192):
    """Static light for a square tile of n x n spots: height above the ground up to which it is in shade (0.25 m steps, 16 = level), and how much sky it sees."""
    res = (bounds[2] - bounds[0]) / n; k = int(margin / res); x0, z0 = bounds[0] - k * res, bounds[1] - k * res; N2 = n + 2 * k; B = (x0, z0, x0 + N2 * res, z0 + N2 * res); top = raster([(p, float(h)) for p, h in builds], B, res, 0., 'F')[:N2, :N2]; H, W = top.shape
    X, Z = np.meshgrid(x0 + (np.arange(W) + .5) * res, z0 + (np.arange(H) + .5) * res); g = height(dr, X, Z).astype(np.float32); solid = np.maximum(g, top); tr = np.zeros_like(g)
    for x, z, t_, _, cr in trees:
        r = max(cr, 1.) / res; cx, cz = (x - x0) / res, (z - z0) / res; i0, i1, j0, j1 = int(cx - r), int(cx + r) + 1, int(cz - r), int(cz + r) + 1
        if i0 < 0 or j0 < 0 or i1 >= W or j1 >= H: continue
        yy, xx = np.mgrid[j0:j1, i0:i1]; d2 = (xx - cx) ** 2 + (yy - cz) ** 2; tr[j0:j1, i0:i1] = np.where(d2 < r * r, np.maximum(tr[j0:j1, i0:i1], t_ * .92 * (1 - .3 * d2 / (r * r))), tr[j0:j1, i0:i1])
    occ = np.maximum(solid, g + tr); az, el = math.radians(SUN_AZ), math.radians(SUN_EL); sx, sz = math.sin(az), -math.cos(az); shade = np.full_like(g, -1e3); t = 1.
    while t * res < margin: shade = np.maximum(shade, ndimage.shift(occ, (-sz * t, -sx * t), order=1, mode='nearest') - t * res * math.tan(el)); t += 1 if t < 40 else 2
    cut = slice(k, k + n); m2 = slice(max(0, k - 32), k + n + 32); g2, s2 = g[m2, m2], solid[m2, m2]; ao = np.zeros_like(g2); D = 16
    for q in range(D):
        a = q / D * math.tau; hor = np.zeros_like(g2)
        for d in (1.5, 3, 5, 8, 12, 18, 28, 42): hor = np.maximum(hor, (ndimage.shift(s2, (-math.sin(a) * d / res, -math.cos(a) * d / res), order=1, mode='nearest') - g2 - .3) / d)
        ao += 1 - np.sin(np.arctan(np.maximum(hor, 0)))
    ao /= D; ao *= 1 - .35 * ndimage.gaussian_filter((tr[m2, m2] > 0).astype(np.float32), 2.5 / res)
    ins = top[m2, m2] > 0      # inside buildings: spread the value of the nearest open spot, so walls do not pick up black
    if ins.any() and not ins.all(): ao = np.where(ins, ao[tuple(ndimage.distance_transform_edt(ins, return_distances=False, return_indices=True))], ao)
    ao = ndimage.gaussian_filter(ao, .7); o = k - m2.start; ao = ao[o:o + n, o:o + n]; return np.clip(np.round((shade - g)[cut, cut] * 4 + 16), 0, 255).astype(np.uint8), np.clip(ao * 255, 0, 255).astype(np.uint8)

def roofs(jobs):
    (ROOT / 'build' / 'foot.json').write_text(json.dumps(jobs)); r = subprocess.run([str(ROOT / 'tools' / 'bl.sh'), 'roofs.py'], capture_output=True, text=True); print(r.stdout.strip().split('\n')[-1] if r.stdout else r.stderr[-400:]); return json.loads((ROOT / 'build' / 'roofs.json').read_text())
