# Runs the built game in headless Chromium on the server's real GPU (GTX 1050) and does a list of jobs.
#   python3 gpu.py <dist> <out> job...
# Jobs:  shot:NAME:x,z,heading,cam      still picture after 1.5 s
#        ride:NAME:x,z,heading,seconds  rides forward, reports frame times, saves a picture at the end
#        js:NAME:EXPR                   evaluates EXPR (may be async), prints it, saves a picture
# Env: SIZE=1280x720, QUERY=extra url params, SW=1 for software rendering
import functools, http.server, os, sys, threading, time
from playwright.sync_api import sync_playwright
DIST, OUT = sys.argv[1], sys.argv[2]
W, H = map(int, os.environ.get('SIZE', '1280x720').split('x'))
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8123), functools.partial(Quiet, directory=DIST))
threading.Thread(target=srv.serve_forever, daemon=True).start()
GPU = ['--use-gl=angle', '--use-angle=' + os.environ.get('ANGLE', 'gl-egl'), '--ignore-gpu-blocklist', '--enable-gpu', '--disable-gpu-sandbox', '--no-sandbox']
UNCAP = ['--disable-frame-rate-limit', '--disable-gpu-vsync']
SWF = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']
RIDE = '''async (s) => { const R = window.__ride, t = [], long = []; R.auto = true; let p = performance.now(); const t0 = p;
  while (p - t0 < s * 1000) { await new Promise(r => requestAnimationFrame(r)); const n = performance.now(); t.push(n - p); p = n; }
  R.auto = false; t.splice(0, 5); const a = [...t].sort((x, y) => x - y), q = k => +a[Math.floor(a.length * k)].toFixed(1); const i = R.info ? R.info() : R.renderer.info.render;
  return JSON.stringify({ fps: +(1000 / (t.reduce((x, y) => x + y) / t.length)).toFixed(1), p50: q(.5), p95: q(.95), p99: q(.99), max: q(.9999), over20: +(100 * t.filter(x => x > 20).length / t.length).toFixed(1), slow: t.map((x, i) => [i, Math.round(x)]).filter(x => x[1] > 45).slice(0, 8), calls: i.calls, tris: i.triangles, kmh: +(R.bike.speed * 3.6).toFixed(1), pos: [R.bike.pos.x | 0, R.bike.pos.z | 0], extra: R.stats ? R.stats() : undefined }); }'''
with sync_playwright() as p:
    b = p.chromium.launch(channel='chromium', args=(SWF if os.environ.get('SW') else GPU + ([] if os.environ.get('CAP') else UNCAP)) + ['--autoplay-policy=no-user-gesture-required'])
    pg = b.new_page(viewport={'width': W, 'height': H}, has_touch=bool(os.environ.get('TOUCH')), is_mobile=bool(os.environ.get('TOUCH')))
    pg.on('console', lambda m: m.type in ('error', 'warning') and 'deprecated' not in m.text and 'GPU stall' not in m.text and 'program not valid' not in m.text and print('console', m.type, m.text[:1500], flush=True))
    pg.on('pageerror', lambda e: print('pageerror', e, flush=True))
    pg.on('response', lambda r: r.status >= 400 and print('http', r.status, r.url, flush=True))
    t0 = time.time()
    pg.goto(os.environ.get('SITE', 'http://127.0.0.1:8123/index.html') + '?' + ('' if os.environ.get('NOAUTO') else 'auto') + '&' + os.environ.get('QUERY', ''), wait_until='load')
    pg.wait_for_function("window.__ride || /could not start/.test(document.getElementById('load-text').textContent)", timeout=240000)
    if not pg.evaluate('!!window.__ride'): print('GAME DID NOT START'); b.close(); sys.exit(1)
    print('loaded', round(time.time() - t0, 1), 's', pg.evaluate("(() => { const g = window.__ride.renderer.getContext(), e = g.getExtension('WEBGL_debug_renderer_info'); return e ? g.getParameter(e.UNMASKED_RENDERER_WEBGL) : '?'; })()"), flush=True)
    for job in sys.argv[3:]:
        kind, name, arg = job.split(':', 2)
        try:
            if kind in ('shot', 'ride'):
                x, z, h, c = arg.split(',')
                pg.evaluate(f'(() => {{ window.__ride.place({x}, {z}, {h}); window.__ride.setCam({c if kind == "shot" else 0}); }})()')
                pg.wait_for_timeout(1500)
                print(name, pg.evaluate(RIDE, float(c)) if kind == 'ride' else pg.evaluate(RIDE, 0.0001) if False else 'ok', flush=True)
            else:
                print(name, pg.evaluate(arg), flush=True)
                pg.wait_for_timeout(300)
            pg.screenshot(path=f'{OUT}/{name}.jpg', type='jpeg', quality=88, timeout=60000)
        except Exception as e:
            print(name, 'FAILED', str(e)[:600], flush=True)
    b.close()
