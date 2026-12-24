# Walks every main and secondary street and puts an open street photo beside the game, seen from the same spot. Buildings carry the same letter in both pictures.
#   walk.py plan                      which views there are -> build/walk/views.json   (photos: Mapillary and Panoramax, CC BY-SA 4.0; streets without photos get game pictures only)
#   walk.py photos [area]             downloads the photos (1024 px)
#   tools/walk_shots.sh [area]        takes the game pictures on the GPU -> build/walk/shot/<view>.jpg
#   walk.py sheets [area]             build/walk/<area>/<nnn>.jpg and .txt, streets in order
#   walk.py zoom <view> [u v [size]]  one view large (photo from the 2048 px version, u v = middle of the cut-out, 0 to 1)
#   walk.py at <view> <u> <v>         where a point of the picture lies on the ground (x, z), and the nearest building
#   walk.py info <x> <z> [r]          what the game and the map have around a place
import collections, json, math, os, pathlib, sys
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / 'tools')); D = ROOT / 'raw/mly'; O = ROOT / 'build/walk'
from build import Terrain, proj, way_coords, PLAY, LineString, Point, element_polygon
from area import TILE, I0, I1, J0, J1
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial import cKDTree
AREAS = {'manastur': ['Mănăștur', 'Grădinile Mănăștur', 'Plopilor', 'Răzoare', 'Valea Gârbăului'], 'centru': ['Centru', 'Cetățuie', 'Între Ape'], 'marasti': ['Mărăști', 'Aurel Vlaicu', 'Între Lacuri'], 'gheorgheni': ['Gheorgheni', 'Micro 1', 'Micro 2', 'Micro 3', 'Micro 4', 'Andrei Mureșanu'], 'zorilor': ['Zorilor', 'Europa', 'Bună Ziua', 'Făget', 'Becaș'], 'grigorescu': ['Grigorescu', 'Gruia', 'Dâmbul Rotund', 'Cordoș', 'Zona Industrială Vest'], 'iris': ['Iris', 'Bulgaria', 'Zona Industrială Est'], 'est': ['Someșeni', 'Borhanci', 'Sopor']}
CLASS = {**dict.fromkeys(('trunk', 'primary', 'secondary'), 0), 'tertiary': 1, **dict.fromkeys(('residential', 'unclassified', 'living_street', 'pedestrian'), 2)}
W_, H_ = 900, 600


