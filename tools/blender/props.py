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
# St Michael's tower: 11 m square, 76 m to the spire top, cross to 80 m
Wt = 10.6; zs = [0, 17, 31, 43.5]; ws = [Wt, Wt - .5, Wt - 1.0]
for i in range(3):
    w, z0, z1 = ws[i], zs[i], zs[i + 1]; lathe([(w / 2, z0 - (4 if i == 0 else 0)), (w / 2, z1 - .7), (w / 2 + .35, z1 - .45), (w / 2 + .35, z1 - .1), (w / 2 - .1, z1)], STONE, 4, rotz=math.pi / 4, sq=True, smooth=15)
    for sx in (1, -1):
        for sy in (1, -1):
            for dx, dy, bx, by in ((sx * w / 2, sy * (w / 2 - .85), 1.5 - i * .35, 1.5), (sx * (w / 2 - .85), sy * w / 2, 1.5, 1.5 - i * .35)): box((dx, dy, (z0 + z1) / 2 - 1.4 - (2 if i == 0 else 0)), (bx, by, z1 - z0 - 2.2 + (4 if i == 0 else 0)), STONE2, .08); shape([(-.75, 0), (.75, 0), (0, 1.5)], .9, STONE, at=(dx + (sx * .1 if abs(dx) > abs(dy) else 0), dy + (sy * .1 if abs(dy) > abs(dx) else 0) , z1 - 2.5), rz=0 if abs(dy) > abs(dx) else math.pi / 2)
for k in range(4):
    rz = k * math.pi / 2; M = Matrix.Rotation(rz, 3, 'Z'); P = lambda x, y, z: M @ Vector((x, y, z))
    lancet(1.5, 8, at=P(0, -ws[0] / 2, 6), rz=rz); lancet(2.3, 8.5, at=P(0, -ws[1] / 2, 19.2), rz=rz)
    for x in (-1.75, 1.75): lancet(1.7, 9.2, at=P(x, -ws[2] / 2, 32.2), rz=rz, louv=True)
    shape([(-3.9, 0), (3.9, 0), (0, 7.6)], .7, STONE, [[(-1.3 + 1.3 * 0 + 1.5 * math.cos(t / 12 * math.tau) + 1.3, 2.5 + 1.5 * math.sin(t / 12 * math.tau)) for t in range(12)]], P(0, -ws[2] / 2 - .15, 43.3), rz, .1); cyl(P(0, -ws[2] / 2 + .18, 45.8), 1.52, .12, WHITE, 28, rot=(math.pi / 2, 0, rz)); [box(P(1.28 * math.sin(t / 12 * math.tau), -ws[2] / 2 + .1, 45.8 + 1.28 * math.cos(t / 12 * math.tau)), (.09, .04, .3), BLACK, 0, (0, t / 12 * math.tau, rz)) for t in range(12)]; box(P(.3, -ws[2] / 2 + .08, 46.05), (.8, .04, .12), BLACK, 0, (0, -.7, rz)); box(P(0, -ws[2] / 2 + .08, 46.35), (.09, .04, 1.2), BLACK, 0, (0, .1, rz)); pinnacle(*P(0, -ws[2] / 2 - .1, 50.6), .28, 2.6)
    for sx in (1,): pinnacle(*P(ws[2] / 2 - .2, -ws[2] / 2 + .2, 43.4), 1.0, 11.5)
lathe([(4.1, 43.4), (4.1, 48.5), (4.35, 48.7), (4.2, 49.2), (3.7, 51), (.22, 76)], STONE2, 8, rotz=math.pi / 8, smooth=15)
for i in range(8):
    a = i / 8 * math.tau + math.pi / 8
    for t in np.linspace(.06, .95, 15): r = 3.72 * (1 - t) + .25 * t; ball((r * math.cos(a), r * math.sin(a), 51 + 25 * t), .3 * (1 - t * .55), STONE, (1, 1, .8), 1)
