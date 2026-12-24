# Parts that stand out of the walls (2026-12-23): balconies (3 m wide, stretched to the measured width), entrance canopy, shop awning, air conditioner, dish.
# Origin: on the wall plane, at floor level, middle; the street is at -Y. Exports build/models/parts.glb
import sys; sys.path.insert(0, '/w/tools/blender')
exec(open('/w/tools/blender/props.py').read().split('# ------------------------------------------------ street furniture')[0])
PNT = mat('dpaint', '#ffffff', .75); PAINTED.add('dpaint'); SLAB = mat('slab', '#9d9a93', .9); PVC = mat('pvc', '#e9ebea', .35); GLZ = mat('glz', '#6d7f8c', .1, .25); BAR = mat('bar', '#3b3f43', .5, .5); GRY = mat('gry', '#7d8286', .5, .4); WHT = mat('wht', '#e6e7e4', .45); FAN = mat('fan', '#2a2d30', .7); RUG = [mat('rug1', '#8f2f2b', .95), mat('rug2', '#d9d4c6', .95), mat('rug3', '#3d5f8a', .95)]; GRN = mat('grn', '#4d7a35', .85); POT = mat('potc', '#a4512f', .8)
D = lambda n, **k: done(n, 'parts', **k); W, DP = 3.0, 1.1
def slab(): box((0, -DP / 2, -.09), (W, DP, .16), SLAB, .008)
def boxes():
    box((-.95, -.22, .3), (.5, .3, .55), GRY, .02); box((.7, -.98, 1.05), (.7, .16, .14), POT, .02); [ball((.45 + i * .17, -.98, 1.18), .1, GRN, (1, 1, .8), 1) for i in range(4)]
def bars():
    slab(); [box((x, -DP + .03, .52), (.035, .035, 1.0), BAR, .004) for x in (-W / 2 + .03, -.5, .5, W / 2 - .03)]; box((0, -DP + .03, 1.02), (W, .05, .045), BAR, .005); box((0, -DP + .03, .12), (W, .03, .03), BAR, 0)
    [box((-W / 2 + .1 + i * .117, -DP + .03, .57), (.014, .014, .88), BAR, 0) for i in range(25)]; [box((sg * (W / 2 - .03), -DP / 2, 1.02), (.045, DP, .045), BAR, .005) for sg in (1, -1)]; [box((sg * (W / 2 - .03), -.12 - i * .125, .57), (.014, .014, .88), BAR, 0) for sg in (1, -1) for i in range(8)]
    boxes(); D('balc_bars', ao=.5)
def solid():
    slab(); box((0, -DP + .04, .48), (W, .07, 1.0), PNT, .008); [box((sg * (W / 2 - .035), -DP / 2 + .02, .48), (.07, DP - .06, 1.0), PNT, .008) for sg in (1, -1)]; box((0, -DP + .04, 1.0), (W + .03, .12, .05), SLAB, .006)
    tube([(-1.35, -DP - .16, 1.25), (1.35, -DP - .16, 1.25)], .008, BAR, 4); [box((-.9 + i * .52, -DP - .16, 1.0 - .04 * (i % 2)), (.4, .012, .5), RUG[i % 3], 0) for i in range(3)]; D('balc_solid', ao=.5)
def closed():
    slab(); box((0, -DP + .04, .48), (W, .07, 1.0), PNT, .008); [box((sg * (W / 2 - .035), -DP / 2 + .02, .48), (.07, DP - .06, 1.0), PNT, .008) for sg in (1, -1)]; box((0, -DP + .05, 1.72), (W - .06, .03, 1.42), GLZ, 0); [box((sg * (W / 2 - .04), -DP / 2, 1.72), (.03, DP - .1, 1.42), GLZ, 0) for sg in (1, -1)]
    [box((x, -DP + .04, 1.72), (.07, .06, 1.46), PVC, .005) for x in (-W / 2 + .04, -.75, 0, .75, W / 2 - .04)]; [box((0, -DP + .04, z), (W, .065, .07), PVC, .005) for z in (1.02, 2.44)]; [box((sg * (W / 2 - .04), -DP / 2, z), (.06, DP, .07), PVC, .005) for sg in (1, -1) for z in (1.02, 2.44)]; [box((sg * (W / 2 - .04), -.06, 1.72), (.06, .07, 1.46), PVC, .005) for sg in (1, -1)]; box((0, -DP / 2, 2.52), (W + .06, DP + .06, .06), SLAB, .008); D('balc_closed', ao=.5)
