# More street life (2026-12-23): Cluj Bike docks, playgrounds, sports, waste, lockers, fuel stations, pylons, signs, courtyard things, roof huts.
#   build/models/details.glb     same rules as props.py: metres, origin on the ground, front looks to -Y, all colours in the vertices
import sys; sys.path.insert(0, '/w/tools/blender')
exec(open('/w/tools/blender/props.py').read().split('# ------------------------------------------------ street furniture')[0])
INOX = mat('inox', '#a7abad', .3, .85); DARKM = mat('darkm', '#25282b', .5, .3); PAN = mat('panel', '#0f1a2b', .2, .2); SKYB = mat('skyb', '#1787d4', .35); RD = mat('rd', '#d43a2a', .45); YL = mat('yl', '#f0b51e', .45); GN = mat('gn', '#3b9a46', .5); BL = mat('bl', '#2a62c4', .45); OR = mat('or', '#e8761f', .45)
RUBB = mat('rubb', '#3a3d40', .9); WD = mat('wd', '#a9743f', .7); POST_ = mat('poster', '#3f86a8', .5); POST2 = mat('poster2', '#e9d9b0', .6); POST3 = mat('poster3', '#d86a3a', .6); NET = mat('net', '#dfe3e4', .8); PNT = mat('dpaint', '#ffffff', .55); PAINTED.add('dpaint'); LF1, LF2, LF3 = mat('lf1', '#3f6b2a', .85), mat('lf2', '#56833a', .85), mat('lf3', '#2f5424', .85); WAT = mat('wat', '#9cc7d6', .08, .1); LCDX = mat('lcd', '#9fe0e8', .3, 0, '#6fb6c4')
def pipe(a, b, r, m, seg=6): return tube([a, b], r, m, seg, 1)
def text(t, at, size, m, rz=0, font='PatrickHand-Regular.ttf', ex=.002):
    cu = bpy.data.curves.new('t', 'FONT'); cu.font = bpy.data.fonts.load('/w/tools/blender/fonts/' + font, check_existing=True); cu.body = t; cu.size = size; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.resolution_u = 1; cu.extrude = ex
    o = bpy.data.objects.new('t', cu); s.collection.objects.link(o); o.matrix_world = Matrix.Translation(at) @ Euler((math.pi / 2, 0, rz)).to_matrix().to_4x4(); select([o]); bpy.ops.object.convert(target='MESH'); return add(bpy.context.active_object, m, 0)
def sheet(pts, m):
    me = bpy.data.meshes.new('q'); bm = bmesh.new(); bm.faces.new([bm.verts.new(p) for p in pts]); bm.to_mesh(me); o = bpy.data.objects.new('q', me); s.collection.objects.link(o); return add(o, m, 0)
