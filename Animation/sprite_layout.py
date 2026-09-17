"""Pure geometry for the sprite face: RenderParams -> where each piece of
Emo's artwork goes on a `width` x `height` panel.

The sibling of layout.py. layout.py computes a face drawn from primitives;
this one computes placements for pre-rendered parts. Both are pure
arithmetic with no pygame import, for the same reason: this is the part
worth testing, and the blitting on top of it is plumbing.

Two things this module exists to get right:

**The art's proportions win, not the code's.** layout.py has its own
opinions (eyes at ±22% of width, and so on) which were invented before
there was any art. Here the anchors come from the artwork itself, via
anchors.json, so the face on the panel keeps the spacing and sizing Emo
drew. The code contributes only the motion.

**The art's canvas is not the panel, but its margins are still design.**
The base render is 2.00:1; the panel is 10"x6", i.e. 1.67:1. Two wrong
answers here, both tried: letterboxing the canvas leaves black bars, and
fitting the face's *bounding box* to the panel throws the composition away
-- it scaled the eyes to 54% of panel height when Emo drew them at 37%,
because her canvas has deep empty margins that the bounding box discards.

So: scale so the canvas COVERS the panel (the overflow is empty margin,
and gets cropped), then clamp that down if it would push the face's
bounding box past the panel edge. On a 2.00:1 canvas and a 1.67:1 panel
that crops ~9% off each side, all of it black, and the face keeps exactly
the proportions it was drawn with.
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

_GAZE_RANGE_FRAC = 0.06      # same budget as layout.py, for consistency
_BROW_GAZE_FOLLOW = 0.55     # brows track the gaze less than the eyes do
_BLINK_FLOOR = 0.05          # a shut eye is a sliver, never zero-height
_MOUTH_FOR_SHAPE = {
    "neutral": "mouth_neutral",
    "smile": "mouth_smile",
    "big_smile": "mouth_big_smile",
}


@dataclass(frozen=True)
class Atlas:
    """What tools/slice_base_face.py wrote out about the artwork."""
    source_size: tuple      # (w, h) of the render the parts were cut from
    content_box: tuple      # (x0, y0, x1, y1) of the face within it
    parts: dict             # name -> {anchor_x, anchor_y, width_px, height_px}
    placeholders: tuple     # part names that are stand-ins, not real art

    @property
    def content_size(self):
        x0, y0, x1, y1 = self.content_box
        return (x1 - x0, y1 - y0)

    @property
    def content_center(self):
        x0, y0, x1, y1 = self.content_box
        return ((x0 + x1) / 2.0, (y0 + y1) / 2.0)


@dataclass(frozen=True)
class Placement:
    part: str        # asset base name, e.g. "eye_left"
    tint: str        # expression key -- picks the pre-tinted variant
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
    return Atlas(source_size=tuple(meta["source_size"]),
                  content_box=tuple(meta["content_box"]),
                  parts=meta["parts"],
                  placeholders=tuple(meta.get("placeholders", ())))


def compute_sprite_frame(params, width, height, atlas):
    """RenderParams -> SpriteFrame for this panel size."""
    src_w, src_h = atlas.source_size
    content_w, content_h = atlas.content_size

    scale = min(
        max(width / src_w, height / src_h),                       # cover the panel
        width * _MAX_CONTENT_WIDTH_FRAC / content_w,              # ...but keep the face on it
        height * _MAX_CONTENT_HEIGHT_FRAC / content_h,
    )

    style = EXPRESSION_STYLE.get(params.expression, EXPRESSION_STYLE_DEFAULT)
    tint = params.expression if params.expression in EXPRESSION_STYLE else "idle"

    gaze_dx = params.eye_x * width * _GAZE_RANGE_FRAC
    gaze_dy = params.eye_y * height * _GAZE_RANGE_FRAC
    breathing_dy = params.breathing_offset * height
    brow_lift = height * style["brow_lift"]
    # brow_tilt is "fraction of the brow's length that the outer end
    # rises" (layout.py's convention), which is a slope -- so the rotation
    # is its arctangent, not the number itself.
    tilt_deg = math.degrees(math.atan(style["brow_tilt"]))

    def place(part, dx=0.0, dy=0.0, scale_x=1.0, scale_y=1.0, rotation=0.0, alpha=255):
        spec = atlas.parts[part]
        return Placement(
            part=part, tint=tint,
            # Anchored to the CANVAS centre, not the face's bounding-box
            # centre: the margins Emo left are part of the composition.
            cx=int(round(width / 2.0 + (spec["anchor_x"] - 0.5) * src_w * scale + dx)),
            cy=int(round(height / 2.0 + (spec["anchor_y"] - 0.5) * src_h * scale + dy + breathing_dy)),
            width=max(1, int(round(spec["width_px"] * scale * scale_x))),
            height=max(1, int(round(spec["height_px"] * scale * scale_y))),
            rotation=rotation, alpha=alpha,
        )

    openness = max(_BLINK_FLOOR, params.eye_openness)
    placements = [
        # Brows first so a raised brow tucks behind the eye's glow rather
        # than sitting on top of it.
        place("brow_left", dx=gaze_dx * _BROW_GAZE_FOLLOW, dy=gaze_dy * _BROW_GAZE_FOLLOW - brow_lift,
              rotation=-tilt_deg, alpha=style["brow_alpha"]),
        place("brow_right", dx=gaze_dx * _BROW_GAZE_FOLLOW, dy=gaze_dy * _BROW_GAZE_FOLLOW - brow_lift,
              rotation=tilt_deg, alpha=style["brow_alpha"]),
        place("eye_left", dx=gaze_dx, dy=gaze_dy, scale_y=openness),
        place("eye_right", dx=gaze_dx, dy=gaze_dy, scale_y=openness),
        place(_MOUTH_FOR_SHAPE.get(params.mouth, "mouth_neutral")),
    ]

    camera_dot = None
    if params.camera_active:
        r = max(2, int(min(width, height) * 0.012))
        camera_dot = (int(width * 0.04) + r, int(height * 0.04) + r, r, (34, 197, 94))

    return SpriteFrame(bg_color=BG_COLOR, placements=tuple(placements), camera_dot=camera_dot)