cyl((0, 0, 75.8), .3, .6, GOLD, 8); box((0, 0, 78), (.16, .16, 4), GOLD, .02); box((0, 0, 78.7), (1.5, .16, .16), GOLD, .02); done('st_michael_tower', L, 2.5)
# Matthias Corvinus: bastion pedestal, equestrian figure, four captains, flags
lathe([(4.6, -.5), (4.6, .25), (4.2, .3), (4.2, .6)], STONE, 8, rotz=math.pi / 8, smooth=15); lathe([(3.0, .6), (2.75, 1.2), (2.35, 4.6), (2.6, 4.75), (2.6, 5.0), (2.3, 5.05), (2.3, 5.3)], STONE2, 8, rotz=math.pi / 8, smooth=15); [box((2.45 * math.cos(a), 2.45 * math.sin(a), 5.35), (.5, .75, .6), STONE, .04, (0, 0, a)) for a in [i / 8 * math.tau for i in range(8)]]; [box((2.6 * math.cos(a) * (1 - .035 * j), 2.6 * math.sin(a) * (1 - .035 * j), 1.3 + j * .62), (.9, 1.0, .5), STONE, .05, (0, .1, a)) for j in range(5) for a in [(i + (j % 2) * .5) / 8 * math.tau for i in range(8)]]
lathe([(1.5, 5.3), (1.45, 6.2), (1.6, 6.3), (1.6, 6.5)], STONE, 6, smooth=15); K = 2.1; horse(BRONZE, (0, 0, 6.45), K); figure('andrei', BRONZE, 1.9 * K, (0, .1, 6.45 + 1.4 * K - .98 * K), 0, (1.05, .85), (1.15, 1.15), (.75, .75), (.9, 1.2)); lathe([(.2, 0), (.15, .1), (.1, .12), (.12, .22)], BRONZE, 10, (0, .02 - .1, 6.45 + 1.42 * K + .92 * K)); tube([(-.8, -.6, 6.45 + 1.7 * K), (-.95, .9, 6.45 + 1.35 * K)], .035, BRONZE, 5)
lathe([(1.9 * .5, 0), (.6, .9), (.34, .55 * K)], BRONZE, 12, (0, .5, 6.45 + 1.25 * K)) if False else None
for x, y, w, r in ((-3.55, -.4, 'mihai', .25), (-3.3, 1.5, 'victor', .5), (3.55, -.4, 'andrei', -.25), (3.3, 1.5, 'mihai', -.5)): lathe([(.62, .55), (.55, 1.5), (.62, 1.55), (.62, 1.65)], STONE, 6, (x, y, 0), 15); figure(w, BRONZE, 2.5, (x, y, 1.65), r, (.9, .6), fore=(.4, .9))
for x in (-2.6, 2.6): tube([(x, -1.7, 1.2), (x * 1.12, -2.1, 5.2)], .05, BRONZE, 6); shape([(0, 0), (1.1, -.2), (1.0, -1.5), (.55, -1.2), (0, -1.6)], .06, BRONZE, at=(x * 1.1 - (.0 if x < 0 else 1.0), -2.1, 5.0), bev=.01)
done('matei_corvin_src', L, 1.2); o = DONE.pop(); n = lod(o, 15000, 'matei_corvin'); n['ao'], n['group'], n['far'] = 1.2, L, 1; bpy.data.objects.remove(o); DONE.append(n)
# generic Baroque church tower, 7 m wide, about 38 m with the cross
lathe([(3.5, -3), (3.5, 8.6), (3.8, 8.8), (3.8, 9.1), (3.4, 9.2), (3.4, 17.2), (3.7, 17.4), (3.7, 17.7), (3.25, 17.8), (3.25, 24.2), (3.75, 24.6), (3.95, 25.0), (3.7, 25.1)], PLAS, 4, rotz=math.pi / 4, sq=True, smooth=15)
for k in range(4):
    rz = k * math.pi / 2; M = Matrix.Rotation(rz, 3, 'Z'); P = lambda x, y, z: M @ Vector((x, y, z))
    for z0, z1, w in ((0, 8.5, 3.5), (9.3, 17.1, 3.4), (17.9, 24.1, 3.25)): [box(P(sx * (w - .45), -w - .02, (z0 + z1) / 2), (.7, .22, z1 - z0), PLAS2, .03, (0, 0, rz)) for sx in (1, -1)]
    for z0, h, w, d in ((11, 3.6, 1.3, 3.4), (18.6, 4.4, 1.7, 3.25)): o = arch(-w / 2, 0, w / 2, h, w / 2); g = arch(-w / 2 - .25, -.25, w / 2 + .25, h + .25, w / 2 + .25); shape(g, .3, PLAS2, [o], P(0, -d - .12, z0), rz, .04); shape(o, .1, DARK, (), P(0, -d - .01, z0), rz, .005); [box(P(0, -d - .03, z0 + .3 + i * .36), (w, .12, .05), WOOD2, 0, (.6, 0, rz)) for i in range(int(h / .4))]
    cyl(P(0, -3.3, 16), .8, .1, WHITE, 24, rot=(math.pi / 2, 0, rz)); box(P(.12, -3.37, 16.15), (.42, .03, .07), BLACK, 0, (0, -.8, rz)); box(P(0, -3.37, 16.25), (.05, .03, .62), BLACK, 0, (0, .15, rz))
