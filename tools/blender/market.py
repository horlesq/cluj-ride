# The Christmas market on Piata Unirii (shown from the end of November to the start of January, src/market.js): hut, tree, big wheel (stand, wheel, cabin).
# Exports build/models/market.glb
import sys; sys.path.insert(0, '/w/tools/blender')
exec(open('/w/tools/blender/props.py').read().split('# ------------------------------------------------ street furniture')[0])
WOOD = mat('hwood', '#8a5a33', .8); WOOD2 = mat('hwood2', '#6e4526', .85); PNT = mat('dpaint', '#ffffff', .6); PAINTED.add('dpaint'); SNOW = mat('snow', '#f2f5f8', .8); LITE = mat('lite', '#ffd9a0', .5, 0, '#ffb45a'); GOOD = [mat(f'g{i}', c, .7) for i, c in enumerate(('#b3372e', '#d9a441', '#3f7d4c', '#e8e0cf', '#7a4a86'))]; FIR = mat('fir', '#1f4a2c', .9); FIR2 = mat('fir2', '#2a5a35', .9); GOLD = mat('gold', '#e2b13c', .3, .8); STEEL = mat('steel', '#e4e6e8', .4, .5); RDD = mat('rdd', '#b8242b', .45)
D = lambda n, **k: done(n, 'market', **k)
# hut: 3 x 2.2 m, open to the front (-Y)
box((0, 0, .1), (3.0, 2.2, .2), WOOD2, .01); [box((sg * 1.46, .0, 1.25), (.08, 2.2, 2.3), WOOD, .01) for sg in (1, -1)]; box((0, 1.06, 1.25), (3.0, .08, 2.3), WOOD, .01); box((0, -1.06, .62), (3.0, .08, .85), WOOD, .01); box((0, -1.2, 1.07), (3.1, .42, .06), WOOD2, .01); box((0, -1.06, 2.28), (3.0, .08, .26), WOOD, .01)
[box((0, -1.105, .32 + i * .17), (3.0, .012, .015), WOOD2, 0) for i in range(5)]
for sg in (1, -1): shape([(sg * -.0, 3.2), (sg * 1.85, 2.3), (sg * 1.85, 2.38), (0, 3.3)], 2.9, PNT, at=(0, 0, 0), bev=0)
[shape([(-1.46, 2.38), (1.46, 2.38), (0, 3.18)], .06, WOOD, at=(0, y, 0), bev=0) for y in (-1.05, 1.05)]
[box((x, .55, 1.2 + r_ * .42), (.34, .3, .3), rng.choice(GOOD), .02) for r_ in range(2) for x in (-1.1, -.68, -.24, .2, .64, 1.08)]; box((0, .62, 1.03), (2.8, .5, .04), WOOD2, 0); box((0, .62, 1.45), (2.8, .5, .04), WOOD2, 0); [ball((-1.2 + i * .4, -1.2, 1.16), .09, rng.choice(GOOD), (1, 1, 1), 1) for i in range(7)]
[ball((-1.4 + i * .28, -1.13, 2.14 - .05 * abs(math.sin(i * 1.57))), .035, LITE, (1, 1, 1), 1) for i in range(11)]; D('hut', ao=.5)
# tree, 13 m
rng.seed(4); cyl((0, 0, 0), .32, 2.0, WOOD2, 10); cyl((0, 0, 0), 1.7, .45, RDD, 20)
NL = 15
for i in range(NL): # branches: every layer a ragged star, so the outline is not a stack of plates
    z = 1.3 + i * .74; r = 3.45 * (1 - i / (NL + .8)) + .2; o = lathe([(.02, z + 1.9), (r * .45, z + .85), (r, z), (r * .8, z + .02), (.1, z + .3)], FIR if i % 2 else FIR2, 28, rotz=i * .37)
    for v in o.data.vertices:
        d = math.hypot(v.co.x, v.co.y)
        if d < r * .7: continue
        k = round((math.atan2(v.co.y, v.co.x) - i * .37) / math.tau * 28); f = (1.1 if k % 2 else .8) * rng.uniform(.95, 1.06); v.co.x *= f; v.co.y *= f; v.co.z += (-.16 if k % 2 else .1) + rng.uniform(-.05, .05)
