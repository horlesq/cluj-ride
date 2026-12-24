# Last part of tools/tiles.py: everything that is not tied to one tile (city.bin, far.bin, the satellite colours and the overview map).
from build import *
import city as C, shapely
from shapely.strtree import STRtree
from PIL import Image, ImageDraw
CAR = {'primary', 'primary_link', 'secondary', 'secondary_link', 'tertiary', 'tertiary_link', 'residential', 'living_street', 'unclassified', 'service', 'motorway', 'trunk', 'trunk_link', 'motorway_link'}
OUTER, OSTEP, CSTEP = 8000, 160, 20


def places(G, shops):
    """Where a courier can stop for each shop: the nearest street a bike may use."""
    E = [e for e in G['E'] if not e[5] and G['roads'][e[2]]['t'] != 'steps' and not G['roads'][e[2]].get('b')]; L = [LineString(list(zip(G['roads'][r]['p'][2 * a:2 * b + 2:2], G['roads'][r]['p'][2 * a + 1:2 * b + 2:2]))) for _, _, r, a, b, _ in E]; t = STRtree(L); out = []
    for x, z, name, kind, seat in shops:
        p = Point(x, z); best = None
        for k in t.query(p, 'dwithin', 42):
            r = G['roads'][E[k][2]]; q = L[k].interpolate(L[k].project(p)); d = q.distance(p); m = min(d, max(0, r['w'] / 2 - (2.6 if r['w'] > 6 else 1))) if r['t'] in CAR and d > .1 else 0
            if best is None or d - m < best[0]: s = m / max(d, 1); best = (d - m, q.x + (x - q.x) * s, q.y + (z - q.y) * s, min(E[k][:2], key=lambda n: math.dist(G['N'][n][:2], (q.x, q.y))))
        if best and best[0] < 32: out.append([r2(x), r2(z), name, kind, best[3], r2(best[1]), r2(best[2])])
    return out


def satellite(x0, z0, x1, z1, w):
    """Sentinel-2 colours for a rectangle in local metres, w pixels wide."""
    d = np.load(ROOT / 'raw' / 'sentinel.npz'); a, b = d['a'], d['b']; h = round(w * (z1 - z0) / (x1 - x0)); X, Z = np.meshgrid(x0 + (np.arange(w) + .5) * (x1 - x0) / w, z0 + (np.arange(h) + .5) * (z1 - z0) / h); lon, lat = LON0 + X / KX, LAT0 - Z / KZ; c = [(b[3] - lat) / (b[3] - b[1]) * a.shape[1] - .5, (lon - b[0]) / (b[2] - b[0]) * a.shape[2] - .5]
    im = np.stack([ndimage.map_coordinates(ch.astype(np.float32), c, order=1, mode='nearest') for ch in a], -1); g = im.mean(-1, keepdims=True); im = 255 * np.clip((g + (im - g) * .92) / 255, 0, 1) ** .86; return Image.fromarray(np.clip(im * [1.04, 1.05, .93], 0, 255).astype(np.uint8))


