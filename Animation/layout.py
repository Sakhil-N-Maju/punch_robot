"""Pure geometry: RenderParams -> pixel coordinates for a `width` x
`height` screen. No pygame import here on purpose -- this is the part of
"draw a face" worth unit-testing (see tests/test_layout.py); the actual
`pygame.draw.*` calls in renderer_pygame.py are two lines of plumbing on
top of this and are not independently tested (see README "What could not
be verified here").

Colors follow punch-kiosk's existing brand palette (tokens.css) so the
face LCD and the body touchscreen read as one product, not two different
apps bolted together.
"""

from dataclasses import dataclass

# Same turquoise family as punch-kiosk/src/styles/tokens.css.
BG_COLOR = (10, 14, 20)            # near-black, cool -- a "screen", not a printed face
EYE_IDLE = (45, 212, 191)          # #2DD4BF -- kiosk's brand turquoise, dimmed via alpha below
EYE_ATTENTIVE = (20, 184, 166)     # #14B8A6 -- kiosk's active-state teal
EYE_GREETING_KNOWN = (251, 191, 36)  # #FBBF24 -- warm gold, "I recognize you"
EYE_GREETING_UNKNOWN = (20, 184, 166)  # same as attentive -- warm via the smile, not a color change
MOUTH_COLOR = (255, 255, 255)

_EXPRESSION_EYE_COLOR = {
    "idle": EYE_IDLE,
    "attentive": EYE_ATTENTIVE,
    "greeting_known": EYE_GREETING_KNOWN,
    "greeting_unknown": EYE_GREETING_UNKNOWN,
}


@dataclass(frozen=True)
class EyeLayout:
    cx: int
    cy: int
    half_width: int
    half_height: int   # scaled by eye_openness -- this is what "closes" the eye
    color: tuple


@dataclass(frozen=True)
class MouthLayout:
    points: tuple  # sequence of (x, y) for a polyline/polygon
    color: tuple
    width: int


@dataclass(frozen=True)
class FrameLayout:
    bg_color: tuple
    left_eye: EyeLayout
    right_eye: EyeLayout
    mouth: MouthLayout
    camera_dot: tuple  # (x, y, radius, color) or None if not camera_active


# Fractions of screen size -- keeps the face proportional across whatever
# the real LCD's resolution turns out to be (see config.py's screen_width/
# height caveat).
_EYE_SPACING_FRAC = 0.22     # half-distance between eye centers, of width
_EYE_HALF_WIDTH_FRAC = 0.09
_EYE_HALF_HEIGHT_FRAC = 0.16
_GAZE_RANGE_FRAC = 0.06      # how far eyes can shift off-center, of width/height
_MOUTH_WIDTH_FRAC = 0.16
_MOUTH_Y_FRAC = 0.24         # below vertical center
_MIN_EYE_HALF_HEIGHT_PX = 3  # never fully zero -- a closed eye is a thin line, not invisible


def compute_frame(params, width, height):
    """RenderParams -> FrameLayout, pixel coordinates for this screen."""
    cx, cy = width / 2.0, height / 2.0
    dx = params.eye_x * width * _GAZE_RANGE_FRAC
    dy = params.eye_y * height * _GAZE_RANGE_FRAC
    # "Breathing" sway is its own small vertical offset, applied to eyes
    # AND the mouth together (they move as one face, not independently) --
    # kept separate from gaze's dy so the two don't have to share one
    # amplitude/meaning.
    breathing_dy = params.breathing_offset * height

    eye_color = _EXPRESSION_EYE_COLOR.get(params.expression, EYE_IDLE)
    half_h = max(_MIN_EYE_HALF_HEIGHT_PX, int(height * _EYE_HALF_HEIGHT_FRAC * params.eye_openness))
    half_w = int(width * _EYE_HALF_WIDTH_FRAC)
    spacing = width * _EYE_SPACING_FRAC

    left_eye = EyeLayout(cx=int(cx - spacing + dx), cy=int(cy + dy + breathing_dy), half_width=half_w, half_height=half_h, color=eye_color)
    right_eye = EyeLayout(cx=int(cx + spacing + dx), cy=int(cy + dy + breathing_dy), half_width=half_w, half_height=half_h, color=eye_color)

    mouth_cx, mouth_cy = cx, cy + height * _MOUTH_Y_FRAC + breathing_dy
    mouth_half_w = width * _MOUTH_WIDTH_FRAC
    if params.mouth == "big_smile":
        curve, mouth_w = 0.55, 5
    elif params.mouth == "smile":
        curve, mouth_w = 0.3, 3
    else:  # "neutral"
        curve, mouth_w = 0.0, 3
    # A shallow quadratic-ish curve via 5 points -- enough to read as a
    # smile at small sizes without needing a bezier/arc dependency. A smile
    # is a "cup" (like unicode U+2323 SMILE, "⌣"): the middle of the mouth
    # sits LOWER (larger y, screen coords) than the corners, not higher --
    # +curve here, not -curve.
    points = tuple(
        (mouth_cx + t * mouth_half_w, mouth_cy + curve * height * 0.05 * (1 - (t ** 2)))
        for t in (-1.0, -0.5, 0.0, 0.5, 1.0)
    )
    mouth = MouthLayout(points=points, color=MOUTH_COLOR, width=mouth_w)

    camera_dot = None
    if params.camera_active:
        r = max(2, int(min(width, height) * 0.012))
        camera_dot = (int(width * 0.04) + r, int(height * 0.04) + r, r, (34, 197, 94))  # small green dot, top-left

    return FrameLayout(bg_color=BG_COLOR, left_eye=left_eye, right_eye=right_eye, mouth=mouth, camera_dot=camera_dot)
