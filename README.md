# Cluj Ride

Ride a bike through the centre of Cluj-Napoca in the browser: free roaming, courier jobs between real shops, landmarks to find.
The city is generated from OpenStreetMap, Copernicus GLO-30, a satellite canopy height map and 360° street photos from Panoramax; the models are made with Blender scripts and CC0 assets.

```sh
npm install --legacy-peer-deps
npm run dev        # http://localhost:5173
npm run build      # static site in dist/
```

Controls: `W`/`S` pedal and brake, `A`/`D` lean, `Shift` sprint, `Space` hop, `E` courier job, `B` bell, `C` camera, `M` map, `R` reset, `Esc` menu,
drag to look around. Gamepad and touch work too. URL options: `?q=low|medium|high`, `?x=..&z=..&h=..` (metres from Piata Unirii, heading in radians), `?auto` skips the start screen, `?fixed` turns off automatic resolution.

## Rebuilding things

Everything in `public/` is generated and committed. Raw downloads go to `raw/`, work files to `build/` (both ignored).

| Step | Command | Makes |
|---|---|---|
| Map download | `.venv/bin/python tools/fetch.py` | `raw/osm.json`, `raw/dem.tif` |
| CC0 assets | `python3 tools/fetch_assets.py`, then again with `--people` | `raw/ph`, `raw/dl` |
| Textures | `.venv/bin/python tools/textures.py` | `public/tex/surf_*.webp`, leaves, bark |
| Facades | `tools/bl.sh facades.py` | `public/tex/fac_*.webp` |
| Models | `tools/bl.sh people.py build`, `bike.py`, `cars.py`, `props.py` (people first) | `build/people`, `build/models` |
| Packing | `npx gltfpack -i build/models/X.glb -o public/models/X.glb -cc -kn -kv -vp 14 -vtf -vc 8 -vn 8` (people: `-vp 14 -vt 12`) | `public/models` |
| Map build (about 3 min) | `.venv/bin/python tools/build.py` | `public/data` |
| Phone versions | `.venv/bin/python tools/lite.py` (after any change to the map or textures) | `public/tex/lo`, `public/data/surf.bin` |

### Matching the real city

Order matters; each step is optional, `build.py` uses whatever exists in `raw/`.

| Step | Command | Makes |
|---|---|---|
| Trees | `tools/trees_from_canopy.py`, `tools/check_trees.py` (removes trees the photos show are gone) | `raw/trees.json`, `raw/trees_gone.json` |
| Street photos | `tools/pano_get.py sd\|hd ids.json`, run from `tools/`: one download at a time, the server limits faster use | `raw/pano` |
| Labels | `tools/seg.py` in the PyTorch image (what is wall, sky, tree, car) | `raw/pano/seg` |
| Camera positions | `tools/locate.py` (fits photos to the map, about 0.2 m median error) | `raw/pano/poses.json` |
| Facades | `tools/facades_real.py plan`, `extract`, then `tools/sheet.py` to look at them and `KEEP` in `tools/pack_facades.py` to choose | `public/tex/photo_*.webp`, measured eaves and colours |
| Check | `tools/compare.py out.jpg "x,z,look x,look z,elevation,fov"` | photo and game side by side |

Python: numpy shapely tifffile imagecodecs mapbox-earcut scipy pillow. Blender 4.5 runs in the `cluj-blender` image (`tools/docker/blender`).

## Layout

| File | What it does |
|---|---|
| `tools/build.py`, `tools/city.py` | map to game data: heights, facade edges, roofs, street surfaces with kerbs, river bed, baked light map, parked cars, road graph |
| `tools/blender/*.py` | all models; `common.py` bakes materials into vertex data so each model is one draw call |
| `src/shading.js` | the shared lighting patch: baked sun shade and sky visibility everywhere, real shadows near the player |
| `src/ground.js`, `buildings.js`, `trees.js`, `world.js` | the city; `models.js` draws many copies with two levels of detail |
| `src/bike.js`, `physics.js` | riding model, animated rider, collisions (Rapier) |
| `src/people.js`, `traffic.js` | pedestrians (motion capture on the GPU) and cars on the road graph |
| `src/game.js`, `hud.js`, `audio.js`, `main.js` | jobs and landmarks, interface, synthesised sound, loop, quality settings, cameras |

## Testing on a real GPU

`tools/gpu.sh` runs the built game in headless Chromium on the server's GTX 1050 (image `cluj-gpu`, `tools/docker/gpu`; its driver version must match the host).
Examples: `tools/gpu.sh "shot:name:x,z,heading,camera"`, `CAP=1 SIZE=1920x1080 tools/gpu.sh "ride:name:x,z,heading,seconds"`, `tools/gpu.sh "js:name:__ride.sim(600)"`.
`window.__ride.auto = true` makes the bike take courier jobs by itself; `__ride.sim(seconds)` fast-forwards. `tools/audit.js` lists streets with something solid in the way.

Memory: `MEM=1 TOUCH=1 SIZE=390x750 tools/gpu.sh "js:a:1"` prints the memory after each loading step; `tools/webkit.sh` does the same in Safari's engine. Phones use `low` with half-size textures; if the page was killed while loading or in the first two minutes, the next visit uses `tiny` (city centre only).

Credits and licences: `public/credits.html`.
