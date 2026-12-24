# Corrections made by looking at street photos, one file per part of the city: tools/fix/<area>.json (format: tools/fix/README.md). tools/tiles.py applies them.
#   fixes.py check [area]    finds mistakes in the files (unknown ids, names, places outside the map)
#   fixes.py put <area>      merges a piece of JSON from standard input into the file of that area, then checks it
import json, math, pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent; DIR = ROOT / 'tools/fix'
FACADES = ['cu_plain', 'cu_pediment', 'cu_arched', 'cu_baroque', 'cu_balcony', 'cu_twin', 'cg_window', 'cg_gate', 'cg_shop_arch', 'cg_shop_wood', 'cg_shop_door', 'cg_door', 'hs_window', 'hs_window2', 'hs_door', 'bl_window', 'bl_window_ac', 'bl_loggia', 'bl_balcony', 'bl_entry', 'pb_window', 'pb_door', 'md_glass', 'md_strip', 'in_shop', 'in_clad', 'ch_lancet', 'gr_door', 'md_curtain', 'nb_window', 'nb_balcony', 'br_window', 'none']
BALC = {'bars', 'solid', 'closed', 'mixed', 'glass', 'iron', 'stone', 'none'}; KINDS = {'house', 'mid', 'core', 'block', 'public', 'industrial', 'small', 'church', 'stone', 'canopy', 'garages', 'greenhouse'}
THINGS = ['ad_column', 'bench', 'bench_flat', 'bikerack', 'billboard', 'bin', 'bin_dark', 'bin_bell', 'bin_euro', 'bollard', 'bush_a', 'bush_b', 'bust', 'cafe', 'carpet_frame', 'charger', 'cismea', 'flags', 'flowers', 'fountain', 'hydrant', 'kiosk', 'lamp_new', 'lamp_old', 'lift_gate', 'locker', 'mailbox', 'mirror', 'parasol', 'picnic', 'planter', 'planter_dark', 'pot', 'pole_lamp', 'power_pole', 'shelter', 'sign_30', 'sign_50', 'sign_ahead', 'sign_bike', 'sign_bump', 'sign_cross', 'sign_keep', 'sign_noentry', 'sign_noleft', 'sign_noright', 'sign_nostop', 'sign_oneway', 'sign_parking', 'sign_prio', 'sign_roundabout', 'sign_stop', 'sign_warn', 'sign_way', 'sign_yield', 'signal', 'statue_man', 'statue_woman', 'utilbox', 'wire_pole', 'gantry', 'guardrail']
TREES = {'leaf': (9, 0), 'round': (6, 0), 'birch': (12, 2), 'poplar': (20, 3), 'willow': (11, 4), 'conifer': (13, 1), 'thuja': (4, 5)}      # default height, number in the map files
BKEYS = {'k', 'lv', 'fh', 'wh', 'c', 'rc', 'roof', 'pitch', 'gc', 'gch', 'bands', 'shops', 'look', 'glass', 'sign', 'why', 'remove', 'extra'}; LKEYS = {'up', 'alt', 'share', 'first', 'gf', 'gf2', 'door', 'back', 'bay', 'balc', 'bc', 'shut', 'plain', 'dormers'}
TOP = {'buildings', 'tags', 'remove', 'add', 'trees', 'no_trees', 'things', 'no_things', 'wishes'}


def load():
    """all files together"""
    o = dict(buildings={}, tags={}, remove=set(), add=[], trees=[], no_trees=[], things=[], no_things=[])
    for f in sorted(DIR.glob('*.json')):
        d = json.loads(f.read_text())
        for k, v in d.get('buildings', {}).items(): o['buildings'].setdefault(k, {}).update(v)
        for k, v in d.get('tags', {}).items(): o['tags'].setdefault(k, {}).update(v)
        o['remove'] |= set(d.get('remove', []))
        for k in ('add', 'trees', 'no_trees', 'things', 'no_things'): o[k] += d.get(k, [])
    return o


FIX = load() if DIR.exists() else dict(buildings={}, tags={}, remove=set(), add=[], trees=[], no_trees=[], things=[], no_things=[])


def witnessed(b):
    """does the correction rest on a street photo (its reason names a view) or is it an assumption?"""
    w = b.get('why', '').lower(); return bool(re.search(r'\bv\d+', w)) and not w.startswith(('not photographed', 'not seen', 'no shop', 'assumed'))


