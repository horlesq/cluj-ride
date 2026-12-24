# The walls of the centre that were straightened from Panoramax street photos (tools/facades_real.py) -> every window, door, shop and balcony at its real place and size, as numbers.
# The game builds them from models (src/gen/buildings.js, "fw"); the photos themselves are not in it.
#   raw/pano/lay/rect/<wall>_0.jpg + _f.png (labels: WALLS=/w/raw/pano/lay OWL=0 tools/fac_seg.sh) -> raw/pano/fronts.json {building id: {w: [[ring, edge, [x, y, width, height, model]... in cm, balconies [x, y, width]..., height of the string course, '#ground floor factor']], ...}}
# Usage: .venv/bin/python tools/photo_walls.py
import json, pathlib
import cv2, numpy as np
R = pathlib.Path(__file__).resolve().parent.parent; D = R / 'raw/pano'; PPM = 32
P = json.loads((D / 'walls125.json').read_text()); B = {b['id']: b for b in json.loads((R / 'raw/buildings.json').read_text())}; X = {r['k']: r for r in json.loads((D / 'lay/rect.json').read_text())}
F = {n: i for i, n in enumerate(['cu_plain', 'cu_pediment', 'cu_arched', 'cu_baroque', 'cu_balcony', 'cu_twin', 'cg_window', 'cg_gate', 'cg_shop_arch', 'cg_shop_wood', 'cg_shop_door', 'cg_door', 'hs_window', 'hs_window2', 'hs_door', 'bl_window', 'bl_window_ac', 'bl_loggia', 'bl_balcony', 'bl_entry', 'pb_window', 'pb_door', 'md_glass', 'md_strip', 'in_shop', 'in_clad', 'ch_lancet'])}
# looked at one by one: pictures too smeared, or showing another house: these walls keep the regular rhythm of their building
SKIP = set('2655 3346 35365 36511 2540 2039 2311 2487 2496 36301 3361 3359 3360 3356 3358 3357 18504 18505 36068 36580 36581 36579 1992 2422 5313 3212'.split())
WIN = {'17283872': 'md_glass', '276704390': 'md_glass', '184166683': 'md_glass', '276703669': 'md_glass', '275141078': 'bl_window', '275141082': 'hs_window', '202369184': 'hs_window', '244018149': 'md_glass', '227338615': 'md_glass', '275062923': 'md_glass', '1351675330': 'hs_window', '202369174': 'hs_window', '1354046963': 'cu_plain'}; WALLWIN = {'5452': 'hs_window'}
ARCHED = {'34586'}; SCALE = {'3351': .87, '35432': .8}      # a palace whose camera distance came out too long
# height of the wall up to the cornice, read off the pictures; before, part of the roof had been counted in
EAVE = {237823685: 19.6, 207484281: 8.4, 275074361: 10.1, 275074371: 7.6, 1225777978: 15.2, 275141052: 8.8, 275062929: 8.2, 275141114: 9.4, 275141104: 10.8, 1351675330: 8.6, 1351675328: 9.0, 1351675326: 8.7, 1351675325: 8.9, 275074328: 8.1,
        202367439: 9.7, 202367493: 9.8, 202367491: 8.6, 202393379: 10.0, 202393315: 10.7, 202369057: 7.4, 1336284896: 8.7, 202369162: 10.0, 1338913792: 8.8, 1225022376: 17.6, 275141071: 9.2, 1351675331: 9.4, 275140980: 8.2, 1354046961: 4.8,
        1346068821: 6.8, 1351678923: 8.2, 933650162: 8.6, 275074344: 5.4, 202393359: 10.8, 202393378: 10.6, 276704879: 6.8, 275141001: 7.7, 227338615: 18.6, 276162768: 13.0, 276162697: 12.7, 15426858: 13.2, 1149839479: 12.6, 276703669: 13.4,
        202369179: 9.4, 202369184: 11.4, 1228996708: 10.6, 1225777977: 11.8}


