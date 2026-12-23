# Generic traffic: hatchback, sedan (also the taxi), SUV, delivery van, city bus. No real makes or badges.
# Each body is a loft of cross-sections, subdivided, then windows, lights, doors and trims are cut into its surface.
# Blender axes: front = -Y, up = Z, metres, origin on the ground under the middle. Exports build/models/cars.glb (<name>, <name>_far).
import sys; sys.path.insert(0, '/w/tools/blender')
from common import *
import bmesh
s = reset()
PT = mat('paint', '#ffffff', .28, .15); PAINTED.add('paint'); GLASS = mat('glass', '#0b0e11', .06, .3); BLACK = mat('black', '#141516', .6); SEAM = mat('seam', '#08090a', .9); CHR = mat('chrome', '#c9cccf', .2, 1); TYRE = mat('tyre', '#19191a', .92); RIM = mat('rim', '#a9adb1', .3, .9)
HEAD = mat('head', '#dfe6ea', .1, .2, '#665f50'); TAIL = mat('tail', '#a30f14', .15, 0, '#4a0406'); AMB = mat('amber', '#d9791a', .2); PLATE = mat('plate', '#f1f1ee', .5); BLUE = mat('plateblue', '#1b3f9c', .5); WELL = mat('well', '#0a0a0b', 1); SIGN = mat('sign', '#f4d23a', .4, 0, '#8a7415'); WHITE = mat('white', '#f2f2ef', .4); DISP = mat('disp', '#0c0d0d', .4); LED = mat('led', '#ff9a2a', .5, 0, '#ff8a1a')

