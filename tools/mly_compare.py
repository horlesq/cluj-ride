# Street photo and game from the same camera: mly_compare.py out.jpg <photo id> ...    ("auto n" picks n sharp photos that see tall blocks, spread over the city)
import os, subprocess, sys
from mly_views import *
from PIL import Image
a = sys.argv[2:]; L = json.loads((D / 'plan.json').read_text())
if a[0] == 'auto':
    s = {}
    for p in L.values():
        for i, q in zip(p['v'], p['q']):
            if (D / 'img' / f'{i}.jpg').exists() and CAM[i]['cam']['projection_type'] in ('perspective', 'brown') and CAM[i]['cam']['ori'] == 1 and CAM[i]['res'] < .4: s[i] = s.get(i, 0) + q * min(40, p['L']) * B[p['b']]['wh'] / 10
    a, seen, n = [], [], int(a[1]) if len(a) > 1 else 6
    for i in sorted(s, key=lambda i: -s[i]):
        if all(np.hypot(*(CAM[i]['c'] - o)) > 700 for o in seen): a.append(i); seen.append(CAM[i]['c'])
        if len(a) == n: break
jobs, pics = [], []
for n, i in enumerate(a):
    c = CAM[i]; k = c['cam']; im = Image.open(D / 'img' / f'{i}.jpg').convert('RGB'); f = c['R'][2]; w, h = im.size; asp = 1.5; fr = k.get('focal', k.get('focal_x', .85)); x, z = c['c']; y = c['Y']; hf = 2 * math.atan(.5 * max(k['width'], k['height']) / k['width'] / fr); vf = math.degrees(2 * math.atan(math.tan(hf / 2) / asp)); ch = int(w / asp); im = im.crop((0, max(0, (h - ch) // 2), w, max(0, (h - ch) // 2) + min(ch, h))); pics.append(im)
    jobs.append(f"js:mc{n}:(async()=>{{const R=__ride;await R.place({x},{z},0);document.getElementById('hud').style.display='none';R.bike.root.visible=false;R.fly({x},{y},{z},{x + f[0] * 50},{y + f[1] * 50},{z + f[2] * 50},{vf});await new Promise(r=>setTimeout(r,1500))}})()")
r = subprocess.run([str(ROOT / 'tools/gpu.sh'), *jobs], capture_output=True, text=True, env=dict(os.environ, SIZE='1200x800', QUERY=os.environ.get('QUERY', 'fixed&q=high'))); print('\n'.join(l[:300] for l in r.stdout.split('\n') if 'rror' in l)); o = Image.new('RGB', (1210, 405 * len(a)))
for n, im in enumerate(pics): o.paste(im.resize((600, 400)), (0, n * 405)); o.paste(Image.open(ROOT.parent / '.tools/cluj-gpu' / f'mc{n}.jpg').resize((600, 400)), (610, n * 405))
o.save(sys.argv[1], quality=88); print(a)