def along(line, gap):
    """points every `gap` metres along a line of points: (x, z, direction)"""
    out, acc = [], 0.
    for (a, b), (c, d) in zip(line, line[1:]):
        L = math.hypot(c - a, d - b)
        if L < .01: continue
        while acc <= L: out.append((a + (c - a) * acc / L, b + (d - b) * acc / L, math.atan2(c - a, d - b))); acc += gap
        acc -= L
    return out


def elements(els, back):
    """the map elements with corrected tags, without the removed ones, and with the added ones. back(x, z) -> lat, lon"""
    out = []; near = {}
    for e in els:
        k = f"{e['type']}/{e['id']}"
        if k in FIX['remove']: continue
        t = FIX['tags'].get(k)
        if t: e = {**e, 'tags': {a: b for a, b in {**(e.get('tags') or {}), **t}.items() if b is not None}}
        out.append(e)
    if any('line' in a and 'highway' in a['tags'] for a in FIX['add']):      # new streets and paths join the map where they start or end close to a mapped point
        for e in out:
            if e['type'] == 'way' and 'highway' in (e.get('tags') or {}):
                for n, p in zip(e['nodes'], e['geometry']):
                    if p: near.setdefault((round(p['lat'] * 5000), round(p['lon'] * 5000)), []).append((p['lat'], p['lon'], n))
    for i, a in enumerate(FIX['add']):
        id_ = 9_000_000_000_000 + i * 1000; tags = {k: str(v) for k, v in a['tags'].items()}
        if 'at' in a: la, lo = back(*a['at']); out.append(dict(type='node', id=id_, lat=la, lon=lo, tags=tags)); continue
        P = a.get('line') or a['area']; P = P + [P[0]] if 'area' in a and P[0] != P[-1] else P; g, nn = [], []
        for j, p in enumerate(P):
            la, lo = back(*p); n = id_ + 1 + (j if 'line' in a or j < len(P) - 1 else 0)
            if 'highway' in tags:
                c = [q for u in (-1, 0, 1) for v in (-1, 0, 1) for q in near.get((round(la * 5000) + u, round(lo * 5000) + v), [])]; b = min(c, key=lambda q: math.hypot((q[0] - la) * 111320, (q[1] - lo) * 76250), default=None)
                if b and math.hypot((b[0] - la) * 111320, (b[1] - lo) * 76250) < 2.5: la, lo, n = b
            g.append(dict(lat=la, lon=lo)); nn.append(n)
        out.append(dict(type='way', id=id_, nodes=nn, geometry=g, tags=tags))
    return out


def trees():
    """added trees: x, z, height, crown, kind number, 1 (always keep)"""
    out = []
    for t in FIX['trees']:
        h0, n = TREES[t.get('kind', 'leaf')]; h = t.get('h', h0); P = [t['at']] if 'at' in t else [p[:2] for p in along(t['row'], t.get('gap', 8))]
        out += [[round(x, 2), round(z, 2), round(h * (.9 + .2 * ((x * 7.3 + z * 3.1) % 1)), 1), t.get('r', 0), n, 1] for x, z in P]
    return out


def things():
    """added street furniture: name, x, z, direction (None = towards the street)"""
    out = []
    for t in FIX['things']:
        if isinstance(t, dict): out += [[t['row'], round(x, 2), round(z, 2), t.get('yaw', round(a + math.pi / 2, 3) if t['row'] in ('guardrail',) else None)] for x, z, a in along(t['line'], t.get('gap', 10))]
        else: out.append([t[0], t[1], t[2], t[3] if len(t) > 3 else None])
    return out


