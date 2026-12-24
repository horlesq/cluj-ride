# Street furniture and landmarks, all as vertex-coloured meshes (see vpbr in common.py).
#   build/models/props.glb      lamps, signals, benches, shelters, cafe sets, statues, chimneys, dormers ...
#   build/models/landmarks.glb  St Michael's tower, Matthias Corvinus group, Orthodox cathedral, National Theatre front, church towers
# Blender axes, metres, origin on the ground; things that have a front face -Y.
import sys; sys.path.insert(0, '/w/tools/blender')
from common import *
import bmesh, random
from PIL import Image
s = reset(); rng = random.Random(4)
IRON = mat('iron', '#1e2322', .5, .4); STEEL = mat('steel', '#8f9599', .35, .9); GAL = mat('galv', '#7f868a', .45, .7); WOOD = mat('wood', '#8d6238', .7); WOOD2 = mat('wood2', '#7a5230', .75); CONC = mat('conc', '#a8a59d', .9); STONE = mat('stone', '#cbbfa6', .9); STONE2 = mat('stone2', '#b5a88e', .92); BRONZE = mat('bronze', '#3c4a40', .5, .75); GREEN = mat('green', '#2c4a3a', .5); GLASS = mat('glass', '#5d7076', .08, .3)
BLACK = mat('black', '#161718', .6); WHITE = mat('white', '#e9e9e4', .6); RED = mat('redl', '#b3261a', .3, 0, '#ff3a22'); AMB = mat('amb', '#4a3512', .4); GRN = mat('grn', '#0f3a20', .4); LED = mat('led', '#fff2d2', .4, 0, '#ffedc4'); BLUE = mat('blue', '#1d4fa0', .5); LEAF = mat('leaf', '#4f6b33', .85); LEAF2 = mat('leaf2', '#3d5a2c', .85); FLO = mat('flo', '#c93a52', .8); FLO2 = mat('flo2', '#e0b040', .8); TERRA = mat('terra', '#a5553a', .85); CLOTH = mat('cloth', '#ffffff', .85); PAINTED.add('cloth'); COPPER = mat('copper', '#6f9a86', .6, .3); COPPERD = mat('copperd', '#4d5d56', .6, .3); ROOF = mat('roof', '#8a4630', .85); PLAS = mat('plas', '#eadfc4', .9); PLAS2 = mat('plas2', '#f3ecdb', .85); DARK = mat('dark', '#1c1f22', .4); GOLD = mat('gold', '#d8ac4c', .3, .9); BRICK = mat('brick', '#94604a', .9); CARD = mat('card', '#b98a58', .85)
CUR = []
def add(o, m, smooth=35):
    if m: o.data.materials.clear(); o.data.materials.append(m)
    select([o]); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if smooth: bpy.ops.object.shade_smooth_by_angle(angle=math.radians(smooth))
    CUR.append(o); return o
def box(c, sz, m, bev=.01, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c, rotation=rot); o = bpy.context.active_object; o.scale = sz; bpy.ops.object.transform_apply(location=False, rotation=False)
    if bev: md = o.modifiers.new('b', 'BEVEL'); md.width = bev; md.segments = 1; bpy.ops.object.modifier_apply(modifier='b')
    return add(o, m)
def cyl(c, r, h, m, seg=16, r2=None, rot=(0, 0, 0)): bpy.ops.mesh.primitive_cone_add(vertices=seg, radius1=r, radius2=r if r2 is None else r2, depth=h, location=Vector(c) + (Vector((0, 0, h / 2)) if rot == (0, 0, 0) else Vector((0, 0, 0))), rotation=rot); return add(bpy.context.active_object, m)
def ball(c, r, m, sc=(1, 1, 1), sub=2): bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=sub, radius=r, location=c); o = bpy.context.active_object; o.scale = sc; return add(o, m, 80)
def lathe(prof, m, seg=20, at=(0, 0, 0), smooth=40, rotz=0, sq=False):
    me = bpy.data.meshes.new('l'); bm = bmesh.new(); k = (math.sqrt(2) if sq else 1); rows = [[bm.verts.new((r * k * math.cos(i / seg * math.tau + rotz), r * k * math.sin(i / seg * math.tau + rotz), z)) for i in range(seg)] for r, z in prof]
    for p, q in zip(rows, rows[1:]):
        for j in range(seg): bm.faces.new((p[j], p[(j + 1) % seg], q[(j + 1) % seg], q[j]))
    bm.faces.new(rows[-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); o = bpy.data.objects.new('l', me); s.collection.objects.link(o); o.location = at; return add(o, m, smooth)
def tube(pts, r, m, seg=8, res=5):
    cu = bpy.data.curves.new('c', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r; cu.bevel_resolution = seg // 4; cu.use_fill_caps = True; cu.resolution_u = res; sp = cu.splines.new('BEZIER'); sp.bezier_points.add(len(pts) - 1)
    for b, p in zip(sp.bezier_points, pts): b.co = p; b.handle_left_type = b.handle_right_type = 'AUTO' if len(pts) > 2 else 'VECTOR'
    o = bpy.data.objects.new('c', cu); s.collection.objects.link(o); select([o]); bpy.ops.object.convert(target='MESH'); return add(bpy.context.active_object, m)
def shape(pts, th, m, holes=(), at=(0, 0, 0), rz=0, bev=.02):
    """Upright extruded outline (x, z), front face at y = 0 looking to -Y, th thick backwards."""
    cu = bpy.data.curves.new('p', 'CURVE'); cu.dimensions = '2D'; cu.fill_mode = 'BOTH'; cu.extrude = th / 2 - bev; cu.bevel_depth = bev; cu.bevel_resolution = 0; cu.offset = -bev
    for ring in [pts, *holes]:
        sp = cu.splines.new('POLY'); sp.points.add(len(ring) - 1); sp.use_cyclic_u = True
        for p, (x, y) in zip(sp.points, ring): p.co = (x, y, 0, 1)
    o = bpy.data.objects.new('p', cu); s.collection.objects.link(o); select([o]); bpy.ops.object.convert(target='MESH'); o = bpy.context.active_object; o.matrix_world = Matrix.Translation(at) @ Matrix.Rotation(rz, 4, 'Z') @ Matrix.Translation((0, th / 2, 0)) @ Matrix.Rotation(math.pi / 2, 4, 'X'); return add(o, m)
def arch(x0, y0, x1, y1, rise, n=12, pointed=False):
    c, w = (x0 + x1) / 2, (x1 - x0) / 2; ys = y1 - rise; pts = [(x0, y0), (x1, y0)]
    if pointed: R = (w * w + rise * rise) / (2 * w); a = math.asin(min(1, rise / R)); pts += [(x1 - R + R * math.cos(a * i / n), ys + R * math.sin(a * i / n)) for i in range(n + 1)] + [(x0 + R - R * math.cos(a * i / n), ys + R * math.sin(a * i / n)) for i in range(n - 1, -1, -1)]
    else: R = (w * w + rise * rise) / (2 * rise); cy = y1 - R; a = math.asin(min(1, w / R)); pts += [(c + R * math.sin(a - 2 * a * i / n), cy + R * math.cos(a - 2 * a * i / n)) for i in range(n + 1)]
    return pts
DONE = []
def done(name, group='props', ao=.4, far=None):
    global CUR
    o = join(CUR, name); CUR = []; o['ao'] = ao; o['group'] = group; o['far'] = far or 0; DONE.append(o); print(name, tris([o]), flush=True); return o
def scan(name, target, h=None, names=None, at=(0, 0, 0), rz=0, tint=1):
    """Poly Haven model: reduce, copy its texture colours into the vertices, scale to height h."""
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f'/w/raw/ph/{name}/{name}.gltf'); new = [o for o in bpy.data.objects if o not in before]; ms = [o for o in new if o.type == 'MESH' and (names is None or any(o.name.startswith(n) for n in names))]; bpy.context.view_layer.update(); out = []; tot = tris(ms)
    for o in ms:
        mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw; select([o]); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        if tot > target: d = o.modifiers.new('d', 'DECIMATE'); d.ratio = target / tot; bpy.ops.object.modifier_apply(modifier='d')
        im = None
        for sl in o.material_slots:
            b = sl.material.node_tree.nodes.get('Principled BSDF')
            for n in sl.material.node_tree.nodes:
                if n.type == 'TEX_IMAGE' and ('diff' in n.image.name or 'color' in n.image.name.lower() or 'col' in n.image.name): im = n.image
        me = o.data; uv = np.zeros(len(me.loops) * 2); me.uv_layers.active.data.foreach_get('uv', uv); uv = uv.reshape(-1, 2) % 1; a = np.asarray(Image.open(bpy.path.abspath(im.filepath)).convert('RGB').resize((256, 256), Image.BOX)).astype(float) / 255; c = a[((1 - uv[:, 1]) * 255).astype(int), (uv[:, 0] * 255).astype(int)]; c = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4) * tint
        at_ = me.attributes.new('tex', 'FLOAT_COLOR', 'CORNER'); at_.data.foreach_set('color', np.c_[c, np.ones(len(c))].ravel()); me.materials.clear(); me.materials.append(mat('scan_' + name, '#ffffff', .6, .3 if 'lamp' in name else 0)); me.polygons.foreach_set('material_index', np.zeros(len(me.polygons), int)); bpy.ops.object.shade_smooth_by_angle(angle=math.radians(50)); out.append(o)
    for o in new:
        if o not in out: bpy.data.objects.remove(o)
    P = np.array([v.co for o in out for v in o.data.vertices]); lo, hi = P.min(0), P.max(0); k = h / (hi[2] - lo[2]) if h else 1
    for o in out: o.matrix_world = Matrix.Translation(at) @ Matrix.Rotation(rz, 4, 'Z') @ Matrix.Scale(k, 4) @ Matrix.Translation((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])); select([o]); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True); CUR.append(o)

