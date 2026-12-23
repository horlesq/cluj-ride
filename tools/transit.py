# The real public transport network from OpenStreetMap: every bus, trolleybus and tram line of CTP Cluj, both directions, in the lane it uses, with its stops.
#   -> public/data/transit.bin (gzipped JSON) {lines: [{n: number, k: 0 bus 1 trolleybus 2 tram, to, p: [x, z, dx, dz ...] in dm, s: [[metres along, stop], ...]}], stops: [[x, z, name, "3 25 24B", road x, road z]]}
# Usage: .venv/bin/python -W ignore tools/transit.py      (before tools/tiles.py, which places the shelters from it)
import osmium, collections
from build import *
from area import *
KIND = {'bus': 0, 'share_taxi': 0, 'trolleybus': 1, 'tram': 2}
nodes, ways, rels = {}, {}, []
for o in osmium.FileProcessor(str(ROOT / 'raw/city.osm.pbf')):
    if o.is_node(): nodes[o.id] = (*proj(o.location.lat, o.location.lon), dict(o.tags) if len(o.tags) else None)
    elif o.is_way() and ('highway' in o.tags or 'railway' in o.tags or 'public_transport' in o.tags): ways[o.id] = ([n.ref for n in o.nodes], dict(o.tags))
    elif o.is_relation() and o.tags.get('type') == 'route' and o.tags.get('route') in KIND: rels.append((o.id, dict(o.tags), [(m.type, m.ref, m.role) for m in o.members]))
inn = lambda x, z, m=0: XMIN - m < x < XMAX + m and ZMIN - m < z < ZMAX + m


def width(t):
    l = t.get('lanes', ''); n = int(l) if l.isdigit() else {'primary': 4, 'secondary': 2, 'tertiary': 2}.get(t.get('highway', '').replace('_link', ''), 2); ow = t.get('oneway') in ('yes', '1', 'true') or t.get('junction') == 'roundabout'
    return n, ow


def path(members):
    """one line through all member ways, turned so that they join"""
    W = [ways[r][0] for ty, r, role in members if ty == 'w' and r in ways and 'platform' not in role and 'stop' not in role]; T_ = [ways[r][1] for ty, r, role in members if ty == 'w' and r in ways and 'platform' not in role and 'stop' not in role]; parts, cur = [], []
    for i, (w, t) in enumerate(zip(W, T_)):
        w = [n for n in w if n in nodes]
        if len(w) < 2: continue
        closed = w[0] == w[-1]; nx = next((q for q in W[i + 1:i + 2]), None)
        if cur:
            e = cur[-1][0]
            if closed and e in w:      # a roundabout: from the entry to where the next way starts
                k = w.index(e); r = w[k:-1] + w[:k + 1]; out = next((j for j, n in enumerate(r) if j > 0 and nx and n in (nx[0], nx[-1])), len(r) - 1); w = r[:out + 1]
            elif w[0] == e: pass
            elif w[-1] == e: w = w[::-1]
            elif len(cur) and cur[0][2] == i - 1 and cur[0][0] in (w[0], w[-1]): cur = cur[::-1]; w = w if w[0] == cur[-1][0] else w[::-1]
            elif e in w and nx: k = w.index(e); a, b = w[k:], w[:k + 1][::-1]; w = a if a[-1] in (nx[0], nx[-1]) else b
            else:
                ea, wa, wb = nodes[e], nodes[w[0]], nodes[w[-1]]; da, db = math.dist(ea[:2], wa[:2]), math.dist(ea[:2], wb[:2])
                if min(da, db) > 45: parts.append(cur); cur = []
                if db < da: w = w[::-1]
        elif nx and not closed and w[0] in (nx[0], nx[-1]): w = w[::-1]

        cur += [(n, t, i) for n in (w[1:] if cur and cur[-1][0] == w[0] else w)]
    if cur: parts.append(cur)
    return max(parts, key=lambda p: sum(math.dist(nodes[a[0]][:2], nodes[b[0]][:2]) for a, b in zip(p, p[1:]))) if parts else []




LANE = 3.1; stops, sid, lines = [], {}, []; g0 = lambda n: re.sub(r'\s+', ' ', n or '').strip()


def stop(x, z, name):
    for i, s in enumerate(stops):
        if abs(s[0] - x) < 26 and abs(s[1] - z) < 26 and s[2] == name: return i
    stops.append([x, z, name, set(), 0, 0]); return len(stops) - 1