lathe([(3.75, 25.1), (3.5, 25.8), (2.5, 26.9), (2.0, 27.6), (2.35, 28.6), (2.45, 29.4), (2.0, 30.6), (1.2, 31.5), (.85, 32)], COPPER, 8, rotz=math.pi / 8, smooth=50); lathe([(.8, 32), (.8, 33.4), (1.1, 33.5), (.95, 33.9), (.55, 34.5), (.2, 35.2), (.08, 36.4)], COPPERD, 8, rotz=math.pi / 8, smooth=50); ball((0, 0, 36.5), .28, GOLD); box((0, 0, 37.5), (.1, .1, 1.8), GOLD, 0); box((0, 0, 37.8), (.85, .1, .1), GOLD, 0); done('church_tower', L, 1.5)
# Orthodox cathedral: domed, 42 x 24 m, about 46 m; the front (portico) faces -Y
def drum(x, y, z, r, h, n=12, m=STONE, dome=True, k=1.0):
    lathe([(r * 1.12, z - .5), (r * 1.12, z), (r, z + .2), (r, z + h), (r * 1.14, z + h + .2), (r * 1.14, z + h + .5), (r * 1.02, z + h + .6)], m, max(16, n * 2), (x, y, 0), 30)
    for i in range(n): a = (i + .5) / n * math.tau; w = r * math.tau / n * .5; rz = a + math.pi / 2; q = Vector((x + (r + .02) * math.cos(a), y + (r + .02) * math.sin(a), z + h * .16)); shape(arch(-w / 2, 0, w / 2, h * .7, w / 2, 6), .08, DARK, (), q, rz, .005); a2 = i / n * math.tau; cyl((x + (r + .08) * math.cos(a2), y + (r + .08) * math.sin(a2), z + .2), r * .055, h - .1, STONE2, 8)
    lathe([(r * 1.04 * math.cos(t), z + h + .6 + r * k * math.sin(t)) for t in np.linspace(0, 1.42, 9)] + [(r * .16, z + h + .6 + r * k * 1.02), (r * .16, z + h + r * k + 1.0), (.05, z + h + r * k + 1.8)], COPPERD, max(16, n * 2), (x, y, 0), 60); top = z + h + r * k + 1.7; box((x, y, top + 1.0), (.12, .12, 2.2), GOLD, 0); box((x, y, top + 1.4), (1.0, .12, .12), GOLD, 0)