bars(); solid(); closed()
# balconies of the old palaces: a stone slab on carved brackets, with an iron railing or stone balusters
STN = mat('dstone', '#ffffff', .85); PAINTED.add('dstone')
def palace():
    box((0, -DP / 2, -.06), (W, DP, .13), STN, .02); box((0, -DP / 2 + .03, -.17), (W - .16, DP - .1, .1), STN, .02)
    for x in (-W / 2 + .35, -.42, .42, W / 2 - .35): box((x, -.36, -.36), (.17, .7, .3), STN, .05); box((x, -.2, -.6), (.15, .38, .24), STN, .05)
def iron():
    palace(); box((0, -DP + .06, .98), (W - .06, .06, .05), BAR, .008); box((0, -DP + .06, .1), (W - .06, .035, .035), BAR, 0); box((0, -DP + .06, .8), (W - .06, .025, .025), BAR, 0)
    [box((sg * (W / 2 - .05), -DP / 2 + .03, z), (.05, DP - .06, .045), BAR, 0) for sg in (1, -1) for z in (.98, .1)]; [box((-W / 2 + .1 + i * .14, -DP + .06, .54), (.018, .018, .88), BAR, 0) for i in range(21)]; [box((sg * (W / 2 - .05), -.1 - i * .15, .54), (.018, .018, .88), BAR, 0) for sg in (1, -1) for i in range(7)]
    [ball((-W / 2 + .24 + i * .28, -DP + .06, .5), .055, BAR, (1, .35, 2.2), 1) for i in range(10)]; D('balc_iron', ao=.5)
def stone():
    palace(); box((0, -DP + .1, .95), (W, .2, .1), STN, .02); box((0, -DP + .1, .07), (W, .18, .12), STN, .01); [box((x, -DP + .1, .5), (.24, .2, .82), STN, .015) for x in (-W / 2 + .12, 0, W / 2 - .12)]; [box((sg * (W / 2 - .09), -DP / 2 + .1, z), (.17, DP - .2, h), STN, .01) for sg in (1, -1) for z, h in ((.95, .1), (.07, .12))]
    for i in range(12):
        x = -W / 2 + .36 + i * .2 + (.06 if i > 5 else 0)
        tube([(x, -DP + .1, .12), (x, -DP + .1, .9)], .035, STN, 6); ball((x, -DP + .1, .36), .075, STN, (1, 1, 1.7), 1)
    [tube([(sg * (W / 2 - .09), -.12 - i * .2, .12), (sg * (W / 2 - .09), -.12 - i * .2, .9)], .045, STN, 6) for sg in (1, -1) for i in range(4)]; D('balc_stone', ao=.5)
