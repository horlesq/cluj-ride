# The player's bike and helmet: a Cluj Bike, the city's own hire bike, modelled after street photos (blue step-through frame, wheel guard with the name, basket at the back). Exports public/models/bike.glb with separate nodes: frame, steer (fork, bars, lamp), wheel_f, wheel_r, crank, pedal_l, pedal_r, helmet.
# Blender axes: the bike points to -Y, +X is the rider's left, metres. Origin = ground under the middle of the wheelbase.
import sys; sys.path.insert(0, '/w/tools/blender')
from common import *
import bmesh, random
s = reset(); R = .342; WB = 1.08
AX_R, AX_F, BB = Vector((0, WB / 2, R)), Vector((0, -WB / 2, R)), Vector((0, .10, .285))
HT, HB = Vector((0, -.335, .865)), Vector((0, -.375, .735)); AXIS = (HT - HB).normalized(); SEAT = Vector((0, .315, .88)); SC = Vector((0, .27, .76))
PAINT = mat('paint', '#1787d4', .28, .05); CREAM = mat('guard', '#141517', .42); CHROME = mat('chrome', '#d5d8da', .18, 1); STEEL = mat('steel', '#8b9094', .35, 1); BLACK = mat('black', '#17181a', .55); RUB = mat('rubber', '#1c1c1d', .9); TAN = mat('leather', '#1a1a1c', .55); GUM = mat('gum', '#202021', .85); RED = mat('red', '#b3161b', .25, 0, '#5a0508'); LAMP = mat('lampglass', '#fff3d6', .1, 0, '#ffe9b8')
GR = {k: [] for k in ('frame', 'steer', 'wheel_f', 'wheel_r', 'crank', 'pedal_l', 'pedal_r', 'helmet')}
def put(o, g, m, smooth=True):
    o.data.materials.clear(); o.data.materials.append(m); GR[g].append(o)
    if smooth: select([o]); bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
    return o
def path(pts, r, g, m, seg=12, res=6, cyc=False, radii=None):
    cu = bpy.data.curves.new('c', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r; cu.bevel_resolution = seg // 4; cu.use_fill_caps = True; cu.resolution_u = res
    sp = cu.splines.new('BEZIER' if res > 1 else 'POLY'); P = sp.bezier_points if res > 1 else sp.points; P.add(len(pts) - 1); sp.use_cyclic_u = cyc
    for i, (b, p) in enumerate(zip(P, pts)):
        if res > 1: b.co = p; b.handle_left_type = b.handle_right_type = 'AUTO'
        else: b.co = (*p, 1)
        b.radius = radii[i] if radii else 1
    o = bpy.data.objects.new('c', cu); s.collection.objects.link(o); select([o]); bpy.ops.object.convert(target='MESH'); return put(bpy.context.active_object, g, m)
def tube(a, b, r, g, m, seg=12, r2=None): return path([a, b], r, g, m, seg, 1, radii=[1, (r2 or r) / r])
def cyl(c, ax, r, h, g, m, seg=24, r2=None, bev=0):
    bpy.ops.mesh.primitive_cone_add(vertices=seg, radius1=r, radius2=r if r2 is None else r2, depth=h, location=c); o = bpy.context.active_object; o.rotation_euler = Vector(ax).to_track_quat('Z', 'Y').to_euler(); bpy.ops.object.transform_apply(location=False)
    if bev: md = o.modifiers.new('b', 'BEVEL'); md.width = bev; md.segments = 2; md.limit_method = 'ANGLE'; bpy.ops.object.modifier_apply(modifier='b')
    return put(o, g, m)
def torus(c, r, r2, g, m, seg=56, mseg=10, sz=1):
    bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=r2, major_segments=seg, minor_segments=mseg, location=c, rotation=(0, math.pi / 2, 0)); o = bpy.context.active_object; bpy.ops.object.transform_apply(location=False); o.scale.x = sz; bpy.ops.object.transform_apply(location=False); return put(o, g, m)
def box(c, sz, g, m, bev=.004, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c, rotation=rot); o = bpy.context.active_object; o.scale = sz; bpy.ops.object.transform_apply(location=False)
    if bev: md = o.modifiers.new('b', 'BEVEL'); md.width = bev; md.segments = 2; bpy.ops.object.modifier_apply(modifier='b')
    return put(o, g, m)
