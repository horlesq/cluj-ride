# Cluj Arena (after street photos, ZX Streetview on Panoramax: finned metal shells on columns, dark chequered end stands) and the CFR stadium (generic stands: no photo was available).
# Stands are cross-sections swept around the pitch (build/stadium.json). Middle of the pitch = origin, x east, y = -z north. Exports build/models/stadium.glb
import sys, json; sys.path.insert(0, '/w/tools/blender')
exec(open('/w/tools/blender/props.py').read().split('# ------------------------------------------------ street furniture')[0])
J = json.load(open('/w/build/stadium.json')); M_ = lambda n, c, r=.8, m=0: mat('st_' + n, c, r, m)
FIN = M_('fin', '#cdc5b0', .45, .35); FIN2 = M_('fin2', '#b5ae9c', .45, .35); SLIT = M_('slit', '#4b4943', .8); ROOFT = M_('roof', '#e2e0d8', .5, .2); UNDER = M_('under', '#8c8b86', .8); CONCR = M_('conc', '#a5a39c', .9); GLZ = M_('glz', '#2b343a', .2, .1); DARKP = M_('dp', '#4c4d4c', .6, .2); LITP = M_('lp', '#7b7a72', .6, .2); SEATA = M_('sa', '#b9bcbf', .7); SEATB = M_('sb', '#3c4045', .7); MAROON = M_('mar', '#7a1d2c', .7); SEATW = M_('sw', '#d9d6cf', .7); PANEL = M_('pan', '#c9cbcb', .6)
def sweep(S, prof, m, alt=None, closed=False):
    """S: stations (angle, near, far); prof: (metres inwards from the outer edge, or a fraction of the depth from the inner edge as a string; height), m: material by (station, segment)."""
    me = bpy.data.meshes.new('sw'); bm = bmesh.new(); mats = []; rows = []
    for k, (a, n, f) in enumerate(S):
        h = 1.0 if alt is None else alt(k / max(1, len(S) - 1)); r = lambda o: n + (f - n) * float(o) if isinstance(o, str) else f - o
        rows.append([bm.verts.new((math.sin(a) * r(o), -math.cos(a) * r(o), z if z < 8 else 8 + (z - 8) * h)) for o, z in prof])
    for k in range(len(S) - 1):
        for j in range(len(prof) - 1):
            q = m(k, j)
            if q is None: continue
            f = bm.faces.new((rows[k][j], rows[k + 1][j], rows[k + 1][j + 1], rows[k][j + 1])); 
            if q not in mats: mats.append(q)
            f.material_index = mats.index(q)
    if closed: # side walls at both ends
        for row in (rows[0], rows[-1]):
            f = bm.faces.new(row)
            if closed not in mats: mats.append(closed)
            f.material_index = mats.index(closed)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); o = bpy.data.objects.new('sw', me); s.collection.objects.link(o); [me.materials.append(q) for q in mats]; CUR.append(o); return o