iron(); stone()
GLS = mat('bglass', '#a9bcc2', .08, .1); STEEL = mat('steelr', '#8f969a', .35, .7)
slab(); box((0, -DP + .03, .52), (W - .1, .018, .92), GLS, 0); [box((sg * (W / 2 - .04), -DP / 2, .52), (.018, DP - .1, .92), GLS, 0) for sg in (1, -1)]; box((0, -DP + .03, 1.02), (W, .05, .04), STEEL, .005); [box((sg * (W / 2 - .04), -DP / 2, 1.02), (.05, DP, .04), STEEL, 0) for sg in (1, -1)]; [box((x, -DP + .03, .5), (.04, .04, 1.0), STEEL, 0) for x in (-W / 2 + .04, -.5, .5, W / 2 - .04)]; D('balc_glass', ao=.5)
# along the streets: guard rail (2 m pieces), sign gantry over the lanes (12 m wide), cone
box((0, -.06, .62), (2.02, .04, .31), STEEL, .012); box((0, -.085, .62), (2.02, .03, .1), GRY, .01); [box((x, .03, .35), (.1, .12, .75), GRY, .008) for x in (-.5, .5)]; D('guardrail', ao=.3)
SGNB = mat('sgnblue', '#1f4f9c', .5); SGNW = mat('sgnwhite', '#e9ebea', .5)
[tube([(sg * 6.2, 0, 0), (sg * 6.2, 0, 6.4)], .14, GRY, 10) for sg in (1, -1)]; [box((0, y, 6.3), (12.4, .08, .08), GRY, 0) for y in (-.25, .25)]; box((0, 0, 6.75), (12.4, .08, .08), GRY, 0); [box((-6 + i * 1.0, 0, 6.5), (.05, .5, .05), GRY, 0) for i in range(13)]; [(box((x, -.32, 6.7), (3.4, .05, 1.7), SGNB, .01), box((x, -.352, 7.1), (2.6, .01, .16), SGNW, 0), box((x - .3, -.352, 6.7), (2.0, .01, .16), SGNW, 0), box((x, -.352, 6.25), (.1, .01, .4), SGNW, 0)) for x in (-2.6, 2.0)]; D('gantry', ao=.3)
box((0, -.75, 2.55), (2.6, 1.5, .14), SLAB, .015); box((0, -1.49, 2.55), (2.64, .04, .2), PNT, .006); [tube([(x, -1.35, .16), (x, -1.35, 2.5)], .045, GRY, 8) for x in (-1.15, 1.15)]; box((0, -.7, .08), (2.6, 1.4, .16), SLAB, .015); box((0, -1.55, .0), (2.6, .36, .1), SLAB, .01); D('canopy', ao=.5)
me = bpy.data.meshes.new('aw'); bm = bmesh.new(); pr = [(0, 3.0), (-1.15, 2.42), (-1.15, 2.2)]; n = 8
for i in range(n):
    x0, x1 = -1.5 + 3 * i / n, -1.5 + 3 * (i + 1) / n
    for (y0, z0), (y1, z1) in zip(pr, pr[1:]): bm.faces.new([bm.verts.new(p) for p in ((x0, y0, z0), (x0, y1, z1), (x1, y1, z1), (x1, y0, z0))]).material_index = i % 2
for sg in (1, -1): bm.faces.new([bm.verts.new((sg * 1.5, y, z)) for y, z in ((0, 3.0), (-1.15, 2.42), (0, 2.42))][::sg])
bm.to_mesh(me); o = bpy.data.objects.new('aw', me); s.collection.objects.link(o); sol = o.modifiers.new('t', 'SOLIDIFY'); sol.thickness = .02; select([o]); bpy.ops.object.modifier_apply(modifier='t'); add(o, PNT, 0); o.data.materials.append(WHT)
for i, p in enumerate(o.data.polygons):
    if int((p.center.x + 1.5) / 3 * n) % 2 and abs(p.center.x) < 1.49: p.material_index = 1
tube([(-1.45, -.02, 2.3), (-1.45, -1.1, 2.42)], .015, GRY, 5); tube([(1.45, -.02, 2.3), (1.45, -1.1, 2.42)], .015, GRY, 5); D('awning', ao=.4)
box((0, -.2, .3), (.82, .3, .56), WHT, .03); cyl((-.1, -.36, .3), .21, .02, FAN, 18, rot=(math.pi / 2, 0, 0)); [box((x, -.16, -.02), (.04, .34, .04), GRY, .004) for x in (-.3, .3)]; D('ac', ao=.4)
box((0, -.16, -.51), (2.2, .32, 1.02), SLAB, .01); D('stair', ao=.4)
box((0, -.3, .1), (1.5, .6, .2), SLAB, .015); box((0, -.75, .04), (1.5, .32, .12), SLAB, .015); D('stoop', ao=.5)
TILE = mat('ptile', '#9a4630', .85); WOOD = mat('pwood', '#6a4a30', .8); shape_ = [((-.85, 0, 2.85), (.85, 0, 2.85), (.85, -.85, 2.5), (-.85, -.85, 2.5))]; sheet_ = None
me = bpy.data.meshes.new('pr'); bm = bmesh.new(); v = [bm.verts.new(q) for q in shape_[0]]; bm.faces.new(v); bm.to_mesh(me); o = bpy.data.objects.new('pr', me); s.collection.objects.link(o); m_ = o.modifiers.new('t', 'SOLIDIFY'); m_.thickness = .07; select([o]); bpy.ops.object.modifier_apply(modifier='t'); add(o, TILE, 0); [box((x, -.42, 2.6), (.07, .84, .07), WOOD, .008, rot=(math.radians(-22), 0, 0)) for x in (-.75, .75)]; [box((x, -.03, 2.35), (.08, .06, .7), WOOD, .008) for x in (-.75, .75)]; D('porch', ao=.4)
lathe([(.0, .09), (.12, .075), (.24, .035), (.33, -.03), (.32, -.035), (.23, .02), (.11, .06), (0, .075)], WHT, 16, (0, 0, 0)); [setattr(q, 'matrix_world', Matrix.Translation((0, -.42, .35)) @ Matrix.Rotation(math.radians(62), 4, 'X') @ q.matrix_world) for q in CUR]; tube([(0, 0, .12), (0, -.3, .2), (0, -.4, .3)], .016, GRY, 5); tube([(0, -.4, .2), (0, -.72, .42)], .01, GRY, 4); box((0, -.73, .44), (.06, .09, .06), GRY, .01); D('wall_dish', ao=.3)
for i_ in range(2): box((-.25 + i_ * .5, 0, .024), (.49, .36, .048), [mat('bumpy', '#d9a520', .8), mat('bumpk', '#1c1c1d', .9)][i_], .02)
D('bump', ao=0)
cyl((0, 0, .006), .3, .014, mat('iron', '#6a6c6e', .8, .2), 20); [box((0, -.2 + i * .1, .0145), (.42 - abs(i - 2) * .09, .035, .006), mat('iron2', '#4a4c4e', .8, .2), 0) for i in range(5)]; D('manhole', ao=0)
for o in DONE: o.hide_render = False
for o in DONE:
    for x in DONE: x.hide_render = x is not o
    vpbr([o], ao=o['ao'], samples=64, ground=o.name in ('canopy', 'stoop'), smooth=1)
