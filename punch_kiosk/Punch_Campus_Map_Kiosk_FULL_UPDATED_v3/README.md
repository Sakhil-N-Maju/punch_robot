# Punch Campus Map — 3D kiosk map (1080 × 1920)

Standalone campus-map module for the Punch kiosk. Open `index.html` directly (works from
`file://`, no build step, no internet needed) or serve the folder with any local web server.

What it shows:

- **Campus** — all blocks and walkways as a 3D model, traced from `blocks/ASIET FULL MAP.jpg`.
- **Sri Bharati Tirtha Block (Main Block)** — ground, first and second floor.
- **Sri Abhinava Vidyatirtha Block (Mech & AI Block)** — ground, first and second floor (`abh-g`, `abh-1`, `abh-2`).
- **Civil Block** — ground, first, second and third floor (`civil-g`..`civil-3`).
- Integrated directly into `punch_kiosk` via `/campus-map/` (`vite.config.js` & `MapPanel.jsx`).

Each floor is a roofless 3D cut-away (extruded walls with door gaps, coloured room floors,
stepped staircases, names painted on the floor), in the style of the pictures in `reference/`.

Directions always start from **Punch**, which stands on the ground floor of the Main Block.
A route is split into parts and shown one part at a time (`Next ›`):

1. Main Block ground floor → stairs or main entrance
2. Campus walk to the other block (only when the destination is in another block)
3. Destination block ground floor → stairs
4. Destination floor → the room

Touch: drag to move, pinch to zoom, tap a room or block to select it. `2D` switches to a
straight-down view; `⟲ ⟳` rotate. (Mouse: wheel zooms, right-drag or Shift-drag rotates.)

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
corridor is enough to make it routable. Write `"Name~hint"` to tell same-named rooms apart
in lists (the hint is not drawn on the map).

## Not verified yet (search `ASSUMED:` in `map-data.js`)

- **Main Block ground floor has no room map.** Only the corridor ring, stairs and an
  entrance lobby are drawn, copied from the first-floor outline. Rooms show as "MAP PENDING".
- **Punch's exact spot** (`robot` at the bottom of `map-data.js`) is a guess: the entrance lobby.
- **Which door of the Abhinava block faces the roundabout** is assumed to be the lobby, and
  the indoor plans are drawn the way the wall signboards are drawn, not rotated to match the
  campus map.
- The lift is drawn on all Main Block floors (the board shows it on the second floor only)
  and is not used for routing.
- Six small rooms on the Main Block second floor are unreadable in the photo and left unnamed.
- **Civil Block staircases (`CIVIL_STAIRS`)** are not marked on the CAD plans, so central stairs `C1` were placed heuristically west of the Fire Duct for multi-floor routing (`ASSUMED:`).
- Names follow the signboards: `F-01 Principal's Cabin`, `F-10 Placement Cell`; "Terminal /
  Therminal Engineering Lab" on the boards is written as **Thermal Engineering Lab**.
- Distances are not to scale in metres — the boards have no scale — so no walking times are shown.
