# Real facades from the street panoramas (ZX Streetview on Panoramax, CC BY-SA 4.0).
#   facades_real.py plan      which walls can be seen well, which full-size photos are needed -> build/ids_hd.json, raw/pano/plan.json
#   facades_real.py extract   straightened, people-free wall pictures and measured eave heights -> raw/pano/walls/*.jpg, raw/pano/walls.json
import sys, json, math
from pano import *
from build import Terrain
import cv2
from scipy import ndimage
PPM = 40                     # picture resolution, pixels per metre
C = city(); tm = C['terrain']; T = Terrain(np.frombuffer(gzip.open(ROOT / 'public/data/terrain.bin').read(), '<i2').reshape(tm['nz'], tm['nx']) / 100. + tm['min'], tm); POSE = json.loads((RAW / 'poses.json').read_text()); PI = {p['id']: p for p in index()}
KEEP = np.zeros(256, bool); KEEP[[2, 3, 7, 6]] = True          # building, wall, signs, lights on the wall
W = []
for bi, b in enumerate(C['buildings']):
    for ri, r in enumerate([b['o'], *b['h']]):
        o = np.array(r).reshape(-1, 2)
        for i, (a, e) in enumerate(zip(o, np.roll(o, -1, 0))):
            L = math.dist(a, e)
            if L > 1.2 and not (not b.get('hide') and b['e'][ri][i] == '2'): W.append(dict(b=bi, r=ri, i=i, a=a, e=e, L=L, n=np.array([(e[1] - a[1]) / L, -(e[0] - a[0]) / L]), wh=b['wh'], yt=b['yt']))
SEG = np.array([[*a, *e, bi] for bi, b in enumerate(C['buildings']) for r in [b['o'], *b['h']] for o in [np.array(r).reshape(-1, 2)] for a, e in zip(o, np.roll(o, -1, 0))])
def blocked(c, P, bi):
    """is the straight line from camera c to each point P cut by another wall?"""
    s = SEG[(np.abs(SEG[:, 0] - c[0]) < 110) & (np.abs(SEG[:, 1] - c[1]) < 110)]; d1 = P - c; q = s[:, None, :2] - c; d2 = (s[:, 2:4] - s[:, :2])[:, None]; den = d1[None, :, 0] * d2[..., 1] - d1[None, :, 1] * d2[..., 0]; den = np.where(np.abs(den) < 1e-9, 1e-9, den); t = (q[..., 0] * d2[..., 1] - q[..., 1] * d2[..., 0]) / den; u = (q[..., 0] * d1[None, :, 1] - q[..., 1] * d1[None, :, 0]) / den; return ((t > .02) & (t < .975) & (u > 0) & (u < 1)).any(0)
def views(w):
    out = []; mid = (w['a'] + w['e']) / 2
    for i, p in POSE.items():
        if p[4] > 1.2 or p[5] < 8: continue
        c = np.array(p[:2])
        if abs(c[0] - mid[0]) > 100 or abs(c[1] - mid[1]) > 100: continue
        d = float((c - w['a']) @ w['n']); 
        if not 2.2 < d < 92: continue
        n_ = max(5, min(60, int(w['L'] / 1.6))); t = np.linspace(.5 / n_, 1 - .5 / n_, n_)[:, None]; P = w['a'] + (w['e'] - w['a']) * t; v = P - c; D = np.hypot(*v.T); cos = d / D; ok = (cos > .42) & (D < 100) & ~blocked(c, P, w['b'])
        if ok.sum() < 1: continue
        # a good distance shows the whole height without being too steep: about 0.6 to 1.6 times the wall height
        q = cos ** 2.5 * np.exp(-(np.log(D / (w['wh'] * .95)) / np.where(D > w['wh'], 1.25, 1.0)) ** 2) * ok; out.append((float(q.sum()), i, d, q))
    out.sort(key=lambda x: -x[0]); return out
def plan():
    use, jobs = {}, []
    for k, w in enumerate(W):
        V = views(w)
        if not V: continue
        cover = np.zeros(len(V[0][3])); pick = []; cap = 4 + int(w['L'] / 3)
        R_ = list(V)
        while R_ and len(pick) < cap:
            R_.sort(key=lambda v: -np.maximum(v[3] - cover, 0).sum()); q, i, d, qs = R_.pop(0)
            gain = np.maximum(qs - cover, 0).sum()
            if len(pick) < 3 or gain > .2: pick.append(i); cover = np.maximum(cover, qs)
            elif len(pick) >= 3: break
        if (cover > .06).mean() > .55: jobs.append(dict(w=k, v=pick, q=round(float(cover.mean()), 3))); [use.setdefault(i, 0) for i in pick]; 
        for i in pick if jobs and jobs[-1]['w'] == k else []: use[i] += 1
    use = {k: v for k, v in use.items() if v}; L = sum(W[j['w']]['L'] for j in jobs); print('walls seen', len(jobs), 'of buildings', len({W[j['w']]['b'] for j in jobs}), 'length', round(L), 'm, photos', len(use)); (RAW / 'plan.json').write_text(json.dumps(jobs)); (ROOT / 'build' / 'ids_hd.json').write_text(json.dumps(sorted(use, key=lambda i: PI[i]['t'])))
