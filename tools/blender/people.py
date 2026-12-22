# Pedestrians and the rider, from MakeHuman (MPFB, CC0 assets): one mesh + one 1024 texture + skeleton per person.
#   people.py sheet          renders everybody for a look
#   people.py build          writes build/people/<name>.blend (joined, reduced, baked atlas)
import sys; sys.path.insert(0, '/w/tools/blender')
from common import *
MH = '/w/raw/dl/mh'; OUT = '/w/build/people'; os.makedirs(OUT, exist_ok=True)
# gender 0 = woman, 1 = man; age .5 = 25 years, .7 = about 50, .9 = about 75
CAST = {
    'rider': dict(g=1, age=.5, w=.45, m=.6, h=.52, skin='young_caucasian_male2', hair='short02', wear=['male_casualsuit05'], shoes='shoes04', brow='eyebrow010'),
    'ana': dict(g=0, age=.5, w=.42, m=.5, h=.5, skin='young_caucasian_female', hair='ponytail01', wear=['female_casualsuit01'], shoes='shoes01', brow='eyebrow001'),
    'ioana': dict(g=0, age=.55, w=.5, m=.45, h=.45, skin='young_caucasian_female2', hair='bob01', wear=['female_casualsuit02'], shoes='shoes02', brow='eyebrow002'),
    'elena': dict(g=0, age=.68, w=.55, m=.45, h=.48, skin='middleage_caucasian_female', hair='long01', wear=['female_elegantsuit01'], shoes='shoes03', brow='eyebrow003'),
    'maria': dict(g=0, age=.88, w=.68, m=.4, h=.35, skin='old_caucasian_female', hair='bob02', wear=['female_elegantsuit01'], shoes='shoes05', brow='eyebrow004'),
    'andrei': dict(g=1, age=.5, w=.48, m=.55, h=.55, skin='young_caucasian_male', hair='short01', wear=['male_casualsuit01'], shoes='shoes04', brow='eyebrow010'),
    'mihai': dict(g=1, age=.6, w=.58, m=.6, h=.5, skin='middleage_caucasian_male', hair='short03', wear=['male_casualsuit04'], shoes='shoes06', brow='eyebrow011'),
    'victor': dict(g=1, age=.7, w=.6, m=.5, h=.52, skin='middleage_caucasian_male', hair='short04', wear=['male_elegantsuit01'], shoes='shoes06', brow='eyebrow012'),
    'vasile': dict(g=1, age=.9, w=.62, m=.42, h=.42, skin='old_caucasian_male', hair=None, wear=['male_casualsuit06', 'fedora01'], shoes='shoes05', brow='eyebrow009'),
    'tudor': dict(g=1, age=.52, w=.5, m=.5, h=.6, skin='young_african_male', hair='afro01', wear=['male_casualsuit02'], shoes='shoes01', brow='eyebrow010'),
}
def mpfb():
    if 'user_default' not in [r.module for r in bpy.context.preferences.extensions.repos]: print('repos', [r.module for r in bpy.context.preferences.extensions.repos])
    bpy.ops.extensions.package_install_files(filepath='/w/raw/dl/mpfb.zip', repo='user_default', enable_on_install=True)
    from bl_ext.user_default.mpfb.services.humanservice import HumanService
    from bl_ext.user_default.mpfb.services.targetservice import TargetService
    return HumanService, TargetService
def find(kind, name, ext):
    d = f'{MH}/{kind}/{name}'; fs = sorted(f for f in os.listdir(d) if f.endswith(ext)); return f'{d}/{fs[0]}'
def person(name, HS, TS):
    c = CAST[name]; md = TS.get_default_macro_info_dict(); md.update(gender=c['g'], age=c['age'], weight=c['w'], muscle=c['m'], height=c['h'], proportions=.6)
    md['race'] = dict(asian=0, caucasian=1, african=0) if 'african' not in c['skin'] else dict(asian=0, caucasian=0, african=1)
    b = HS.create_human(macro_detail_dict=md, scale=.1); b.name = name
    HS.set_character_skin(find('skins', c['skin'], '.mhmat'), b, skin_type='MAKESKIN')
    HS.add_builtin_rig(b, 'cmu_mb')
    for kind, n in [('eyes', 'low-poly'), ('eyebrows', c['brow'])] + [('hair', c['hair'])] * bool(c['hair']) + [('clothes', w) for w in c['wear']] + [('clothes', c['shoes'])]:
        HS.add_mhclo_asset(find(kind, n, '.mhclo'), b, asset_type=kind.capitalize() if kind != 'hair' else 'Hair', subdiv_levels=0, material_type='MAKESKIN')
    rig = b.parent
    return rig, b, [o for o in rig.children_recursive if o.type == 'MESH']

