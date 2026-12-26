# Cluj Ride

Play it: **https://cluj.horly.dev**

Ride a bike, an e-scooter or a motorcycle through Cluj-Napoca in the browser, all main neighbourhoods and the hills: free roaming, courier jobs between real shops, landmarks and neighbourhoods to find.
The city is generated from OpenStreetMap, GEDTM30 heights, a satellite canopy height map and 360° street photos from Panoramax; the models are made with Blender scripts and CC0 assets.

```sh
npm install --legacy-peer-deps
npm run dev        # http://localhost:5173
npm run build      # static site in dist/
```

Controls: `W`/`S` pedal and brake, `A`/`D` steer, `Shift` sprint, `Shift`+`S` in a bend skids, `Space` hop, hold `Q` wheelie, `V` change vehicle (bike, e-bike, e-scooter, motorcycle), `E` courier job, `B` bell, `C` camera, `M` map, `R` reset, `Esc` menu,
drag to look around. Gamepad and touch work too. URL options: `?q=low|medium|high`, `?x=..&z=..&h=..` (metres from Piata Unirii, heading in radians), `?auto` skips the start screen, `?fixed` turns off automatic resolution.

## Rebuilding things

Everything in `public/` is generated and committed. Raw downloads go to `raw/`, work files to `build/` (both ignored). The area and tile size are in `tools/area.py`.