def loft(st, sub=2, crease_roof=.35):
    """st: list of (y, half width sill, half width max, half width belt, half width top, z sill, z belt, z top)."""
    me = bpy.data.meshes.new('b'); bm = bmesh.new(); rows = []
    for y, ws, wm, wb, wt, z0, zb, zt in st:
        zm = z0 + (zb - z0) * .52; half = [(0, z0), (ws * .82, z0), (ws, z0 + .05), (wm, zm), (wb, zb), (wb + (wt - wb) * .55, zb + (zt - zb) * .55), (wt, zt - .035 * (1 if zt - zb > .2 else .4)), (wt * .8, zt), (0, zt + .012)]
        rows.append([bm.verts.new((x, y, z)) for x, z in half] + [bm.verts.new((-x, y, z)) for x, z in half[-2:0:-1]])
    n = len(rows[0])
    for p, q in zip(rows, rows[1:]):
        for j in range(n): bm.faces.new((p[j], p[(j + 1) % n], q[(j + 1) % n], q[j]))
    bm.faces.new(rows[0][::-1]); bm.faces.new(rows[-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    cl = bm.edges.layers.float.new('crease_edge')
    for r in rows:
        pass
    for p, q in zip(rows, rows[1:]):
        for j, c in ((2, .5), (14, .5), (4, .45), (12, .45), (6, crease_roof), (10, crease_roof)):
            e = bm.edges.get((p[j], q[j]))
            if e: e[cl] = c
    for r in (rows[0], rows[-1]):
        for j in range(n): bm.edges.get((r[j], r[(j + 1) % n]))[cl] = .45
    bm.to_mesh(me); o = bpy.data.objects.new('b', me); s.collection.objects.link(o); select([o]); md = o.modifiers.new('s', 'SUBSURF'); md.levels = sub; bpy.ops.object.modifier_apply(modifier='s'); me = o.data
    # subdivision shrinks the cage: stretch the result back to the intended length, width and heights
    n = len(me.vertices); v = np.zeros(n * 3); me.vertices.foreach_get('co', v); v = v.reshape(-1, 3); W2, Y0, Y1, ZT, ZB, Z0 = max(r[2] for r in st), st[0][0], st[-1][0], max(r[7] for r in st), max(r[6] for r in st), min(r[5] for r in st)
    v[:, 0] *= W2 / v[:, 0].max(); v[:, 1] = Y0 + (v[:, 1] - v[:, 1].min()) / np.ptp(v[:, 1]) * (Y1 - Y0); hi = v[:, 2] > ZB; v[hi, 2] = ZB + (v[hi, 2] - ZB) * (ZT - ZB) / (v[:, 2].max() - ZB); v[~hi, 2] = ZB - (ZB - v[~hi, 2]) * (ZB - Z0) / (ZB - v[:, 2].min())
    me.vertices.foreach_set('co', v.ravel()); me.update(); me.materials.append(PT); return o

class Cut:
    """Cuts regions drawn in side (y, z), front or back (x, z) view into the body surface and gives them a material."""
    def __init__(self, o):
        self.ref = o.copy(); self.ref.data = o.data.copy(); s.collection.objects.link(self.ref); select([self.ref]); bpy.ops.object.shade_smooth()
        self.o = o; self.bm = bmesh.new(); self.bm.from_mesh(o.data)
    def slot(self, m):
        i = self.o.data.materials.find(m.name)
        if i < 0: self.o.data.materials.append(m); i = len(self.o.data.materials) - 1
        return i
    def region(self, view, poly, m, inset=.006, depth=-.004, seam=SEAM, nmin=.25, lim=None):
        bm = self.bm; ax = {'side': 0, 'front': 1, 'back': 1, 'top': 2}[view]; ij = {'side': (1, 2), 'front': (0, 2), 'back': (0, 2), 'top': (0, 1)}[view]; sgs = (1, -1) if view == 'side' else (-1,) if view == 'front' else (1,)
        P = [Vector(p) for p in poly]; C = sum(P, Vector((0, 0))) / len(P); lo = [min(p[k] for p in P) - .02 for k in (0, 1)]; hi = [max(p[k] for p in P) + .02 for k in (0, 1)]; si, sm = self.slot(m), self.slot(seam) if seam else 0
        for sg in sgs:
            ok = lambda f: f.normal[ax] * sg > nmin and (lim is None or lim(f.calc_center_median()))
            for a, b in zip(P, P[1:] + P[:1]):
                fs = [f for f in bm.faces if ok(f) and max(v.co[ij[0]] for v in f.verts) > lo[0] and min(v.co[ij[0]] for v in f.verts) < hi[0] and max(v.co[ij[1]] for v in f.verts) > lo[1] and min(v.co[ij[1]] for v in f.verts) < hi[1]]
                nrm2 = Vector((b.y - a.y, a.x - b.x)); co, no = Vector((0, 0, 0)), Vector((0, 0, 0)); co[ij[0]], co[ij[1]] = a; no[ij[0]], no[ij[1]] = nrm2
                bmesh.ops.bisect_plane(bm, geom=list({g for f in fs for g in (f, *f.edges, *f.verts)}), dist=1e-5, plane_co=co, plane_no=no)
            def inside(c):
                q = Vector((c[ij[0]], c[ij[1]])); return all(((b - a).cross(q - a) > 0) == ((b - a).cross(C - a) > 0) for a, b in zip(P, P[1:] + P[:1]))
            sel = [f for f in bm.faces if ok(f) and inside(f.calc_center_median())]
            if not sel: print('empty region', view, poly[:2], m.name); continue
            if seam: rim = bmesh.ops.inset_region(bm, faces=sel, thickness=inset, depth=depth, use_even_offset=True)['faces']; [setattr(f, 'material_index', sm) for f in rim]
            for f in sel: f.material_index = si
    def line(self, view, a, b, w=.007, m=SEAM, **k):
        a, b = Vector(a), Vector(b); n = Vector((-(b - a).y, (b - a).x)).normalized() * w / 2; self.region(view, [a + n, b + n, b - n, a - n], m, seam=None, **k)
    def arches(self, ys, r, wz):
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts, dist=2e-5); bmesh.ops.dissolve_degenerate(self.bm, edges=self.bm.edges, dist=2e-5); self.bm.to_mesh(self.o.data); self.bm.free(); self.o.data.validate()
        for y in ys:
            bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=r, depth=4, location=(0, y, wz), rotation=(0, math.pi / 2, 0)); c = bpy.context.active_object; c.data.materials.append(WELL); md = self.o.modifiers.new('b', 'BOOLEAN'); md.object = c; md.operation = 'DIFFERENCE'; md.solver = 'EXACT'; md.material_mode = 'TRANSFER'; select([self.o]); bpy.ops.object.modifier_apply(modifier='b'); bpy.data.objects.remove(c)
        bm = bmesh.new(); bm.from_mesh(self.o.data); bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(self.o.data); bm.free()
        # the cuts leave uneven triangles: take the shading normals from the uncut body
        o = self.o; select([o]); bpy.ops.object.shade_smooth(); vg = o.vertex_groups.new(name='skin'); wi = o.data.materials.find('well'); si = o.data.materials.find('seam'); skip = {v for p in o.data.polygons if p.material_index in (wi, si) for v in p.vertices if p.material_index == wi}
        vg.add([v.index for v in o.data.vertices if v.index not in skip], 1, 'REPLACE'); md = o.modifiers.new('n', 'DATA_TRANSFER'); md.object = self.ref; md.use_loop_data = True; md.data_types_loops = {'CUSTOM_NORMAL'}; md.loop_mapping = 'POLYINTERP_NEAREST'; md.vertex_group = 'skin'; bpy.ops.object.modifier_apply(modifier='n'); bpy.data.objects.remove(self.ref); return o
