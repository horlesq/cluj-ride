# Public transport and more traffic (2026-12-23): articulated bus (two halves), trolley poles, tram (cab and middle section), box truck, scooter with rider, bus stop sign,
# and things that stop you: railing panel, concrete barrier, bollards. Same rules as cars.py. Exports build/models/fleet.glb (<name>, <name>_far).
import sys; sys.path.insert(0, '/w/tools/blender')
exec(open('/w/tools/blender/cars.py').read().split('# ---- city bus (12 m)')[0].split('\ndef car(')[0])
src = open('/w/tools/blender/cars.py').read()
def grab(name):      # helper functions of cars.py that come after car()
    i = src.index(f'\ndef {name}('); j = src.index('\n', i + 1)
    while j < len(src) - 1 and (src[j + 1] in ' \t\n#' ): j = src.index('\n', j + 1)
    return src[i:j]
for n_ in ('wheel', 'plate', 'mirror', 'finish'):
    if n_ not in globals(): exec(grab(n_))
psrc = open('/w/tools/blender/props.py').read()
def pgrab(n):
    i = psrc.index(f'\ndef {n}('); j = psrc.index('\n', i + 1)
    while j < len(psrc) - 1 and psrc[j + 1] in ' \t': j = psrc.index('\n', j + 1)
    return psrc[i:j]
CUR = PARTS      # props.py collects its parts in CUR
for n_ in ('add', 'tube', 'cyl', 'lathe', 'ball'):
    if n_ not in globals() and f'\ndef {n_}(' in psrc: exec(pgrab(n_))
_finish = finish
def finish(n):
    global CUR
    r = _finish(n); CUR = PARTS; return r
CUR = PARTS
OUT = []; GAL = mat('gal', '#8f9497', .4, .7); CONC = mat('conc', '#a9a69f', .9); RUB = mat('rub', '#1d1e20', .85); BLU = mat('blu', '#1c4fa3', .45); REDW = mat('redw', '#c8352b', .5); SKIN = mat('skin', '#e3b698', .6); CLO = mat('clo', '#24303f', .8); BAG = mat('bag', '#19a38a', .55); INT = mat('int', '#3a3f45', .8)
def body(L, W, H, f, b, nose=0, tail=0, z=.3):
    w = W / 2; st = []
    if nose: st += [(f, w * .62, w * .66, w * .64, w * .52, z + .14, 1.05, H - .55), (f + nose * .35, w * .86, w * .89, w * .88, w * .76, z + .06, 1.05, H - .2), (f + nose, w * .985, w, w * .995, w * .92, z, 1.05, H)]
    else: st += [(f, w * .9, w * .93, w * .93, w * .86, z + .04, 1.05, H - .22), (f + .1, w * .97, w * .985, w * .98, w * .9, z, 1.05, H - .06), (f + .5, w * .985, w, w * .995, w * .92, z, 1.05, H)]
    st += [((f + b) / 2, w * .985, w, w * .995, w * .92, z, 1.05, H)]
    st += [(b - .3, w * .985, w, w * .995, w * .92, z, 1.05, H), (b, w * .95, w * .97, w * .96, w * .88, z + .06, 1.05, H - .1)] if not tail else [(b - tail, w * .985, w, w * .995, w * .92, z, 1.05, H), (b, w * .62, w * .66, w * .64, w * .52, z + .14, 1.05, H - .55)]
    return loft(st, crease_roof=.7)
def doors_(D, w):
    for a, d in D:
        box((-w - .004, (a + d) / 2, 1.38), (.03, d - a, 2.05), BLACK, .008)
        for q in ((a + (d - a) * .27), (a + (d - a) * .73)): box((-w - .014, q, 1.42), (.03, (d - a) * .4, 1.75), GLASS, .006)
def lamps(c, w, f=True, b=True):
    for sg in (1, -1):
        X = lambda p: [(sg * x, z) for x, z in p]
        if f: c.region('front', X([(w * .52, .56), (w * .88, .56), (w * .88, .76), (w * .58, .76)]), HEAD, .01, nmin=.2)
        if b: c.region('back', X([(w * .74, .7), (w * .9, .7), (w * .9, 1.2), (w * .74, 1.2)]), TAIL, .008, nmin=.3)
