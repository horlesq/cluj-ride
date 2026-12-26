# Plays the interface like a visitor, with real clicks, taps and keys:  PY=play.py tools/gpu.sh part...   (parts: the functions below; "phone" and "desk" make the pictures)
import functools, http.server, os, sys, threading, time
from playwright.sync_api import sync_playwright
DIST, OUT = sys.argv[1], sys.argv[2]
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
threading.Thread(target=http.server.ThreadingHTTPServer(('127.0.0.1', 8123), functools.partial(Quiet, directory=DIST)).serve_forever, daemon=True).start()
URL = 'http://127.0.0.1:8123/index.html'
# text and buttons on top of each other, cut off, outside the screen or too small for a finger
CHECK = r'''(() => { const vis = (e) => { for (let p = e; p && p !== document.body; p = p.parentElement) { const s = getComputedStyle(p); if (s.display === 'none' || s.visibility === 'hidden' || +s.opacity < .05) return false; } return true; }, top = ['#menu', '#bigmap', '#loading'].map((q) => document.querySelector(q)).find((e) => !e.hidden) || document.querySelector('#hud'), touch = document.body.classList.contains('touch'), out = [];
  const L = [...top.querySelectorAll('button, select, #street, #place, #job, #stats span, #board, #toast b, #toast span, #minimap, #speed, #stick, #travel, #map-note, #keys, #map-go, h1, .sub, #load-text')].concat(top.id === 'hud' ? [document.querySelector('#attrib')] : []).filter((e) => vis(e) && (e.matches('canvas, #stick') || e.textContent.trim())).map((e) => { const r = e.getBoundingClientRect(); return [e.id || e.textContent.trim().slice(0, 18), r.left, r.top, r.right, r.bottom, e]; }).filter((a) => a[3] > a[1] && a[4] > a[2]);
  for (const a of L) { if (top.id !== 'menu' && (a[1] < -1 || a[2] < -1 || a[3] > innerWidth + 1 || a[4] > innerHeight + 1)) out.push(a[0] + ' outside ' + a.slice(1, 5).map(Math.round)); if (touch && a[5].matches('button, select') && (a[3] - a[1] < 43 || a[4] - a[2] < 43)) out.push(a[0] + ' small ' + Math.round(a[3] - a[1]) + 'x' + Math.round(a[4] - a[2])); if (a[5].scrollWidth > a[5].clientWidth + 2 && getComputedStyle(a[5]).overflow === 'hidden') out.push(a[0] + ' cut'); for (const b of L) if (a[0] < b[0] && !a[5].contains(b[5]) && !b[5].contains(a[5])) { const w = Math.min(a[3], b[3]) - Math.max(a[1], b[1]), h = Math.min(a[4], b[4]) - Math.max(a[2], b[2]); if (w > 2 && h > 2) out.push(a[0] + ' over ' + b[0] + ' ' + Math.round(w) + 'x' + Math.round(h)); } } return out.join('; ') || 'layout ok'; })()'''
with sync_playwright() as p:
    b = p.chromium.launch(channel='chromium', args=['--use-gl=angle', '--use-angle=gl-egl', '--ignore-gpu-blocklist', '--enable-gpu', '--disable-gpu-sandbox', '--no-sandbox', '--autoplay-policy=no-user-gesture-required'])
    def page(w, h, touch=False, query='', block=False, notch=None, ctx=None, wait=True, **kw):
        c = ctx or b.new_context(viewport={'width': w, 'height': h}, has_touch=touch, is_mobile=touch, device_scale_factor=2 if touch else 1, **kw); g = c.new_page()
        g.on('pageerror', lambda e: print('  pageerror', e, flush=True)); g.on('console', lambda m: m.type == 'error' and print('  console', m.text[:300], flush=True))
        if block: g.add_init_script("for (const k of ['localStorage', 'sessionStorage']) Object.defineProperty(window, k, { get() { throw new DOMException('blocked', 'SecurityError'); } })")
        if notch: c.new_cdp_session(g).send('Emulation.setSafeAreaInsetsOverride', {'insets': dict(zip(('top', 'right', 'bottom', 'left'), notch))})
        g.goto(URL + query); wait and ready(g); return g
    def ready(g): g.wait_for_function("!document.getElementById('ready').hidden && window.__ride", timeout=180000); g.wait_for_timeout(700)
    def shot(g, n): g.screenshot(path=f'{OUT}/{n}.jpg', type='jpeg', quality=85); print(' ', n, g.evaluate(CHECK), flush=True)
    def say(g, n, js): print(' ', n, g.evaluate(js), flush=True)
    exec(open(os.path.join(os.path.dirname(__file__), 'play_parts.py')).read())
    for n in sys.argv[3:]:
        t = time.time(); print(n, flush=True)
        try: globals()[n]()
        except Exception as e: print('  FAILED', str(e)[:500], flush=True)
        print('  took', round(time.time() - t), 's', flush=True); [c.close() for c in b.contexts]
    b.close()