PARTS = []
def add(o, m=None, smooth=35):
    if m: o.data.materials.clear(); o.data.materials.append(m)
    select([o]); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if smooth: bpy.ops.object.shade_smooth_by_angle(angle=math.radians(smooth))
    PARTS.append(o); return o
def box(c, sz, m, bev=.01, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c, rotation=rot); o = bpy.context.active_object; o.scale = sz; bpy.ops.object.transform_apply(location=False, rotation=False)
    if bev: md = o.modifiers.new('b', 'BEVEL'); md.width = bev; md.segments = 2; bpy.ops.object.modifier_apply(modifier='b')
    return add(o, m)
def cyl(c, r, h, m, seg=24, rot=(0, math.pi / 2, 0), r2=None): bpy.ops.mesh.primitive_cone_add(vertices=seg, radius1=r, radius2=r2 if r2 is not None else r, depth=h, location=c, rotation=rot); return add(bpy.context.active_object, m)
def wheel(x, y, r, w=.2, spokes=5, steel=False):
    sg = 1 if x > 0 else -1; bpy.ops.mesh.primitive_torus_add(major_radius=r - .055, minor_radius=.055, major_segments=32, minor_segments=8, location=(x, y, r), rotation=(0, math.pi / 2, 0)); o = bpy.context.active_object; o.scale = (1, 1, w / .11); add(o, TYRE)
    cyl((x, y, r), r - .055, w * .9, TYRE, 32); f = x + sg * w * .43; cyl((f - sg * .01, y, r), r * .72, .03, BLACK if not steel else RIM, 28); bpy.ops.mesh.primitive_torus_add(major_radius=r * .69, minor_radius=.013, major_segments=32, minor_segments=6, location=(f + sg * .012, y, r), rotation=(0, math.pi / 2, 0)); add(bpy.context.active_object, RIM); cyl((f + sg * .02, y, r), .045, .03, RIM, 14)
    for i in range(spokes): a = i / spokes * math.tau; box((f + sg * .012, y + math.cos(a) * r * .36, r + math.sin(a) * r * .36), (.022, r * .66, .055 if spokes < 7 else .03), RIM, .006, (a, 0, 0))
def plate(y, z, back): sg = 1 if back else -1; box((0, y, z), (.5, .012, .105), PLATE, .003); box((-.228 * -sg * -1 if False else (.228 if back else -.228), y + sg * .004, z), (.035, .012, .1), BLUE, .002); [box((x, y + sg * .006, z), (.035, .004, .06), BLACK, 0) for x in (-.15, -.1, -.02, .03, .1, .15)]
def mirror(y, z, w): 
    for sg in (1, -1): box((sg * (w + .09), y, z), (.17, .09, .12), PT, .03); box((sg * (w + .0), y, z - .03), (.08, .04, .03), BLACK, .008); box((sg * (w + .09), y + .046, z), (.14, .006, .09), GLASS, .002)
def finish(name, far=750):
    global PARTS
    body = PARTS[0]; o = join(PARTS, name); PARTS = []; o.data.update(); print(name, tris([o])); return o