def check(area=None):
    E = json.loads((ROOT / 'raw/osm.json').read_text())['elements']; ids = {f"{e['type']}/{e['id']}" for e in E}; B = {str(e['id']) for e in E if 'building' in (e.get('tags') or {}) or (e.get('tags') or {}).get('man_made')}; bad = 0; hexa = re.compile(r'#[0-9a-fA-F]{6}$'); inside = lambda p: abs(p[0]) < 6800 and abs(p[1]) < 4000
    for f in sorted(DIR.glob(f"{area or '*'}.json")):
        err = []
        try: d = json.loads(f.read_text())
        except Exception as e: print(f.name, 'NOT VALID JSON', e); bad += 1; continue
        err += [f'unknown section {k}' for k in d if k not in TOP]
        for k, b in d.get('buildings', {}).items():
            if k not in B: err.append(f'building {k} does not exist'); continue
            err += [f'building {k}: unknown key {q}' for q in b if q not in BKEYS] + [f'building {k}: colour {q} must look like #rrggbb' for q in ('c', 'rc', 'gc', 'bands') if q in b and not hexa.match(str(b[q]))]
            if b.get('k') and b['k'] not in KINDS: err.append(f"building {k}: unknown kind {b['k']}")
            if b.get('roof') and b['roof'] not in ('flat', 'hip', 'gable'): err.append(f"building {k}: roof {b['roof']}")
            if 'lv' in b and not (isinstance(b['lv'], int) and 1 <= b['lv'] <= 30): err.append(f"building {k}: lv {b['lv']}")
            if 'wh' in b and not 2 <= b['wh'] <= 90: err.append(f"building {k}: wh {b['wh']}")
            l = b.get('look', {}); err += [f'building {k}: unknown look key {q}' for q in l if q not in LKEYS] + [f'building {k}: unknown front {l[q]}' for q in ('up', 'alt', 'first', 'gf', 'gf2', 'door', 'back') if q in l and l[q] not in FACADES]
            if l.get('balc') and l['balc'] not in BALC: err.append(f"building {k}: balcony {l['balc']}")
            if l.get('bc') and not hexa.match(l['bc']): err.append(f'building {k}: balcony colour')
            if 'bay' in l and not 1 <= l['bay'] <= 9: err.append(f"building {k}: bay {l['bay']} m")
        err += [f'{k} is not in the map' for k in [*d.get('tags', {}), *d.get('remove', [])] if k not in ids]
        for a in d.get('add', []):
            P = [a['at']] if 'at' in a else a.get('line') or a.get('area') or []
            if not P or not all(len(p) == 2 and inside(p) for p in P) or not a.get('tags'): err.append(f'add: {str(a)[:120]}')
        for t in d.get('trees', []):
            if t.get('kind', 'leaf') not in TREES or not all(inside(p) for p in ([t['at']] if 'at' in t else t.get('row', [[1e9, 0]]))): err.append(f'trees: {str(t)[:120]}')
        for t in d.get('things', []):
            n, P = (t.get('row'), t.get('line', [[1e9, 0]])) if isinstance(t, dict) else (t[0], [t[1:3]])
            if n not in THINGS or not all(inside(p) for p in P): err.append(f'things: {str(t)[:120]}')
        err += [f'{s}: {q}' for s in ('no_trees', 'no_things') for q in d.get(s, []) if len(q) < 3 or not inside(q) or q[2] > 80]
        n = {k: len(v) for k, v in d.items()}; print(f.name, n, 'OK' if not err else f'{len(err)} MISTAKES'); [print('  ', e) for e in err[:60]]; bad += len(err)
    return bad


def put(area):
    f = DIR / f'{area}.json'; d = json.loads(f.read_text()) if f.exists() else {}; n = json.loads(sys.stdin.read())
    for k, v in n.items():
        if k in ('buildings', 'tags'):
            for i, q in v.items():
                o = d.setdefault(k, {}).setdefault(i, {}); look = {**o.get('look', {}), **q.get('look', {})}; o.update(q)
                if look: o['look'] = look
        else: d[k] = d.get(k, []) + [q for q in v if q not in d.get(k, [])]
    L = ['{']      # one line per entry, so that changes stay readable
    for a, (k, v) in enumerate(d.items()):
        J = lambda q: json.dumps(q, ensure_ascii=False); it = [f'  {J(i)}: {J(q)}' for i, q in v.items()] if isinstance(v, dict) else ['  ' + J(q) for q in v]; L += [f' {J(k)}: ' + ('{' if isinstance(v, dict) else '['), ',\n'.join(it), (' }' if isinstance(v, dict) else ' ]') + (',' if a < len(d) - 1 else '')]
    f.write_text('\n'.join(L + ['}']) + '\n'); return check(area)


if __name__ == '__main__': sys.exit(1 if (put(sys.argv[2]) if sys.argv[1] == 'put' else check(*sys.argv[2:3])) else 0)
