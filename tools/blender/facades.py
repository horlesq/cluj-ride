# Models facade bays (windows, gates, shopfronts, balconies) as real geometry and bakes each to 512 px tiles:
#   build/facades/<name>_{alb,nor,msk}.png   alb = colour, nor = (nx, ny, AO), msk = (tint, glass/roughness, depth)
# Then packs all tiles into vertical strips public/tex/fac_{alb,nor,msk}.webp in the order of TILES (see src/buildings.js).
# Built in the XY plane (metres), +Z towards the street; wall surface is z = 0.
import bpy, math, sys, os, random
from mathutils import Vector
OUT = '/w/build/facades'; os.makedirs(OUT, exist_ok=True)
RES = 512
args = sys.argv[sys.argv.index('--') + 1:]
MATS = {}
# name: colour (sRGB), roughness, tint (1 = takes the building colour), grain (0..1)
DEF = {
    'wall': ('#f4f2ee', .92, 1, .0), 'trim': ('#f2efe8', .85, .35, .0), 'plinth': ('#b9b4aa', .95, .25, .25), 'stone': ('#cfc7b6', .9, .12, .3),
    'frame_w': ('#ebe8e0', .5, 0, 0), 'frame_b': ('#5b3a26', .55, 0, .5), 'frame_g': ('#3f5145', .5, 0, .2), 'frame_k': ('#2b2d30', .4, 0, 0), 'frame_a': ('#8d9296', .35, 0, 0),
    'wood': ('#5a3a24', .6, 0, .8), 'wood_g': ('#33463c', .6, 0, .6), 'wood_l': ('#8a5f3b', .6, 0, .8), 'iron': ('#1d1e20', .5, 0, 0), 'metal': ('#b9bdbf', .4, 0, .1), 'tin': ('#7c8286', .45, 0, .2),
    'gate_m': ('#6f7f86', .55, 0, .25), 'skin': ('#5d6d78', .25, 0, .05), 'pane': ('#9fb2ba', .15, 0, 0),
    'dark': ('#15161a', .9, 0, 0), 'room': ('#2b2723', .9, 0, .3), 'roomw': ('#5a4c3c', .9, 0, .3), 'curtain': ('#e6e1d6', .9, 0, .2), 'curtain2': ('#c8b695', .9, 0, .2), 'blind': ('#d9d6cc', .8, 0, 0),
    'goods1': ('#b5533c', .7, 0, .5), 'goods2': ('#c99a4b', .7, 0, .5), 'goods3': ('#55707c', .7, 0, .5), 'goods4': ('#d9d2c4', .7, 0, .5), 'lamp': ('#fff0cf', .5, 0, 0),
    'panel': ('#e9e6df', .93, 1, .15), 'joint': ('#8f8b83', .95, .3, 0), 'clad': ('#e2e4e4', .5, 1, .05), 'door_pvc': ('#6f5a48', .5, 0, .3), 'balc': ('#e2ded4', .85, .5, .2), 'ac': ('#dcdcd6', .5, 0, 0), 'pot': ('#a1502f', .9, 0, .2), 'leaf': ('#4c6b2f', .8, 0, .9), 'flower': ('#c2334a', .8, 0, .9),
}
def srgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c]
def material(name, mode):
    key = f'{name}:{mode}'
    if key in MATS: return MATS[key]
    m = bpy.data.materials.new(key); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); L = nt.links.new
    out = nt.nodes.new('ShaderNodeOutputMaterial'); em = nt.nodes.new('ShaderNodeEmission'); L(em.outputs[0], out.inputs[0])
    col, rough, tint, grain = DEF[name] if name != 'glass' else ('#000000', 0, 0, 0)
    if mode == 'alb':
        rgb = srgb(col)
        if grain:
            tc = nt.nodes.new('ShaderNodeNewGeometry'); mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (22, 2.2, 9) if 'wood' in name or 'frame_b' in name else (6, 6, 6)
            n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 2.5; n.inputs['Detail'].default_value = 6
            r = nt.nodes.new('ShaderNodeMapRange'); r.inputs['From Min'].default_value = .25; r.inputs['From Max'].default_value = .75; r.inputs['To Min'].default_value = 1 - .55 * grain; r.inputs['To Max'].default_value = 1 + .3 * grain
            mul = nt.nodes.new('ShaderNodeVectorMath'); mul.operation = 'SCALE'; mul.inputs[0].default_value = rgb
            L(tc.outputs['Position'], mp.inputs[0]); L(mp.outputs[0], n.inputs[0]); L(n.outputs[0], r.inputs[0]); L(r.outputs[0], mul.inputs['Scale']); L(mul.outputs[0], em.inputs[0])
        else: em.inputs[0].default_value = (*rgb, 1)
    elif mode == 'msk':
        # green: 0..0.5 = roughness / 2 of solid surfaces, 1 = glass
        g = nt.nodes.new('ShaderNodeNewGeometry'); s = nt.nodes.new('ShaderNodeSeparateXYZ'); L(g.outputs['Position'], s.inputs[0])
        r = nt.nodes.new('ShaderNodeMapRange'); r.inputs['From Min'].default_value = -.5; r.inputs['From Max'].default_value = .5; L(s.outputs[2], r.inputs[0])
        c = nt.nodes.new('ShaderNodeCombineColor'); c.inputs[0].default_value = tint; c.inputs[1].default_value = 1 if name == 'glass' else rough / 2; L(r.outputs[0], c.inputs[2]); L(c.outputs[0], em.inputs[0])
    elif mode == 'nor':
        g = nt.nodes.new('ShaderNodeNewGeometry'); v = nt.nodes.new('ShaderNodeVectorMath'); v.operation = 'MULTIPLY_ADD'; v.inputs[1].default_value = (.5,) * 3; v.inputs[2].default_value = (.5,) * 3
        L(g.outputs['Normal'], v.inputs[0]); s = nt.nodes.new('ShaderNodeSeparateXYZ'); L(v.outputs[0], s.inputs[0])
        ao = nt.nodes.new('ShaderNodeAmbientOcclusion'); ao.samples = 32; ao.inputs['Distance'].default_value = .55; ao.only_local = False
        c = nt.nodes.new('ShaderNodeCombineColor'); L(s.outputs[0], c.inputs[0]); L(s.outputs[1], c.inputs[1]); L(ao.outputs['AO'], c.inputs[2]); L(c.outputs[0], em.inputs[0])
    MATS[key] = m
    return m

