# Monuments of Cluj-Napoca (2026-12-24), simplified from street photos: every one has a near version (up to 2,500 triangles) and a _far one (up to 150).
# Origin on the ground in the middle, front towards -Y, metres. Places, facing and photo ids: build/walk/monuments.json. Exports build/models/monuments.glb
# Usage: CPU=1 tools/bl.sh monuments.py [names]   (with names: only those, picture only, nothing exported)
import sys; sys.path.insert(0, '/w/tools/blender')
exec(open('/w/tools/blender/props.py').read().split('# ------------------------------------------------ street furniture')[0])
GRAN = mat('gran', '#b9b4aa', .85); GRAN2 = mat('gran2', '#a7a197', .88); TRAV = mat('trav', '#c3b49a', .9); TRAV2 = mat('trav2', '#ab9b82', .92); SLATE = mat('mslate', '#4c5054', .7, .1); LETT = mat('lett', '#3a3833', .8); MARB = mat('marb', '#dcd8cc', .85); RENDER = mat('render', '#cfccc3', .9); REDP = mat('redp', '#98352c', .85); SLIT = mat('slit', '#2b2a28', .8); BENCHR = mat('benchr', '#6a3430', .7)
D = lambda n, **k: done(n, 'monuments', **k); V = Vector; cos, sin, pi, tau = math.cos, math.sin, math.pi, math.tau
def loft(rings, m, smooth=35, cap=True):
    """Skin over rings with the same number of points."""
    me = bpy.data.meshes.new('o'); bm = bmesh.new(); R = [[bm.verts.new(p) for p in r] for r in rings]; n = len(R[0])
    for p, q in zip(R, R[1:]):
        for j in range(n): bm.faces.new((p[j], p[(j + 1) % n], q[(j + 1) % n], q[j]))
    if cap: bm.faces.new(R[0]); bm.faces.new(R[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); o = bpy.data.objects.new('o', me); s.collection.objects.link(o); return add(o, m, smooth)
def oval(prof, m, n=8, smooth=60, rot=0): return loft([[(dx + rx * cos(i / n * tau + rot), dy + ry * sin(i / n * tau + rot), z) for i in range(n)] for z, rx, ry, dx, dy in prof], m, smooth)      # z, half width, half depth, middle x, y
def limb(P, r, m, n=6, smooth=60):
    """Tapered arm or leg through the points."""
    P = [V(p) for p in P]; out = []; up = None
    for i, p in enumerate(P):
        t = ((P[min(i + 1, len(P) - 1)] - p).normalized() + (p - P[max(i - 1, 0)]).normalized()).normalized(); up = up or (V((1, 0, 0)) if abs(t.x) < .8 else V((0, 1, 0))); a = (up - t * up.dot(t)).normalized(); b = t.cross(a); out.append([p + (a * cos(k / n * tau) + b * sin(k / n * tau)) * r[i] for k in range(n)])
    return loft(out, m, smooth)
def flat(quads, m):
    """Loose quads: lettering and reliefs that need no thickness."""
    me = bpy.data.meshes.new('q'); bm = bmesh.new(); [bm.faces.new([bm.verts.new(p) for p in q]) for q in quads]; bm.to_mesh(me); o = bpy.data.objects.new('q', me); s.collection.objects.link(o); return add(o, m, 0)
def move(n0, M):
    for o in CUR[n0:]: o.data.transform(M); o.data.update()
def at_(p, rz=0, k=1): return Matrix.Translation(p) @ Matrix.Rotation(rz, 4, 'Z') @ Matrix.Scale(k, 4)
# letters made of bars on a 2 x 4 grid
FONT = dict(A='00-04 04-24 24-20 02-22', C='24-04 04-00 00-20', E='24-04 04-00 00-20 02-22', H='00-04 20-24 02-22', I='10-14', L='04-00 00-20', M='00-04 04-12 12-24 24-20', N='00-04 04-20 20-24', O='00-04 04-24 24-20 20-00', R='00-04 04-24 24-22 22-02 02-20', S='24-04 04-02 02-22 22-20 20-00', T='04-24 10-14', U='04-00 00-20 20-24', V='04-10 10-24', Z='04-24 24-00 00-20')
def text(w, h, z, y, m=LETT, x=0, t=.16):
    """One line of lettering in the plane y, middle x, foot z."""
    q = []; W = sum(.55 if c in 'I ' else 1 for c in w) * h * .78; X = x - W / 2
    for c in w:
        for st in FONT.get(c, '').split():
            a, b = [(X + int(p[0]) * h * .27 + (0 if c != 'I' else -h * .2), z + int(p[1]) * h / 4) for p in st.split('-')]; d = V((b[0] - a[0], b[1] - a[1])).normalized() * h * t / 2; e = V((-d.y, d.x)); q.append([(a[0] - d.x + e.x, y, a[1] - d.y + e.y), (a[0] - d.x - e.x, y, a[1] - d.y - e.y), (b[0] + d.x - e.x, y, b[1] + d.y - e.y), (b[0] + d.x + e.x, y, b[1] + d.y + e.y)])
        X += h * .78 * (.55 if c in 'I ' else 1)
    return flat(q, m)
def man(h, p, rz=0, m=BRONZE, hem=.55, arms=(((.36, -.02, 1.12), (.12, -.26, 1.02)), ((-.36, -.02, 1.12), (-.12, -.26, 1.02))), hat='fur', beard=True, q=8, step=.03, lean=0, belt=True, wide=1, cape=False):
    """Standing figure in a long coat, 1.8 units tall before scaling; arms = (elbow, hand) of his left (+X) and right."""
    n0 = len(CUR); w = wide
    for sx in (1, -1): limb([(sx * .11, 0, .78), (sx * .12, -.03 - step * sx, .42), (sx * .13, -step * sx, .07)], (.115, .09, .075), m, max(5, q - 2)); box((sx * .13, -.07 - step * sx, .045), (.12, .3, .09), m, 0)
    oval([(hem, .27 * w, .2, 0, 0), (.95, .215 * w, .155, 0, 0), (1.04, .2 * w, .145, 0, -.005), (1.3, .25 * w, .165, 0, 0), (1.45, .235 * w, .14, 0, .01), (1.53, .1, .09, 0, .01)], m, q + 2)
    if belt: oval([(.97, .23 * w, .172, 0, 0), (1.04, .222 * w, .167, 0, 0)], m, q + 2)
    for sx, (el, ha) in zip((1, -1), arms): limb([(sx * .235 * w, .01, 1.42), el, ha, V(ha) + (V(ha) - V(el)).normalized() * .1], (.085, .072, .055, .03), m, max(5, q - 2))
    oval([(1.5, .06, .07, 0, 0), (1.57, .08, .1, 0, -.015), (1.66, .095, .115, 0, -.01), (1.74, .085, .1, 0, 0), (1.79, .04, .05, 0, 0)], m, q)
    if beard: oval([(1.44, .03, .03, 0, -.13), (1.56, .07, .05, 0, -.085), (1.63, .075, .05, 0, -.07)], m, 5)
    if hat == 'fur': oval([(1.69, .118, .135, 0, 0), (1.8, .12, .13, 0, .005), (1.87, .07, .08, 0, .01)], m, q)
    if hat == 'helmet': oval([(1.68, .15, .17, 0, 0), (1.72, .12, .14, 0, 0), (1.82, .06, .07, 0, 0)], m, q)
    if cape: oval([(.2, .33, .13, 0, .17), (.8, .29, .12, 0, .14), (1.35, .25, .1, 0, .1), (1.5, .14, .08, 0, .06)], m, q)
    move(n0, at_(p, rz, h / 1.8) @ Matrix.Rotation(lean, 4, 'X'))
def farman(h, p, rz=0, m=BRONZE, w=1.0):
    n0 = len(CUR); loft([[(sx * a, sy * b, z) for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))] for z, a, b in ((0, .2, .15), (1.44, .28 * w, .16), (1.55, .09, .09), (1.86, .1, .11))], m, 60); move(n0, at_(p, rz, h / 1.8))
