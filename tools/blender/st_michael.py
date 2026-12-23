# St. Michael's: windows, portals, buttress caps, stair turret, dormers, chancel turret, crosses. The walls and roofs are ordinary building volumes (tools/church.py).
# Coordinates are those of the map: x east, y = -z north, z up from the church's ground level. Exports build/models/church.glb
import sys, json; sys.path.insert(0, '/w/tools/blender')
src = open('/w/tools/blender/props.py').read(); exec(src.split('# ------------------------------------------------ street furniture')[0]); exec('def lancet' + src.split('def lancet', 1)[1].split('def hedge_ring')[0])
arch_ = arch; arch = lambda *a, n=8, **k: arch_(*a, n=n, **k)      # fewer points on the arches
J = json.load(open('/w/build/st_michael.json')); WALL = mat('cwall', '#c9bda4', .93); TRIM = mat('ctrim', '#b9ac92', .93); TILE = mat('ctile', '#8a4230', .85); GLASS = mat('cglass', '#1b2226', .25, .1); DOOR = mat('cdoor', '#4a2a1a', .7); COPPER = mat('ccop', '#565a52', .55, .4)
A = J['A']; W = lambda u, v: (A[0] * u - A[1] * v, -(A[1] * u + A[0] * v)); yaw = lambda nx, nz: math.atan2(nx, nz)      # church axes -> Blender; outward normal (map) -> rotation of something facing -Y
def at(x, z, y, n, out=0): return (x + n[0] * out, -(z + n[1] * out), y)
def tall(w, h, x, z, y, n): # window with two mullions and tracery
    rz = yaw(*n); M = Matrix.Rotation(rz, 3, 'Z'); P = Vector(at(x, z, y, n, .05)); lancet(w, h, GLASS, TRIM, P, rz, fw=.26); k = 2 if w > 1.75 else 1
    if k == 2: [shape([(sx * w / 4 - .05, 0), (sx * w / 4 + .05, 0), (sx * w / 4 + .05, h * .7), (sx * w / 4 - .05, h * .7)], .16, TRIM, at=P + M @ Vector((0, -.1, 0)), rz=rz, bev=.01) for sx in (1, -1)]
    ring = [(w * .24 * math.cos(t / 10 * math.tau), h - w * .5 + w * .24 * math.sin(t / 10 * math.tau)) for t in range(10)]; shape(ring, .18, TRIM, [[(a * .68, (b - h + w * .5) * .68 + h - w * .5) for a, b in ring]], P + M @ Vector((0, -.12, 0)), rz, .01); shape([(-w / 2 - .4, -.28), (w / 2 + .4, -.28), (w / 2 + .4, -.08), (-w / 2 - .4, -.08)], .55, TRIM, at=P + M @ Vector((0, -.2, 0)), rz=rz, bev=.03)
def portal(w, h, x, z, n, gable=0):
    rz = yaw(*n); M = Matrix.Rotation(rz, 3, 'Z')
    for i in range(4 if gable else 3): # stepped jambs
        q = i * .3; a = arch(-w / 2 - q, 0, w / 2 + q, h + q * 1.3, w * .8 + q, pointed=True); b = arch(-w / 2 - q - .32, -.1, w / 2 + q + .32, h + q * 1.3 + .42, w * .8 + q + .3, pointed=True); shape(b, .5, TRIM if i % 2 else WALL, [a], Vector(at(x, z, .4, n, .02 + .16 * i)), rz, .04)
    P = Vector(at(x, z, .4, n, .1)); shape(arch(-w / 2, 0, w / 2, h, w * .8, pointed=True), .1, TRIM, (), P, rz, .005); dh = h * .6; [shape([(sx * .04, 0), (sx * w * .46, 0), (sx * w * .46, dh), (sx * .04, dh)], .14, DOOR, (), P + M @ Vector((0, -.06, 0)), rz, .02) for sx in (1, -1)]; [box(P + M @ Vector((sx * w * .25, -.17, dh * t)), (w * .38, .04, .08), IRON, .01, (0, 0, rz)) for sx in (1, -1) for t in (.2, .5, .8)]
    box(P + M @ Vector((0, -.12, dh + .12)), (w, .3, .24), TRIM, .02, (0, 0, rz)); box(at(x, z, .2, n, .9), (w + 1.6, 1.9, .4), TRIM, .03, (0, 0, rz))
    if gable:
        t = h + 1.6; [box(P + M @ Vector((sx * (w / 2 + 1.7), -.35, t * .5)), (.55, .8, t), TRIM, .04, (0, 0, rz)) for sx in (1, -1)]
        for sx in (1, -1): q = P + M @ Vector((sx * (w / 2 + 1.7), -.35, 0)); pinnacle(q.x, q.y, t, .3, 3.4, TRIM)
        shape([(-w / 2 - 1.5, h - .6), (0, h + 4.4), (w / 2 + 1.5, h - .6), (w / 2 + 1.0, h - .6), (0, h + 3.5), (-w / 2 - 1.0, h - .6)], .4, TRIM, (), P + M @ Vector((0, -.42, 0)), rz, .03); q = P + M @ Vector((0, -.4, 0)); pinnacle(q.x, q.y, h + 4.2, .2, 2.0, TRIM)
