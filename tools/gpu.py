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
def mem():
    """now / peak memory in MB of the page and GPU processes"""
    o = []
    for d in os.listdir('/proc'):
        try: c = open(f'/proc/{d}/cmdline').read().replace(chr(0), ' '); s = open(f'/proc/{d}/status').read()
        except Exception: continue
        k = 'page' if '--type=renderer' in c or 'WebProcess' in c else 'gpu' if '--type=gpu-process' in c or 'GPUProcess' in c else None
        if k: g = lambda n: int(s.split(n + ':')[1].split()[0]) // 1024; o.append((k, g('VmRSS'), 'peak', g('VmHWM')))
    return sorted(o, key=lambda x: -x[1])[:4]
with sync_playwright() as p:
    WK = os.environ.get('BROWSER') == 'webkit'
    b = p.webkit.launch() if WK else p.chromium.launch(channel='chromium', args=(SWF if os.environ.get('SW') else GPU + ([] if os.environ.get('CAP') else UNCAP)) + ['--autoplay-policy=no-user-gesture-required'])
    pg = b.new_page(viewport={'width': W, 'height': H}, has_touch=bool(os.environ.get('TOUCH')), is_mobile=bool(os.environ.get('TOUCH')))
    pg.on('console', lambda m: m.type in ('error', 'warning') and 'deprecated' not in m.text and 'GPU stall' not in m.text and 'program not valid' not in m.text and print('console', m.type, m.text[:1500], flush=True))
    pg.on('pageerror', lambda e: print('pageerror', e, flush=True))
    pg.on('response', lambda r: r.status >= 400 and print('http', r.status, r.url, flush=True))
    if os.environ.get('MEM'): pg.add_init_script('''(() => { const P = WebGL2RenderingContext.prototype, C = window.__gl = { tex: 0, buf: 0, rb: 0, prog: 0, big: [] }, add = (k, b, d) => { C[k] += b; if (b > 3e6) C.big.push(k + ' ' + d + ' ' + Math.round(b / 1e6)); }, B = (f) => ({ 34842: 8, 34836: 16, 33189: 2, 33190: 4, 36012: 4, 35056: 4, 33321: 1, 6408: 4 }[f] || 4), w = (n, f) => { const o = P[n]; P[n] = function (...a) { f(...a); return o.apply(this, a); }; };
      w('texStorage2D', (t, l, f, x, y) => add('tex', x * y * B(f) * (l > 1 ? 1.33 : 1) * (t === 34067 ? 6 : 1), `${x}x${y} f${f} l${l}`)); w('texStorage3D', (t, l, f, x, y, z) => add('tex', x * y * z * B(f) * (l > 1 ? 1.33 : 1), `${x}x${y}x${z}`)); w('texImage2D', (t, l, f, x, y) => typeof y === 'number' && add('tex', x * y * B(f), `i${x}x${y} f${f}`));
      w('bufferData', (t, d) => add('buf', typeof d === 'number' ? d : d.byteLength, 'buffer')); w('renderbufferStorage', (t, f, x, y) => add('rb', x * y * 4, `${x}x${y}`)); w('renderbufferStorageMultisample', (t, s, f, x, y) => add('rb', x * y * 4 * s, `ms${x}x${y}`)); w('linkProgram', () => C.prog++); })()''')
    t0 = time.time()
    pg.goto(os.environ.get('SITE', 'http://127.0.0.1:8123/index.html') + '?' + ('' if os.environ.get('NOAUTO') else 'auto') + '&' + os.environ.get('QUERY', ''), wait_until='load')
    if os.environ.get('MEM'):
        last = None      # memory after each loading step
        for _ in range(400):
            t = pg.evaluate("window.__ride ? 'started' : document.getElementById('load-text')?.textContent"); m = mem(); m = (m[0][1], m[0][3]) if m else 0
            if t != last or t == 'started': print('  ', round(time.time() - t0, 1), 's', t, m, pg.evaluate("['tex','buf','rb'].map((k) => k + ' ' + Math.round(__gl[k] / 1e6)).join(', ') + ', programs ' + __gl.prog"), flush=True)
            if t == 'started': break
            last = t; pg.wait_for_timeout(60)
    pg.wait_for_function("window.__ride || /could not start/.test(document.getElementById('load-text').textContent)", timeout=240000)
    if not pg.evaluate('!!window.__ride'): print('GAME DID NOT START'); b.close(); sys.exit(1)
    print('loaded', round(time.time() - t0, 1), 's', pg.evaluate("(() => { const g = window.__ride.renderer.getContext(), e = g.getExtension('WEBGL_debug_renderer_info'); return e ? g.getParameter(e.UNMASKED_RENDERER_WEBGL) : '?'; })()"), flush=True)
    if os.environ.get('MEM'):
        print('memory', mem(), flush=True)
    if os.environ.get('MEM') and not WK:
        cd = pg.context.new_cdp_session(pg); [cd.send('HeapProfiler.collectGarbage') for _ in range(3)]; print('after collecting', mem(), {k: v // 1000000 for k, v in cd.send('Runtime.getHeapUsage').items() if isinstance(v, (int, float))}, flush=True)
    if os.environ.get('MEM'): print('big', pg.evaluate('__gl.big.join("; ")'))
    for job in sys.argv[3:]:
        kind, name, arg = job.split(':', 2)
        try:
            if kind in ('shot', 'ride'):
                x, z, h, c = arg.split(',')
                pg.evaluate(f'(async () => {{ await window.__ride.place({x}, {z}, {h}); window.__ride.setCam({c if kind == "shot" else 0}); }})()')
                pg.wait_for_timeout(1500)
                print(name, pg.evaluate(RIDE, float(c)) if kind == 'ride' else pg.evaluate(RIDE, 0.0001) if False else 'ok', flush=True)
            else:
                print(name, pg.evaluate(arg), flush=True)
                pg.wait_for_timeout(300)
            pg.screenshot(path=f'{OUT}/{name}.jpg', type='jpeg', quality=88, timeout=60000)
        except Exception as e:
            print(name, 'FAILED', str(e)[:600], flush=True)
    b.close()
