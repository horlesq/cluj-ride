# Stands of the two stadiums as cross-sections seen from the middle of the pitch, for tools/blender/stadium.py. Outlines: OpenStreetMap.
import json, math, pathlib
from shapely.geometry import LineString, Point
ARENA = {280436731: 'main', 280436732: 'main', 280436729: 'end', 280436730: 'end'}; CFR = {42618077: 'cfr', 283750008: 'cfr'}; ROOFS = (283750101, 283750787)      # the roofs are part of the model
OTHER = {276231355: 5.0, 731601353: 5.0, 731601354: 5.0, 731601355: 5.0, 731601356: 5.0, 1153199912: 12.0}      # small buildings between the stands
MID = {'arena': (-1299.0, 146.0), 'cfr': (-912.5, -1089.0)}
def register(L):
    for nm, ids in (('arena', ARENA), ('cfr_stadium', CFR)):
        for k, i in enumerate(ids): L[i] = dict(hide=1, wall=16, kind='public', extra=[(nm, *MID['arena' if nm == 'arena' else 'cfr'], 0., 1., .02)] if not k else [])
    for i, w in OTHER.items(): L[i] = dict(wall=w, kind='industrial', flat=True)
    for i in ROOFS: L[i] = dict(hide=2, wall=16, kind='public')
def export(B):
    by = {b[0]: b[2] for b in B}; out = {}
    for nm, ids in (('arena', ARENA), ('cfr', CFR)):
        cx, cz = MID[nm]; out[nm] = []
        for i, kind in ids.items():
            if i not in by: continue
            p = by[i]; S = []
            for k in range(720): # rays from the middle: where they enter and leave the stand
                a = math.radians(k / 2); g = LineString([(cx, cz), (cx + math.sin(a) * 200, cz + math.cos(a) * 200)]).intersection(p); q = [c for h in getattr(g, 'geoms', [g]) if h.geom_type == 'LineString' for c in h.coords]
                if not q: S.append(None); continue
                d = [math.hypot(x - cx, z - cz) for x, z in q]; S.append((min(d), max(d)) if max(d) - min(d) > 6 else None)
            z0 = next((k for k in range(720) if S[k] is None), 0); run = []; runs = []
            for k in range(z0, z0 + 721):
                v = S[k % 720]
                if v: run.append((k, *v))
                elif run: runs.append(run); run = []
            r = max(runs, key=len); step = max(1, round(len(r) / {'main': 54, 'end': 18, 'cfr': 70}[kind])); r = r[::step]; out[nm].append(dict(kind=kind, s=[[round(math.radians(k / 2), 4), round(a, 2), round(b, 2)] for k, a, b in r]))
    (pathlib.Path(__file__).resolve().parent.parent / 'build' / 'stadium.json').write_text(json.dumps(out)); print('stadiums', {k: [(q['kind'], len(q['s'])) for q in v] for k, v in out.items()})
