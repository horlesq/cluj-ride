# Chooses the straightened wall photos that are good enough to measure from -> raw/pano/walls125.json, colours.json and trim.json. The pictures go to tools/photo_walls.py; the game has none of them.
import json, pathlib
import numpy as np
from PIL import Image
R = pathlib.Path(__file__).resolve().parent.parent; D = R / 'raw' / 'pano'; M = json.loads((D / 'walls.json').read_text()); order = json.loads((D / 'order.json').read_text())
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
trim = {}
for k, m in sel:
    im = Image.open(D / 'walls' / f'{k}.jpg')
    if k in PATCH: a0, a1, s0 = PATCH[k]; w = im.width; im.paste(im.crop((int(s0 * w), 0, int((s0 + a1 - a0) * w), im.height)).transpose(Image.FLIP_LEFT_RIGHT), (int(a0 * w), 0))
    n = roof_rows(np.asarray(im.resize((im.width // 2, im.height // 2)))) * 2
    if n > 10: im = im.crop((0, n, im.width, im.height)); m['h'] = round(m['h'] * (1 - n / (n + im.height)), 2); m['eave'] = m['h']; trim[k] = m['h']
(D / 'trim.json').write_text(json.dumps(trim)); (D / 'walls125.json').write_text(json.dumps([dict(k=k, id=order[m['b']], r=m['r'], i=m['i'], L=m['L'], h=m['h']) for k, m in sel])); print('roof strips cut off', len(trim), 'walls', len(sel))
# colours of all measured walls, also those without a usable picture
(D / 'colours.json').write_text(json.dumps({str(order[m['b']]): m['col'] for m in M.values() if m.get('col') and m['cov'] > .8}))
