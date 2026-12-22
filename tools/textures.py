# Packs the CC0 surface textures into two strips: public/tex/surf_alb.webp (colour) and surf_nor.webp (normal x, normal y, roughness).
# Layer order = LAYERS in src/surface.js. Colours are pulled towards a target brightness and saturation so the city reads as one place.
from PIL import Image
import numpy as np, pathlib
R = pathlib.Path(__file__).resolve().parent.parent; T = R / 'raw' / 'ph' / 'tex'; N = 1024
#        texture, mean sRGB target, saturation, contrast
L = [('asphalt_04', (92, 92, 95), .5, 1.25), ('concrete_pavement', (136, 134, 132), .25, 1.15), ('cobblestone_square', (104, 104, 106), .22, 1.15), ('white_plaster_02', (172, 168, 160), .5, 1.1), ('asphalt_04', (74, 128, 108), .6, 1.0), ('concrete_pavement_02', (150, 145, 139), .45, 1.0),
     ('lawn', (92, 116, 54), .95, .95), ('brown_mud_leaves_01', (106, 102, 66), .75, .85), ('park_dirt', (160, 147, 122), .4, .9), ('clay_roof_tiles_03', (150, 82, 60), .85, 1.0), ('grey_roof_tiles_02', (112, 113, 116), .7, 1.0), ('clay_roof_tiles_02', (146, 80, 56), .75, .9), ('white_plaster_02', (205, 202, 196), .35, .8)]
a, n = Image.new('RGB', (N, N * len(L))), Image.new('RGB', (N, N * len(L)))
for i, (t, m, sat, con) in enumerate(L):
    c = np.asarray(Image.open(T / f'{t}_diff.jpg').convert('RGB').resize((N, N), Image.LANCZOS)).astype(float); g = c.mean(-1, keepdims=True); mean = c.reshape(-1, 3).mean(0); d = c - mean; dg = d.mean(-1, keepdims=True); d = dg + (d - dg) * sat; k = np.mean(m) / mean.mean()
    a.paste(Image.fromarray(np.clip(np.array(m) + d * k * con, 0, 255).astype(np.uint8)), (0, i * N)); o = np.asarray(Image.open(T / f'{t}_nor.jpg').convert('RGB').resize((N, N), Image.LANCZOS)).copy(); o[..., 2] = np.asarray(Image.open(T / f'{t}_rough.jpg').convert('L').resize((N, N), Image.LANCZOS)); n.paste(Image.fromarray(o), (0, i * N))
a.save(R / 'public/tex/surf_alb.webp', quality=80, method=6); n.save(R / 'public/tex/surf_nor.webp', quality=78, method=6)
import os; print({f: os.path.getsize(R / 'public/tex' / f) // 1024 for f in ('surf_alb.webp', 'surf_nor.webp')}, 'KB', len(L), 'layers')
# the leaf cards of ez-tree, smaller
E = R / 'node_modules/@dgreenheck/ez-tree/src/lib/assets'
for f in ('ash', 'oak', 'aspen', 'pine'): Image.open(E / f'leaves/{f}_color.png').convert('RGBA').resize((512, 512), Image.LANCZOS).save(R / f'public/tex/leaf_{f}.webp', quality=82, method=6)
for f in ('oak', 'birch', 'pine'): Image.open(E / f'bark/{f}_color_1k.jpg').convert('RGB').resize((512, 512), Image.LANCZOS).save(R / f'public/tex/bark_{f}.webp', quality=78)