import numpy as np, json
from PIL import Image
# shirt colour (replaces the blue shirt and paints out the MakeHuman logo), trouser colour (multiplies the denim, grey first)
PAINT = {'ana': ('#c8553d', None), 'ioana': ('#e8e2d2', None), 'mihai': ('#5b6f52', '#6b6257'), 'vasile': ('#b9b3a4', '#54504a'), 'tudor': ('#d9a441', '#3b3f4a'), 'andrei': (None, None), 'rider': (None, None), 'elena': (None, None), 'maria': (None, None), 'victor': (None, None)}
JEANS_Y = {'female_casualsuit01': .43, 'male_casualsuit04': .41, 'male_casualsuit06': .43, 'male_casualsuit02': .41}
LEGS_X = {'female_casualsuit01': .765, 'male_casualsuit04': .80, 'male_casualsuit06': .78, 'male_casualsuit02': .735}
def diffuse(kind, c):
    k, n = {'body': ('skins', c['skin']), 'suit': ('clothes', c['wear'][0]), 'hat': ('clothes', c['wear'][-1]), 'shoes': ('clothes', c['shoes']), 'hair': ('hair', c['hair']), 'brow': ('eyebrows', c['brow']), 'eyes': ('eyes', 'materials')}[kind]
    d = f'{MH}/{k}/{n}'; f = 'brown.mhmat' if kind == 'eyes' else sorted(x for x in os.listdir(d) if x.endswith('.mhmat'))[0]
    for l in open(f'{d}/{f}'):
        if l.strip().lower().startswith('diffusetexture'): return os.path.join(d, l.split(None, 1)[1].strip())
def px(img, size):
    im = Image.open(img).convert('RGBA'); return np.asarray(im.resize((size, size), Image.LANCZOS)).astype(np.float32) / 255