OBJ = []
def plate(outline, z0, z1, mat, holes=(), bevel=.012):
    """Extruded 2D shape (with holes) between depths z0 and z1, with bevelled edges."""
    cu = bpy.data.curves.new('p', 'CURVE'); cu.dimensions = '2D'; cu.fill_mode = 'BOTH'
    b = min(bevel, (z1 - z0) * .45)
    cu.extrude = (z1 - z0) / 2 - b; cu.bevel_depth = b; cu.bevel_resolution = 1; cu.offset = -b
    for ring in [outline, *holes]:
        sp = cu.splines.new('POLY'); sp.points.add(len(ring) - 1); sp.use_cyclic_u = True
        for p, (x, y) in zip(sp.points, ring): p.co = (x, y, 0, 1)
    o = bpy.data.objects.new('p', cu); o.location.z = (z0 + z1) / 2; o['m'] = mat
    bpy.context.scene.collection.objects.link(o); OBJ.append(o); return o
def rect(x0, y0, x1, y1): return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
def box(x0, y0, x1, y1, z0, z1, mat, bevel=.01): return plate(rect(x0, y0, x1, y1), z0, z1, mat, (), bevel)
def arch(x0, y0, x1, y1, rise, n=20, pointed=False):
    """Opening with an arched top; y1 is the crown, rise the arch height."""
    c, w = (x0 + x1) / 2, (x1 - x0) / 2; ys = y1 - rise; pts = [(x0, y0), (x1, y0)]
    if pointed:
        R = (w * w + rise * rise) / (2 * w)
        a1 = math.asin(min(1, rise / R))
        pts += [(x1 - R + R * math.cos(a1 * i / n), ys + R * math.sin(a1 * i / n)) for i in range(n + 1)]
        pts += [(x0 + R - R * math.cos(a1 * i / n), ys + R * math.sin(a1 * i / n)) for i in range(n - 1, -1, -1)]
    else:
        R = (w * w + rise * rise) / (2 * rise); cy = y1 - R; a = math.asin(min(1, w / R)) if rise <= w else math.pi / 2
        pts += [(c + R * math.sin(a - 2 * a * i / n), cy + R * math.cos(a - 2 * a * i / n)) for i in range(n + 1)]
    return pts
def grow(shape, d):
    """Offsets an opening outline outward (about its box centre); good enough for surrounds."""
    xs, ys = [p[0] for p in shape], [p[1] for p in shape]; cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2; w, h = (max(xs) - min(xs)) / 2, (max(ys) - min(ys)) / 2
    return [(cx + (x - cx) * (w + d) / w, cy + (y - cy) * (h + d) / h) for x, y in shape]
def glass(shape, z): plate(shape, z - .004, z, 'glass', (), 0)

def interior(x0, y0, x1, y1, z, kind, rng):
    box(x0 - .1, y0 - .1, x1 + .1, y1 + .1, z - .5, z - .45, 'room', 0)
    w = x1 - x0
    if kind == 'curtain':
        m = rng.choice(['curtain', 'curtain', 'curtain2'])
        for s in (0, 1):
            cw = w * rng.uniform(.22, .4); n = 7
            for i in range(n):
                a = (x0 + cw * i / n) if s == 0 else (x1 - cw * (i + 1) / n); box(a, y0 - .05, a + cw / n * .98, y1 + .05, z - .14, z - .07 - .03 * (i % 2), m, .02)
        for i in range(14): box(x0 + w * i / 14, y0, x0 + w * (i + 1) / 14, y1, z - .24 - .015 * (i % 2), z - .2, 'blind', .01) if kind == 'curtain' and rng.random() < 2 else None
    elif kind == 'blind':
        h = (y1 - y0) * rng.uniform(.3, .75); n = int(h / .05)
        for i in range(n): box(x0, y1 - .05 * (i + 1), x1, y1 - .05 * i - .006, z - .1, z - .08, 'blind', .003)
    elif kind == 'shop':
        box(x0 - .1, y0 - .1, x1 + .1, y1 + .1, z - .449, z - .44, 'roomw', 0)
        for r in range(3):
            y = y0 + .25 + r * (y1 - y0) * .27; box(x0, y - .04, x1, y, z - .42, z - .2, 'wood_l', .005); x = x0 + .05
            while x < x1 - .15:
                gw = rng.uniform(.08, .26); gh = rng.uniform(.12, .42); box(x, y, min(x + gw, x1), y + gh, z - .4, z - .24, rng.choice(['goods1', 'goods2', 'goods3', 'goods4']), .015); x += gw + rng.uniform(.02, .12)
        for i in range(3): box(x0 + w * (i + .5) / 3 - .1, y1 - .12, x0 + w * (i + .5) / 3 + .1, y1 - .05, z - .35, z - .2, 'lamp', .02)

