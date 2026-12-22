# Renders the raw Poly Haven props side by side with their sizes.
import sys; sys.path.insert(0, '/w/tools/blender')
from common import *
s = reset(); x = 0
for n in sorted(os.listdir('/w/raw/ph')):
    if n == 'tex': continue
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f'/w/raw/ph/{n}/{n}.gltf'); new = [o for o in bpy.data.objects if o not in before]; ms = [o for o in new if o.type == 'MESH']; bpy.context.view_layer.update()
    P = [o.matrix_world @ Vector(c) for o in ms for c in o.bound_box]; lo = [min(p[i] for p in P) for i in range(3)]; hi = [max(p[i] for p in P) for i in range(3)]; print(n, [round(h - l, 2) for l, h in zip(lo, hi)], tris(ms), [o.name for o in ms][:8])
    k = 1.8 / max(hi[0] - lo[0], hi[2] - lo[2], hi[1] - lo[1])
    e = bpy.data.objects.new('e', None); s.collection.objects.link(e)
    for o in new:
        if o.parent is None: o.parent = e
    e.scale = (k,) * 3; e.location = (x - (lo[0] + hi[0]) / 2 * k, 0, -lo[2] * k); x += 2.1
studio(((x - 2.1) / 2, 0, .9), 24, 0, 8, 38, (2000, 420)); shoot('/w/build/ph.jpg')