D = lambda n, **k: done(n, 'details', **k)
# ---- Cluj Bike: a steel beam for five bikes, the info pillar with its solar panel
box((0, 0, .74), (3.1, .19, .2), INOX, .03); [box((x, .02, .33), (.16, .24, .66), INOX, .015) for x in (-1.15, 1.15)]
for i in range(5): x = -1.24 + i * .62; box((x, -.1, .70), (.07, .025, .1), STEEL, .005); box((x, -.02, .846), (.17, .1, .006), WHITE, .002); box((x, -.02, .851), (.09, .03, .004), SKYB, 0)
D('dock'); box((0, 0, .35), (.6, .2, .7), INOX, .02); box((0, 0, 1.55), (.62, .16, 1.75), DARKM, .02)
for y, rz in ((-.083, 0), (.083, math.pi)): k = -1 if rz else 1; box((0, y, 1.62), (.5, .006, .95), POST_, 0); box((0, y * 1.01, 2.22), (.5, .008, .2), WHITE, 0); text('ClujBike', (0, y * 1.09, 2.22), .13, DARKM, rz, 'CaveatBrush-Regular.ttf'); box((-.08 * k, y * 1.02, 1.45), (.3, .006, .32), POST2, 0); cyl((.12 * k, y * 1.02 + (.004 * -k), 1.85), .09, .006, YL, 12, rot=(math.pi / 2, 0, 0)); box((0, y * 1.02, .98), (.34, .008, .18), LCDX, 0)
pipe((0, 0, 2.42), (0, 0, 2.7), .03, INOX); box((0, 0, 2.75), (1.0, .55, .03), PAN, .004, (.32, 0, 0)); D('dock_totem')
# ---- playground
for x in (-1.7, 1.7): pipe((x, -.8, 0), (x, 0, 2.3), .045, RD); pipe((x, .8, 0), (x, 0, 2.3), .045, RD)
pipe((-1.75, 0, 2.3), (1.75, 0, 2.3), .05, YL)
for x, a in ((-.8, .25), (.8, -.12)): y, z = 1.75 * math.sin(a), 2.3 - 1.75 * math.cos(a); [pipe((x + d, 0, 2.27), (x + d, y, z), .008, STEEL, 4) for d in (-.2, .2)]; box((x, y, z), (.46, .2, .035), RUBB, .01, (-a, 0, 0))
D('pg_swing')
for x in (-.5, .5): [box((x, y, 1.35), (.1, .1, 2.7), WD, .01) for y in (-.5, .5)]
box((0, 0, 1.25), (1.15, 1.15, .07), WD, .01); [box((x, 0, 1.6), (.04, 1.0, .55), GN, .01) for x in (-.52, .52)]; lathe([(1.0, 2.62), (.03, 3.35)], RD, 4, rotz=math.pi / 4, smooth=0); lathe([(.95, 2.58), (1.0, 2.62)], RD, 4, rotz=math.pi / 4, smooth=0)
for i in range(11): t0, t1 = i / 11, (i + 1) / 11; f = lambda t: (-.55 - 2.1 * t, 1.27 - 1.05 * (t ** .9) + (.12 if t > .93 else 0) * (t - .93)); a, b = f(t0), f(t1); sheet([(-.24, a[0], a[1]), (.24, a[0], a[1]), (.24, b[0], b[1]), (-.24, b[0], b[1])], YL); [sheet([(x, a[0], a[1]), (x, b[0], b[1]), (x, b[0], b[1] + .16), (x, a[0], a[1] + .16)], YL) for x in (-.24, .24)]
for i in range(5): box((0, .62 + i * .16, 1.08 - i * .24), (.7, .06, .05), WD, .005)
[pipe((x, .55, 1.25), (x, 1.4, .02), .035, WD) for x in (-.36, .36)]; pipe((0, -2.6, 0), (0, -2.6, .2), .04, STEEL); D('pg_slide')
box((0, 0, .5), (.16, 3.0, .07), YL, .01, (.13, 0, 0)); lathe([(.12, 0), (.1, .45)], RD, 8); [box((0, y, .55 + y * .13), (.34, .32, .05), RD, .01) for y in (-1.25, 1.25)]; [pipe((-.2, y, .78 + y * .13), (.2, y, .78 + y * .13), .02, STEEL) for y in (-1.02, 1.02)]; D('pg_seesaw')
[lathe([(.1, .04 + i * .06), (.12, .07 + i * .06), (.1, .1 + i * .06)], STEEL, 10) for i in range(6)]; ball((0, 0, .66), .3, GN, (.55, 1.15, .8), 2); ball((0, -.42, .92), .16, GN, (.8, 1, 1), 2); pipe((-.24, -.24, .84), (.24, -.24, .84), .02, YL); box((0, .12, .92), (.24, .3, .05), RD, .02); [ball((x, -.52, .98), .025, WHITE, sub=1) for x in (-.07, .07)]; D('pg_spring')
# ---- sports
def frame(w, h, d, m): [pipe((x, 0, 0), (x, 0, h), .05, m, 8) for x in (-w / 2, w / 2)]; pipe((-w / 2, 0, h), (w / 2, 0, h), .05, m, 8); [pipe((x, 0, h), (x, d * .35, h), .025, m) for x in (-w / 2, w / 2)]; [pipe((x, d * .35, h), (x, d, 0), .025, m) for x in (-w / 2, w / 2)]; pipe((-w / 2, d, 0), (w / 2, d, 0), .025, m)
frame(3, 2, 1, WHITE)
for i in range(11): x = -1.5 + i * .3; pipe((x, .35, 2), (x, 1, 0), .006, NET, 3)
for i in range(7): t = i / 7; pipe((-1.5, .35 + .65 * t, 2 - 2 * t), (1.5, .35 + .65 * t, 2 - 2 * t), .006, NET, 3)
D('goal'); pipe((0, .9, 0), (0, .9, 3.2), .07, DARKM, 8); pipe((0, .9, 3.2), (0, .1, 3.35), .05, DARKM); box((0, .04, 3.35), (1.7, .04, 1.05), WHITE, .01); [box((x, .015, z), (w, .01, h), RD, 0) for x, z, w, h in ((-.29, 3.2, .05, .45), (.29, 3.2, .05, .45), (0, 3.42, .6, .05), (0, 2.98, .6, .05))]
bpy.ops.mesh.primitive_torus_add(major_radius=.23, minor_radius=.014, major_segments=16, minor_segments=5, location=(0, -.27, 3.05)); add(bpy.context.active_object, OR); [pipe((.22 * math.cos(a), -.27 + .22 * math.sin(a), 3.04), (.14 * math.cos(a + .3), -.27 + .14 * math.sin(a + .3), 2.65), .004, NET, 3) for a in [i / 10 * math.tau for i in range(10)]]; D('hoop')
[pipe((x, 0, 0), (x, 0, 1.07), .045, GREEN, 8) for x in (-6.2, 6.2)]; box((0, 0, .98), (12.4, .02, .07), WHITE, 0); [pipe((-6.2, 0, .12 + i * .2), (6.2, 0, .1 + i * .2), .004, DARKM, 3) for i in range(5)]; [pipe((-6.2 + i * .4, 0, .06), (-6.2 + i * .4, 0, .96), .003, DARKM, 3) for i in range(32)]; D('tennis_net')
# ---- waste: wheeled 1.1 m3 container and recycling bell (the game gives the colour)
box((0, 0, .72), (1.3, .95, .95), PNT, .04); box((0, .02, 1.26), (1.36, 1.02, .16), PNT, .05); [box((x, 0, .95), (.05, .5, .06), STEEL, .01) for x in (-.7, .7)]; [cyl((x, y, 0), .09, .05, RUBB, 10, rot=(0, math.pi / 2, 0)) for x in (-.5, .5) for y in (-.36, .36)]; [box((x, -.485, .72), (.04, .02, .8), PNT, 0) for x in (-.4, 0, .4)]; D('bin_euro')
lathe([(.62, 0), (.68, .1), (.74, .75), (.66, 1.25), (.42, 1.58), (.1, 1.68)], PNT, 16); [cyl((0, y, 1.12), .11, .06, DARKM, 12, rot=(math.pi / 2, 0, 0)) for y in (-.68, .7)]; pipe((-.12, 0, 1.68), (.12, 0, 1.78), .02, STEEL); D('bin_bell')
# ---- parcel lockers, charger, kiosk, hydrant, drinking fountain, picnic table
box((0, 0, 1.05), (3.3, .6, 2.1), DARKM, .02); box((0, -.05, 2.2), (3.5, .85, .06), DARKM, .01)
for c in range(6):
    z = .1
    for h_ in rng.sample([.16, .16, .16, .3, .3, .42, .42], 7): box((-1.37 + c * .55 + (.0 if c < 3 else 0), -.303, z + h_ / 2), (.5, .02, h_ - .02), YL if c % 5 else WHITE, .004) if z + h_ < 2.05 and c != 3 else None; z += h_
