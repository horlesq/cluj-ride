# Checks trees against the labelled street photos: a tree that should fill the view but shows no leaves or branches in at least two photos is gone.
from pano import *
from build import Terrain
C = city(); tm = C['terrain']; T = Terrain(np.frombuffer(gzip.open(ROOT / 'public/data/terrain.bin').read(), '<i2').reshape(tm['nz'], tm['nx']) / 100. + tm['min'], tm); Q = json.loads((RAW / 'poses.json').read_text()); tr = json.loads((ROOT / 'raw' / 'trees.json').read_text())
SEG = np.array([[*a, *e] for b in C['buildings'] for r in [b['o'], *b['h']] for o in [np.array(r).reshape(-1, 2)] for a, e in zip(o, np.roll(o, -1, 0))])
def clear(c, p):
    s = SEG[(np.abs(SEG[:, 0] - c[0]) < 60) & (np.abs(SEG[:, 1] - c[1]) < 60)]
    if not len(s): return True
    d = p - c; q = s[:, :2] - c; e = s[:, 2:] - s[:, :2]; den = d[0] * e[:, 1] - d[1] * e[:, 0]; den = np.where(abs(den) < 1e-9, 1e-9, den); t = (q[:, 0] * e[:, 1] - q[:, 1] * e[:, 0]) / den; u = (q[:, 0] * d[1] - q[:, 1] * d[0]) / den; return not ((t > .02) & (t < .97) & (u > 0) & (u < 1)).any()
A = np.array([[t[0], t[1]] for t in tr]); see = {}
for i, q in Q.items():
    if q[4] > 1.5: continue
    d = np.hypot(A[:, 0] - q[0], A[:, 1] - q[1]); L = None
    for k in np.flatnonzero((d > 3.5) & (d < 28)):
        x, z, h, r = tr[k][:4]; h = h or 5; r = max(r or 1.5, 1.2)
        if not clear(np.array(q[:2]), A[k]): continue
        if L is None: L = np.asarray(Image.open(RAW / 'seg' / (i + '.png')))
        y = T.at(x, z) - T.at(q[0], q[1]) - q[3]; b = math.degrees(math.atan2(x - q[0], -(z - q[1]))); u = ((b - q[2] + 540) % 360) / 360 * 1024; w = max(2, math.degrees(math.atan2(r * .7, d[k])) / 360 * 1024); v0, v1 = ((90 - math.degrees(math.atan2(y + f * h, d[k]))) / 180 * 512 for f in (.9, .4)); us = np.arange(int(u - w), int(u + w) + 1) % 1024; see.setdefault(int(k), []).append(float((L[max(0, int(v0)):int(v1) + 1][:, us] == 8).mean()))
gone = {k for k, v in see.items() if len(v) >= 2 and np.max(v) < .22}; print('trees checked', len(see), 'not there any more', len(gone), 'of them mapped in OSM', sum(tr[k][5] for k in gone)); (ROOT / 'raw' / 'trees_gone.json').write_text(json.dumps(sorted(gone)))
