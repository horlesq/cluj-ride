# Contact sheets of all extracted facades for choosing by eye: build/ws<n>.jpg
import json
from PIL import Image, ImageDraw
R = 'raw/pano/'; M = json.load(open(R + 'walls.json')); a = lambda m: sum(m['al']) / len(m['al']); L = [(k, m) for k, m in M.items() if m.get('h') and m['L'] > 2.4 and m['cov'] > .62 and a(m) > .24]; L.sort(key=lambda t: -a(t[1]) * t[1]['cov']); H = 150; pages = []
def new():
    global sh, d, x, y; sh = Image.new('RGB', (2000, 13 * (H + 3)), '#222'); d = ImageDraw.Draw(sh); x = y = 0; pages.append(sh)
new()
for k, m in L:
    im = Image.open(R + f'walls/{k}.jpg'); w = min(1990, int(im.width * H / im.height))
    if x + w > 2000: x = 0; y += H + 3
    if y + H > sh.height: new()
    sh.paste(im.resize((w, H)), (x, y)); d.rectangle([x, y, x + 38, y + 11], fill='black'); d.text((x + 2, y), k, fill='yellow'); x += w + 3
for i, p in enumerate(pages): p.save(f'build/ws{i}.jpg', quality=86)
print(len(L), 'of', len(M), 'pages', len(pages))