X = Vector((1, 0, 0)); LOGO = mat('logo', '#e9edf0', .5); BAR = mat('bar', '#1c1d1f', .4, .3)
def text(t, c, sd, size, g, m, font='CaveatBrush-Regular.ttf', tilt=0):
    """flat letters on the side of the bike: sd = 1 left side, -1 right side"""
    cu = bpy.data.curves.new('t', 'FONT'); cu.font = bpy.data.fonts.load('/w/tools/blender/fonts/' + font, check_existing=True); cu.body = t; cu.size = size; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.resolution_u = 2; cu.extrude = .0004
    o = bpy.data.objects.new('t', cu); s.collection.objects.link(o); o.matrix_world = Matrix.Translation(c) @ Matrix.Rotation(tilt * sd, 4, 'X') @ Euler((math.pi / 2, 0, math.pi / 2 * sd)).to_matrix().to_4x4(); select([o]); bpy.ops.object.convert(target='MESH'); return put(bpy.context.active_object, g, m, False)
# wheels
for g, ax in (('wheel_f', AX_F), ('wheel_r', AX_R)):
    torus(ax, R - .019, .0195, g, RUB, 64, 12); torus(ax, R - .03, .0165, g, GUM, 64, 8, 1.25); torus(ax, R - .045, .0105, g, CHROME, 64, 8, 1.15)
    cyl(ax, X, .021, .075, g, CHROME, 20, bev=.003); cyl(ax + X * .036, X, .03, .004, g, STEEL, 20); cyl(ax - X * .036, X, .03, .004, g, STEEL, 20); cyl(ax, X, .006, .15, g, STEEL, 10)
    for i in range(28):
        a = i / 28 * math.tau; a0 = a + (.55 if i % 4 < 2 else -.55); sd = .034 if i % 2 else -.034; hub = ax + Vector((sd, .027 * math.cos(a0), .027 * math.sin(a0))); rim = ax + Vector((0, (R - .05) * math.cos(a), (R - .05) * math.sin(a))); tube(hub, rim, .0012, g, STEEL, 4)
    tube(ax + Vector((0, 0, -R + .05)), ax + Vector((0, 0, -R + .09)), .0035, g, BLACK, 6)
    box(ax + Vector((0, (R - .11), 0)), (.012, .05, .03), g, mat('reflector', '#e07b1c', .2), .003)
# frame
MAIN = [HT.lerp(HB, .45), Vector((0, -.255, .70)), Vector((0, -.185, .52)), Vector((0, -.12, .375)), Vector((0, -.03, .318)), Vector((0, .07, .312)), Vector((0, .155, .372)), Vector((0, .178, .43))]
path(MAIN, .0265, 'frame', PAINT, 20, 8, radii=[.86, 1, 1.05, 1.05, 1.02, .95, .85, .7]); tube(BB, SC + Vector((0, .004, .02)), .0165, 'frame', PAINT, 16)
tube(HB - AXIS * .012, HT + AXIS * .012, .0235, 'frame', PAINT, 20); cyl(HT + AXIS * .014, AXIS, .024, .012, 'frame', CHROME, 20, bev=.002); cyl(HB - AXIS * .014, AXIS, .024, .012, 'frame', CHROME, 20, bev=.002)
for sd in (1, -1):
    path([BB + X * sd * .025 + Vector((0, .03, 0)), BB + X * sd * .045 + Vector((0, .15, .01)), AX_R + X * sd * .062], .0098, 'frame', PAINT); path([SC + X * sd * .014, SC + X * sd * .045 + Vector((0, .09, -.14)), AX_R + X * sd * .062], .0078, 'frame', PAINT); box(AX_R + X * sd * .062, (.006, .045, .04), 'frame', STEEL, .003)
    path([AX_R + X * sd * .072, AX_R + Vector((sd * .075, .03, .2)), AX_R + Vector((sd * .072, .0, R + .06))], .0045, 'frame', BLACK, 8); cyl(AX_R + X * sd * .075, X, .011, .012, 'frame', CHROME, 6)