OUT = []
def car(name, L, W, H, belt, hood_l, hood_h, ws_l, roof_l, rg_l, trunk_h, wb, r=.315, sill=.19, taxi=False, front_drop=.12, rear_w=.94):
    """Hatchback / sedan / SUV from a few lengths: bonnet, windscreen run, roof, rear glass run."""
    f, w = -L / 2, W / 2; yh = f + hood_l; yr = yh + ws_l; ye = yr + roof_l; yt = ye + rg_l; b = L / 2; Z = lambda y: 0
    st = [(f, w * .72, w * .78, w * .76, w * .6, sill + .1, hood_h - .22, hood_h - .17), (f + .07, w * .88, w * .92, w * .88, w * .72, sill + .02, hood_h - .13, hood_h - .08), (f + .3, w * .95, w * .985, w * .93, w * .76, sill, hood_h - .06, hood_h - .01), (yh - .35, w * .96, w, w * .955, w * .78, sill, belt - .05, hood_h + .02), (yh, w * .96, w, w * .955, w * .8, sill, belt - .015, belt + .05),
          (yh + ws_l * .5, w * .96, w, w * .955, w * .755, sill, belt, belt + (H - belt) * .56), (yr, w * .96, w, w * .955, w * .7, sill, belt + .005, H - .02), (yr + roof_l * .45, w * .96, w, w * .955, w * .69, sill, belt + .015, H), (ye, w * .96, w, w * .945, w * .67, sill, belt + .03, H - .035),
          (ye + rg_l * .5, w * .95, w * .985, w * .93, w * .7, sill, belt + .035, H - .035 - (H - trunk_h) * .47)]
    st += [(yt, w * .94, w * .97, w * .91, w * .74, sill + .02, min(belt + .02, trunk_h - .05), trunk_h)]
    if b - yt > .25: st += [((yt + b) / 2, w * .93, w * .96, w * .9, w * .75, sill + .03, trunk_h - .07, trunk_h + .005)]
    st += [(b - .06, w * .9, w * rear_w, w * .88, w * .74, sill + .05, trunk_h - .12, trunk_h - .03), (b, w * .78, w * .84, w * .8, w * .66, sill + .14, trunk_h - .24, trunk_h - .16)]
    o = loft(st); c = Cut(o); zb, zt = belt + .035, H - .085; k = (zt - zb); a0 = yh + .12 + .0; mid = yr + roof_l * .42
    y_at = lambda t, y0, y1: y0 + (y1 - y0) * t
    A = lambda z: yh + .16 + (yr - yh) * 1.0 * (z - zb) / k + .02
    B = lambda z: yt - .16 - (yt - ye - .06) * (z - zb) / k
    c.region('side', [(A(zb), zb), (mid - .03, zb), (mid - .03, zt), (A(zt), zt)], GLASS); q = mid + .06; e1 = min(B(zb) - .02, wb / 2 + .16); 
    c.region('side', [(q, zb), (min(e1, B(zb)), zb), (min(e1, B(zt)), zt), (q, zt)], GLASS)
    if B(zb) - e1 > .22: c.region('side', [(e1 + .06, zb + .02), (B(zb), zb + .03), (min(B(zb) - .05, max(e1 + .1, B(zt - k * .35))), zt - k * .3), (e1 + .06, zt - .01)], GLASS)
    ww = w * .80
    c.region('front', [(-ww, belt + .06), (ww, belt + .06), (w * .635, H - .055), (-w * .635, H - .055)], GLASS, nmin=.2, lim=lambda p: p.y < yr + .12 and p.z > belt)
    c.region('back', [(-ww * .93, trunk_h + .05), (ww * .93, trunk_h + .05), (w * .6, H - .085), (-w * .6, H - .085)], GLASS, nmin=.12, lim=lambda p: p.y > ye - .1)
    d0, d1 = yh + .1, wb / 2 - .1        # door gaps
    for y in (d0, mid + .015, d1 + .02): c.line('side', (y, sill + .12), (y, belt + .0))
    c.line('side', (d0, sill + .12), (d1 + .02, sill + .12)); c.line('side', (f + .5, belt - .1), (d0, belt - .04), .005)
    for y in (mid - .13, d1 - .13): c.region('side', [(y - .08, belt - .115), (y + .08, belt - .115), (y + .08, belt - .085), (y - .08, belt - .085)], CHR if name != 'suv' else BLACK, .003, .012)
    for sg in (1, -1):   # lights
        X = lambda pts: [(sg * x, z) for x, z in pts]; hz = hood_h - .2
        c.region('front', X([(w * .52, hz - .055), (w * .86, hz - .01), (w * .87, hz + .075), (w * .56, hz + .05)]), HEAD, .008, -.004, nmin=.15, lim=lambda p: p.y < f + .5)
        tz = trunk_h - .19 if yt > b - .3 else trunk_h - .16
        c.region('back', X([(w * .56, tz - .06), (w * .885, tz - .1), (w * .87, tz + .1), (w * .6, tz + .07)] if yt < b - .3 else [(w * .66, tz - .2), (w * .9, tz - .22), (w * .87, tz + .15), (w * .7, tz + .13)]), TAIL, .006, -.003, nmin=.12, lim=lambda p: p.y > b - .5)
        c.region('front', X([(w * .6, sill + .13), (w * .78, sill + .14), (w * .78, sill + .2), (w * .62, sill + .2)]), BLACK, .005, -.01, nmin=.2, lim=lambda p: p.y < f + .4)
    c.region('front', [(-w * .46, hood_h - .245), (w * .46, hood_h - .245), (w * .5, hood_h - .165), (-w * .5, hood_h - .165)], BLACK, .009, -.012, CHR, nmin=.15, lim=lambda p: p.y < f + .4)
    c.region('front', [(-w * .5, sill + .12), (w * .5, sill + .12), (w * .44, sill + .23), (-w * .44, sill + .23)], BLACK, .006, -.015, nmin=.15, lim=lambda p: p.y < f + .4)
    c.line('back', (-w * .8, trunk_h - .33), (w * .8, trunk_h - .33), .008, nmin=.2, lim=lambda p: p.y > b - .4); c.line('front', (-w * .8, hood_h - .13), (w * .8, hood_h - .13), .007, nmin=.1, lim=lambda p: p.y < f + .5)
    c.region('back', [(-w * .85, sill + .1), (w * .85, sill + .1), (w * .8, sill + .2), (-w * .8, sill + .2)], BLACK, .004, -.004, nmin=.2, lim=lambda p: p.y > b - .4)
    if name == 'suv': c.region('side', [(f + .1, sill), (b - .1, sill), (b - .1, sill + .13), (f + .1, sill + .13)], BLACK, seam=None, nmin=.1)
    o = c.arches((-wb / 2 - .02, wb / 2 - .02), r + .045, r); PARTS.append(o)
    for y in (-wb / 2 - .02, wb / 2 - .02):
        for sg in (1, -1): wheel(sg * (w - .115), y, r, .2, 5 if name != 'sedan' else 9)
        bpy.ops.mesh.primitive_torus_add(major_radius=r + .045, minor_radius=.012, major_segments=40, minor_segments=5, location=(0, y, r), rotation=(0, math.pi / 2, 0)); t = bpy.context.active_object; bpy.data.objects.remove(t)
    box((0, 0, sill + .03), (W * .8, L * .8, .05), WELL, 0); mirror(yh + .3, belt + .09, w * .93); plate(f - .004, sill + .33 if name == 'suv' else sill + .27, False); plate(b + .004, trunk_h - .4 if yt < b - .3 else trunk_h - .5, True)
    for sg in (1, -1): box((sg * .28, yh + .12, belt + .085), (.5, .018, .012), BLACK, .003, (0, sg * .06, 0))
    cyl((w * .5, b - .02, sill + .06), .028, .1, CHR, 12, (math.pi / 2, 0, 0)); box((0, ye - .1, H - .035), (.03, .14, .035), BLACK, .01, (-.25, 0, 0))
    if taxi: box((0, yr + .35, H + .075), (.42, .14, .13), SIGN, .025); [box((sg * (w + .0), .1, belt - .2), (.012, 1.4, .1), SIGN, 0) for sg in ()]
    OUT.append(finish(name))
