# The other vehicles of the player: a shared electric scooter (dark, green stem, no brand) and a naked motorcycle, with a full-face helmet.
# Same axes as bike.py: they point to -Y, +X is the rider's left, origin on the ground under the middle of the wheelbase.
# Exports build/models/rides.glb with the nodes sc_frame, sc_steer, sc_wheel_f, sc_wheel_r and mo_frame, mo_steer, mo_wheel_f, mo_wheel_r, mo_helmet. Measures for the game: src/bike.js (RIDES).
exec(open('/w/tools/blender/bike.py').read().split('# wheels\n')[0])
V = Vector; GR.clear()
for k in ('sc_frame', 'sc_steer', 'sc_wheel_f', 'sc_wheel_r', 'mo_frame', 'mo_steer', 'mo_wheel_f', 'mo_wheel_r', 'mo_helmet'): GR[k] = []
GREEN = mat('scgreen', '#27b36a', .35, .1); DARK = mat('scdark', '#1d1f21', .5, .2); GRIPT = mat('griptape', '#2a2b2d', .95); LAMPW = mat('lampw', '#f3f1e6', .15); REDL = mat('redl', '#b01a16', .25); ALU = mat('alu', '#9ba1a5', .35, .8); TANK = mat('tank', '#9c1512', .18, .15); ENG = mat('engine', '#3a3d40', .45, .6); EXH = mat('exh', '#b9b4aa', .25, 1); SEATM = mat('seatm', '#161617', .75); GOLD = mat('goldf', '#a8843c', .3, .8); ORANGE = mat('blinker', '#d8791c', .3); PLATE = mat('plate', '#e9ebea', .5); VISOR = mat('visor', '#0c0d10', .08, .2); SHELL = mat('mshell', '#e8e6e0', .25)
def shell(sec, g, m, n=20, sub=1):
    """body along Y from cross sections (y, z of the middle, half width, half height, squareness)"""
    me = bpy.data.meshes.new('b'); bm = bmesh.new(); R_ = []
    for y, z, w, h, p in sec: R_.append([bm.verts.new((w * math.copysign(abs(math.cos(a)) ** p, math.cos(a)), y, z + h * math.copysign(abs(math.sin(a)) ** p, math.sin(a)))) for a in (i / n * math.tau for i in range(n))])
    for a, b in zip(R_, R_[1:]):
        for i in range(n): bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(R_[0][::-1]); bm.faces.new(R_[-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); o = bpy.data.objects.new('b', me); s.collection.objects.link(o); select([o])
    if sub: md = o.modifiers.new('s', 'SUBSURF'); md.levels = sub; bpy.ops.object.modifier_apply(modifier='s')
    return put(o, g, m)
def strip(c, r, a0, a1, w, g, m, t=.006, n=14):
    """mudguard: a curved strip around the axle c"""
    me = bpy.data.meshes.new('g'); bm = bmesh.new(); L = []
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n; d = V((0, math.cos(a), math.sin(a))); L.append([bm.verts.new(c + d * (r + e) + X * x) for x, e in ((-w / 2, -.012), (-w / 4, .004), (w / 4, .004), (w / 2, -.012))])
    for p, q in zip(L, L[1:]):
        for i in range(3): bm.faces.new((p[i], p[i + 1], q[i + 1], q[i]))
    bm.to_mesh(me); o = bpy.data.objects.new('g', me); s.collection.objects.link(o); select([o]); md = o.modifiers.new('s', 'SOLIDIFY'); md.thickness = t; bpy.ops.object.modifier_apply(modifier='s'); return put(o, g, m)
# ---------------------------------------------------------------- electric scooter
r_, wb = .127, .92; F, B_ = V((0, -wb / 2, r_)), V((0, wb / 2, r_)); hb, ht = V((0, -.405, .235)), V((0, -.385, .375)); top = V((0, -.275, 1.13)); ax = (top - ht).normalized()
for g, c in (('sc_wheel_f', F), ('sc_wheel_r', B_)):
    torus(c, r_ - .024, .024, g, RUB, 40, 12, 1.05); cyl(c, X, r_ - .036, .036, g, ALU, 32, bev=.004); cyl(c, X, .05, .052, g, DARK, 24, bev=.004); cyl(c, X, .012, .1, g, STEEL, 10)
    for i in range(6): a = i / 6 * math.tau; box(c + V((0, .067 * math.cos(a), .067 * math.sin(a))), (.039, .02, .012), g, DARK, .002, (a, 0, 0))
shell([(-.30, .165, .062, .026, .55), (-.24, .158, .088, .030, .45), (.0, .155, .094, .031, .4), (.24, .155, .092, .031, .4), (.32, .165, .072, .028, .5)], 'sc_frame', DARK); box((0, .02, .1885), (.158, .50, .006), 'sc_frame', GRIPT, .002)
for sd in (1, -1): box((sd * .0935, .02, .157), (.004, .44, .018), 'sc_frame', GREEN, .001)
path([V((0, -.26, .168)), V((0, -.335, .20)), hb + V((0, .012, .055))], .034, 'sc_frame', DARK, 16, 6, radii=[1.25, 1.05, .95]); tube(hb, ht, .031, 'sc_frame', DARK, 20)
for sd in (1, -1): path([V((sd * .05, .27, .16)), V((sd * .062, .37, .15)), B_ + X * sd * .058], .013, 'sc_frame', DARK, 10); cyl(B_ + X * sd * .062, X, .016, .012, 'sc_frame', STEEL, 6)
strip(B_, r_ + .016, .25, 2.5, .062, 'sc_frame', GREEN); box(B_ + V((0, .155, .035)), (.045, .012, .028), 'sc_frame', REDL, .003, (.3, 0, 0)); box(B_ + V((0, .168, -.03)), (.07, .006, .09), 'sc_frame', PLATE, .002, (.25, 0, 0))
cr = hb - ax * .02; box(cr, (.115, .05, .035), 'sc_steer', DARK, .01)
for sd in (1, -1): path([cr + X * sd * .05, cr + X * sd * .055 + V((0, -.02, -.05)), F + X * sd * .052], .0135, 'sc_steer', DARK, 12); cyl(F + X * sd * .06, X, .014, .01, 'sc_steer', STEEL, 6)
strip(F, r_ + .014, .55, 2.7, .06, 'sc_steer', DARK); tube(ht - ax * .01, top - ax * .02, .0265, 'sc_steer', GREEN, 20, .023); cyl(ht + ax * .03, ax, .036, .07, 'sc_steer', DARK, 20, bev=.004); box(top - ax * .30 + V((0, -.034, 0)), (.05, .05, .13), 'sc_steer', DARK, .012, (-.14, 0, 0)); cyl(top - ax * .275 + V((0, -.064, 0)), (0, -1, .05), .021, .008, 'sc_steer', LAMPW, 20)
path([top + X * .27 + V((0, .035, .004)), top + X * .12 + V((0, .004, .012)), top + V((0, 0, .012)), top - X * .12 + V((0, .004, .012)), top - X * .27 + V((0, .035, .004))], .0135, 'sc_steer', DARK, 14, 8)
shell([(top.y - .055, top.z + .02, .03, .012, .6), (top.y - .02, top.z + .036, .042, .016, .5), (top.y + .045, top.z + .034, .042, .014, .5)], 'sc_steer', DARK); box(top + V((0, .012, .051)), (.052, .036, .003), 'sc_steer', LAMPW, .001, (.05, 0, 0))
for sd in (1, -1): cyl(top + X * sd * .215 + V((0, .024, .007)), (1, .12 * sd, 0), .0185, .115, 'sc_steer', RUB, 16, bev=.003); path([top + X * sd * .14 + V((0, -.005, .006)), top + X * sd * .17 + V((0, -.045, -.002)), top + X * sd * .26 + V((0, -.03, -.006))], .006, 'sc_steer', ALU, 8)
bpy.ops.mesh.primitive_uv_sphere_add(radius=.02, segments=14, ring_count=8, location=top + V((.105, -.004, .032))); put(bpy.context.active_object, 'sc_steer', GREEN)
path([top + V((.05, -.03, .0)), top + V((.03, -.07, -.18)), ht + V((.0, -.035, .02))], .004, 'sc_steer', DARK, 6)
# ---------------------------------------------------------------- motorcycle
r_, wb = .312, 1.42; F, B_ = V((0, -wb / 2, r_)), V((0, wb / 2, r_)); HT_, HB_ = V((0, -.455, .90)), V((0, -.515, .755)); ax = (HT_ - HB_).normalized()
for g, c, w in (('mo_wheel_f', F, .055), ('mo_wheel_r', B_, .078)):
    torus(c, r_ - w * .92, w * .92, g, RUB, 56, 14, 1.12 if g[-1] == 'f' else 1.2); torus(c, r_ - w * 1.75, .017, g, DARK, 48, 8, 2.6 if g[-1] == 'r' else 2.0); cyl(c, X, .045, .15, g, DARK, 24, bev=.006); cyl(c, X, .011, .24, g, STEEL, 10)
    for i in range(5):
        a = i / 5 * math.tau
        for e in (-.16, .16): tube(c + V((0, .04 * math.cos(a + e), .04 * math.sin(a + e))), c + V((0, (r_ - w * 1.8) * math.cos(a + e * .6), (r_ - w * 1.8) * math.sin(a + e * .6))), .0125, g, DARK, 8, .0095)
    for sd in ((1, -1) if g[-1] == 'f' else (-1,)):
        o = torus(c + X * sd * .072, .118, .03, g, ALU, 40, 4, .10); cyl(c + X * sd * .072, X, .062, .006, g, GOLD, 24)
    if g[-1] == 'r': cyl(c + X * .085, X, .095, .008, g, ALU, 36)
# engine, cases, cylinders with fins
shell([(-.23, .43, .10, .11, .5), (-.12, .40, .145, .15, .45), (.06, .40, .155, .155, .45), (.20, .42, .115, .12, .5)], 'mo_frame', ENG)
for sd in (1, -1): cyl((sd * .155, .03, .40), X, .095, .045, 'mo_frame', ALU, 28, bev=.012); cyl((sd * .182, .03, .40), X, .055, .012, 'mo_frame', ENG, 24, bev=.003); cyl((sd * .135, -.13, .385), X, .06, .05, 'mo_frame', ALU, 24, bev=.01)
for i in range(7): box((0, -.135 - i * .012, .545 + i * .023), (.27 - abs(i - 3) * .008, .20, .010), 'mo_frame', ENG, .003, (.45, 0, 0))
box((0, -.215, .725), (.25, .19, .06), 'mo_frame', ALU, .015, (.45, 0, 0)); box((0, -.345, .60), (.29, .035, .27), 'mo_frame', DARK, .008, (.18, 0, 0))
for i in range(9): box((0, -.366 + i * .0052, .50 + i * .025), (.27, .006, .008), 'mo_frame', ENG, .001, (.18, 0, 0))
# frame tubes
for sd in (1, -1):
    path([HB_ + X * sd * .03, V((sd * .135, -.32, .70)), V((sd * .165, -.05, .64)), V((sd * .13, .20, .50)), V((sd * .115, .24, .36))], .019, 'mo_frame', DARK, 12); path([HT_ + X * sd * .025 + V((0, .02, -.02)), V((sd * .12, -.2, .80)), V((sd * .12, .10, .72))], .015, 'mo_frame', DARK, 10); path([V((sd * .12, .12, .68)), V((sd * .115, .42, .76)), V((sd * .075, .70, .84))], .013, 'mo_frame', DARK, 10)
    path([V((sd * .10, .22, .40)), V((sd * .118, .45, .37)), B_ + X * sd * .115], .027, 'mo_frame', ALU, 12, 6, radii=[1.1, 1, .8]); box(B_ + X * sd * .125, (.02, .075, .05), 'mo_frame', STEEL, .006); cyl(B_ + X * sd * .14, X, .02, .014, 'mo_frame', STEEL, 6)
    tube(V((sd * .11, .19, .34)), V((sd * .235, .185, .335)), .012, 'mo_frame', ALU, 10); cyl((sd * .205, .186, .337), X, .017, .075, 'mo_frame', RUB, 12); box((sd * .13, .20, .42), (.012, .07, .17), 'mo_frame', ALU, .005)
    tube(V((sd * .06, .74, .80)), V((sd * .13, .755, .80)), .008, 'mo_frame', DARK, 8); cyl((sd * .14, .755, .80), (0, 1, 0), .02, .03, 'mo_frame', ORANGE, 12, bev=.004)
tube(HB_ - ax * .015, HT_ + ax * .01, .035, 'mo_frame', DARK, 20); tube(V((0, .30, .42)), V((0, .22, .68)), .032, 'mo_frame', REDL, 14); path([V((.105, .19, .39)), V((.112, .45, .405)), V((.10, .70, .41))], .009, 'mo_frame', STEEL, 6); path([V((.105, .19, .31)), V((.112, .45, .235)), V((.10, .70, .22))], .009, 'mo_frame', STEEL, 6)
# tank, seat, tail
shell([(-.40, .875, .055, .055, .8), (-.36, .895, .115, .095, .7), (-.24, .905, .155, .125, .65), (-.10, .895, .150, .120, .65), (.02, .865, .105, .085, .75), (.07, .845, .085, .06, .8)], 'mo_frame', TANK, 24); cyl((0, -.23, 1.028), (0, .06, 1), .034, .014, 'mo_frame', ALU, 24, bev=.004)
for sd in (1, -1): shell([(-.31, .86, .012, .05, .8), (-.22, .87, .02, .062, .7), (-.08, .86, .016, .05, .8)], 'mo_frame', DARK, 12).location.x = sd * .142
shell([(.00, .815, .09, .04, .6), (.10, .812, .125, .042, .5), (.26, .815, .145, .042, .5), (.38, .835, .13, .045, .55), (.52, .872, .11, .04, .6), (.66, .902, .075, .03, .7)], 'mo_frame', SEATM, 20); shell([(.12, .765, .10, .035, .6), (.34, .775, .118, .045, .55), (.56, .825, .10, .045, .6), (.72, .87, .07, .035, .7), (.79, .89, .035, .02, .8)], 'mo_frame', TANK, 20)
box((0, .79, .865), (.11, .02, .035), 'mo_frame', REDL, .008, (-.3, 0, 0)); path([V((0, .72, .82)), V((0, .80, .72)), V((0, .85, .62))], .012, 'mo_frame', DARK, 8, radii=[1.4, 1.1, .8]); box((0, .865, .61), (.17, .008, .12), 'mo_frame', PLATE, .003, (-.35, 0, 0)); strip(B_, r_ + .03, .9, 2.35, .15, 'mo_frame', DARK, .006)
# exhaust on the right-hand side
for x in (-.05, .05): path([V((x, -.33, .66)), V((x, -.42, .56)), V((x * .9, -.40, .32)), V((x * .6 - .02, -.24, .215)), V((-.06, .0, .20))], .021, 'mo_frame', EXH, 12)
path([V((-.06, -.02, .20)), V((-.12, .20, .21)), V((-.165, .36, .30))], .027, 'mo_frame', EXH, 14); path([V((-.165, .35, .295)), V((-.178, .48, .385)), V((-.185, .72, .52))], .046, 'mo_frame', DARK, 18, 6, radii=[.7, 1, 1]); cyl((-.186, .725, .523), (0, .85, .5), .047, .02, 'mo_frame', EXH, 20, .036)
# steering: fork, clamps, bars, lamp, instruments, mirrors, mudguard
for sd in (1, -1):
    a, b = HT_ + X * sd * .098 + ax * .05 + V((0, -.045, 0)), F + X * sd * .098 + V((0, .018, 0)); m_ = a.lerp(b, .45); tube(a, m_, .0245, 'mo_steer', GOLD, 16); tube(m_, b, .021, 'mo_steer', STEEL, 16); box(b + V((0, -.01, .0)), (.035, .06, .10), 'mo_steer', DARK, .01, (.38, 0, 0)); box(F + V((sd * .092, .10, .07)), (.03, .055, .09), 'mo_steer', GOLD, .008, (.6, 0, 0))
    B1 = HT_ + ax * .085 + V((0, -.03, 0)); path([B1, B1 + V((sd * .10, .0, .035)), B1 + V((sd * .22, .03, .07)), B1 + V((sd * .36, .10, .055))], .0125, 'mo_steer', DARK, 14, 8); g0, g1 = B1 + V((sd * .265, .048, .067)), B1 + V((sd * .385, .113, .052)); cyl((g0 + g1) / 2, g1 - g0, .0185, .125, 'mo_steer', RUB, 16, bev=.003); cyl(g1, g1 - g0, .021, .016, 'mo_steer', ALU, 14, bev=.004); path([g0 + V((sd * -.02, -.02, 0)), g0 + V((sd * .03, -.065, -.006)), g1 + V((0, -.055, -.008))], .0065, 'mo_steer', ALU, 8)
    path([B1 + V((sd * .235, .03, .075)), B1 + V((sd * .27, -.01, .17)), B1 + V((sd * .32, .0, .235))], .0065, 'mo_steer', DARK, 8); bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=20, ring_count=10, location=B1 + V((sd * .345, .005, .255))); o = bpy.context.active_object; o.scale = (.062, .016, .042); put(o, 'mo_steer', DARK); box(B1 + V((sd * .345, .0195, .255)), (.10, .003, .062), 'mo_steer', ALU, .001)
    tube(HT_ + V((sd * .07, -.09, -.03)), HT_ + V((sd * .16, -.10, -.03)), .008, 'mo_steer', DARK, 8); cyl(HT_ + V((sd * .17, -.10, -.03)), (0, 1, 0), .02, .035, 'mo_steer', ORANGE, 12, bev=.004)
