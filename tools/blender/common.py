# Shared helpers for the Blender builds.
import bpy, sys, os, math
import numpy as np
from mathutils import Vector, Matrix, Euler, Quaternion
ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene; s.render.engine = 'CYCLES'
    pr = bpy.context.preferences.addons['cycles'].preferences
    try:
        pr.compute_device_type = 'CUDA'; pr.get_devices()
        for d in pr.devices: d.use = True
        s.cycles.device = 'GPU'
    except Exception as e: print('no gpu', e)
    return s

def srgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c)

def mat(name, col='#cccccc', rough=.6, metal=0, emit=None, alpha=1, tex=None):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*srgb(col), 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal; b.inputs['Alpha'].default_value = alpha
    m.diffuse_color = (*srgb(col), 1)
    if emit: b.inputs['Emission Color'].default_value = (*srgb(emit), 1); b.inputs['Emission Strength'].default_value = 1
    if tex:
        n = m.node_tree.nodes.new('ShaderNodeTexImage'); n.image = bpy.data.images.load(tex); m.node_tree.links.new(n.outputs[0], b.inputs['Base Color'])
    return m

def tris(objs): 
    n = 0
    for o in objs:
        if o.type == 'MESH': o.data.calc_loop_triangles(); n += len(o.data.loop_triangles)
    return n

def select(objs, active=None):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = active or objs[0]

def join(objs, name):
    select(objs); bpy.ops.object.join(); o = bpy.context.active_object; o.name = o.data.name = name; return o

PAINTED = set()   # material names whose colour the game may replace (car paint, coats, awnings)
def vpbr(objs, ao=0, samples=48, ground=False, smooth=1):
    """Bakes materials into vertex data so a whole model is one draw call: colour (x AO), UVMap = (roughness, metalness), uv2 = (paintable, emissive)."""
    s = bpy.context.scene
    if ao:
        s.cycles.samples = samples; s.world = s.world or bpy.data.worlds.new('w'); s.world.light_settings.distance = ao
        if ground: bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, -.004)); gp = bpy.context.active_object
    for o in objs:
        me = o.data
        for a in list(me.color_attributes): me.color_attributes.remove(a)
        occ = np.ones(len(me.loops))
        if ao:
            a = me.color_attributes.new('ao', 'BYTE_COLOR', 'CORNER'); me.color_attributes.active_color = a; me.color_attributes.render_color_index = 0; select([o]); bpy.ops.object.bake(type='AO', target='VERTEX_COLORS')
            c = np.zeros(len(me.loops) * 4); a.data.foreach_get('color', c); occ = c[::4].copy(); me.color_attributes.remove(a)
            # average over the corners of each vertex, then along the edges, to remove baking noise
            nv = len(me.vertices); vi = np.zeros(len(me.loops), int); me.loops.foreach_get('vertex_index', vi); E = np.zeros(len(me.edges) * 2, int); me.edges.foreach_get('vertices', E); E = E.reshape(-1, 2)
            n = np.maximum(np.bincount(vi, minlength=nv), 1); V = np.bincount(vi, occ, nv) / n; d = 1 + np.bincount(E.ravel(), minlength=nv)
            for _ in range(smooth): V = (V + np.bincount(E[:, 0], V[E[:, 1]], nv) + np.bincount(E[:, 1], V[E[:, 0]], nv)) / d
            occ = V[vi]
        prop = []
        for sl in o.material_slots:
            m = sl.material; b = m.node_tree.nodes['Principled BSDF'].inputs; em = b['Emission Strength'].default_value * max(b['Emission Color'].default_value[:3]); prop.append((*b['Base Color'].default_value[:3], b['Roughness'].default_value, b['Metallic'].default_value, 1 if m.name in PAINTED else 0, em))
        prop = np.array(prop); mi = np.zeros(len(me.polygons), int); me.polygons.foreach_get('material_index', mi); lt = np.zeros(len(me.polygons), int); me.polygons.foreach_get('loop_total', lt); P = prop[np.repeat(np.clip(mi, 0, len(prop) - 1), lt)]
        while me.uv_layers: me.uv_layers.remove(me.uv_layers[0])
        u0 = me.uv_layers.new(name='UVMap'); u1 = me.uv_layers.new(name='uv2'); u0.data.foreach_set('uv', P[:, 3:5].ravel()); u1.data.foreach_set('uv', P[:, 5:7].clip(0, 1).ravel())
        c = me.color_attributes.new('Color', 'FLOAT_COLOR', 'CORNER'); c.data.foreach_set('color', np.c_[P[:, :3] * (.25 + .75 * occ[:, None]), np.ones(len(P))].ravel()); me.color_attributes.active_color = c; me.color_attributes.render_color_index = 0
        me.materials.clear(); me.materials.append(mat('vpbr', '#ffffff')); me.polygons.foreach_set('material_index', np.zeros(len(me.polygons), int))
    if ao and ground: bpy.data.objects.remove(gp)

def lod(o, target, name=None):
    c = o.copy(); c.data = o.data.copy(); c.name = c.data.name = name or o.name + '_far'; bpy.context.scene.collection.objects.link(c); n = tris([c])
    if n > target: d = c.modifiers.new('d', 'DECIMATE'); d.ratio = target / n; select([c]); bpy.ops.object.modifier_apply(modifier='d')
    c.data.validate(); return c

def studio(target=(0, 0, 1), dist=5, az=35, el=12, lens=60, size=(900, 900), ground=True):
    """Camera, sun and sky for contact-sheet renders."""
    s = bpy.context.scene
    if not s.world: s.world = bpy.data.worlds.new('w')
    s.world.use_nodes = True; bg = s.world.node_tree.nodes.get('Background') or s.world.node_tree.nodes.new('ShaderNodeBackground'); bg.inputs[0].default_value = (.62, .72, .85, 1); bg.inputs[1].default_value = .9
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); s.collection.objects.link(cam); s.camera = cam; cam.data.lens = lens
    a, e = math.radians(az), math.radians(el); t = Vector(target); cam.location = t + dist * Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))); cam.rotation_euler = (t - cam.location).to_track_quat('-Z', 'Y').to_euler()
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); s.collection.objects.link(sun); sun.data.energy = 3.2; sun.data.angle = .02; sun.rotation_euler = (math.radians(50), 0, math.radians(35))
    made = [cam, sun]
    if ground:
        bpy.ops.mesh.primitive_plane_add(size=60); g = bpy.context.active_object; g.data.materials.append(mat('studio_ground', '#8d8a84', .95)); made.append(g)
    s.render.resolution_x, s.render.resolution_y = size; s.cycles.samples = 40; s.cycles.use_denoising = True; s.view_settings.view_transform = 'AgX'
    return made

def shoot(path): bpy.context.scene.render.image_settings.file_format = 'JPEG'; bpy.context.scene.render.filepath = path; bpy.ops.render.render(write_still=True)

def export(objs, path, anim=False, **kw):
    select(objs)
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_apply=not anim, export_yup=True, export_animations=anim, export_skins=anim, export_image_format='WEBP', export_image_quality=82, export_materials='EXPORT', export_vertex_color='ACTIVE', **kw)
    print('export', path, os.path.getsize(path) // 1024, 'KB', tris(objs), 'tris')