cyl(BB, X, .023, .075, 'frame', PAINT, 20, bev=.003); cyl(SC + Vector((0, .006, .02)), (SEAT - SC), .019, .025, 'frame', CHROME, 16); tube(SC, SEAT, .0128, 'frame', CHROME, 14)
# mudguards: curved strips
def guard(c, a0, a1, g, m, r=R + .022, w=.054):
    me = bpy.data.meshes.new('g'); bm = bmesh.new(); prof = [(-w / 2, -.012), (-w / 2 * .8, .001), (-w / 4, .008), (0, .010), (w / 4, .008), (w / 2 * .8, .001), (w / 2, -.012)]; rows = []
    for i in range(33): a = math.radians(a0 + (a1 - a0) * i / 32); rows.append([bm.verts.new((x, c.y + (r + h) * math.cos(a), c.z + (r + h) * math.sin(a))) for x, h in prof])
    for p, q in zip(rows, rows[1:]):
        for j in range(6): bm.faces.new((p[j], p[j + 1], q[j + 1], q[j]))
    bm.to_mesh(me); o = bpy.data.objects.new('g', me); s.collection.objects.link(o); select([o]); md = o.modifiers.new('s', 'SOLIDIFY'); md.thickness = .0015; bpy.ops.object.modifier_apply(modifier='s'); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.normals_make_consistent(); bpy.ops.object.mode_set(mode='OBJECT'); put(o, g, m)
