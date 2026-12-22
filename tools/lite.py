# Half-size textures for phones (public/tex/lo) and the packed surface map (public/data/surf.bin, 2 bits per 0.8 m cell). Run after build.py, textures.py, facades or pack_facades.py.
import gzip, pathlib, struct
import numpy as np
from PIL import Image
R = pathlib.Path(__file__).resolve().parent.parent / 'public'; L = R / 'tex' / 'lo'; L.mkdir(exist_ok=True); [f.unlink() for f in L.glob('*.webp')]
def strip(n, s):
    im = Image.open(R / f'tex/{n}.webp').convert('RGB'); w = im.width; k = im.height // w; o = Image.new('RGB', (s, s * k))
    for i in range(k): o.paste(im.crop((0, i * w, w, i * w + w)).resize((s, s), Image.LANCZOS), (0, i * s))
    o.save(L / f'{n}.webp', quality=86, method=6)
for n in ('surf_alb', 'surf_nor'): strip(n, 512)
for n in ('fac_alb', 'fac_nor', 'fac_msk'): strip(n, 256)
for f in (R / 'tex').glob('photo_*.webp'): Image.open(f).convert('RGB').resize((1024, 1024), Image.LANCZOS).save(L / f.name, quality=80, method=6)
a = np.asarray(Image.open(R / 'data/surf.webp').convert('RGB'))[..., 0]; k = np.where(a > 130, 2, np.where(a > 30, 1, 0)).astype(np.uint8); h, w = k.shape; f = np.zeros((h * w + 3) // 4 * 4, np.uint8); f[:h * w] = k.ravel(); f = f.reshape(-1, 4)
(R / 'data/surf.bin').write_bytes(gzip.compress(struct.pack('<II', w, h) + (f[:, 0] | f[:, 1] << 2 | f[:, 2] << 4 | f[:, 3] << 6).tobytes(), 9, mtime=0))
print('phone textures', sum(f.stat().st_size for f in L.glob('*')) // 1024, 'KB, surf.bin', (R / 'data/surf.bin').stat().st_size // 1024, 'KB')