# ---- walls between the buttresses
from math import dist
def inside(ring, x, z):
    c = False
    for (a, b), (d, e) in zip(ring, ring[1:] + ring[:1]):
        if (b > z) != (e > z) and x < (d - a) * (z - b) / (e - b) + a: c = not c
    return c
rings = [J['nave'], J['chancel'], J['tower']]; free = []
for r in rings:
    s2 = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(r, r[1:] + r[:1])); r = r if s2 > 0 else r[::-1]
    for a, b in zip(r, r[1:] + r[:1]):
        L = dist(a, b)
        if L < 2: continue
        d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); n = (d[1], -d[0]); cut = []
        for q in J['butt']:
            t = (q['at'][0] - a[0]) * d[0] + (q['at'][1] - a[1]) * d[1]; o = (q['at'][0] - a[0]) * n[0] + (q['at'][1] - a[1]) * n[1]
            if -1 < t < L + 1 and abs(o) < 1.6: cut.append((t - q['w'] / 2 - .1, t + q['w'] / 2 + .1))
        t = 0; steps = int(L / .25); blocked = [any(inside(o, a[0] + d[0] * k * .25 + n[0] * .6, a[1] + d[1] * k * .25 + n[1] * .6) for o in rings if o != r and o != r[::-1]) or any(c0 < k * .25 < c1 for c0, c1 in cut) for k in range(steps + 1)]; k = 0
        while k <= steps:
            if blocked[k]: k += 1; continue
            k0 = k
            while k <= steps and not blocked[k]: k += 1
            if (k - 1 - k0) * .25 > 2.1: m = (k0 + k - 1) / 2 * .25; free.append((a[0] + d[0] * m, a[1] + d[1] * m, n, (k - 1 - k0) * .25, rings.index(r if r in rings else r[::-1])))
for x, z, n, L, kind in free:
    u, v = A[0] * x + A[1] * z, A[0] * z - A[1] * x; along = n[0] * A[0] + n[1] * A[1]; south = A[0] * n[1] - A[1] * n[0]; print('wall', round(x, 1), round(z, 1), 'u', round(u, 1), 'v', round(v, 1), 'free', round(L, 1), 'west' if along < -.8 else 'south' if south > .8 else 'north' if south < -.8 else 'apse')
    if kind == 2: continue                      # the tower has its own windows
    if along < -.8 and kind == 0: # west front
        if abs(v + 9) < 4: portal(2.6, 5.6, x, z, n, 1); tall(2.5, 5.0, x, z, 11.6, n)
        else:
            tall(1.8, 4.6, x, z, 11.4, n)
            if v > -9: tall(1.5, 3.6, x, z, 4.6, n)
    elif south > .8 and u < -14: tall(1.6, 3.6, x, z, 12, n); tall(1.6, 3.4, x, z, 5.2, n)
    elif south > .8 and 1 < u < 9: tall(2.7, 4.4, x, z, 11.2, n); portal(2.0, 3.9, x, z, n)
    else: w = min(2.1, L * .5) if kind == 0 and south > .8 else min(1.6, L * .46); lo = 6.2 if w > 1.5 else 5.4; tall(w, 16.6 - lo, x, z, lo, n)
