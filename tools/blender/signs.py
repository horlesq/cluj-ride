# The other traffic signs found in the street photos (tools/mly_features.py). Same rules as details.py. Exports build/models/signs.glb
import sys; sys.path.insert(0, '/w/tools/blender')
exec(open('/w/tools/blender/details.py').read().split('# ---- Cluj Bike: a steel beam')[0])
D = lambda n, **k: done(n, 'signs', **k); BLUE_ = mat('sblue', '#1450a8', .4); REDS = mat('sred', '#c81f25', .4); WH = mat('swh', '#f3f3ef', .4); BK = mat('sbk', '#15171a', .5); YEL = mat('syel', '#f3c21b', .4); Z = 2.3
def post(h=2.62): lathe([(.028, 0), (.028, h)], GAL, 6)
def disc(r, y, m, z=Z, th=.012): cyl((0, y, z), r, th, m, 22, rot=(math.pi / 2, 0, 0))
def bar(x, z, w, h, a, m, y=-.052): box((x, y, z), (w, .008, h), m, 0, rot=(0, a, 0))
def poly(pts, m, y=-.052): sheet([(x, y, z) for x, z in pts], m)
def arrow(m, a=0, L=.32, x=0, z=Z, y=-.054):      # pointing up, turned by a (clockwise seen from the front)
    c, s_ = math.cos(a), math.sin(a); R_ = lambda p: (x + p[0] * c + p[1] * s_, z - p[0] * s_ + p[1] * c); w = .035; poly([R_(p) for p in ((-w, -L / 2), (w, -L / 2), (w, L * .1), (-w, L * .1))], m, y); poly([R_(p) for p in ((-.1, L * .1), (.1, L * .1), (0, L / 2))], m, y)