# ------------------------------------------------ street furniture
scan('street_lamp_01', 1800, 4.6); ball((0, 0, 4.12), .085, LED, (1, 1, 1.5), 1); done('lamp_old', far=1)
lathe([(.13, 0), (.13, .5), (.085, .56), (.06, 7.2), (.055, 7.6)], GAL, 10); tube([(0, 0, 7.5), (0, -.5, 7.95), (0, -1.6, 8.05)], .04, GAL, 6, 3); box((0, -1.85, 8.05), (.3, .75, .09), GAL, .03); box((0, -1.88, 8.0), (.22, .5, .02), LED, 0); done('lamp_new', far=1)
lathe([(.12, 0), (.12, .35), (.06, .4), (.055, 3.5)], GAL, 10)
def head(x, y, z, n=3, w=.3):
    box((x, y, z), (w, .2, n * .32 + .06), BLACK, .03)
    for i in range(n): zz = z + (n - 1) * .16 - i * .32; cyl((x, y - .105, zz), .1, .02, [RED, AMB, GRN][i if n == 3 else i * 2], 14, rot=(math.pi / 2, 0, 0)); tube([(x - .11, y - .1, zz + .02), (x - .08, y - .2, zz + .1), (x, y - .22, zz + .125), (x + .08, y - .2, zz + .1), (x + .11, y - .1, zz + .02)], .012, BLACK, 4, 2)
head(0, -.16, 2.95); head(-.26, 0, 2.3, 2, .26); done('signal')
for x in (-.75, .75): tube([(x, .2, 0), (x, .17, .3), (x, .12, .42), (x, -.2, .42), (x, -.24, 0)], .022, IRON, 6); tube([(x, .12, .42), (x, .2, .62), (x, .27, .86)], .02, IRON, 6); tube([(x, .2, .6), (x, -.05, .66), (x, -.22, .6), (x, -.23, .42)], .015, IRON, 6)
for i in range(5): box((0, -.2 + i * .082, .45 - .006 * abs(i - 2)), (1.75, .068, .032), WOOD if i % 2 else WOOD2, .006)
for i in range(4): box((0, .175 + i * .025, .56 + i * .085), (1.75, .028, .07), WOOD2 if i % 2 else WOOD, .006, (-.28, 0, 0))
done('bench')
lathe([(.2, .14), (.23, .16), (.25, .95), (.27, .98), (.27, 1.02), (.2, 1.05), (.12, 1.04)], GREEN, 16); cyl((0, 0, 0), .05, .15, IRON, 8); [box((.252 * math.cos(a), .252 * math.sin(a), .55), (.012, .03, .7), IRON, 0, (0, 0, a)) for a in [i / 12 * math.tau for i in range(12)]]; done('bin')
for y in (-.8, 0, .8): tube([(-.38, y, 0), (-.38, y, .62), (-.25, y, .8), (.25, y, .8), (.38, y, .62), (.38, y, 0)], .024, STEEL, 8, 4)
done('bikerack')
lathe([(.09, 0), (.09, .08), (.065, .12), (.055, .72), (.08, .76), (.08, .8), (.05, .84), (.055, .9), (.03, .95)], IRON, 12); done('bollard')
for x in (-1.9, 0, 1.9): box((x, .62, 1.22), (.07, .07, 2.44), GAL, .01)
for x in (-1.9, 1.9): box((x, -.55, 1.22), (.06, .06, 2.44), GAL, .01); box((x, .05, 1.35), (.02, 1.05, 1.7), GLASS, 0)
box((-.95, .62, 1.35), (1.8, .02, 1.7), GLASS, 0); box((.95, .62, 1.35), (1.8, .02, 1.7), GLASS, 0); box((0, 0, 2.5), (4.2, 1.7, .1), GAL, .03); box((0, -.84, 2.5), (4.2, .03, .2), BLUE, .005); [box((-.4, .3 - i * .1, .48), (2.4, .085, .03), WOOD, .005) for i in range(4)]; [box((x, .2, .24), (.05, .3, .46), GAL, .005) for x in (-1.4, .6)]; box((2.0, -.62, 1.5), (.05, .05, 3.0), GAL, 0); box((2.0, -.66, 2.75), (.45, .03, .45), BLUE, .01); box((2.0, -.68, 2.75), (.25, .01, .25), WHITE, 0); done('shelter')
scan('outdoor_table_chair_set_01', 2600, .86); done('cafe')
lathe([(1.55, 2.25), (1.5, 2.29), (.03, 2.85)], CLOTH, 8, smooth=0); lathe([(1.55, 2.08), (1.552, 2.26)], CLOTH, 8, smooth=0); cyl((0, 0, 0), .025, 2.95, STEEL, 8); lathe([(.32, 0), (.32, .07), (.06, .1), (.05, .3)], CONC, 14); done('parasol')
scan('planter_box_01', 700, .55)
for i in range(46): x, y = rng.uniform(-.48, .48), rng.uniform(-.17, .17); ball((x, y, .55 + rng.uniform(0, .16)), rng.uniform(.05, .1), rng.choice([LEAF, LEAF, LEAF2, FLO, FLO2]), (1, 1, .8), 1)
done('planter')
lathe([(.32, 0), (.4, .5), (.44, .52), (.44, .6), (.36, .6)], TERRA, 16); [ball((rng.uniform(-.25, .25), rng.uniform(-.25, .25), .75 + rng.uniform(-.05, .5) * (1 - k / 60)), rng.uniform(.1, .2), rng.choice([LEAF, LEAF2]), (1, 1, 1), 1) for k in range(26)]; done('pot')
scan('utility_box_01', 700, 1.12); done('utilbox')
box((0, 0, .17), (.4, .3, .28), CARD, .01); box((0, 0, .315), (.06, .302, .004), WOOD, 0); done('parcel')
lathe([(.03, 0), (.03, 2.6)], GAL, 8); box((0, -.03, 2.45), (.55, .015, .55), BLUE, .01); shape([(-.2, 2.25), (.2, 2.25), (0, 2.62)], .006, WHITE, at=(0, -.045, 0), bev=.001); done('sign_cross')
lathe([(.03, 0), (.03, 2.4)], GAL, 8); cyl((0, -.03, 2.3), .3, .015, BLUE, 24, rot=(math.pi / 2, 0, 0)); [cyl((x, -.042, 2.24), .085, .01, WHITE, 14, rot=(math.pi / 2, 0, 0)) for x in (-.11, .11)]; box((0, -.044, 2.33), (.2, .008, .03), WHITE, 0, (0, .3, 0)); box((0.02, -.044, 2.28), (.03, .008, .14), WHITE, 0, (0, .4, 0)); done('sign_bike')
# roof pieces
box((0, 0, .7), (.55, .75, 1.7), BRICK, .01); box((0, 0, 1.58), (.68, .88, .1), CONC, .01); [cyl((0, y, 1.6), .1, .35, TERRA, 8, .08) for y in (-.2, .2)]; done('chimney')
box((0, .8, .55), (1.3, 1.9, 1.3), PLAS2, .01); shape([(-.42, .15), (.42, .15), (.42, 1.0), (-.42, 1.0)], .05, DARK, at=(0, -.17, 0)); [box((x, -.18, .57), (w, .05, h), WHITE, .005) for x, w, h in ((-.46, .09, 1.0), (.46, .09, 1.0), (0, .05, .9))]; box((0, -.18, 1.07), (1.0, .06, .09), WHITE, .005); shape([(-.85, 1.18), (.85, 1.18), (0, 1.78)], 2.3, ROOF, at=(0, -.3, 0), bev=.03); shape([(-.62, 1.2), (.62, 1.2), (0, 1.64)], .05, PLAS2, at=(0, -.33, 0)); done('dormer')
cyl((0, 0, 0), .02, 2.2, GAL, 5); [box((0, 0, 1.3 + i * .22), (.9 - i * .12, .012, .012), GAL, 0) for i in range(4)]; box((0, .3, 1.2), (.012, .8, .012), GAL, 0); done('antenna')