def pillars(Y, w): [box((sg * w * .985, y, 1.77), (.03, .06, 1.38), BLACK, .005) for y in Y for sg in (1, -1)]
# ---- articulated bus: origin of the front half = its middle axle pair, of the rear half = the joint
def abus():
    W, H, w = 2.55, 3.1, 1.275; f, b = -5.2, 5.0; o = body(b - f, W, H, f, b); c = Cut(o)
    c.region('front', [(-w * .9, .98), (w * .9, .98), (w * .87, 2.5), (-w * .87, 2.5)], GLASS, nmin=.3); c.region('front', [(-w * .82, 2.56), (w * .82, 2.56), (w * .8, 2.86), (-w * .8, 2.86)], DISP, nmin=.25); c.region('side', [(f + .3, 1.08), (b - .25, 1.08), (b - .25, 2.45), (f + .3, 2.45)], GLASS, .01); lamps(c, w, b=False)
    PARTS.append(c.arches((-2.5, 3.45), .56, .48)); [wheel(sg * (w - .17), y, .48, .28, 8, True) for y in (-2.5, 3.45) for sg in (1, -1)]; pillars((-3.3, -1.9, -.6, .8, 2.1, 4.1), w); doors_([(-4.75, -3.5), (-.4, .9)], w); box((0, f + .1, 2.71), (1.3, .02, .14), LED, 0); box((0, -1.5, H + .1), (1.7, 3.2, .24), WHITE, .08); box((0, 0, .32), (2.2, 9.4, .08), WELL, 0)
    for sg in (1, -1): box((sg * (w + .16), f - .06, 2.15), (.2, .12, .42), BLACK, .04); box((sg * (w + .06), f + .02, 2.38), (.24, .04, .04), BLACK, .01)
    box((0, f - .02, .66), (.52, .012, .11), PLATE, .003); OUT.append(finish('abus_a'))
    f, b = .55, 7.3; o = body(b - f, W, H, f, b); c = Cut(o); c.region('side', [(f + .25, 1.08), (b - .5, 1.08), (b - .5, 2.45), (f + .25, 2.45)], GLASS, .01); c.region('back', [(-w * .82, 1.5), (w * .82, 1.5), (w * .8, 2.45), (-w * .8, 2.45)], GLASS, nmin=.3); lamps(c, w, f=False); PARTS.append(c.arches((3.9,), .56, .48)); [wheel(sg * (w - .17), 3.9, .48, .28, 8, True) for sg in (1, -1)]; pillars((1.6, 2.9, 4.7, 6.0), w); doors_([(1.3, 2.6), (5.1, 6.4)], w); box((0, 4.4, H + .09), (1.6, 3.4, .22), WHITE, .07); box((0, 3.9, .32), (2.2, 6.4, .08), WELL, 0)
    for i in range(9): box((0, -.52 + i * .13, 1.72), (2.36 if i % 2 else 2.2, .1, 2.62), RUB, .02)      # the bellows
    box((0, b + .01, .5), (.52, .012, .11), PLATE, .003); OUT.append(finish('abus_b'))
abus()
def poles():      # trolley poles, from the roof (3.1 m) back and up to the wires at 5.4 m
    box((0, 0, 3.32), (1.0, .9, .2), RUB, .04); [tube([(x, -.1, 3.4), (x * 1.0, 5.6, 5.36)], .028, RUB, 5) for x in (-.3, .3)]; [box((x, 5.62, 5.38), (.07, .22, .08), GAL, .01) for x in (-.3, .3)]; OUT.append(finish('poles'))