def overview(G, path, res=4.):
    k = 2; s = res / k; W_, H_ = int((XMAX - XMIN) / s), int((ZMAX - ZMIN) / s); im = Image.new('RGB', (W_, H_), '#e9e0cf'); d = ImageDraw.Draw(im); P = lambda c: [((x - XMIN) / s, (z - ZMIN) / s) for x, z in c]
    # hill shading, so the relief can be read
    h = ndimage.zoom(G['h'][::4, ::4], 1, order=1); gy, gx = np.gradient(h, CSTEP); sh = np.clip(1 + (-gx * .7 - gy * .7) * 1.5, .72, 1.12); base = Image.fromarray(np.uint8(np.clip(np.array([233, 224, 207]) * sh[..., None], 0, 255))).resize((W_, H_), Image.BICUBIC); im.paste(base); Cc = {'wood': '#a5bf86', 'grass': '#c3d3a0', 'park': '#b7cc94', 'pitch': '#b2cf9c', 'square': '#f3ead9', 'sett': '#efe4d0', 'plaza': '#f3ead9', 'water': '#8fb9cf'}
    for kind, c in Cc.items():
        for k_, p in G['areas']:
            if k_ == kind: d.polygon(P(p.exterior.coords), fill=c)
    im = Image.blend(im, Image.composite(im, base, Image.new('L', im.size, 0)), .25) if False else im; d = ImageDraw.Draw(im)
    for (rec, *_), p in zip(G['recs'], G['bp']): d.polygon(P(p.exterior.coords), fill='#c9b596' if rec.get('n') else '#d3c4aa')
    for cas in (1, 0):
        for r in G['roads']:
            if r['t'] not in CAR and not cas and r['t'] not in ('tram',): d.line(P(zip(r['p'][::2], r['p'][1::2])), fill={'cycleway': '#3f9a72', 'rail': '#8a8178'}.get(r['t'], '#fbf6ea'), width=2)
            if r['t'] in CAR: big = r['t'][:4] in ('prim', 'trun', 'moto', 'seco', 'tert'); w = max(r['w'], 4) / s * (1.5 if big else 1); d.line(P(zip(r['p'][::2], r['p'][1::2])), fill='#b9a98e' if cas else '#ffd58a' if r['t'][:4] in ('prim', 'trun') else '#fff0c4' if big else '#fffdf6', width=round(w + (2.4 if cas else 0)), joint='curve')
    im = im.resize((W_ // k, H_ // k), Image.LANCZOS); im.save(path, quality=80, method=6); im.resize((im.width // 2, im.height // 2), Image.LANCZOS).save(path.with_name('map_lo.webp'), quality=80, method=6)


def lift():
    """How far the game's ground is above the real one, every 80 m: the display subtracts it, so altitude and slope are the true ones."""
    x, z = np.arange(XMIN, XMAX + 1, 80), np.arange(ZMIN, ZMAX + 1, 80); X, Z = np.meshgrid(x, z); d = bare_ground(X, Z) - bare_ground(X, Z, True); return {'nx': len(x), 'step': 80, 'd': np.round(d * 10).astype(int).ravel().tolist()}


def write(G, res):
    names, idx = [''], {'': 0}; roads = []; kinds = {}
    for r in G['roads']:
        if r['n'] not in idx: idx[r['n']] = len(names); names.append(r['n'])
        q = [round(v * 10) for v in r['p']]; roads.append([q[:2] + [q[i] - q[i - 2] for i in range(2, len(q))], r['w'], r['t'], idx[r['n']], r['c'], r['s'], r['o'], r['l'], r.get('b') or 0, r.get('ly', 0), r.get('tw', 0), r.get('sp', 0), r.get('bl', 0), r.get('tf', ''), r.get('tb', '')])
    land = [l for v in res.values() for l in v[0]] + [dict(m='matei_corvin', x=24, z=35, r=.17, k=1.0, c=5.2), dict(m='lupa', x=213, z=16, r=2.0, k=1.0, c=1.0), dict(m='avram_iancu', x=553, z=-161, r=0, k=1.0, c=6.4)]
    for id_, x, z, tags in G['nodes']:
        if tags.get('man_made') == 'cross' and PLAY.contains(Point(x, z)): land.append(dict(m='cross', x=r2(x), z=r2(z), r=.6, k=1.0, c=.5))
    p = proj(46.77405, 23.58275); land.append(dict(m='heroes_cross', x=r2(p[0]), z=r2(p[1]), r=.35, k=1.0, c=2.4))      # on the citadel hill, seen from half the city
    land += [{k: m[k] for k in ('m', 'x', 'z', 'r', 'k', 'c', 'posts') if m.get(k) is not None} for m in json.loads((ROOT / 'tools/monuments.json').read_text())]
    for l in land: l.setdefault('y', r2(G['ter'].at(l['x'], l['z'])))
    shops = [s for v in res.values() for s in v[1]]; hoods = {}; rank = {'suburb': 0, 'quarter': 1, 'neighbourhood': 2}
    for id_, x, z, tags in G['nodes']:
        if tags.get('place') in rank and tags.get('name') and PLAY.contains(Point(x, z)) and rank[tags['place']] < 2: hoods.setdefault(tags['name'], [tags['name'], round(x), round(z)])
    heritage = {}; wf = ROOT / 'raw' / 'wikidata.json'
    for r in json.loads(wf.read_text())['results']['bindings'] if wf.exists() else []:      # historic buildings and their years, from Wikidata (CC0)
        n = r['iLabel']['value']; lo, la = (float(v) for v in r['c']['value'][6:-1].split()); x, z = proj(la, lo)
        if re.match(r'Q\d+$', n) or n in ('Casă', 'Casa', 'Case', 'Clădire', 'Imobil') or n.startswith(('Ansamblul', 'Situl')) or not PLAY.contains(Point(x, z)) or len(n) > 70: continue
        h_ = heritage.setdefault(r['i']['value'], [r2(x), r2(z), n, ''])
        if 'y' in r and re.match(r'\d{4}', r['y']['value']): h_[3] = r['y']['value'][:4]
    pl = places(G, shops); h = G['h']; lo = float(np.floor(h.min())) - 20
    city = {'about': 'Cluj-Napoca. Map data (c) OpenStreetMap contributors, ODbL. Heights: GEDTM30, OpenLandMap, CC BY 4.0.', 'origin': ORIGIN, 'tile': TILE, 'tiles': [I0, J0, I1, J1], 'bounds': [XMIN, ZMIN, XMAX, ZMAX], 'base': lo, 'sun': [C.SUN_AZ, C.SUN_EL], 'core': flat(ring_list(CORE)[0]), 'names': names, 'roads': roads, 'nodes': [v for n in G['N'] for v in (round(n[0] * 10), round(n[1] * 10), round(n[2] * 10))], 'edges': [v for e in G['E'] for v in e], 'places': pl, 'signals': [s[:2] for v in res.values() for s in v[2]], 'landmarks': land, 'hoods': list(hoods.values()), 'heritage': list(heritage.values()), 'docks': [[round(x, 1), round(z, 1)] for _, x, z, t in G['nodes'] if t.get('amenity') == 'bicycle_rental' and 'Moving' not in t.get('operator', '') and XMIN < x < XMAX and ZMIN < z < ZMAX], 'lift': lift(), 'bumps': [b for v in res.values() for b in v[7]]}
    raw_ = gzip.compress(json.dumps(city, separators=(',', ':'), ensure_ascii=False).encode(), 9, mtime=0); (ROOT / 'build' / 'city.bin').write_bytes(raw_); (OUT / 'city.bin').write_bytes(raw_); print('city.bin', (OUT / 'city.bin').stat().st_size // 1024, 'KB', len(pl), 'places', len(hoods), 'neighbourhoods', list(hoods))
    # ---- the view: coarse heights inside, hills around, simple buildings
    coarse = h[::4, ::4]; ox = np.arange(XMIN - OUTER, XMAX + OUTER + 1, OSTEP); oz = np.arange(ZMIN - OUTER, ZMAX + OUTER + 1, OSTEP); X, Z = np.meshgrid(ox, oz); H = bare_ground(X, Z); inn = (X >= XMIN) & (X <= XMAX) & (Z >= ZMIN) & (Z <= ZMAX); H[inn] = C.height(G['dr'], X[inn], Z[inn])
    ch = [dict(kind='coarse', step=CSTEP, nx=coarse.shape[1], nz=coarse.shape[0], h=np.round((coarse - lo) * 50).astype('<u2').ravel()), dict(kind='outer', x0=float(ox[0]), z0=float(oz[0]), step=OSTEP, nx=len(ox), nz=len(oz), h=np.round((H - lo) * 20).clip(0, 65535).astype('<u2').ravel())]
    for (i, j), v in sorted(res.items()):
        if v[3]: O = [(i + .5) * TILE, 0, (j + .5) * TILE]; a, b = (i - I0) * int(TILE / 5), (j - J0) * int(TILE / 5); q = h[b:b + 113, a:a + 113]; O[1] = float(round((q.min() + q.max()) / 2)); ch.append(dict(kind='far', key=[i, j], O=O, p=v[3][0], c=v[3][1], i=v[3][2]))
    n = C.pack(OUT / 'far.bin', ch, {}); print('far.bin', (OUT / 'far.bin').stat().st_size // 1024, 'KB, unpacked', n // 1024)
    sat = satellite(XMIN, ZMIN, XMAX, ZMAX, 2352); sat.save(OUT / 'far.webp', quality=78, method=6); sat.resize((1176, 728), Image.LANCZOS).save(OUT / 'far_lo.webp', quality=78, method=6); satellite(XMIN - OUTER, ZMIN - OUTER, XMAX + OUTER, ZMAX + OUTER, 1536).save(OUT / 'hills.webp', quality=76, method=6); overview(G, OUT / 'map.webp')
    print({f.name: f.stat().st_size // 1024 for f in OUT.glob('*.*')})
    # everything about the buildings in one list, for the photo tools (tools/pano.py)
    (ROOT / os.environ.get('BUILDINGS', 'raw/buildings.json')).write_text(json.dumps([dict({k: v for k, v in rec[0].items()}, o=flat(ring_list(p)[0]), h=[flat(x) for x in ring_list(p)[1]]) for rec, p in zip(G['recs'], G['bp'])]))