def rays(w, p, X, Y):
    q = w['a'] + (w['e'] - w['a']) * (1 - X[..., None] / w['L']); y = Y + w['yt'] - (T.at(p[0], p[1]) + p[3]); dx, dz = q[..., 0] - p[0], q[..., 1] - p[1]; D = np.hypot(dx, dz); b = np.degrees(np.arctan2(dx, -dz)); return ((b - p[2] + 540) % 360) / 360, (90 - np.degrees(np.arctan2(y, D))) / 180, D
def extract():
    jobs = json.loads((RAW / 'plan.json').read_text()); (RAW / 'walls').mkdir(exist_ok=True); byp = {}; meta = {}
    for j in jobs:
        for i in j['v']: byp.setdefault(i, []).append(j['w'])
    store = {}; top = lambda w: max(w['wh'] * 1.35 + 2, 13); left = {j['w']: len(j['v']) for j in jobs}; pick = {j['w']: j['v'] for j in jobs}; done = 0
    for i in sorted(byp, key=lambda i: PI[i]['t']):
        f = RAW / 'hd' / (i + '.jpg')
        im = cv2.imread(str(f)) if f.exists() else None; lab = np.asarray(Image.open(RAW / 'seg' / (i + '.png'))); p = POSE[i]
        for k in byp[i]:
            w = W[k]; left[k] -= 1
            if im is not None:
                H = top(w); nx, ny = int(w['L'] * PPM), int((H + .6) * PPM); X, Y = np.meshgrid((np.arange(nx) + .5) / PPM, H - (np.arange(ny) + .5) / PPM); u, v, D = rays(w, p, X, Y)
                pic = cv2.remap(cv2.copyMakeBorder(im, 0, 0, 8, 8, cv2.BORDER_WRAP), (u * im.shape[1] + 7.5).astype(np.float32), (v * im.shape[0] - .5).astype(np.float32), cv2.INTER_AREA if D.min() > 12 else cv2.INTER_LINEAR); lb = lab[np.clip((v * lab.shape[0]).astype(int), 0, lab.shape[0] - 1), (u * lab.shape[1]).astype(int) % lab.shape[1]]
                x1 = (np.arange(nx) + .5) / PPM; P = w['a'] + (w['e'] - w['a']) * (1 - x1[:, None] / w['L']); bl = blocked(np.array(p[:2]), P[::8], w['b']).repeat(8)[:nx]; bl = np.pad(bl, (0, nx - len(bl)), 'edge'); d = float((np.array(p[:2]) - w['a']) @ w['n']); cos = d / D; el = np.degrees(np.arctan2(Y + w['yt'] - T.at(p[0], p[1]) - p[3], D)); q = np.clip(cos, 0, 1) ** 3.5 * np.clip(1.25 - D / 40, .06, 1) * np.clip((66 - el) / 14, 0, 1); q[:, bl] = 0; store.setdefault(k, []).append((i, pic, lb, q.astype(np.float32), D[0].astype(np.float32), d))
            if left[k] == 0:
                if k in store: r = fuse(k, w, store.pop(k), top(w)); done += 1; meta[k] = r if r else None
        if done % 60 < 3: print(done, '/', len(jobs), flush=True)
    meta = {k: v for k, v in meta.items() if v}; (RAW / 'walls.json').write_text(json.dumps(meta)); print('walls', len(meta), 'buildings', len({m['b'] for m in meta.values()}))
