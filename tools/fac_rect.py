# Straight-on pictures of every wall the Mapillary photos show well -> raw/mly/rect/<wall>_<photo>.jpg (32 pixels per metre, ground line 1 m above the lower edge) and raw/mly/rect.json.
# First step of measuring window layouts: fac_rect.py -> fac_seg.py (GPU) -> fac_layout.py.   Usage: .venv/bin/python -W ignore tools/fac_rect.py [first N walls]
import sys, cv2
from concurrent.futures import ProcessPoolExecutor
import mly_views as V
from mly_views import *
from build import bare_ground
PPM, UNDER, OVER = 32, 1.0, 3.0; PLAN = json.loads((D / 'plan.json').read_text()); OUT = D / 'rect'; OUT.mkdir(exist_ok=True)
ids = list(CAM); XY = np.array([CAM[i]['c'] for i in ids]); L_ = bare_ground(XY[:, 0], XY[:, 1]) - bare_ground(XY[:, 0], XY[:, 1], True)      # the game's relief is stretched; photos show the real one
for i, l in zip(ids, L_): CAM[i]['Y'] -= l
M = np.array([(w['a'] + w['e']) / 2 for w in W]); LW = bare_ground(M[:, 0], M[:, 1]) - bare_ground(M[:, 0], M[:, 1], True)


def photo(a):
    i, walls = a; c = CAM[i]; im = cv2.imread(str(D / 'img' / f'{i}.jpg')); out = []
    if im is None: return out
    lab = cv2.imread(str(D / 'seg' / f'{i}.png'), 0); h, w_ = im.shape[:2]; sph = c['cam']['projection_type'] in ('spherical', 'equirectangular')
    for k in walls:
        w = W[k]; yt = w['yt'] - LW[k]; nx, ny = int(w['L'] * PPM), int((w['wh'] + UNDER + OVER) * PPM); X = (np.arange(nx) + .5) / PPM; Y = w['wh'] + OVER - (np.arange(ny) + .5) / PPM      # seen from outside: left = end e
        P = w['e'] + (w['a'] - w['e']) * (X[:, None] / w['L']); Q = P[::16]; vis = np.repeat(~blocked(c['c'], Q), 16)[:nx]; v = P - c['c']; Dd = np.hypot(*v.T); cos = ((c['c'] - w['a']) @ w['n']) / Dd; ok = vis & (cos > .22) & (Dd < 62)
        dens = max(w_, h) / Dd * (1 / (2 * math.pi) if sph else c['cam'].get('focal', c['cam'].get('focal_x', .85))) * cos
        ok &= dens > 8.5
        if ok.mean() < .14 or ok.sum() < 4 * PPM: continue
        u, vv, z = project(c, np.broadcast_to(P[:, 0], (ny, nx)), yt + Y[:, None], np.broadcast_to(P[:, 1], (ny, nx))); inside = (z > 0) & (u > .003) & (u < .997) & (vv > .003) & (vv < .997) & ok
        if inside.mean() < .1: continue
        pic = cv2.remap(im, (u * w_ - .5).astype(np.float32), (vv * h - .5).astype(np.float32), cv2.INTER_AREA if dens[ok].mean() > 48 else cv2.INTER_LINEAR); lb = cv2.remap(lab, (u * lab.shape[1] - .5).astype(np.float32), (vv * lab.shape[0] - .5).astype(np.float32), cv2.INTER_NEAREST) if lab is not None else np.full((ny, nx), 2, np.uint8)
        lb = np.where(inside, lb, 254).astype(np.uint8); pic[~inside] = 0; body = lb[int(OVER * PPM):int((OVER + w['wh'] - 1.5) * PPM)]; good = np.isin(body, (2, 3)).mean(); part = good / max(.02, (body != 254).mean())
        if good < .1 or part < .42: continue
        n = f'{k}_{i}'; cv2.imwrite(str(OUT / f'{n}.jpg'), pic, [cv2.IMWRITE_JPEG_QUALITY, 88]); cv2.imwrite(str(OUT / f'{n}.png'), lb); out.append(dict(k=k, i=i, good=round(float(good), 2), dens=round(float(dens[ok].mean()), 1), cos=round(float(cos[ok].mean()), 2), D=round(float(Dd[ok].mean()), 1)))
    return out


if __name__ == '__main__':
    bad = sum(abs(W[int(k)]['L'] - p['L']) > .1 for k, p in PLAN.items()); print('walls', len(PLAN), 'that moved since the plan', bad, flush=True); by = {}
    for n, (k, p) in enumerate(PLAN.items()):
        if len(sys.argv) > 1 and n >= int(sys.argv[1]): break
        if W[int(k)]['wh'] < 5 or W[int(k)]['L'] < 5 or abs(W[int(k)]['L'] - p['L']) > .1: continue
        for i in p['v']:
            if i in CAM: by.setdefault(i, []).append(int(k))
    R = []
    with ProcessPoolExecutor(5) as ex:
        for n, r in enumerate(ex.map(photo, by.items(), chunksize=8)):
            R += r
            if n % 500 == 499: print(n + 1, '/', len(by), 'pictures', len(R), flush=True)
    (D / 'rect.json').write_text(json.dumps(R)); print('wall pictures', len(R), 'walls', len({r['k'] for r in R}), 'buildings', len({W[r['k']]['b'] for r in R}))
