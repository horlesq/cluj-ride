# Downloads the photos listed in raw/mly/fetch.json (2048 px wide versions) -> raw/mly/img/<id>.jpg.  Usage: mly_photos.py [how many]
import json, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from mly_index import get, ROOT
D = ROOT / 'raw/mly'; (D / 'img').mkdir(exist_ok=True)


def group(ids, field='thumb_2048_url', out=D / 'img'):
    d = get(f"https://graph.mapillary.com/?ids={','.join(ids)}&fields={field}") or {}; n = 0
    for i, v in d.items():
        for _ in range(3):
            try: b = urllib.request.urlopen(v[field], timeout=120).read(); (out / f'{i}.jpg').write_bytes(b); n += 1; break
            except Exception: pass
    return n


if __name__ == '__main__':
    L = json.loads((D / 'fetch.json').read_text()); L = L[:int(sys.argv[1])] if len(sys.argv) > 1 else L; L = [i for i in L if not (D / 'img' / f'{i}.jpg').exists()]; n = 0
    with ThreadPoolExecutor(5) as ex:
        for k, v in enumerate(ex.map(group, [L[i:i + 25] for i in range(0, len(L), 25)])):
            n += v
            if k % 20 == 19: print(n, 'of', len(L), flush=True)
    print('saved', n, 'of', len(L))