box((.28, -.305, 1.3), (.44, .02, .5), PAN, .005); box((.28, -.318, 1.38), (.3, .006, .2), LCDX, 0); D('locker')
box((0, 0, .8), (.34, .24, 1.6), WHITE, .03); box((0, -.122, 1.3), (.2, .01, .16), LCDX, 0); box((0, -.123, .95), (.22, .01, .3), GN, .005); tube([(.17, 0, 1.1), (.34, -.1, .5), (.2, -.16, .8)], .018, BLACK, 6); D('charger')
box((0, 0, 1.25), (2.4, 1.9, 2.5), PNT, .03); box((0, -.02, 2.58), (2.8, 2.4, .14), DARKM, .02); box((0, -.955, 1.65), (2.0, .03, 1.1), PAN, 0); [box((-.85 + i * .34, -.975, 1.35 + j * .34), (.26, .012, .28), [POST_, POST2, POST3, WHITE][(i * 3 + j) % 4], 0) for i in range(6) for j in range(3)]; box((0, -1.1, 1.05), (2.1, .3, .04), INOX, .005); sheet([(-1.15, -.95, 2.35), (1.15, -.95, 2.35), (1.15, -1.55, 2.1), (-1.15, -1.55, 2.1)], CLOTH); D('kiosk')
lathe([(.14, 0), (.14, .05), (.1, .08), (.095, .62), (.12, .66), (.11, .78), (.05, .86)], RD, 12); [cyl((x, 0, .52), .05, .08, RD, 8, rot=(0, math.pi / 2, 0)) for x in (-.13, .13)]; D('hydrant')
lathe([(.2, 0), (.2, .06), (.13, .1), (.11, .85), (.16, .92), (.16, .98), (.06, 1.16)], IRON, 10); tube([(0, -.1, .74), (0, -.24, .76), (0, -.27, .66)], .02, STEEL, 6); lathe([(.2, .0), (.24, .16), (.2, .16), (.17, .06)], IRON, 10, (0, -.32, 0)); D('cismea')
box((0, 0, .74), (1.7, .72, .06), WD, .01); [box((0, y, .44), (1.7, .28, .05), WD, .01) for y in (-.62, .62)]; [pipe((x, y * .75, 0), (x, -y * .3, .72), .035, DARKM) for x in (-.6, .6) for y in (-.8, .8)]; D('picnic')
lathe([(2.6, 0), (2.6, .45), (2.75, .48), (2.75, .58), (2.35, .58), (2.3, .4), (.02, .4)], CONC, 20); cyl((0, 0, .44), 2.32, .02, WAT, 20); lathe([(.3, .4), (.22, .9), (1.0, 1.15), (1.05, 1.22), (.1, 1.2)], STONE, 14); [tube([(.0, 0, 1.3), (.5 * math.cos(a), .5 * math.sin(a), 1.95), (1.25 * math.cos(a), 1.25 * math.sin(a), .5)], .018, WAT, 4, 4) for a in [i / 9 * math.tau for i in range(9)]]; tube([(0, 0, 1.2), (0, 0, 2.5)], .03, WAT, 5, 1); D('fountain')
# ---- fuel station
[box((x, 0, .1), (.9, 1.6, .2), CONC, .02) for x in (0,)]; box((0, 0, 1.0), (.55, .9, 1.7), WHITE, .03); box((0, 0, 1.95), (.6, .95, .3), RD, .02); [box((sx, 0, 1.45), (.012, .5, .34), LCDX, 0) for sx in (-.281, .281)]; [tube([(sx * .28, .3 * sy, 1.1), (sx * .5, .3 * sy, .5), (sx * .3, .36 * sy, .9)], .022, BLACK, 6) for sx in (-1, 1) for sy in (-1, 1)]; D('pump')
box((0, 0, 5.0), (14, 9, .7), WHITE, .05); box((0, 0, 4.86), (14.1, 9.1, .22), RD, .02); [box((x, y, 2.35), (.4, .4, 4.7), INOX, .02) for x in (-4.6, 4.6) for y in (-1.8, 1.8)]; [box((x, y, 4.64), (1.2, .5, .02), LED, 0) for x in (-4.5, 0, 4.5) for y in (-2.4, 2.4)]; D('fuel_roof')
# ---- power line tower
H = 27; W = lambda z: 2.6 * (1 - z / 21) + .42 if z < 19 else .62 - (z - 19) * .035
Zs = [0, 4, 7.6, 10.8, 13.6, 16, 18, 20, 22, 24, 25.6]
for z0, z1 in zip(Zs, Zs[1:]):
    a, b = W(z0), W(z1); C0 = [(-a, -a), (a, -a), (a, a), (-a, a)]; C1 = [(-b, -b), (b, -b), (b, b), (-b, b)]
    for i in range(4): j = (i + 1) % 4; pipe((*C0[i], z0), (*C1[i], z1), .07, GAL, 4); pipe((*C0[i], z0), (*C1[j], z1), .035, GAL, 3); pipe((*C0[j], z0), (*C1[i], z1), .035, GAL, 3); pipe((*C1[i], z1), (*C1[j], z1), .035, GAL, 3)