def casement(shape, z, fr, rng, cols=2, transom=.68, kind='curtain', bars=0, fw=.06):
    xs, ys = [p[0] for p in shape], [p[1] for p in shape]; x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    interior(x0, y0, x1, y1, z - .05, kind, rng)
    plate(shape, z - .05, z + .02, fr, [grow(shape, -fw)], .01)
    w = (x1 - x0); yt = y0 + (y1 - y0) * transom if transom else y1
    for i in range(1, cols): box(x0 + w * i / cols - fw * .62, y0, x0 + w * i / cols + fw * .62, yt if transom and cols > 2 else y1 - .02, z - .04, z + .035, fr)
    if transom: box(x0, yt - fw * .6, x1, yt + fw * .6, z - .04, z + .045, fr)
    for i in range(cols):   # sashes
        a, b = x0 + w * i / cols + fw * .8, x0 + w * (i + 1) / cols - fw * .8
        if transom: plate(rect(a, y0 + fw * .9, b, yt - fw * .8), z - .035, z + .008, fr, [rect(a + .045, y0 + fw * .9 + .05, b - .045, yt - fw * .8 - .045)], .008)
        for k in range(bars): yy = y0 + (yt - y0) * (k + 1) / (bars + 1); box(a, yy - .012, b, yy + .012, z - .03, z + .004, fr, .004)
    glass(shape, z - .02)

def sill(x0, x1, y, d=.12, mat='trim'): box(x0, y - .09, x1, y, -.02, d, mat, .02); box(x0 + .05, y - .15, x1 - .05, y - .09, -.02, d * .55, mat, .015)
def wall(W, H, holes, mat='wall'): plate(rect(-.5, -.5, W + .5, H + .5), -.45, 0, mat, holes, .012)
def rustic(W, H, y0, y1, avoid, step=.42):
    """Horizontal rusticated courses, interrupted at the openings [(x0, x1, y0, y1)]."""
    y = y0
    while y < y1 - .1:
        segs = [(-.5, W + .5)]
        for a, b, c, d in avoid:
            if y + step > c and y < d: segs = [s for p, q in segs for s in ((p, min(q, a)), (max(p, b), q)) if s[1] - s[0] > .05]
        for a, b in segs: box(a, y + .02, b, y + step - .02, -.02, .035, 'wall', .02)
        y += step
def cornice(W, y, d=.14, mat='trim'):
    box(-.5, y - .06, W + .5, y, -.02, d, mat, .015); box(-.5, y - .13, W + .5, y - .06, -.02, d * .65, mat, .02); box(-.5, y - .19, W + .5, y - .13, -.02, d * .3, mat, .01)
def plinth(W, h=.55, avoid=()):
    segs = [(-.5, W + .5)]
    for a, b in avoid: segs = [s for p, q in segs for s in ((p, min(q, a)), (max(p, b), q)) if s[1] - s[0] > .02]
    for a, b in segs: box(a, -.5, b, h, -.02, .05, 'plinth', .015)
def balustrade(x0, x1, y0, h, z):
    box(x0, y0 + h - .05, x1, y0 + h, z - .025, z + .025, 'iron'); box(x0, y0 + .06, x1, y0 + .1, z - .02, z + .02, 'iron'); n = int((x1 - x0) / .11)
    for i in range(n + 1): x = x0 + (x1 - x0) * i / n; box(x - .009, y0, x + .009, y0 + h, z - .009, z + .009, 'iron', .002)
    for i in range(0, n, 2):
        x = x0 + (x1 - x0) * (i + 1) / n; r = .05; cy = y0 + h * .55; ring = [(x + r * math.cos(t * .3927), cy + r * 1.7 * math.sin(t * .3927)) for t in range(16)]; plate(ring, z - .008, z + .008, 'iron', [grow(ring, -.014)], .002)

T = {}
def tile(w, h):
    def deco(f): T[f.__name__] = (f, w, h); return f
    return deco

# ---- historic centre, upper floors (3.2 x 3.9 m)
@tile(3.2, 3.9)
def cu_plain(W, H, r):
    o = rect(1.02, .85, 2.18, 3.0); wall(W, H, [o]); plate(grow(o, .16), -.02, .05, 'trim', [o]); casement(o, -.17, 'frame_w', r); sill(.8, 2.4, .85); cornice(W, H, .1)