# flat slatted bench, dark bin, planter, tree guard, flags as on Bulevardul Eroilor and Piata Unirii; pole for trolley wires
DGREY = mat('dgrey', '#33373a', .6, .3); MAHO = mat('maho', '#6d4030', .65)
for x in (-.85, .85): box((x, 0, .2), (.07, .42, .4), DGREY, .01)
[box((0, -.19 + i * .095, .43), (1.95, .075, .045), MAHO, .008) for i in range(5)]; done('bench_flat')
lathe([(.2, 0), (.21, .85), (.23, .87), (.23, .9), (.17, .9), (.16, .75)], DGREY, 18); done('bin_dark')
box((0, 0, .32), (1.1, .55, .62), DGREY, .02); [ball((rng.uniform(-.45, .45), rng.uniform(-.18, .18), .68 + rng.uniform(0, .18)), rng.uniform(.1, .19), rng.choice([LEAF, LEAF2]), (1, 1, .9), 1) for _ in range(22)]; done('planter_dark')
lathe([(.19, 0), (.17, .3), (.15, .35), (.1, 7.9)], mat('polec', '#a3a29c', .9), 10); done('wire_pole')
ball((0, 0, 5.72), .055, LED, (1, 1, 1.3), 1); tube([(0, 0, 5.78), (0, 0, 5.95)], .012, BLACK, 4, 1); done('bulb')
RO1, RO2, RO3, EUB, EUY = mat('ro1', '#0a2f8f', .8), mat('ro2', '#f2c500', .8), mat('ro3', '#c4122b', .8), mat('eub', '#0b3a9e', .8), mat('euy', '#f7cf12', .7)
def cloth(x0, w, z0, z1, m, y=0): 
    me = bpy.data.meshes.new('f'); bm = bmesh.new(); g = [[bm.verts.new((x0 + w * i / 6, y + .045 * math.sin((x0 + w * i / 6) * 4.5) * abs(x0 + w * i / 6), z)) for z in (z0, z1)] for i in range(7)]; [bm.faces.new((g[i][0], g[i + 1][0], g[i + 1][1], g[i][1])) for i in range(6)]; bm.to_mesh(me); o = bpy.data.objects.new('f', me); s.collection.objects.link(o); md = o.modifiers.new('s', 'SOLIDIFY'); md.thickness = .012; select([o]); bpy.ops.object.modifier_apply(modifier='s'); add(o, m, 60)
for i, m in enumerate((RO1, RO2, RO3)): cloth(.1 + i * .47, .47, 3.0, 3.95, m)
cloth(-1.5, 1.4, 3.0, 3.95, EUB); [box((-.8 + .3 * math.cos(a), sy, 3.475 + .3 * math.sin(a)), (.075, .012, .075), EUY, 0, (0, .78, 0)) for a in [i / 12 * math.tau for i in range(12)] for sy in (-.06, .06)]
tube([(-1.55, 0, 3.98), (1.55, 0, 3.98)], .018, DGREY, 5, 1); done('flags')

# ------------------------------------------------ people in bronze and stone, a standing horse
def figure(who, m, h, at=(0, 0, 0), rz=0, arms=(1.0, 1.0), legs=(0, 0), knee=(0, 0), fore=(.2, .2), target=2600, scale=1):
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f'/w/build/people/{who}.glb'); new = [o for o in bpy.data.objects if o not in before]; rig = next(o for o in new if o.type == 'ARMATURE'); o = next(x for x in new if x.type == 'MESH' and '_far' not in x.name and x.parent is not None)
    def turn(b, axis, a):
        pb = rig.pose.bones[b]; M = pb.matrix.copy(); R = Matrix.Rotation(a, 4, axis); hd = M.to_translation(); pb.matrix = Matrix.Translation(hd) @ R @ Matrix.Translation(-hd) @ M; bpy.context.view_layer.update()
    turn('LeftArm', 'Y', .75 * arms[0]); turn('RightArm', 'Y', -.75 * arms[1]); turn('LeftForeArm', 'X', -fore[0]); turn('RightForeArm', 'X', -fore[1]); turn('LeftUpLeg', 'X', -legs[0]); turn('RightUpLeg', 'X', -legs[1]); turn('LeftLeg', 'X', knee[0]); turn('RightLeg', 'X', knee[1])
    if legs[0]: turn('LeftUpLeg', 'Y', -.42); turn('RightUpLeg', 'Y', .42)
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); n = bpy.data.objects.new('fig', me); s.collection.objects.link(n); n.matrix_world = o.matrix_world
    for x in new: bpy.data.objects.remove(x)
    select([n]); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True); z = [v.co.z for v in me.vertices]; k = h / (max(z) - min(z)); z0 = min(z)
    n.matrix_world = Matrix.Translation(at) @ Matrix.Rotation(rz, 4, 'Z') @ Matrix.Scale(k, 4) @ Matrix.Translation((0, 0, -z0)); return add(n, m, 60)
def horse(m, at=(0, 0, 0), k=1):
    mb = bpy.data.metaballs.new('h'); mb.resolution = .05; mb.threshold = .35; o = bpy.data.objects.new('h', mb); s.collection.objects.link(o)
    def limb(pts, rs):
        for (a, b), (r0, r1) in zip(zip(pts, pts[1:]), zip(rs, rs[1:])):
            a, b = Vector(a), Vector(b); n = max(2, int((b - a).length / (.55 * min(r0, r1))))
            for i in range(n): e = mb.elements.new(); e.co = a.lerp(b, i / n); e.radius = (r0 + (r1 - r0) * i / n) * 1.55
    limb([(0, -.62, 1.22), (0, -.3, 1.2), (0, .3, 1.2), (0, .68, 1.27), (0, .8, 1.2)], [.27, .33, .32, .31, .24]); limb([(0, -.62, 1.32), (0, -.88, 1.66), (0, -1.02, 1.93)], [.25, .17, .13]); limb([(0, -1.0, 1.97), (0, -1.2, 1.84), (0, -1.38, 1.66)], [.135, .115, .075]); limb([(0, -.75, 1.65), (0, -.9, 1.95), (0, -.98, 2.08)], [.06, .06, .05])
    for x, f, h in ((.17, -.62, 0), (-.17, -.66, .28)): limb([(x, f + .04, 1.05), (x, f - .02 - h * .9, .66 + h * .35), (x, f - h * .55, .36 + h * .4), (x, f + .02 - h * .2, .1 + h)], [.15, .085, .055, .05]); limb([(x, f - .02 - h * .1, .08 + h), (x, f - .05 - h * .2, .03 + h)], [.065, .07])
    for x, d in ((.18, .06), (-.18, -.08)): limb([(x, .68 + d, 1.05), (x, .6 + d, .75), (x, .78 + d, .52), (x, .72 + d, .1)], [.2, .115, .065, .052]); limb([(x, .7 + d, .08), (x, .66 + d, .03)], [.065, .07])
    limb([(0, .95, 1.33), (0, 1.12, 1.05), (0, 1.1, .6)], [.07, .09, .05])
    for x in (.055, -.055): limb([(x, -1.0, 2.08), (x, -1.0, 2.18)], [.035, .02])
    select([o]); bpy.ops.object.convert(target='MESH'); o = bpy.context.active_object; o.matrix_world = Matrix.Translation(at) @ Matrix.Scale(k, 4); d = o.modifiers.new('d', 'DECIMATE'); n = tris([o]); d.ratio = min(1, 5200 / n); bpy.ops.object.modifier_apply(modifier='d'); return add(o, m, 80)
