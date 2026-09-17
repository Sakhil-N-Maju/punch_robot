# Generated face assets — do not hand-edit

Every PNG here is produced by `tools/slice_base_face.py` from the artwork in
`../art/`. Editing one directly will be silently overwritten the next time
that tool runs. To change the face, change the art and re-run:

    python3 tools/slice_base_face.py art/base_face.png

They are committed (rather than generated at deploy time) so the robot needs
only pygame at runtime — the slicer itself needs numpy, scipy and Pillow,
which are dev-machine dependencies, not board ones.

## What's here

`<part>.png` is the part as drawn; `<part>__<expression>.png` is the same
part pre-tinted for one of the four expression states, so the renderer never
tints anything at runtime. `anchors.json` records where each part sat on the
original canvas — that, not the code, is what positions the face.

## Placeholders — NOT Emo's design

Two mouths are stand-ins, scaled from the one mouth the base render
contains, and they are marked as placeholders in `anchors.json` (the service
prints a warning naming them at startup):

- `mouth_neutral` — her smile flattened to ~30% height
- `mouth_big_smile` — her smile scaled up 1.5x / 1.7x

They exist so all four expression states can be previewed end to end. They
should be replaced with drawn art before anyone judges how the face looks.

## Known gap: there is no closed-eye shape

The eye is a ring. A blink currently squashes that ring vertically, which
collapses it into a flat outline with a visible hole rather than reading as
a closed eye — see the `half_blink` / `idle_blink` stills. A drawn
closed-eye part (an arc) would fix it; the renderer would swap to it below
an openness threshold instead of squashing.