car('hatch', 3.98, 1.74, 1.50, .95, .94, .98, .68, 1.52, .66, 1.06, 2.52)
car('sedan', 4.42, 1.76, 1.46, .92, 1.05, .97, .66, 1.12, .62, 1.05, 2.65)
car('taxi', 4.42, 1.76, 1.46, .92, 1.05, .97, .66, 1.12, .62, 1.05, 2.65, taxi=True)
car('suv', 4.36, 1.84, 1.66, 1.05, 1.02, 1.10, .66, 1.92, .52, 1.2, 2.62, r=.355, sill=.26)

# ---- delivery van
def van():
    L, W, H, f, b, w = 5.3, 1.98, 2.35, -2.65, 2.65, .99; belt = 1.18
    st = [(f, w * .74, w * .8, w * .78, w * .66, .34, .78, .86), (f + .1, w * .9, w * .93, w * .9, w * .76, .26, .92, .98), (f + .5, w * .96, w * .99, w * .94, w * .8, .22, 1.08, 1.17), (f + .85, w * .97, w, w * .96, w * .82, .22, belt, 1.42), (f + 1.35, w * .97, w, w * .97, w * .84, .22, belt + .02, H - .12), (f + 1.75, w * .97, w, w * .97, w * .86, .22, belt + .02, H), (.6, w * .97, w, w * .97, w * .87, .22, belt + .02, H + .02), (b - .15, w * .97, w, w * .97, w * .87, .24, belt + .02, H), (b, w * .92, w * .95, w * .93, w * .82, .3, belt + .02, H - .06)]
    o = loft(st, crease_roof=.6); c = Cut(o); zb, zt = belt + .06, 1.98
    c.region('side', [(f + 1.0, zb), (f + 2.02, zb), (f + 2.02, zt), (f + 1.42, zt)], GLASS); c.region('front', [(-w * .86, 1.24), (w * .86, 1.24), (w * .76, H - .26), (-w * .76, H - .26)], GLASS, nmin=.2, lim=lambda p: p.y < f + 1.6)
    for y in (f + .95, f + 2.1, .75): c.line('side', (y, .36), (y, zb - .02 if y < -.8 else H - .25), .009)
    c.line('side', (f + 2.1, 1.12), (b - .2, 1.12), .012); c.line('side', (f + .95, .36), (.75, .36), .009); SEAMS = [((0, b + .004, 1.22), (.014, .012, 1.42)), ((0, b + .004, .5), (1.5, .012, .014))]
    for sg in (1, -1):
        X = lambda p: [(sg * x, z) for x, z in p]; c.region('front', X([(w * .55, .72), (w * .87, .76), (w * .88, .98), (w * .62, .9)]), HEAD, .008, nmin=.12, lim=lambda p: p.y < f + .5); c.region('back', X([(w * .8, .7), (w * .92, .7), (w * .92, 1.35), (w * .8, 1.35)]), TAIL, .006, nmin=.4); c.region('back', X([(.1, 1.45), (.72, 1.45), (.7, 1.95), (.1, 1.95)]), GLASS, nmin=.4)
    c.region('front', [(-w * .5, .66), (w * .5, .66), (w * .52, .8), (-w * .52, .8)], BLACK, .009, -.012, nmin=.15, lim=lambda p: p.y < f + .4); c.region('front', [(-w * .84, .3), (w * .84, .3), (w * .84, .54), (-w * .84, .54)], BLACK, .006, .006, nmin=.15, lim=lambda p: p.y < f + .5); c.region('back', [(-w * .88, .3), (w * .88, .3), (w * .88, .45), (-w * .88, .45)], BLACK, .006, .03, nmin=.3); c.region('side', [(f + 1.3, .42), (b - .1, .42), (b - .1, .54), (f + 1.3, .54)], BLACK, seam=None)
    XTRA = SEAMS
    PARTS.append(c.arches((f + .88, b - 1.05), .39, .345)); [wheel(sg * (w - .13), y, .345, .22, 6, True) for y in (f + .88, b - 1.05) for sg in (1, -1)]; box((0, 0, .27), (1.6, 4.4, .06), WELL, 0); [box(q, z, SEAM, 0) for q, z in XTRA]; mirror(f + 1.15, 1.42, w * .95); plate(f - .006, .5, False); plate(b + .006, .62, True); OUT.append(finish('van'))