# plain memorials: bust, standing bronze, plaque stone
lathe([(.42, 0), (.42, .15), (.32, .2), (.3, 1.45), (.36, 1.5), (.36, 1.6)], STONE, 4, rotz=math.pi / 4, smooth=20); ball((0, 0, 2.02), .17, BRONZE, (1, 1.12, 1.35), 3); lathe([(.13, 1.6), (.3, 1.66), (.27, 1.76), (.1, 1.84), (.08, 1.95)], BRONZE, 16); done('bust')
lathe([(1.0, 0), (1.0, .2), (.72, .25), (.68, 1.75), (.8, 1.8), (.8, 1.95)], STONE, 4, rotz=math.pi / 4, smooth=20); figure('victor', BRONZE, 2.7, (0, 0, 1.95)); done('statue_man')
lathe([(1.0, 0), (1.0, .2), (.72, .25), (.68, 1.4), (.8, 1.45), (.8, 1.6)], STONE2, 4, rotz=math.pi / 4, smooth=20); figure('elena', BRONZE, 2.5, (0, 0, 1.6)); done('statue_woman')

# ------------------------------------------------ landmarks
L = 'landmarks'
def lancet(w, h, m=DARK, fr=STONE2, at=(0, 0, 0), rz=0, louv=False, fw=.22):
    o = arch(-w / 2, 0, w / 2, h, w * .95, pointed=True); g = arch(-w / 2 - fw, -.1, w / 2 + fw, h + fw * 1.7, w * .95 + fw, pointed=True); M = Matrix.Rotation(rz, 3, 'Z'); shape(g, .5, fr, [o], Vector(at) + M @ Vector((0, -.18, 0)), rz, .05); shape(o, .1, m, (), Vector(at) + M @ Vector((0, -.04, 0)), rz, .005); shape([(-.06, 0), (.06, 0), (.06, h * .74), (-.06, h * .74)], .2, fr, at=Vector(at) + M @ Vector((0, -.12, 0)), rz=rz)
    if louv: [box(Vector(at) + M @ Vector((0, -.08, .3 + i * .42)), (w, .16, .05), GAL, 0, (.6, 0, rz)) for i in range(int(h * .72 / .42))]
def pinnacle(x, y, z, r, h, m=STONE): lathe([(r, z), (r, z + h * .3), (r * 1.25, z + h * .32), (r * 1.1, z + h * .37), (.03, z + h)], m, 4, (x, y, 0), 15, math.pi / 4, True); ball((x, y, z + h), r * .28, m, (1, 1, 1.3), 1); [ball((x + sx * r * .62 * (1 - t), y + sy * r * .62 * (1 - t), z + h * (.37 + .6 * t)), r * .17, m, (1, 1, 1), 1) for t in (.15, .4, .65) for sx in (1, -1) for sy in (1, -1)]
# ---- modelled after street photos (ZX Streetview on Panoramax); sizes measured in them
LIME = mat('lime', '#cdbfa2', .92); LIME2 = mat('lime2', '#bfae8f', .93); SLATE = mat('slate', '#6b5a52', .6, .2); CREAM = mat('cream_st', '#e3d6b4', .9); CREAM2 = mat('cream_st2', '#d6c69e', .9); LEAD = mat('lead', '#5b6166', .5, .5); OCHRE = mat('ochre', '#dfa75c', .88); PALE = mat('pale', '#efd9ae', .85); BRICKR = mat('brickr', '#b4583d', .9); RUST = mat('rust', '#8c3b26', .6, .2); GRAN = mat('gran', '#b9b4aa', .85); GRAN2 = mat('gran2', '#a7a197', .88); HEDGE = mat('hedge', '#3f5a2a', .9); HEDGE2 = mat('hedge2', '#4d6b31', .9); POOL = mat('pool', '#4fa3a8', .08); PINK = mat('pinkst', '#b99a8c', .85); GREYST = mat('greyst', '#8f958f', .8); WHITEP = mat('whitep', '#f2efe6', .85); YEL = mat('yel', '#e8ab35', .88); MOSS = mat('moss', '#6d7f5c', .9)
def ngon(prof, m, n, at=(0, 0, 0), rot=None, smooth=15): return lathe([(r / math.cos(math.pi / n), z) for r, z in prof], m, n, at, smooth, math.pi / n if rot is None else rot)
def hedge_ring(rx, ry, w, h, gaps=(), n=60, y0=0, x0=0):
    for i in range(n):
        a = i / n * math.tau
        if any(abs((a - g + math.pi) % math.tau - math.pi) < .09 for g in gaps): continue
        r = rng.uniform(.92, 1.06); ball((x0 + rx * math.cos(a), y0 + ry * math.sin(a), h * .48), w * r, HEDGE if i % 3 else HEDGE2, (1, 1, h / w * .56), 2)
def fine(o, cuts=5): # shading is stored in the corners: big faces need more of them, or corners hidden in a buttress darken the whole wall
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > 3], cuts=cuts, use_grid_fill=True); bm.to_mesh(o.data); bm.free(); return o
# St Michael's tower: buttressed square, octagonal belfry from 40 m, slate spire to 78 m, cross
for i, (z0, z1, w0, w1) in enumerate(((-4, 15.5, 5.6, 5.35), (15.5, 28, 5.2, 4.95), (28, 40, 4.8, 4.55))):
    fine(ngon([(w0, z0), (w1, z1 - .5), (w1 + .3, z1 - .35), (w1 + .3, z1), (w1 - .1, z1 + .15)], LIME, 4))
    for sx in (1, -1):
        for sy in (1, -1):
            for t in range(3): zz = z0 + (z1 - z0) * (t + .5) / 3; k = 1.55 - i * .25 - t * .12; w = w0 + (w1 - w0) * (t + .5) / 3; box((sx * (w - .15), sy * (w - .15), zz), (k * 1.5, k * 1.5, (z1 - z0) / 3 + .05), LIME2 if t % 2 else LIME, .12, (0, 0, math.pi / 4))
for k in range(4):
    rz = k * math.pi / 2; M = Matrix.Rotation(rz, 3, 'Z'); P = lambda x, y, z: M @ Vector((x, y, z))
    lancet(1.5, 5.0, at=P(0, -5.52, 6), rz=rz, fr=LIME2); lancet(1.6, 5.4, at=P(0, -5.12, 18.6), rz=rz, fr=LIME2); ring = [(1.15 * math.cos(t / 20 * math.tau), 1.15 * math.sin(t / 20 * math.tau)) for t in range(20)]; shape(ring, .3, LIME2, [[(x * .72, y * .72) for x, y in ring]], P(0, -4.86, 33.6), rz, .03); shape([(x * .74, y * .74) for x, y in ring], .1, DARK, (), P(0, -4.74, 33.6), rz, .01); [box(P(0, -4.82, 33.6), (1.6, .08, .1), LIME2, 0, (0, t * math.pi / 4, rz)) for t in range(4)]
    box(P(0, -4.75, 40.6), (9.6, .5, .5), LIME, .08); [box(P(x, -4.75, 41.2), (.22, .22, .9), LIME, .02) for x in np.linspace(-4.4, 4.4, 9)]; box(P(0, -4.75, 41.75), (9.6, .4, .2), LIME, .04)
    pinnacle(*P(4.55, -4.55, 39.8), .55, 5.5, LIME)
fine(ngon([(3.95, 40), (3.75, 52.5), (4.0, 52.8), (4.0, 53.2), (3.65, 53.4), (3.5, 60.6), (3.95, 61), (3.95, 61.6), (3.5, 61.9)], LIME, 8), 4)
for k in range(8):
    rz = k * math.pi / 4; M = Matrix.Rotation(rz, 3, 'Z'); P = lambda x, y, z: M @ Vector((x, y, z)); lancet(1.5, 7.2, at=P(0, -3.9, 43.3), rz=rz, louv=True, fr=LIME2); a = rz + math.pi / 8; tube([(4.15 * math.cos(a), 4.15 * math.sin(a), 40), (3.85 * math.cos(a), 3.85 * math.sin(a), 61)], .2, LIME2, 6, 1)
    if k % 2 == 0: cyl(P(0, -3.68, 57), 1.35, .12, WHITE, 24, rot=(math.pi / 2, 0, rz)); [box(P(1.12 * math.sin(t / 12 * math.tau), -3.76, 57 + 1.12 * math.cos(t / 12 * math.tau)), (.08, .04, .26), BLACK, 0, (0, t / 12 * math.tau, rz)) for t in range(12)]; box(P(.25, -3.78, 57.2), (.7, .04, .1), BLACK, 0, (0, -.7, rz)); box(P(0, -3.78, 57.45), (.08, .04, 1.05), BLACK, 0, (0, .1, rz))