guard(AX_R, -18, 158, 'frame', CREAM); guard(AX_F, 34, 188, 'steer', CREAM)
box(AX_R + Vector((0, (R + .03) * math.cos(.42), (R + .03) * math.sin(.42))), (.045, .022, .06), 'frame', RED, .008, (.35, 0, 0))
# black guards over the back wheel with the name on them
def pie(sd):
    me = bpy.data.meshes.new('pie'); bm = bmesh.new(); n = 30; a0, a1 = math.radians(-14), math.radians(122); x = sd * .049; rr = R + .012; rim = [(x - sd * .004, AX_R.y + rr * math.cos(a0 + (a1 - a0) * i / n), AX_R.z + rr * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]; mid = [(x, AX_R.y + rr * .55 * math.cos(a0 + (a1 - a0) * i / n), AX_R.z + rr * .55 * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]; V = [bm.verts.new(v) for v in rim]; M = [bm.verts.new(v) for v in mid]; c = bm.verts.new((x, AX_R.y + .012, AX_R.z + .012))
    for i in range(n): bm.faces.new((V[i], V[i + 1], M[i + 1], M[i])); bm.faces.new((M[i], M[i + 1], c))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); o = bpy.data.objects.new('pie', me); s.collection.objects.link(o); select([o]); md = o.modifiers.new('s', 'SOLIDIFY'); md.thickness = .003; bpy.ops.object.modifier_apply(modifier='s'); put(o, 'frame', CREAM)
    L = Vector((sd * .0525, AX_R.y + .118, AX_R.z + .205)); w = .040      # two wheels and a frame in one line, the name below
    for dy in (-.052, .052): torus(L + Vector((0, dy, 0)), w * .8, .0026, 'frame', LOGO, 26, 5, .3)
    path([L + Vector((0, -.052, 0)), L + Vector((0, -.022, .046)), L + Vector((0, .026, .05)), L + Vector((0, .0, .002)), L + Vector((0, .052, .0))], .0026, 'frame', LOGO, 6, 4); path([L + Vector((0, .052, 0)), L + Vector((0, .03, .062)), L + Vector((0, .012, .066))], .0026, 'frame', LOGO, 6, 4); text('ClujBike', L + Vector((sd * .0008, 0, -.075)), sd, .066, 'frame', LOGO)
for sd in (1, -1): pie(sd)
for sd in (1, -1): text('417', HT.lerp(HB, .45).lerp(MAIN[1], .62) + Vector((sd * .0268, 0, 0)), sd, .05, 'frame', LOGO, tilt=.0)
# carrier and wire basket
Z0 = AX_R.z + R + .062
for x in (-.055, .055): tube(Vector((x, .30, Z0)), Vector((x, .72, Z0)), .005, 'frame', BLACK, 8)
for y in (.32, .5, .7): tube(Vector((-.06, y, Z0)), Vector((.06, y, Z0)), .005, 'frame', BLACK, 8)
def rect(x, y0, y1, z, r=.03, k=.0034): path([(x - r, y0, z), (x, y0 + r, z), (x, y1 - r, z), (x - r, y1, z), (-x + r, y1, z), (-x, y1 - r, z), (-x, y0 + r, z), (-x + r, y0, z)], k, 'frame', BLACK, 6, 1, True)
B0, B1 = Z0 + .012, Z0 + .205
for z, g_, k in ((B0, 0, .003), (B0 + .07, .012, .0026), (B0 + .135, .024, .0026), (B1, .036, .0048)): rect(.135 + g_, .345 - g_, .705 + g_, z, k=k)
for i in range(9): y = .355 + i * .0425; [tube(Vector((sd * .135, y, B0)), Vector((sd * .171, .53 + (y - .53) * 1.17, B1)), .0024, 'frame', BLACK, 5) for sd in (1, -1)]; tube(Vector((-.135, y, B0)), Vector((.135, y, B0)), .0024, 'frame', BLACK, 5)
for i in range(6): x = -.115 + i * .046; [tube(Vector((x, y, B0)), Vector((x * 1.25, y + d, B1)), .0024, 'frame', BLACK, 5) for y, d in ((.345, -.036), (.705, .036))]; tube(Vector((x, .345, B0)), Vector((x, .705, B0)), .0024, 'frame', BLACK, 5)
# saddle: lofted
me = bpy.data.meshes.new('sad'); bm = bmesh.new(); rows = []
for i in range(17):
    t = i / 16; y = -.145 + .27 * t; w = .018 + .062 * (max(0, t - .25) / .75) ** 1.3 if t < .93 else .078 - .03 * (t - .93) / .07; h = .012 * math.cos((t - .35) * 3) - (.012 if t < .06 else 0); rows.append([bm.verts.new((w * math.cos(a), y, h + (.02 * math.sin(a) if math.sin(a) > 0 else .034 * math.sin(a)) * (1 if t < .9 else .75))) for a in [k / 14 * math.tau for k in range(14)]])
for p, q in zip(rows, rows[1:]):
    for j in range(14): bm.faces.new((p[j], p[(j + 1) % 14], q[(j + 1) % 14], q[j]))
bm.faces.new(rows[0][::-1]); bm.faces.new(rows[-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); o = bpy.data.objects.new('sad', me); s.collection.objects.link(o); o.location = SEAT + Vector((0, 0, .055)); select([o]); md = o.modifiers.new('s', 'SUBSURF'); md.levels = 1; bpy.ops.object.modifier_apply(modifier='s'); put(o, 'frame', TAN)
for x in (-.02, .02): path([SEAT + Vector((x, -.1, .028)), SEAT + Vector((x, -.02, .008)), SEAT + Vector((x, .09, .025))], .0035, 'frame', CHROME, 8)
for x in (-.038, .038): cyl(SEAT + Vector((x, .085, .018)), (0, 0, 1), .012, .034, 'frame', STEEL, 12)
# chain side: chainring, chain, guard
CX = -.048
for c, r, g in ((BB, .083, 'crank'), (AX_R, .034, 'wheel_r')):
    torus(c + X * CX, r, .0032, g, STEEL, 40, 6); n = 36 if g == 'crank' else 16
    for i in range(n): a = i / n * math.tau; box(c + Vector((CX, (r + .004) * math.cos(a), (r + .004) * math.sin(a))), (.003, .006, .006), g, STEEL, 0, (a, 0, 0))
for i in range(5): a = i / 5 * math.tau; tube(BB + X * CX, BB + Vector((CX, .08 * math.cos(a), .08 * math.sin(a))), .0055, 'crank', CHROME, 8)
d = AX_R - BB; an = math.atan2(d.z, d.y); r1, r2 = .087, .038
for sg in (1, -1): b = an + sg * (math.pi / 2 - math.asin((r1 - r2) / d.length) * sg * 1); n = Vector((0, math.cos(an + sg * math.pi / 2), math.sin(an + sg * math.pi / 2))); tube(BB + X * CX + n * r1, AX_R + X * CX + n * r2, .0042, 'frame', STEEL, 6)
path([BB + Vector((CX - .016, -.11, .03)), BB + Vector((CX - .016, -.02, .112)), BB + Vector((CX - .016, .2, .094)), AX_R + Vector((CX - .016, .0, .062))], .011, 'frame', CREAM, 12)
# crank arms; pedals at local positions
for sd, nm in ((1, 'pedal_l'), (-1, 'pedal_r')):
    x = sd * .066; e = BB + Vector((x + sd * .008, 0, -.17 * sd)); tube(BB + X * x * .85, e, .0105, 'crank', CHROME, 10, .008); cyl(BB + X * x * .9, X, .014, .02, 'crank', CHROME, 16); c = e + X * sd * .058
    cyl(e + X * sd * .05, X, .006, .1, nm, STEEL, 10)
    for yy in (-.032, .032): box(c + Vector((0, yy, 0)), (.085, .02, .022), nm, BLACK, .004)
    for xx in (-.038, .038): box(c + X * xx, (.01, .075, .014), nm, STEEL, .002)
    for yy in (-.044, .044): box(c + Vector((0, yy, 0)), (.05, .004, .012), nm, mat('reflector', '#e07b1c', .2), .001)
cyl(BB, X, .009, .13, 'crank', STEEL, 12)
# steering: fork, stem, swept bars, grips, levers, bell, lamp, basket-free front
CR = HB - AXIS * .035; box(CR, (.10, .03, .028), 'steer', CHROME, .009, (-.3, 0, 0))
for sd in (1, -1): path([CR + X * sd * .043, CR + X * sd * .046 - AXIS * .18, AX_F + X * sd * .05 + Vector((0, .035, .09)), AX_F + X * sd * .05], .011, 'steer', PAINT, 12, radii=[1.1, 1.05, .8, .65]); box(AX_F + X * sd * .05, (.006, .03, .032), 'steer', STEEL, .003); cyl(AX_F + X * sd * .062, X, .011, .012, 'steer', CHROME, 6); path([AX_F + X * sd * .058, AX_F + Vector((sd * .06, .09, .2)), AX_F + Vector((sd * .03, .12, R - .01))], .003, 'steer', STEEL, 6)
ST = HT + AXIS * .115; tube(HB, ST, .0125, 'steer', BAR, 16); CL = ST + Vector((0, -.06, .012)); tube(ST - AXIS * .012, CL, .013, 'steer', BAR, 14); cyl(CL, X, .018, .05, 'steer', BAR, 16, bev=.003)
def bar(sd): return [CL, CL + Vector((sd * .09, -.012, .006)), CL + Vector((sd * .2, .0, .055)), CL + Vector((sd * .275, .075, .062)), CL + Vector((sd * .305, .2, .045))]
for sd in (1, -1):
    B = bar(sd); path(B, .0112, 'steer', BAR, 14, 10); g0, g1 = B[3] + (B[4] - B[3]) * .12, B[4] + (B[4] - B[3]) * .06; path([g0, B[3] + (B[4] - B[3]) * .5 + Vector((sd * .006, 0, .002)), g1], .0185, 'steer', TAN, 16); cyl(g1, g1 - g0, .02, .008, 'steer', BLACK, 14)
    lv = B[3] + Vector((sd * -.004, -.035, -.012)); box(lv, (.022, .03, .024), 'steer', STEEL, .004); path([lv + Vector((sd * .012, -.012, -.004)), lv + Vector((sd * .035, .03, -.03)), lv + Vector((sd * .055, .12, -.026))], .0055, 'steer', CHROME, 8, radii=[1, .9, .7]); path([lv + Vector((0, -.015, 0)), CL + Vector((sd * .1, -.09, .05)), HB + Vector((sd * .02, -.03, .02))], .0028, 'steer', BLACK, 6)
bpy.ops.mesh.primitive_uv_sphere_add(radius=.027, segments=20, ring_count=10, location=CL + Vector((.1, -.012, .034))); o = bpy.context.active_object; o.scale.z = .75; put(o, 'steer', CHROME)
LP = CL + Vector((0, -.085, .03)); cyl(LP, (0, 1, .05), .044, .075, 'steer', BLACK, 24, .022, .004); cyl(LP + Vector((0, -.039, -.001)), (0, -1, 0), .040, .006, 'steer', LAMP, 24); tube(LP + Vector((0, .02, 0)), CL, .008, 'steer', BLACK, 8)
# helmet around the origin (head centre), +Z up, facing -Y
bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=24, radius=1); o = bpy.context.active_object; bm = bmesh.new(); bm.from_mesh(o.data)
bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -.08 - .16 * max(0, v.co.y)], context='VERTS')
kill = []
for f in bm.faces:
    c = f.calc_center_median(); a = math.atan2(c.x, c.y); band = abs(((a / math.tau * 14) % 1) - .5) < .22
    if .32 < c.z < .86 and band and abs(c.x) < .8 and abs(math.atan2(c.x, abs(c.y))) < 1.2: kill.append(f)