@tile(3.2, 3.9)
def cu_pediment(W, H, r):
    o = rect(1.02, .8, 2.18, 2.85); wall(W, H, [o]); plate(grow(o, .15), -.02, .06, 'trim', [o]); casement(o, -.17, 'frame_w', r); sill(.78, 2.42, .8, .15)
    box(.76, 3.02, 2.44, 3.12, -.02, .17, 'trim', .02); plate([(.72, 3.12), (2.48, 3.12), (1.6, 3.52)], -.02, .19, 'trim', [[(1.02, 3.18), (2.18, 3.18), (1.6, 3.43)]], .02); plate([(1.02, 3.18), (2.18, 3.18), (1.6, 3.43)], -.02, .08, 'trim'); box(1.5, 2.85, 1.7, 3.08, 0, .13, 'trim', .02)
    for x in (.86, 2.34): box(x - .07, 2.72, x + .07, 3.02, 0, .13, 'trim', .03)
    cornice(W, H, .12)
@tile(3.2, 3.9)
def cu_arched(W, H, r):
    o = arch(1.0, .8, 2.2, 3.15, .6); wall(W, H, [o]); plate(grow(o, .17), -.02, .07, 'trim', [o]); casement(o, -.17, 'frame_b', r, 2, .7); sill(.76, 2.44, .8, .15); box(1.49, 3.08, 1.71, 3.48, 0, .16, 'trim', .03)
    for x in (.32, 2.88): box(x - .2, .1, x + .2, 3.55, -.02, .05, 'trim', .015); box(x - .25, 3.45, x + .25, 3.6, -.02, .1, 'trim', .02); box(x - .25, 0, x + .25, .16, -.02, .09, 'trim', .02)
    cornice(W, H, .16)
@tile(3.2, 3.9)
def cu_baroque(W, H, r):
    o = arch(1.02, .95, 2.18, 3.0, .17); wall(W, H, [o]); plate(grow(o, .2), -.02, .05, 'trim', [o]); plate(grow(o, .11), 0, .085, 'trim', [o]); casement(o, -.17, 'frame_w', r, 2, .7); sill(.74, 2.46, .95, .14)
    top = [(x, y + .2) for x, y in arch(.72, 3.0, 2.48, 3.38, .3)]; plate(top, -.02, .16, 'trim', (), .03); box(.95, .3, 2.25, .72, -.02, .045, 'trim', .015); box(1.05, .38, 2.15, .64, .02, .06, 'wall', .015)
    for x in (.8, 2.4): box(x - .08, 2.75, x + .08, 3.1, 0, .12, 'trim', .03); box(x - .06, .45, x + .06, .8, 0, .11, 'trim', .03)
    cornice(W, H, .12)
@tile(3.2, 3.9)
def cu_balcony(W, H, r):
    o = rect(1.0, .12, 2.2, 3.0); wall(W, H, [o]); plate(grow(o, .16), -.02, .06, 'trim', [o]); casement(o, -.17, 'frame_w', r, 2, .76, 'curtain', 1); box(.74, 3.18, 2.46, 3.3, -.02, .18, 'trim', .025)
    box(.45, -.02, 2.75, .12, -.02, .42, 'stone', .02); balustrade(.5, 2.7, .12, .98, .38)
    for x in (.7, 2.5): box(x - .08, -.4, x + .08, -.02, 0, .3, 'trim', .03)
    cornice(W, H, .1)
@tile(3.2, 3.9)
def cu_twin(W, H, r):
    a, b = arch(.72, .85, 1.5, 3.0, .39), arch(1.7, .85, 2.48, 3.0, .39); wall(W, H, [a, b])
    for o in (a, b): plate(grow(o, .1), -.02, .06, 'trim', [o]); casement(o, -.17, 'frame_b', r, 1, .72)
    sill(.55, 2.65, .85, .14); plate(arch(.5, 3.1, 2.7, 3.45, .3), -.02, .12, 'trim', (), .03); cornice(W, H, .13)
# ---- historic centre, ground floor (3.2 x 3.9)
@tile(3.2, 3.9)
def cg_window(W, H, r):
    o = rect(1.05, 1.05, 2.15, 2.95); wall(W, H, [o]); rustic(W, H, .55, 3.55, [(.86, 2.34, .9, 3.2)]); plate(grow(o, .15), -.02, .07, 'trim', [o]); casement(o, -.17, 'frame_b', r, 2, .68, 'blind'); sill(.85, 2.35, 1.05, .14); plinth(W); cornice(W, H, .2)