for z in (.05, -.15): box(HT_ + ax * z + V((0, -.035, 0)), (.255, .075, .028), 'mo_steer', DARK, .008, (-.38, 0, 0))
LP = HT_ + V((0, -.165, -.045)); shell([(LP.y + .07, LP.z, .05, .05, 1), (LP.y + .03, LP.z, .083, .083, 1), (LP.y - .035, LP.z, .094, .094, 1), (LP.y - .045, LP.z, .092, .092, 1)], 'mo_steer', DARK, 24); cyl(LP + V((0, -.047, 0)), (0, -1, 0), .083, .008, 'mo_steer', LAMPW, 32, bev=.002); torus_ = cyl(LP + V((0, -.045, 0)), (0, -1, 0), .092, .008, 'mo_steer', EXH, 32)
shell([(HT_.y - .13, HT_.z + .10, .055, .014, .6), (HT_.y - .08, HT_.z + .115, .072, .018, .5), (HT_.y - .02, HT_.z + .118, .065, .014, .55)], 'mo_steer', DARK); box(HT_ + V((0, -.068, .136)), (.095, .055, .003), 'mo_steer', VISOR, .001, (-.1, 0, 0)); strip(F, r_ + .022, .75, 2.6, .115, 'mo_steer', TANK, .005)
for sd in (1, -1): path([F + X * sd * .092 + V((0, .02, .12)), F + X * sd * .062 + V((0, .015, r_ + .022))], .007, 'mo_steer', DARK, 8, 1)
# full-face helmet around the middle of the head
bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, radius=1); o = bpy.context.active_object; bm = bmesh.new(); bm.from_mesh(o.data)
for v in bm.verts:
    if v.co.z < -.35: v.co.z = -.35 - (abs(v.co.z) - .35) * .75; v.co.y *= 1.04
bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -.80], context='VERTS'); bm.to_mesh(o.data); o.scale = (.128, .155, .152); bpy.ops.object.transform_apply(location=False); put(o, 'mo_helmet', SHELL)
bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=24, radius=1); o = bpy.context.active_object; bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.delete(bm, geom=[v for v in bm.verts if not (-.34 < v.co.z < .36 and v.co.y < .02)], context='VERTS'); bm.to_mesh(o.data); o.scale = (.131, .159, .155); bpy.ops.object.transform_apply(location=False); put(o, 'mo_helmet', VISOR)
box((0, .0, .147), (.03, .16, .012), 'mo_helmet', TANK, .005); box((0, -.142, -.085), (.055, .012, .016), 'mo_helmet', VISOR, .003)
objs = {}
for k, L in GR.items():
    for o in L: select([o]); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    o = join(L, k); s.cursor.location = (0, 0, 0); bpy.ops.object.origin_set(type='ORIGIN_CURSOR'); objs[k] = o
LIM_ = dict(sc_frame=2600, sc_steer=3000, sc_wheel_f=1300, sc_wheel_r=1300, mo_frame=11000, mo_steer=6500, mo_wheel_f=3200, mo_wheel_r=3200, mo_helmet=1300)
for k, o in objs.items():
    n = tris([o])
    if n > LIM_[k]: select([o]); md = o.modifiers.new('d', 'DECIMATE'); md.ratio = LIM_[k] / n; bpy.ops.object.modifier_apply(modifier='d')
    print(k, n, '->', tris([o]))