# wall colours, storeys above and ground floor, chosen by eye from the pictures (the evening sun misleads a median); a wall number where one side of a building differs
COL = {237823685: 'e3ddc6 a9805c', 207484281: 'e6d3a0 e0d2b0', 17283872: 'f0f0ee d8d8d6', 276704879: 'b3a58d a8997f', 202668983: 'c6b5ad b3a29b', 276704390: 'e8d23a e8d23a', 276703630: 'ecd594 e3c98c', 184166683: 'cfc8bb c3bbad', 276703669: 'd6d2ca a8a69f', 1225777977: 'c98f93 a9888a',
       237357950: 'bf6a4c e6d4b6', 275080551: 'e4cf86 cdb476', '5452': 'e2c9a4 dccfc0', 275080549: 'c0714f e6d6c2', 275074344: 'c7a9a6 c7b8ad', 275074371: 'b3b6c2 a6a7b0', 275074361: 'ded3c3 cfc0ae', 1225777978: 'ecd25a c9d8bd', '34832': 'bf7f7a b5746f', '34833': 'e6d35f b8b7a0',
       275062923: 'cfcbbe c3beb0', 1354046965: 'd7ae62 cdbf9c', '35622': 'c2a877 d5cdbd', 275141078: 'eedfd0 8e7f80', 275141001: 'eed9c4 b78d88', 275141004: 'f2ecdc ece0cc', 275141082: 'eccdb4 ead4bd', 1354046963: 'b08f80 ab8d84', 275140961: 'f1ede2 ece4d6', 275141052: 'ecc894 dcb57c',
       1354046961: 'cfaaa6 c09c98', 275140980: 'f0dca6 d8c24c', 1354046960: 'ccd4d8 c3c9cf', 275062929: 'd4d2cb c6ccd2', 1351678924: 'dcdcde d2d2d6', 275140999: 'f0e0c4 e2c878', 1351678923: 'a98a74 a58c80', 275141071: 'efe0c8 dcbb6e', 1351675332: 'd3dccd cdd2d2', 275141114: 'c9605c b84a4c',
       1351675331: 'bfdccd d3dad8', 275141104: 'dcd6c0 c9c6b8', 1351675330: 'e2e2e0 dcdcda', 1351675328: 'e0b29e d9ab9a', 1351675326: 'd0a08c c9a896', 1351675325: 'c3d7e8 cbd9e2', 275074328: 'deb07a d3a676', 202367439: 'cfc58c cfd07e', 202367433: 'dcb98a d6b184', 202367493: 'a9c693 93b57c',
       202393359: 'efdcc8 e3c4b4', 202367491: 'b9b3ab 8f8a8a', 202393378: 'f0dccb ecd0c4', 202393379: 'c25a4c b9473f', 1347531551: 'dccfca c3d6b0', 202367427: 'e6d8b8 dccaa8', 202393315: 'eecbb2 e6bfa6', 1149839479: 'e0b878 cf9f5c', 1149839478: 'b9cf7a a9a27a', 202369057: 'c3b0aa b79e92',
       1336284896: 'a9a6a4 8a8583', 1346068821: 'c2aea2 b5a196', 202369162: 'e4b896 d19f7e', 202369179: 'ecdcae e3cfa2', 275141068: 'd8ab72 b98e66', 933650162: 'c8d9ec c2d3e6', 202369174: 'dcd5be e4e6ea', 202369103: 'd6c9bb cbbcaa', 1338913792: 'e2d6c6 d8ccbc', 202369184: 'd7e0ea ccd4dc',
       1228996708: 'e6cf9c 8c7868', '34892': 'dca98e c99f88', 247586363: 'c8453c cdb3ad', 247586365: 'e6dcc4 ded4bc', 227338615: 'cdbd9f b9ad97', 244018149: 'dedbd0 c9c6bc', 1225022376: 'dcab50 cf9f4e', 276162697: 'd3ab62 dcc48a', '10175': 'cdbfa6 dcd6cc', 276162768: 'dcd4cc d2c9c0', 15426858: 'e6d2cc dcb96c'}


def win_of(w): return WALLWIN.get(w['k']) or WIN.get(str(w['id']), 'cu_plain')


def boxes(m, wmin, hmin, amin, close=5):
    m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)); m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((close, close), np.uint8)); n, lab, st, _ = cv2.connectedComponentsWithStats(m, connectivity=4); out = []
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if w >= wmin * PPM and h >= hmin * PPM and a >= amin * PPM * PPM: out.append((x, y, w, h, a / (w * h), lab[y:y + h, x:x + w] == i))
    return out


def split(b):
    """two storeys of windows that ran together, or a pair side by side with a pier between them"""
    x, y, w, h, f, m = b; out = [b]
    row = m.mean(1)
    if h > 3.6 * PPM:
        z = slice(int(h * .3), int(h * .7)); j = int(np.argmin(row[z])) + z.start
        if row[j] < .55 * np.median(row): out = [(x, y, w, j, f, m[:j]), (x, y + j, w, h - j, f, m[j:])]
    r = []
    for x, y, w, h, f, m in out:
        col = m.mean(0)
        if w > 1.7 * PPM and w > .8 * h:
            z = slice(int(w * .3), int(w * .7)); j = int(np.argmin(col[z])) + z.start
            if col[j] < .45 * np.percentile(col, 80): r += [(x, y, j, h, f, m[:, :j]), (x + j, y, w - j, h, f, m[:, j:])]; continue
        r.append((x, y, w, h, f, m))
    return r


