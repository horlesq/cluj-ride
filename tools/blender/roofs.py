# Straight-skeleton roofs for all footprints, with the bpypolyskel library (GPL-3.0, used only as a build tool).
#   reads build/foot.json [[pitch, gable, [x, y, ...] (counter-clockwise), [holes]], ...], writes build/roofs.json [{v: [x, y, h, ...], f: [[i, ...], ...], g: [[i, j, k], ...]}, ...] or null
import sys, json, math, io, contextlib; sys.path.insert(0, '/w/raw/dl')
from mathutils import Vector
from polyskel.bpypolyskel import polygonize
from collections import Counter
D = json.load(open('/w/build/foot.json')); out = []; bad = 0
for tan, gable, o, holes in D:
    try:
        ring = [Vector((o[i], o[i + 1], 0)) for i in range(0, len(o), 2)]; V = list(ring); info = []
        for h in holes: info.append((len(V), len(h) // 2)); V += [Vector((h[i], h[i + 1], 0)) for i in range(0, len(h), 2)]
        n0 = len(V)
        with contextlib.redirect_stdout(io.StringIO()): F = polygonize(V, 0, len(ring), info or None, 0, tan, None, None)
        area = sum(ring[i].x * ring[(i + 1) % len(ring)].y - ring[(i + 1) % len(ring)].x * ring[i].y for i in range(len(ring))) / 2 - sum(abs(sum(h[i] * h[(i + 3) % len(h)] - h[(i + 2) % len(h)] * h[i + 1] for i in range(0, len(h), 2))) / 2 for h in holes)
        A = 0
        for f in F: A += abs(sum(V[f[i]].x * V[f[(i + 1) % len(f)]].y - V[f[(i + 1) % len(f)]].x * V[f[i]].y for i in range(len(f)))) / 2
        top = max(v.z for v in V); ext = max(max(o[::2]) - min(o[::2]), max(o[1::2]) - min(o[1::2]))
        if not F or abs(A - area) > .03 * area + .5 or top > ext * tan: raise ValueError('area')
        use = Counter(i for f in F for i in f); G = []
        if gable:
            for f in list(F):
                if len(f) == 3:
                    e = [i for i in f if i < n0]; a = [i for i in f if i >= n0]
                    if len(e) == 2 and len(a) == 1 and use[a[0]] == 3 and (V[e[0]] - V[e[1]]).length < 13: m = (V[e[0]] + V[e[1]]) / 2; V[a[0]].x, V[a[0]].y = m.x, m.y; G.append(f); F.remove(f); use[a[0]] = 0
        out.append(dict(v=[round(c, 2) for v in V for c in v], f=[list(f) for f in F], g=[list(f) for f in G]))
    except Exception as e: out.append(None); bad += 1
json.dump(out, open('/w/build/roofs.json', 'w'), separators=(',', ':')); print('roofs', len(out), 'failed', bad)
