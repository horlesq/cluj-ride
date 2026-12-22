# Polite downloader for the Panoramax photos: one at a time, waits when the server says so. usage: pano_get.py sd|hd ids.json
import sys, json, time, urllib.request, urllib.error
from pano import *
kind, ids = sys.argv[1], json.loads(open(sys.argv[2]).read()); P = {p['id']: p for p in index()}; n = wait = 0; (RAW / kind).mkdir(exist_ok=True)
for i in ids:
    f = RAW / kind / f'{i}.jpg'
    if f.exists() and f.stat().st_size: continue
    for t in range(12):
        try:
            with urllib.request.urlopen(urllib.request.Request(P[i][kind], headers=UA), timeout=120) as r: b = r.read()
            f.write_bytes(b); n += 1; time.sleep(.35 if kind == 'sd' else 1.0); break
        except urllib.error.HTTPError as e:
            if e.code != 429: print('fail', i, e, flush=True); break
            s = min(300, float(e.headers.get('Retry-After') or 20 * (t + 1))); wait += s; print('429, waiting', s, flush=True); time.sleep(s)
        except Exception as e: print('retry', i, e, flush=True); time.sleep(10)
    if n and n % 100 == 0: print(n, 'done, waited', round(wait), 's', flush=True)
print('finished', n, 'waited', round(wait), flush=True)