def hexa(a, b, k=1):
    """Six-sided outline, three broad faces (half width a) at distance b from the middle, one of them towards -Y."""
    P = []
    for i in range(3): t = i * tau / 3; P += [(k * (x * cos(t) + b * sin(t)), k * (x * sin(t) - b * cos(t))) for x in (-a, a)]
    return P
lift = lambda P, z: [(x, y, z) for x, y in P]
FAR = {}; NEAR = {}

# ---- Horea, Closca and Crisan: three-sided pillar of travertine blocks with wheel rosettes, a man on each side; Closca, with his name under him, looks to -Y
def horea():
    loft([lift(hexa(2.05, 3.6), -.6), lift(hexa(2.0, 3.55), 1.55), lift(hexa(2.07, 3.65), 1.56), lift(hexa(2.07, 3.65), 1.68)], TRAV); loft([lift(hexa(1.42, 2.5), 1.65), lift(hexa(1.4, 2.45), 2.2), lift(hexa(1.48, 2.55), 2.21), lift(hexa(1.48, 2.55), 2.3)], TRAV); text('CLOSCA', .3, 1.8, -2.505)
    a, b, h, r = .72, .82, 1.93, []
    for i in range(10): z = 2.3 + i * h; r += [lift(hexa(a, b), z + .05), lift(hexa(a, b), z + h - .05), lift(hexa(a, b, .93), z + h - .05), lift(hexa(a, b, .93), z + h + .05)]
    loft(r[:-2], TRAV, 20)
    for i in range(10):
        for k in range(3):
            if i == 0: continue
            z = 2.3 + (i + .5) * h; n0 = len(CUR); y = -b - .012; c = lambda r_, t: (r_ * cos(t), y, z + r_ * sin(t)); flat([[c(.52, j / 8 * tau), c(.52, (j + 1) / 8 * tau), c(.45, (j + 1) / 8 * tau), c(.45, j / 8 * tau)] for j in range(8)] + [[c(.45, t - .06), c(.45, t + .06), c(.45, t + pi - .06), c(.45, t + pi + .06)] for t in (.2, .2 + pi / 3, .2 + 2 * pi / 3)], TRAV2); move(n0, Matrix.Rotation(k * tau / 3, 4, 'Z'))
    R = lambda k, d: Matrix.Rotation(k * tau / 3, 4, 'Z') @ V((0, -d, 2.3)); H = 4.75
    man(H, R(0, 1.55), 0, q=7, arms=(((.4, .02, 1.12), (.1, -.27, .98)), ((-.4, .02, 1.12), (-.03, -.27, 1.08)))); n0 = len(CUR); limb([(-.02, -.3, 1.12), (.03, -.3, .02)], (.028, .02), BRONZE, 5); loft([[(x, y, z) for x, y in ((-.05, -.03), (.05, -.03), (.05, .03), (-.05, .03))] for x0, z in ((0, 1.02), (0, 1.9))] + [[(.05 + x, y, 2.02) for x, y in ((-.01, -.02), (.02, -.02), (.02, .02), (-.01, .02))]], BRONZE); move(n0 + 1, Matrix.Translation((.2, -.17, 0))); move(n0, at_(R(0, 1.55), 0, H / 1.8))
    man(H * .97, R(1, 1.55), tau / 3, q=7, arms=(((.36, .02, 1.12), (.0, -.24, 1.2)), ((-.35, .02, 1.1), (-.25, -.12, .85)))); man(H * .97, R(2, 1.55), 2 * tau / 3, q=7, arms=(((.35, .05, 1.12), (.16, .22, .98)), ((-.35, .05, 1.12), (-.1, .22, .98))), hem=.62); D('horea', ao=1.2)
def horea_far():
    loft([lift(hexa(2.05, 3.6), -.6), lift(hexa(2.0, 3.55), 1.68)], TRAV); loft([lift(hexa(1.42, 2.5), 1.65), lift(hexa(1.48, 2.5), 2.3)], TRAV); loft([lift(hexa(.72, .82), 2.3), lift(hexa(.72, .82), 21.5)], TRAV); [farman(4.75, Matrix.Rotation(k * tau / 3, 4, 'Z') @ V((0, -1.55, 2.3)), k * tau / 3) for k in range(3)]; D('horea_far', ao=0)