bmesh.ops.delete(bm, geom=kill, context='FACES'); bm.to_mesh(o.data); o.scale = (.098, .128, .098); bpy.ops.object.transform_apply(location=False)
md = o.modifiers.new('s', 'SOLIDIFY'); md.thickness = .02; md.offset = 1; md = o.modifiers.new('b', 'BEVEL'); md.width = .004; md.segments = 2; md.limit_method = 'ANGLE'; md = o.modifiers.new('u', 'SUBSURF'); md.levels = 1
for m in ('s', 'b', 'u'): bpy.ops.object.modifier_apply(modifier=m)
md = o.modifiers.new('d', 'DECIMATE'); md.ratio = .35; bpy.ops.object.modifier_apply(modifier='d'); put(o, 'helmet', mat('helmet', '#e9e5da', .35))
bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=14, radius=1); o = bpy.context.active_object; bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -.05], context='VERTS'); bm.to_mesh(o.data); o.scale = (.096, .126, .096); put(o, 'helmet', BLACK)
for sd in (1, -1): path([(sd * .094, -.03, 0), (sd * .085, -.035, -.09), (sd * .02, -.055, -.145)], .004, 'helmet', BLACK, 6)
piv = {'frame': Vector((0, 0, 0)), 'steer': HT, 'wheel_f': AX_F, 'wheel_r': AX_R, 'crank': BB, 'helmet': Vector((0, 0, 0)), 'pedal_l': BB + Vector((.074 + .058, 0, -.17)), 'pedal_r': BB + Vector((-.074 - .058, 0, .17))}
objs = {}
for k, L in GR.items():
    for o in L: select([o]); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    o = join(L, k); s.cursor.location = piv[k]; bpy.ops.object.origin_set(type='ORIGIN_CURSOR'); objs[k] = o; print(k, tris([o]))