van()
# ---- city bus (12 m), three doors on the right (-X), destination display without a brand
def bus():
    L, W, H, f, b, w = 12.0, 2.55, 3.05, -6.0, 6.0, 1.275
    st = [(f, w * .9, w * .93, w * .93, w * .86, .34, 1.05, H - .22), (f + .1, w * .97, w * .985, w * .98, w * .9, .3, 1.05, H - .06), (f + .5, w * .985, w, w * .995, w * .92, .28, 1.05, H), (0, w * .985, w, w * .995, w * .92, .28, 1.05, H), (b - .3, w * .985, w, w * .995, w * .92, .3, 1.05, H), (b, w * .95, w * .97, w * .96, w * .88, .36, 1.05, H - .1)]
    o = loft(st, crease_roof=.7); c = Cut(o); z0, z1 = 1.08, 2.45
    c.region('front', [(-w * .9, .98), (w * .9, .98), (w * .87, 2.5), (-w * .87, 2.5)], GLASS, nmin=.3); c.region('front', [(-w * .82, 2.56), (w * .82, 2.56), (w * .8, 2.84), (-w * .8, 2.84)], DISP, nmin=.25)
    doors = [(-5.45, -4.2), (-.9, .4), (3.2, 4.5)]; y = f + .28
    c.region('side', [(f + .3, z0), (b - .5, z0), (b - .5, z1), (f + .3, z1)], GLASS, .01)
    for sg in (1, -1):
        X = lambda p: [(sg * x, z) for x, z in p]; c.region('front', X([(w * .52, .56), (w * .88, .56), (w * .88, .76), (w * .58, .76)]), HEAD, .01, nmin=.2); c.region('back', X([(w * .74, .7), (w * .9, .7), (w * .9, 1.2), (w * .74, 1.2)]), TAIL, .008, nmin=.3)
    c.region('back', [(-w * .82, 1.5), (w * .82, 1.5), (w * .8, 2.45), (-w * .8, 2.45)], GLASS, nmin=.3); c.region('back', [(-w * .6, .62), (w * .6, .62), (w * .6, 1.3), (-w * .6, 1.3)], BLACK, .01, -.01, nmin=.3)
    PARTS.append(c.arches((-3.25, 2.75), .56, .48)); [wheel(sg * (w - .17), y, .48, .28, 8, True) for y in (-3.25, 2.75) for sg in (1, -1)]
    for y in (-4.1, -2.65, -1.05, .5, 1.75, 3.1, 4.6): [box((sg * w * .985, y, 1.77), (.03, .06, 1.38), BLACK, .005) for sg in (1, -1)]
    for a, d in doors:
        box((-w - .004, (a + d) / 2, 1.38), (.03, d - a, 2.05), BLACK, .008)
        for q in ((a + (d - a) * .27), (a + (d - a) * .73)): box((-w - .014, q, 1.42), (.03, (d - a) * .4, 1.75), GLASS, .006)
    box((0, f + .1, 2.7), (1.3, .02, .14), LED, 0); box((0, -1, H + .1), (1.7, 2.6, .22), WHITE, .08); box((0, 3.2, H + .08), (1.6, 1.6, .18), WHITE, .07); box((0, 0, .32), (2.2, 11, .08), WELL, 0)
    for sg in (1, -1): box((sg * (w + .16), f - .06, 2.15), (.2, .12, .42), BLACK, .04); box((sg * (w + .06), f + .02, 2.38), (.24, .04, .04), BLACK, .01)
    box((0, f - .02, .66), (.52, .012, .11), PLATE, .003); box((0, b + .01, .5), (.52, .012, .11), PLATE, .003); OUT.append(finish('bus'))
