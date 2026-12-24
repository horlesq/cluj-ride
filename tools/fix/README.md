# Corrections from street photos

One JSON file per part of the city, made by comparing open street photos with the game (`tools/walk.py`). `tools/tiles.py` applies them, `tools/fixes.py check <area>` finds mistakes. Places are metres: x east, z south, (0, 0) = Piata Unirii.

```json
{
  "buildings": {
    "275141041": { "k": "block", "lv": 6, "c": "#b4bfa6", "roof": "flat", "gc": "#8f8f88", "gch": 3.6, "shops": 1,
                   "look": { "up": "bl_window", "alt": "bl_loggia", "share": 40, "gf": "in_shop", "bay": 3.3, "balc": "solid", "bc": "#8d9a80" }, "why": "v1723" }
  },
  "tags": { "way/123": { "surface": "asphalt", "sidewalk": "left", "lanes": "3", "oneway": null } },
  "remove": [ "node/456" ],
  "add": [ { "line": [[10, 20], [30, 20]], "tags": { "barrier": "hedge", "height": "1.2" } },
           { "area": [[0, 0], [9, 0], [9, 5]], "tags": { "landuse": "grass" } }, { "at": [5, 5], "tags": { "highway": "crossing" } } ],
  "trees": [ { "row": [[0, 0], [80, 10]], "gap": 8, "h": 9, "kind": "leaf" }, { "at": [5, 5], "h": 15, "kind": "conifer" } ],
  "no_trees": [ [10, 10, 6] ],
  "things": [ ["bollard", 10, 12], ["kiosk", 5, 5, 1.57], { "row": "bollard", "line": [[0, 0], [20, 0]], "gap": 2 } ],
  "no_things": [ [10, 10, 4, "lamp"] ]
}
```

**Buildings** (only the keys that are wrong today):
- `k` kind: `house` (detached, up to 2-3 storeys), `mid` (small town house or small modern building), `core` (plastered historic house with mouldings), `block` (flats: panel or brick blocks, also modern ones), `public` (school, office, hospital, hotel), `industrial` (hall, supermarket, workshop), `garages` (row of garages: doors along the longer sides), `canopy` (roof on posts, no walls), `greenhouse`, `small` (shed, plain walls), `church`, `stone`.
- `lv` storeys including the ground floor, `fh` metres per storey (3.0 flats and houses, 4.2 historic), `wh` metres from the ground to the eaves (left out: `lv * fh + 0.6`).
- `c` wall colour, `rc` roof colour, `bands` colour of painted bands at the floor lines, `gc` colour of the ground floor (or plinth) up to `gch` metres.
- `roof` `flat`, `hip` or `gable`; `pitch` = rise per metre (0.6 is usual, 1.2 steep). `shops` 1 or 0: shop windows on the street side. `glass` 1: a tower with a glass skin.
- `remove` 1: the building is gone. `extra`: models on or at it, `[["dome_red", x, z, yaw, scale, metres above the ground]]` (corner_tower, palace_dome, dome_red, church_tower).
- `look`: `up` front piece of the upper storeys, `alt` + `share` a second one in that share (%) of the columns (that is how balconies are placed: `bl_loggia` = glazed-in balcony, `bl_balcony` = open balcony), `first` a different one on the first floor, `gf`/`gf2` ground floor on the street side, `door`, `back` ground floor away from the street, `bay` metres per window column, `balc` balcony model `bars|solid|closed|mixed|glass|iron|stone|none`, `bc` its colour, `shut` % of balconies glazed in, `plain` 1 = no cornice or mouldings, `dormers` 0 or 1.
- Front pieces (picture: `build/facades_named.jpg`): historic upper floors `cu_plain cu_pediment cu_arched cu_baroque cu_balcony cu_twin`; historic ground floor `cg_window cg_gate cg_shop_arch cg_shop_wood cg_shop_door cg_door`; houses `hs_window hs_window2 hs_door`; flats `bl_window bl_window_ac bl_loggia bl_balcony bl_entry`; schools and offices `pb_window pb_door`; modern `md_glass` (big panes) `md_strip` (ribbon windows) `md_curtain` (glass skin, blue-grey, thin bars); new flats `nb_window` (tall dark frames) `nb_balcony` (floor-to-ceiling glass with a glass railing); shops `in_shop`; halls `in_clad` (metal cladding, high strip window); `br_window` (industrial brick with a wide steel window); `gr_door` (garage door); `none` (blank wall).

**Tags** change OpenStreetMap tags (`null` removes one). The game reads: `building`, `building:levels`, `highway`, `width`, `lanes`, `oneway`, `surface` (asphalt, sett, paving_stones, gravel, ...), `sidewalk` = both/left/right/no (left and right in the direction of the way), `cycleway[:left|:right]` = lane/track, `parking:left|right|both` = no/parallel/diagonal/perpendicular, `verge` = both/left/right (grass strip with trees between street and pavement), `turn:lanes`, `maxspeed`, `bridge`, `barrier` (fence, wall, hedge, retaining_wall; `height`; `fence_type` = bars/mesh/concrete/wood), `natural` = tree_row, areas (`landuse=grass`, `leisure=park`, `amenity=parking`, `natural=wood`, `landuse=construction`).

A missing building is an `area` with `building` = house/apartments/retail/..., `building:levels`, `roof:shape`, `building:colour`.

**Trees**: `leaf` (9 m), `round` (small ball crown, 6 m), `birch`, `poplar` (tall and narrow, 20 m), `willow`, `conifer` (spruce, 13 m), `thuja` (narrow evergreen column, 4 m).

**Things**: `ad_column bench bikerack billboard bin bin_bell bin_euro bollard bush_a bush_b bust carpet_frame charger cismea flags flowers fountain hydrant kiosk lamp_new lamp_old lift_gate locker mailbox mirror picnic planter planter_dark pole_lamp power_pole shelter sign_* signal statue_man statue_woman utilbox wire_pole gantry guardrail`. Without a direction they face the street.
