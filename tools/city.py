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

def carve(h, m, water):
    """Digs the river: flat water that follows the valley, with banks. Returns new heights and the water level grid."""
    X, Z = np.meshgrid(m['x0'] + np.arange(m['nx']) * m['step'], m['z0'] + np.arange(m['nz']) * m['step']); pts = shapely.points(X.ravel(), Z.ravel()); wet = shapely.union_all(water); shapely.prepare(wet)
    inside = shapely.contains(wet, pts).reshape(X.shape); near = shapely.dwithin(wet, pts, 60).reshape(X.shape); d = np.full(X.shape, 99.); d[near] = shapely.distance(pts.reshape(X.shape)[near], wet); edge = np.zeros(X.shape); edge[inside] = shapely.distance(pts.reshape(X.shape)[inside], wet.boundary)
    # water level: lowest ground around, smoothed along the valley
    lv = np.where(near, h, np.nan); w = np.isfinite(lv).astype(float); lo = ndimage.minimum_filter(np.where(near, h, 1e6), size=11); lo = np.where(lo > 1e5, h, lo); sm = ndimage.gaussian_filter(np.where(near, lo, 0), 9) / np.maximum(ndimage.gaussian_filter(near.astype(float), 9), 1e-3); level = np.where(near, sm - 2.4, h - 20)
    h2 = np.where(inside, np.minimum(h, level - .3 - np.minimum(edge * .25, 1.4)), h); return h2, level   # only inside the water outline, so paths along the bank stay level

def streets(roads, areas, buildings, water, play, CAR, core):
    """Street surface polygons by layer: (layer, polygon, height above the terrain)."""
    ln = lambda r: LineString(list(zip(r['p'][::2], r['p'][1::2])))
    side = {'primary': 3.2, 'secondary': 3.0, 'tertiary': 2.6, 'residential': 1.9, 'living_street': 1.6, 'unclassified': 1.8, 'primary_link': 2.2, 'secondary_link': 2.2, 'tertiary_link': 2}
    ok = [r for r in roads if r['t'] != 'tram' and not r.get('b') and r.get('ly', 0) >= 0]
    car = [r for r in ok if r['t'] in CAR]
    cap = lambda r, d: ln(r).buffer(d, cap_style='round' if r['t'] != 'service' else 'flat', join_style='round', quad_segs=4)
    asph = unary_union([cap(r, r['w'] / 2) for r in car if r['s'] != 'cobble'] + [p for k, p in areas if k == 'asphalt']); cob = unary_union([cap(r, r['w'] / 2) for r in car if r['s'] == 'cobble']).difference(asph); road = asph.union(cob).buffer(0)
    B = unary_union(buildings).buffer(.02); W = unary_union(water).buffer(1.5)
    plaza = unary_union([p for k, p in areas if k in ('plaza', 'square', 'sett')]); setts = unary_union([p for k, p in areas if k == 'sett'] + [cap(r, r['w'] / 2 + .4) for r in ok if r['t'] in ('pedestrian', 'footway') and r['s'] == 'cobble']); green = unary_union([p for k, p in areas if k in ('grass', 'park', 'pitch', 'wood')])
    ped = unary_union([cap(r, r['w'] / 2 + .4) for r in ok if r['t'] == 'pedestrian']); walk = unary_union([cap(r, max(r['w'] / 2, 1.1)) for r in ok if r['t'] in ('footway', 'steps')])
    pave = unary_union([cap(r, r['w'] / 2 + side[r['t']]) for r in car if r['t'] in side])
    core_pave = core.intersection(unary_union([road, ped, plaza]).buffer(9)).difference(green)      # the old town is paved up to the house walls
    walkway = walk.difference(green.buffer(-2))
    side_ = unary_union([pave, core_pave, walkway]).difference(unary_union([road, W])); sq = unary_union([plaza, ped]).difference(unary_union([road, W, green]))
    side_ = side_.difference(sq); cyc = unary_union([cap(r, max(r['w'], 1.8) / 2) for r in ok if r['t'] == 'cycleway']).difference(unary_union([road, W])); side_, sq = side_.difference(cyc), sq.difference(cyc)
    clean = lambda g, a=.6: unary_union([p for p in polys(g.buffer(-.04, join_style='mitre').buffer(.04, join_style='mitre')) if p.area > a]).difference(B).intersection(play)
    road_c = road.difference(B).intersection(play); side_, sq, cyc = clean(side_), clean(sq), clean(cyc); st = clean(unary_union([side_, sq]).intersection(setts)); side_, sq = clean(side_.difference(st)), clean(sq.difference(st)); cob = cob.intersection(road_c); asph = road_c.difference(cob)
    raised = unary_union([side_, sq, cyc, st]); lip = road_c.buffer(.17, quad_segs=3); kerb = raised.intersection(lip); side_, sq, cyc, st = (g.difference(lip) for g in (side_, sq, cyc, st))
    return [(0, asph, .02), (2, cob, .02), (1, side_, .02 + KERB), (5, sq, .02 + KERB), (2, st, .02 + KERB), (3, kerb, .02 + KERB), (4, cyc, .02 + KERB)], road_c, raised