poles()
def tram():
    W, H, w = 2.4, 3.35, 1.2; f, b = -4.6, 4.2; o = body(b - f, W, H, f, b, nose=1.5, z=.24); c = Cut(o)
    c.region('front', [(-w * .8, 1.12), (w * .8, 1.12), (w * .7, 2.72), (-w * .7, 2.72)], GLASS, nmin=.2); c.region('side', [(f + 1.35, 1.12), (b - .2, 1.12), (b - .2, 2.58), (f + 1.35, 2.58)], GLASS, .01); lamps(c, w * .8, b=False); pillars((-2.2, -.9, .4, 1.8, 3.2), w); doors_([(-2.05, -.75), (1.9, 3.2)], w); box((0, f + .36, 2.9), (1.1, .04, .2), DISP, .01); box((0, f + .335, 2.9), (.95, .02, .13), LED, 0); box((0, .4, H + .12), (1.7, 5, .26), WHITE, .08); [box((sg * w * .93, 0, .3), (.1, 7.4, .4), BLACK, .03) for sg in (1, -1)]; box((0, 0, .3), (1.6, 7, .2), WELL, 0)
    [cyl((sg * .72, y, .33), .33, .1, RIM, 14, rot=(0, math.pi / 2, 0)) for y in (-2.6, 2.6) for sg in (1, -1)]; [box((0, 4.28 + i * .13, 1.75), (2.2 if i % 2 else 2.05, .1, 2.8), RUB, .02) for i in range(4)]; PARTS.insert(0, c.arches((), .3, .3)); OUT.append(finish('tram_a'))
    f, b = -3.6, 3.6; o = body(b - f, W, H, f, b, z=.24); c = Cut(o); c.region('side', [(f + .2, 1.12), (b - .2, 1.12), (b - .2, 2.58), (f + .2, 2.58)], GLASS, .01); pillars((-2.4, -1.0, 1.0, 2.4), w); doors_([(-.75, .75)], w); [box((sg * w * .93, 0, .3), (.1, 6.4, .4), BLACK, .03) for sg in (1, -1)]; [cyl((sg * .72, y, .33), .33, .1, RIM, 14, rot=(0, math.pi / 2, 0)) for y in (-.95, .95) for sg in (1, -1)]
    box((0, 1.8, H + .1), (1.7, 2.6, .24), WHITE, .08); box((0, -1.6, H + .06), (1.3, 1.5, .12), GAL, .02); [tube([(x, -2.2, H + .1), (x * .7, -.8, H + 1.0), (x * .5, -2.0, 5.42)], .022, REDW, 5) for x in (-.5, .5)]; box((0, -2.0, 5.44), (1.5, .3, .05), GAL, .01); PARTS.insert(0, c.arches((), .3, .3)); OUT.append(finish('tram_b'))
tram()
def truck():
    W, w = 2.4, 1.2; box((0, 1.25, 2.02), (2.45, 5.2, 2.5), PT, .04); box((0, 3.86, 1.95), (2.2, .03, 2.2), WHITE, .01); box((0, 3.89, 1.95), (.03, .03, 2.2), SEAM, 0); o = body(1.9, 2.3, 2.6, -3.5, -1.55, z=.42); c = Cut(o); w2 = 1.15; c.region('front', [(-w2 * .88, 1.35), (w2 * .88, 1.35), (w2 * .82, 2.25), (-w2 * .82, 2.25)], GLASS, nmin=.3); c.region('side', [(-3.2, 1.35), (-2.1, 1.35), (-2.1, 2.2), (-3.0, 2.2)], GLASS, .01); lamps(c, w2, b=False); c.region('front', [(-w2 * .7, .85), (w2 * .7, .85), (w2 * .7, 1.15), (-w2 * .7, 1.15)], BLACK, .008, nmin=.2)
    box((0, .6, .72), (.9, 6.4, .18), WELL, 0); [wheel(sg * (w - .16), y, .44, .28, 8, True) for y in (-2.55, 2.3) for sg in (1, -1)]; [box((sg * .95, 3.8, .75), (.34, .04, .14), TAIL, .01) for sg in (1, -1)]; box((0, 3.8, .62), (.52, .012, .11), PLATE, .003); box((0, -3.52, .62), (.52, .012, .11), PLATE, .003); [box((sg * 1.3, -3.35, 1.9), (.16, .1, .42), BLACK, .03) for sg in (1, -1)]; [box((sg * 1.18, .2, .62), (.05, 2.6, .3), GAL, .01) for sg in (1, -1)]; PARTS.insert(0, c.arches((), .3, .3)); OUT.append(finish('truck'))