ngon([(3.7, 61.7), (3.3, 62.6), (.16, 77.2)], SLATE, 8); ball((0, 0, 77.4), .32, GOLD); box((0, 0, 78.9), (.12, .12, 2.8), GOLD, 0); box((0, 0, 79.4), (1.1, .12, .12), GOLD, 0); done('st_michael_tower', L, 2.0)
# Matthias Corvinus: round bastion, stone ramp behind, two groups of captains with banners, clipped hedge. The king rides towards -Y.
ngon([(6.2, -.4), (6.2, .35), (5.7, .4), (5.7, .75), (5.2, .8)], GRAN, 24); lathe([(2.75, .75), (2.7, 1.2), (2.45, 1.35), (2.05, 5.3), (2.3, 5.6), (2.42, 5.75), (2.42, 6.35), (2.2, 6.4), (2.2, 6.55), (.1, 6.55)], GRAN, 28, smooth=35)
for i in range(18): a = i / 18 * math.tau; box((2.38 * math.cos(a), 2.38 * math.sin(a), 5.55), (.3, .34, .6), GRAN2, .04, (0, 0, a))
for z in np.arange(1.7, 5.3, .55): lathe([(2.45 - (z - 1.35) * .101 + .012, z), (2.45 - (z - 1.35) * .101 + .012, z + .05)], GRAN2, 28)
box((0, -2.36, 3.9), (1.5, .1, .85), GRAN2, .02, (-.1, 0, 0))
RAMP0 = len(CUR); shape([(1.4, .75), (8.0, .75), (8.0, 1.6), (6.6, 1.9), (4.8, 3.6), (3.2, 5.0), (1.6, 5.7)], 2.0, GRAN, [arch(2.6, .8, 4.6, 3.2, 1.0)], (-1.0, 0, 0), math.pi / 2, .08)
for x in (-1.6, 1.6): ngon([(.85, .7), (.8, 1.9), (.95, 2.05), (.95, 2.45), (.7, 2.5)], GRAN, 8, (x, 7.6, 0)); [box((x + .8 * math.cos(a), 7.6 + .8 * math.sin(a), 2.62), (.3, .34, .3), GRAN, .03, (0, 0, a)) for a in [i / 6 * math.tau for i in range(6)]]
tube([(-1.5, 8.3, 2.0), (0, 8.5, 1.35), (1.5, 8.3, 2.0)], .07, BLACK, 6)
for o_ in CUR[RAMP0:]: o_.matrix_world = Matrix.Rotation(math.pi / 2, 4, 'Z') @ o_.matrix_world; select([o_]); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)     # the ramp leads up from the king's right, in the west
K = 2.05; horse(BRONZE, (0, .1, 6.5), K); figure('andrei', BRONZE, 1.95 * K, (0, .2, 6.5 + 1.36 * K - .98 * K), 0, (1.05, .85), (1.15, 1.15), (.75, .75), (.9, 1.0)); ball((0, .06, 6.5 + 1.36 * K + .9 * K), .3, BRONZE, (1.1, 1.2, .8)); tube([(-.62, -.3, 6.5 + 1.25 * K), (-.75, 1.4, 6.5 + 1.05 * K)], .045, BRONZE, 5); lathe([(1.0, 0), (.75, 1.0), (.42, 1.9)], BRONZE, 12, (0, .75, 6.5 + 1.2 * K))
for s_ in (1, -1):
    for x, y, w, r, hh in ((3.6, -1.6, 'mihai', .5, 2.75), (3.3, .1, 'victor', .8, 2.85), (4.3, -.4, 'andrei', 1.2, 2.6)): figure(w, BRONZE, hh, (s_ * x, y, .78), s_ * r, (.9, .5), fore=(.5, .9)); lathe([(.75, 0), (.55, 1.0), (.35, 1.9)], BRONZE, 10, (s_ * x, y + .25, .78))
    tube([(s_ * 3.0, -.9, 1.0), (s_ * 2.75, -.3, 7.2)], .05, BRONZE, 6); shape([(0, 0), (.9, -.5), (1.15, -1.9), (.75, -2.7), (.3, -2.2), (0, -2.5)], .12, BRONZE, at=(s_ * 2.8 - (1.0 if s_ > 0 else 0), -.35, 6.9), rz=.3 * s_, bev=.03); [box((s_ * (3.4 + i * .5), -2.6 + (i % 2) * .5, .95), (.9, .8, .3), BRONZE, .12, (.2, .3 * s_, i)) for i in range(3)]
hedge_ring(7.4, 9.6, .85, 1.05, (math.pi * .5, math.pi * 1.5, .3, 2.84), 54, 1.6); lathe([(9.4, 0), (9.4, .22), (9.0, .24), (9.0, .02)], GRAN2, 48, (0, 1.2, 0)); done('matei_corvin_src', L, 1.2); o = DONE.pop(); n = lod(o, 21000, 'matei_corvin'); n['ao'], n['group'], n['far'] = 1.2, L, 1; bpy.data.objects.remove(o); DONE.append(n)
# the Capitoline Wolf on its column
box((0, 0, .3), (2.6, 2.6, .7), GRAN, .05); box((0, 0, 2.6), (1.5, 1.3, 4.0), GRAN2, .05); box((0, 0, 4.7), (1.95, 1.75, .35), GRAN, .05); box((0, 0, 4.95), (2.2, 1.5, .18), GRAN2, .03)
mb = bpy.data.metaballs.new('w'); mb.resolution = .05; mb.threshold = .35; o_ = bpy.data.objects.new('w', mb); s.collection.objects.link(o_)
def wl(p, q, r0, r1): p, q = Vector(p), Vector(q); n = max(2, int((q - p).length / (.5 * min(r0, r1)))); [setattr(e, 'radius', (r0 + (r1 - r0) * i / n) * 1.55) or setattr(e, 'co', p.lerp(q, i / n)) for i in range(n) for e in [mb.elements.new()]]
wl((0, -.55, .82), (0, .55, .78), .2, .17); wl((0, -.6, .9), (.1, -.95, 1.02), .15, .12); wl((.1, -.95, 1.02), (.2, -1.2, .92), .1, .06); [wl((x, y, .75), (x, y + d, .08), .09, .05) for x, y, d in ((.13, -.55, -.05), (-.13, -.5, .06), (.13, .5, .06), (-.13, .55, -.04))]; wl((0, .62, .8), (0, .85, .35), .05, .04); [wl((x, -.9, 1.12), (x, -.9, 1.24), .04, .025) for x in (.03, .16)]
[wl((x, y, .3), (x, y + .1, .62), .1, .08) for x, y in ((.05, -.12), (-.05, .22))]; select([o_]); bpy.ops.object.convert(target='MESH'); o_ = bpy.context.active_object; o_.location = (0, 0, 5.0); add(o_, BRONZE, 80); done('lupa', L, .5)
# Avram Iancu: figure on a carved column carried by stone hands, three leaning alphorns, round fountain
lathe([(9.5, -.3), (9.5, .15), (9.1, .16), (9.1, .3), (8.7, .31), (8.7, .75), (8.2, .76), (8.2, .35)], PINK, 48); cyl((0, 0, .2), 8.2, .32, POOL, 48); ngon([(4.2, .3), (4.2, 1.1), (3.6, 1.15), (3.6, 1.5), (3.2, 1.55)], PINK, 12); ngon([(1.7, 1.5), (1.7, 2.3), (1.4, 2.35)], GREYST, 8)
for i in range(3):
    a = i / 3 * math.tau + .5; c_, s_ = math.cos(a), math.sin(a); box((1.0 * c_, 1.0 * s_, 5.0), (1.0, 1.2, 5.8), GREYST, .22, (0, 0, a)); box((1.75 * c_, 1.75 * s_, 8.3), (2.2, 1.6, 1.3), GREYST, .3, (0, -.45, a)); tube([(1.5 * c_, 1.5 * s_, 8.4), (3.3 * c_, 3.3 * s_, 15.6)], .16, SLATE, 8, 1); tube([(3.1 * c_, 3.1 * s_, 14.6), (3.5 * c_, 3.5 * s_, 16.4)], .27, SLATE, 8, 1)