# ---- Michael the Brave on horseback: granite pedestal on a round platform with three stairs and three walls with bronze reliefs between them
def horse(m, tri):
    mb = bpy.data.metaballs.new('h'); mb.resolution = .06; mb.threshold = .35; o = bpy.data.objects.new('h', mb); s.collection.objects.link(o)
    def go(pts, rs):
        for (a, b), (r0, r1) in zip(zip(pts, pts[1:]), zip(rs, rs[1:])):
            a, b = V(a), V(b); n = max(2, int((b - a).length / (.55 * min(r0, r1))))
            for i in range(n): e = mb.elements.new(); e.co = a.lerp(b, i / n); e.radius = (r0 + (r1 - r0) * i / n) * 1.55
    go([(0, -.62, 1.24), (0, -.3, 1.2), (0, .3, 1.2), (0, .68, 1.28), (0, .82, 1.2)], [.28, .33, .32, .31, .24]); go([(0, -.62, 1.36), (0, -.86, 1.72), (0, -.98, 1.98), (0, -1.08, 2.02)], [.26, .19, .14, .12]); go([(0, -1.08, 2.0), (0, -1.24, 1.78), (0, -1.3, 1.52)], [.13, .115, .075]); go([(0, -.68, 1.72), (0, -.82, 2.0), (0, -.95, 2.14)], [.06, .06, .05])
    go([(.17, -.6, 1.05), (.17, -.74, .66), (.17, -.86, .36), (.17, -.92, .1)], [.15, .085, .055, .05]); go([(.17, -.93, .08), (.17, -.99, .03)], [.065, .07]); go([(-.17, -.62, 1.05), (-.17, -.95, .84), (-.17, -.98, .8)], [.15, .085, .075]); go([(-.17, -.96, .8), (-.17, -.82, .46), (-.17, -.86, .38)], [.06, .05, .065])
    for x, d in ((.18, .1), (-.18, -.14)): go([(x, .68 + d, 1.05), (x, .6 + d, .75), (x, .8 + d, .52), (x, .74 + d, .1)], [.2, .115, .065, .052]); go([(x, .72 + d, .08), (x, .67 + d, .03)], [.065, .07])
    go([(0, .95, 1.33), (0, 1.12, 1.05), (0, 1.1, .5)], [.07, .1, .05]); [go([(x, -1.04, 2.12), (x, -1.05, 2.2)], [.035, .02]) for x in (.055, -.055)]
    select([o]); bpy.ops.object.convert(target='MESH'); o = bpy.context.active_object; d = o.modifiers.new('d', 'DECIMATE'); d.ratio = min(1, tri / tris([o])); bpy.ops.object.modifier_apply(modifier='d'); return add(o, m, 80)
def rider(m):
    for sx in (1, -1): limb([(sx * .12, .02, 1.5), (sx * .36, -.24, 1.28), (sx * .37, -.14, .86), (sx * .37, -.14, .74)], (.13, .11, .07, .06), m, 6); box((sx * .37, -.22, .72), (.1, .3, .09), m, 0)
    oval([(1.36, .29, .27, 0, .02), (1.62, .21, .16, 0, .04), (1.9, .25, .17, 0, .04), (2.05, .24, .14, 0, .05), (2.12, .1, .09, 0, .05)], m, 9)
    limb([(.23, .05, 2.02), (.36, -.02, 1.74), (.16, -.32, 1.62), (.08, -.38, 1.6)], (.09, .075, .055, .04), m); limb([(-.23, .05, 2.02), (-.42, .1, 1.78), (-.3, -.16, 1.6), (-.27, -.24, 1.58)], (.09, .075, .055, .04), m)
    oval([(2.08, .07, .08, 0, .03), (2.16, .085, .11, 0, .02), (2.26, .1, .12, 0, .02), (2.32, .1, .11, 0, .03)], m, 8); oval([(2.02, .03, .03, 0, -.1), (2.14, .07, .05, 0, -.06), (2.2, .07, .05, 0, -.05)], m, 5); oval([(2.27, .125, .14, 0, .03), (2.34, .14, .15, 0, .04), (2.43, .09, .1, 0, .06)], m, 8); limb([(.02, .1, 2.36), (.03, .2, 2.52), (.04, .36, 2.52), (.04, .42, 2.44)], (.02, .045, .04, .015), m, 5)
    oval([(1.08, .36, .3, 0, .72), (1.45, .34, .26, 0, .5), (1.85, .29, .15, 0, .22), (2.07, .19, .1, 0, .12)], m, 9)
def stairs(k, n=7):
    n0 = len(CUR)
    for i in range(n): z = 2.18 * (i + 1) / n; box((0, -(16.0 - .38 * i + 10.2) / 2, z - .35), (6.4, 5.8 - .38 * i, .7), GRAN if i % 2 else GRAN2, 0)
    for sx in (1, -1):
        for x, y, w, d, h in ((3.85, -11.9, 1.3, 3.2, 3.2), (4.95, -12.5, 1.1, 2.2, 2.35), (5.95, -12.0, 1.1, 2.4, 1.8), (6.85, -11.3, 1.0, 2.6, 1.3)): box((sx * x, y, h / 2 - .25), (w, d, h + .5), TRAV if x < 5 or x > 6.5 else STONE, 0)
    move(n0, Matrix.Rotation(k * tau / 3, 4, 'Z'))
def mihai():
    lathe([(10.55, -.5), (10.55, 2.2)], GRAN, 18, smooth=20)
    for k in range(3): stairs(k); n0 = len(CUR); box((0, -11.42, 1.35), (8.6, 1.66, 3.8), TRAV, 0); box((0, -12.27, 1.45), (5.4, .1, 2.0), BRONZE, 0); [box((x, -12.33, 1.35 + .12 * (i % 3)), (.42, .12, 1.45), BRONZE, 0, (0, .12 * (i % 3 - 1), 0)) for i, x in enumerate((-2.1, -1.3, -.5, .3, 1.1, 1.9))]; move(n0, Matrix.Rotation(k * tau / 3 + pi / 3, 4, 'Z'))
    loft([[(x * k, y * k2, z) for x, y in ((-1.2, -2.7), (1.2, -2.7), (1.2, 2.7), (-1.2, 2.7))] for z, k, k2 in ((2.1, 1.1, 1.05), (3.0, 1.06, 1.03), (3.01, 1.04, 1.02), (6.2, 1.0, 1.0), (6.3, .99, .99))], GRAN, 20); cyl((0, -2.77, 5.25), .4, .08, BRONZE, 12, rot=(pi / 2 - .02, 0, 0)); text('MIHAI VITEAZUL', .24, 4.5, -2.76); [text(w, .13, 4.28 - i * .19, -2.77 - i * .004) for i, w in enumerate(('IIIIIII', 'IIIIIIIIIII'))]
    n0 = len(CUR); horse(BRONZE, 760); rider(BRONZE); move(n0, Matrix.Translation((0, .1, 6.28)) @ Matrix.Scale(2.22, 4)); D('mihai_viteazul', ao=1.4)