truck()
def ball_(at, r, m, sc=(1, 1, 1)): return ball(at, r, m, sc)
SPREAD = 0
exec(pgrab('figure').replace('-.42', '-SPREAD').replace(' .42', ' SPREAD')); JEANS = mat('jeans', '#2b3a55', .85); SHOE = mat('shoe', '#e8e6e0', .7); HAIR = mat('hair', '#2a1d14', .9); BEIGE = mat('beige', '#b9a684', .9)
def dress(o, top, legs, zfoot, helmet=0, skirt=0):      # clothes by height on the body
    me = o.data; me.materials.clear(); [me.materials.append(m) for m in (SKIN, top, legs, SHOE, HAIR)]; M = o.matrix_world; P_ = [M @ v.co for v in me.vertices]; z0, z1 = min(p.z for p in P_), max(p.z for p in P_); H = z1 - z0; hy = [p.y for p in P_ if p.z > z1 - .12 * H]; yb = sum(hy) / len(hy)
    for f in me.polygons:
        c = M @ f.center; t = (c.z - z0) / H; f.material_index = 4 if t > .955 or (t > .885 and c.y > yb + .015) else 0 if t > .855 else 1 if t > .5 else 3 if t < .055 else 0 if skirt and t < .3 else 2
        if .5 < t < .86 and c.y < yb - .3: f.material_index = 0      # hands
    return o
def escooter(n, who, top, legs, h):
    [wheel(0, y, .12, .05, 4, True) for y in (-.5, .5)]; box((0, 0, .15), (.16, .86, .045), BLACK, .02); tube([(0, -.5, .13), (0, -.46, .6), (0, -.4, 1.2)], .024, BAG if n == 'escooter' else GAL, 7); tube([(-.25, -.37, 1.22), (0, -.39, 1.22), (.25, -.37, 1.22)], .015, BLACK, 6); box((0, -.435, 1.14), (.05, .05, .07), HEAD, .01); box((0, .55, .24), (.09, .14, .02), BLACK, .005); box((0, .61, .22), (.05, .02, .03), TAIL, .005)
    dress(figure(who, top, h, (0, -.1, .17), 0, (1.12, 1.12), (0, -.16), (0, .12), (1.0, 1.0)), top, legs, .17, 0, n == 'escooterb'); OUT.append(finish(n))
def scooter():
    [wheel(0, y, .25, .11, 6, True) for y in (-.66, .62)]; tube([(0, -.66, .27), (0, -.5, .72), (0, -.42, 1.02)], .035, GAL, 7); tube([(-.3, -.36, 1.05), (0, -.42, 1.04), (.3, -.36, 1.05)], .018, BLACK, 6); box((0, -.47, .72), (.34, .1, .62), PT, .05); box((0, -.02, .34), (.3, .72, .09), PT, .03); box((0, .45, .58), (.32, .62, .4), PT, .09); box((0, .4, .82), (.28, .66, .1), BLACK, .04); box((0, -.55, .92), (.16, .06, .1), HEAD, .03); box((0, .78, .62), (.18, .04, .08), TAIL, .01); box((0, .74, 1.12), (.46, .42, .44), BAG, .04); box((0, .85, .42), (.18, .012, .13), PLATE, .003)
    global SPREAD; SPREAD = .16; r_ = dress(figure('andrei', CLO, 1.5, (0, .2, .34), 0, (1.02, 1.02), (1.35, 1.35), (1.45, 1.45), (.95, .95)), CLO, JEANS, .0, 1); SPREAD = 0; ball_((0, .13, 1.7), .155, BLACK, (1, 1.12, 1.0)); box((0, -.02, 1.69), (.22, .05, .12), GLASS, .03)
    OUT.append(finish('scooter'))