vpbr(list(objs.values()), ao=.25); export(list(objs.values()), '/w/build/models/rides.glb')
m = bpy.data.materials['vpbr']; nt = m.node_tree; b = nt.nodes['Principled BSDF']; vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'Color'; nt.links.new(vc.outputs[0], b.inputs['Base Color'])
studio((0, 0, .6), 3.7, 62, 14, 45, (1000, 700)); cam = bpy.context.scene.camera
def view(n, show, t, d, az, el):
    for k, o in objs.items(): o.hide_render = not k.startswith(show)
    t = Vector(t); a, e = math.radians(az), math.radians(el); cam.location = t + d * Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))); cam.rotation_euler = (t - cam.location).to_track_quat('-Z', 'Y').to_euler(); shoot(f'/w/build/rides_{n}.jpg')
objs['mo_helmet'].location = (0, -.9, 1.35)
view(0, 'mo', (0, 0, .62), 3.5, 90, 6); view(1, 'mo', (0, 0, .62), 3.4, 32, 14); view(2, 'mo', (0, 0, .62), 3.4, -120, 12); view(3, 'sc', (0, 0, .6), 2.6, 90, 6); view(4, 'sc', (0, 0, .6), 2.6, 32, 14); view(5, 'sc', (0, 0, .6), 2.6, 215, 24)
from PIL import Image
S = Image.new('RGB', (1800, 840))
for k in range(6): S.paste(Image.open(f'/w/build/rides_{k}.jpg').resize((600, 420)), (k % 3 * 600, k // 3 * 420))
S.save('/w/build/rides.jpg', quality=88)