def mihai_far():
    lathe([(11.6, -.5), (11.6, 2.2)], GRAN, 8, smooth=20)
    for k in range(3): n0 = len(CUR); flat([[(-3.2, -16, -.2), (3.2, -16, -.2), (3.2, -11, 2.2), (-3.2, -11, 2.2)]] + [[(x, -16, -.2), (x, -11, -.2), (x, -11, 2.2)][::sg] for x, sg in ((3.2, 1), (-3.2, -1))], GRAN2); move(n0, Matrix.Rotation(k * tau / 3, 4, 'Z')); n0 = len(CUR); box((0, -11.6, 1.35), (10, 1.3, 3.7), TRAV, 0); move(n0, Matrix.Rotation(k * tau / 3 + pi / 3, 4, 'Z'))
    box((0, 0, 4.2), (2.45, 5.4, 4.2), GRAN, 0); K = 2.22; Z = lambda z: 6.28 + z * K
    box((0, .1, Z(1.22)), (.62 * K, 1.75 * K, .6 * K), BRONZE, 0); box((0, -.8 * K, Z(1.75)), (.28 * K, .34 * K, .85 * K), BRONZE, 0, (.5, 0, 0)); [box((0, y * K, Z(.45)), (.4 * K, .18 * K, .95 * K), BRONZE, 0) for y in (-.75, .75)]; box((0, .1 * K, Z(1.8)), (.45 * K, .36 * K, 1.25 * K), BRONZE, 0); D('mihai_viteazul_far', ao=0)