def seats(S, z0, z1, a, b, inner, outer, rows, alt=None):
    prof = []
    for i in range(rows): t0, t1 = i / rows, (i + 1) / rows; za, zb = z0 + (z1 - z0) * t0, z0 + (z1 - z0) * t1; prof += [(f'{inner + (outer - inner) * t0:.4f}', za), (f'{inner + (outer - inner) * t0:.4f}', zb)]
    prof.append((f'{outer:.4f}', z1)); sweep(S, prof[::-1], lambda k, j: (CONCR if k % 9 == 8 else a if (k * 7 + j // 4 * 3) % 5 else b) if j % 2 else b if a is not SEATA else UNDER, alt)
def fine_(S, cut): # every station gives a wide panel and a narrow slit
    o = []
    for k in range(len(S) - 1): a, b = S[k], S[k + 1]; o += [a, [a[i] + (b[i] - a[i]) * cut for i in range(3)]]
    return o + [S[-1]]
def columns(S, off, z, r, every, m=CONCR):
    for k in range(1, len(S) - 1, every): a, n, f = S[k]; tube([(math.sin(a) * (f - off), -math.cos(a) * (f - off), -1), (math.sin(a) * (f - off + .6), -math.cos(a) * (f - off + .6), z)], r, m, 8, 1)
for st in J['arena']:
    S = st['s']
    if st['kind'] == 'main':
        alt = lambda t: .80 + .2 * math.sin(math.pi * min(1, max(0, t))) ** .7; F = fine_(S, .87)
        shell = [(3.4, 7.0), (1.4, 7.6), (.3, 9.6), (0, 13), (.2, 17), (1.2, 20.6), (3.4, 23.2), (7.5, 25.0)]; sweep(F, shell, lambda k, j: (SLIT if 1 <= j <= 4 else FIN2) if k % 2 else FIN, alt); sweep(F, [(7.5, 25.0), (13, 26.0), ('.38', 26.4), ('.30', 26.2)], lambda k, j: FIN2 if k % 2 else ROOFT, alt); sweep(S, [('.30', 26.2), ('.30', 25.5), ('.6', 25.2), (4, 22.8), (3.4, 19)], lambda k, j: UNDER, alt)
        sweep(S, [(9, -1), (9, 7.0), (3.4, 7.0)], lambda k, j: CONCR if j else CONCR if k % 6 == 0 else GLZ); sweep(S, [(5.5, 3.4), (5.5, 3.9), (9, 3.9)], lambda k, j: CONCR); columns(S, 3.6, 7.2, .5, 4); seats(S, 1.2, 21, SEATA, SEATB, .0, .84, 15, alt)
        for a, n, f in (S[0], S[-1]): # closed ends
            P = [(f - 3.4, 7), (f - .3, 9.6), (f, 13), (f - 1.2, 20.6), (f - 7.5, 25), (n + (f - n) * .3, 26.2), (n + (f - n) * .3, 25.4), (n + (f - n) * .82, 20.8), (n, 1.2), (n, -1), (f - 9, -1), (f - 9, 7)]; Z = lambda z: z if z < 8 else 8 + (z - 8) * alt(0)
            for flip in (0, 1): me = bpy.data.meshes.new('e'); bm = bmesh.new(); v = [bm.verts.new((math.sin(a) * r, -math.cos(a) * r, Z(z))) for r, z in P]; bm.faces.new(v[::-1] if flip else v); bmesh.ops.triangulate(bm, faces=bm.faces); bm.to_mesh(me); o = bpy.data.objects.new('e', me); s.collection.objects.link(o); me.materials.append(UNDER); CUR.append(o)
    else:
        sweep(S, [(2.5, 8.2)] + [(0, 8.2 + i * 1.05) for i in range(9)], lambda k, j: UNDER if not j else DARKP if (k + j) % 2 else LITP); sweep(S, [(0, 16.6), (.4, 17.2), ('.45', 17.8)], lambda k, j: ROOFT); sweep(S, [('.45', 17.8), ('.45', 17.4), (.4, 16.6)], lambda k, j: UNDER); sweep(S, [(1.2, -1), (1.2, 4.2), (2.5, 4.2)], lambda k, j: CONCR); sweep(S, [(6, 4.2), (6, 8.2), (2.5, 8.2)], lambda k, j: SLIT); columns(S, 1.6, 8.3, .35, 3); seats(S, 1.2, 15.5, SEATA, SEATB, .0, .9, 11)
        for a, n, f in (S[0], S[-1]):
            for flip in (0, 1): me = bpy.data.meshes.new('e'); bm = bmesh.new(); v = [bm.verts.new((math.sin(a) * r, -math.cos(a) * r, z)) for r, z in [(f, 17), (n + (f - n) * .9, 15.5), (n, 1.2), (n, -1), (f - 1.2, -1), (f - 1.2, 8.2), (f, 8.2)]]; bm.faces.new(v[::-1] if flip else v); bmesh.ops.triangulate(bm, faces=bm.faces); bm.to_mesh(me); o = bpy.data.objects.new('e', me); s.collection.objects.link(o); me.materials.append(UNDER); CUR.append(o)
done('arena', 'stadium', 2.0)
for st in J['cfr']:
    S = st['s']; sweep(S, [(0, -1), (0, 3.2), (0, 3.3), (0, 11.5), (0, 12)], lambda k, j: CONCR if j == 0 else MAROON if j in (1, 3) else GLZ if k % 5 in (1, 2, 3) else PANEL); seats(S, 1.2, 11.5, MAROON, SEATW, .0, .92, 9); sweep(S, [(.6, 15.9), (.6, 16.3), ('.18', 17.5), ('.18', 17.1), (.6, 15.9)], lambda k, j: UNDER if j == 3 else ROOFT); columns(S, .8, 16.2, .22, 4, STEEL)
    for a, n, f in (S[0], S[-1]):
        for flip in (0, 1): me = bpy.data.meshes.new('e'); bm = bmesh.new(); v = [bm.verts.new((math.sin(a) * r, -math.cos(a) * r, z)) for r, z in [(f, 12), (n + (f - n) * .92, 11.5), (n, 1.2), (n, -1), (f, -1)]]; bm.faces.new(v[::-1] if flip else v); bmesh.ops.triangulate(bm, faces=bm.faces); bm.to_mesh(me); o = bpy.data.objects.new('e', me); s.collection.objects.link(o); me.materials.append(CONCR); CUR.append(o)
done('cfr_stadium', 'stadium', 2.0)
for o in DONE: o.hide_render = False
for o in DONE:
    for x in DONE: x.hide_render = x is not o
    vpbr([o], ao=2.0, samples=48, ground=True, smooth=0)
for o in DONE: o.hide_render = False
out = list(DONE) + [lod(o, 3500) for o in DONE]; print({q.name: tris([q]) for q in out}); export(out, '/w/build/models/stadium.glb')
for o in out[len(DONE):]: o.hide_render = True
m = bpy.data.materials['vpbr']; nt = m.node_tree; b = nt.nodes['Principled BSDF']; vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'Color'; nt.links.new(vc.outputs[0], b.inputs['Base Color'])
DONE[1].location = (260, 60, 0); studio((110, 0, 8), 420, -8, 16, 42, (1900, 900)); shoot('/w/build/stadium.jpg')
