# Depth of the facade pictures as a file of its own, without loss: the blue channel of fac_msk.webp has compression noise at every edge, which made the frames of windows
# look ragged from close up (the wall shader follows the view ray through this depth). Run after facades.py: heights.py [folder with the *_msk.png]
import io, pathlib, re, sys
import numpy as np
from PIL import Image
from scipy.ndimage import median_filter
R = pathlib.Path(__file__).resolve().parent.parent; D = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else R / 'build/facades'
names = re.findall(r"'(\w+)'", re.search(r'const F = .*?\[(.*?)\]', (R / 'src/gen/buildings.js').read_text()).group(1))
im = np.concatenate([median_filter(np.array(Image.open(D / f'{n}_msk.png').convert('RGB').resize((256, 256), Image.BOX))[:, :, 2], size=3) for n in names])
Image.fromarray(im).convert('RGB').save(R / 'public/tex/fac_h.webp', lossless=True, method=6); print(len(names), im.shape, (R / 'public/tex/fac_h.webp').stat().st_size // 1024, 'KB')