def ground():
    return Terrain(np.load(ROOT / 'build/terrain.npy'), dict(x0=I0 * TILE, z0=J0 * TILE, step=5., nx=(I1 - I0) * TILE // 5 + 1, nz=(J1 - J0) * TILE // 5 + 1, min=0.))


def buildings():
    B = json.loads((ROOT / 'raw/buildings.json').read_text()); S = []
    for n, b in enumerate(B):
        o = np.array(b['o']).reshape(-1, 2); q = np.roll(o, -1, 0); S.append(np.c_[o, q, np.full(len(o), n)])
    return B, np.vstack(S)


def cameras():
    """every photo that can be used: [x, z, height above the street, forward vector, vertical opening angle, how sure, year, kind, id]"""
    import cv2
    FLIP = np.array([[1., 0, 0], [0, 0, 1], [0, -1, 0]]); S = json.loads((D / 'shots.json').read_text()); C = json.loads((D / 'cams.json').read_text()); IX = {p['id']: p for p in json.loads((D / 'index.json').read_text())}; out = []
    for i, s in S.items():
        yr = 1970 + s.get('captured_at', IX.get(i, {}).get('captured_at', 0)) / 3.156e10; g = C.get(i); good = bool(g) and g['res'] < .75 and g['n'] >= 25 and g['part'] > .3 and g['q'] > .22; sph = s.get('camera_type') in ('spherical', 'equirectangular'); q = s.get('quality_score') or IX.get(i, {}).get('quality_score') or .3
        if s.get('exif_orientation', 1) != 1 or not s.get('computed_geometry') or not s.get('computed_rotation'): continue
        if good: x, z = g['c']; y = g['y']; R = np.array(g['R']).reshape(3, 3)
        else: lo, la = s['computed_geometry']['coordinates']; x, z = proj(la, lo); y = 1.9; R = cv2.Rodrigues(np.array(s['computed_rotation'], float))[0] @ FLIP.T
        f = R[2]; right = R[0]; roll = math.degrees(math.asin(max(-1, min(1, right[1]))))
        if sph: out.append((x, z, y, f.tolist(), 0, good, yr, 'ms', i, q, roll)); continue
        k = s.get('camera_parameters') or [.85]; w, h = s.get('width') or 4, s.get('height') or 3; fr = g['cam'].get('focal', g['cam'].get('focal_x', .85)) if good else k[0]
        if not .3 < fr < 1.6 or abs(f[1]) > .3 or abs(roll) > 9 or w < h * 1.2: continue
        hf = 2 * math.atan(.5 / fr); out.append((x, z, y, f.tolist(), math.degrees(2 * math.atan(math.tan(hf / 2) / 1.5)), good, yr, 'mp', i, q, roll))
    from pano import index
    P = json.loads((ROOT / 'raw/pano/poses.json').read_text())
    for p in index():
        q = P.get(p['id']); x, z, az, y = (q[0], q[1], q[2], q[3]) if q else (p['x'], p['z'], p['az'], 2.2); a = math.radians(az); out.append((x, z, y, [math.sin(a), 0, -math.cos(a)], 0, bool(q), 2026.3, 'ps', p['id'], .8, 0))
    return out


def plan():
    els = json.loads((ROOT / 'raw/osm.json').read_text())['elements']; HO, S = [], collections.defaultdict(list); T = ground(); of = {h: a for a, L in AREAS.items() for h in L}
    for e in els:
        t = e.get('tags') or {}
        if t.get('place') in ('suburb', 'quarter', 'neighbourhood') and t.get('name') in of and e['type'] == 'node': HO.append((of[t['name']], *proj(e['lat'], e['lon']), t['name']))
        if e['type'] == 'way' and t.get('highway', '').replace('_link', '') in CLASS and len(e['geometry']) > 1 and t.get('area') != 'yes' and t.get('tunnel') != 'yes':
            l = LineString(way_coords(e))
            if PLAY.contains(l.centroid) and (t.get('name') or CLASS[t['highway'].replace('_link', '')] < 2 or l.length > 120): S[t.get('name') or f"(no name, {t['highway']})"].append((CLASS[t['highway'].replace('_link', '')], e['id'], l))
    hk = cKDTree([h[1:3] for h in HO]); C = cameras(); K = cKDTree([(c[0], c[1]) for c in C]); used = {}; views = []; km = collections.Counter(); print('photos', len(C), 'well placed', sum(c[5] for c in C), flush=True)
    for name in sorted(S, key=lambda n: (min(w[0] for w in S[n]), -sum(w[2].length for w in S[n]))):
        seen = []; flip = 0
        for cl, wid, l in sorted(S[name], key=lambda w: (w[2].centroid.x, w[2].centroid.y)):
            gap = 48 if cl < 2 else 62; d = min(l.length / 2, 14)
            while d < l.length:
                q, q2 = l.interpolate(d), l.interpolate(min(l.length, d + 1.5)); q0 = l.interpolate(max(0, d - 1.5)); d += 12; p = np.array([q.x, q.y])
                if any(math.dist(p, s) < gap for s in seen[-400:]) or not PLAY.contains(q): continue
                t = np.array([q2.x - q0.x, q2.y - q0.y]); t /= np.linalg.norm(t) or 1; near = K.query_ball_point(p, 13); best = None; h = HO[hk.query(p)[1]]
                for j in near:
                    c = C[j]; f = np.array([c[3][0], c[3][2]]); f /= np.linalg.norm(f) or 1; al = f @ t
                    if used.get(c[8]): continue
                    s = c[9] * .6 + .5 * c[5] + .12 * (c[6] - 2014) / 2 + (.5 if c[7] in ('ms', 'ps') else (.35 if (al > 0) == (flip % 2 == 0) else 0) + (.2 if .2 < abs(al) < .95 else 0)) - math.dist(p, c[:2]) * .02
                    if best is None or s > best[0]: best = (s, c, al)
                if not best and any(math.dist(p, s) < (75 if cl < 2 else 125) for s in seen[-400:]): continue
                seen.append(tuple(p)); km[(h[0], cl, bool(best))] += 1; base = dict(a=h[0], hood=h[3], st=name, cl=cl, way=wid, x=round(float(p[0]), 1), z=round(float(p[1]), 1)); flip += 1
                if not best: # game only: along the street, turned a little to one side
                    a = math.atan2(t[0], t[1]) + (.45 if flip % 2 else math.pi - .45); views.append({**base, 'c': [float(p[0]), T.at(*p) + 2., float(p[1])], 'f': [math.sin(a), .03, math.cos(a)], 'vf': 58}); continue
                c = best[1]; used[c[8]] = 1; Y = T.at(c[0], c[1]) + c[2]; cam = dict(c=[c[0], Y, c[1]], good=bool(c[5]), yr=round(c[6], 1), src=c[7], id=c[8])
                if c[7] == 'mp': views.append({**base, **cam, 'f': c[3], 'vf': c[4]}); continue
                a = math.atan2(t[0], t[1])      # a panorama gives two views, half to the left and half to the right
                for s_ in ((.75, -.75) if flip % 2 else (math.pi - .75, math.pi + .75)): b = a + s_; views.append({**base, **cam, 'f': [math.sin(b), .1, math.cos(b)], 'vf': 60, 'R': c[3]})
    for n, v in enumerate(views): v['n'] = n
    O.mkdir(exist_ok=True); (O / 'views.json').write_text(json.dumps(views)); cnt = collections.Counter((v['a'], 'photo' if 'id' in v else 'game') for v in views); print(len(views), 'views'); [print(f'{a:11s}', cnt[(a, 'photo')], 'with photo', cnt[(a, 'game')], 'without,', len({v['st'] for v in views if v['a'] == a}), 'streets') for a in AREAS]


VIEWS = lambda: json.loads((O / 'views.json').read_text())
PH = O / 'ph'


def photos(area=None, big=()):
    from concurrent.futures import ThreadPoolExecutor
    from mly_index import get
    import urllib.request
    PH.mkdir(exist_ok=True); V = [v for v in VIEWS() if 'id' in v and (area is None or v['a'] == area)]; ids = sorted({v['id'] for v in V if v['src'][0] == 'm' and not (PH / f"{v['id']}.jpg").exists() and not (D / 'img' / f"{v['id']}.jpg").exists()}); sph = {v['id'] for v in V if v['src'] == 'ms'}
    def grp(a):
        ids, field = a; d = get(f"https://graph.mapillary.com/?ids={','.join(ids)}&fields={field}") or {}; n = 0
        for i, v in d.items():
            for _ in range(3):
                try: b = urllib.request.urlopen(v[field], timeout=120).read(); (PH / f'{i}.jpg').write_bytes(b); n += 1; break
                except Exception: pass
        return n
    jobs = [(q[k:k + 25], f) for q, f in (([i for i in ids if i not in sph], 'thumb_1024_url'), ([i for i in ids if i in sph], 'thumb_2048_url')) for k in range(0, len(q), 25)]
    with ThreadPoolExecutor(5) as ex: print('Mapillary', sum(ex.map(grp, jobs)), 'of', len(ids), flush=True)
    from pano import index, image
    P = {p['id']: p for p in index()}; L = sorted({v['id'] for v in V if v['src'] == 'ps' and not (ROOT / 'raw/pano/sd' / f"{v['id']}.jpg").exists()}); n = 0
    for i in L:      # one at a time: the server limits faster use
        try: image(P[i], 'sd'); n += 1
        except Exception as e: print('panoramax', str(e)[:80])
    print('Panoramax', n, 'of', len(L))


def photo(v, big=False):
    """the photo as the game camera sees it: same direction, same opening angle, 3 : 2"""
    import cv2
    f = (ROOT / 'raw/pano/sd' if v['src'] == 'ps' else D / 'img' if (D / 'img' / f"{v['id']}.jpg").exists() else PH) / f"{v['id']}.jpg"
    if big and v['src'][0] == 'm' and f.parent == PH:
        f = PH / f"{v['id']}_big.jpg"
        if not f.exists():
            from mly_index import get
            import urllib.request
            d = get(f"https://graph.mapillary.com/{v['id']}?fields=thumb_2048_url"); f.write_bytes(urllib.request.urlopen(d['thumb_2048_url'], timeout=120).read())
    if not f.exists(): return Image.new('RGB', (W_, H_), (60, 60, 60))
    im = Image.open(f).convert('RGB'); w, h = im.size; K = 2 if big else 1
    if v['src'] == 'mp': ch = min(h, int(w / 1.5)); return im.crop((0, (h - ch) // 2, w, (h - ch) // 2 + ch)).resize((W_ * K, H_ * K), Image.LANCZOS)
    F = np.array(v['f']) / np.linalg.norm(v['f']); r = np.cross(F, [0, 1, 0]); r /= np.linalg.norm(r); u = np.cross(r, F); t = math.tan(math.radians(v['vf'] / 2)); x, y = np.meshgrid(np.linspace(-1.5 * t, 1.5 * t, W_ * K), np.linspace(t, -t, H_ * K)); d = F + x[..., None] * r + y[..., None] * u; b = np.arctan2(d[..., 0], -d[..., 2]); el = np.arctan2(d[..., 1], np.hypot(d[..., 0], d[..., 2])); b0 = math.atan2(v['R'][0], -v['R'][2]); U = ((b - b0) / (2 * math.pi) + .5) % 1 * w; V_ = (.5 - el / math.pi) * h
    a = np.asarray(im); return Image.fromarray(cv2.remap(np.concatenate([a, a[:, :8]], 1), U.astype(np.float32), V_.astype(np.float32), cv2.INTER_CUBIC))


def basis(v): F = np.array(v['f'], float); F /= np.linalg.norm(F); r = np.cross(F, [0, 1, 0]); r /= np.linalg.norm(r); return F, r, np.cross(r, F), math.tan(math.radians(v['vf'] / 2))


def seen(v, B, SEG, MID, far=150):
    """the buildings in the picture, from left to right: (index, u, v, distance)"""
    c = np.array([v['c'][0], v['c'][2]]); F, r, u, t = basis(v); S = SEG[MID.query_ball_point(c, far + 40)]; hit = collections.defaultdict(list)
    if not len(S): return []
    for x in np.linspace(-1.5, 1.5, 91):
        d = F + x * t * r; d2 = np.array([d[0], d[2]]); d2 /= np.linalg.norm(d2); e = S[:, 2:4] - S[:, :2]; q = S[:, :2] - c; den = d2[0] * e[:, 1] - d2[1] * e[:, 0]; den = np.where(np.abs(den) < 1e-9, 1e-9, den); L = (q[:, 0] * e[:, 1] - q[:, 1] * e[:, 0]) / den; w = (q[:, 0] * d2[1] - q[:, 1] * d2[0]) / den; ok = (L > .5) & (L < far) & (w >= 0) & (w <= 1); top = -9.
        for j in np.flatnonzero(ok)[np.argsort(L[ok])]:
            b = B[int(S[j, 4])]; el = (b['yt'] + b['wh'] - v['c'][1]) / L[j]; lo = max(top, (b['yt'] - v['c'][1]) / L[j])
            if el > top + .012: hit[int(S[j, 4])].append((x / 3 + .5, (lo + el) / 2, L[j], el - lo)); top = el
            if top > 1.2: break
    out = []
    for n, h in hit.items():
        if len(h) < 3 and h[0][2] > 35 or max(q[3] for q in h) * len(h) < .12: continue
        m = h[len(h) // 2]; x = (m[0] - .5) * 3 * t; d = F + x * r; hd = math.hypot(d[0], d[2]); y = (m[1] * hd - d[1]) / u[1] / t if True else 0; out.append((n, m[0], min(.93, max(.05, .5 - y / 2)), min(q[2] for q in h)))
    return sorted(out, key=lambda o: o[1])


FONT = lambda s: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', s) if os.path.exists('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf') else ImageFont.load_default(s)
SURE = {}


def about(b):
    if not SURE: SURE['m'] = json.loads((D / 'final.json').read_text())
    m = SURE['m'].get(str(b['id']), {}); s = ''.join(('H' if 'wall' in m else '', 'C' if 'col' in m else '', 'L' if 'mw' in b else '', 'F' if 'fw' in b else '')); return f"{b['id']} {b['k']} {b['lv']} st. {b['wh']:.1f} m {b['c']} {'flat' if b.get('f') == 1 else 'hip ' + b['rc']}{' nr ' + b['hn'] if b.get('hn') else ''}{' ' + repr(b['n']) if b.get('n') else ''}{' measured:' + s if s else ''}"


def letters(im, L, K=1):
    d = ImageDraw.Draw(im); f = FONT(int(20 * K))
    for k, (n, u, w, r) in enumerate(L): x, y = u * im.width, w * im.height; s = chr(65 + k) if k < 26 else chr(71 + k); d.rectangle([x - 9 * K, y - 12 * K, x + 9 * K, y + 12 * K], fill=(0, 0, 0)); d.text((x, y), s, fill=(255, 235, 80), font=f, anchor='mm')
    return im


WIND = ['S', 'SE', 'E', 'NE', 'N', 'NW', 'W', 'SW']


def sheets(area=None):
    B, SEG = buildings(); MID = cKDTree((SEG[:, :2] + SEG[:, 2:4]) / 2); V = VIEWS()
    for a in ([area] if area else AREAS):
        (O / a).mkdir(exist_ok=True); [f.unlink() for f in (O / a).glob('*')]; L = [v for v in V if v['a'] == a]; P = [v for v in L if 'id' in v]; G = [v for v in L if 'id' not in v]; idx = []; n = 0
        for kind, W, m in (('photo', P, 4), ('game', G, 9)):
            for k in range(0, len(W), m):
                q = W[k:k + m]; n += 1; o = Image.new('RGB', (1210, 1612) if kind == 'photo' else (1212, 806), (20, 20, 20)); T = [f'Sheet {n:03d}: ' + ('photo left, game right' if kind == 'photo' else 'game only, 3 x 3')]
                for j, v in enumerate(q):
                    s = seen(v, B, SEG, MID); g = O / 'shot' / f"{v['n']}.jpg"; g = Image.open(g).convert('RGB') if g.exists() else Image.new('RGB', (W_, H_)); F = v['f']; d = WIND[round(math.atan2(F[0], F[2]) / (math.pi / 4)) % 8]
                    if kind == 'photo': o.paste(letters(photo(v), s, 1.35).resize((602, 401)), (0, j * 403)); o.paste(letters(g, s, 1.35).resize((602, 401)), (606, j * 403)); at = (4, j * 403 + 3)
                    else: at = (j % 3 * 404, j // 3 * 269); o.paste(letters(g, s, 1.7).resize((402, 268)), at)
                    dr = ImageDraw.Draw(o); t = f"v{v['n']} {v['st'][:34]}"; dr.rectangle([at[0], at[1], at[0] + dr.textlength(t, FONT(13)) + 6, at[1] + 17], fill=(0, 0, 0)); dr.text((at[0] + 3, at[1] + 1), t, fill=(255, 255, 255), font=FONT(13))
                    T.append(f"\nv{v['n']} {v['st']} ({['main', 'secondary', 'side'][v['cl']]}, way {v['way']}) at x {v['c'][0]:.0f} z {v['c'][2]:.0f} looking {d}" + (f", photo {v['yr']:.0f}, camera position {'exact' if v['good'] else 'about 3 m'}" if kind == 'photo' else '')); T += [f"  {chr(65 + i) if i < 26 else chr(71 + i)} {r:.0f} m: {about(B[b])}" for i, (b, _, _, r) in enumerate(s[:32])]
                o.save(O / a / f'{n:03d}.jpg', quality=84); (O / a / f'{n:03d}.txt').write_text('\n'.join(T) + '\n'); idx.append(f"{n:03d} {kind}: " + ', '.join(dict.fromkeys(v['st'] for v in q)))
        (O / a / 'index.txt').write_text('\n'.join(idx) + '\n'); print(a, n, 'sheets', len(P), 'photo views', len(G), 'game views', flush=True)


def spot(v, u, w):
    """picture point -> ground point"""
    T = ground(); F, r, up, t = basis(v); d = F + (u - .5) * 3 * t * r + (.5 - w) * 2 * t * up; c = np.array(v['c']); s = 0.
    while s < 400:
        s += .25; p = c + d * s
        if p[1] < T.at(p[0], p[2]): return p[0], p[2], s
    return None


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[0] == 'plan': plan()
    elif a[0] == 'photos': photos(*a[1:2])
    elif a[0] == 'sheets': sheets(*a[1:2])
    elif a[0] == 'zoom':
        v = VIEWS()[int(a[1].strip('v'))]; B, SEG = buildings(); s = seen(v, B, SEG, cKDTree((SEG[:, :2] + SEG[:, 2:4]) / 2)); g = Image.open(O / 'shot' / f"{v['n']}.jpg").convert('RGB').resize((1800, 1200), Image.LANCZOS); p = photo(v, True) if 'id' in v else None; f = O / 'zoom'; f.mkdir(exist_ok=True); f = f / f"v{v['n']}{'_' + '_'.join(a[2:]) if a[2:] else ''}.jpg"
        L = [letters(i, s, 2) for i in (p, g) if i]
        if len(a) > 3: u, w = float(a[2]), float(a[3]); z = float(a[4]) if len(a) > 4 else .4; x0 = min(max(0, u - z / 2), 1 - z); y0 = min(max(0, w - z / 2), 1 - z); L = [i.crop((int(x0 * 1800), int(y0 * 1200), int((x0 + z) * 1800), int((y0 + z) * 1200))) for i in L]
        o = Image.new('RGB', (900 * len(L) + 6 * (len(L) - 1), 600)); [o.paste(i.resize((900, 600), Image.LANCZOS), (k * 906, 0)) for k, i in enumerate(L)]; o.save(f, quality=88); print(f)
    elif a[0] == 'at':
        v = VIEWS()[int(a[1].strip('v'))]; r = spot(v, float(a[2]), float(a[3])); B, _ = buildings()
        if not r: print('sky')
        else:
            q = Point(r[0], r[1]); from shapely import Polygon as Pg; b = min(B, key=lambda b: math.dist(b['o'][:2], r[:2]) if math.dist(b['o'][:2], r[:2]) > 90 else Pg(np.array(b['o']).reshape(-1, 2)).distance(q)); print(f'x {r[0]:.1f} z {r[1]:.1f}, {r[2]:.0f} m away, nearest building {Pg(np.array(b["o"]).reshape(-1, 2)).distance(q):.1f} m: {about(b)}')
    elif a[0] == 'info':
        x, z = float(a[1]), float(a[2]); R = float(a[3]) if len(a) > 3 else 40; q = Point(x, z); B, _ = buildings(); from shapely import Polygon as Pg; from build import polys_of
        for b in B:
            if math.dist(b['o'][:2], (x, z)) < R + 90 and (d := Pg(np.array(b['o']).reshape(-1, 2)).distance(q)) < R: print(f'building {d:.0f} m', about(b), 'corners', [round(c, 1) for c in b['o'][:12]])
        for e in json.loads((ROOT / 'raw/osm.json').read_text())['elements']:
            t = e.get('tags') or {}
            if not t or 'building' in t: continue
            if e['type'] == 'node': p = Point(proj(e['lat'], e['lon']))
            elif e['type'] == 'way' and len(e.get('geometry', [])) > 1: p = LineString(way_coords(e))
            else: continue
            if p.distance(q) < R: print(e['type'], e['id'], f'{p.distance(q):.0f} m', {k: w for k, w in t.items() if not k.startswith(('source', 'addr:', 'name:', 'wiki', 'contact', 'opening', 'phone', 'website'))}, *([f'at {p.x:.1f},{p.y:.1f}'] if e['type'] == 'node' else []))