def tri(m, r, y, up=1): ngon_ = [(math.cos(math.pi / 2 * up + i * 2 * math.pi / 3) * r, Z + math.sin(math.pi / 2 * up + i * 2 * math.pi / 3) * r) for i in range(3)]; poly(ngon_, m, y)
def back(r): disc(r, .004, GAL, th=.006)
post(); back(.3); disc(.3, -.03, REDS); disc(.245, -.037, BLUE_); [bar(0, Z, .5, .055, a, REDS) for a in (math.pi / 4, -math.pi / 4)]; D('sign_nostop')
post(); back(.3); disc(.3, -.03, REDS); box((0, -.045, Z), (.42, .01, .1), WH, 0); D('sign_noentry')
post(); [poly([(0, Z + r), (-r, Z), (0, Z - r), (r, Z)], m, y) for r, m, y in ((.4, WH, -.03), (.33, YEL, -.036))]; poly([(0, Z + .4), (r_ := .4, Z), (0, Z - .4), (-.4, Z)], GAL, .0); D('sign_prio')
post(); back(.3); disc(.3, -.03, BLUE_); arrow(WH, math.radians(135), .42); D('sign_keep')
post(); back(.3); disc(.3, -.03, BLUE_); arrow(WH, 0, .42); D('sign_ahead')
post(); back(.3); disc(.3, -.03, BLUE_); [arrow(WH, math.radians(a), .2, math.sin(math.radians(a - 90)) * .15, Z + math.cos(math.radians(a - 90)) * .15) for a in (30, 150, 270)]; D('sign_roundabout')
post(); back(.3); disc(.3, -.03, BLUE_); [box((x, -.05, Z - .06), (.012, .006, .012), WH, 0) for x in ()]; [lathe([(.075, 0), (.092, 0), (.092, .012), (.075, .012), (.075, 0)], WH, 16, (0, 0, 0)) for _ in ()]
for x in (-.12, .12): cyl((x, -.045, Z - .06), .085, .012, WH, 18, rot=(math.pi / 2, 0, 0)); cyl((x, -.053, Z - .06), .062, .008, BLUE_, 18, rot=(math.pi / 2, 0, 0))
[bar(x, z, w, .02, a, WH, -.06) for x, z, w, a in ((-.06, Z, .15, -1.05), (.0, Z + .06, .15, 0), (.05, Z, .15, 1.0), (.09, Z + .03, .2, 1.15), (.12, Z + .12, .1, 0))]; D('sign_bike')
post(); back(.3); disc(.3, -.03, REDS); disc(.24, -.037, WH); text('50', (0, -.05, Z), .3, BK); D('sign_50')
post(); back(.3); disc(.3, -.03, REDS); disc(.24, -.037, WH); arrow(BK, math.radians(-90), .26, 0, Z + .04); bar(.1, Z - .06, .05, .2, 0, BK); bar(0, Z, .52, .05, math.pi / 4, REDS, -.062); D('sign_noleft')
post(); back(.3); disc(.3, -.03, REDS); disc(.24, -.037, WH); arrow(BK, math.radians(90), .26, 0, Z + .04); bar(-.1, Z - .06, .05, .2, 0, BK); bar(0, Z, .52, .05, -math.pi / 4, REDS, -.062); D('sign_noright')
post(); box((0, -.01, Z), (.6, .02, .6), BLUE_, .01); arrow(WH, 0, .46, 0, Z, -.026); D('sign_oneway')
post(); tri(REDS, .42, -.03); tri(WH, .3, -.036); [bar(x, Z - .03, .035, .16, 0, BK) for x in ()]; box((0, -.045, Z + .06), (.045, .01, .16), BK, 0); box((0, -.045, Z - .07), (.045, .01, .045), BK, 0); D('sign_warn')
post(); tri(REDS, .42, -.03); tri(WH, .3, -.036); [cyl((-.07 + i * .07, -.045, Z - .08), .034, .01, BK, 10, rot=(math.pi / 2, 0, 0)) for i in range(3)]; box((0, -.045, Z - .1), (.26, .01, .04), BK, 0); D('sign_bump')
post(3.1); box((0, -.02, 2.7), (1.5, .03, .32), BLUE_, .01); text('CENTRU', (-.12, -.04, 2.7), .2, WH); arrow(WH, math.radians(90), .24, .6, 2.7, -.045); box((0, -.02, 2.34), (1.5, .03, .32), WH, .01); text('GARA', (-.2, -.04, 2.34), .2, BK); arrow(BK, 0, .24, .6, 2.34, -.045); D('sign_way')
box((0, 0, .72), (.5, .36, .95), mat('mailr', '#c2282d', .45), .05); box((0, -.19, .98), (.3, .01, .035), BK, 0); box((0, 0, .12), (.1, .1, .25), GAL, .01); box((0, -.19, .7), (.34, .008, .14), WH, 0); D('mailbox')
tube([(0, -.1, 6.9), (0, -.7, 7.35), (0, -1.5, 7.45)], .035, GAL, 7); box((0, -1.75, 7.44), (.24, .62, .09), DARKM, .03); box((0, -1.78, 7.39), (.18, .42, .02), WH, 0); D('pole_lamp')
for o in DONE: o.hide_render = False
for o in DONE:
    for x in DONE: x.hide_render = x is not o
    vpbr([o], ao=.4, samples=32, ground=True, smooth=1)
for o in DONE: o.hide_render = False
out = list(DONE)
for o in DONE:
    if tris([o]) > 120: out.append(lod(o, 60))
export(out, '/w/build/models/signs.glb'); print({o.name: tris([o]) for o in DONE})
for o in out[len(DONE):]: o.hide_render = True
m = bpy.data.materials['vpbr']; nt = m.node_tree; b = nt.nodes['Principled BSDF']; vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'Color'; nt.links.new(vc.outputs[0], b.inputs['Base Color'])
for i, o in enumerate(DONE): o.location = (i * 1.05, 0, 0)
studio((7.8, 0, 1.6), 19, 0, 6, 34, (2000, 520)); shoot('/w/build/signs.jpg')
