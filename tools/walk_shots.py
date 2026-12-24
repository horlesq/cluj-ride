# Game pictures for tools/walk.py, taken in one go on the GPU: walk_shots.py <dist> <views.json> <out folder> [area | v12,v13...]   (runs in the cluj-gpu image, see tools/walk_shots.sh)
import functools, http.server, json, os, sys, threading, time
from playwright.sync_api import sync_playwright
dist, src, out = sys.argv[1:4]; want = sys.argv[4] if len(sys.argv) > 4 else ''; V = json.load(open(src)); V = V if not want else [V[int(i.strip('v'))] for i in want.split(',')] if want[0] == 'v' else [v for v in V if v['a'] == want]; os.makedirs(out, exist_ok=True)
if not os.environ.get('AGAIN') and (not want or want[0] != 'v'): V = [v for v in V if not os.path.exists(f"{out}/{v['n']}.jpg")]
V.sort(key=lambda v: (v['a'], int(v['c'][0] // 560), int(v['c'][2] // 560) * (1 if int(v['c'][0] // 560) % 2 else -1), v['n']))
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8123), functools.partial(Q, directory=dist)); threading.Thread(target=srv.serve_forever, daemon=True).start()
GO = '''async ([x, y, z, fx, fy, fz, vf]) => { const R = window.__ride, w = (t) => new Promise((r) => setTimeout(r, t)); const p = R.bike.pos; if (Math.hypot(p.x - x, p.z - z) > 260 || !window.__near) { await R.place(x, z, 0); window.__near = 1; } R.fly(x, y, z, x + fx * 50, y + fy * 50, z + fz * 50, vf); const t0 = performance.now(); await w(120); while (R.tiles.busy && performance.now() - t0 < 9000) await w(40); R.traffic.cars.forEach((c) => { c.on = false; c.x = 1e6; }); await w(420); return performance.now() - t0; }'''
def session(p, V):
    b = p.chromium.launch(channel='chromium', args=['--use-gl=angle', '--use-angle=gl-egl', '--ignore-gpu-blocklist', '--enable-gpu', '--disable-gpu-sandbox', '--no-sandbox']); pg = b.new_page(viewport={'width': 900, 'height': 600}); pg.on('pageerror', lambda e: print('pageerror', e, flush=True)); pg.goto('http://127.0.0.1:8123/index.html?auto&fixed&q=' + os.environ.get('Q', 'high') + '&' + os.environ.get('QUERY', ''), wait_until='load'); pg.wait_for_function('window.__ride', timeout=240000); pg.evaluate("document.getElementById('hud').style.display='none'; __ride.bike.root.visible = false; __ride.game.beam.visible = false"); t0 = time.time()
    for k, v in enumerate(V):
        try: pg.evaluate(GO, [*v['c'], *v['f'], v['vf']]); pg.screenshot(path=f"{out}/{v['n']}.jpg", type='jpeg', quality=86, timeout=60000)
        except Exception as e:
            print('v', v['n'], str(e)[:150], flush=True)
            if 'closed' in str(e) or 'crash' in str(e): break
        if k % 100 == 99: print(k + 1, 'of', len(V), round((time.time() - t0) / (k + 1), 2), 's each', flush=True)
    b.close()
with sync_playwright() as p:
    for k in range(0, len(V), 400): session(p, V[k:k + 400])
print('done', len(V))