for i in range(9): z = 8.6 + i * 1.05; r = 1.12 - i * .055; box((0, 0, z + .5), (r * 1.7, r * 1.7, 1.1), PINK if i % 2 else GRAN2, .14, (0, 0, i * .5)); [box((r * .9 * math.cos(q), r * .9 * math.sin(q), z + .5), (.5, .6, .7), PINK, .12, (0, .2, q)) for q in [i * 1.3 + k * 2.1 for k in range(3)]]
figure('victor', GREYST, 4.3, (0, 0, 18.0), .3, (.75, .75)); lathe([(1.0, 0), (.85, 1.6), (.62, 2.9)], GREYST, 12, (0, .12, 18.0)); done('avram_iancu', L, .9)
# Orthodox cathedral, entrance towards -Y: cream stone, two front towers with lanterns, round gable, great drum and dome
def lantern(x, y, z, k=1.0):
    ngon([(2.0 * k, z), (2.0 * k, z + .5), (1.7 * k, z + .6)], CREAM2, 8, (x, y, 0)); cyl((x, y, z + .5), 1.15 * k, 3.4 * k, DARK, 12)
    for i in range(8): a = i / 8 * math.tau + math.pi / 8; q = Vector((x + 1.62 * k * math.cos(a), y + 1.62 * k * math.sin(a), 0)); cyl((q.x, q.y, z + .55), .2 * k, 3.2 * k, CREAM, 8); a2 = i / 8 * math.tau; w = .52 * k; shape([(-w * 1.2, 2.2 * k), (w * 1.2, 2.2 * k), (w * 1.2, 3.6 * k), (-w * 1.2, 3.6 * k)], .3, CREAM, [arch(-w * .8, 2.21 * k, w * .8, 3.0 * k, w * .8, 6)], (x + 1.6 * k * math.cos(a2), y + 1.6 * k * math.sin(a2), z + .5), a2 + math.pi / 2, .02)
    ngon([(1.95 * k, z + 4.0 * k), (2.15 * k, z + 4.15 * k), (2.15 * k, z + 4.4 * k), (1.8 * k, z + 4.5 * k)], CREAM2, 8, (x, y, 0)); lathe([(1.75 * k * math.cos(t), z + 4.5 * k + 1.7 * k * math.sin(t)) for t in np.linspace(0, 1.4, 7)] + [(.3 * k, z + 6.3 * k), (.12, z + 7.2 * k)], LEAD, 16, (x, y, 0), 60); box((x, y, z + 7.9 * k), (.1, .1, 1.5), GOLD, 0); box((x, y, z + 8.15 * k), (.7, .1, .1), GOLD, 0)
def wall_arch(w, h, at, rz, m=DARK, fr=CREAM2, f=.28): o = arch(-w / 2, 0, w / 2, h, w / 2, 8); shape(arch(-w / 2 - f, -f, w / 2 + f, h + f, w / 2 + f, 10), .3, fr, [o], Vector(at) + Matrix.Rotation(rz, 3, 'Z') @ Vector((0, -.16, 0)), rz, .04); shape(o, .1, m, (), Vector(at) + Matrix.Rotation(rz, 3, 'Z') @ Vector((0, -.05, 0)), rz, .005)
box((0, 1.5, 6.5), (17.5, 30, 17), CREAM, .12); [box((0, 1.5, z), (17.62, 30.12, .12), CREAM2, 0) for z in np.arange(.8, 14.5, .95)]; box((0, 1.5, 15.2), (18.4, 30.9, .5), CREAM2, .1); box((0, 1.5, 14.6), (18.0, 30.5, .5), CREAM, .06); box((0, 2.5, 7.6), (24, 11.5, 18.2), CREAM, .12); box((0, 2.5, 16.9), (24.8, 12.3, .5), CREAM2, .1); box((0, 2, 17.6), (12.5, 27, 3.2), CREAM, .1); shape([(-6.6, 0), (6.6, 0), (0, 2.6)], 27, LEAD, (), (0, -11.5, 19.0), 0, .05)
for sx in (1, -1):
    x = sx * 6.3; ngon([(3.15, -2), (3.15, 17.0), (3.45, 17.2), (3.45, 17.6), (3.2, 17.8), (3.2, 18.6), (3.6, 18.9), (3.6, 19.4), (2.7, 19.6)], CREAM, 4, (x, -13.6, 0)); [ngon([(3.19, z), (3.19, z + .12)], CREAM2, 4, (x, -13.6, 0)) for z in np.arange(1.0, 17, .95)]; lantern(x, -13.6, 19.5); lantern(x, 13.5, 16.8, .95); ngon([(2.7, 14), (2.7, 17)], CREAM, 8, (x, 13.5, 0)); [wall_arch(.7, 4.6, (x, -16.76, 7), 0)]; wall_arch(.7, 4.6, (sx * 9.46, -13.6, 7), sx * math.pi / 2)
    for y in (-7, 11, 14): wall_arch(1.1, 5.6, (sx * 8.76, y, 5), sx * math.pi / 2)
    for y in (0, 2.5, 5): wall_arch(1.3, 6.4 if y == 2.5 else 5, (sx * 12.02, y, 6), sx * math.pi / 2)
o = arch(-3.1, 0, 3.1, 21.6, 3.1, 16); shape([(-3.3, -1), (3.3, -1), (3.3, 19), (2.6, 20.6), (0, 22.3), (-2.6, 20.6), (-3.3, 19)], 1.2, CREAM, (), (0, -14.6, 0), 0, .1); shape(arch(-3.0, 0, 3.0, 9.2, 3.0, 16), .35, CREAM2, [arch(-2.5, .3, 2.5, 8.7, 2.5, 16)], (0, -14.85, 9.6), 0, .05)
for x, h in ((-1.35, 5.2), (0, 6.6), (1.35, 5.2)): wall_arch(.8, h, (x, -14.66, 10), 0, fr=CREAM2, f=.18)
[wall_arch(1.5, 3.6, (x, -14.7, .9), 0, m=WOOD2) for x in (-2.0, 0, 2.0)]
box((0, -17.6, 4.95), (8.2, 5.2, .14), IRON, .03, (.05, 0, 0)); [tube([(x, -20, .6), (x, -20, 4.8)], .06, IRON, 6, 1) for x in (-3.9, -1.3, 1.3, 3.9)]; [tube([(x, -20, 3.9), (x, -18.8, 4.75)], .05, IRON, 5, 1) for x in (-3.9, 3.9)]; [box((0, -17.6 - i * .42, .62 - i * .15), (16 + i, 6.0, .16), GRAN, .02) for i in range(5)]
ngon([(6.3, 18.5), (6.3, 21), (6.0, 21.3), (6.0, 22)], CREAM, 16, (0, 2.5, 0)); lathe([(4.5, 21.5), (4.5, 28.4)], CREAM, 32, (0, 2.5, 0)); lathe([(5.5, 21.8), (5.5, 22.4)], CREAM2, 32, (0, 2.5, 0))
for i in range(18): a = i / 18 * math.tau; cyl((5.15 * math.cos(a), 2.5 + 5.15 * math.sin(a), 22.4), .24, 4.2, CREAM, 8); a2 = (i + .5) / 18 * math.tau; shape([(-.95, 0), (.95, 0), (.95, 1.5), (-.95, 1.5)], .5, CREAM, [arch(-.62, .01, .62, .75, .62, 6)], (5.35 * math.cos(a2), 2.5 + 5.35 * math.sin(a2), 26.5), a2 + math.pi / 2, .02); shape(arch(-.42, 0, .42, 3.6, .42, 6), .1, DARK, (), (4.56 * math.cos(a2), 2.5 + 4.56 * math.sin(a2), 22.8), a2 + math.pi / 2, .005)
lathe([(5.6, 27.9), (5.9, 28.2), (5.9, 28.7), (5.2, 28.9)], CREAM2, 36, (0, 2.5, 0)); lathe([(5.15 * math.cos(t), 28.8 + 4.9 * math.sin(t)) for t in np.linspace(0, 1.36, 11)], LEAD, 36, (0, 2.5, 0), 60); lantern(0, 2.5, 33.2, .62); done('cathedral', L, 2.2)
# National Theatre: the whole front, 27 m wide, looking to -Y; stands before the map's outline
box((0, 5, 6.2), (27, 12, 16.4), OCHRE, .1); [box((0, 5, z), (27.1, 12.1, .1), PALE, 0) for z in np.arange(.9, 5.4, .55)]; box((0, 5, 5.9), (27.6, 12.6, .45), PALE, .08); box((0, 5, 13.9), (27.9, 12.9, .7), PALE, .12); box((0, 5, 14.6), (27.2, 12.2, .8), OCHRE, .06); [box((-13.2 + i * .66, -1.35, 13.3), (.26, .3, .4), PALE, .02) for i in range(41)]
for sx in (1, -1):
    x = sx * 9.6; box((x, -.6, 6.4), (7.0, 2.2, 15.6), OCHRE, .1); box((x, -.6, 13.9), (7.5, 2.7, .7), PALE, .12); box((x, -.6, 5.9), (7.4, 2.6, .45), PALE, .08); [box((x + d, -1.75, 9.8), (.75, .25, 7.4), PALE, .06) for d in (-3.0, 3.0)]; wall_arch(2.3, 4.6, (x, -1.72, 7), 0, m=BRICKR, fr=PALE, f=.35); shape(arch(-.8, 0, .8, 3.7, .8), .1, DARK, (), (x, -1.86, 7.3), 0, .01); box((x, -1.72, 12.5), (2.8, .16, .9), BRICKR, .03); box((x, -1.74, 3.0), (1.6, .2, 2.4), DARK, .03); box((x, -1.7, 4.4), (2.2, .4, .3), PALE, .05)
    ngon([(2.75, 14.3), (2.75, 15.3), (2.5, 15.5), (2.5, 19.3), (2.9, 19.6), (2.9, 20.1), (2.3, 20.3), (1.7, 21.8), (.9, 22.4), (.9, 22.8)], PALE, 4, (x, .8, 0))
    for k in range(4): rz = k * math.pi / 2; M = Matrix.Rotation(rz, 3, 'Z'); C = Vector((x, .8, 0)); wall_arch(1.5, 3.0, C + M @ Vector((0, -2.52, 15.8)), rz, fr=OCHRE); [cyl(C + M @ Vector((d, -2.65, 15.5)), .2, 3.7, WHITEP, 8) for d in (-1.35, 1.35)]
    horse(BRONZE, (x - .7, .6, 22.7), .85); horse(BRONZE, (x + .7, .6, 22.7), .85); figure('elena', BRONZE, 2.3, (x, 1.8, 22.8))
