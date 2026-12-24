# Builds the game map from raw/: first the things that concern the whole city (terrain, buildings, roads, route graph), then every tile on its own.
#   build/t/<i>_<j>.bin    half-finished tiles; tools/cook.mjs adds street furniture and writes public/data/t
#   public/data/city.bin   roads, route graph, shops, landmarks, names
#   public/data/far.bin    coarse terrain and simple buildings for the view, with far.webp and hills.webp (satellite colours)
# Usage: .venv/bin/python tools/tiles.py [i,j ...]   then: node tools/cook.mjs [i,j ...]
import os, sys, time, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); from build import *
import city as C, church, fixes, stadium, shapely
from shapely.strtree import STRtree
from scipy.spatial import cKDTree
CAR = {'primary', 'primary_link', 'secondary', 'secondary_link', 'tertiary', 'tertiary_link', 'residential', 'living_street', 'unclassified', 'service', 'motorway', 'trunk', 'trunk_link', 'motorway_link'}
STEP, N5 = 5., int(TILE / 5); T0 = time.time(); G = {}; HALF = ROOT / 'build' / 't'; CORE_B = CORE.buffer(60); say = lambda *a: print(f'{time.time() - T0:5.0f} s', *a, flush=True)
ROAD_W.setdefault('trunk_link', 6); ROAD_W.setdefault('motorway_link', 6); line = lambda r: LineString(list(zip(r['p'][::2], r['p'][1::2]))); tile_of = lambda x, z: (int(x // TILE), int(z // TILE))
hexs = lambda v: [int(v[i:i + 2], 16) for i in (1, 3, 5)]


def terrain(roads, water, areas, homes):
    """Bare ground, streets levelled across their width, rivers dug in."""
    nx, nz = int((XMAX - XMIN) / STEP) + 1, int((ZMAX - ZMIN) / STEP) + 1; X, Z = np.meshgrid(XMIN + np.arange(nx) * STEP, ZMIN + np.arange(nz) * STEP); h = bare_ground(X, Z).astype(np.float64); m = dict(x0=XMIN, z0=ZMIN, step=STEP, nx=nx, nz=nz, min=0.)
    at = lambda x, z: C.height(C.Drape(h, m), x, z); P, Y, HW = [], [], []
    for r in roads:
        if r['t'] not in CAR or r.get('b') or r.get('ly', 0) < 0: continue
        l = line(r); n = max(2, int(l.length / 3) + 1); q = np.array([l.interpolate(t, normalized=True).coords[0] for t in np.linspace(0, 1, n)]); P.append(q); Y.append(ndimage.gaussian_filter1d(at(*q.T), 5, mode='nearest')); HW.append(np.full(n, r['w'] / 2))
    P, Y, HW = np.concatenate(P), np.concatenate(Y), np.concatenate(HW); d, j = cKDTree(P).query(np.c_[X.ravel(), Z.ravel()], k=4, distance_upper_bound=16, workers=6); j = np.minimum(j, len(P) - 1); w = np.where(np.isfinite(d), 1 / (np.where(np.isfinite(d), d, 1) + .5) ** 2, 0); ok = np.isfinite(d[:, 0]); hr = (w * Y[j]).sum(1) / np.maximum(w.sum(1), 1e-9); k = np.clip(1 - (np.where(ok, d[:, 0], 99) - HW[j[:, 0]] - 1.5) / 7, 0, 1); k = (k * k * (3 - 2 * k)).reshape(h.shape); h = h * (1 - k) + np.where(ok, hr, 0).reshape(h.shape) * k
    if os.environ.get('RELIEF') != '0':      # open ground is never a table top: mounds and dips, higher in woods and on the hills, none at streets, homes, pitches, water and squares
        rg = np.random.default_rng(7); wave = lambda s_: (lambda q: q / q.std())(ndimage.gaussian_filter(rg.standard_normal(h.shape), s_ / STEP)); keep = lambda gs: ndimage.distance_transform_edt(np.array(C.raster([(p, 1) for p in gs], (XMIN - STEP / 2, ZMIN - STEP / 2, XMAX + STEP / 2, ZMAX + STEP / 2), STEP, 0))[:nz, :nx] == 0) * STEP
        flat_ = np.minimum(keep(homes) - 3, keep([p.buffer(3) for k_, p in areas if k_ in ('pitch', 'playground', 'water')] + [line(r).buffer(4) for r in roads if r['t'] in ('rail', 'tram') or r.get('b') or r['t'] == 'steps']) - 2); gd = np.where(ok, d[:, 0] - HW[j[:, 0]], 16).reshape(h.shape) - 2; r_ = np.clip(np.minimum(flat_ / 13, gd / 10), 0, 1); r_ = r_ * r_ * (3 - 2 * r_)
        wild = np.array(C.raster([(p, 1) for k_, p in areas if k_ == 'wood'], (XMIN - STEP / 2, ZMIN - STEP / 2, XMAX + STEP / 2, ZMAX + STEP / 2), STEP, 0))[:nz, :nx] > 0; hill = np.clip((np.hypot(*np.gradient(ndimage.gaussian_filter(h, 8), STEP)) - .05) / .1, 0, 1); inn = np.array(C.raster([(CORE, 1)], (XMIN - STEP / 2, ZMIN - STEP / 2, XMAX + STEP / 2, ZMAX + STEP / 2), STEP, 0))[:nz, :nx] > 0
        amp = np.where(inn, .22, .42) + .45 * np.maximum(wild, hill) * ~inn; h += (wave(14) + .42 * wave(6.5)) * amp * r_
    kc = k; W = []      # banks stay level under paths and at both ends of a bridge
    for r in roads:
        if r.get('ly', 0) < 0 or r['t'] == 'steps' or (r['t'] in CAR and not r.get('b')): continue
        l = line(r); q = [l.interpolate(t).coords[0] for t in (np.arange(0, l.length, 2.5) if not r.get('b') else (0, 2, 4, max(0, l.length - 4), max(0, l.length - 2), l.length))]; W += [(*c, r['w'] / 2) for c in q]
    W = np.array(W); d2, j2 = cKDTree(W[:, :2]).query(np.c_[X.ravel(), Z.ravel()], distance_upper_bound=12, workers=6); kp = np.clip(1 - (np.where(np.isfinite(d2), d2 - W[np.minimum(j2, len(W) - 1), 2], 99) - 1.5) / 4.5, 0, 1).reshape(h.shape); k = np.maximum(k, kp * kp * (3 - 2 * kp))
    h, level, wet = C.carve(h, m, water, k, kc); dry = ~ndimage.binary_dilation(wet, iterations=2); hb = ndimage.gaussian_filter(np.where(dry, h, 0), 5) / np.maximum(ndimage.gaussian_filter(dry.astype(float), 5), 1e-6)
    return np.round(h, 2), level, np.where(dry, h, hb), m


LAY = json.loads((ROOT / 'raw/mly/layout.json').read_text()) if (ROOT / 'raw/mly/layout.json').exists() else {}


STOPS = json.loads(gzip.open(ROOT / 'public/data/transit.bin').read())['stops'] if (ROOT / 'public/data/transit.bin').exists() else []


FRONTS = json.loads((ROOT / 'raw/pano/fronts.json').read_text())      # every opening of the photographed fronts in the centre (tools/photo_walls.py)
GLASS = {237823687: 1, 276704406: 1}      # towers with a glass skin: BCR, Technical University
KIND = {1225022376: 'core'}
BROOK = {'canal': 4.6, 'stream': 2.2, 'river': 6., 'drainage_channel': 1.4, 'ditch': 1.2}      # water mapped as a line only: a strip on the ground, the Mill Canal between low walls
MON = json.loads((ROOT / 'tools/monuments.json').read_text())      # monuments modelled after street photos (tools/blender/monuments.py)
for m_ in MON:
    for i_ in m_.get('hide', []): LANDMARKS[i_] = dict(hide=2)
    fixes.FIX['no_trees'].append([m_['x'], m_['z'], max(4, m_.get('c', 2) + 3, 14 if m_['m'] == 'mihai_viteazul' else 0)]); fixes.FIX['no_things'].append([m_['x'], m_['z'], max(4, m_.get('c', 2) + 2, 13 if m_['m'] == 'mihai_viteazul' else 0)])
GOTHIC = {239848746, 12141980}      # churches with pointed windows; the others have round arches

def photo_things():
    """Signs, lamps, poles, bins and benches recognised in street photos (tools/mly_features.py): several sightings of the same thing become one."""
    f = ROOT / 'raw/mly/features.json'
    if not f.exists(): return []
    SG = {'information--pedestrians-crossing--g1': 'sign_cross', 'regulatory--no-stopping--g1': 'sign_nostop', 'regulatory--no-parking--g1': 'sign_nostop', 'regulatory--yield--g1': 'sign_yield', 'regulatory--stop--g1': 'sign_stop', 'regulatory--no-entry--g1': 'sign_noentry', 'information--parking--g1': 'sign_parking', 'information--parking--g5': 'sign_parking', 'object--traffic-sign--information-parking': 'sign_parking', 'regulatory--priority-road--g1': 'sign_prio', 'regulatory--one-way-straight--g1': 'sign_oneway', 'regulatory--keep-right--g1': 'sign_keep', 'regulatory--pass-on-either-side--g1': 'sign_keep', 'regulatory--go-straight--g1': 'sign_ahead', 'regulatory--maximum-speed-limit-30--g1': 'sign_30', 'regulatory--maximum-speed-limit-50--g1': 'sign_50', 'regulatory--no-left-turn--g1': 'sign_noleft', 'regulatory--no-right-turn--g1': 'sign_noright', 'regulatory--bicycles-only--g1': 'sign_bike', 'regulatory--roundabout--g1': 'sign_roundabout', 'warning--pedestrians-crossing--g1': 'sign_warn', 'warning--traffic-signals--g1': 'sign_warn', 'warning--bicycles-crossing--g4': 'sign_warn', 'warning--roundabout--g1': 'sign_warn', 'warning--road-bump--g1': 'sign_bump', 'information--general-directions--g1': 'sign_way', 'object--traffic-sign--direction-front': 'sign_way'}
    OB = {'object--street-light': ('lamp', 11), 'object--support--utility-pole': ('pole', 11), 'object--trash-can': ('bin', 6), 'object--bench': ('bench', 4), 'object--junction-box': ('utilbox', 6), 'object--mailbox': ('mailbox', 15), 'object--bike-rack': ('bikerack', 6), 'object--manhole': ('manhole', 3), 'object--catch-basin': ('manhole', 3)}; kept = {}; out = []
    for x, z, k, d, seen in sorted(json.loads(f.read_text()), key=lambda q: -(q[4] if isinstance(q[4], (int, float)) else 0)):
        n, R_ = (SG[k], 9) if k in SG else OB.get(k, (None, 0))
        if not n: continue
        if n == 'sign_way': R_ = 45
        g = 'post' if n in ('lamp', 'pole') else n; L_ = kept.setdefault((g, int(x // 20), int(z // 20)), []); near = [q for i in (-1, 0, 1) for j in (-1, 0, 1) for q in kept.get((g, int(x // 20) + i, int(z // 20) + j), [])]
        if any(math.dist(q, (x, z)) < R_ for q in near): continue
        L_.append((x, z)); out.append((r2(x), r2(z), n))
    return out


THINGS, ADDED = photo_things(), fixes.things()


def road_extras(t, r):
    """Speed limit, bus lanes (right-hand lane forward 1, backward 2) and the arrows of the turning lanes."""
    ms = t.get('maxspeed', ''); o = {'sp': int(ms) if ms.isdigit() else 50 if ms == 'RO:urban' else 0}; g = t.get; bus = 0; des = lambda k: g(k, '').split('|')[-1] == 'designated' or 'designated' in g(k, '').split('|')[-2:]
    if g('cycleway:right') == 'share_busway' or g('cycleway:both') == 'share_busway' or g('cycleway') == 'share_busway' or g('busway') == 'lane' or g('busway:right') == 'lane' or des('bus:lanes:forward') or des('bus:lanes') or des('lanes:bus') : bus |= 1
    if not r['o'] and (g('cycleway:left') == 'share_busway' or g('cycleway:both') == 'share_busway' or g('busway') == 'lane' or des('bus:lanes:backward')): bus |= 2
    o['bl'] = bus if r['l'] >= (2 if r['o'] else 3) else 0; o['tf'] = g('turn:lanes:forward') or (g('turn:lanes') if r['o'] else '') or ''; o['tb'] = g('turn:lanes:backward', ''); return o


FH = {'core': 4.2, 'church': 4.2, 'industrial': 4.6, 'public': 3.4, 'canopy': 4.4, 'garages': 2.6, 'greenhouse': 3.4}


def corrected(sh, fx, src, p):
    """what somebody saw in a street photo (tools/fix) goes before every rule"""
    k = fx.get('k', sh['kind']); new = k != sh['kind']; fh = fx.get('fh') or (FH.get(k, 3.) if new else sh['fh']); wall, lv = sh['wall'], sh['lv']; seen_ = src in ('photo', 'street photo', 'osm height')
    if 'wh' in fx: wall = fx['wh']; lv = fx.get('lv') or max(1, round((wall - .5) / fh)); fh = fx.get('fh') or min(6., max(2.5, round((wall - .5) / lv, 2)))
    elif 'lv' in fx or 'fh' in fx: lv = fx.get('lv', lv); wall = lv * fh + .6
    elif new: lv, wall = (max(1, round((wall - .5) / fh)), wall) if seen_ and k not in ('canopy', 'garages', 'small') else (lv, lv * fh + .6)
    if k in ('canopy', 'garages', 'small') and 'wh' not in fx and 'lv' not in fx: lv, wall = 1, fh + (.0 if k == 'canopy' else .1)
    roof = fx.get('roof') or (sh['roof'] if not new else 'flat' if k in ('block', 'industrial', 'small', 'canopy', 'garages', 'greenhouse') or k == 'public' and p.area > 900 else 'hip'); rc = fx.get('rc') or (sh['rcol'] if (roof == 'flat') == (sh['roof'] == 'flat') else FLATROOF[0] if roof == 'flat' else TILE_COL[0]); sh.update(kind=k, fh=fh, lv=lv, wall=round(wall, 2), roof=roof, rcol=rc)


def street_level(B, roads, ter):
    """Doors and shops stand at the height of the pavement in front of them: the ground along the walls that face a street, main streets first ({building: height})."""
    CL = {'primary': 4, 'secondary': 4, 'trunk': 4, 'tertiary': 3, 'pedestrian': 3, 'residential': 1.5, 'living_street': 1.5, 'unclassified': 1.5, 'service': .3}; R_ = [r for r in roads if r['t'] in CL and not r.get('b') and r.get('ly', 0) >= 0]; L_ = np.array([line(r) for r in R_]); tr = STRtree(L_); W = np.array([r['w'] for r in R_]); C_ = np.array([CL[r['t']] for r in R_]); n_, M, NN, LL, YY = [], [], [], [], []
    for n, (_, _, p) in enumerate(B):
        e = ring_list(p)[0]
        for s, t in zip(e, e[1:] + e[:1]):
            L = math.dist(s, t)
            if L > 1.5: n_.append(n); M.append(((s[0] + t[0]) / 2, (s[1] + t[1]) / 2)); NN.append(((t[1] - s[1]) / L, -(t[0] - s[0]) / L)); LL.append(L); YY.append((ter.at(*s) + ter.at(*t)) / 2)
    n_, M, NN, LL, YY = map(np.array, (n_, M, NN, LL, YY)); P = shapely.points(M); (i, j), d = tr.query_nearest(P, max_distance=24, return_distance=True, all_matches=False); q = shapely.get_coordinates(shapely.line_interpolate_point(L_[j], shapely.line_locate_point(L_[j], P[i]))) - M[i]; cos = (q * NN[i]).sum(1) / np.maximum(d, .1); ok = (d - W[j] / 2 < 9) & (cos > .55); i, j, cos = i[ok], j[ok], cos[ok]; w = LL[i] * C_[j] * cos; best = {}
    for a, c in zip(n_[i], C_[j]): best[a] = max(best.get(a, 0), c)
    w = np.where(C_[j] >= np.array([best[a] for a in n_[i]]) * .7, w, 0); S = np.zeros(len(B)); Y = np.zeros(len(B)); np.add.at(S, n_[i], w); np.add.at(Y, n_[i], w * YY[i]); return {int(n): float(Y[n] / S[n]) for n in np.flatnonzero(S)}


def world():
    BF = fixes.FIX['buildings']; els = fixes.elements(json.loads((ROOT / 'raw' / 'osm.json').read_text())['elements'], lambda x, z: (LAT0 - z / KZ, LON0 + x / KX)); rows, brooks = [], []; big = PLAY.buffer(60); areas, B, roads, nodes, lots, fences, spots, plines = [], [], [], [], [], [], [], []
    for el in els:
        tags = el.get('tags') or {}
        if el['type'] == 'node': nodes.append((el['id'], *proj(el['lat'], el['lon']), tags)); continue
        if tags.get('man_made') in ('chimney', 'water_tower', 'tower') and 'building' not in tags: tags = {**tags, 'building': 'tower_', 'height': tags.get('height') or {'chimney': '45', 'water_tower': '26', 'tower': '18'}[tags['man_made']]}
        if 'building' in tags:
            if tags['building'] != 'no' and not tags.get('building:part'):
                for p in polys_of(element_polygon(el)):
                    p = p.simplify(.2, preserve_topology=True)
                    if p.area < 8 or not PLAY.contains(p.centroid): continue
                    p = max(polys_of(p.buffer(0)) or [None], key=lambda q: q.area if q else 0)
                    if p and not BF.get(str(el['id']), {}).get('remove'): B.append((el['id'], tags, p))
            continue
        what = 'play' if tags.get('leisure') == 'playground' else 'pitch' if tags.get('leisure') == 'pitch' else 'fuel' if tags.get('amenity') == 'fuel' else 'fountain' if tags.get('amenity') == 'fountain' else 'waste' if tags.get('amenity') in ('recycling', 'waste_disposal') else None
        if what:
            for p in polys_of(element_polygon(el))[:1]:
                q = list(p.minimum_rotated_rectangle.exterior.coords); a_, b_ = (q[0], q[1]), (q[1], q[2]); a_, b_ = (a_, b_) if math.dist(*a_) >= math.dist(*b_) else (b_, a_); c_ = p.minimum_rotated_rectangle.centroid; spots.append((what, c_.x, c_.y, math.atan2(a_[1][1] - a_[0][1], a_[1][0] - a_[0][0]), math.dist(*a_), math.dist(*b_), tags.get('sport', '')))
        if tags.get('power') == 'line' and el['type'] == 'way': plines.append((way_coords(el), el['nodes']))
        k = area_kind(tags)
        if k and tags.get('tunnel') != 'culvert':
            for p in polys_of(element_polygon(el)):
                p = p.simplify(.25, preserve_topology=True)
                if p.area >= 4 and p.is_valid and big.intersects(p): areas.append((k, p))
        if tags.get('amenity') == 'parking' and tags.get('parking') not in ('underground', 'multi-storey'): lots += polys_of(element_polygon(el))
        if el['type'] != 'way' or len(el['geometry']) < 2: continue
        bt = tags.get('barrier'); BT = {'fence': (0, 1.15), 'wall': (1, 2.), 'retaining_wall': (1, 1.2), 'city_wall': (2, 6.5), 'hedge': (3, 1.1)}
        if bt in BT:
            fk = {'mesh': 7, 'wire': 7, 'chain_link': 7, 'concrete': 8, 'wood': 5}.get(tags.get('fence_type', ''), 0) if bt == 'fence' else BT[bt][0]; fences.append((fk, num(tags.get('height')) or {7: 1.6, 8: 2.}.get(fk, BT[bt][1]), LineString(way_coords(el))))
        if tags.get('natural') == 'tree_row': rows.append(way_coords(el))
        if tags.get('waterway') in BROOK and tags.get('tunnel', 'no') == 'no': brooks.append((num(tags.get('width')) or BROOK[tags['waterway']], tags['waterway'] == 'canal', LineString(way_coords(el)))); continue
        if tags.get('railway') in ('tram', 'rail') and tags.get('tunnel') != 'yes': roads.append({'p': flat(way_coords(el)), 'w': 1.435, 't': 'tram' if tags['railway'] == 'tram' else 'rail', 'n': '', 'c': 0, 's': '', 'o': 0, 'l': 0, '_id': el['id'], '_nodes': el['nodes'], **({'el': 1} if tags.get('electrified') == 'contact_line' and tags.get('usage') == 'main' else {})}); continue
        if 'highway' not in tags: continue
        if el['id'] == 887819967: tags = {**tags, 'surface': 'paving_stones'}      # Bulevardul Eroilor is tagged sett, the photos show light slabs
        info = road_info(tags); pts = way_coords(el)
        if not info or not big.intersects(LineString(pts)): continue
        r = {'p': flat(pts), 'w': info['w'], 't': info['t'], 'n': tags.get('name', ''), 'c': info['cyc'], 's': info['s'], 'o': int(info['ow']), 'l': info['lanes'], '_id': el['id'], '_nodes': el['nodes']}
        r.update(road_extras(tags, r)); r.update(info['side'])
        if (r['t'] == 'cycleway' or r['c']) and (any('green' in str(v) for k_, v in tags.items() if 'colour' in k_) or tags.get('surface', 'asphalt') == 'asphalt' and math.hypot(*pts[len(pts) // 2]) < 1700): r['cg'] = 1      # bike lanes are painted green in the centre only
        if tags.get('trolley_wire') == 'yes': r['tw'] = 1
        if tags.get('bridge', 'no') != 'no': r['b'] = 1
        if num(tags.get('layer')) and not r.get('b'): r['ly'] = int(float(tags['layer'].split(';')[0]))
        roads.append(r)
    del els; say('map read:', len(B), 'buildings', len(roads), 'ways', len(areas), 'areas')
    tree = STRtree([b[2] for b in B]); kept = set()
    for i in sorted(range(len(B)), key=lambda i: -B[i][2].area):
        p = B[i][2]; dup = [j for j in tree.query(p) if j in kept and p.intersection(B[j][2]).area > .8 * min(p.area, B[j][2].area)]
        if not dup or B[i][0] >= 9e12: kept.add(i)      # a tower added by hand may stand on its podium
        elif len(dup) == 1 and p.interiors and not B[dup[0]][2].interiors and Polygon(p.exterior).area > .8 * B[dup[0]][2].area: kept.discard(dup[0]); kept.add(i)   # mapped twice: keep the version with the courtyard
    B = [B[i] for i in sorted(kept)]; bp = [b[2] for b in B]; water = [p for k, p in areas if k == 'water' and p.area > 60]
    wide = unary_union(water).buffer(1.5); brooks = [(w, c, q) for w, c, l in brooks for d in [l.difference(wide)] for q in getattr(d, 'geoms', [d]) if q.geom_type == 'LineString' and q.length > 6 and big.intersects(q)]
    for w, c, l in brooks:
        if c: fences += [(k, h_, q) for g in (1, -1) for d in [l.simplify(.3).offset_curve(g * (w / 2 + .15))] for q in getattr(d, 'geoms', [d]) if q.geom_type == 'LineString' and q.length > 2 for k, h_ in ((1, .42), (0, 1.12))]
    print('brooks', len(brooks), round(sum(l.length for _, _, l in brooks)), 'm')
    h, level, hb, m = terrain(roads, water, areas, bp); ter, tb = Terrain(h, m), Terrain(hb, m); say('terrain', round(h.min(), 1), 'to', round(h.max(), 1), 'm'); B = church.split(B, ter); stadium.register(LANDMARKS); stadium.export(B); bp = [b[2] for b in B]
    np.save(ROOT / 'build' / 'terrain.npy', h.astype(np.float32))
    for r in roads:
        if r.get('b'): r['b'] = [r2(tb.at(*r['p'][:2])), r2(tb.at(*r['p'][-2:]))]
    # ---- heights, colours and roofs of all buildings
    real = {}; f = ROOT / 'raw' / 'pano' / 'walls.json'; J = lambda n: json.loads((ROOT / 'raw' / 'pano' / n).read_text()) if (ROOT / 'raw' / 'pano' / n).exists() else {}
    if f.exists():   # eave heights measured in the street photos (tools/facades_real.py); indices refer to raw/pano/order.json
        order, trim = J('order.json'), J('trim.json')
        for k_, w in J('walls.json').items():
            if k_ in trim: w['eave'] = trim[k_]; w['strong'] = max(w['strong'], 3); w['spread'] = min(w['spread'], 2)
            real.setdefault(order[w['b']], []).append(w)
    colours = {k: '#%02x%02x%02x' % tuple(int(min(235, (c * .55 + sum(v) / 3 * .45 * (1.05, 1., .93)[i]) * (170 + 52 * max(0, 1 - 3.2 * (max(v) - min(v)) / max(v))) / max(60, sum(v) / 3))) for i, c in enumerate(v)) for k, v in J('colours.json').items()}
    # street photos of the whole city (tools/mly_apply.py): measured heights and wall colours; buildings nobody photographed take the colour of a measured neighbour of their kind
    f = ROOT / 'raw' / 'mly' / 'final.json'; MLY = json.loads(f.read_text()) if f.exists() else {}; PANO = set(colours); colours = {**{k: v['col'] for k, v in MLY.items() if 'col' in v}, **colours}; KC = {}
    for id_, tags, p in B:
        if str(id_) in colours: k_ = building_shape({'id': id_}, tags, p)['kind']; KC.setdefault(k_, []).append((p.centroid.x, p.centroid.y, colours[str(id_)]))
    KC = {k: (cKDTree([q[:2] for q in v]), [q[2] for q in v]) for k, v in KC.items() if len(v) > 12}
    # paint and roof colours that somebody read off street photos (tools/fix) are far better than the measured ones: every other building takes one from its neighbourhood and kind
    seen_c, seen_r = {}, {}; vec = lambda c: np.array(hexs(c), float)
    for id_, tags, p in B:
        fx = BF.get(str(id_), {})
        if ('c' in fx or 'rc' in fx) and fixes.witnessed(fx):
            k_ = fx.get('k') or building_shape({'id': id_}, tags, p)['kind']
            if 'c' in fx: seen_c.setdefault(k_, []).append((p.centroid.x, p.centroid.y, fx['c']))
            if 'rc' in fx and fx.get('roof') != 'flat' and k_ in ('house', 'mid', 'core', 'public'): seen_r.setdefault(k_, []).append((p.centroid.x, p.centroid.y, fx['rc']))
    PC, PR = ({k: (cKDTree([q[:2] for q in v]), [q[2] for q in v]) for k, v in d.items() if len(v) > 24} for d in (seen_c, seen_r)); print('colours read from photos', {k: len(v[1]) for k, v in PC.items()}, 'roofs', {k: len(v[1]) for k, v in PR.items()})
    def paint_like(P_, kind, id_, p, hint=None):
        if kind not in P_: return None
        t, c = P_[kind]; d, i = t.query((p.centroid.x, p.centroid.y), min(16 if hint is None else 24, len(c))); w = np.exp(-d / 700) + 1e-6
        if hint is not None: h_ = vec(hint) - np.mean(vec(hint)); w = w * np.exp(-np.array([np.linalg.norm(vec(c[j]) - vec(c[j]).mean() - 1.5 * h_) for j in i]) / 14)
        j = i[min(len(i) - 1, int(np.searchsorted(np.cumsum(w) / w.sum(), seed(id_, 23))))]; f_ = .96 + .08 * seed(id_, 24); return '#%02x%02x%02x' % tuple(int(min(246, v * f_)) for v in hexs(c[j]))
    def near_colour(kind, id_, p, own):
        if kind not in KC: return own
        t, c = KC[kind]; d, i = t.query((p.centroid.x, p.centroid.y), min(9, len(c))); ok = [c[j] for q, j in zip(d, i) if q < 900]
        return ok[int(seed(id_, 21) * len(ok)) % len(ok)] if len(ok) > 2 and seed(id_, 22) < .85 else own
    recs, jobs, src = [], [], {}; YT = street_level(B, roads, ter)
    for bn, (id_, tags, p) in enumerate(B):
        el = {'id': id_}; sh = building_shape(el, tags, p); s_, wall = height_of(el, tags, sh, real.get(id_, []), None); ph_ = MLY.get(str(id_), {}).get('wall')
        if ph_ and s_ != 'photo' and s_ != 'osm height' and (s_ != 'osm storeys' or abs(ph_ - wall) < .35 * wall): s_, wall = 'street photo', ph_
        if sh['kind'] == 'core' and wall > 21 and id_ not in LANDMARKS: sh.update(kind='block', fh=3.0, roof='flat')      # the modernist blocks in the centre
        s_ = 'learned storeys' if s_ == 'guess' and str(id_) in STOREYS and not sh['core'] else s_; src[s_] = src.get(s_, 0) + 1; sh.update(wall=wall, lv=max(1, round((wall - .5) / sh['fh']))); lm = LANDMARKS.get(id_, {})
        fx = BF.get(str(id_), {}); fr = FRONTS.get(str(id_)) if not {'k', 'lv', 'wh', 'look'} & set(fx) else None; g_ = GLASS.get(id_) or fx.get('glass')
        if fr and 'wh' in fr and not lm.get('flat'): wall = fr['wh']; sh.update(wall=wall)
        if fr and not lm: sh.update(kind=KIND.get(id_, sh['kind']), lv=max(fr['lv'], 1), fh=round((wall - .4) / max(fr['lv'], 1), 2)) if .55 * wall < fr['lv'] * 3.9 < 1.7 * wall and KIND.get(id_, sh['kind']) != 'block' else None
        if id_ in KIND and fr: sh.update(kind=KIND[id_], roof='hip', fh=round((wall - .4) / max(1, fr['lv']), 2), lv=fr['lv'])
        if tags['building'] == 'tower_': sh.update(kind='stone', col='#b9b2a6', roof='flat')
        if lm.get('wall'): sh.update(wall=lm['wall'], kind=lm['kind'], roof='flat' if lm.get('flat') else 'hip', lv=max(1, round(lm['wall'] / sh['fh'])))
        if lm.get('kind') == 'stone': sh.update(col='#b9ab90')
        if sh['kind'] == 'church': sh.update(rcol='#8a4230')
        if fx: corrected(sh, fx, s_, p)
        elif sh['kind'] == 'canopy': sh.update(wall=round(sh['fh'], 1))
        ys = [ter.at(x, z) for x, z in p.exterior.coords]; yt = lm.get('yt') or (None if lm else YT.get(bn)) or sum(ys) / len(ys); roof = 'hip' if sh['roof'] == 'gable' else sh['roof']; sh.update(col=lm.get('col', sh['col'])); short = min(facing(p, (1, 0))[4:]); tan = lm.get('tan') or {'core': .72, 'church': 1.0, 'house': .62, 'mid': .6}.get(sh['kind'], .55)
        rec = dict(id=id_, y=r2(min(ys)), yt=r2(yt), wh=r2(sh['wall']), lv=sh['lv'], fh=sh['fh'], k=sh['kind'], c=fx['c'] if fx.get('c') else colours[str(id_)] if str(id_) in colours and lm.get('kind', 'core') == 'core' else sh['col'] if lm or tags.get('building:colour') else near_colour(sh['kind'], id_, p, sh['col']), rc=sh['rcol'])
        if tags.get('name'): rec['n'] = tags['name']
        if lm.get('nw'): rec['nw'] = 1      # walls without the usual windows: a model brings them
        if fr and not lm.get('front_model') and not lm.get('nw'): rec['fw'] = [w[:6] for w in fr['w']]; rec.update({k: v for k, v in (('c', fr['c']), ('gc', fr['gc'])) if v}); rec['cc'] = 1
        if g_: rec['gl'] = 1
        if fx.get('c'): rec['cc'] = 1
        elif not lm and not fr and not tags.get('building:colour') and str(id_) not in PANO:
            c_ = paint_like(PC, sh['kind'], id_, p, colours.get(str(id_)))
            if c_: rec['c'] = c_; rec['cc'] = 1
        if not fx.get('rc') and not lm and not tags.get('roof:colour') and roof == 'hip': rec['rc'] = paint_like(PR, sh['kind'], id_, p) or rec['rc']
        if fx.get('look'): rec['lk'] = fx['look']
        if 'shops' in fx: rec['s'] = int(fx['shops'])
        if fx.get('c') and 'fw' in rec: rec['c'] = fx['c']; rec['fw'] = [w[:5] + ([[fx['c'], fx.get('gc') or w[5][1]]] if len(w) > 5 and w[5] else []) for w in rec['fw']]      # what somebody saw later goes before the measured front
        if sh['kind'] == 'church' and id_ not in GOTHIC: rec['ar'] = 1
        if fx.get('gc'): rec['gc'] = [round(100 * (fx.get('gch') or (sh['fh'] if sh['lv'] > 1 else .9))), fx['gc']]; rec['cc'] = 1
        if id_ == 227338615: rec['rel'] = 1      # the Telephone Palace: a skin of stone blocks at different depths
        ly = LAY.get(str(id_))      # windows, balconies and storeys measured in street photos (tools/fac_apply.py)
        if ly and 'w' in ly and not lm and not (fr and 'wh' in fr) and sh['kind'] != 'industrial' and abs(ly['g0'] + (ly['lv'] - 1) * ly['fh'] - rec['wh']) < 3.2: rec.update(lv=ly['lv'], fh=ly['fh'], g0=ly['g0'], mw=ly['w'])
        if ly and ly.get('st'): rec['st'] = ly['st']
        if ly and ly.get('bd') and 'mw' in rec: rec['bd'] = ly['bd']
        if fx.get('bands'): rec['bd'] = fx['bands']
        if tags.get('addr:housenumber'): rec['hn'] = tags['addr:housenumber'][:6]
        if lm.get('model') or lm.get('hide'): rec.update(hide=1, wh=18, k='church', yt=r2(max(ys))); jobs.append(None)
        elif roof == 'hip':
            tan = min(fx.get('pitch', tan), 11 / max(short / 2, 1)) if not lm.get('tan') else tan; s = p.simplify(.35); s = s if s.is_valid and s.geom_type == 'Polygon' and len(s.exterior.coords) > 3 else p; e2, h2 = ring_list(s); rec['t'] = round(tan, 3)
            jobs.append([rec['t'], sh['roof'] == 'gable' if fx.get('roof') else not lm.get('hip') and not fr and sh['kind'] in ('house', 'core', 'mid', 'church') and seed(id_, 9) < (.75 if sh['kind'] != 'core' else .5), flat(e2) if Polygon(e2).exterior.is_ccw else flat(e2[::-1]), [flat(x if not Polygon(x).exterior.is_ccw else x[::-1]) for x in h2]])
        else: jobs.append(None); rec['f'] = 1 if roof == 'flat' else 2
        recs.append((rec, tags, lm, yt + sh['wall'] + (short / 4 * tan if roof == 'hip' else 0)))
    say('height sources', src); R = C.roofs([j for j in jobs if j]); it = iter(R); roofs = [next(it) if j else None for j in jobs]; say('roofs', len(R))
    # ---- route graph: ways split at shared nodes; flag 1 = not for bikes (runs through a wall, or cut off from the rest)
    open_ = {n for n, q in enumerate(recs) if q[0]['k'] == 'canopy'}; btree = STRtree(bp); cnt, nid, N, E = {}, {}, [], []      # open_: roofs on posts, streets run on under them
    for r in roads:
        for n in r['_nodes']: cnt[n] = cnt.get(n, 0) + 1
    def node(n, x, z):
        if n not in nid: nid[n] = len(N); N.append([round(x, 1), round(z, 1), round(ter.at(x, z), 1)])
        return nid[n]
    for ri, r in enumerate(roads):
        if r['t'] in ('tram', 'rail'): continue
        P_ = list(zip(r['p'][::2], r['p'][1::2])); s0 = 0; ids = r['_nodes']
        for i in range(1, len(P_)):
            if i < len(P_) - 1 and cnt[ids[i]] < 2: continue
            l = LineString(P_[s0:i + 1]).buffer(.36, cap_style='flat'); hit = any(k not in open_ and bp[k].buffer(-.2).intersection(l).area > .1 for k in btree.query(l)) if not r.get('b') and r.get('ly', 0) >= 0 else r.get('ly', 0) < 0; E.append([node(ids[s0], *P_[s0]), node(ids[i], *P_[i]), ri, s0, i, int(hit or r['t'] in ('motorway', 'motorway_link'))]); s0 = i
    from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
    e = np.array([x[:2] for x in E if not x[5]]); _, lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (len(N), len(N))), directed=False); main = np.bincount(lab).argmax()
    for x in E: x[5] = x[5] or int(lab[x[0]] != main)
    say('graph', len(N), 'nodes', len(E), 'edges', sum(x[5] for x in E), 'closed to bikes')
    T = np.array([t for t in json.loads((ROOT / 'raw' / 'trees.json').read_text())]); gone = [(-1e9, 0)]; gf = ROOT / 'raw' / 'trees_gone.json'; gone += json.loads(gf.read_text()) if gf.exists() else []      # tools/check_trees.py
    new = fixes.trees() + [[x, z, 8.5, 0, 0, 1] for q in rows for x, z, _ in fixes.along(q, 8.5)]
    for r in roads:      # grass strips between street and pavement carry trees
        for bit, g in ((1, 1), (2, -1)):
            if r.get('vg', 0) & bit: new += [[x - g * math.cos(a) * (r['w'] / 2 + 1.1), z + g * math.sin(a) * (r['w'] / 2 + 1.1), 7.5, 0, 0, 1] for x, z, a in fixes.along(list(zip(r['p'][::2], r['p'][1::2])), 9.)[1:]]
    no = fixes.FIX['no_trees']; T = T[~np.any([np.hypot(T[:, 0] - x, T[:, 1] - z) < q for x, z, q in no], 0)] if no else T; old = cKDTree(T[:, :2]); new = [t for n, t in enumerate(new) if old.query(t[:2])[0] > 3.2]; T = np.vstack([T, new]) if new else T; T = T[(cKDTree(gone).query(T[:, :2])[0] > .8) & (np.abs(T[:, 0]) < 9e3)]; lines = [line(r) for r in roads]
    G.update(areas=areas, atree=STRtree([p for _, p in areas]), water=water, B=B, bp=bp, open=open_, btree=btree, recs=recs, roofs=roofs, roads=roads, lines=lines, rtree=STRtree(lines), nodes=nodes, spots=spots, plines=plines, lots=[l for l in lots if l.area > 60], fences=fences, brooks=brooks, ktree=STRtree([b_[2] for b_ in brooks]), h=h, level=level, m=m, ter=ter, dr=C.Drape(h, m), trees=T, cnt=cnt, N=N, E=E)
    G['bt'] = np.array([tile_of(p.centroid.x, p.centroid.y) for p in bp]); G['tt'] = np.floor(T[:, :2] / TILE).astype(int); G['nt'] = {}
    for n in nodes: G['nt'].setdefault(tile_of(n[1], n[2]), []).append(n)
    sn = [Point(x, z) for _, x, z, t in nodes if t.get('shop') or t.get('amenity') in ('restaurant', 'cafe', 'bar', 'pub', 'fast_food', 'pharmacy', 'bank', 'ice_cream', 'post_office', 'clinic', 'dentist', 'doctors', 'veterinary', 'bureau_de_change') or t.get('office')]; G['shops'] = STRtree(sn) if sn else None
    ad = [(Point(x, z), t['addr:housenumber'][:6]) for _, x, z, t in nodes if t.get('addr:housenumber')]; G['addr'] = STRtree([q for q, _ in ad]) if ad else None; G['addr_n'] = [n_ for _, n_ in ad]; en_ = [Point(x, z) for _, x, z, t in nodes if t.get('entrance') in ('main', 'yes', 'staircase') or t.get('building') == 'entrance']; G['ents'] = STRtree(en_) if en_ else None; print('addresses', len(ad), 'entrances', len(en_))
    G['yaw'] = {}; G['pl'] = []      # power lines: direction at every tower, and the spans with the height of their feet
    for c, ids in plines:
        for i_, (id_, (x, z)) in enumerate(zip(ids, c)): u, v = c[max(0, i_ - 1)], c[min(len(c) - 1, i_ + 1)]; G['yaw'][id_] = round(math.atan2(v[0] - u[0], v[1] - u[1]), 3)
        for (x, z), (X_, Z_) in zip(c, c[1:]): G['pl'].append((LineString([(x, z), (X_, Z_)]), [r2(x), r2(ter.at(x, z)), r2(z), r2(X_), r2(ter.at(X_, Z_)), r2(Z_)]))
    f = ROOT / 'raw' / 'shadow.npz'; q = np.load(f) if f.exists() else {}; G['ndvi'] = (q['ndvi'], q['b']) if 'ndvi' in q else None


def tile(key):
    try: return tile_(key)
    except Exception: import traceback; return key, traceback.format_exc()


def tile_(key):
    i, j = key; g = G; x0, z0 = i * TILE, j * TILE; T = box(x0, z0, x0 + TILE, z0 + TILE); near = T.buffer(45, join_style='mitre'); ter, m = g['ter'], g['m']; a, b = (i - I0) * N5, (j - J0) * N5; H = g['h'][b:b + N5 + 1, a:a + N5 + 1]; ml = dict(x0=x0, z0=z0, step=STEP, nx=N5 + 1, nz=N5 + 1, min=0.); dr = C.Drape(H, ml); O = np.array([x0 + TILE / 2, round((H.min() + H.max()) / 2), z0 + TILE / 2])
    areas = [(k, q) for n in g['atree'].query(near) for k, p in [g['areas'][n]] for q in polys_of(shapely.make_valid(p).intersection(near)) if q.area > 1]; bi = g['btree'].query(near); water = [p for k, p in areas if k == 'water']; roads = []
    for n in g['rtree'].query(near, 'intersects'):
        r = g['roads'][n]; l = g['lines'][n].intersection(near) if not r.get('b') else g['lines'][n]
        for q in getattr(l, 'geoms', [l]):
            if q.geom_type == 'LineString' and q.length > .05: roads.append({**r, 'p': flat(q.coords)})
    foot = unary_union([line(r).buffer(max(r['w'], 1.8) / 2 + .3, cap_style='flat') for r in roads if r['t'] not in CAR and r['t'] not in ('tram', 'rail')] + [line(r).buffer(r['w'] / 2 + .3) for r in roads if r['t'] in CAR]); bed = unary_union([l.buffer(w_ / 2, cap_style='flat') for n in g['ktree'].query(near) for w_, _, l in [g['brooks'][n]]]).intersection(near).difference(foot); bed = shapely.make_valid(bed)      # brooks run under streets and paths
    shopf = [n for n in bi if g['recs'][n][0]['k'] in ('core', 'public') or g['recs'][n][0]['k'] == 'mid' and np.hypot(*g['bp'][n].centroid.coords[0]) < 1700 or g['recs'][n][0]['k'] in ('mid', 'block') and (g['recs'][n][0].get('s') or 's' not in g['recs'][n][0] and g['shops'] is not None and len(g['shops'].query(g['bp'][n], 'dwithin', 4.5)))]
    surf, road_p, raised = C.streets(roads, areas, [g['bp'][n] for n in bi if n not in g['open']], water, near, CAR, CORE, bed, [g['bp'][n] for n in shopf]); chunks, covered = C.ground_mesh(surf, road_p, raised, dr, T, O)
    if water:
        lv = C.Drape(g['level'][b:b + N5 + 1, a:a + N5 + 1], ml); wt = unary_union(water).buffer(.8).intersection(T); P, t = lv.cells(wt, None)
        if len(P): W3 = np.concatenate([P[..., :1], lv.y(P, t)[..., None], P[..., 1:]], -1); nn = np.cross(W3[:, 1] - W3[:, 0], W3[:, 2] - W3[:, 0]); fl = nn[:, 1] < 0; W3[fl] = W3[fl][:, [0, 2, 1]]; chunks.append(dict(kind='water', p=np.round((W3 - O) * C.Q).astype('<i2').ravel()))
    bt_ = bed.intersection(T).difference(unary_union([g['bp'][n] for n in bi]).buffer(.3)) if not bed.is_empty else bed
    if not bt_.is_empty:
        P, t = dr.cells(bt_, None)
        if len(P): W3 = np.concatenate([P[..., :1], dr.y(P, t)[..., None] + .05, P[..., 1:]], -1); nn = np.cross(W3[:, 1] - W3[:, 0], W3[:, 2] - W3[:, 0]); fl = nn[:, 1] < 0; W3[fl] = W3[fl][:, [0, 2, 1]]; chunks.append(dict(kind='water', p=np.round((W3 - O) * C.Q).astype('<i2').ravel()))
    # ---- buildings that have their middle in this tile
    street = unary_union([road_p, raised.intersection(CORE_B)]); shapely.prepare(street); mine = np.flatnonzero((g['bt'] == key).all(1)); out, land, verts, faces, far = [], [], [], [], []; bp, btree = g['bp'], g['btree']
    for n in mine:
        rec, tags, lm, top = g['recs'][n]; p = bp[n]; rec = dict(rec); ext, holes = ring_list(p); rec.update(o=flat(ext), h=[flat(x) for x in holes]); cx, cz = p.centroid.x, p.centroid.y; L_ = lambda **k: land.append(k)
        for nm, x, z, rot, k, up in lm.get('extra', []) + fixes.FIX['buildings'].get(str(rec['id']), {}).get('extra', []): L_(m=nm, x=x, z=z, y=r2(ter.at(x, z) + up if up is not None else rec['yt'] + .1), r=rot, k=k, **({} if up or up is None else dict(c=5.6 if nm == 'st_michael_tower' else 3.9)))
        if lm.get('hide'):      # drawn by a model that is placed once for several buildings; 2 = not even a wall to bump into
            if lm['hide'] == 1: rec['ri'] = [0, 0, 0, 0]; rec['e'] = []; out.append(rec)
            continue
        if lm.get('model'): x, z, dx, dz, L, W = facing(p, lm['front']); L_(m=lm['model'], x=lm['at'][0], z=lm['at'][1], y=r2(rec['yt'] + .6), r=round(math.atan2(dx, dz), 4), k=lm['at'][2]); rec['ri'] = [0, 0, 0, 0]; rec['e'] = []; out.append(rec); continue
        if lm.get('front_model'): x, z, dx, dz, L, W = facing(p, lm['front']); L_(m=lm['front_model'], x=r2(x + dx * (L / 2 - .2)), z=r2(z + dz * (L / 2 - .2)), y=r2(ter.at(x + dx * L / 2, z + dz * L / 2)), r=round(math.atan2(dx, dz), 4), k=round(W / lm['width'], 3) if lm['width'] else 1.0, front=1)
        id_ = rec['id']
        if rec['k'] == 'church' and not lm and p.area > 90 and not rec.get('lk'):
            ortho = tags.get('denomination', '') in ('romanian_orthodox', 'orthodox', 'greek_catholic', 'romanian_greek_catholic') or id_ not in TOWERS and tags.get('denomination') is None; k, num_ = TOWERS.get(id_, (0, 1)); near_r = [r for r in roads if r['t'] in CAR | {'pedestrian', 'footway'}]; r0 = min(near_r, key=lambda r: line(r).distance(p)) if near_r else None; q = line(r0).interpolate(line(r0).project(Point(cx, cz))) if r0 else Point(cx, cz + 9); x, z, dx, dz, L, W = facing(p, (q.x - cx + 1e-3, q.y - cz)); k = k or max(.38, min(.8, W / 15)); f = L / 2 - 3.6 * k
            if ortho and id_ not in TOWERS: L_(m='ortho_dome', x=r2(cx), z=r2(cz), y=r2(rec['yt'] + rec['wh'] + .2), r=round(math.atan2(dx, dz), 4), k=round(max(.45, min(1.5, min(L, W) / 11)), 2))
            for sgn in ((0,) if num_ == 1 else (1, -1)) if not ortho or L > 24 or id_ in TOWERS else (): o = sgn * (W / 2 - 3.7 * k); tx, tz = x + dx * f - dz * o, z + dz * f + dx * o; L_(m='church_tower', x=r2(tx), z=r2(tz), y=r2(ter.at(tx, tz)), r=round(math.atan2(dx, dz), 4), k=round(k, 2), c=round(3.7 * k, 2))
        fl = []
        for ring in [ext, *holes]:
            e = ''
            for s, t in zip(ring, ring[1:] + ring[:1]): dx, dz = t[0] - s[0], t[1] - s[1]; L = math.hypot(dx, dz) or 1; mx, mz = (s[0] + t[0]) / 2, (s[1] + t[1]) / 2; nx, nz = dz / L, -dx / L; pt = Point(mx + nx * .5, mz + nz * .5); e += '2' if any(q != n and bp[q].contains(pt) for q in btree.query(pt)) else '0' if street.distance(Point(mx + nx, mz + nz)) < 9 else '1'
            fl.append(e)
        if not rec.get('hn') and g['addr'] is not None:      # house number from an address point in or at the building
            q_ = g['addr'].query(p, 'dwithin', 1.5)
            if len(q_): rec['hn'] = g['addr_n'][min(q_, key=lambda k_: p.distance(g['addr'].geometries[k_]))]
        if g['ents'] is not None:      # real entrances: [ring, edge, cm from the left end seen from the street]
            en = []
            for k_ in g['ents'].query(p, 'dwithin', 1.2):
                P_ = g['ents'].geometries[k_]; best_ = None
                for ri_, ring_ in enumerate([ring_list(p)[0], *ring_list(p)[1]]):
                    m_ = len(ring_)
                    for i_ in range(m_):
                        (ax, az), (bx, bz) = ring_[i_][:2], ring_[(i_ + 1) % m_][:2]; L_ = math.dist((ax, az), (bx, bz))
                        if L_ < 2.2: continue
                        t_ = min(1, max(0, ((P_.x - ax) * (bx - ax) + (P_.y - az) * (bz - az)) / L_ ** 2)); d_ = math.dist((ax + (bx - ax) * t_, az + (bz - az) * t_), (P_.x, P_.y))
                        if best_ is None or d_ < best_[0]: best_ = (d_, ri_, i_, int(100 * min(L_ - .9, max(.9, L_ * (1 - t_)))))
                if best_ and best_[0] < 1.3: en.append(list(best_[1:]))
            if en: rec['en'] = sorted(en)
        if 's' not in rec and g['shops'] is not None and len(g['shops'].query(p, 'dwithin', 4.5)): rec['s'] = 1      # the map knows a shop, bank or restaurant here
        rec['e'] = fl; r = g['roofs'][n]
        if not r: rec['f'] = rec.get('f', 1); rec.pop('t', None); v, ix = triangulate(p); r = dict(v=[c for x, z in v for c in (x, z, 0)], f=[ix[q:q + 3] for q in range(0, len(ix), 3)], g=[])
        v0, f0 = len(verts) // 3, len(faces); ox, oz = rec['o'][:2]; V = r['v']; verts += [c for q in range(0, len(V), 3) for c in (round((V[q] - ox) * 50), round((V[q + 1] - oz) * 50), round(V[q + 2] * 100))]
        for f in r['f']: faces += f if len(f) == 3 else [f[int(k)] for k in earcut.triangulate_float64(np.array([[V[k * 3], V[k * 3 + 1]] for k in f]), np.array([len(f)], np.uint32))]
        nf = len(faces) - f0; [faces.extend(f) for f in r['g']]; rec['ri'] = [v0, f0, nf, len(faces) - f0 - nf]; out.append(rec)
        if p.area > 45 and rec['wh'] > 2.9 and rec['k'] != 'canopy': far.append((rec, p))
    # ---- trees; thinned out in the woods, where thousands would stand on one tile
    bun = unary_union([bp[n] for n in bi if n not in g['open']]).buffer(.6); shapely.prepare(bun); wet = unary_union([*[p.buffer(-1) for p in water], bed]); shapely.prepare(road_p); wood = unary_union([p for k, p in areas if k == 'wood']).buffer(1); shapely.prepare(wood); trees, seen = [], set(); W_ = g['trees'][(np.abs(g['tt'] - key) <= 1).all(1)]; inT = (np.floor(W_[:, :2] / TILE) == key).all(1); gap = 2.2 if inT.sum() < 900 else 3.2; gw = 6.5 if inT.sum() < 1600 else 8.5
    for x, z, t, r, leaf, mapped in sorted(W_[inT].tolist(), key=lambda t: (-t[5], -t[2])):
        if shapely.contains_xy(bun, x, z) or shapely.contains_xy(wet, x, z): continue
        if shapely.contains_xy(road_p, x, z):
            if mapped: continue
            e = road_p.boundary; q = e.interpolate(e.project(Point(x, z))); d = q.distance(Point(x, z))     # crowns lean over the street: move the trunk to the kerb
            if d > 2.5: continue
            x, z = q.x + (q.x - x) / max(d, .01) * .7, q.y + (q.y - z) / max(d, .01) * .7
            if shapely.contains_xy(road_p, x, z) or shapely.contains_xy(bun, x, z): continue
        w = shapely.contains_xy(wood, x, z); c = gw if w else gap; k = (w, round(x / c), round(z / c))
        if k in seen and not mapped: continue
        seen.add(k); s_ = seed(round(x * 7 + z * 13), 3); t = t or 5.6 + s_ * 2.6; r = (r or 2.1) * (1.45 if w else 1); lf = int(leaf); lo_, hi_ = {2: (.2, .32), 3: (.1, .13), 4: (.45, .6), 5: (.13, .2)}.get(lf, (.2, .62)); trees.append([r2(x), r2(z), round(t, 1), lf or (1 if w and s_ < .1 else 0), round(min(max(r, lo_ * t), hi_ * t), 1)])
    if g['ndvi'] is not None:      # small trees the canopy map does not know: where the summer pictures are green, close to homes
        nd, bb = g['ndvi']; hh, ww = nd.shape; homes = [bp[n] for n in mine if g['recs'][n][0]['k'] in ('block', 'house', 'mid', 'public')]; ht = STRtree(homes) if homes else None; have = cKDTree(np.array([t[:2] for t in trees] or [(1e9, 0)])); wo = unary_union([p for k, p in areas if k in ('pitch', 'playground', 'wood')]) if areas else Polygon(); shapely.prepare(wo); rg = np.random.default_rng(abs(i * 1000 + j)); new = []
        for gx in np.arange(x0 + 3, x0 + TILE, 6.5):
            for gz in np.arange(z0 + 3, z0 + TILE, 6.5):
                x, z = gx + rg.uniform(-2.6, 2.6), gz + rg.uniform(-2.6, 2.6); u, v = int(((LON0 + x / KX) - bb[0]) / (bb[2] - bb[0]) * ww), int((bb[3] - (LAT0 - z / KZ)) / (bb[3] - bb[1]) * hh)
                if not (0 <= u < ww and 0 <= v < hh) or rg.random() > np.clip((nd[v, u] - .36) / .34, 0, 1) * .5 or ht is None or have.query((x, z))[0] < 4.2: continue
                q = Point(x, z)
                if not len(ht.query(q, 'dwithin', 26)) or shapely.contains_xy(bun, x, z) or shapely.contains_xy(road_p, x, z) or shapely.contains_xy(raised, x, z) or shapely.contains_xy(wet, x, z) or shapely.contains_xy(wo, x, z) or bun.distance(q) < 1.6: continue
                h_ = rg.uniform(3.4, 7.2); new.append([r2(x), r2(z), round(h_, 1), 0, round(h_ * rg.uniform(.3, .42), 1)])
        trees += new[:420] if len(new) <= 420 else [new[q] for q in rg.choice(len(new), 420, False)]
    ln = 384; pad = 40 + N5; a0, b0 = max(0, a - 40), max(0, b - 40); mb = dict(ml, x0=XMIN + a0 * STEP, z0=ZMIN + b0 * STEP); Hb = g['h'][b0:b + pad + 1, a0:a + pad + 1]; mb.update(nx=Hb.shape[1], nz=Hb.shape[0]); solids = [(bp[n], g['recs'][n][3]) for n in btree.query(T.buffer(195))]; shade, sky = C.light(T.bounds, C.Drape(Hb, mb), solids, trees + [t[:5] for t in W_[~inT].tolist()], ln)
    # ---- ground paint: 0 rough grass, 1 wood, 2 bare soil, 3 lawn, 4 sports pitch, 5 path or playground
    soil = [(line(r).buffer(r['w'] / 2 + 1.15, cap_style='flat'), 2) for r in roads if r.get('sw', 3) != 3 and r['t'] in CAR]; PV = [('wood', 1), ('dirt', 2), ('park', 3), ('grass', 3), ('pitch', 4), ('playground', 5)]; paint = C.raster([(p, v) for k, v in PV for q, p in areas if q == k] + soil + [(p, 2) for p in polys_of(bed.buffer(1.3))] + [(line(r).buffer(max(r['w'], 1.8) / 2), 5) for r in roads if r['t'] not in CAR and r['t'] not in ('tram', 'rail')] + [(line(r).buffer(1.9), 2) for r in roads if r['t'] == 'rail'], T.bounds, TILE / 512, 0)[:512, :512]
    sf = C.raster([(raised, 2), (road_p, 1)], T.bounds, .8, 0)[:700, :700].ravel(); sf = np.append(sf, np.zeros(-len(sf) % 4, np.uint8)).reshape(-1, 4); sf = sf[:, 0] | sf[:, 1] << 2 | sf[:, 2] << 4 | sf[:, 3] << 6
    Hm = np.pad(g['h'], 1, mode='edge')[b:b + N5 + 3, a:a + N5 + 3]; fen = []
    for k, ht, l in g['fences']:
        if not l.intersects(T): continue
        l = l.intersection(T).difference(road_p.buffer(-.2)).difference(bun)
        for q in getattr(l, 'geoms', [l]):
            if q.geom_type == 'LineString' and q.length > 1.5: fen.append([k, ht, flat(q.simplify(.1).coords)])
    bridges = unary_union([line(r).buffer(r['w'] / 2 + .4, cap_style='square') for r in roads if r.get('b')]); banks = [flat(x) for p in polys_of(unary_union(water).buffer(1.2).difference(bridges).simplify(.6).intersection(near)) if p.area > 10 for x in [ring_list(p)[0], *ring_list(p)[1]]] if water else []
    props, shops = things(key, roads, T); parked = parking(key, roads, T, road_p, bun, props)
    meta = dict(key=[i, j], O=[float(v) for v in O], buildings=out, roads=[{k: v for k, v in r.items() if k[0] != '_'} for r in roads], areas=[{'k': k, 'o': flat(ring_list(p.simplify(.5))[0]), 'h': [flat(x) for x in ring_list(p.simplify(.5))[1]]} for k, p in areas if p.simplify(.5).geom_type == 'Polygon'], fences=fen, banks=banks, props=props, shops=shops, parked=parked, landmarks=land)
    chunks += [dict(kind='grid', h=np.round((Hm - O[1]) * 100).astype('<i2').ravel(), covered=np.packbits(covered.ravel()), surf=sf, shade=shade.ravel(), sky=sky.ravel(), paint=paint.astype(np.uint8).ravel()), dict(kind='roofs', v=np.array(verts, '<i2'), f=np.array(faces, '<u2')), dict(kind='trees', t=np.round(np.array(trees or np.zeros((0, 5))) * [1, 1, 1, 1, 1] - [O[0], O[2], 0, 0, 0] if trees else np.zeros((0, 5)), 2).astype('<f4').ravel())]
    C.pack(HALF / f'{i}_{j}.bin', chunks, meta); return key, land, shops, props['signal'], far_mesh(far, O), len(out), len(trees), len(parked), props['bump']


def things(key, roads, T):
    props = {k: [] for k in ('bench', 'lamp', 'crossing', 'signal', 'art', 'stop', 'bin', 'bikepark', 'dock', 'waste', 'locker', 'charger', 'cismea', 'fountain', 'hydrant', 'pylon', 'ppole', 'sign', 'mirror', 'play', 'picnic', 'kiosk', 'ad', 'pitch', 'fuel', 'line', 'gate', 'seen', 'bump')}; shops = []; at = {}
    for r in roads:
        if r['t'] in CAR:
            for x, z in zip(r['p'][::2], r['p'][1::2]): at.setdefault((x, z), r)
    def way(x, z):
        r = at.get((r2(x), r2(z)))
        if not r: return None
        P = list(zip(r['p'][::2], r['p'][1::2])); i = P.index((r2(x), r2(z))); a, b = P[max(0, i - 1)], P[min(len(P) - 1, i + 1)]; return round(math.atan2(b[1] - a[1], b[0] - a[0]), 3), r['w']
    for id_, x, z, tags in G['nt'].get(key, []):
        hw, am = tags.get('highway'), tags.get('amenity'); p = [r2(x), r2(z)]
        if hw in ('crossing', 'traffic_signals'):
            w = way(x, z)
            if w: props['crossing' if hw == 'crossing' else 'signal'].append([*p, *w] + ([int(tags.get('crossing') == 'traffic_signals' or tags.get('crossing:signals') == 'yes'), int('bicolour' in tags.get('crossing:markings', '') or not tags.get('crossing:markings') and tags.get('crossing') != 'traffic_signals' and tags.get('crossing:signals') != 'yes' and (at.get((r2(x), r2(z))) or {}).get('t') in ('primary', 'secondary', 'tertiary'))] if hw == 'crossing' else []))
        elif hw == 'street_lamp': props['lamp'].append(p)
        elif tags.get('traffic_calming') in ('bump', 'hump', 'table'):
            w = way(x, z)
            if w: props['bump'].append([*p, *w])
        elif tags.get('barrier') in ('lift_gate', 'swing_gate', 'bollard', 'block'): props['gate'].append([*p, 0 if 'gate' in tags['barrier'] else 1])
        elif am == 'bench': props['bench'].append([*p, round(math.radians(num(tags['direction'])), 2) if num(tags.get('direction')) is not None else None])
        elif am == 'waste_basket': props['bin'].append(p)
        elif am == 'bicycle_parking': props['bikepark'].append(p)
        elif (tags.get('tourism') == 'artwork' and tags.get('artwork_type') in ('statue', 'bust', 'sculpture')) or tags.get('historic') in ('memorial', 'monument') and tags.get('memorial') not in ('plaque', 'stolperstein', 'stone'):
            if all(math.dist(p, q) > d for q, d in (((24, 35), 14), ((553, -161), 14), ((213, 16), 5))): props['art'].append([*p, tags.get('name', ''), tags.get('artwork_type', tags.get('memorial', ''))])
        if am == 'bicycle_rental' and 'Moving' not in tags.get('operator', ''): props['dock'].append([*p, int(num(tags.get('capacity')) or 20)])
        elif am in ('recycling', 'waste_disposal'): props['waste'].append([*p, int(am == 'recycling')])
        elif am == 'parcel_locker': props['locker'].append(p)
        elif am == 'charging_station': props['charger'].append(p)
        elif am in ('drinking_water',) or tags.get('man_made') == 'water_tap': props['cismea'].append(p)
        elif am == 'fountain': props['fountain'].append([*p, 5])
        elif tags.get('emergency') == 'fire_hydrant' and tags.get('fire_hydrant:type') != 'underground': props['hydrant'].append(p)
        elif tags.get('power') in ('tower', 'pole'): props['pylon' if tags['power'] == 'tower' else 'ppole'].append([*p, G['yaw'].get(id_, 0)])
        elif hw in ('stop', 'give_way'):
            w = way(x, z)
            if w: props['sign'].append([*p, *w, int(hw == 'stop'), -1 if tags.get('direction') == 'backward' else 1])
        elif hw == 'traffic_mirror': props['mirror'].append(p)
        elif tags.get('leisure') == 'playground': props['play'].append([*p, 0, 13, 10])
        elif tags.get('leisure') == 'picnic_table': props['picnic'].append(p)
        elif tags.get('shop') in ('kiosk', 'newsagent') or am == 'kiosk': props['kiosk'].append(p)
        elif tags.get('advertising') or tags.get('man_made') == 'advertising': props['ad'].append([*p, int(tags.get('advertising') == 'column')])
        kind = tags.get('shop') or (am if am in ('restaurant', 'cafe', 'bar', 'pub', 'fast_food', 'pharmacy', 'bank', 'ice_cream') else None)
        if tags.get('name') and kind: shops.append([*p, tags['name'][:26], kind, {'yes': 1, 'no': 0}.get(tags.get('outdoor_seating'), 1 if tags.get('outdoor_seating') else 2)])
    for k, x, z, an, L, W, sp in G['spots']:
        if tile_of(x, z) == key: props[{'waste': 'waste'}.get(k, k)].append([r2(x), r2(z), 1] if k == 'waste' else [r2(x), r2(z), round(min(L, W), 1)] if k == 'fountain' else [r2(x), r2(z), round(an, 3), round(L, 1), round(W, 1), sp])
    props['seen'] = [list(q) for q in THINGS if tile_of(q[0], q[1]) == key]; props['put'] = [q for q in ADDED if tile_of(q[1], q[2]) == key]; props['no'] = [q for q in fixes.FIX['no_things'] if T.buffer(q[2]).contains(Point(q[0], q[1]))]
    for x, z, R_, *n in props['no']:      # taken away by hand
        for k in ('seen', 'lamp', 'bench', 'bin', 'bikepark', 'signal', 'sign', 'art', 'gate', 'ad', 'kiosk', 'waste', 'locker', 'mirror', 'hydrant', 'cismea', 'charger', 'ppole', 'stop', 'dock', 'play', 'picnic'): props[k] = [q for q in props[k] if math.dist(q[:2], (x, z)) > R_ or n and n[0] not in (k, '*') and not (k == 'seen' and str(q[2]).startswith(n[0].split('_')[0]))]
    props['stop'] = [[r2(x), r2(z), n, ln] for x, z, n, ln, _ in STOPS if tile_of(x, z) == key]
    props['line'] = [v for l, v in G['pl'] if l.intersects(T)]
    return props, shops


def parking(key, roads, T, road_p, bun, props):
    cross = STRtree([Point(c[0], c[1]) for c in props['crossing']] or [Point(1e9, 0)]); at = {}; out, placed = [], []; pr = np.random.default_rng(abs(hash(key)) % 2**31)
    for r in roads:
        if r['t'] in CAR:
            for q in set(zip(r['p'][::2], r['p'][1::2])): at[q] = at.get(q, 0) + 1
    junc = STRtree([Point(q) for q, n in at.items() if n > 1] or [Point(1e9, 0)]); shapely.prepare(road_p)
    for r in roads:      # bays across the street or at an angle
        if not r.get('pk') or not any(k and k > 1 for k in r['pk']) or r.get('b'): continue
        l = line(r)
        for sd, k in ((1, r['pk'][0]), (-1, r['pk'][1])):
            if not k or k < 2: continue
            d = 5.
            while d < l.length - 5:
                d += 2.55 if k == 3 else 3.3
                if pr.random() > .74 or d > l.length - 5: continue
                a, b = l.interpolate(d - .5), l.interpolate(d + .5); dx, dz = b.x - a.x, b.y - a.y; n = math.hypot(dx, dz) or 1; dx, dz = dx / n, dz / n; o = (r['w'] / 2 + 2.45) * sd; x, z = a.x - dz * o, a.y + dx * o; pt = Point(x, z)
                if not T.contains(pt) or len(junc.query(pt, 'dwithin', 8)) or len(cross.query(pt, 'dwithin', 5)) or bun.distance(pt) < 2.2 or any(math.dist((x, z), q) < 2.4 for q in placed[-6:]): continue
                placed.append((x, z)); a = math.atan2(-dz * sd, dx * sd) - (.7 * sd if k == 2 else 0) + (math.pi if pr.random() < .3 else 0); out.append([r2(x), r2(z), round(a, 3), int(pr.choice(4, p=[.42, .27, .23, .08]))])
    for r in roads:
        if r['t'] not in ('residential', 'unclassified', 'tertiary', 'living_street') or r['s'] == 'dirt' or r['w'] < 6 and r['t'] != 'residential' or r['w'] < 5 or r.get('b') or r.get('ly', 0) < 0: continue
        l = line(r); sides = [1] if r['w'] < 8.6 else [1, -1]; sides = [-s for s in sides] if seed(r['_id'], 3) < .5 and not r['o'] else sides; share = .66 if r['w'] >= 6 else .3; pk = r.get('pk')
        if pk: sides = [s for s, k in ((1, pk[0]), (-1, pk[1])) if k == 1 or k is None and s in sides]; share = .72 if 1 in pk else share
        for sd in sides:
            d = 7.
            while d < l.length - 7:
                d += 5.5 + pr.random() * .5
                if pr.random() > share or d > l.length - 7: continue
                a, b = l.interpolate(d - .5), l.interpolate(d + .5); dx, dz = b.x - a.x, b.y - a.y; n = math.hypot(dx, dz) or 1; dx, dz = dx / n, dz / n; o = (r['w'] / 2 - (1.02 if r['w'] >= 6 else .5)) * sd; x, z = a.x - dz * o, a.y + dx * o; pt = Point(x, z)
                if not T.contains(pt) or len(junc.query(pt, 'dwithin', 9)) or len(cross.query(pt, 'dwithin', 7)) or not road_p.contains(pt.buffer(.7 if r['w'] >= 6 else .4)) or any(math.dist((x, z), q) < 4.6 for q in placed[-6:]): continue
                homes = len(G['btree'].query(pt, 'dwithin', 32))      # nobody parks in the fields
                if homes < 1 or homes < 4 and pr.random() > homes * .22: continue
                placed.append((x, z)); a = math.atan2(dx * sd, dz * sd) if not r['o'] else math.atan2(dx, dz); out.append([r2(x), r2(z), round(a, 3), int(pr.choice(4, p=[.42, .27, .23, .08]))])
    for p in G['lots']:
        if not p.intersects(T): continue
        x, z, dx, dz, L, W = facing(p, (1, .3)); inner = p.buffer(-.4); rs = np.random.default_rng(int(abs(x * 10 + z)))
        for u in np.arange(-L / 2 + 2, L / 2 - 1, 2.6):
            for v in np.arange(-W / 2 + 2.6, W / 2 - 2, 8.2 if W > 14 else 6):
                a, b = x + dx * u - dz * v, z + dz * u + dx * v; k = rs.random(3)
                if k[0] < .62 and T.contains(Point(a, b)) and inner.contains(Point(a, b)) and not bun.contains(Point(a, b)): out.append([r2(a), r2(b), round(math.atan2(-dz, dx) + (math.pi if k[1] < .5 else 0), 3), int(k[2] * 3.2)])
    return out


def far_mesh(L, O):
    """Simple version of the buildings for the view: walls and a roof, 1/80 m from the tile middle, colour + kind per point."""
    V, K, I = [], [], []; KN = {'block': 1, 'public': 1, 'mid': 2, 'core': 2, 'house': 2}
    for rec, p in L:
        q = p.minimum_rotated_rectangle; s = q if p.area > .72 * q.area else p.simplify(1.6)
        if s.geom_type != 'Polygon' or len(s.exterior.coords) < 4: s = q
        e = ring_list(s)[0]; n = len(e); y0, y1 = rec['y'] - 2, rec['yt'] + rec['wh']; w, r = hexs(rec['c']), hexs(rec['rc']); b = len(V); k = KN.get(rec['k'], 0)
        for y in (y0, y1): V += [(x, y, z) for x, z in e]; K += [(*w, k)] * n
        for a in range(n): c = (a + 1) % n; I += [b + a, b + n + a, b + n + c, b + a, b + n + c, b + c]
        t = len(V); V += [(x, y1, z) for x, z in e]; K += [(*r, 3)] * n
        if rec.get('t') and n == 4:      # ridge along the longer side
            d1, d2 = math.dist(e[0], e[1]), math.dist(e[1], e[2]); o = 0 if d1 < d2 else 1; h = min(d1, d2) / 2 * rec['t']; E = [e[(o + a) % 4] for a in range(4)]; m1, m2 = [(E[a][0] + E[a + 1][0]) / 2 for a in (0,)] + [(E[0][1] + E[1][1]) / 2], [(E[2][0] + E[3][0]) / 2, (E[2][1] + E[3][1]) / 2]; f = .28; g1 = (m1[0] + (m2[0] - m1[0]) * f * .5, m1[1] + (m2[1] - m1[1]) * f * .5); g2 = (m2[0] + (m1[0] - m2[0]) * f * .5, m2[1] + (m1[1] - m2[1]) * f * .5)
            V += [(g1[0], y1 + h, g1[1]), (g2[0], y1 + h, g2[1])]; K += [(*r, 3)] * 2; q_ = [t + (o + a) % 4 for a in range(4)]; I += [q_[0], t + 4, q_[1], q_[1], t + 4, t + 5, q_[1], t + 5, q_[2], q_[2], t + 5, q_[3], q_[3], t + 5, t + 4, q_[3], t + 4, q_[0]]
        else: I += [t + c for c in earcut.triangulate_float64(np.array(e), np.array([n], np.uint32)).tolist()]
    if not V: return None
    v = np.clip(np.round((np.array(V) - O) * C.Q), -32767, 32767).astype('<i2'); return v.ravel(), np.array(K, np.uint8).ravel(), np.array(I, '<u2' if len(V) < 65536 else '<u4')


def main():
    only = [tuple(int(v) for v in a.split(',')) for a in sys.argv[1:]]; HALF.mkdir(parents=True, exist_ok=True); world()
    keys = only or [(i, j) for i in range(I0, I1) for j in range(J0, J1)]
    import gc, multiprocessing as mp; gc.collect(); gc.freeze(); res = {}; bad = []
    with mp.get_context('fork').Pool(5, maxtasksperchild=20) as P:
        for n, r in enumerate(P.imap_unordered(tile, keys)):
            if len(r) == 2: bad.append(r[0]); say('FAILED', r[0], r[1].strip().split('\n')[-1], '|', r[1].strip().split('\n')[-3][:200]) if len(bad) > 3 else say('FAILED', *r); continue
            res[r[0]] = r[1:]
            if n % 20 == 0 or only: say('tile', r[0], f'{n + 1}/{len(keys)}', 'buildings', r[5], 'trees', r[6], 'parked', r[7])
    say('tiles done', sum(r[4] for r in res.values()), 'buildings', sum(r[5] for r in res.values()), 'trees', sum(r[6] for r in res.values()), 'parked')
    if only or bad: print('failed tiles', bad); return
    import far; far.write(G, res); say('finished')


if __name__ == '__main__': main()
