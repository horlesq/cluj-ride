# Loads the built game headless, then for each "name=js" argument runs the JS and saves a screenshot.
import functools, http.server, sys, threading, time
from playwright.sync_api import sync_playwright
DIST, OUT = sys.argv[1], sys.argv[2]
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8123), functools.partial(Quiet, directory=DIST))
threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
    pg = b.new_page(viewport={'width': 960, 'height': 540})
    pg.on('console', lambda m: m.type != 'warning' and print('console', m.type, m.text[:400], flush=True))
    pg.on('pageerror', lambda e: print('pageerror', e, flush=True))
    pg.goto('http://127.0.0.1:8123/index.html?auto&still', wait_until='load')
    pg.wait_for_function('window.__ride', timeout=600000)
    time.sleep(2)
    for arg in sys.argv[3:]:
        name, js = arg.split('=', 1)
        print(name, pg.evaluate(js), flush=True)
        pg.screenshot(path=f'{OUT}/{name}.png')
    b.close()