def read(w):
    k = w['k']; g = cv2.imread(str(D / f'lay/rect/{k}_0_f.png'), 0); im = cv2.imread(str(D / f'lay/rect/{k}_0.jpg')); ny, nx = im.shape[:2]; g = cv2.resize(g, (nx, ny), interpolation=cv2.INTER_NEAREST); H = X[k]['h']; b = B[w['id']]; s = SCALE.get(k, 1)
    if k not in SCALE and w['id'] not in EAVE and .8 < b['wh'] / H < 1.25: s = b['wh'] / H
    base = 96 + H * PPM; L = w['L']; Y = lambda py: (base - py) / PPM * s; wh = EAVE.get(w['id'], b['wh']); O = []; bal = []
    for x, y, bw, bh, f, m in [q for b_ in boxes(np.isin(g, (3, 8)), .42, .55, .3) for q in split(b_)]:
        y0, y1 = Y(y + bh), Y(y); W_, H_ = bw / PPM, y1 - y0
        if y1 > wh - .3 or y0 < .1 and H_ < 1.5 or W_ < .42 or H_ < .5 or f < .45: continue
        c = max(1, bw // 5); top = m[:max(2, int(bw * .22))]; corner = (top[:, :c].mean() + top[:, -c:].mean()) / 2; arch = corner < .3 and H_ > 1.3 * W_
        up = g[max(0, y - int(.75 * PPM)):max(1, y - 4), x:x + bw]; ped = np.isin(up, (5, 9, 10)).mean() > .38 if up.size else False
        O.append(dict(x=(x + bw / 2) / PPM, w=W_, y=y0, h=H_, t='arch' if arch else 'ped' if ped else 'win', c=corner if H_ > 1.25 * W_ else 1))
    for cls, t in ((12, 'shop'), (4, 'door')):
        for x, y, bw, bh, f, m in boxes(g == cls, .6, 1.1, .8, 9):
            y0, y1 = Y(y + bh), Y(y)
            if y0 > (2 if t == 'door' else 1.7) or y1 - y0 < 1.3 or y1 < 1.9 or f < .4: continue      # the lower part is often hidden by cars: both reach the ground
            c = max(1, bw // 6); top = m[:max(2, int(bh * .1))]; O.append(dict(x=(x + bw / 2) / PPM, w=bw / PPM, y=0, h=min(y1, 4.8), t=t, a=(top[:, :c].mean() + top[:, -c:].mean()) / 2 < .3))
    for x, y, bw, bh, f, m in boxes(g == 7, .7, .35, .35, 9):
        y0, y1 = Y(y + bh), Y(y)
        if 2.2 < y0 < wh - 1.5 and bw / PPM < 11 and y1 - y0 < 3.2: bal.append([(x + bw / 2) / PPM, y0, bw / PPM])
    # on the ground a shop or a door wins over the window seen in it; what is left of the window stays if it is mostly outside
    keep = []
    for o in sorted(O, key=lambda o: ({'door': 0, 'shop': 1}.get(o['t'], 2), -o['w'] * o['h'])):
        ov = lambda q: max(0, min(o['x'] + o['w'] / 2, q['x'] + q['w'] / 2) - max(o['x'] - o['w'] / 2, q['x'] - q['w'] / 2)) * max(0, min(o['y'] + o['h'], q['y'] + q['h']) - max(o['y'], q['y'])) / (o['w'] * o['h'])
        if o['x'] - o['w'] / 2 < .12 and o['w'] < .7 or o['x'] + o['w'] / 2 > L - .12 and o['w'] < .7: continue      # cut by the edge of the wall
        if any(ov(q) > .3 for q in keep):
            q = max(keep, key=ov)
            if o['t'] not in ('door', 'shop') and q['t'] == 'shop' and o['y'] < 3.4: a, e = min(q['x'] - q['w'] / 2, o['x'] - o['w'] / 2), max(q['x'] + q['w'] / 2, o['x'] + o['w'] / 2); t1 = max(q['y'] + q['h'], o['y'] + o['h']); q.update(x=(a + e) / 2, w=e - a, h=min(t1, 4.6) - q['y']) if e - a < 6 else None      # a shop window seen in two halves
            continue
        keep.append(o)
    return keep, bal, g, im, Y, wh, L


def rows(O):
    """storeys: windows whose heights overlap belong together"""
    r = []
    for o in sorted(O, key=lambda o: o['y'] + o['h'] / 2):
        c = o['y'] + o['h'] / 2
        for q in r:
            if abs(c - q['c']) < max(1.15, .55 * min(o['h'], float(np.median([a['h'] for a in q['o']])))): q['o'].append(o); q['c'] = float(np.median([a['y'] + a['h'] / 2 for a in q['o']])); break
        else: r.append(dict(c=c, o=[o]))
    return sorted(r, key=lambda q: q['c'])


def even(O, L, b, free):
    """similar windows in a storey get the same height, sill and width; windows that a tree or a lamp hid come back where the other storeys have them"""
    up = [o for o in O if o['t'] in ('win', 'arch', 'ped') and o['y'] > 2.3]; low = [o for o in O if o not in up]; R_ = [q for q in rows(up) if len(q['o']) > 1 or L < 7 or len(up) < 4]
    for q in R_:
        big = [o for o in q['o'] if o['w'] < 2.6]
        if len(big) > 2:
            h, y, w_ = (float(np.median([o[k] for o in big])) for k in ('h', 'y', 'w')); arch = float(np.median([o['c'] for o in big])) < .46; ped = sum(o['t'] == 'ped' for o in big) > .4 * len(big)
            for o in big:
                if free: continue
                if abs(o['h'] - h) < .45 * h: o.update(h=h, y=y)
                if abs(o['w'] - w_) < .4 * w_: o['w'] = w_
                if o['t'] != 'arch' or not arch: o['t'] = 'arch' if arch and abs(o['w'] - w_) < .3 else 'ped' if ped else 'win'
    if len(R_) > 1 and not free:
        cols = []
        for q in R_:
            for o in q['o']:
                c = next((c for c in cols if abs(c['x'] - o['x']) < .7), None)
                if c: c['o'].append(o); c['x'] = float(np.mean([a['x'] for a in c['o']]))
                else: cols.append(dict(x=o['x'], o=[o]))
        for q in R_:
            if len(q['o']) < 3: continue
            m = {k: float(np.median([o[k] for o in q['o']])) for k in ('h', 'y', 'w')}; clear = lambda x, w_: all(abs(o['x'] - x) > (o['w'] + w_) / 2 + .15 or min(o['y'] + o['h'], m['y'] + m['h']) - max(o['y'], m['y']) < .1 for z in R_ for o in z['o']) and all(abs(o['x'] - x) > (o['w'] + w_) / 2 + .1 or o['y'] + o['h'] < m['y'] + .1 for o in low); t = max(('win', 'arch', 'ped'), key=lambda t: sum(o['t'] == t for o in q['o']))
            for c in cols:
                if len(c['o']) * 2 >= len(R_) and clear(c['x'], m['w']): q['o'].append(dict(x=c['x'], w=min(m['w'], c['o'][0]['w']), y=m['y'], h=m['h'], t=t, c=1))
    # ground floor windows in a row of three or more: the same rules
    g = [o for o in low if o['t'] in ('win', 'arch', 'ped') and o['h'] > 1.2]
    if len(g) > 2 and not free:
        arch = float(np.median([o['c'] for o in g])) < .46
        for o in g: o['t'] = 'arch' if arch and o['h'] > 1.2 * o['w'] else 'win'
    return low + [o for q in R_ for o in q['o']], R_


out = {}; stats = dict(walls=0, openings=0, balconies=0)
for w in P:
    if w['k'] in SKIP or w['id'] not in B: continue
    O, bal, g, im, Y, wh, L = read(w); id_ = str(w['id']); free = w['k'] in ('4260', '34148', '17682', '3211', '3210'); O, R_ = even(O, L, B[w['id']], free)
    if len(O) < 2: print('nothing to see on', w['k']); continue
    # nothing on top of something else
    # doors and shop windows of one front are mostly equally high
    g_ = [o for o in O if o['t'] in ('door', 'shop') and o['w'] < 3.2]
    if len(g_) > 3:
        h = float(np.percentile([o['h'] for o in g_], 65)); a_ = np.mean([bool(o.get('a')) for o in g_]) > .4
        for o in g_:
            if abs(o['h'] - h) < .5 * h: o['h'] = h
            if a_ and o['t'] == 'shop': o['a'] = True
    for o in O:
        if w['k'] in ARCHED and o['t'] == 'win' and o['h'] > 1.6: o['t'] = 'arch'
        if o['t'] in ('win', 'arch') and o['y'] < .6 and o['w'] > 1.7 and o['h'] > 1.9 and win_of(w) != 'md_glass': o.update(t='door' if o.get('c', 1) < .55 else 'shop', a=True if o.get('c', 1) < .55 else False, h=min(4.8, o['y'] + o['h']), y=0)
    one = []
    for o in sorted(O, key=lambda o: ({'door': 0, 'shop': 1}.get(o['t'], 2), -o['w'] * o['h'])):
        if all(min(o['x'] + o['w'] / 2, q['x'] + q['w'] / 2) - max(o['x'] - o['w'] / 2, q['x'] - q['w'] / 2) < .12 or min(o['y'] + o['h'], q['y'] + q['h']) - max(o['y'], q['y']) < .1 for q in one): one.append(o)
    O = one; win = win_of(w); q = []; tops = [o['y'] + o['h'] for o in O if o['y'] < 1.6]; low = [r['c'] - np.median([o['h'] for o in r['o']]) / 2 for r in R_]; first = min([v for v in low if v > 2.6], default=0)
    # storeys above the picture's edge go on as below
    if R_ and len(R_[-1]['o']) > 1 and w['id'] not in EAVE or w['id'] in (227338615, 202369184) and R_:
        p = R_[-1]['c'] - R_[-2]['c'] if len(R_) > 1 else 3.4; p = min(max(p, 2.9), 4.8); top = R_[-1]; n = 1
        while top['c'] + n * p + 1.4 < wh and X[w['k']]['h'] < .8 * wh: O += [dict(o, y=o['y'] + n * p) for o in top['o']]; n += 1
    for o in O:
        t = o['t']; ground = o['y'] < 2.3
        if t == 'shop': m = 'cg_shop_arch' if o.get('a') and o['w'] < 4 else 'in_shop' if win in ('md_glass', 'bl_window') else 'cg_shop_wood' if (int(w['k']) + round(o['x'])) % 5 == 0 else 'cg_shop_door'
        elif t == 'door': m = 'cg_gate' if o['w'] > 1.9 else 'pb_door' if win in ('md_glass', 'bl_window') else 'cg_door'
        elif win in ('md_glass',): m = 'md_glass'
        elif t == 'arch': m = 'cu_arched'
        elif ground and win == 'cu_plain': m = 'cg_window' if o['h'] < 2.3 * o['w'] else 'cu_plain'
        elif win == 'cu_plain' and t == 'ped': m = 'cu_pediment'
        else: m = win
        n = max(1, round(o['w'] / max(1.2, min(2.6, o['h'])))) if m in ('md_glass', 'in_shop') or m not in ('cg_gate', 'cg_shop_arch') and o['w'] > (3.3 if t == 'shop' else 2.6) else 1; gap = .82 if n > 1 and m not in ('md_glass', 'in_shop') else 1
        for j in range(n): q += [round((o['x'] - o['w'] / 2 + o['w'] * (j + .5) / n) * 100), round(o['y'] * 100), round(o['w'] / n * gap * 100), round(o['h'] * 100), F[m]]
    # string course: the line between the ground floor and the first storey that cuts the fewest openings
    course = max(2.6, (max(tops, default=0) + first) / 2) if first and tops and first - max(tops) < 3.5 else first - .5 if first else 0
    if course: course = min((sum(o['y'] < y - .05 and o['y'] + o['h'] > y - .15 for o in O) * 10 + abs(y - course), y) for y in np.arange(max(2.4, course - .9), course + .9, .1))[1]
    col = COL.get(w['k']) or COL.get(w['id']); col = ['#' + v for v in col.split()] if col else None
    # a balcony has a window or a door above its slab
    bal = [v for v in bal if v[2] > 1.1 and any(-.7 < o['y'] - v[1] < 1.7 and abs(o['x'] - v[0]) < (o['w'] + v[2]) / 2 for o in O)]
    out.setdefault(id_, dict(w=[]))['w'].append([w['r'], w['i'], q, [round(v * 100) for b_ in bal for v in b_], round(course * 100), col, round(L * 10)]); stats['walls'] += 1; stats['openings'] += len(q) // 5; stats['balconies'] += len(bal)
    out[id_].setdefault('lv', len(R_) + 1); out[id_]['lv'] = max(out[id_]['lv'], len(R_) + 1)
    if w['id'] in EAVE: out[id_]['wh'] = EAVE[w['id']]
for v in out.values():      # the other walls of the building take over the colours and the line of its longest measured front
    m = max(v['w'], key=lambda m: m[6]); v['c'] = m[5][0] if m[5] else None; v['gc'] = [m[4], m[5][1]] if m[5] and m[4] else None
(D / 'fronts.json').write_text(json.dumps(out)); print(stats, 'on', len(out), 'buildings', (D / 'fronts.json').stat().st_size // 1024, 'KB')
