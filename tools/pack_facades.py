# Packs the chosen real facades into 2048 px pages: public/tex/photo_<n>.webp, raw/pano/photo.json {building id: [[ring, edge, page, x, y, w, h, metres high], ...]}
import json, pathlib
import numpy as np
from PIL import Image
R = pathlib.Path(__file__).resolve().parent.parent; D = R / 'raw' / 'pano'; M = json.loads((D / 'walls.json').read_text()); order = json.loads((D / 'order.json').read_text()); PPM, PG = 30, 2048
# looked at one by one: borderline pictures that are good enough, and ones that only look good to the straightness check
KEEP = '1207 1209 1208 1206 1210 2149 5552 2247 6172 35574 34831 35545 35583 35530 5356 5448 5313 1989 36581 6153 5452 35426 2428 35598 4082 2224 34892 34794 5317 2209 2233 2661 2011 2039 5678 5852 2540 35592 5258 2507 36580 6128 2012 36582 35563 5446 5421 5296 35432 2246 35579 5902 3361 2069 3351 17778 2311 6338 10175 35546 5450 36512 5278 2034 35610 2956 19357 2487 35558 18505 34586 34832 2088 34894 17682 5444 2551 1991 34833 1992 2655 4260 6104 17680 36579 35622 5841 2556 5323 6041 34148 35567 18488 35206 2075 34581 35504 1996 1988 1987 6277 2234 4266 34829 3211 3212 3210 34147 10365 3245 36301 36068 3346 10173 35621 35365 18504 3356 3357 3358 3359 3360 2422 2496 36511'.split()      # chosen by eye from tools/sheet.py
DROP = '35420 5349 5804 5635'.split(); PATCH = {'3245': (.875, 1.0, .74)}      # a traffic light in front: covered with the wall next to it
al = lambda m: sum(m['al']) / len(m['al']); sel = [(k, m) for k, m in M.items() if m.get('h') and k not in DROP and k in KEEP]
def roof_rows(a):
    """rows at the top that show tiles instead of wall"""
    r, g, b = (a[..., i].astype(float) for i in range(3)); tile = (r > 1.28 * b) & (r > 1.16 * g) & (r > 70); f = tile.mean(1); body = f[int(len(f) * .45):int(len(f) * .8)].mean(); n = 0; lim = int(len(f) * .42)
    if body > .35: return 0      # a red house
    while n < lim and f[n:n + 14].mean() > .42: n += 1
    return n
ims = []; trim = {}
for k, m in sel:
    im = Image.open(D / 'walls' / f'{k}.jpg')
    if k in PATCH: a0, a1, s0 = PATCH[k]; w = im.width; im.paste(im.crop((int(s0 * w), 0, int((s0 + a1 - a0) * w), im.height)).transpose(Image.FLIP_LEFT_RIGHT), (int(a0 * w), 0))
    n = roof_rows(np.asarray(im.resize((im.width // 2, im.height // 2)))) * 2
    if n > 10: im = im.crop((0, n, im.width, im.height)); m['h'] = round(m['h'] * (1 - n / (n + im.height)), 2); m['eave'] = m['h']; trim[k] = m['h']
    s = min(PPM / 40, (PG - 4) / im.width); im = im.resize((max(8, round(im.width * s)), max(8, round(im.height * s))), Image.LANCZOS); a = np.asarray(im).astype(float)
    # the photos were taken in evening light: even out brightness and take back part of the colour cast
    w = a.reshape(-1, 3); hi = np.percentile(w, 72, 0); sat = (hi.max() - hi.min()) / max(hi.max(), 1); g = (172 + 46 * max(0, 1 - sat * 3.2)) / max(hi.mean(), 40); cast = (hi / hi.mean()) ** -.38; a = a * np.clip(g, .72, 1.6) * cast; ims.append((k, m, np.clip(a, 0, 255).astype(np.uint8)))
ims.sort(key=lambda t: -t[2].shape[0]); pages, out = [], {}; x = y = rh = 0
def new(): pages.append(np.full((PG, PG, 3), 128, np.uint8))
new()
for k, m, a in ims:
    h, w = a.shape[:2]
    if x + w + 4 > PG: x, y, rh = 0, y + rh + 4, 0
    if y + h + 4 > PG: new(); x = y = rh = 0
    p = pages[-1]; p[y:y + h + 4, x:x + w + 4] = np.pad(a, ((2, 2), (2, 2), (0, 0)), 'edge')[:PG - y, :PG - x]; out.setdefault(str(order[m['b']]), []).append([m['r'], m['i'], len(pages) - 1, x + 2, y + 2, w, h, m['h']]); x += w + 4; rh = max(rh, h)
[f.unlink() for f in (R / 'public/tex').glob('photo*.webp')]; [Image.fromarray(p).save(R / f'public/tex/photo_{i}.webp', quality=82, method=6) for i, p in enumerate(pages)]; (D / 'photo.json').write_text(json.dumps(out)); (D / 'trim.json').write_text(json.dumps(trim)); print('roof strips cut off', len(trim)); print(len(sel), 'facades on', len(out), 'buildings,', round(sum(m['L'] for _, m in sel)), 'm,', len(pages), 'pages,', sum(f.stat().st_size for f in (R / 'public/tex').glob('photo_*.webp')) // 1024, 'KB')
# colours of all measured walls, also those without a usable picture
(D / 'colours.json').write_text(json.dumps({str(order[m['b']]): m['col'] for m in M.values() if m.get('col') and m['cov'] > .8}))