R_ = 6.0; shape([(-6.2, 0)] + [(R_ * 1.03 * math.cos(t), 13.0 + 5.4 * math.sin(t)) for t in np.linspace(math.pi, 0, 24)][::-1][::-1] + [(6.2, 0)], 2.0, OCHRE, (), (0, -1.45, 0), 0, .1); shape([(R_ * math.cos(t), 12.2 + 5.6 * math.sin(t)) for t in np.linspace(0, math.pi, 24)] + [((R_ - .75) * math.cos(t), 12.2 + 4.85 * math.sin(t)) for t in np.linspace(math.pi, 0, 24)], .8, PALE, (), (0, -1.95, 0), 0, .12)
o = arch(-3.9, 0, 3.9, 8.6, 3.9, 20); shape(arch(-4.6, -.3, 4.6, 9.3, 4.6, 20), .7, PALE, [o], (0, -1.85, 6.4), 0, .12); shape(o, .1, DARK, (), (0, -1.5, 6.4), 0, .01); [box((x, -1.6, 8.9), (.35, .4, 5.0), PALE, .05) for x in (-2.4, -.8, .8, 2.4)]; box((0, -1.6, 11.2), (7.8, .4, .5), PALE, .06); [box((x, -1.6, 13.0), (.2, .25, 3.0), PALE, .02) for x in (-1.9, 0, 1.9)]; box((0, -1.8, 7.4), (7.4, .8, .9), PALE, .06)
ball((0, -1.9, 18.4), .9, WHITEP, (1.5, .5, 1.1)); [figure('ioana', WHITEP, 2.2, (x, -1.6, 16.6 if abs(x) < 4 else 14.9), 0) for x in (-3.4, 3.4, -6.0, 6.0)]
box((0, -3.3, 4.7), (11.5, 4.6, .22), RUST, .06, (.06, 0, 0)); [box((-5.6 + i * .8, -5.6, 4.62), (.5, .08, .4), RUST, .02) for i in range(15)]; [tube([(x, -5.3, 4.8), (x, -1.4, 7.0)], .05, RUST, 5, 1) for x in (-5, -1.7, 1.7, 5)]; [shape(arch(-1.1, 0, 1.1, 3.7, .5), .12, BRICKR, [], (x, -1.5, .3), 0, .02) for x in (-3.2, 0, 3.2)]; [shape(arch(-.85, .1, .85, 3.4, .4), .06, DARK, [], (x, -1.56, .3), 0, .01) for x in (-3.2, 0, 3.2)]
[box((0, -3.5 - i * .5, .3 - i * .16), (18, 5, .17), GRAN, .02) for i in range(7)]; done('theatre', L, 2.0)
# Church of the Transfiguration on Bulevardul Eroilor: white and yellow Baroque front with its tower
box((0, .6, 6.6), (13.2, 1.6, 16), YEL, .08); [box((x, -.3, 6.4), (1.25, .5, 15.4), WHITEP, .06) for x in (-6.0, -2.7, 2.7, 6.0)]; box((0, -.1, 14.2), (14, 2.2, .7), WHITEP, .12); box((0, -.2, 1.0), (13.8, .6, .8), GRAN, .05); shape([(-6.6, 0), (6.6, 0), (6.4, 1.2), (4.6, 1.6), (3.3, 3.4), (2.9, 6.2), (-2.9, 6.2), (-3.3, 3.4), (-4.6, 1.6), (-6.4, 1.2)], 1.4, YEL, (), (0, -.1, 14.5), 0, .1)
for x in (-4.4, 0, 4.4): wall_arch(1.5 if x else 2.2, 4.2 if x else 5.0, (x, -.24, 7.2), 0, fr=WHITEP)
shape(arch(-1.1, 0, 1.1, 4.0, .5), .15, WOOD, (), (0, -.36, .1), 0, .03); [wall_arch(1.4, 3, (x, -.24, 2), 0, m=PALE, fr=WHITEP) for x in (-4.4, 4.4)]
ngon([(2.9, 13), (2.9, 20.5), (3.2, 20.8), (3.2, 21.2), (2.75, 21.4), (2.65, 27.6), (3.1, 28), (3.1, 28.6), (2.7, 28.8)], WHITEP, 8, (0, 2.6, 0), smooth=15)
for k in range(8): rz = k * math.pi / 4; M = Matrix.Rotation(rz, 3, 'Z'); C = Vector((0, 2.6, 0)); (wall_arch(1.2, 3.6, C + M @ Vector((0, -2.72, 22.4)), rz, fr=YEL) if k % 2 == 0 else shape([(-.8, 0), (.8, 0), (.8, 4.6), (-.8, 4.6)], .08, YEL, (), C + M @ Vector((0, -2.72, 22)), rz, .02)); shape([(-.8, 0), (.8, 0), (.8, 4.8), (-.8, 4.8)], .08, YEL, (), C + M @ Vector((0, -2.94, 15.2)), rz, .02)
lathe([(2.95, 28.7), (2.7, 29.6), (1.8, 30.6), (1.5, 31.2)], MOSS, 16, (0, 2.6, 0), 50); ngon([(1.3, 31), (1.3, 33.6), (1.55, 33.8), (1.5, 34.2), (.9, 34.9), (.2, 35.8), (.08, 36.8)], YEL, 8, (0, 2.6, 0), smooth=40); box((0, 2.6, 37.4), (.09, .09, 1.5), GOLD, 0); box((0, 2.6, 37.6), (.7, .09, .09), GOLD, 0); done('transfiguration', L, 1.6)

# generic Baroque church tower, 7 m wide, about 38 m with the cross
lathe([(3.5, -3), (3.5, 8.6), (3.8, 8.8), (3.8, 9.1), (3.4, 9.2), (3.4, 17.2), (3.7, 17.4), (3.7, 17.7), (3.25, 17.8), (3.25, 24.2), (3.75, 24.6), (3.95, 25.0), (3.7, 25.1)], PLAS, 4, rotz=math.pi / 4, sq=True, smooth=15)
for k in range(4):
    rz = k * math.pi / 2; M = Matrix.Rotation(rz, 3, 'Z'); P = lambda x, y, z: M @ Vector((x, y, z))
    for z0, z1, w in ((0, 8.5, 3.5), (9.3, 17.1, 3.4), (17.9, 24.1, 3.25)): [box(P(sx * (w - .45), -w - .02, (z0 + z1) / 2), (.7, .22, z1 - z0), PLAS2, .03, (0, 0, rz)) for sx in (1, -1)]
    for z0, h, w, d in ((11, 3.6, 1.3, 3.4), (18.6, 4.4, 1.7, 3.25)): o = arch(-w / 2, 0, w / 2, h, w / 2); g = arch(-w / 2 - .25, -.25, w / 2 + .25, h + .25, w / 2 + .25); shape(g, .3, PLAS2, [o], P(0, -d - .12, z0), rz, .04); shape(o, .1, DARK, (), P(0, -d - .01, z0), rz, .005); [box(P(0, -d - .03, z0 + .3 + i * .36), (w, .12, .05), WOOD2, 0, (.6, 0, rz)) for i in range(int(h / .4))]
    cyl(P(0, -3.3, 16), .8, .1, WHITE, 24, rot=(math.pi / 2, 0, rz)); box(P(.12, -3.37, 16.15), (.42, .03, .07), BLACK, 0, (0, -.8, rz)); box(P(0, -3.37, 16.25), (.05, .03, .62), BLACK, 0, (0, .15, rz))