for o in DONE: o.hide_render = False
out = list(DONE); LIM = dict(balc_iron=40, balc_stone=45, balc_bars=40, balc_solid=40, balc_closed=70, canopy=44, awning=40, ac=24, balc_glass=60, guardrail=50, gantry=160)
# far versions are built, not reduced: a few clean boxes
exported = []
def far(n, parts):
    global CUR
    for c, z, m in parts: box(c, z, m, 0)
    done(n + '_far', 'parts', ao=0)
far('balc_bars', [((0, -DP / 2, -.09), (W, DP, .16), SLAB), ((0, -DP + .03, .55), (W, .03, .85), GRY)]); far('balc_solid', [((0, -DP / 2, -.09), (W, DP, .16), SLAB), ((0, -DP / 2, .48), (W, DP, 1.0), PNT)]); far('balc_closed', [((0, -DP / 2, .45), (W, DP, 1.1), PNT), ((0, -DP / 2, 1.72), (W - .04, DP - .03, 1.42), GLZ), ((0, -DP / 2, 2.5), (W, DP, .1), PVC)])
far('balc_iron', [((0, -DP / 2, -.1), (W, DP, .22), STN), ((0, -DP + .06, .55), (W, .03, .8), GRY)]); far('balc_stone', [((0, -DP / 2, -.1), (W, DP, .22), STN), ((0, -DP + .1, .5), (W, .16, 1.0), STN)])
far('balc_glass', [((0, -DP / 2, -.09), (W, DP, .16), SLAB), ((0, -DP + .03, .55), (W, .03, .9), GLS)]); far('gantry', [((sg * 6.2, 0, 3.2), (.26, .26, 6.4), GRY) for sg in (1, -1)] + [((0, 0, 6.5), (12.4, .3, .5), GRY), ((-2.6, -.32, 6.7), (3.4, .05, 1.7), SGNB), ((2.0, -.32, 6.7), (3.4, .05, 1.7), SGNB)])
new = [o for o in DONE if o not in out]
for o in new:
    for x in DONE: x.hide_render = x is not o
    vpbr([o], ao=0, samples=8, smooth=1)
export(out + new, '/w/build/models/parts.glb'); print({o.name: tris([o]) for o in out + new})
for o in DONE: o.hide_render = False
m = bpy.data.materials['vpbr']; nt = m.node_tree; b = nt.nodes['Principled BSDF']; vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'Color'; nt.links.new(vc.outputs[0], b.inputs['Base Color'])
for i, o in enumerate(out + new): o.location = ((i % 5) * 3.8, (i // 5) * 3.4, .2)
studio((7.5, 1.5, 1.2), 24, 12, 16, 40, (2000, 900)); shoot('/w/build/parts.jpg')