# ---- Memorandum signers: two concrete pillars, a bell between their tops, a sloping inscribed foot with a bowl; front towards the end of the platform
def memorandum():
    for i in range(3): box((0, 0, .1 + i * .28), (13.8 - i * .7, 8.7 - i * .4, .6), [GRAN2, GRAN, GRAN2][i], .02)
    for sx in (1, -1):
        for sy in (1, -1): box((sx * 3.7, sy * 3.55, .75), (4.6, .55, 1.0), CONC, .04)
    [box((0, sy * 4.05, .5), (11.5, .42, .09), BENCHR, 0) for sy in (1, -1)]; [box((x, sy * 4.05, .22), (.2, .36, .5), SLIT, 0) for sy in (1, -1) for x in (-4.6, 0, 4.6)]; box((0, 0, 1.03), (3.6, 4.4, .3), CONC, .02)
    P = lambda k, z, x=0: [(sx * .37 * k + x, sy * .39 * k, z) for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    for sy, h in ((1, 17.3), (-1, 16.9)): n0 = len(CUR); loft([[(a * .37 + (.09 if i in (0, 7) else 0), b * .39, z) for i, (a, b) in enumerate(((.7, -1), (1, -.7), (1, .7), (.7, 1), (-.7, 1), (-1, .7), (-1, -.7), (-.7, -1)))] for z in (1.1, h)], CONC, 20); move(n0, Matrix.Translation((0, sy * 1.33, 0)))
    loft([[(-1.5, -1.75, 1.15), (1.5, -1.75, 1.15), (1.5, 1.75, 1.15), (-1.5, 1.75, 1.15)], [(-.3, -1.35, 4.0), (.3, -1.35, 4.0), (.3, 1.35, 4.0), (-.3, 1.35, 4.0)]], CONC, 20)
    for sx in (1, -1): n0 = len(CUR); [text('I' * n, .17, 2.75 - i * .27, -.03, x=0) for i, n in enumerate((9, 12, 14, 11, 13))]; move(n0, Matrix.Rotation(sx * pi / 2, 4, 'Z') @ Matrix.Translation((0, -.9, 2.4)) @ Matrix.Rotation(-math.atan(1.2 / 2.85), 4, 'X') @ Matrix.Translation((0, 0, -2.4)))
    lathe([(.12, 3.95), (.12, 4.15), (.42, 4.5), (.45, 4.56), (.05, 4.4)], BRONZE, 10); lathe([(.46, 14.6), (.42, 14.72), (.3, 15.0), (.25, 15.3), (.12, 15.45)], BRONZE, 12); cyl((0, 0, 14.45), .05, .3, BRONZE, 6)
    for y in (-.16, .16): tube([(0, y, 15.3), (0, y, 18.3)], .05, IRON, 4, 1)
    tube([(0, -.16, 18.3), (0, .16, 18.3)], .05, IRON, 4, 1); box((0, 0, 15.75), (.09, 2.0, .12), IRON, 0); D('memorandum', ao=1.0)
def memorandum_far():
    box((0, 0, .1), (13.6, 7.8, .6), GRAN2, 0); box((0, 0, .55), (12, 7.4, .5), GRAN, 0); [box((0, sy * 1.33, (h + 1) / 2), (.78, .78, h - 1), CONC, 0) for sy, h in ((1, 17.3), (-1, 16.9))]; loft([[(-1.5, -1.75, .8), (1.5, -1.75, .8), (1.5, 1.75, .8), (-1.5, 1.75, .8)], [(-.3, -1.3, 4.0), (.3, -1.3, 4.0), (.3, 1.3, 4.0), (-.3, 1.3, 4.0)]], CONC, 20); box((0, 0, 15), (.75, .75, .9), BRONZE, 0); box((0, 0, 17), (.1, .4, 2.6), IRON, 0); D('memorandum_far', ao=0)

# ---- Anticommunist resistance: travertine portal open to -Y and to the back, dark plaques set into the side wall, a white figure on the roof
def rezistenta():
    W, L, H, z0 = 6.8, 7.8, 8.4, .35      # width of the open front, length of the side walls, height
    box((0, 0, 0), (W + 1.6, L + 1.6, .75), GRAN2, .03); box((0, 0, z0 + H - .35), (W, L, .7), MARB, .02); [box((sx * (W / 2 - .28), 0, z0 + H / 2 - .35), (.56, L, H - .7), MARB, .02) for sx in (1, -1)]; box((0, 0, z0 + H / 2 - .35), (W - 1.12, .5, H - .7), MARB, 0)
    for z in np.arange(1.4, 8, .9): [flat([[(sx * (W / 2 + .012), -L / 2, z), (sx * (W / 2 + .012), L / 2, z), (sx * (W / 2 + .012), L / 2, z + .03), (sx * (W / 2 + .012), -L / 2, z + .03)]], GRAN2) for sx in (1, -1)]
    for y, z, w in ((-2.75, 6.6, .75), (.1, 7.3, .75), (2.35, 6.3, .75), (-.55, 4.6, .75), (-2.7, 3.6, .75), (-2.35, 2.75, 1.5), (1.05, 3.35, .75), (1.75, .95, .75)): box((W / 2, y, z), (.1, w, .42), SLIT, 0)      # right of the opening, seen from the street
    for x, z, w in ((1.6, 1.75, 1.35), (1.35, 1.05, 1.5), (1.05, .6, 1.6)): box((x, -.35, z), (w, .5, .32), SLIT, 0)
    for x in (2.6,): tube([(x, -L / 2 + .1, 4.4), (x - .5, -L / 2 - 1.0, 6.0)], .03, IRON, 4, 1); [flat([[(x - .1 - i * .2, -L / 2 - .35 - i * .3, 4.95 + i * .42), (x - .1 - (i + 1) * .2, -L / 2 - .35 - (i + 1) * .3, 4.95 + (i + 1) * .42), (x - .1 - (i + 1) * .2, -L / 2 - .4 - (i + 1) * .3, 3.7 + (i + 1) * .42), (x - .1 - i * .2, -L / 2 - .4 - i * .3, 3.7 + i * .42)]], mm) for i, mm in enumerate((mat('ro1', '#0a2f8f', .8), mat('ro2', '#f2c500', .8), mat('ro3', '#c4122b', .8)))]
    box((0, 0, z0 + H + .25), (1.5, 1.5, .55), MARB, .03); man(2.45, (0, 0, z0 + H + .5), 0, MARB, hem=.12, hat=None, beard=False, q=9, belt=False, arms=(((.3, 0, 1.12), (.1, -.24, 1.2)), ((-.3, 0, 1.12), (-.22, -.1, .9)))); D('rezistenta', ao=1.2)
def rezistenta_far():
    W, L, H, z0 = 6.8, 7.8, 8.4, .35; box((0, 0, 0), (W + 1.6, L + 1.6, .75), GRAN2, 0); box((0, 0, z0 + H - .35), (W, L, .7), MARB, 0); [box((sx * (W / 2 - .28), 0, z0 + H / 2 - .35), (.56, L, H - .7), MARB, 0) for sx in (1, -1)]; box((0, 0, z0 + H / 2 - .35), (W - 1.12, .5, H - .7), GRAN, 0); [box((W / 2, y, z), (.1, w, .42), SLIT, 0) for y, z, w in ((-2.7, 3.2, 1.2), (.1, 7.3, .75))]; farman(2.45, (0, 0, z0 + H), 0, MARB); D('rezistenta_far', ao=0)

# ---- Heroes of the Nation on the citadel hill: stone chamber, steep slate roof, tall white cross that cuts into the roof above the entrance
def eroii():
    sq = lambda a, z: [(sx * a, sy * a, z) for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    loft([sq(4.6, -1.2), sq(4.6, .12)], GRAN2, 20); loft([sq(3.4, .1), sq(3.4, 3.5)], CONC, 20)
    for k in range(4): n0 = len(CUR); [box((x, -3.5, 1.8), (.62, .5, 3.4), GRAN, .03) for x in (-3.0, -2.25, 2.25, 3.0)]; move(n0, Matrix.Rotation(k * pi / 2, 4, 'Z'))
    text('EROILOR', .42, 2.55, -3.42); text('NEAMULUI', .42, 1.95, -3.42); box((1.1, -3.42, 1.0), (1.0, .08, 1.9), SLIT, 0) if 0 else None
    r = [sq(3.6, 3.35), sq(4.25, 3.4)]; A, Zt = .42, 12.6
    for i in range(12): t0, t1 = i / 12, (i + 1) / 12; a = lambda t: 4.25 + (A - 4.25) * t; r += [sq(a(t0) + (.05 if i else 0), 3.55 + 9.05 * t0), sq(a(t1) + .05, 3.55 + 9.05 * t1)]
    loft(r, SLATE, 10)
    loft([[(-.12, -2.3, 9.0), (.12, -2.3, 9.0), (.12, .5, 9.0), (-.12, .5, 9.0)], [(-.4, -1.0, 12.0), (.4, -1.0, 12.0), (.4, .7, 12.0), (-.4, .7, 12.0)], [(-.42, -.75, 13.2), (.42, -.75, 13.2), (.42, .75, 13.2), (-.42, .75, 13.2)], [(-.5, -.7, 23.0), (.5, -.7, 23.0), (.5, .7, 23.0), (-.5, .7, 23.0)]], MARB, 20)
    for sx in (1, -1):
        loft([[(sx * .45, -.95, 20.0), (sx * .45, .95, 20.0), (sx * .45, .95, 20.75), (sx * .45, -.95, 20.75)], [(sx * 2.5, -.95, 20.25), (sx * 2.5, .95, 20.25), (sx * 2.5, .95, 20.9), (sx * 2.5, -.95, 20.9)]], MARB, 20); n0 = len(CUR); z = -.03
        flat([[(-.92, -.85, z), (.92, -.85, z), (.92, .85, z), (-.92, .85, z)]], GRAN2); c = lambda r_, t: (r_ * cos(t), r_ * sin(t), z - .03); flat([[c(.62, j / 10 * tau), c(.62, (j + 1) / 10 * tau), c(.44, (j + 1) / 10 * tau), c(.44, j / 10 * tau)] for j in range(10)] + [[c(.62, t - .15), c(.62, t + .15), c(.62, t + pi - .15), c(.62, t + pi + .15)] for t in (0, pi / 2)], MARB); move(n0, Matrix.Translation((sx * 1.47, 0, 20.125)) @ Matrix.Rotation(-sx * math.atan(.25 / 2.05), 4, 'Y'))
    D('eroii_neamului', ao=1.6)
def eroii_far():
    sq = lambda a, z: [(sx * a, sy * a, z) for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))]; loft([sq(4.6, -1.2), sq(4.6, .12)], GRAN2, 20); loft([sq(3.6, .1), sq(3.6, 3.5)], GRAN, 20); loft([sq(4.25, 3.35), sq(4.25, 3.55), sq(.42, 12.6)], SLATE, 10); box((0, 0, 17.5), (.95, 1.4, 11), MARB, 0); box((0, 0, 20.5), (5.0, 1.9, .75), MARB, 0); loft([[(-.12, -2.3, 9.0), (.12, -2.3, 9.0), (.12, .5, 9.0), (-.12, .5, 9.0)], [(-.42, -.75, 13.0), (.42, -.75, 13.0), (.42, .75, 13.0), (-.42, .75, 13.0)]], MARB, 20); D('eroii_neamului_far', ao=0)