def bands(x0, x1, y0, y1, z0, z1): n = int((z1 - z0) / 1.3); [box(((x0 + x1) / 2, (y0 + y1) / 2, z0 + .65 + i * 1.3), (x1 - x0 + .06, y1 - y0 + .06, .4), STONE2, 0) for i in range(n)]
box((0, 0, 6.5), (21, 40, 17), STONE, .15); bands(-10.5, 10.5, -20, 20, 0, 14.5); box((0, 0, 15.2), (22, 41, .7), STONE2, .1); box((0, 1, 17.4), (13, 34, 4.2), STONE, .1); box((0, 2, 17.0), (23, 13, 4.6), STONE, .1); box((0, 1, 19.7), (14, 35, .5), STONE2, .08); box((0, 2, 19.5), (24, 14, .5), STONE2, .08)
for rz, w, y in ((0, 13, -16.4), (math.pi, 13, -18.4)): pass
lathe([(8.4, 19.5), (8.4, 22), (7.6, 22.2)], STONE, 24, (0, 2, 0), 20); drum(0, 2, 22.4, 7.0, 7.2, 16, k=.92)
for x in (-7.6, 7.6):
    for y in (-15.2, 14.5): lathe([(3.1, 15.4), (3.1, 18.6), (2.7, 18.8)], STONE, 8, (x, y, 0), 15, math.pi / 8); drum(x, y, 19, 2.35, 5.6, 8, k=1.0)
for x in (-10.5, 10.5):
    for i in range(6): y = -16.5 + i * 6.6; rz = math.pi / 2 if x > 0 else -math.pi / 2; q = Vector((x * 1.003, y, 3.0)); o = arch(-1.0, 0, 1.0, 8.2, 1.0); shape(arch(-1.35, -.3, 1.35, 8.6, 1.35), .3, STONE2, [o], q + Vector((.12 * (1 if x > 0 else -1), 0, 0)), rz, .05); shape(o, .08, DARK, (), q + Vector((.02 * (1 if x > 0 else -1), 0, 0)), rz, .005)
box((0, -21.9, .35), (18.5, 5.2, 1.7), STONE2, .05); [box((0, -24.9 - i * .4, .75 - i * .27), (18.5, .8, .3), STONE2, .02) for i in range(4)]
pts = [arch(-7.7 + i * 3.1 - 1.12, 1.2, -7.7 + i * 3.1 + 1.12, 7.6, 1.12) for i in range(6)]; shape([(-9.3, 1.1), (9.3, 1.1), (9.3, 10.4), (-9.3, 10.4)], .7, STONE, pts, (0, -24.2, 0), 0, .05); box((0, -22, 10.6), (19.4, 5.4, .5), STONE2, .08); box((0, -20.3, 5.4), (17.5, .3, 8.6), PLAS2, 0); [shape(arch(-1.0, 0, 1.0, 4.2, 1.0), .15, WOOD2, (), (x, -20.62, 1.2), 0, .02) for x in (-6.2, 0, 6.2)]
for i in range(7): lathe([(.42, 1.2), (.34, 1.5), (.3, 5.0), (.46, 5.5), (.46, 5.7)], STONE2, 12, (-9.3 + i * 3.1 if 0 < i < 6 else (-8.95 if i == 0 else 8.95), -24.55, 0))
o = arch(-3.2, 0, 3.2, 5.6, 3.2); shape(arch(-3.8, -.2, 3.8, 6.3, 3.8), .5, STONE2, [o], (0, -20.45, 11.2), 0, .08); shape(o, .1, DARK, (), (0, -20.12, 11.2), 0, .01); [box((x, -20.3, 13.2), (.22, .3, 4), STONE2, .02) for x in (-1.1, 1.1)]
o = arch(-1.2, 0, 1.2, 5, 1.2); done('cathedral', L, 3)
# National Theatre: ornate front 32 m wide with two domed towers, placed against the footprint; front faces -Y
Y = PLAS; T2 = PLAS2
box((0, 2.2, 8.5), (33, 6, 21), Y, .1); box((0, 2.2, 6.2), (33.6, 6.6, .6), T2, .08); box((0, 2.2, 19.2), (34, 7, .8), T2, .12); box((0, 2.2, 20.2), (33, 6.2, 1.4), Y, .05); [box((-16 + i * .8, -1.1, 20.6), (.28, .28, 1.3), T2, .03) for i in range(41) if abs(-16 + i * .8) < 10]; box((0, -1.1, 21.3), (21, .5, .25), T2, .04)
for i in range(5):
    x = -8 + i * 4; o = arch(-1.25, 0, 1.25, 5.0, 1.25); shape(arch(-1.6, -.1, 1.6, 5.4, 1.6), .35, T2, [o], (x, -1.0, -.2), 0, .05); shape(o, .1, WOOD2, (), (x, -.86, -.2), 0, .01); o = arch(-1.15, 0, 1.15, 7.2, 1.15); shape(arch(-1.55, -.2, 1.55, 7.7, 1.55), .4, T2, [o], (x, -1.05, 8.0), 0, .06); shape(o, .1, DARK, (), (x, -.86, 8.0), 0, .01); [box((x + d, -.95, 11), (.12, .15, 6), T2, 0) for d in (-.4, .4)]; box((x, -.95, 12), (2.3, .15, .14), T2, 0); box((x, -1.35, 7.5), (3.0, .9, .22), T2, .04); [box((x - 1.3 + j * .29, -1.7, 7.95), (.1, .1, .75), T2, 0) for j in range(10)]; box((x, -1.72, 8.35), (3.0, .16, .1), T2, 0)