pipe((0, 0, 25.6), (0, 0, H), .06, GAL, 4)
for z, w in ((18, 4.4), (21.4, 5.2), (24.4, 3.6)):
    for sx in (-1, 1): [pipe((sx * W(z), y, z), (sx * w, 0, z), .05, GAL, 4) for y in (-.4, .4)]; pipe((0, 0, z + 1.1), (sx * w, 0, z), .035, GAL, 3); cyl((sx * w, 0, z - 1.3), .07, 1.3, mat('ins', '#5b3a2c', .3), 6)
D('pylon'); lathe([(.17, 0), (.1, 8.4)], CONC, 8); box((0, 0, 8.0), (1.8, .09, .09), GAL, 0); [cyl((x, 0, 8.05), .04, .16, WHITE, 6) for x in (-.8, 0, .8)]; D('power_pole')
# ---- signs, gate, mirror, billboard, column
def post(h=2.5): lathe([(.03, 0), (.03, h)], GAL, 6)
def ngon(n, r, z, y, m, rz=0, th=.012): cyl((0, y, z), r, th, m, n, rot=(math.pi / 2, 0, 0)); o = CUR[-1]; o.matrix_world = Matrix.Translation((0, y, z)) @ Matrix.Rotation(rz, 4, 'Y') @ Matrix.Translation((0, -y, -z)) @ o.matrix_world; select([o]); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
post(); ngon(8, .36, 2.35, -.03, WHITE, math.pi / 8); ngon(8, .335, 2.35, -.038, mat('stopr', '#c21f1f', .5), math.pi / 8); text('STOP', (0, -.052, 2.35), .24, WHITE); D('sign_stop')
post(); shape([(-.4, 2.6), (.4, 2.6), (0, 1.92)], .01, RD, at=(0, -.03, 0), bev=.001); shape([(-.27, 2.525), (.27, 2.525), (0, 2.065)], .006, WHITE, at=(0, -.042, 0), bev=.001); D('sign_yield')
post(); box((0, -.03, 2.3), (.5, .012, .5), BL, .01); text('P', (0, -.045, 2.3), .5, WHITE); D('sign_parking')
post(2.7); cyl((0, -.03, 2.45), .3, .012, RD, 20, rot=(math.pi / 2, 0, 0)); cyl((0, -.038, 2.45), .235, .012, WHITE, 20, rot=(math.pi / 2, 0, 0)); text('30', (0, -.052, 2.45), .27, BLACK); D('sign_30')
post(2.3); cyl((0, -.06, 2.2), .36, .05, OR, 18, rot=(math.pi / 2, 0, 0)); cyl((0, -.09, 2.2), .31, .02, INOX, 18, rot=(math.pi / 2, 0, 0)); D('mirror')
box((0, 0, .55), (.32, .32, 1.1), YL, .03); box((2.0, -.02, .98), (3.7, .05, .09), WHITE, .01); [box((.75 + i * .8, -.022, .98), (.38, .054, .094), RD, 0) for i in range(4)]; D('lift_gate')
[pipe((x, .1, 0), (x, .1, 2.6), .1, GAL, 8) for x in (-1.8, 1.8)]; box((0, 0, 3.8), (6.1, .2, 3.1), DARKM, .02)
for y, k in ((-.11, 1), (.11, -1)): box((0, y, 3.8), (5.9, .01, 2.9), POST_, 0); sheet([(-2.95 * k, y * 1.09, 2.36), (2.95 * k, y * 1.09, 2.36), (2.95 * k, y * 1.09, 3.3), (1.1 * k, y * 1.09, 4.1), (-.3 * k, y * 1.09, 3.2), (-1.6 * k, y * 1.09, 3.9), (-2.95 * k, y * 1.09, 3.1)], LF2); cyl((1.7 * k, y * 1.1, 4.55), .42, .008, YL, 18, rot=(math.pi / 2, 0, 0)); text('Pedalează!', (-1.2 * k, y * 1.14, 4.65), .85, WHITE, 0 if k > 0 else math.pi, 'CaveatBrush-Regular.ttf')
D('billboard'); lathe([(.72, 0), (.72, .25), (.62, .3), (.62, 2.9), (.78, 2.95), (.78, 3.1), (.1, 3.55)], GREEN, 18); [box((.625 * math.cos(a), .625 * math.sin(a), 1.65), (.01, .55, 1.9 if i % 2 else 1.4), [POST_, POST2, POST3, WHITE][i % 4], 0, (0, 0, a)) for i, a in enumerate([i / 7 * math.tau for i in range(7)])]; D('ad_column')
# ---- courtyards: carpet frame, bushes, flower bed; roof huts and dishes
[pipe((x, y, 0), (x, y * .2, 1.9), .035, BL, 6) for x in (-1.1, 1.1) for y in (-.45, .45)]; [pipe((-1.15, y, z), (1.15, y, z), .035, BL, 6) for y, z in ((-.09, 1.9), (.09, 1.9), (-.3, .9))]; D('carpet_frame')
LFS = [mat('lf4', '#6b9440', .8), mat('lf5', '#7fa64c', .8), LF2, LF2, LF1]
def bush(name, n, r, h, seed_, leaves):
    """Near: a dark core with a coat of leaves (folded diamonds, two triangles each). Far: only the round shapes, as bright as the leaves."""
    for far in (0, 1):
        rng.seed(seed_); B = [((math.cos(i * 2.4) * r * .62 * math.sqrt(i / n) + rng.gauss(0, r * .05), math.sin(i * 2.4) * r * .62 * math.sqrt(i / n) + rng.gauss(0, r * .05), h * (.2 + .46 * (1 - i / n) + rng.uniform(-.04, .06))), r * rng.uniform(.4, .5)) for i in range(n)]
        for c, q in B: ball(c, q * (.98 if far else .86), rng.choice([LF1, LF2, LF2]) if far else LF1, (1, 1, .95), 1)
        if not far:
            bms = {m: bmesh.new() for m in LFS}
            for _ in range(leaves):
                c, q = rng.choice(B); d = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(.25, 1))).normalized(); P = Vector(c) + Vector((d.x, d.y, d.z * .9)) * q * rng.uniform(.9, 1.12)
                if P.z < .04 or any((P - Vector(c2)).length < q2 * .8 for c2, q2 in B if c2 != c): continue
                n_ = (d + Vector([rng.gauss(0, .5) for _ in 'xyz'])).normalized(); u = n_.orthogonal().normalized(); u.rotate(Matrix.Rotation(rng.uniform(0, 6.28), 3, n_)); v = n_.cross(u); L, W = rng.uniform(.1, .17), rng.uniform(.042, .068); bm = bms[rng.choice(LFS)]
                a, b, e, f = (bm.verts.new(P + w) for w in (u * -L * .5, v * W + n_ * .012, u * L * .6 - n_ * .015, v * -W + n_ * .012)); bm.faces.new((a, f, e)); bm.faces.new((a, e, b))
            for m, bm in bms.items(): me = bpy.data.meshes.new('leaf'); bm.to_mesh(me); o = bpy.data.objects.new('leaf', me); s.collection.objects.link(o); add(o, m, 0)
        D(name + '_far' * far, ao=.5)