# ---- Glory to the Romanian Soldier: pillar on a high plinth with rounded ends; a hanging martyr on a leaning slab in front, groups of three on both sides, a figure with raised arms behind
def plinth(d, z): # outline: middle block with a rounded end in front and one behind, d metres wider all round
    a, e, x = 1.4 + d, 2.55 + d, 1.05 + d; arc = [(x * cos(t), a + (e - a) * sin(t) ** .6) for t in np.linspace(0, pi, 7)]; P = [(1.45 + d, -a), (1.45 + d, a)] + arc + [(-1.45 - d, a), (-1.45 - d, -a)] + [(-u, -v) for u, v in arc]; return [(float(u), float(v), z) for u, v in P]
def glorie():
    for r, z in ((4.6, .16), (4.1, .32)): lathe([(r, -.4), (r, z)], GRAN2, 20, smooth=20)
    loft([plinth(.28, .3), plinth(.26, .85), plinth(.02, .86), plinth(-.08, 4.4), plinth(.24, 4.41), plinth(.26, 4.72), plinth(.32, 4.73), plinth(.32, 4.95)], GRAN, 30)
    pil = [(-.62, -.78), (-.4, -.95), (.4, -.95), (.62, -.78), (.62, .78), (.4, .95), (-.4, .95), (-.62, .78)]; loft([lift(pil, 4.9), lift(pil, 16.0), [(x * .96, y * .96 + (0), 16.2) for x, y in pil]], GRAN, 25); Z = 4.95
    loft([[(-.6, -2.35, Z), (.6, -2.35, Z), (.6, -.7, Z), (-.6, -.7, Z)], [(-.5, -2.05, Z + 2.9), (.5, -2.05, Z + 2.9), (.5, -.95, Z + 2.9), (-.5, -.95, Z + 2.9)]], GRAN, 20); box((0, -1.65, Z + 3.45), (.85, .75, 1.25), GRAN, .02)
    man(2.7, (0, -2.45, Z + 1.05), 0, hat=None, hem=.8, arms=(((.42, .02, 1.62), (.3, .05, 1.95)), ((-.42, .02, 1.62), (-.3, .05, 1.95))), q=5, belt=False, lean=-.12)
    A = (((.33, -.02, 1.12), (.05, -.23, 1.14)), ((-.33, -.02, 1.12), (-.05, -.23, 1.2)))
    for sx in (1, -1): man(2.75, (sx * 1.15, -.85, Z), sx * pi / 2 - .15 * sx, q=5, belt=False, hem=.45, arms=A, beard=False); man(2.75, (sx * 1.2, .05, Z), sx * pi / 2, q=5, belt=False, hat='helmet', hem=.62, arms=(((.33, -.02, 1.12), (.12, -.23, 1.0)), ((-.33, -.02, 1.12), (.02, -.23, 1.25))), beard=False); man(2.75, (sx * 1.15, .9, Z), sx * pi / 2 + .15 * sx, q=5, belt=False, hem=.75, arms=A, beard=False)
    man(2.7, (0, 1.75, Z), pi, q=5, belt=False, hat=None, beard=False, hem=.3, arms=(((.3, -.06, 1.72), (.2, -.1, 2.12)), ((-.3, -.06, 1.72), (-.14, -.1, 2.12)))); D('glorie', ao=1.0)
def glorie_far():
    lathe([(4.5, -.4), (4.5, .3)], GRAN2, 8, smooth=20); box((0, 0, 2.5), (2.9, 2.8, 4.4), GRAN, 0); box((0, 0, 2.5), (2.2, 5.2, 4.4), GRAN, 0); box((0, 0, 4.7), (3.4, 5.6, .5), GRAN2, 0); box((0, 0, 10.6), (1.24, 1.85, 11.2), GRAN, 0); box((0, -1.6, 7.0), (1.1, 1.2, 4.2), GRAN, 0); [box((sx * 1.15, 0, 6.2), (.7, 2.5, 2.5), BRONZE, 0) for sx in (1, -1)]; box((0, -2.45, 7.3), (.8, .5, 2.6), BRONZE, 0); box((0, 1.75, 6.7), (.7, .5, 3.5), BRONZE, 0); D('glorie_far', ao=0)

# ---- Water tower of the old railway quarter: ribs down to the ground, narrower red shaft, white tank, ring of windows, flat cone with a lantern
def tower():
    n = 8; o_ = lambda r, z, k=1: [(r * cos((i + .5) / n * tau), r * sin((i + .5) / n * tau), z) for i in range(n)]
    loft([o_(4.5, -1), o_(4.5, 21.2)], REDP, 20); loft([o_(4.6, -1), o_(4.6, .9)], CONC, 20); lathe([(4.45, 20.6), (5.25, 22.6), (5.25, 22.75), (5.35, 22.8), (5.35, 23.05), (5.2, 23.1), (5.2, 29.8), (5.4, 29.9), (5.4, 30.15), (4.95, 30.2), (4.95, 32.4), (6.15, 32.5), (6.15, 32.72), (.95, 34.0)], RENDER, 32, smooth=25)
    for i in range(n):
        a = (i + .5) / n * tau; n0 = len(CUR); box((0, -5.2, 15.6), (.5, .5, 33.2), RENDER, 0); box((0, -4.75, 10), (.4, .9, .5), RENDER, 0); move(n0, Matrix.Rotation(a, 4, 'Z')); a = i / n * tau; n0 = len(CUR)
        [flat([[(x - .34, -4.99 + abs(x) * .1, 30.55), (x + .34, -4.99 + abs(x) * .1, 30.55), (x + .34, -4.99 + abs(x) * .1, 32.1), (x - .34, -4.99 + abs(x) * .1, 32.1)]], DARK) for x in (-1.2, -.4, .4, 1.2)]; [box((0, -4.17, z), (.4, .06, 1.2), DARK, 0) for z in ((4, 11, 17.5) if i % 2 else (7.5, 14.2))]; move(n0, Matrix.Rotation(a, 4, 'Z'))
    lathe([(.9, 33.6), (.9, 35.6), (1.15, 35.65), (1.1, 35.8), (.3, 36.7), (.05, 37.3)], RENDER, 10, smooth=30); [box((.9 * cos(t), .9 * sin(t), 34.75), (.1, .4, 1.1), DARK, 0, (0, 0, t)) for t in [i / 5 * tau + .314 for i in range(5)]]; box((0, -4.6, 1.2), (1.3, .5, 2.4), WOOD2, .02); D('water_tower', ao=2.2)
def tower_far():
    lathe([(4.5, -1), (4.5, 21)], REDP, 8, smooth=20); lathe([(4.5, 21), (5.2, 22.4), (5.25, 29.9), (6.0, 32.5), (.9, 34.0), (.9, 35.8), (.05, 37)], RENDER, 8, smooth=30); D('water_tower_far', ao=0)