@tile(3.2, 3.9)
def cg_gate(W, H, r):
    o = arch(.45, -.6, 2.75, 3.3, 1.15); wall(W, H, [o]); rustic(W, H, .55, 3.55, [(.2, 3.0, -1, 3.6)]); plate(grow(o, .2), -.02, .09, 'stone', [o], .02); box(1.42, 3.1, 1.78, 3.62, 0, .2, 'stone', .04)
    plate(o, -.32, -.24, 'wood_g'); box(.45, 2.12, 2.75, 2.26, -.26, -.14, 'wood_g', .02)
    for s in (0, 1):
        x0 = .5 + s * 1.12; box(x0, -.5, x0 + 1.06, 2.1, -.25, -.2, 'wood_g')
        for y0, y1 in ((.12, .85), (.98, 2.0)): plate(rect(x0 + .12, y0, x0 + .94, y1), -.2, -.165, 'wood_g', [rect(x0 + .2, y0 + .08, x0 + .86, y1 - .08)]); box(x0 + .25, y0 + .13, x0 + .81, y1 - .13, -.21, -.17, 'wood_g', .025)
    for i in range(9): a = math.pi * (i + .5) / 9; plate([(1.6 + .2 * math.cos(a - .05), 2.26 + .2 * math.sin(a - .05)), (1.6 + 1.0 * math.cos(a - .02), 2.26 + .92 * math.sin(a - .02)), (1.6 + 1.0 * math.cos(a + .02), 2.26 + .92 * math.sin(a + .02)), (1.6 + .2 * math.cos(a + .05), 2.26 + .2 * math.sin(a + .05))], -.24, -.19, 'wood_g', (), .004)
    box(1.48, .95, 1.52, 1.12, -.18, -.12, 'metal', .01); plinth(W, .55, [(.25, 2.95)]); cornice(W, H, .2)
@tile(3.2, 3.9)
def cg_shop_arch(W, H, r):
    o = arch(.35, .35, 2.85, 3.25, .8); wall(W, H, [o]); plate(grow(o, .15), -.02, .08, 'trim', [o], .02); box(1.45, 3.1, 1.75, 3.55, 0, .18, 'trim', .04); casement(o, -.2, 'frame_k', r, 3, .74, 'shop', 0, .05); box(.3, .25, 2.9, .36, -.1, .12, 'stone', .02); plinth(W, .3, [(.2, 3.0)]); cornice(W, H, .2)
@tile(3.2, 3.9)
def cg_shop_wood(W, H, r):
    o = rect(.18, .1, 3.02, 3.4); wall(W, H, [o]); f = 'wood_g'
    box(.18, 2.75, 3.02, 3.35, -.2, .1, f, .02); box(.1, 3.35, 3.1, 3.45, -.1, .2, f, .025); box(.3, 2.85, 2.9, 3.25, .06, .12, f, .015)
    for x in (.18, 2.8): box(x, .1, x + .22, 2.75, -.2, .08, f, .02); box(x + .05, .3, x + .17, 2.6, .05, .1, f, .01)
    box(.4, .1, 2.8, .62, -.2, .02, f); plate(rect(.5, .18, 1.5, .54), 0, .05, f, [rect(.58, .25, 1.42, .47)]); plate(rect(1.7, .18, 2.7, .54), 0, .05, f, [rect(1.78, .25, 2.62, .47)])
    casement(rect(.4, .62, 2.8, 2.75), -.15, f, r, 2, .8, 'shop', 0, .05); plinth(W, .1, [(.1, 3.1)]); cornice(W, H, .2)
@tile(3.2, 3.9)
def cg_shop_door(W, H, r):
    o = rect(.25, .02, 2.95, 3.0); wall(W, H, [o]); plate(grow(o, .12), -.02, .06, 'trim', [o]); casement(rect(1.35, .35, 2.95, 3.0), -.2, 'frame_k', r, 1, .82, 'shop', 0, .05); box(1.35, 0, 2.95, .35, -.4, -.12, 'stone')
    casement(rect(.25, .02, 1.35, 3.0), -.32, 'frame_k', r, 1, .78, 'shop', 0, .09); box(1.12, .95, 1.16, 1.35, -.28, -.2, 'metal', .01); box(.25, -.3, 1.35, .04, -.4, .1, 'stone', .02); plinth(W, .35, [(.12, 3.08)]); cornice(W, H, .2)
@tile(3.2, 3.9)
def cg_door(W, H, r):
    o = arch(1.0, -.5, 2.2, 3.0, .35); wall(W, H, [o]); rustic(W, H, .55, 3.55, [(.75, 2.45, -1, 3.3)]); plate(grow(o, .18), -.02, .08, 'stone', [o], .02); plate(o, -.3, -.22, 'wood'); casement(arch(1.06, 2.3, 2.14, 2.94, .3), -.2, 'wood', r, 2, 0, 'none', 0, .04); box(1.0, 2.2, 2.2, 2.3, -.24, -.12, 'wood')
    for s in (0, 1):
        x0 = 1.05 + s * .57
        for y0, y1 in ((.1, .7), (.82, 2.12)): plate(rect(x0 + .06, y0, x0 + .47, y1), -.22, -.18, 'wood', [rect(x0 + .12, y0 + .07, x0 + .41, y1 - .07)]); box(x0 + .16, y0 + .11, x0 + .37, y1 - .11, -.22, -.185, 'wood', .02)
    box(.9, -.3, 2.3, .06, -.3, .22, 'stone', .02); plinth(W, .55, [(.8, 2.4)]); cornice(W, H, .2)