bush('bush_a', 11, .85, 1.0, 5, 1500); bush('bush_b', 11, .6, 1.75, 9, 1500)
rng.seed(3); lathe([(1.1, 0), (1.1, .1), (.95, .14), (.02, .16)], mat('soil', '#4c3a2a', .95), 14); [ball((r_ * math.cos(a), r_ * math.sin(a), .2 + rng.uniform(0, .08)), rng.uniform(.05, .09), rng.choice([RD, YL, WHITE, POST3, LF2, LF2]), (1, 1, .9), 1) for r_, a in [(rng.uniform(.1, .95), rng.uniform(0, 6.28)) for _ in range(44)]]; D('flowers')
box((0, 0, 1.2), (3.6, 2.6, 2.4), CONC, .03); box((0, 0, 2.46), (3.9, 2.9, .14), mat('bitum', '#5c5c5a', .95), .02); box((.8, -1.31, 1.0), (.85, .04, 1.95), DARKM, 0); D('roof_hut')
[cyl((x, 0, 0), .16, .8, GAL, 8) for x in (-.4, 0, .4)]; [lathe([(.24, .82), (.04, 1.0)], GAL, 8, (x, 0, 0)) for x in (-.4, 0, .4)]; box((0, 0, .12), (1.3, .5, .24), CONC, .01); D('roof_vents')
# ---- finish
import json
for o in DONE: o.hide_render = False
for o in DONE:
    for x in DONE: x.hide_render = x is not o
    vpbr([o], ao=o['ao'], samples=64, ground=o.name not in ('dish',), smooth=1)
for o in DONE: o.hide_render = False
out = list(DONE)
for o in DONE:
    t = tris([o]); lim = {'pylon': 700, 'bush_a': 150, 'bush_b': 130, 'fuel_roof': 200, 'dock': 120, 'dock_totem': 140}.get(o.name, 180)
    if 'bush' in o.name: continue
    if t > lim * 1.5: out.append(lod(o, lim))
export(out, '/w/build/models/details.glb'); print({o.name: tris([o]) for o in DONE})
for o in out[len(DONE):]: o.hide_render = True
m = bpy.data.materials['vpbr']; nt = m.node_tree; b = nt.nodes['Principled BSDF']; vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'Color'; nt.links.new(vc.outputs[0], b.inputs['Base Color'])
x = y = 0; big = ('pylon', 'fuel_roof', 'billboard', 'tennis_net')
for o in DONE:
    if o.name in big: o.hide_render = True; continue
    w = max(1.0, o.dimensions.x); 
    if x + w > 30: x = 0; y -= 5.2
    o.location = (x + w / 2, y, 0); x += w + .7
studio((15, y / 2, 1.2), 36, 0, 28, 38, (2200, 1300)); shoot('/w/build/details.jpg')