# ---- buttress caps: a slope over each step, a pinnacle on the west front and at the corners
for q in J['butt']:
    n, w, d = q['n'], q['w'] + .16, q['d']; rz = yaw(*n); x, z = q['at']
    if q['kind'] == 'stair':
        P = at(x, z, 0, n, -.1); ngon([(1.95, 0), (1.95, 1.4), (1.75, 1.6), (1.75, 11.4), (1.9, 11.5), (1.9, 11.8), (1.7, 11.9), (1.7, 19.3), (2.05, 19.6), (2.05, 20.0)], WALL, 8, P); ngon([(2.15, 20.0), (.1, 21.9)], TILE, 8, P); [box(at(x, z, y, n, 1.75), (.22, .3, .9), GLASS, 0, (0, 0, rz)) for y in (4, 8.6, 14.6)]; continue
    M = Matrix.Rotation(rz, 3, 'Z'); h0, h1 = q['h']
    for h, o1, rise, back in ((h0, d + .1, 1.5, d * .5), (h1, d * .52 + .1, 1.7, -.1)): # profile in the plane across the wall, extruded over the width
        me = bpy.data.meshes.new('w'); bm = bmesh.new(); V = [[bm.verts.new(Vector(at(x, z, 0, n)) + M @ Vector((sx * w / 2, -o, y))) for o, y in ((o1, h - .16), (o1, h + .05), (back, h + rise), (back, h - .16))] for sx in (-1, 1)]; bm.faces.new(V[0]); bm.faces.new(V[1][::-1]); [bm.faces.new((V[0][i], V[1][i], V[1][(i + 1) % 4], V[0][(i + 1) % 4])) for i in range(4)]; bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); o = bpy.data.objects.new('w', me); s.collection.objects.link(o); add(o, TRIM, 0)
    u = A[0] * x + A[1] * z
    if u < -20 and q['kind'] == 'butt': p = at(x, z, 0, n, d * .3); pinnacle(p[0], p[1], h1 + .6, .32, 4.0, TRIM)
# ---- roof: dormers, crosses at the ends of the ridge, the turret on the chancel
def dormer(u, v, y, n):
    x, y0 = W(u, v); rz = yaw(*n); M = Matrix.Rotation(rz, 3, 'Z'); P = Vector((x, y0, y)); box(P + M @ Vector((0, .5, .5)), (1.0, 1.9, 1.3), TRIM, .02, (0, 0, rz)); shape([(-.72, 1.1), (0, 2.1), (.72, 1.1)], 2.3, TILE, (), P + M @ Vector((0, -.62, 0)), rz, .01); shape(arch(-.24, .1, .24, 1.0, .4, pointed=True), .05, GLASS, (), P + M @ Vector((0, -.5, 0)), rz, .005)
S = (-A[1], A[0]); H = lambda inset: 19.5 + inset * 1.14
for u in (-9, 7.5): dormer(u, 5.4 - 3.4, H(3.4) - .1, S)
for u in (-13,): dormer(u, -23.4 + 3.4, H(3.4) - .1, (-S[0], -S[1]))
dormer(-26.4 + 3.6, -9, H(3.6) - .1, (-A[0], -A[1]))
for u in (-12, 15.2): x, y = W(u, -9); box((x, y, 36.9), (.1, .1, 2.4), GOLD, 0); box((x, y, 37.5), (.7, .08, .1), GOLD, 0); ball((x, y, 36.2), .2, GOLD, (1, 1, 1), 1)
x, y = 29.4, 14.3; ngon([(.95, 28.5), (.95, 32.4), (1.2, 32.5), (1.2, 32.8), (.8, 32.9), (.75, 34.8), (1.05, 34.9), (1.0, 35.3), (1.0, 35.9), (.6, 36.4), (.25, 36.9), (.1, 37.7)], COPPER, 8, (x, y, 0)); box((x, y, 38.4), (.08, .08, 1.4), GOLD, 0); box((x, y, 38.6), (.5, .08, .08), GOLD, 0)
done('st_michael', 'church', .5)
o = DONE[0]; o.hide_render = False; vpbr([o], ao=.5, samples=48, ground=False, smooth=1); far = lod(o, 5000); near = lod(o, 15000, 'st_michael_n') if tris([o]) > 15000 else o; o.name = o.data.name = 'src' if near is not o else 'st_michael'; near.name = near.data.name = 'st_michael'; out = [near, far]; print({q.name: tris([q]) for q in out}); export(out, '/w/build/models/church.glb')
out[1].hide_render = True; m = bpy.data.materials['vpbr']; nt = m.node_tree; b = nt.nodes['Principled BSDF']; vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'Color'; nt.links.new(vc.outputs[0], b.inputs['Base Color'])
studio((3, 14, 14), 70, 20, 14, 44, (1800, 1000)); shoot('/w/build/church.jpg')