# ---- Shot pillars: seven bronze bodies on the pavement, no plinth; front (south) towards -Y
PILLARS = ((3.8, -1.1, 3.7, 0), (1.7, -1.6, 3.6, 1), (.5, 0, 3.9, 2), (.4, .8, 4.2, 1), (-1.6, -.9, 3.9, 0), (-2.5, .9, 3.7, 3), (-2.0, 1.9, 3.3, 2))
def stalpi():
    Q = random.Random(7); SH = (((0, .1), (.14, .15), (.36, .2), (.52, .21), (.66, .16), (.8, .13), (.93, .12), (1, .06)), ((0, .11), (.15, .15), (.33, .18), (.55, .22), (.63, .18), (.7, .11), (.94, .115), (1, .06)), ((0, .11), (.2, .16), (.42, .2), (.5, .16), (.58, .2), (.74, .16), (.95, .1), (1, .05)), ((0, .12), (.2, .15), (.4, .17), (.6, .17), (.75, .13), (.88, .1), (.96, .08), (1, .04)))
    for x, y, h, k in PILLARS:
        ph = Q.uniform(0, 6); bend = Q.uniform(.03, .07); r = []
        for t, w in SH[k]: a, b = w * Q.uniform(.95, 1.15), w * Q.uniform(.8, .95); cx, cy = bend * sin(t * 5 + ph), bend * cos(t * 4 + ph); r.append([(x + cx + (a * cos(j / 10 * tau)) * Q.uniform(.93, 1.05), y + cy + (b * sin(j / 10 * tau)) * Q.uniform(.93, 1.05), t * h) for j in range(10)])
        loft(r, BRONZE, 70)
        for _ in range(4): t = Q.uniform(.3, .8); a = Q.uniform(0, tau); w = np.interp(t, *zip(*SH[k])); ball((x + bend * sin(t * 5 + ph) + w * .93 * cos(a), y + bend * cos(t * 4 + ph) + w * .82 * sin(a), t * h), .035, SLIT, (1, 1, 1.3), 1)
    D('stalpi', ao=.8)
def stalpi_far():
    for x, y, h, k in PILLARS: loft([[(x + w * cos(j / 3 * tau), y + w * sin(j / 3 * tau), z * h) for j in range(3)] for z, w in ((0, .13), (.5, .24), (1, .09))], BRONZE, 70)
    D('stalpi_far', ao=0)

# ---- Corner domes of the Palace of Finance on Piata Avram Iancu: red ribbed dome with pale stripes on a round drum, open lantern with a spike; stands on the roof
REDT = mat('redt', '#a23a34', .6); PALET = mat('palet', '#d8cfc4', .7); ZINC = mat('zincd', '#6f7d80', .5, .3)
def dome(near=True):
    n = 24 if near else 8; lathe([(3.5, -.6), (3.5, .9), (3.8, 1.0), (3.8, 1.35), (3.4, 1.45)], RENDER, n, smooth=20); P = [(3.35, 1.45), (3.4, 2.4), (3.15, 3.5), (2.6, 4.5), (1.8, 5.2), (.95, 5.6)]; lathe(P, REDT, n)
    if near:
        for i in range(8): a = tau * i / 8; tube([(r * 1.012 * cos(a), r * 1.012 * sin(a), z) for r, z in P], .13, PALET, 4, 2)
        for i in range(6): a = tau * i / 6; tube([(.78 * cos(a), .78 * sin(a), 5.6), (.78 * cos(a), .78 * sin(a), 6.9)], .09, RENDER, 4, 1)
    lathe([(1.0, 5.55), (1.0, 5.75), (.4 if near else .8, 5.8), (.4 if near else .8, 6.8), (1.05, 6.9), (1.0, 7.1), (.6, 7.5), (.2, 7.9), (.12, 8.6), (.04, 9.9)], ZINC, 10 if near else 5); D('dome_red' if near else 'dome_red_far', ao=.8 if near else 0)
# ---- Corner turret of the Babos palace: round white drum with arched windows, bulbous dome of dark zinc, small lantern; stands on the eaves
WHITW = mat('whitw', '#dcdad2', .85); ZDARK = mat('zdark', '#3d4347', .5, .3)
def turret(near=True):
    n = 20 if near else 8; lathe([(2.7, -3.2), (2.7, 3.0), (3.0, 3.1), (3.0, 3.45), (2.8, 3.5)], WHITW, n, smooth=20); lathe([(2.75, 3.5), (2.5, 4.3), (2.25, 5.0), (2.5, 5.8), (2.65, 6.6), (2.35, 7.5), (1.6, 8.2), (1.0, 8.7), (1.15, 8.9), (1.1, 9.8), (1.35, 10.0), (.8, 10.6), (.3, 11.1), (.1, 12.0), (.03, 13.2)], ZDARK, n)
    if near:
        for i in range(8):
            a = tau * i / 8 + tau / 16; n0 = len(CUR); box((0, -2.7, 1.2), (.95, .1, 2.1), SLIT, 0); cyl((0, -2.7, 2.25), .475, .1, SLIT, 12, rot=(pi / 2, 0, 0)); box((0, -2.72, .1), (1.3, .2, .12), WHITW, 0); move(n0, Matrix.Rotation(a, 4, 'Z'))
        lathe([(2.82, -.35), (2.95, -.3), (2.95, -.05), (2.75, .0)], WHITW, n, smooth=20)
    D('turret_zinc' if near else 'turret_zinc_far', ao=.8 if near else 0)