scooter(); escooter('escooter', 'mihai', PT, JEANS, 1.78); escooter('escooterb', 'elena', PT, BEIGE, 1.68)
# ---- street things
def stopsign():
    tube([(0, 0, 0), (0, 0, 2.75)], .035, GAL, 8); box((0, 0, 2.5), (.46, .04, .46), BLU, .01); [box((0, y, 2.52), (.3, .012, .2), WHITE, .02) for y in (-.024, .024)]; [box((0, y, 2.55), (.24, .012, .08), BLU, .005) for y in (-.03, .03)]; box((.0, 0, 1.45), (.36, .05, .56), GAL, .01); [box((0, y, 1.45), (.31, .01, .5), WHITE, .003) for y in (-.03, .03)]; OUT.append(finish('stop_sign'))
stopsign()
def railing():      # 2 m of pavement railing
    [box((x, 0, .52), (.05, .05, 1.06), PT, .006) for x in (-.98, .98)]; [box((0, 0, z), (1.95, .035, .04), PT, .004) for z in (1.0, .2)]; [box((-.84 + i * .14, 0, .6), (.018, .018, .8), PT, 0) for i in range(13)]; OUT.append(finish('railing'))
railing()
def barrier():
    me = bpy.data.meshes.new('j'); bm = bmesh.new(); pr = [(-.3, 0), (-.3, .08), (-.17, .3), (-.1, .84), (.1, .84), (.17, .3), (.3, .08), (.3, 0)]; A = [bm.verts.new((-1.0, y, z)) for y, z in pr]; B = [bm.verts.new((1.0, y, z)) for y, z in pr]; n = len(pr); [bm.faces.new((A[i], A[(i + 1) % n], B[(i + 1) % n], B[i])) for i in range(n)]; bm.faces.new(A[::-1]); bm.faces.new(B); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); o = bpy.data.objects.new('j', me); s.collection.objects.link(o); add(o, CONC, .015); [box((x, sg * .118, .72), (.3, .012, .1), REDW, 0) for x in (-.6, 0, .6) for sg in (1, -1)]; OUT.append(finish('barrier'))
barrier()
def post_(): lathe([(.0, 0), (.075, 0), (.075, .72), (.09, .74), (.09, .8), (.05, .9), (0, .92)], PT, 10) if 'lathe' in globals() else box((0, 0, .45), (.14, .14, .9), PT, .03); OUT.append(finish('stolp'))
post_()
vpbr(OUT, ao=.5, ground=True, smooth=4, samples=96)
LIM = dict(abus_a=8000, abus_b=6000, tram_a=8000, tram_b=6000, truck=5000, scooter=5200, escooter=4600, escooterb=4600)
for i, o in enumerate(list(OUT)):
    if o.name in LIM: n = lod(o, LIM[o.name], o.name + '_near'); nm = o.name; o.name = nm + '_src'; n.name = n.data.name = nm; OUT[i] = n
FAR = dict(abus_a=600, abus_b=450, tram_a=600, tram_b=450, truck=350, scooter=420, escooter=420, escooterb=420, stop_sign=60, railing=70, barrier=40, poles=60)
ALL = OUT + [lod(o, FAR[o.name]) for o in OUT if o.name in FAR]; export(ALL, '/w/build/models/fleet.glb'); print({o.name: tris([o]) for o in ALL})
m = bpy.data.materials['vpbr']; nt = m.node_tree; b = nt.nodes['Principled BSDF']; vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'Color'; nt.links.new(vc.outputs[0], b.inputs['Base Color'])
for o in bpy.data.objects:
    if o not in OUT: o.hide_render = True
P = dict(abus_a=(-6, 0, 0), abus_b=(-6, 5.6, 0), poles=(-6, 9, 0), tram_a=(-1, 0, 0), tram_b=(-1, 8.6, 0), truck=(3.2, 0, 0), scooter=(5.6, -2, 0), escooter=(6.6, -3.4, 0), escooterb=(7.6, -3.6, 0), stop_sign=(8.8, -2.6, 0), railing=(10.4, -2.4, 0), barrier=(10.4, -.6, 0), stolp=(12, -2, 0))
for o in OUT: o.location = P[o.name]
studio((6.6, -2.6, 1), 9.5, -28, 12, 44, (2000, 1000)); shoot('/w/build/fleet.jpg')