# ---- houses (3.2 x 3.0)
@tile(3.2, 3.0)
def hs_window(W, H, r): o = rect(.9, .95, 2.3, 2.35); wall(W, H, [o]); casement(o, -.12, 'frame_w', r, 2, 0); box(.85, .87, 2.35, .95, -.02, .09, 'tin')
@tile(3.2, 3.0)
def hs_window2(W, H, r):
    o = rect(1.05, .85, 2.15, 2.4); wall(W, H, [o]); plate(grow(o, .13), -.02, .035, 'trim', [o]); casement(o, -.12, 'frame_b', r, 2, .7); sill(.88, 2.32, .85, .09)
    box(1.1, .86, 2.1, .98, .06, .24, 'pot', .02)
    for i in range(26): x, y = r.uniform(1.12, 2.08), r.uniform(.98, 1.16); box(x - .03, y - .03, x + .03, y + .03, r.uniform(.05, .1), r.uniform(.14, .26), 'flower' if r.random() < .4 else 'leaf', .02)
@tile(3.2, 3.0)
def hs_door(W, H, r):
    o = rect(1.1, -.5, 2.1, 2.15); wall(W, H, [o]); plate(grow(o, .1), -.02, .03, 'trim', [o]); box(1.1, -.5, 2.1, 2.15, -.2, -.14, 'wood_l'); casement(rect(1.3, 1.2, 1.9, 1.95), -.11, 'wood_l', r, 1, 0, 'blind', 0, .04); box(1.25, .15, 1.95, 1.05, -.15, -.12, 'wood_l', .02); box(1.98, .98, 2.03, 1.12, -.14, -.07, 'metal'); box(.95, -.3, 2.25, .08, -.2, .3, 'stone', .02); box(.9, 2.35, 2.3, 2.43, 0, .45, 'tin', .02)
# ---- apartment blocks (3.4 x 2.8)
def joints(W, H): box(-.02, -.5, .015, H + .5, -.01, .004, 'joint', 0); box(W - .015, -.5, W + .02, H + .5, -.01, .004, 'joint', 0); box(-.5, -.02, W + .5, .015, -.01, .004, 'joint', 0); box(-.5, H - .015, W + .5, H + .02, -.01, .004, 'joint', 0)
@tile(3.4, 2.8)
def bl_window(W, H, r): o = rect(.75, .85, 2.65, 2.25); wall(W, H, [o], 'panel'); joints(W, H); casement(o, -.12, 'frame_w', r, 3, 0, 'curtain'); box(.7, .78, 2.7, .85, -.02, .08, 'tin')
@tile(3.4, 2.8)
def bl_window_ac(W, H, r):
    o = rect(1.2, .85, 2.7, 2.25); wall(W, H, [o], 'panel'); joints(W, H); casement(o, -.12, 'frame_w', r, 2, 0, 'blind'); box(1.15, .78, 2.75, .85, -.02, .08, 'tin'); box(.2, .9, .98, 1.45, .06, .38, 'ac', .03); ring = [(.55 + .21 * math.cos(t * .2618), 1.17 + .21 * math.sin(t * .2618)) for t in range(24)]; plate(ring, .36, .4, 'dark', (), .004); plate(ring, .38, .41, 'ac', [grow(ring, -.03)], .003)
    for i in range(4): box(.35, 1.02 + i * .1, .75, 1.03 + i * .1, .4, .41, 'ac', 0)
@tile(3.4, 2.8)
def bl_loggia(W, H, r):
    o = rect(.12, .1, 3.28, 2.62); wall(W, H, [o], 'panel'); joints(W, H); box(.12, .1, 3.28, 1.05, -.12, .12, 'balc', .015); box(.08, 1.05, 3.32, 1.12, -.12, .16, 'tin'); casement(rect(.12, 1.12, 3.28, 2.62), .02, 'frame_w', r, 4, 0, 'curtain', 0, .05)
@tile(3.4, 2.8)
def bl_balcony(W, H, r):
    o = rect(.12, .1, 3.28, 2.62); wall(W, H, [o], 'panel'); joints(W, H); box(0, 0, W, H, -.5, -.46, 'panel', 0); casement(rect(.5, .3, 1.35, 2.35), -.4, 'frame_w', r, 1, 0); casement(rect(1.5, 1.0, 2.8, 2.35), -.4, 'frame_w', r, 2, 0); box(.12, .1, 3.28, .22, -.4, .14, 'balc')
    for i in range(12): x = .16 + i * .262; box(x, .3, x + .22, 1.02, .08, .11, 'balc', .008)
    box(.1, 1.04, 3.3, 1.1, .05, .15, 'iron')
@tile(3.4, 2.8)
def bl_entry(W, H, r):
    o = rect(.9, -.5, 2.5, 2.3); wall(W, H, [o], 'panel'); joints(W, H); casement(o, -.25, 'frame_a', r, 2, .9, 'none', 0, .07); box(.5, 2.4, 2.9, 2.55, -.02, .48, 'balc', .02); box(.7, -.3, 2.7, .08, -.3, .4, 'stone', .02); box(2.66, 1.1, 2.86, 1.5, 0, .05, 'metal', .01); plinth(W, .5, [(.8, 2.6)])
