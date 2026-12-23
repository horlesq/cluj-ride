# How high the 3D street points reach on each wall: raw/mly/wallpts.json {building id: [metres above the ground at the front, number of points, share of the wall's length with points]}
# Usage: .venv/bin/python -W ignore tools/mly_walls.py
import collections, glob, os
from mly_views import *
byk = collections.defaultdict(list)
for i, v in json.loads((D / 'cams.json').read_text()).items(): byk[v['k']].append(i)
XY, HT = [], []
for f in glob.glob(str(D / 'points/*.npz')):
    k = os.path.basename(f)[:-4]; z = np.load(f); p, s, cam = z['p'], z['s'], z['cam']; ids = byk.get(k, [])
    if len(ids) != len(cam): continue
    good = np.array([i in CAM for i in ids]); g = np.array([T.at(*c[:2]) for c in cam]); m = good[s] & (p[:, 1] > 1.5) & (p[:, 1] < 60); XY.append(p[m][:, [0, 2]]); HT.append((g[s] + p[:, 1])[m])
XY, HT = np.vstack(XY).astype(np.float32), np.concatenate(HT).astype(np.float32); print('points', len(XY), flush=True); K = cKDTree(XY); out = collections.defaultdict(list)
for w in W:
    m = (w['a'] + w['e']) / 2; i = np.array(K.query_ball_point(m, w['L'] / 2 + .8), int)
    if len(i) < 25: continue
    q = XY[i] - w['a']; t = (w['e'] - w['a']) / w['L']; u = q @ t; d = q @ w['n']; ok = (np.abs(d) < .8) & (u > -.3) & (u < w['L'] + .3)
    if ok.sum() < 25: continue
    h = HT[i][ok] - w['yt']; bins = np.unique((u[ok] / 1.5).astype(int)); out[w['b']].append((float(np.percentile(h, 97)), int(ok.sum()), len(bins) / max(1, w['L'] / 1.5)))
res = {}
for b, v in out.items(): n = sum(q[1] for q in v); big = [q for q in v if q[1] > .15 * n]; res[str(B[b]['id'])] = [round(max(q[0] for q in big), 2), n, round(max(q[2] for q in big), 2)]
(D / 'wallpts.json').write_text(json.dumps(res)); print('buildings', len(res))