for id_, t, mem in rels:
    ref = t.get('ref')
    if not ref or ref.startswith(('Cora', 'M71')) or ref == '102L': continue
    P = path(mem)
    if len(P) < 5: continue
    k = KIND[t['route']]; xy = np.array([nodes[n][:2] for n, _, _ in P]); keep = np.r_[True, np.hypot(*np.diff(xy, axis=0).T) > .3]; xy = xy[keep]; TG = [q[1] for q, f in zip(P, keep) if f]
    # from the middle of the street to the lane: the right-hand one, 1.55 m from the kerb side
    off = []
    for q in TG:
        if k == 2: off.append(0); continue
        n, ow = width(q); off.append((n / 2 - .5) * LANE if ow else (max(1, n // 2) - .5) * LANE)
    off = np.array(off, float); s = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]; S = np.arange(0, s[-1], 3.0); X = np.c_[np.interp(S, s, xy[:, 0]), np.interp(S, s, xy[:, 1])]; F = np.interp(S, s, off)
    F = ndimage.gaussian_filter1d(F, 5, mode='nearest'); Xs = ndimage.gaussian_filter1d(X, 1.0, axis=0, mode='nearest'); d = np.gradient(ndimage.gaussian_filter1d(X, 1.6, axis=0, mode='nearest'), axis=0); d /= np.maximum(np.hypot(*d.T), 1e-6)[:, None]; Y = Xs + np.c_[-d[:, 1], d[:, 0]] * F[:, None]; Y = ndimage.gaussian_filter1d(Y, .9, axis=0, mode='nearest')
    ok = np.array([inn(*p, -8) for p in Y])
    if ok.sum() < 60: continue
    # the longest stretch inside the map
    lab, n = ndimage.label(ok); big = max(range(1, n + 1), key=lambda j: (lab == j).sum()); a, b = np.flatnonzero(lab == big)[[0, -1]]; Y = Y[a:b + 1]; l = LineString(Y); q = np.array(l.simplify(.12).coords); l = LineString(q); st = []
    seen = set()
    for ty, r, role in mem:
        if 'platform' not in role and 'stop' not in role: continue
        if ty == 'n' and r in nodes and nodes[r][2] is not None: x, z, tg = nodes[r]; name = g0(tg.get('name'))
        elif ty == 'w' and r in ways and ways[r][0][0] in nodes: c = np.mean([nodes[n][:2] for n in ways[r][0] if n in nodes], 0); x, z = c; name = g0(ways[r][1].get('name'))
        else: continue
        if not name or not inn(x, z, -10): continue
        u = l.project(Point(x, z)); pt = l.interpolate(u)
        if pt.distance(Point(x, z)) > 16: continue
        if 'stop' in role and name in {stops[i][2] for _, i in st if abs(_ - u) < 60}: continue
        if any(abs(u - v) < 45 for v, _ in st):
            if 'platform' in role:      # the platform says better where people wait than the stopping point on the road
                j = next(j for j, (v, _) in enumerate(st) if abs(u - v) < 45); i_ = st[j][1]
                if stops[i_][4] == 0: stops[i_][0], stops[i_][1] = x, z; stops[i_][4] = 1
            continue
        i = stop(x, z, name)
        if 'platform' in role: stops[i][4] = 1
        stops[i][3].add(ref); st.append((round(float(u), 1), i))
    st.sort(); di = np.round(q * 10).astype(int); lines.append(dict(n=ref, k=k, to=g0(t.get('to')) or ref, p=di[0].tolist() + np.diff(di, axis=0).ravel().tolist(), s=[[u, i] for u, i in st], L=round(l.length)))
num = lambda r: (int(re.match(r'\d+', r)[0]) if re.match(r'\d+', r) else 900, r); used = sorted({i for l in lines for _, i in l['s']}); ren = {i: j for j, i in enumerate(used)}
for l in lines: l['s'] = [[u, ren[i]] for u, i in l['s']]
out = dict(lines=sorted(lines, key=lambda l: num(l['n'])), stops=[[round(stops[i][0], 1), round(stops[i][1], 1), stops[i][2], ' '.join(sorted(stops[i][3], key=num)), stops[i][4]] for i in used])
b = gzip.compress(json.dumps(out, separators=(',', ':'), ensure_ascii=False).encode(), 9, mtime=0); (ROOT / 'public/data/transit.bin').write_bytes(b); print('lines', len(lines), 'numbers', len({l['n'] for l in lines}), 'stops', len(used), len(b) // 1024, 'KB', 'km', round(sum(l['L'] for l in lines) / 1000)); print(collections.Counter(l['k'] for l in lines)); print([(l['n'], l['to'], l['L'], len(l['s'])) for l in lines][:30])