| Step | Command | Makes |
|---|---|---|
| Map and heights | `.venv/bin/python tools/fetch.py` (Geofabrik extract, GEDTM30, GLO-30), `tools/sentinel.py` (satellite colours) | `raw/osm.json`, `raw/gedtm.npz`, `raw/sentinel.npz` |
| Trees | `tools/trees_from_canopy.py` | `raw/trees.json` |
| Storeys | `tools/storeys.py` (learns from the buildings that have them, prints its error) | `raw/storeys.json` |
| **Map build** (5 min) | `.venv/bin/python -W ignore tools/tiles.py` | `build/t`, `public/data/city.bin`, `far.bin`, overview map |
| Furniture (40 s, always after the map build) | `node tools/cook.mjs` | `public/data/t/<i>_<j>.bin`, closes blocked streets in `city.bin` |
| CC0 assets | `python3 tools/fetch_assets.py`, then again with `--people` | `raw/ph`, `raw/dl` |
| Textures | `.venv/bin/python tools/textures.py`, then `tools/lite.py` for phones | `public/tex`, `public/tex/lo` |
| Facades | `tools/bl.sh facades.py`, then `.venv/bin/python tools/heights.py` (their depth, without compression noise) | `public/tex/fac_*.webp` |
| Models | `tools/bl.sh people.py build`, `bike.py` (player's Cluj Bike and the parked one), `rides.py` (e-scooter, motorcycle), `cars.py`, `props.py`, `details.py` (people first) | `build/people`, `build/models` |
| Packing | `npx gltfpack -i build/models/X.glb -o public/models/X.glb -cc -kn -kv -vp 14 -vtf -vc 8 -vn 8` (people: `-vp 14 -vt 12`) | `public/models` |

`tools/tiles.py i,j` and `node tools/cook.mjs i,j` do single tiles. Python: numpy shapely scipy tifffile imagecodecs mapbox-earcut pillow rasterio osmium scikit-learn. Blender 4.5 runs in the `cluj-blender` image (`tools/docker/blender`).

The relief is stretched on purpose (`stretch()` in `tools/build.py`); `city.lift` holds the difference, so effort, routes and the display use real slopes and altitudes. Before measuring in photos (`tools/mly_*.py`, `pano.py`), rebuild with `RELIEF=0`.

### Public transport, facades, signs, sounds

| Step | Command | Writes |
|---|---|---|
| Lines and stops (before the map build) | `tools/transit.py` | `public/data/transit.bin` |
| Walls seen straight on | `tools/fac_rect.py`, then `OWL=0 tools/fac_seg.sh` (GPU) | `raw/mly/rect` |
| Window and balcony layouts | `tools/fac_layout.py`, `tools/fac_apply.py` | `raw/mly/layout.json` (read by the map build) |
| Signs, lamps, poles in photos | `tools/mly_features.py` | `raw/mly/features.json` |
| Sounds | `tools/sounds.py` (sources in `raw/snd`) | `public/snd` |
| Models | `tools/bl.sh fleet.py`, `parts.py`, `signs.py`, `market.py` | buses, tram, balconies, traffic signs, Christmas market |
| St. Michael's | `tools/church.py` (called by `tiles.py`), then `tools/bl.sh st_michael.py` | the church in separate volumes; the model adds windows, portals, caps, turret |
| Stadiums | `tools/stadium.py` (called by `tiles.py`), then `tools/bl.sh stadium.py` | Cluj Arena and CFR stands as cross-sections swept around the pitch |

### Matching the real city

Order matters; each step is optional, `build.py` uses whatever exists in `raw/pano`.

| Step | Command | Makes |
|---|---|---|
| Street photos | `tools/pano_get.py sd\|hd ids.json`, run from `tools/`: one download at a time, the server limits faster use | `raw/pano` |
| Labels | `tools/seg.py` in the PyTorch image (what is wall, sky, tree, car) | `raw/pano/seg` |
| Camera positions | `tools/locate.py` (fits photos to the map, about 0.2 m median error) | `raw/pano/poses.json` |
| Fronts in the centre | `tools/facades_real.py plan`, `extract`, then `tools/sheet.py` to look at them and `KEEP` in `tools/pack_facades.py` to choose | `raw/pano/walls`, `walls125.json`, measured eaves and colours |
| Openings of those fronts | pictures padded to `raw/pano/lay/rect` (`tools/photo_prep.py`), labels: `WALLS=/w/raw/pano/lay OWL=0 tools/fac_seg.sh`, then `tools/photo_walls.py`. Built from models in `src/gen/buildings.js` (`front()`); no photo is shown in the game | `raw/pano/fronts.json` |
| Street photos, whole city | `tools/mly_index.py`, `mly_get.py`, `mly_align.py`, `mly_views.py`, `mly_photos.py` (Mapillary; free token in `~/.secrets/mapillary_read`), labels with `tools/mly_seg.py` in the PyTorch image | `raw/mly` |
| Heights and colours | `tools/mly_measure.py`, `mly_walls.py`, `mly_apply.py` (eaves within about 0.9 m of the careful measurements in the centre) | `raw/mly/final.json` |
| Shadows | `tools/shadows.py`, then `tools/storeys.py` (learns storeys from recorded and measured buildings, footprints and winter shadows: mean error 0.96 storeys, 1.7 for blocks of 9+) | `raw/shadow.npz`, `raw/storeys.json` |
| Check, whole city | `tools/mly_compare.py out.jpg auto 5` | photo and game from the same camera |
| Removed trees | `tools/check_trees.py` (trees that the photos show are gone; then build again) | `raw/trees_gone.json` |
| Check | `tools/compare.py out.jpg "x,z,look x,look z,elevation,fov"` | photo and game side by side |

Python: numpy shapely tifffile imagecodecs mapbox-earcut scipy pillow. Blender 4.5 runs in the `cluj-blender` image (`tools/docker/blender`).

## Layout

The city is 21 x 13 tiles of 560 m. A worker loads the ones around the rider (phones 3 x 3, others 5 x 5); beyond that there is a coarse terrain with satellite colours and simple buildings, and hills for another 8 km.

| File | What it does |
|---|---|
| `tools/build.py`, `city.py`, `tiles.py`, `far.py` | map to tiles: heights, facade edges, roofs, street surfaces with kerbs, river beds, baked light, parked cars, route graph, distant view |
| `src/gen/` | generators without three.js: buildings and file format (run in the worker), road paint and street furniture (run once in `tools/cook.mjs`) |
| `src/tile-worker.js`, `tiles.js` | loading, building and dropping tiles; light and ground paint in repeating "ring" textures; the distant view |
| `src/shading.js`, `materials.js` | shared lighting patch and all map shaders |
| `src/gen/details.js` | Cluj Bike stations, playgrounds, pitches, waste, lockers, signs, power lines from the map; front fences, bushes, carpet frames by rule |
| `src/grass.js`, `birds.js` | grass close to the rider, pigeons on the squares (not on phones) |
| `src/trees.js`, `world.js`, `models.js` | trees, landmarks, furniture; many copies with two levels of detail |
| `src/transit.js` | CTP lines on their real routes, stops, displays, departure board |
| `src/market.js`, `src/gen/market.js` | Christmas market on Piața Unirii, 20 Nov to 6 Jan (`?xmas=1` or `0` to force it) |
| `src/audio.js` | recorded sounds shaped by speed, ground and surroundings |
| `src/bike.js`, `physics.js` | riding model with hills, wheelies and four vehicles (`RIDES`), collisions (Rapier) |
| `src/pad.js`, `stunts.js` | gamepad with vibration; metres and records of wheelies and jumps |
| `src/people.js`, `traffic.js`, `roads.js` | pedestrians, cars, street lookup and routes (hills cost extra) |
| `src/game.js`, `hud.js`, `audio.js`, `main.js` | jobs, round of the day (3 deliveries in another neighbourhood each day), records per vehicle, landmarks, neighbourhoods, maps, sound, loop, quality settings, cameras |

## Testing on a real GPU

The scripts that need a server (GPU tests, Blender, deploy) read its name and folder from `tools/host.env`; copy `tools/host.env.example`. Playing and building the game need none of this.

`tools/gpu.sh` runs the built game in headless Chromium on the server's GTX 1050 (image `cluj-gpu`, `tools/docker/gpu`; its driver version must match the host).
Examples: `tools/gpu.sh "shot:name:x,z,heading,camera"`, `CAP=1 SIZE=1920x1080 tools/gpu.sh "ride:name:x,z,heading,seconds"`, `tools/gpu.sh "js:name:__ride.sim(600)"`.
`window.__ride.auto = true` makes the bike take courier jobs by itself; `__ride.sim(seconds)` fast-forwards. `tools/audit.js` lists streets with something solid in the way.

Interface: `PY=play.py tools/gpu.sh flow blocked round3 fair desk p390 p360 land notch notchp` plays with real clicks, taps and keys (`tools/play_parts.py`): a courier job, blocked storage, the round of the day, time limits per vehicle, and all phone sizes with a check for overlapping, cut or too small elements.

Slow frames: `CAP=1 SIZE=1920x1080 tools/gpu.sh "js:a:$(tr '\n' ' ' < tools/cross.js)"` rides straight through five tile borders and counts them; `DIST=dist2` tests another build in the same way. `tools/rays.js` compares the collision shapes after a long ride with those of a fresh start.

Memory: `MEM=1 TOUCH=1 SIZE=390x750 tools/gpu.sh "js:a:1"` prints the memory after each loading step; `tools/webkit.sh` does the same in Safari's engine. Phones use `low` with half-size textures; if the page was killed while loading or in the first two minutes, the next visit uses `tiny` (city centre only).

## Testing traffic without a GPU

`tools/headless.mjs` runs the streets, traffic, people, buses, bike and collisions of `src/` in plain Node, about 25 times faster than real time and with the same random numbers every time. `SRC=<folder>` tests another version of the code (a copy inside the repo, so that it finds `node_modules`).

| Script | Question |
|---|---|
| `node tools/beside.mjs` | Rider in front of, beside and at the corner of a car: does the car wait, get past, or touch them? |
| `node tools/around.mjs` | Rider standing in the lane: do cars drive around? |
| `node tools/pullout.mjs` | Rider at 22 to 108 km/h on a main street: do cars pull out in front of them? |
| `node tools/streets.mjs` | Queues, overlapping cars, jumps, people on the road, in 8 places |
| `node tools/rides.mjs moto 240 3` | Self-rides with courier jobs: stuck spots, falls, lost jobs |

## Licence

The code is under the [MIT licence](LICENSE). The data and assets in `public/` keep their own licences, listed with all sources in `public/credits.html`:

- Map files (`public/data`): derived from © OpenStreetMap contributors, [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
- Measurements and corrections taken from Panoramax and Mapillary street photos (heights, colours, fronts, `tools/fix`): CC BY-SA 4.0, by the photographers named in the credits.
- Heights: GEDTM30, CC BY 4.0. Trees: Canopy Height Maps v2, CC BY 4.0. Contains modified Copernicus data.
- People, textures and sounds: CC0. Walking: CMU Graphics Lab Motion Capture Database.

The game is not connected to the city, CTP, Cluj Bike or any shop shown in it.
