# Screenshots of the built game (dist/) from a few places, in headless Chromium with software WebGL.
# Usage (Playwright container): python3 tools/shot.py <dist_dir> <out_dir> [name:x,z,heading,cam ...]
import functools, http.server, sys, threading, time
from playwright.sync_api import sync_playwright

DIST, OUT = sys.argv[1], sys.argv[2]
SPOTS = sys.argv[3:] or ['unirii:-18,52,0,0', 'unirii-fp:-18,52,0,1', 'museum:-160,-260,1.2,0', 'riverside:-500,-560,1.6,0',
                         'park:-850,-80,1.57,0', 'avram-iancu:560,-60,-1.57,0']


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8123), functools.partial(Quiet, directory=DIST))
threading.Thread(target=srv.serve_forever, daemon=True).start()

with sync_playwright() as p:
    b = p.chromium.launch(args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
    pg = b.new_page(viewport={'width': 1280, 'height': 720})
    pg.on('console', lambda m: m.type in ('error', 'warning') and print('console', m.type, m.text[:300], flush=True))
    pg.on('pageerror', lambda e: print('pageerror', e, flush=True))
    t0 = time.time()
    pg.goto('http://127.0.0.1:8123/index.html?auto&still', wait_until='load')
    pg.wait_for_function('window.__ride', timeout=600000)
    print('loaded in', round(time.time() - t0, 1), 's', flush=True)
    for spot in SPOTS:
        name, v = spot.split(':')
        x, z, h, cam = v.split(',')
        pg.evaluate(f'(() => {{ window.__ride.place({x}, {z}, {h}); window.__ride.setCam({cam}); }})()')
        time.sleep(3)
        t1 = time.time()
        print('render', pg.evaluate('JSON.stringify(window.__ride.renderOnce())'), flush=True)
        pg.screenshot(path=f'{OUT}/{name}.png')
        print('shot', name, round(time.time() - t1, 1), 's', pg.evaluate('JSON.stringify([window.__ride.bike.pos.x|0, window.__ride.bike.pos.y|0, window.__ride.bike.pos.z|0])'), flush=True)
    b.close()