def repaint(a, suit, name):
    shirt, legs = PAINT[name]
    if not shirt and not legs: return a
    a = a.copy(); H = a.shape[0]; Y, X = np.mgrid[0:H, 0:H] / H
    if suit == 'female_casualsuit02': jm = (Y > .40) & (X < .735) | (Y > .39) & (Y < .47) & (X > .74) & (X < .82)
    else: jm = (Y > JEANS_Y.get(suit, 2)) & (X < LEGS_X.get(suit, 0))
    if shirt and suit in LEGS_X or suit == 'female_casualsuit02':
        r, g, b = a[..., 0], a[..., 1], a[..., 2]; white = suit == 'male_casualsuit06'
        lum = r * .3 + g * .59 + b * .11
        if white: base = .83; odd = (np.abs(r - b) > .05) | (lum < .74)
        else: base = .345; odd = (r > g) | (np.abs(b - r) < .2) | (b < .45)
        from scipy import ndimage; odd = ndimage.binary_dilation(odd & ~jm, iterations=max(2, H // 130))
        L = np.where(odd, 1, np.clip(lum / base, .6, 1.4)); col = np.array([int(shirt[i:i + 2], 16) / 255 for i in (1, 3, 5)]); collar = (~white) & (b > .4) & (r < .08) & (g < .3)
        new = np.clip(col * L[..., None], 0, 1); new[collar] *= .75; m = ~jm; a[m, :3] = new[m]
    if legs:
        col = np.array([int(legs[i:i + 2], 16) / 255 for i in (1, 3, 5)]); g = a[..., :3].mean(-1, keepdims=True); a[jm, :3] = np.clip(col * (g / .38) ** .7, 0, 1)[jm]
    return a
# atlas rectangles (x, y from the top, size) in a 1024 x 1024 texture
def layout(kind): return {'body': (0, 0, 512), 'suit': (512, 0, 512), 'hair': (0, 512, 256), 'shoes': (256, 512, 256), 'hat': (512, 512, 256), 'brow': (768, 512, 128), 'eyes': (896, 512, 128)}[kind]
def finish(name, HS, TS, budget, K=1):
    rig, b, ms = person(name, HS, TS); c = CAST[name]; TS.bake_targets(b); atlas = np.zeros((768 * K, 1024 * K, 4), np.float32); atlas[..., :3] = .3; parts = []
    dg = bpy.context.evaluated_depsgraph_get()
    for m in ms:
        n = m.name.lower(); kind = 'body' if m is b else 'eyes' if 'low-poly' in n or 'eye' in n and 'brow' not in n else 'brow' if 'brow' in n else 'shoes' if 'shoe' in n else 'hat' if 'fedora' in n else 'suit' if 'suit' in n else 'hair'
        for md in list(m.modifiers):
            select([m])
            if md.type == 'ARMATURE': m.modifiers.remove(md)
            else:
                try: bpy.ops.object.modifier_apply(modifier=md.name)
                except Exception as e: print('mod', m.name, md.name, e); m.modifiers.remove(md)
        img = diffuse(kind, c)
        x, y, sz = layout(kind); sz2 = sz * K
        if img:
            a = px(img, sz2); suit = next((w for w in c['wear'] if 'suit' in w), ''); a = repaint(a, suit, name) if kind == 'suit' else a; a = a[..., [2, 1, 0, 3]] if kind == 'suit' and name == 'maria' else a
            if kind == 'hair' and name == 'maria': g = a[..., :3].mean(-1, keepdims=True); a[..., :3] = np.clip(g * .5 + .45, 0, 1)
            if kind not in ('hair', 'brow'): a[..., 3] = 1
            atlas[y * K:y * K + sz2, x * K:x * K + sz2] = a
        else: print('no image', name, m.name, [s.material.name for s in m.material_slots])
        uv = m.data.uv_layers.active.data; e = 1.5 / sz2
        for l in uv: u, v = min(max(l.uv[0] % 1.0001, e), 1 - e), min(max(l.uv[1] % 1.0001, e), 1 - e); l.uv = ((x + u * sz) / 1024, 1 - (y + (1 - v) * sz) / 768)
        m.data.uv_layers.active.name = 'UVMap'; want = budget.get(kind, 300); have = tris([m])
        if have > want:
            d = m.modifiers.new('d', 'DECIMATE'); d.ratio = want / have; d.use_collapse_triangulate = True; select([m]); bpy.ops.object.modifier_apply(modifier='d')
        parts.append(m); print('  ', name, kind, have, '->', tris([m]))
    for m in parts:
        for i in range(len(m.data.uv_layers) - 1, -1, -1):
            if m.data.uv_layers[i].name != 'UVMap': m.data.uv_layers.remove(m.data.uv_layers[i])
    o = join([b] + [p for p in parts if p is not b], name); names = {x.name for x in rig.data.bones}
    for g in [g for g in o.vertex_groups if g.name not in names]: o.vertex_groups.remove(g)
    select([o]); bpy.ops.object.vertex_group_limit_total(group_select_mode='ALL', limit=4); bpy.ops.object.vertex_group_normalize_all(group_select_mode='ALL', lock_active=False); bpy.ops.object.shade_smooth()
    # shrink stray weights away, then one material with the atlas
    im = Image.fromarray((atlas * 255).clip(0, 255).astype(np.uint8)); path = f'{OUT}/{name}.png'; im.save(path); o.data.materials.clear(); mt = mat('p_' + name, '#ffffff', .8, tex=path); nt = mt.node_tree
    nt.links.new(next(n for n in nt.nodes if n.type == 'TEX_IMAGE').outputs[1], nt.nodes['Principled BSDF'].inputs['Alpha']); o.data.materials.append(mt)
    for p in o.data.polygons: p.material_index = 0
    md = o.modifiers.new('arm', 'ARMATURE'); md.object = rig; return rig, o
CLIPS = {'f': ('walk', '69_01', .8, 1.6), 'm': ('walk', '07_01', .8, 1.5), 'o': ('walk', '08_01', .8, 1.6), 'i': ('idle', '18_08', 4, 6), 'j': ('idle', '40_10', 4, 6)}
def yup(M): # Blender -> glTF axes
    A = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1]], float); return A @ M @ A.T
