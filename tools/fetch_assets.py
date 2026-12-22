# Downloads the CC0 source assets for the Blender builds into raw/ (not committed).
#   Poly Haven models (glTF 1k) and textures, MPFB (MakeHuman for Blender) and the MakeHuman CC0 asset pack.
import json, pathlib, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
RAW = pathlib.Path(__file__).resolve().parent.parent / 'raw'
UA = {'User-Agent': 'cluj-ride/0.2 (asset download)'}
MODELS = ['horse_statue_01', 'gothic_statue', 'street_lamp_01', 'street_lamp_02', 'outdoor_table_chair_set_01', 'planter_box_01', 'planter_box_02',
          'utility_box_01', 'metal_trash_can', 'modular_street_seating', 'shrub_03', 'painted_wooden_bench']
TEXTURES = [a for a in sys.argv[1:] if a[0] != '-'] or ['asphalt_02', 'asphalt_04', 'granite_tile_04', 'cobblestone_floor_07', 'cobblestone_floor_08', 'white_plaster_02', 'painted_plaster_wall',
            'clay_roof_tiles_02', 'clay_roof_tiles_03', 'grey_roof_tiles_02', 'leafy_grass', 'rectangular_facade_tiles', 'plastered_stone_wall', 'concrete_floor_painted', 'brown_mud_leaves_01']
FILES = {'mpfb.zip': 'https://extensions.blender.org/download/sha256:c075b3e9b94b8e5556a5f03f4653602d02ea306de08126e8f55ed6dee28a2dad/add-on-mpfb-v2.0.18.zip',
         'mh_assets.zip': 'https://files2.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip'}
def get(url, dst):
    if dst.exists() and dst.stat().st_size: return
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=600) as r: dst.write_bytes(r.read())
        print('ok', dst.name, dst.stat().st_size // 1024, 'KB')
    except Exception as e: print('FAIL', url, e)


def parallel(url, dst, n=32):
    # the MakeHuman server is slow per connection, so fetch ranges in parallel
    if dst.exists(): return
    size = int(urllib.request.urlopen(urllib.request.Request(url, headers=UA, method='HEAD')).headers['Content-Length'])
    step = size // (n * 4) + 1
    def part(i):
        a, b = i * step, min(size, (i + 1) * step)
        for _ in range(8):
            try:
                d = urllib.request.urlopen(urllib.request.Request(url, headers={**UA, 'Range': f'bytes={a}-{b - 1}'}), timeout=300).read()
                if len(d) == b - a: return d
            except Exception: pass
        raise RuntimeError(f'part {i} failed')
    with ThreadPoolExecutor(n) as ex: dst.write_bytes(b''.join(ex.map(part, range((size + step - 1) // step))))
    print('ok', dst.name, size // 1024, 'KB')


def api(name):
    return json.load(urllib.request.urlopen(urllib.request.Request(f'https://api.polyhaven.com/files/{name}', headers=UA), timeout=60))


if '--people' in sys.argv:
    get(FILES['mpfb.zip'], RAW / 'dl' / 'mpfb.zip')
    parallel(FILES['mh_assets.zip'], RAW / 'dl' / 'mh_assets.zip')
    raise SystemExit
jobs = []
with ThreadPoolExecutor(12) as ex:
    if not [a for a in sys.argv[1:] if a[0] != '-']:
        for m, f in zip(MODELS, ex.map(api, MODELS)):
            f = f['gltf']['1k']['gltf']
            jobs.append((f['url'], RAW / 'ph' / m / f'{m}.gltf'))
            jobs += [(i['url'], RAW / 'ph' / m / p) for p, i in f['include'].items()]
    for t, f in zip(TEXTURES, ex.map(api, TEXTURES)):
        for k, short in (('Diffuse', 'diff'), ('nor_gl', 'nor'), ('Rough', 'rough'), ('Displacement', 'disp'), ('AO', 'ao')):
            if k in f: jobs.append((f[k]['1k']['jpg']['url'], RAW / 'ph' / 'tex' / f'{t}_{short}.jpg'))
    list(ex.map(lambda j: get(*j), jobs))