for i in range(6): lathe([(.6, 6.6), (.6, 7.3), (.46, 7.5), (.4, 16.8), (.62, 17.5), (.66, 18)], T2, 14, (-10 + i * 4, -1.7, 0)); box((-10 + i * 4, -1.5, 18.5), (1.5, 1.3, 1.0), T2, .05)
shape([(-10.8, 0), (10.8, 0), (0, 4.4)], 1.4, T2, [[(-8.4, .55), (8.4, .55), (0, 3.7)]], (0, -1.9, 21.4), 0, .12); shape([(-8.6, .5), (8.6, .5), (0, 3.75)], .3, Y, (), (0, -1.3, 21.4), 0, .01); ball((0, -1.6, 22.9), .8, GOLD, (1.6, .3, 1), 2)
for x in (-13.6, 13.6):
    lathe([(3.4, -2), (3.4, 6), (3.65, 6.2), (3.65, 6.5), (3.3, 6.6), (3.3, 19), (3.7, 19.3), (3.7, 19.8), (3.1, 20), (3.1, 27), (3.55, 27.4), (3.55, 27.9)], Y, 4, (x, 1.8, 0), 15, math.pi / 4, True); [[box((x + sx * 2.85, 1.8 + sy * 3.32, 12.8), (.8, .3, 12), T2, .04) for sx in (1, -1)] for sy in (1, -1)]
    for k in range(4):
        rz = k * math.pi / 2; M = Matrix.Rotation(rz, 3, 'Z'); C = Vector((x, 1.8, 0)); o = arch(-1.0, 0, 1.0, 5.2, 1.0); shape(arch(-1.4, -.2, 1.4, 5.7, 1.4), .3, T2, [o], C + M @ Vector((0, -3.2, 20.9)), rz, .05); shape(o, .1, DARK, (), C + M @ Vector((0, -3.14, 20.9)), rz, .01); [cyl(C + M @ Vector((sx * 2.2, -3.2, 20.2)), .28, 6.6, T2, 10, .24) for sx in (1, -1)]
        if k in (0, 1 if x > 0 else 3): o = arch(-.9, 0, .9, 5, .9); [(shape(arch(-1.25, -.2, 1.25, 5.4, 1.25), .3, T2, [o], C + M @ Vector((0, -3.45, z)), rz, .05), shape(o, .1, DARK, (), C + M @ Vector((0, -3.44 if z < 5 else -3.34, z)), rz, .01)) for z in (0.4, 9.4)]
    lathe([(3.5, 27.9), (3.3, 28.4), (3.1, 30), (2.5, 31.6), (1.5, 32.9), (.9, 33.4), (.9, 34.4), (1.1, 34.5), (.3, 35.6), (.06, 37)], COPPER, 16, (x, 1.8, 0), 50); [ball((x + sx * 3.1, 1.8 + sy * 3.1, 28.4), .4, T2, (1, 1, 1.7), 1) for sx in (1, -1) for sy in (1, -1)]
[box((0, -2.2 - i * .45, .9 - i * .3), (22, .9, .3), STONE2, .02) for i in range(4)]; done('theatre', L, 2.5)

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
