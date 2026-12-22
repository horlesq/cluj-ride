# Street panoramas from Panoramax (ZX Streetview, CC BY-SA 4.0): download, camera model, overlays.
import json, math, pathlib, urllib.request, gzip, sys
import numpy as np
from PIL import Image, ImageDraw
ROOT = pathlib.Path(__file__).resolve().parent.parent; RAW = ROOT / 'raw' / 'pano'
UA = {'User-Agent': 'cluj-ride/0.3 (map research)'}
def frac(s): a, b = s.split('/'); return float(a) / float(b)
def index():
    P = json.loads((RAW / 'index.json').read_text())
    for p in P:
        if p.get('azf'): p['az'] = frac(p['azf'])
        if p.get('lat'):
            from area import ORIGIN
            la, lo = (sum(frac(v) / 60 ** i for i, v in enumerate(p[k].split())) for k in ('lat', 'lon')); KX = 6378137 * math.cos(math.radians(ORIGIN[0])) * math.pi / 180; KZ = 6378137 * math.pi / 180; p['x'], p['z'] = (lo - ORIGIN[1]) * KX, -(la - ORIGIN[0]) * KZ
        p['alt'] = frac(p['alt']) if isinstance(p.get('alt'), str) else None
    return P
def image(p, kind='sd'):
    f = RAW / kind / (p['id'] + '.jpg')
    if not f.exists(): f.parent.mkdir(exist_ok=True); f.write_bytes(urllib.request.urlopen(urllib.request.Request(p[kind], headers=UA), timeout=120).read())
    return Image.open(f).convert('RGB')
def city():
    """All buildings and the terrain grid, as the map build (tools/tiles.py) left them."""
    from area import TILE, I0, I1, J0, J1
    return {'buildings': json.loads((ROOT / 'raw/buildings.json').read_text()), 'terrain': dict(x0=I0 * TILE, z0=J0 * TILE, step=5., nx=(I1 - I0) * TILE // 5 + 1, nz=(J1 - J0) * TILE // 5 + 1, min=0.)}
def to_uv(p, X, Y, Z, W, H):
    """world point (relative to the camera's height) -> pixel. az is the compass heading of the image centre."""
    dx, dz = X - p['x'], Z - p['z']; b = np.degrees(np.arctan2(dx, -dz)); u = ((b - p['az'] + 540) % 360) / 360 * W; v = (90 - np.degrees(np.arctan2(Y, np.hypot(dx, dz)))) / 180 * H; return u, v
def overlay(p, C, cam=2.1, kind='sd'):
    im = image(p, kind); W, H = im.size; d = ImageDraw.Draw(im)
    for b in C['buildings']:
        o = np.array(b['o']).reshape(-1, 2)
        if np.hypot(*(o - [p['x'], p['z']]).T).min() > 70: continue
        for a, e in zip(o, np.roll(o, -1, 0)):
            L = math.dist(a, e); nx, nz = (e[1] - a[1]) / L, -(e[0] - a[0]) / L
            if (p['x'] - a[0]) * nx + (p['z'] - a[1]) * nz < .5: continue
            t = np.linspace(0, 1, 24)[:, None]; q = a + (e - a) * t
            for y, c in ((-cam, 'yellow'), (b['wh'] - cam, 'red')):
                u, v = to_uv(p, q[:, 0], y, q[:, 1], W, H)
                for i in range(23):
                    if abs(u[i + 1] - u[i]) < W / 3: d.line([u[i], v[i], u[i + 1], v[i + 1]], fill=c, width=2)
            u, v = to_uv(p, np.array([a[0]] * 2), np.array([-cam, b['wh'] - cam]), np.array([a[1]] * 2), W, H); d.line([u[0], v[0], u[1], v[1]], fill='cyan', width=1)
    return im
def look(p, bearing, elev=5, fov=70, size=(900, 700), kind='sd'):
    """Normal photo cut out of a panorama, looking at a compass bearing."""
    import cv2
    im = np.asarray(image(p, kind)); H, W = im.shape[:2]; w, h = size; f = w / 2 / math.tan(math.radians(fov / 2)); x, y = np.meshgrid(np.arange(w) + .5 - w / 2, h / 2 - np.arange(h) - .5); e = math.radians(elev); Y, Z = y * math.cos(e) + f * math.sin(e), f * math.cos(e) - y * math.sin(e); b = np.degrees(np.arctan2(x, Z)) + bearing; el = np.degrees(np.arctan2(Y, np.hypot(x, Z))); u = ((b - p['az'] + 540) % 360) / 360 * W; v = (90 - el) / 180 * H
    return Image.fromarray(cv2.remap(np.concatenate([im, im[:, :8]], 1), u.astype(np.float32), v.astype(np.float32), cv2.INTER_CUBIC))
def bearing(p, x, z): return math.degrees(math.atan2(x - p['x'], -(z - p['z'])))
def closest(P, x, z, d=(0, 1e9)): return min((p for p in P if d[0] < math.dist((p['x'], p['z']), (x, z)) < d[1]), key=lambda p: math.dist((p['x'], p['z']), (x, z)))
