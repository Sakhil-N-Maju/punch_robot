"""Pure geometry for the sprite face: RenderParams -> where each piece of
Emo's artwork goes on a `width` x `height` panel.

The sibling of layout.py. layout.py computes a face drawn from primitives;
this one computes placements for pre-rendered parts. Both are pure
arithmetic with no pygame import, for the same reason: this is the part
worth testing, and the blitting on top of it is plumbing.

Three things this module exists to get right:

**The art's proportions win, not the code's.** layout.py has its own
opinions (eyes at ±22% of width, and so on) which were invented before
there was any art. Here the anchors come from the artwork itself, via
anchors.json, so the face keeps the spacing and sizing Emo drew. The code
contributes only the motion.

**The art's canvas is not the panel, but its margins are still design.**
The renders are 2.00:1; the panel is 10"x6", i.e. 1.67:1. Two wrong
answers here, both tried: letterboxing leaves black bars, and fitting the
face's *bounding box* to the panel throws the composition away -- it
scaled the eyes to 54% of panel height when Emo drew them at 37%, because
her canvas has deep empty margins that a bounding box discards. So: scale
so the canvas COVERS the panel (the overflow is empty margin and gets
cropped, ~9% a side, all of it black), clamped so the face can't be pushed
off a panel with a very different aspect.

**Gaze moves the face in layers, not as one rigid block.** See _LAYERS.
"""

import json
import math
import os
from dataclasses import dataclass

from layout import BG_COLOR, EXPRESSION_STYLE, EXPRESSION_STYLE_DEFAULT

# Ceiling on how much of the panel the face's bounding box may fill. Only
# bites on a panel whose aspect is far from the art's; it stops the cover
# fit from pushing an eye off the edge, and leaves room for gaze and glow.
_MAX_CONTENT_WIDTH_FRAC = 0.94
_MAX_CONTENT_HEIGHT_FRAC = 0.94

# --- gaze, in layers -------------------------------------------------------
# The white dot looks first: it rests in the middle of the ring and moves
# inside it toward the visitor (params.eye_x/y). The whole eye follows a
# moment later (params.head_x/y), with the brows coming part of the way and
# the mouth barely moving.
#
# Multipliers are of _GAZE_RANGE_FRAC, which is the eye's own travel.
_GAZE_RANGE_FRAC = 0.07      # eye travel, as a fraction of panel width/height
# How far the dot moves off centre, as a fraction of the eye sprite's width
# (which includes the glow). Larger would run into the ring.
_PUPIL_TRAVEL_FRAC = 0.19
_LAYERS = {
    "eye": 1.00,
    "brow": 0.45,
    "mouth": 0.15,
}

# Below this openness the eye is drawn with Emo's closed-eye art instead of
# the ring squashed flat -- a ring does not blink, it collapses into an
# outline with a hole in it.
_CLOSED_BELOW = 0.35
# Between _CLOSED_BELOW and 1.0 the open eye squashes, but never below this,
# so the hand-off to the closed sprite isn't a visible pop.
_MIN_OPEN_SQUASH = 0.62
# Emo drew the brows ~4.4% of canvas height lower in closed_eyes.png than in
# the open renders. Matching that as the blink lowers them keeps her
# reading of a blink rather than inventing one.
_BROW_BLINK_DROP_FRAC = 0.044

# layout.EXPRESSION_STYLE dims idle brows to alpha 105, which suits a face
# drawn from primitives but visibly washes out Emo's artwork -- she asked
# for her colour left alone, and a half-transparent brow is a colour change
# in everything but name. Remapped into a narrow band so expression still
# reads a little in the brows, without fading her art.
_BROW_ALPHA_RANGE = (200, 255)
_BROW_ALPHA_SOURCE = (105, 215)   # the min/max layout.py uses

_MOUTH_FOR_SHAPE = {
    "neutral": "mouth_neutral",
    "smile": "mouth_smile",
    "big_smile": "mouth_big_smile",
}


@dataclass(frozen=True)
class Atlas:
    """What tools/slice_base_face.py wrote out about the artwork."""
    canvas: tuple           # (w, h) of the renders the parts were cut from
    parts: dict             # name -> {anchor_x, anchor_y, width_px, height_px, source}
    tinted: bool = False    # per-expression recoloured copies exist
    placeholders: tuple = ()

    @property
    def content_box(self):
        """Bounding box of every part, in canvas pixels."""
        xs0, ys0, xs1, ys1 = [], [], [], []
        for spec in self.parts.values():
            cx, cy = spec["anchor_x"] * self.canvas[0], spec["anchor_y"] * self.canvas[1]
            xs0.append(cx - spec["width_px"] / 2.0)
            xs1.append(cx + spec["width_px"] / 2.0)
            ys0.append(cy - spec["height_px"] / 2.0)
            ys1.append(cy + spec["height_px"] / 2.0)
        return (min(xs0), min(ys0), max(xs1), max(ys1))

    @property
    def content_size(self):
        x0, y0, x1, y1 = self.content_box
        return (x1 - x0, y1 - y0)


@dataclass(frozen=True)
class Placement:
    part: str        # asset base name, e.g. "eye_left"
    tint: str        # expression key -- picks the pre-tinted variant, if any
    cx: int
    cy: int
    width: int
    height: int
    rotation: float = 0.0   # degrees, pygame convention (+ = anticlockwise)
    alpha: int = 255


@dataclass(frozen=True)
class SpriteFrame:
    bg_color: tuple
    placements: tuple
    camera_dot: tuple = None


def load_atlas(assets_dir):
    with open(os.path.join(assets_dir, "anchors.json"), encoding="utf-8") as fh:
        meta = json.load(fh)
    return Atlas(canvas=tuple(meta["canvas"]), parts=meta["parts"],
                  tinted=bool(meta.get("tinted")),
                  placeholders=tuple(meta.get("placeholders", ())))