# ---- public buildings (3.4 x 3.6), modern (3.2 x 3.4), industrial (4 x 4)
@tile(3.4, 3.6)
def pb_window(W, H, r):
    o = rect(.6, .9, 2.8, 3.0); wall(W, H, [o]); plate(grow(o, .1), -.02, .06, 'trim', [o]); casement(o, -.16, 'frame_w', r, 3, .7, 'blind', 0); sill(.45, 2.95, .9, .12)
    for x in (.1, 3.3): box(x - .16, -.5, x + .16, H + .5, -.02, .09, 'trim', .015)
@tile(3.4, 3.6)
def pb_door(W, H, r):
    o = rect(.55, -.5, 2.85, 3.1); wall(W, H, [o]); plate(grow(o, .18), -.02, .09, 'stone', [o], .02); casement(o, -.28, 'frame_b', r, 2, .82, 'none', 1, .1); box(.3, 3.28, 3.1, 3.42, -.02, .3, 'stone', .025); box(.2, -.4, 3.2, .1, -.3, .3, 'stone', .02); plinth(W, .55, [(.3, 3.1)])
@tile(3.2, 3.4)
def md_glass(W, H, r):
    o = rect(.03, .03, 3.17, 3.37); wall(W, H, [o], 'clad'); casement(o, -.05, 'frame_a', r, 2, .28, 'blind', 0, .035)
@tile(3.2, 3.4)
def md_strip(W, H, r): o = rect(-.4, 1.0, W + .4, 2.6); wall(W, H, [o], 'clad'); casement(rect(-.0, 1.0, W, 2.6), -.1, 'frame_k', r, 2, 0, 'blind', 0, .04); [box(-.5, y - .012, W + .5, y + .012, -.02, .003, 'joint', 0) for y in (.02, .5, 3.0)]
@tile(4.0, 4.0)
def in_shop(W, H, r): o = rect(.1, .1, 3.9, 3.0); wall(W, H, [o], 'clad'); casement(o, -.12, 'frame_a', r, 3, .8, 'shop', 0, .05); [box(-.5, y - .012, W + .5, y + .012, -.02, .003, 'joint', 0) for y in (3.3, 3.65)]
@tile(4.0, 4.0)
def in_clad(W, H, r):
    o = rect(.5, 2.7, 3.5, 3.4); wall(W, H, [o], 'clad'); casement(o, -.08, 'frame_a', r, 4, 0, 'none', 0, .04)
    for i in range(21): x = i * .2 - .1; box(x, -.5, x + .09, 2.55, -.01, .035, 'clad', .015); box(x, 3.55, x + .09, H + .5, -.01, .035, 'clad', .015)
# ---- church window (5.5 x 13): stone tracery
@tile(5.5, 13.0)
def ch_lancet(W, H, r):
    o = arch(1.75, 2.2, 3.75, 11.6, 2.2, pointed=True); wall(W, H, [o], 'stone'); plate(grow(o, .28), -.02, .1, 'stone', [o], .06); plate(grow(o, .14), -.2, .02, 'stone', [o], .05); plate(o, -.36, -.35, 'dark', (), 0)
    for x in (2.42, 3.08): box(x - .055, 2.2, x + .055, 9.6, -.34, -.16, 'stone', .03)
    for x in (2.085, 2.75, 3.415): a = arch(x - .31, 9.0, x + .31, 9.9, .55, pointed=True); plate(grow(a, .06), -.34, -.18, 'stone', [a], .03)
    ring = [(2.75 + .5 * math.cos(t * .2618), 10.45 + .5 * math.sin(t * .2618)) for t in range(24)]; plate(ring, -.34, -.17, 'stone', [[(2.75 + (.3 + .1 * abs(math.cos(2 * t * .1309))) * math.cos(t * .1309), 10.45 + (.3 + .1 * abs(math.cos(2 * t * .1309))) * math.sin(t * .1309)) for t in range(48)]], .03)
    for i in range(1, 12): box(1.75, 2.2 + i * .62, 3.75, 2.23 + i * .62, -.33, -.3, 'iron', 0)
    glass(o, -.3)
    for i in range(20): y = i * .65; [box(x0 + .01, y + .01, x0 + 1.09, y + .64, -.012, .008, 'stone', .008) for x0 in [(-1.1 + (i % 2) * .55) + k * 1.1 for k in range(7)] if not (x0 + 1.1 > 1.3 and x0 < 4.2 and 1.9 < y < 12)]

# ---- added with the street check of 24 Dec 2026: garage door, glass skin, new flats
@tile(2.9, 2.7)
def gr_door(W, H, r):
    o = rect(.22, -.5, 2.68, 2.2); wall(W, H, [o]); plate(rect(.14, -.5, 2.76, 2.28), -.03, .025, 'tin', [o], .006); box(.22, -.5, 2.68, 2.2, -.14, -.1, 'gate_m', 0)
    for i in range(16): x = .24 + i * .153; box(x, .06, x + .13, 2.14, -.12, -.075, 'gate_m', .012)
    box(1.44, .06, 1.46, 2.14, -.1, -.05, 'dark', 0); box(1.3, 1.0, 1.4, 1.12, -.09, -.03, 'metal', .008); box(-.5, 2.5, W + .5, 2.56, -.02, .05, 'stone', .008)