bus()
vpbr(OUT, ao=.5, ground=True, smooth=4, samples=128)
NEAR = [lod(o, 9500, o.name + '_near') for o in OUT]
for n, o in zip(NEAR, OUT): nm = o.name; o.name = nm + '_src'; n.name = n.data.name = nm
OUT = NEAR
ALL = OUT + [lod(o, 900 if o.name != 'bus' else 700) for o in OUT]
export(ALL, '/w/build/models/cars.glb')
# look at them (vertex colours through a simple material)
m = bpy.data.materials['vpbr']; nt = m.node_tree; b = nt.nodes['Principled BSDF']; vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'Color'; uv = nt.nodes.new('ShaderNodeUVMap'); uv.uv_map = 'UVMap'; sp = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(vc.outputs[0], b.inputs['Base Color']); nt.links.new(uv.outputs[0], sp.inputs[0]); nt.links.new(sp.outputs[0], b.inputs['Roughness']); nt.links.new(sp.outputs[1], b.inputs['Metallic'])
for o in bpy.data.objects:
    if o not in OUT: o.hide_render = True
for o, (x, y, r) in zip(OUT, ((-4.2, 0, 0), (-1.4, 0, 0), (-1.4, 6, 180), (1.4, 0, 0), (4.4, .3, 0), (9, 1, 0))): o.location = (x, y, 0); o.rotation_euler.z = math.radians(r)
OUT[2].location = (-4.6, 7, 0)
studio((1.2, .5, .6), 19, -28, 16, 48, (1900, 900)); shoot('/w/build/cars.jpg')
