# Corrects the camera positions of the panoramas: the line where walls meet the ground, seen in the labelled photos, works like a
# laser scan and is matched to the building outlines of the map. All photos of one walk are solved together, so errors stay smooth.
# Writes raw/pano/poses.json {id: [x, z, heading, camera height, residual m, number of wall points]}
import sys, json
from pano import *
from build import Terrain
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
C = city(); tm = C['terrain']; T = Terrain(np.frombuffer(gzip.open(ROOT / 'public/data/terrain.bin').read(), '<i2').reshape(tm['nz'], tm['nx']) / 100. + tm['min'], tm)
seg = []
for bi, b in enumerate(C['buildings']):
    for r in [b['o'], *b['h']]:
        o = np.array(r).reshape(-1, 2)
        for a, e in zip(o, np.roll(o, -1, 0)):
            L = math.dist(a, e)
            if L > .8: seg.append([*a, *e, (e[1] - a[1]) / L, -(e[0] - a[0]) / L, L, bi])
G = np.array(seg); CELL = 25; grid = {}
for i, s in enumerate(G):
    for x in range(int(min(s[0], s[2]) // CELL), int(max(s[0], s[2]) // CELL) + 1):
        for z in range(int(min(s[1], s[3]) // CELL), int(max(s[1], s[3]) // CELL) + 1): grid.setdefault((x, z), []).append(i)
def near(x, z, r=45):
    s = set(); [s.update(grid.get((i, j), ())) for i in range(int((x - r) // CELL), int((x + r) // CELL) + 1) for j in range(int((z - r) // CELL), int((z + r) // CELL) + 1)]; return np.array(sorted(s), int)
GROUND = np.isin(np.arange(256), [0, 1, 9]); 
def scan(L):
    """columns (relative azimuth, elevation) where a wall stands directly on the ground"""
    H, W = L.shape; out = []
    for u in range(0, W, 2):
        c = L[:, u]; v = int(H * .5) + 118      # start 41 degrees down
        while v > H // 2 and c[v] == 255: v -= 1
        if not GROUND[c[v]]: continue
        while v > H // 2 + 3 and GROUND[c[v]]: v -= 1
        if v <= H // 2 + 3 or c[v] != 2 or (c[v - 6:v + 1] == 2).mean() < .9: continue
        out.append(((u + .5) / W * 360 - 180, 90 - (v + 1.) / H * 180))
    a = np.array(out).reshape(-1, 2)
    if len(a) > 5:   # drop lonely jumps
        m = np.abs(a[:, 1] - np.array([np.median(a[max(0, i - 3):i + 4, 1]) for i in range(len(a))])) < 2.5; a = a[m]
    return a
def solve(P, camh=2.2, it=14, verbose=True):
    S = [scan(np.asarray(Image.open(RAW / 'seg' / (p['id'] + '.png')))) for p in P]; n = len(P); o = np.zeros((n, 3)); N = [near(p['x'], p['z']) for p in P]; ch = camh; stat = np.zeros((n, 2))
    for k in range(it):
        gate = [9, 8, 7, 6, 5, 4, 3.2, 2.6, 2.2, 1.9, 1.6, 1.5, 1.4, 1.3][k]; I, J, V, B = [], [], [], []; row = 0; ratios = []
        for i, p in enumerate(P):
            if len(S[i]) < 8 or not len(N[i]): stat[i] = 0; continue
            x, z, h = p['x'] + o[i, 0], p['z'] + o[i, 1], math.radians(p['az'] + o[i, 2]); az = np.radians(S[i][:, 0]) + h; el = np.radians(-S[i][:, 1]); y0 = T.at(x, z); d = ch / np.tan(el)
            for _ in range(2): q = np.stack([x + np.sin(az) * d, z - np.cos(az) * d], -1); d = np.clip((ch + y0 - np.array([T.at(*w) for w in q])) / np.tan(el), 1, 60)
            ok = d < 32; q, a, d = q[ok], az[ok], d[ok]
            if len(q) < 6: stat[i] = 0; continue
            g = G[N[i]]; f = (x - g[:, 0]) * g[:, 4] + (z - g[:, 1]) * g[:, 5] > .3; g = g[f]      # walls facing the camera
            ab = g[:, 2:4] - g[:, :2]; w = q[:, None] - g[None, :, :2]; t = np.clip((w * ab).sum(-1) / g[:, 6] ** 2, 0, 1); dist = np.linalg.norm(w - t[..., None] * ab, axis=-1); j = dist.argmin(1); dm = dist[np.arange(len(q)), j]; nn = g[j, 4:6]; r = ((q - g[j, :2]) * nn).sum(-1); inc = np.abs((nn * np.stack([np.sin(a), -np.cos(a)], -1)).sum(-1)); m = (dm < gate) & (inc > .25)
            stat[i] = [np.median(np.abs(r[m])) if m.sum() > 5 else 9, m.sum()]
            if m.sum() < 6: continue
            sg = .12 + d[m] ** 2 * .0045 / ch; rr = r[m]; ww = 1 / sg / (1 + (rr / (.35 + sg)) ** 2) ** .5; ww /= max(1, m.sum() / 60) ** .5; dh = np.stack([np.cos(a[m]) * d[m], np.sin(a[m]) * d[m]], -1); jh = (dh * nn[m]).sum(-1) * math.pi / 180
            for col, v in ((0, nn[m, 0]), (1, nn[m, 1]), (2, jh)): I += list(range(row, row + m.sum())); J += [3 * i + col] * m.sum(); V += list(v * ww)
            B += list(-rr * ww); row += m.sum(); ratios += list(-rr * np.sign((nn[m] * np.stack([np.sin(a[m]), -np.cos(a[m])], -1)).sum(-1)) / d[m])
        for i in range(n):   # GPS and compass are roughly right; neighbours move alike
            for c, s in ((0, 3.5), (1, 3.5), (2, 3.)): I.append(row); J.append(3 * i + c); V.append(1 / s); B.append(-o[i, c] / s); row += 1
            if i + 1 < n:
                gap = math.dist((P[i]['x'], P[i]['z']), (P[i + 1]['x'], P[i + 1]['z'])); 
                for c, s in ((0, .09), (1, .09), (2, .5)): s *= max(1, gap) ** .8; I += [row, row]; J += [3 * i + c, 3 * i + 3 + c]; V += [1 / s, -1 / s]; B.append((o[i + 1, c] - o[i, c]) / s); row += 1
        A = coo_matrix((V, (I, J)), (row, 3 * n)).tocsr(); dx = spsolve((A.T @ A).tocsc(), A.T @ np.array(B)); o += dx.reshape(n, 3)
        if k > 3 and ratios: ch *= 1 + np.clip(np.median(ratios), -.05, .05) * .7
        if verbose: print(k, 'median residual %.2f m' % np.median(stat[stat[:, 1] > 5, 0]), 'shift', np.round(np.median(np.abs(o), 0), 2), 'camera height %.2f' % ch, 'usable', int((stat[:, 1] > 5).sum()), '/', n)
    return o, ch, stat
if __name__ == '__main__':
    S = {}; out = {}
    for p in sorted(index(), key=lambda p: p['t']):
        if (RAW / 'seg' / (p['id'] + '.png')).exists() and (RAW / 'sd' / (p['id'] + '.jpg')).exists(): S.setdefault(p['col'], []).append(p)
    for c, P in S.items():
        if len(P) < 8: continue
        print(c[:8], len(P)); o, ch, st = solve(P, verbose=len(P) > 60)
        for p, q, s in zip(P, o, st): out[p['id']] = [round(p['x'] + q[0], 2), round(p['z'] + q[1], 2), round(p['az'] + q[2], 2), round(ch, 2), round(s[0], 2), int(s[1])]
    (RAW / 'poses.json').write_text(json.dumps(out)); print(len(out), 'poses')
