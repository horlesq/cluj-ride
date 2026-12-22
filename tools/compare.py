# Puts the game camera where a street photo was taken and makes side-by-side pictures: compare.py out.jpg "x,z,look x,look z[,elevation,fov]" ...
import subprocess, sys
from pano import *
P = {p['id']: p for p in index()}; Q = json.loads((RAW / 'poses.json').read_text()); C = city(); from build import Terrain; tm = C['terrain']; T = Terrain(np.frombuffer(gzip.open(ROOT / 'public/data/terrain.bin').read(), '<i2').reshape(tm['nz'], tm['nx']) / 100. + tm['min'], tm)
jobs, ph = [], []
for n, a in enumerate(sys.argv[2:]):
    v = [float(x) for x in a.split(',')]; x, z, lx, lz = v[:4]; el, fov = (v[4:] + [8, 75])[:2] if len(v) > 4 else (8, 75); i = min((i for i in Q if Q[i][5] > 5), key=lambda i: math.dist(Q[i][:2], (x, z))); q = Q[i]; p = dict(P[i], x=q[0], z=q[1], az=q[2]); b = bearing(p, lx, lz); kind = 'hd' if (RAW / 'hd' / f'{i}.jpg').exists() else 'sd'; ph.append(look(p, b, el, fov, (1200, 750), kind)); y = T.at(q[0], q[1]) + q[3]; r = math.radians(b); e = math.radians(el); vf = math.degrees(2 * math.atan(math.tan(math.radians(fov / 2)) * 750 / 1200))
    jobs.append(f"js:cmp{n}:(async()=>{{const R=__ride;R.place({q[0]},{q[1]},0);document.getElementById('hud').style.display='none';R.bike.root.visible=false;R.fly({q[0]},{y},{q[1]},{q[0] + math.sin(r) * math.cos(e) * 50},{y + math.sin(e) * 50},{q[1] - math.cos(r) * math.cos(e) * 50},{vf});await new Promise(r=>setTimeout(r,1300))}})()")
import os; r = subprocess.run([str(ROOT / 'tools/gpu.sh'), *jobs], capture_output=True, text=True, env=dict(os.environ, SIZE='1200x750', QUERY=os.environ.get('QUERY', 'fixed&q=high'))); print('\n'.join(l[:700] for l in r.stdout.split('\n') if 'None' not in l and l.strip())[:3000])
o = Image.new('RGB', (1610, 505 * len(ph)))
for n, im in enumerate(ph): o.paste(im.resize((800, 500), Image.LANCZOS), (0, n * 505)); o.paste(Image.open(ROOT.parent / '.tools/cluj-gpu' / f'cmp{n}.jpg').resize((800, 500), Image.LANCZOS), (810, n * 505))
o.save(sys.argv[1], quality=88)
