# Half-size textures for phones (public/tex/lo). Run after textures.py, facades or pack_facades.py.
import pathlib
from PIL import Image
R = pathlib.Path(__file__).resolve().parent.parent / 'public'; L = R / 'tex' / 'lo'; L.mkdir(exist_ok=True); [f.unlink() for f in L.glob('*.webp')]
def strip(n, s):
    im = Image.open(R / f'tex/{n}.webp').convert('RGB'); w = im.width; k = im.height // w; o = Image.new('RGB', (s, s * k))
    for i in range(k): o.paste(im.crop((0, i * w, w, i * w + w)).resize((s, s), Image.LANCZOS), (0, i * s))
    o.save(L / f'{n}.webp', quality=86, method=6)
for n in ('surf_alb', 'surf_nor'): strip(n, 512)
for n in ('fac_alb', 'fac_nor', 'fac_msk'): strip(n, 256)
for f in (R / 'tex').glob('photo_*.webp'): Image.open(f).convert('RGB').resize((1024, 1024), Image.LANCZOS).save(L / f.name, quality=80, method=6)
print('phone textures', sum(f.stat().st_size for f in L.glob('*')) // 1024, 'KB')
