# Punch Campus Map — 3D kiosk map (1080 × 1920)

Standalone campus-map module for the Punch kiosk. Open `index.html` directly (works from
`file://`, no build step, no internet needed) or serve the folder with any local web server.

What it shows:

- **Campus** — all blocks and walkways as a 3D model, traced from `blocks/ASIET FULL MAP.jpg`.
- **Sri Bharati Tirtha Block (Main Block)** — ground, first and second floor.
- **Sri Abhinava Vidyatirtha Block (Mech & AI Block)** — ground, first and second floor (`abh-g`, `abh-1`, `abh-2`).
- **MBA Block** — ground, first, second and third floor (`mba-g`..`mba-3`), traced from the CAD drawing.
- **Civil Block** — ground, first, second and third floor (`civil-g`..`civil-3`).
- Integrated directly into `punch_kiosk` via `/campus-map/` (`vite.config.js` & `MapPanel.jsx`).

Each floor is a roofless 3D cut-away (extruded walls with door gaps, coloured room floors,
stepped staircases, pictograms for toilets, stairs, water and fire ducts, names painted on the
floor, soft shadows), in the style of the pictures in `reference/`. Shadows are drawn once per
view, so they cost nothing while the map is being moved.

Directions always start from **Punch**, which stands on the ground floor of the Main Block.
A route is split into parts and shown one part at a time (`Next ›`):

1. Main Block ground floor → stairs or main entrance
2. Campus walk to the other block (only when the destination is in another block)
3. Destination block ground floor → stairs
4. Destination floor → the room

Touch: drag to move, pinch to zoom, tap a room or block to select it. The map opens in a flat top-down view (2D);
`3D` switches to the tilted model, where `⟲ ⟳` rotate. (Mouse: wheel zooms, right-drag or Shift-drag rotates.)

## Files

| File | What it is |
| --- | --- |
| `map-data.js` | **All map content**: rooms, corridors, stairs, campus blocks and walkways, robot position. Edit this to change the map. |
| `nav.js` | Door placement, route finding, turn-by-turn text. |
| `map3d.js` | 3D drawing and touch controls (three.js). |
| `app.js`, `index.html`, `styles.css` | Kiosk page: tabs, search, destination list, directions. |
| `vendor/three.min.js` | three.js r149 (MIT), bundled so the kiosk works offline. |
| `blocks/` | Source photos the map was traced from. |
| `legacy-2d/` | The previous flat SVG version, kept for reference. |

## Editing the map

Everything is in `map-data.js`. A room is one line: `["Name", x, y, width, height, "type"]`.
Corridors are `walk` rectangles. Doors are placed automatically on the longest wall a room
shares with a corridor, and routes follow the corridors — so adding a room next to a
corridor is enough to make it routable. A floor may also list `open` areas (recessed, never
walked over), `fences` (thin walls), a curved `porch`, and `via` (a room reached through another);
a room may list extra rectangles as a 7th entry to make an L shape. Write `"Name~hint"` to tell same-named rooms apart
in lists (the hint is not drawn on the map).

## Checked against the floor plans (26 Dec 2026)

Civil ground, first and second floor matched. Changes made:

- **Mech & AI ground floor:** the toilet at the north end of the passage is a **gents'** toilet
  (it was labelled ladies'); the open hall in front of the CNC centre is now walkable; fire ducts added.
- **Mech & AI first floor:** two enclosed areas that routes used to cross are now closed off;
  staff toilet and drinking water moved to their plan positions.
- **Mech & AI second floor:** removed a faculty room, a staff toilet and a water point that are
  not on this floor's plan; corrected toilet sizes. The plan shows a wall between the west
  corridor and the bridge, so the two big lecture halls are routed by the right stairs only.
- **MBA Block:** added (it had no indoor map).

## Not verified yet (search `ASSUMED:` in `map-data.js`)

- **Main Block ground floor has no room map.** Only the corridor ring, stairs and an
  entrance lobby are drawn, copied from the first-floor outline. Rooms show as "MAP PENDING".
- **Punch's exact spot** (`robot` at the bottom of `map-data.js`) is a guess: the entrance lobby.
- **Which door of the Abhinava block faces the roundabout** is assumed to be the lobby, the MBA
  block is assumed to be entered through its curved porch, and indoor plans are drawn the way
  the drawings are, not rotated to match the campus map.
- **Walk the Mech & AI second floor** to confirm there really is no opening to the bridge. If
  there is one, remove `fences` on `abh-2` and join the two walk areas.
- **MBA ground floor:** the inside toilet and the ladies' common room have no wall on a corridor,
  so they are assumed to be reached through the faculty room. One small room is unlabelled.
- **Civil third floor** was not checked: no new plan for it.
- The lift is drawn on all Main Block floors (the board shows it on the second floor only)
  and is not used for routing.
- Six small rooms on the Main Block second floor are unreadable in the photo and left unnamed.
- **Civil Block staircases (`CIVIL_STAIRS`)** are not marked on the CAD plans, so central stairs `C1` were placed heuristically west of the Fire Duct for multi-floor routing (`ASSUMED:`).
- The campus site drawing shows one more courtyard building beyond the MBA / Main Block with no
  name on it; it is not on the map.
- Names follow the signboards: `F-01 Principal's Cabin`, `F-10 Placement Cell`; "Terminal /
  Therminal Engineering Lab" on the boards is written as **Thermal Engineering Lab**.
- Distances are not to scale in metres — the boards have no scale — so no walking times are shown.