if __name__ == '__main__':
    s = reset(); HS, TS = mpfb(); x = 0; names = [a for a in ARGS[1:]] or list(CAST)
    if ARGS[0] == 'sheet':
        for n in names: rig, b, ms = person(n, HS, TS); rig.location.x = x; x += 1.0
        studio(((x - 1) / 2, 0, .9), 12, 12, 6, 52, (2000, 640)); shoot('/w/build/people_sheet.jpg')
    if ARGS[0] == 'build':
        import mocap; meta = {}; blob = b''; W, I = 32, 48; clips = {}; objs = []
        for k, (kind, f, lo, hi) in CLIPS.items():
            bv = mocap.Bvh(f'/w/raw/bvh/{f}.bvh'); clips[k] = (bv, *mocap.loop(bv, W if kind == 'walk' else I, kind, lo, hi)); print('clip', k, f, 'err %.2f speed %.1f T %.2f' % (clips[k][5], clips[k][3], clips[k][4]), flush=True)
        for n in names:
            big = n == 'rider'; rig, o = finish(n, HS, TS, dict(body=4200, suit=6500, hair=1800, shoes=1200, eyes=150, brow=80) if big else dict(body=1500, suit=1900, hair=750, shoes=420, hat=260, eyes=60, brow=40), 2 if big else 1)
            print(n, tris([o]), 'tris', len(rig.data.bones), 'bones', flush=True); objs.append((n, rig, o))
            if big: select([o, rig], rig); bpy.ops.export_scene.gltf(filepath=f'{OUT}/{n}.glb', export_format='GLB', use_selection=True, export_yup=True, export_animations=False, export_skins=True, export_image_format='WEBP', export_image_quality=84); continue
            wk = 'f' if CAST[n]['g'] == 0 else 'o' if CAST[n]['age'] > .65 else 'm'; idle = 'i' if CAST[n]['g'] else 'j'
            info = dict(bones=[x.name for x in rig.data.bones], walk=[0, W], idle=[W, I], off=len(blob)); mats = []
            for k, key in ((wk, 'walk'), (idle, 'idle')):
                bv, R, H, sp, T, _ = clips[k]; M, sc = mocap.retarget(rig, bv, R, H); mats.append(yup(M)); info[key + '_s'] = round(T, 3)
                if key == 'walk': info['speed'] = round(sp * sc, 3)
            blob += np.concatenate(mats)[:, :, :3, :].astype(np.float16).tobytes(); meta[n] = info
            # reduced version for the distance
            lo_ = o.copy(); lo_.data = o.data.copy(); lo_.name = lo_.data.name = n + '_far'; s.collection.objects.link(lo_); select([lo_]); d = lo_.modifiers.new('d', 'DECIMATE'); d.ratio = .2; bpy.ops.object.modifier_move_to_index(modifier='d', index=0); bpy.ops.object.modifier_apply(modifier='d')
            lo_.parent = rig; select([o, lo_, rig], rig); bpy.ops.export_scene.gltf(filepath=f'{OUT}/{n}.glb', export_format='GLB', use_selection=True, export_yup=True, export_animations=False, export_skins=True, export_image_format='WEBP', export_image_quality=82)
            # preview: put the mesh in a walking pose with the skinning matrices
            co = np.array([v.co for v in o.data.vertices]); w = np.zeros((len(co), len(rig.data.bones))); bi = {x.name: i for i, x in enumerate(rig.data.bones)}
            for v in o.data.vertices:
                for g in v.groups: w[v.index, bi[o.vertex_groups[g.group].name]] = g.weight
            bv, R, H, sp, T, _ = clips[wk]; M, _ = mocap.retarget(rig, bv, R, H); fr = (len(objs) * 7) % W; h = np.c_[co, np.ones(len(co))]; new = np.einsum('vb,bij,vj->vi', w, M[fr], h)[:, :3]
            pv = o.copy(); pv.data = o.data.copy(); pv.modifiers.clear(); s.collection.objects.link(pv); pv.data.vertices.foreach_set('co', new.astype(np.float32).ravel()); pv.parent = None; pv.location = (len(objs) * .95, 0, 0); pv.rotation_euler.z = math.radians(35); lo_.hide_render = True; o.hide_render = True
        if meta: open(f'{OUT}/walk.bin', 'wb').write(blob); json.dump(meta, open(f'{OUT}/people.json', 'w')); print(len(blob) // 1024, 'KB of poses', {k: (v['speed'], v['walk_s']) for k, v in meta.items()})
        n = len(objs); studio((n * .95 / 2 + .3, 0, .9), 12, 5, 7, 50, (2000, 640)); shoot('/w/build/people_walk.jpg')