def pack(path, chunks, meta):
    """Small container: uint32 header length, JSON header, then the arrays (each 4-byte aligned)."""
    blob = bytearray(); head = dict(meta, chunks=[])
    for c in chunks:
        e = {}
        for k, a in c.items():
            if isinstance(a, np.ndarray): e[k] = [len(blob), a.size, a.dtype.str[1:]]; blob += a.tobytes(); blob += b'\0' * (-len(blob) % 4)
            else: e[k] = a
        head['chunks'].append(e)
    j = json.dumps(head, separators=(',', ':')).encode(); j += b' ' * (-len(j) % 4); raw = struct.pack('<I', len(j)) + j + bytes(blob); path.write_bytes(gzip.compress(raw, 9)); print(path.name, len(chunks), 'chunks', len(raw) // 1024, 'KB, packed', path.stat().st_size // 1024, 'KB')

def ground_mesh(surf, road, raised, dr, play, size=280.):
    """One merged mesh per tile for all street surfaces, plus the kerb faces."""
    b = play.bounds; tiles = {}; m = dr.m; cover = np.zeros((m['nz'] - 1, m['nx'] - 1), np.float32)
    for layer, g, lift in surf:
        for key, t in split(g, b, size).items():
            P, T = dr.cells(t, key)
            if not len(P): continue
            y = dr.y(P, T) + lift; tiles.setdefault(key, []).append((np.concatenate([P[..., :1], y[..., None], P[..., 1:]], -1), layer)); a = np.abs((P[:, 1, 0] - P[:, 0, 0]) * (P[:, 2, 1] - P[:, 0, 1]) - (P[:, 2, 0] - P[:, 0, 0]) * (P[:, 1, 1] - P[:, 0, 1])) / 2; np.add.at(cover, (T[:, 1], T[:, 0]), a)
        print('  surface', LAYERS[layer], round(g.area), 'm2', flush=True)
    # kerb faces: where raised ground meets the road
    edge = shapely.intersection(shapely.boundary(raised), road.buffer(.03)); segs = []
    for l in (edge.geoms if hasattr(edge, 'geoms') else [edge]):
        if l.geom_type != 'LineString': continue
        c = np.asarray(l.segmentize(3).coords); segs += [(c[i], c[i + 1]) for i in range(len(c) - 1)]
    shapely.prepare(road); h = lambda x, z: height(dr, x, z)
    A, B_ = np.array([s[0] for s in segs]), np.array([s[1] for s in segs]); d = B_ - A; L = np.hypot(*d.T); ok = L > .02; A, B_, d, L = A[ok], B_[ok], d[ok], L[ok]; n = np.stack([-d[:, 1], d[:, 0]], -1) / L[:, None]; mid = (A + B_) / 2; flip = shapely.contains_xy(road, *(mid - n * .06).T); A2, B2 = np.where(flip[:, None], B_, A), np.where(flip[:, None], A, B_)
    ya, yb = h(*A2.T), h(*B2.T); lo, hi = -.02, .02 + KERB
    q = lambda P, y: np.stack([P[:, 0], y, P[:, 1]], -1); a0, b0, a1, b1 = q(A2, ya + lo), q(B2, yb + lo), q(A2, ya + hi), q(B2, yb + hi); K = np.concatenate([np.stack([a0, b0, b1], 1), np.stack([a0, b1, a1], 1)]); c = K.mean(1); kx, kz = ((c[:, 0] - b[0]) // size).astype(int), ((c[:, 2] - b[1]) // size).astype(int)
    for key in set(zip(kx, kz)): tiles.setdefault(key, []).append((K[(kx == key[0]) & (kz == key[1])], 3 + 16))
    chunks = []; tot = 0
    for (i, j), L in sorted(tiles.items()):
        P = np.concatenate([p for p, _ in L]).astype(np.float64); lay = np.concatenate([np.full(len(p), k, np.uint8) for p, k in L]); nn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); fl = (nn[:, 1] < 0) & (lay < 16); P[fl] = P[fl][:, [0, 2, 1]]; ox, oz = b[0] + (i + .5) * size, b[1] + (j + .5) * size
        Q = np.round((P - [ox, m['min'], oz]) * [100, 200, 100]).astype(np.int32).reshape(-1, 3); key = np.c_[Q, np.repeat(lay, 3)]; u, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.ravel(); ix = inv.reshape(-1, 3); ix = ix[(ix[:, 0] != ix[:, 1]) & (ix[:, 1] != ix[:, 2]) & (ix[:, 0] != ix[:, 2])]; tot += len(ix)
        chunks.append(dict(o=[round(ox, 2), round(oz, 2)], p=u[:, :3].astype('<i2'), l=u[:, 3].astype(np.uint8), i=ix.astype('<u2' if len(u) < 65536 else '<u4').ravel()))
    print('  street triangles', tot); return chunks, (cover > .985 * m['step'] ** 2)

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

def light(bounds, dr, builds, trees, res=1.5):
    """Static light: for each spot the height up to which it is in shade, and how much sky it sees."""
    x0, z0, x1, z1 = bounds; top = raster([(p, float(h)) for p, h in builds], bounds, res, 0., 'F'); H, W = top.shape; X, Z = np.meshgrid(x0 + (np.arange(W) + .5) * res, z0 + (np.arange(H) + .5) * res); g = height(dr, X, Z).astype(np.float32); solid = np.maximum(g, top); tr = np.zeros_like(g)
    for x, z, t_, k, cr in trees:
        r = cr / res; cx, cz = (x - x0) / res, (z - z0) / res; i0, i1, j0, j1 = int(cx - r), int(cx + r) + 1, int(cz - r), int(cz + r) + 1
        if i0 < 0 or j0 < 0 or i1 >= W or j1 >= H: continue
        yy, xx = np.mgrid[j0:j1, i0:i1]; d2 = (xx - cx) ** 2 + (yy - cz) ** 2; tr[j0:j1, i0:i1] = np.where(d2 < r * r, np.maximum(tr[j0:j1, i0:i1], t_ * .92 * (1 - .3 * d2 / (r * r))), tr[j0:j1, i0:i1])
    occ = np.maximum(solid, g + tr); az, el = math.radians(SUN_AZ), math.radians(SUN_EL); sx, sz = math.sin(az), -math.cos(az); shade = np.full_like(g, -1e3); t = 1.0
    while t < 120:
        sh = ndimage.shift(occ, (-sz * t, -sx * t), order=1, mode='nearest'); shade = np.maximum(shade, sh - t * res * math.tan(el)); t *= 1.0 if False else 1; t += 1 if t < 40 else 2
    ao = np.zeros_like(g); N = 16
    for k in range(N):
        a = k / N * math.tau; hor = np.zeros_like(g)
        for d in (1.5, 3, 5, 8, 12, 18, 28, 42): sh = ndimage.shift(solid, (-math.sin(a) * d / res, -math.cos(a) * d / res), order=1, mode='nearest'); hor = np.maximum(hor, (sh - g - .3) / d)
        ao += 1 - np.sin(np.arctan(np.maximum(hor, 0)))
    ao /= N; canopy = ndimage.gaussian_filter((tr > 0).astype(np.float32), 2.5 / res); ao = ao * (1 - .35 * canopy)
    # inside buildings: spread the value of the nearest open spot, so walls do not pick up black
    ins = top > 0; idx = ndimage.distance_transform_edt(ins, return_distances=False, return_indices=True); ao = np.where(ins, ao[tuple(idx)], ao); ao = ndimage.gaussian_filter(ao, .7); lo = dr.m['min']
    s8 = np.clip(np.round((np.maximum(shade, lo) - lo) / .5), 0, 255).astype(np.uint8); a8 = np.clip(ao * 255, 0, 255).astype(np.uint8); g8 = np.clip(np.round((g - lo) / .5), 0, 255).astype(np.uint8); Image.fromarray(np.stack([s8, a8, g8], -1)).save(OUT / 'light.webp', lossless=True, method=6); print('light map', W, H, (OUT / 'light.webp').stat().st_size // 1024, 'KB', 'mean sky', round(float(ao[~ins].mean()), 2)); return res

def roofs(jobs):
    (ROOT / 'build' / 'foot.json').write_text(json.dumps(jobs)); r = subprocess.run([str(ROOT / 'tools' / 'bl.sh'), 'roofs.py'], capture_output=True, text=True); print(r.stdout.strip().split('\n')[-1] if r.stdout else r.stderr[-400:]); return json.loads((ROOT / 'build' / 'roofs.json').read_text())