lathe([(3.75, 25.1), (3.5, 25.8), (2.5, 26.9), (2.0, 27.6), (2.35, 28.6), (2.45, 29.4), (2.0, 30.6), (1.2, 31.5), (.85, 32)], COPPER, 8, rotz=math.pi / 8, smooth=50); lathe([(.8, 32), (.8, 33.4), (1.1, 33.5), (.95, 33.9), (.55, 34.5), (.2, 35.2), (.08, 36.4)], COPPERD, 8, rotz=math.pi / 8, smooth=50); ball((0, 0, 36.5), .28, GOLD); box((0, 0, 37.5), (.1, .1, 1.8), GOLD, 0); box((0, 0, 37.8), (.85, .1, .1), GOLD, 0); done('church_tower', L, 1.5)
# Silver corner dome of the twin Status palaces (origin at the eave) and the corner tower of the Continental (origin on the ground), sizes read from street photos
SILV = mat('silver', '#9aa1a6', .45, .6); PALY = mat('paly', '#d9c48a', .9)
lathe([(4.7, -.6), (4.95, -.1), (4.95, .3), (4.5, .35), (4.5, 1.9), (4.8, 2.0), (4.8, 2.3)], PALY, 28); lathe([(4.6, 2.3), (4.35, 3.6), (4.25, 4.6), (3.9, 6.2), (3.1, 7.7), (2.0, 8.9), (1.0, 9.6), (.9, 10.0)], SILV, 28, smooth=60); lathe([(.9, 10), (.75, 11.2), (1.05, 11.3), (.7, 11.9), (.2, 12.4), (.07, 13.4)], SILV, 12, smooth=50); ball((0, 0, 13.5), .2, SILV)
for k in range(8): a = k * math.pi / 4; box((4.45 * math.sin(a), -4.45 * math.cos(a), 3.6), (1.25, .7, 1.7), SILV, .15, (0, 0, a)); box((4.8 * math.sin(a), -4.8 * math.cos(a), 3.55), (.7, .12, 1.05), DARK, .02, (0, 0, a))
done('palace_dome', L, 1.0)
ngon([(4.6, 0), (4.6, 15.2), (5.1, 15.5), (5.1, 16.0), (4.5, 16.1), (4.5, 21.6), (5.2, 22.0), (5.2, 22.5)], CREAM, 8); ngon([(4.7, 22.5), (4.5, 23.6), (4.0, 25.2), (3.0, 26.6), (2.55, 27.2)], SILV, 8, smooth=50); ngon([(2.4, 27.2), (2.3, 30.4), (2.75, 30.6), (2.6, 31.1), (1.7, 32.2), (1.0, 32.8)], SILV, 8, smooth=40); ngon([(.8, 32.8), (.75, 34.2), (1.0, 34.3), (.4, 35.2), (.06, 37)], SILV, 8); ball((0, 0, 37), .22, SILV)
for k in range(8):
    rz = k * math.pi / 4; M = Matrix.Rotation(rz, 3, 'Z'); P = lambda x, y, z: M @ Vector((x, y, z)); wall_arch(1.5, 3.4, P(0, -4.55, 17.2), rz); wall_arch(.8, 1.9, P(0, -2.35, 27.9), rz, fr=SILV, f=.12); cyl(P(0, -4.45, 23.9), .5, .2, DARK, 16, rot=(math.pi / 2, 0, rz)); [box(P(0, -4.62, z), (1.5, .14, 2.3), DARK, .02, (0, 0, rz)) for z in (2.4, 7.2, 11.6)]
done('corner_tower', L, 1.5)
# Dome of the newer Orthodox churches (origin on the roof), a wayside cross, and the tall steel cross on the citadel hill
lathe([(2.3, -1.2), (2.3, 3.2), (2.6, 3.35), (2.6, 3.7), (2.35, 3.75)], CREAM, 16); lathe([(2.5, 3.75), (2.75, 4.5), (2.6, 5.5), (1.95, 6.5), (1.05, 7.3), (.42, 8.0), (.2, 8.7), (.1, 9.2)], SILV, 20, smooth=60); box((0, 0, 10.1), (.12, .12, 1.9), GOLD, 0); box((0, 0, 10.4), (.95, .12, .12), GOLD, 0); box((0, 0, 9.75), (.5, .1, .1), GOLD, 0)
for k in range(8): rz = k * math.pi / 4; M = Matrix.Rotation(rz, 3, 'Z'); wall_arch(.62, 2.0, M @ Vector((0, -2.3, .7)), rz, f=.12)
done('ortho_dome', L, 1.0)
box((0, 0, .25), (1.3, 1.3, .5), GRAN); box((0, 0, 2.3), (.26, .22, 3.8), GRAN2); box((0, 0, 3.2), (1.6, .22, .26), GRAN2); done('cross', L, .5)
for z, w in ((.3, 9), (.9, 7.4), (1.5, 5.8)): ngon([(w / 2, z - .3), (w / 2, z + .3)], GRAN, 8)
for sx in (1, -1):
    for sy in (1, -1): box((sx * .75, sy * .75, 12.4), (.22, .22, 21.4), GAL); [box((sx * (1.5 + k * 1.5), sy * .75, z), (3.0 - k * .1, .2, .2), GAL) for k in range(2) for z in (15.8, 17.3)]
for n in range(14): z = 2.4 + n * 1.5; [box((s * .75, 0, z), (.1, 1.5, .1), GAL, 0, (0, 0, 0)) for s in (1, -1)]; [box((0, s * .75, z), (1.5, .1, .1), GAL, 0) for s in (1, -1)]; box((0, .75, z + .75), (2.1, .08, .08), GAL, 0, (0, .78 if n % 2 else -.78, 0)); box((0, -.75, z + .75), (2.1, .08, .08), GAL, 0, (0, .78 if n % 2 else -.78, 0))
for s in (1, -1): [box((s * x, 0, z), (.14, 1.5, .14), GAL, 0) for x in (2.2, 3.7, 4.5) for z in (15.8, 17.3)]; [box((s * 4.5, y, 16.55), (.2, .2, 1.7), GAL, 0) for y in (.75, -.75)]
done('heroes_cross', L, 1.0)
# ------------------------------------------------ bake and export
for g in ('props', 'landmarks'):
    os_ = [o for o in DONE if o['group'] == g]
    for o in os_:
        tex = o.data.attributes.get('tex'); keep = None
        if tex: keep = np.zeros(len(o.data.loops) * 4); tex.data.foreach_get('color', keep); keep = keep.reshape(-1, 4)[:, :3]; o.data.attributes.remove(tex)
        for x in DONE: x.hide_render = x is not o
        vpbr([o], ao=o['ao'], samples=96, ground=True, smooth=1)
        if keep is not None and keep.any():
            c = np.zeros(len(keep) * 4); o.data.color_attributes['Color'].data.foreach_get('color', c); c = c.reshape(-1, 4); m = keep.sum(1) > 0; c[m, :3] = keep[m] * c[m, :3]; o.data.color_attributes['Color'].data.foreach_set('color', c.ravel())
    for o in DONE: o.hide_render = False
    out = list(os_)
    for o in os_:
        t = tris([o]); lim = 260 if g == 'props' else 5000
        if g == 'landmarks' or t > 420: out.append(lod(o, lim))
    export(out, f'/w/build/models/{g}.glb')
    for o in out[len(os_):]: o.hide_render = True
m = bpy.data.materials['vpbr']; nt = m.node_tree; b = nt.nodes['Principled BSDF']; vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'Color'; nt.links.new(vc.outputs[0], b.inputs['Base Color'])
x = 0
for o in DONE:
    if o['group'] == 'props': w = max(.9, o.dimensions.x); o.location = (x + w / 2, 0 if o.dimensions.z < 3 else 1.5, 0); x += w + .5
    else: o.hide_render = True
st = studio((x / 2, 0, 1.5), x * .92, 0, 9, 42, (2400, 560)); shoot('/w/build/props.jpg')
for o in st: bpy.data.objects.remove(o)
x = 0
for o in DONE:
    if o['group'] == 'props': o.hide_render = True
    else: o.hide_render = False; w = o.dimensions.x; k = 30 / o.dimensions.z if o.name == 'matei_corvin' else 1; o.scale = (k,) * 3; o.location = (x + w * k / 2, 0, 0); x += w * k + 5
studio((x / 2, 0, 28), 190, -14, 5, 50, (2000, 1100)); shoot('/w/build/landmarks.jpg')