for i in range(120): t_ = i / 120; z = 1.4 + t_ * 10.6; r = 3.35 * (1 - (z - 1.3) / 12.0) + .1; a = i * 2.4; ball((math.cos(a) * r, math.sin(a) * r, z + .05), .11 if i % 3 else .15, (GOLD, RDD, LITE)[i % 3], (1, 1, 1), 1)
[box((0, 0, 13.4), (.12, .9, .12), GOLD, .02, rot=(a, 0, 0)) for a in (0, math.pi / 3, -math.pi / 3)]; D('xtree', ao=.5)
# the wheel turns around the Y axis; middle at 11 m, radius 9.5 m
for sg in (1, -1):
    [tube([(sx * 4.6, sg * 1.7, 0), (0, sg * 1.05, 11)], .17, STEEL, 8, 1) for sx in (1, -1)]; tube([(-2.6, sg * 1.42, 4.8), (2.6, sg * 1.42, 4.8)], .08, STEEL, 6, 1)
cyl((0, -1.3, 11), .42, 2.6, RDD, 18, rot=(-math.pi / 2, 0, 0)); box((0, 0, .15), (10.5, 5.0, .3), WOOD2, .02); box((3.2, -2.9, 1.2), (1.8, 1.5, 2.4), RDD, .03); box((3.2, -3.66, 1.5), (1.3, .02, .8), LITE, 0); D('wheel_stand', ao=.4)
Rr = 9.5; n = 14
for sg in (1, -1):
    pts = [(math.cos(i / 56 * math.tau) * Rr, sg * .8, math.sin(i / 56 * math.tau) * Rr) for i in range(57)]; [tube([pts[i], pts[i + 1]], .075, STEEL, 5, 1) for i in range(56)]; pts2 = [(p[0] * .55, p[1], p[2] * .55) for p in pts]; [tube([pts2[i * 2], pts2[i * 2 + 2]], .05, STEEL, 4, 1) for i in range(28)]; [tube([(0, sg * .9, 0), (math.cos(i / n * math.tau) * Rr, sg * .8, math.sin(i / n * math.tau) * Rr)], .05, STEEL, 4, 1) for i in range(n)]
[tube([(math.cos(i / n * math.tau) * Rr, -.8, math.sin(i / n * math.tau) * Rr), (math.cos(i / n * math.tau) * Rr, .8, math.sin(i / n * math.tau) * Rr)], .05, STEEL, 5, 1) for i in range(n)]; D('wheel_ring', ao=0)
lathe([(.0, -2.0), (.62, -1.98), (.74, -1.7), (.74, -1.25), (.68, -1.2), (.66, -1.65), (0, -1.75)], PNT, 14); lathe([(.8, -.32), (.42, -.08), (0, 0)], PNT, 14); [tube([(math.cos(a) * .68, math.sin(a) * .68, -1.25), (math.cos(a) * .7, math.sin(a) * .7, -.3)], .025, STEEL, 5, 1) for a in (.6, 2.2, 3.8, 5.4)]; D('wheel_cabin', ao=.3)
for o in DONE: o.hide_render = False
for o in DONE:
    for x in DONE: x.hide_render = x is not o
    vpbr([o], ao=o['ao'], samples=48, ground=o.name in ('hut', 'xtree', 'wheel_stand'), smooth=1)
for o in DONE: o.hide_render = False
out = list(DONE); LIM = dict(hut=1400, xtree=5600, wheel_ring=3800)
for i, o in enumerate(DONE):
    if o.name in LIM and tris([o]) > LIM[o.name]: nm = o.name; q = lod(o, LIM[nm], nm + '_n'); o.name = nm + '_src'; q.name = q.data.name = nm; out[i] = q
export(out, '/w/build/models/market.glb'); print({o.name: tris([o]) for o in out})
for o in DONE:
    if o not in out: o.hide_render = True
m = bpy.data.materials['vpbr']; nt = m.node_tree; b = nt.nodes['Principled BSDF']; vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'Color'; nt.links.new(vc.outputs[0], b.inputs['Base Color'])
for o in out: o.location = dict(hut=(-9, -5, 0), xtree=(-3, 0, 0), wheel_stand=(10, 3, 0), wheel_ring=(10, 3, 11), wheel_cabin=(-9, -9, 2))[o.name]
studio((2, 0, 6), 46, -18, 10, 44, (1800, 1100)); shoot('/w/build/market.jpg')