# ---- Church towers with a pointed spire: pale plaster and stone spire (St. Peter's on Bulevardul 21 Decembrie), brick with a green spire (the church with the rooster)
PLSW = mat('plsw', '#d9d4c8', .9); SPST = mat('spst', '#b3ab9d', .85); BRK = mat('brkc', '#9a5b42', .9); SPGR = mat('spgr', '#4f7a5a', .6)
def spire(w, sp, name, near=True):
    sq = lambda a, z: [(sx * a, sy * a, z) for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))]; oc = lambda r, z: [(r * cos(tau * (i + .5) / 8), r * sin(tau * (i + .5) / 8), z) for i in range(8)]
    loft([sq(3.3, -1.5), sq(3.3, 9)], w); loft([sq(3.0, 9), sq(3.0, 23)], w); loft([sq(3.4, 23), sq(3.4, 23.6)], sp); loft([oc(2.7, 23.6), oc(2.6, 30)], w); loft([oc(3.0, 30), oc(2.9, 30.6), oc(1.6, 37), oc(.55, 43), oc(.08, 47)], sp)
    if near:
        loft([sq(3.5, 8.7), sq(3.5, 9.3)], sp); loft([sq(3.2, 16.6), sq(3.2, 17.0)], sp)
        for k in range(4):
            n0 = len(CUR); [box((0, -3.02, z), (1.0, .08, h), SLIT, 0) for z, h in ((12.6, 3.0), (19.2, 2.6))]; [cyl((0, -3.02, z), .5, .08, SLIT, 10, rot=(pi / 2, 0, 0)) for z in (14.1, 20.5)]; cyl((0, -3.45, 22.0), .85, .1, MARB, 14, rot=(pi / 2, 0, 0)); loft([[(x + dx * .4, y + dy * .4, z) for dx, dy in ((1, 1), (-1, 1), (-1, -1), (1, -1))] for x, y, z in ((3.0, -3.0, 23.6), (3.0, -3.0, 26.0))], w); lathe([(.55, 26.0), (.02, 28.8)], sp, 4, (3.0, -3.0, 0), rotz=pi / 4); move(n0, Matrix.Rotation(tau * k / 4, 4, 'Z'))
        for k in range(8): n0 = len(CUR); box((0, -2.46, 26.8), (.8, .12, 3.6), SLIT, 0); move(n0, Matrix.Rotation(tau * k / 8, 4, 'Z'))
    D(name if near else name + '_far', ao=.9 if near else 0)
DEFS = dict(spire_stone=(lambda: spire(PLSW, SPST, 'spire_stone'), lambda: spire(PLSW, SPST, 'spire_stone', False)), spire_green=(lambda: spire(BRK, SPGR, 'spire_green'), lambda: spire(BRK, SPGR, 'spire_green', False)), turret_zinc=(turret, lambda: turret(False)), dome_red=(dome, lambda: dome(False)), horea=(horea, horea_far), mihai_viteazul=(mihai, mihai_far), memorandum=(memorandum, memorandum_far), rezistenta=(rezistenta, rezistenta_far), eroii_neamului=(eroii, eroii_far), glorie=(glorie, glorie_far), water_tower=(tower, tower_far), stalpi=(stalpi, stalpi_far))
todo = [n for n in DEFS if not ARGS or n in ARGS]
for n in todo: [f() for f in DEFS[n]]
# ------------------------------------------------ bake, export, picture
def shade(o):
    """vpbr, but corners buried in another part take the light of their neighbours, or they would darken the whole face."""
    if not o['ao']: return vpbr([o], ao=0, samples=8)
    c = o.copy(); c.data = o.data.copy(); s.collection.objects.link(c); vpbr([c], ao=0); me = o.data; n = len(me.loops); g = lambda d: (lambda a: (d.color_attributes['Color'].data.foreach_get('color', a), a.reshape(-1, 4)[:, :3])[1])(np.zeros(n * 4)); B = g(c.data); bpy.data.objects.remove(c)
    vpbr([o], ao=o['ao'], samples=64, ground=True, smooth=0); q = ((g(me).sum(1) / np.maximum(B.sum(1), 1e-6) - .25) / .75).clip(0, 1); nv = len(me.vertices); vi = np.zeros(n, int); me.loops.foreach_get('vertex_index', vi); E = np.zeros(len(me.edges) * 2, int); me.edges.foreach_get('vertices', E); E = E.reshape(-1, 2)
    v = np.bincount(vi, q, nv) / np.maximum(np.bincount(vi, minlength=nv), 1); near = lambda a: np.bincount(E[:, 0], a[E[:, 1]], nv) + np.bincount(E[:, 1], a[E[:, 0]], nv); ok = v > .06
    for _ in range(4): k = near(ok * 1.); fill = ~ok & (k > 0); v = np.where(fill, near(v * ok) / np.maximum(k, 1), v); ok = ok | fill
    v = np.where(ok, v, .8); v = (v * 2 + near(v)) / (2 + near(np.ones(nv))); me.color_attributes['Color'].data.foreach_set('color', np.c_[B * (.3 + .7 * v[vi][:, None]), np.ones(n)].ravel())
for o in DONE:
    for x in DONE: x.hide_render = x is not o
    shade(o)
for o in DONE: o.hide_render = False
T = {o.name: tris([o]) for o in DONE}; print(T); print('over budget:', [n for n, t in T.items() if t > (150 if n.endswith('_far') else 2500)])
if not ARGS: export(DONE, '/w/build/models/monuments.glb')
m = bpy.data.materials['vpbr']; nt = m.node_tree; b = nt.nodes['Principled BSDF']; vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'Color'; nt.links.new(vc.outputs[0], b.inputs['Base Color'])
import json; print('sizes', json.dumps({o.name: [round(v, 1) for v in o.dimensions] for o in DONE}))
# one tile per model, near and far beside each other, each filling its tile
st = studio((0, 0, 0), 10, 25, 10, 50, (520, 620)); s.cycles.samples = 24; cam = st[0]; N = [o for o in DONE if not o.name.endswith('_far')]; tiles = []
for o in N:
    f = bpy.data.objects[o.name + '_far']
    for k, a in ((o, 25), (o, 150 if ARGS else None), (f, 25)):
        if a is None: continue
        for x in DONE: x.hide_render = x is not k
        P = np.array([v.co for v in k.data.vertices]); lo, hi = P.min(0), P.max(0); z = float(max(lo[2], 0) + hi[2]) / 2; size = float(max(hi[2] - max(lo[2], 0), (hi[0] - lo[0]) * 1.05, (hi[1] - lo[1]) * .75)); t = V((0, 0, z)); a, e = math.radians(a), math.radians(9); d = size * 1.75; cam.location = t + d * V((sin(a) * cos(e), -cos(a) * cos(e), sin(e))); cam.rotation_euler = (t - cam.location).to_track_quat('-Z', 'Y').to_euler(); q = f'/w/build/mon/_{k.name}_{int(math.degrees(a))}.jpg'; shoot(q); tiles.append(q)
c = 3 if ARGS else 6; W, H = 520, 620; S = Image.new('RGB', (W * min(c, len(tiles)), H * -(-len(tiles) // c)))
for i, q in enumerate(tiles): S.paste(Image.open(q), (i % c * W, i // c * H)); os.remove(q)
S.save('/w/build/monuments.jpg' if not ARGS else '/w/build/mon/test.jpg', quality=88)
