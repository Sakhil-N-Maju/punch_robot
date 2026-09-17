# Generated face assets — do not hand-edit

Every PNG here is cut by `tools/slice_base_face.py` from the renders in
`../art/`. Editing one directly will be silently overwritten the next time
that tool runs. To change the face, change the art and re-run:

    python3 tools/slice_base_face.py art/

They are committed (rather than generated at deploy time) so the robot needs
only pygame at runtime — the slicer itself needs numpy, scipy and Pillow,
which are dev-machine dependencies, not board ones.

## Emo's colour and glow are untouched

The slicer only *cuts*. It never recolours, re-glows or redraws. The art is
emissive on pure black, which is already premultiplied alpha, so alpha is
recovered from the glow's own falloff and the colour is un-premultiplied
back to exactly what she drew. Composited over the near-black background it
reproduces her render pixel for pixel.

`--tints` would write per-expression recoloured copies (teal / gold), and
the renderer would then use them. It is **off**: with tints off, all four
expression states wear the cyan she drew. The cost is that a recognised
visitor no longer gets gold eyes — that greeting now reads through the
brows and the big smile alone.

## What's here

| part | from | used for |
|---|---|---|
| `eye_left`, `eye_right` | `neutral.png` | the open eye ring |
| `pupil_left`, `pupil_right` | `neutral.png` | the white highlight, moved with parallax |
| `eye_closed_left`, `eye_closed_right` | `closed_eyes.png` | blink |
| `brow_left`, `brow_right` | `neutral.png` | lifted/tilted per expression |
| `mouth_neutral` | `neutral.png` | idle, attentive |
| `mouth_smile` | `base_face.png` | greeting an unknown visitor |
| `mouth_big_smile` | `big_smile.png` | greeting a known visitor |

`anchors.json` records where each part sat on the original canvas. That,
not the code, is what positions the face.

## Note on `closed_eyes.png`

Its brows sit ~40px lower than in the other renders — the slicer warns
about the difference. That is Emo's drawing, not a mistake: brows drop with
a blink. Only the closed eyes are taken from that file, and
`sprite_layout.py` reproduces the brow drop in code (`_BROW_BLINK_DROP_FRAC`)
so it applies to a blink from any expression.