def compute_sprite_frame(params, width, height, atlas):
    """RenderParams -> SpriteFrame for this panel size."""
    src_w, src_h = atlas.canvas
    content_w, content_h = atlas.content_size

    scale = min(
        max(width / src_w, height / src_h),                       # cover the panel
        width * _MAX_CONTENT_WIDTH_FRAC / content_w,              # ...but keep the face on it
        height * _MAX_CONTENT_HEIGHT_FRAC / content_h,
    )

    style = EXPRESSION_STYLE.get(params.expression, EXPRESSION_STYLE_DEFAULT)
    # With tints off (the default -- Emo's colour is left alone) every state
    # wears the cyan she drew, and this is ignored by the renderer.
    tint = params.expression if params.expression in EXPRESSION_STYLE else "idle"

    gaze_dx = params.head_x * width * _GAZE_RANGE_FRAC
    gaze_dy = params.head_y * height * _GAZE_RANGE_FRAC
    breathing_dy = params.breathing_offset * height
    closed = 1.0 - min(1.0, max(0.0, params.eye_openness))
    brow_dy = -height * style["brow_lift"] + height * _BROW_BLINK_DROP_FRAC * closed
    # brow_tilt is "fraction of the brow's length that the outer end rises"
    # (layout.py's convention), which is a slope -- so the rotation is its
    # arctangent, not the number itself.
    tilt_deg = math.degrees(math.atan(style["brow_tilt"]))

    lo_in, hi_in = _BROW_ALPHA_SOURCE
    lo_out, hi_out = _BROW_ALPHA_RANGE
    t = (style["brow_alpha"] - lo_in) / float(hi_in - lo_in)
    brow_alpha = int(round(lo_out + (hi_out - lo_out) * min(1.0, max(0.0, t))))

    def place(part, layer, dy=0.0, scale_y=1.0, rotation=0.0, alpha=255):
        spec = atlas.parts[part]
        follow = _LAYERS[layer]
        return Placement(
            part=part, tint=tint,
            # Anchored to the CANVAS centre, not the face's bounding-box
            # centre: the margins Emo left are part of the composition.
            cx=int(round(width / 2.0 + (spec["anchor_x"] - 0.5) * src_w * scale + gaze_dx * follow)),
            cy=int(round(height / 2.0 + (spec["anchor_y"] - 0.5) * src_h * scale
                          + gaze_dy * follow + dy + breathing_dy)),
            width=max(1, int(round(spec["width_px"] * scale))),
            height=max(1, int(round(spec["height_px"] * scale * scale_y))),
            rotation=rotation, alpha=alpha,
        )

    def pupil(side, scale_y):
        eye = place("eye_" + side, "eye", scale_y=scale_y)
        spec = atlas.parts["pupil_" + side]
        # Keep the dot's whole offset inside a circle, so diagonals don't
        # push it into the ring.
        length = max(1.0, math.hypot(params.eye_x, params.eye_y))
        # At rest the dot sits where the artwork has it (upper left).
        ring = atlas.parts["eye_" + side]
        rest_x = (spec["anchor_x"] - ring["anchor_x"]) * src_w * scale
        rest_y = (spec["anchor_y"] - ring["anchor_y"]) * src_h * scale
        a = params.attention
        travel = eye.width * _PUPIL_TRAVEL_FRAC / length
        return Placement(
            part="pupil_" + side, tint=tint,
            cx=int(round(eye.cx + (1.0 - a) * rest_x + a * params.eye_x * travel)),
            cy=int(round(eye.cy + ((1.0 - a) * rest_y + a * params.eye_y * travel) * scale_y)),
            width=max(1, int(round(spec["width_px"] * scale))),
            height=max(1, int(round(spec["height_px"] * scale * scale_y))))

    placements = [
        # Brows first so a raised brow tucks behind the eye's glow rather
        # than sitting on top of it.
        place("brow_left", "brow", dy=brow_dy, rotation=-tilt_deg, alpha=brow_alpha),
        place("brow_right", "brow", dy=brow_dy, rotation=tilt_deg, alpha=brow_alpha),
    ]
    if params.eye_openness < _CLOSED_BELOW:
        placements += [place("eye_closed_left", "eye"), place("eye_closed_right", "eye")]
    else:
        squash = _MIN_OPEN_SQUASH + (1.0 - _MIN_OPEN_SQUASH) * (
            (params.eye_openness - _CLOSED_BELOW) / (1.0 - _CLOSED_BELOW))
        placements += [
            place("eye_left", "eye", scale_y=squash),
            place("eye_right", "eye", scale_y=squash),
            # The white dot, on top of the ring.
            pupil("left", squash),
            pupil("right", squash),
        ]
    shape, mouth_height = params.mouth, 1.0
    if shape == "talk":
        # One shape for the whole sentence, the big-smile art, opened as far
        # as the voice is loud (in steps, so the renderer's cache stays
        # small). Swapping to another mouth in the quiet gaps flickers.
        shape = "big_smile"
        mouth_height = 0.22 + 0.78 * round(params.mouth_open * 5) / 5
    placements.append(place(_MOUTH_FOR_SHAPE.get(shape, "mouth_neutral"), "mouth",
                            scale_y=mouth_height))

    camera_dot = None
    if params.camera_active:
        r = max(2, int(min(width, height) * 0.012))
        camera_dot = (int(width * 0.04) + r, int(height * 0.04) + r, r, (34, 197, 94))

    return SpriteFrame(bg_color=BG_COLOR, placements=tuple(placements), camera_dot=camera_dot)