@tile(3.0, 3.4)
def md_curtain(W, H, r):
    o = rect(-.5, -.5, W + .5, H + .5); box(-.5, -.5, W + .5, H + .5, -.5, -.45, 'room', 0); box(-.5, 2.62, W + .5, H + .5, -.08, -.045, 'skin', 0); box(-.5, -.5, W + .5, .28, -.08, -.045, 'skin', 0)
    for x in (0, 1.5, 3.0): box(x - .025, -.5, x + .025, H + .5, -.05, .05, 'frame_k', .006)
    for y in (.28, 2.62): box(-.5, y - .02, W + .5, y + .02, -.05, .03, 'frame_k', .005)
    for i in range(int(r.uniform(6, 12))): box(-.5, 2.6 - .05 * (i + 1), 1.48, 2.6 - .05 * i - .006, -.16, -.14, 'blind', .003)
    glass(o, -.02)
@tile(3.3, 2.9)
def nb_window(W, H, r):
    o = rect(.72, .32, 2.58, 2.42); wall(W, H, [o]); plate(grow(o, .05), -.02, .03, 'frame_k', [o], .008); casement(o, -.14, 'frame_k', r, 2, 0, 'curtain', 0, .045); box(.72, .26, 2.58, .32, -.02, .07, 'frame_k', .008); box(.74, 1.28, 2.56, 1.31, .02, .045, 'metal', .004); glass(rect(.74, .42, 2.56, 1.28), .035)
@tile(3.3, 2.9)
def nb_balcony(W, H, r):
    o = rect(.1, .08, 3.2, 2.62); wall(W, H, [o]); plate(rect(-.2, -.2, W + .2, H + .2), -.52, -.42, 'wall', [rect(.35, .1, 2.95, 2.4)], 0); casement(rect(.35, .1, 2.95, 2.4), -.45, 'frame_k', r, 3, 0, 'curtain', 0, .05); box(.0, -.02, W, .1, -.45, .1, 'trim', .01)

ORDER = list(T)
def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; s.render.engine = 'CYCLES'; s.cycles.samples = 24; s.cycles.use_denoising = False; s.cycles.max_bounces = 0
    pr = bpy.context.preferences.addons['cycles'].preferences
    try:
        pr.compute_device_type = 'CUDA'; pr.get_devices(); [setattr(d, 'use', True) for d in pr.devices]; s.cycles.device = 'GPU'
    except Exception as e: print('cpu', e)
    s.render.resolution_x = s.render.resolution_y = RES; s.render.image_settings.file_format = 'PNG'; s.render.image_settings.color_mode = 'RGB'
    s.world = bpy.data.worlds.new('w'); cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; co = bpy.data.objects.new('c', cam); s.collection.objects.link(co); s.camera = co; co.location = (0, 0, 10); return s, co, cam
def main():
    only = [a for a in args if a in T] or ORDER
    if 'pack' not in args:
        for name in only:
            MATS.clear(); OBJ.clear(); s, co, cam = setup(); f, W, H = T[name]; f(W, H, random.Random(name))
            # square render of a non-square bay: scale the view with the pixel aspect ratio
            s.render.resolution_x = s.render.resolution_y = RES; co.location = (W / 2, H / 2, 10); s.render.pixel_aspect_x, s.render.pixel_aspect_y = (max(1, W / H), max(1, H / W)); cam.sensor_fit = 'HORIZONTAL' if W >= H else 'VERTICAL'; cam.ortho_scale = max(W, H)
            for mode in ('alb', 'nor', 'msk'):
                for o in OBJ: o.hide_render = o['m'] == 'glass' and mode != 'msk'; o.data.materials.clear(); o.data.materials.append(material(o['m'], mode))
                s.view_settings.view_transform = 'Standard' if mode == 'alb' else 'Raw'; s.cycles.samples = 24 if mode != 'msk' else 8; s.render.filepath = f'{OUT}/{name}_{mode}.png'; bpy.ops.render.render(write_still=True)
            print('tile', name, flush=True)
    from PIL import Image, ImageDraw
    print('ORDER', ORDER)
    if all(os.path.exists(f'{OUT}/{n}_msk.png') for n in ORDER):
        for mode, q in (('alb', 84), ('nor', 86), ('msk', 86)):
            st = Image.new('RGB', (RES, RES * len(ORDER)))
            for i, n in enumerate(ORDER): st.paste(Image.open(f'{OUT}/{n}_{mode}.png').convert('RGB'), (0, i * RES))
            st.save(f'/w/public/tex/fac_{mode}.webp', quality=q, method=6)
    sh = Image.new('RGB', (8 * 256, ((len(ORDER) + 3) // 4) * 256)); 
    for i, n in enumerate(ORDER):
        for k, mode in enumerate(('alb', 'nor')):
            if os.path.exists(f'{OUT}/{n}_{mode}.png'): sh.paste(Image.open(f'{OUT}/{n}_{mode}.png').convert('RGB').resize((256, 256)), ((i % 4) * 512 + k * 256, i // 4 * 256))
    sh.save('/w/build/facades_sheet.jpg', quality=85)
main()