# the parked ones: one light mesh, wheels with few spokes, and a far version
PK = []
for k in ('frame', 'steer', 'crank', 'pedal_l', 'pedal_r'):
    c = objs[k].copy(); c.data = objs[k].data.copy(); s.collection.objects.link(c); n = tris([c]); md = c.modifiers.new('d', 'DECIMATE'); md.ratio = min(1, {'frame': 2600, 'steer': 900, 'crank': 200, 'pedal_l': 60, 'pedal_r': 60}[k] / n); select([c]); bpy.ops.object.modifier_apply(modifier='d'); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True); PK.append(c)
GR['pk'] = []
for ax in (AX_F, AX_R):
    torus(ax, R - .022, .021, 'pk', RUB, 26, 6); torus(ax, R - .045, .009, 'pk', CHROME, 26, 4); cyl(ax, X, .02, .08, 'pk', CHROME, 8)
    for i in range(10): a = i / 10 * math.tau; tube(ax, ax + Vector((0, (R - .05) * math.cos(a), (R - .05) * math.sin(a))), .0018, 'pk', STEEL, 4)
for o in GR['pk']: select([o]); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
pk = join(PK + GR['pk'], 'clujbike'); s.cursor.location = (0, 0, 0); select([pk]); bpy.ops.object.origin_set(type='ORIGIN_CURSOR'); pf = lod(pk, 420); print('parked', tris([pk]), 'far', tris([pf]))
import json; g = bar(1); json.dump(dict(axis=list(AXIS), HT=list(HT), BB=list(BB), seat=list(SEAT + Vector((0, .02, .075))), grip=list((g[3] + g[4]) / 2), R=R, WB=WB), open('/w/build/bike.json', 'w'))
os.makedirs('/w/build/models', exist_ok=True); vpbr(list(objs.values()), ao=.25); export(list(objs.values()), '/w/build/models/bike.glb'); vpbr([pk, pf], ao=0); export([pk, pf], '/w/build/models/clujbike.glb')

if 'shot' in ARGS:
    m = bpy.data.materials['vpbr']; nt = m.node_tree; b = nt.nodes['Principled BSDF']; vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'Color'; nt.links.new(vc.outputs[0], b.inputs['Base Color']); b.inputs['Roughness'].default_value = .4
    pk.location = (0, 0, 0); pf.hide_render = True; objs['helmet'].hide_render = True; pk.hide_render = True; st = studio((0, 0, .5), 4.2, 78, 10, 62, (1300, 850)); shoot('/w/build/bike_a.jpg'); [bpy.data.objects.remove(o) for o in st]
    for o in objs.values(): o.hide_render = True
    pk.hide_render = False; studio((0, 0, .5), 4.2, -125, 14, 62, (1300, 850)); shoot('/w/build/bike_b.jpg')