def fuse(k, w, V, H):
    ny, nx = V[0][2].shape; V.sort(key=lambda v: -(v[3] * KEEP[v[2]]).sum()); ref = None; lay = []
    # eave height: highest row still "building" with sky right above, in views steep enough to hide the roof behind the eave
    hs = []
    for i, pic, lb, q, D, d in V:
        sky = lb == 10; b = lb == 2
        for x in range(0, nx, 6):
            if q[:, x].max() <= 0: continue
            c = np.flatnonzero(b[:, x]); 
            if len(c) < PPM * 2: continue
            y = c[0]
            if y > 8 and sky[max(0, y - 10):y - 1, x].mean() > .8 and b[y:y + 2 * PPM, x].mean() > .75: h = H - y / PPM; steep = (h - 2) / D[x]; hs.append((h, max(0, min(1, (steep - .45) / .4)) + .02))
    eave = None
    if len(hs) > 6: a = np.array(sorted(hs)); cw = np.cumsum(a[:, 1]) / a[:, 1].sum(); eave = float(a[np.searchsorted(cw, .5), 0]); spread = float(a[np.searchsorted(cw, .84), 0] - a[np.searchsorted(cw, .16), 0]); strong = float(a[:, 1].sum())
    for n, (i, pic, lb, q, D, d) in enumerate(V):
        m = KEEP[lb]; bad = ndimage.binary_dilation(~m & (lb != 10), iterations=3); g = np.where(bad | ~m, 0, q); 
        if ref is None: ref = (cv2.cvtColor(pic, cv2.COLOR_BGR2GRAY).astype(np.float32), g > 0)
        else:   # small shift against the best view
            a, b2 = ref[0], cv2.cvtColor(pic, cv2.COLOR_BGR2GRAY).astype(np.float32); ov = ref[1] & (g > 0)
            if ov.sum() > PPM * PPM * 4:
                hp = lambda z: z - cv2.GaussianBlur(z, (0, 0), 9); A, B2 = hp(a) * ov, hp(b2) * ov; win = np.outer(np.hanning(ny), np.hanning(nx)).astype(np.float32) ** .3; (sx, sy), resp = cv2.phaseCorrelate(A * win, B2 * win)
                if abs(sx) < 1.1 * PPM and abs(sy) < .8 * PPM and resp > .04: M = np.float32([[1, 0, -sx], [0, 1, -sy]]); pic = cv2.warpAffine(pic, M, (nx, ny), borderMode=cv2.BORDER_REPLICATE); g = cv2.warpAffine(g, M, (nx, ny)); 
                else: g = g * .35
        lay.append((pic.astype(np.float32), g))
    # even out exposure against the best view, then per spot take the best view with soft borders
    base = lay[0]; res = np.zeros((ny, nx, 3), np.float32); sw = np.zeros((ny, nx), np.float32); G = []
    for pic, g in lay:
        ov = (g > 0) & (base[1] > 0); k2 = np.clip(np.median(base[0][ov], 0) / np.maximum(np.median(pic[ov], 0), 1), .6, 1.7) if ov.sum() > 2000 else np.ones(3); G.append((pic * k2, cv2.GaussianBlur(g, (0, 0), PPM * .5) * (g > 0)))
    st = np.stack([g for _, g in G]); best = st.max(0)
    for (pic, _), g in zip(G, st): ww = np.where(g > 0, np.exp(-(best - g) / .03), 0); ww = cv2.GaussianBlur(ww.astype(np.float32), (0, 0), 2.2) * (g > 0); res += pic * ww[..., None]; sw += ww
    top = min(H, eave if eave else w['wh']); y0 = max(0, int((H - top) * PPM)); y1 = int(H * PPM); hole = (sw < 1e-4)[y0:y1]; cov = 1 - float(hole.mean())
    if cov < .5 or y1 - y0 < 2 * PPM: return dict(b=w['b'], r=w['r'], i=w['i'], eave=eave, n=len(V), cov=round(cov, 2), strong=round(strong, 1) if eave else 0, spread=round(spread, 2) if eave else 9) if eave else None
    pic = (res / np.maximum(sw, 1e-4)[..., None])[y0:y1]; pic = np.clip(pic, 0, 255).astype(np.uint8); m = hole.astype(np.uint8)
    if m.any():
        s = 4; small = cv2.resize(pic, (max(1, nx // s), max(1, (y1 - y0) // s)), interpolation=cv2.INTER_AREA); ms = (cv2.resize(m * 255, (small.shape[1], small.shape[0]), interpolation=cv2.INTER_AREA) > 20).astype(np.uint8); fill = cv2.resize(cv2.inpaint(small, ms, 5, cv2.INPAINT_TELEA), (nx, y1 - y0), interpolation=cv2.INTER_CUBIC); a = cv2.GaussianBlur(ndimage.binary_dilation(m, iterations=2).astype(np.float32), (0, 0), 2)[..., None]; pic = (pic * (1 - a) + fill * a).astype(np.uint8)
    g1 = cv2.cvtColor(pic, cv2.COLOR_BGR2GRAY).astype(np.float32); gx, gy = cv2.Sobel(cv2.GaussianBlur(g1, (0, 0), 1.6), cv2.CV_32F, 1, 0), cv2.Sobel(cv2.GaussianBlur(g1, (0, 0), 1.6), cv2.CV_32F, 0, 1); mg = np.hypot(gx, gy); an = np.degrees(np.arctan2(np.minimum(abs(gx), abs(gy)), np.maximum(abs(gx), abs(gy)))); mg[mg < np.percentile(mg, 80)] = 0; blk = max(1, round(nx / PPM / 3)); al = [float((mg[:, c] * (an[:, c] < 5)).sum() / max(1, mg[:, c].sum())) for c in np.array_split(np.arange(nx), blk)]
    cv2.imwrite(str(RAW / 'walls' / f'{k}.jpg'), pic, [cv2.IMWRITE_JPEG_QUALITY, 93]); wall = pic[int(.25 * len(pic)):int(.75 * len(pic))].reshape(-1, 3)[:, ::-1]; return dict(b=w['b'], r=w['r'], i=w['i'], eave=eave, n=len(V), cov=round(cov, 2), h=round(top, 2), L=round(w['L'], 2), strong=round(strong, 1) if eave else 0, spread=round(spread, 2) if eave else 9, col=[int(c) for c in np.percentile(wall, 62, 0)], sharp=round(float(cv2.Laplacian(cv2.cvtColor(pic, cv2.COLOR_BGR2GRAY), cv2.CV_32F).std()), 1), v=[v[0] for v in V], al=[round(a, 2) for a in al], q=round(float(np.median(best)), 3))
if __name__ == '__main__': dict(plan=plan, extract=extract)[sys.argv[1]]()
