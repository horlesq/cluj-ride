# St. Michael's in volumes: nave, chancel, tower base and every buttress, cut out of the outline in OpenStreetMap. Heights measured in street photos (ZX Streetview on Panoramax).
# Used by tools/tiles.py; writes build/st_michael.json for tools/blender/st_michael.py, which adds windows, portals, caps, stair turret and dormers.
import json, math, pathlib
from shapely.geometry import Polygon, Point, LineString
from shapely.ops import unary_union, nearest_points
from build import polys_of, LANDMARKS
ID = 12141980; A = (.978, -.208); XZ = lambda u, v: (A[0] * u - A[1] * v, A[1] * u + A[0] * v)      # the church's own axes: u east along the nave, v south
box_ = lambda u0, v0, u1, v1: Polygon([XZ(u0, v0), XZ(u1, v0), XZ(u1, v1), XZ(u0, v1)])
COL = '#c9bda4'
def pieces(p):
    big = lambda g: max(polys_of(g), key=lambda q: q.area); body = big(p.buffer(-2, join_style='mitre').buffer(2, join_style='mitre').intersection(p)); far = 200; N_, E_ = -23.7, 29.4
    tower = big(body.intersection(box_(-far, -far, 17, N_)).intersection(Polygon([(-far, -far), (9.3, -far), (9.3, far), (-far, far)]))); ch = big(body.intersection(box_(E_, -far, far, far))); nave = big(body.difference(tower.buffer(.01)).difference(ch.buffer(.01))); nave = nave.simplify(.9)
    vs = [A[0] * z - A[1] * x for x, z in ch.exterior.coords if abs(A[0] * x + A[1] * z - E_) < 1.2]; ch = big(unary_union([ch, box_(12, min(vs), E_ + .1, max(vs))])).simplify(.5); out = [('nave', nave, 19.5, 1.14, 0), ('chancel', ch, 19.5, 1.86, 0), ('tower', tower.simplify(.6), 13.2, 0, 1)]; butt = []
    body = unary_union([nave, ch, tower])
    for q in polys_of(p.difference(body.buffer(.06)).buffer(-.32, join_style='mitre').buffer(.32, join_style='mitre')):
        if q.area < .9 or q.buffer(-.35).is_empty: continue
        c = q.centroid; r = q.minimum_rotated_rectangle; n = nearest_points(body, c)[0]; d = (c.x - n.x, c.y - n.y); R = list(r.exterior.coords); ax = max((((R[i + 1][0] - R[i][0]) / math.dist(R[i], R[i + 1]), (R[i + 1][1] - R[i][1]) / math.dist(R[i], R[i + 1])) for i in range(4)), key=lambda a: a[0] * d[0] + a[1] * d[1])
        o = [((x - n.x) * ax[0] + (z - n.y) * ax[1], (x - n.x) * -ax[1] + (z - n.y) * ax[0]) for x, z in R]; o0, o1, s0, s1 = min(a for a, _ in o), max(a for a, _ in o), min(b for _, b in o), max(b for _, b in o); W = lambda a, b: (n.x + ax[0] * a - ax[1] * b, n.y + ax[1] * a + ax[0] * b); w, dep = s1 - s0, o1 - max(o0, -.2); m = (s0 + s1) / 2
        if w > 3.1 or q.area > 5.4: out.append(('plinth', q, 1.2, 0, 1)); butt.append(dict(kind='stair', at=W(0, m), n=ax, w=w, d=dep)); continue
        t = tower.distance(c) < 1.6; h = (8.5, 12.4) if t else (10.8, 16.6); rect = lambda a, b: Polygon([W(a, s0), W(b, s0), W(b, s1), W(a, s1)]); out += [('low', rect(-.3, o1), h[0], 0, 1), ('high', rect(-.3, o1 * .52), h[1], 0, 1)]; butt.append(dict(kind='tower' if t else 'butt', at=W(0, m), n=ax, w=w, d=o1, h=h))
    return out, butt
def split(B, ter):
    i = next((i for i, b in enumerate(B) if b[0] == ID), None)
    if i is None: return B
    _, tags, p = B[i]; P, butt = pieces(p); ys = [ter.at(x, z) for x, z in p.exterior.coords]; yt = sum(ys) / len(ys); new = []; lm0 = LANDMARKS.pop(ID); f = lambda q: [[round(x, 3), round(z, 3)] for x, z in list(q.exterior.coords)[:-1]]
    for k, (nm, q, wall, tan, flat) in enumerate(P):
        id_ = ID * 100 + k; LANDMARKS[id_] = dict(wall=wall, kind='church', yt=yt, nw=1, col=COL, **({'flat': True} if flat else {'tan': tan, 'hip': 1}), **({'extra': [*lm0['extra'], ('st_michael', 0., 0., 0., 1., None)]} if not k else {}))
        new.append((id_, {'building': 'church', **({'name': tags['name']} if not k and tags.get('name') else {})}, q))
    (pathlib.Path(__file__).resolve().parent.parent / 'build' / 'st_michael.json').write_text(json.dumps(dict(nave=f(P[0][1]), chancel=f(P[1][1]), tower=f(P[2][1]), butt=butt, A=A))); print('St. Michael:', len(new), 'volumes', len(butt), 'buttresses')
    return B[:i] + new + B[i + 1:]
