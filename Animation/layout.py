"""Pure geometry: RenderParams -> pixel coordinates for a `width` x
`height` screen. No pygame import here on purpose -- this is the part of
"draw a face" worth unit-testing (see tests/test_layout.py); the actual
`pygame.draw.*` calls in renderer_pygame.py are plumbing on top of this
and are not independently tested (see README "What could not be verified
here").

Colors follow punch-kiosk's existing brand palette (tokens.css) so the
face LCD and the body touchscreen read as one product, not two different
apps bolted together.

2026-09-17 detail pass: the face was two flat ellipses and a hairline
mouth. Added, all as *additional* fields with defaults that reproduce the
old geometry when ignored (so every prior test still pins the same
numbers):

  * rounded-rectangle eyes instead of bare ellipses (`corner_radius`)
  * two specular highlights per eye, with a little gaze parallax
  * a glass "sheen" band across the upper eye
  * a soft glow/bloom around each eye, brighter as Punch pays attention
  * eyebrows -- the single biggest readability win per pixel spent
  * cheek warmth patches during a greeting
  * a background gradient + vignette instead of flat near-black
  * a deeper, thicker, rounder mouth with more sample points

Everything here is still pure arithmetic returning plain tuples: no
surfaces, no alpha compositing, no pygame. Colors carrying transparency
are 4-tuples (r, g, b, a); the renderer decides how to blend them.
"""

import math
from dataclasses import dataclass

# Same turquoise family as punch-kiosk/src/styles/tokens.css.
BG_COLOR = (10, 14, 20)            # near-black, cool -- a "screen", not a printed face
BG_TOP = (16, 23, 32)              # gradient top: very slightly lifted
BG_BOTTOM = (6, 9, 14)             # gradient bottom: deeper than the old flat fill
EYE_IDLE = (45, 212, 191)          # #2DD4BF -- kiosk's brand turquoise, dimmed via alpha below
EYE_ATTENTIVE = (20, 184, 166)     # #14B8A6 -- kiosk's active-state teal
EYE_GREETING_KNOWN = (251, 191, 36)  # #FBBF24 -- warm gold, "I recognize you"
EYE_GREETING_UNKNOWN = (20, 184, 166)  # same as attentive -- warm via the smile, not a color change
MOUTH_COLOR = (236, 254, 255)      # not pure white: the same faintly cyan
                                    # off-white as the eye highlights, so the
                                    # mouth belongs to the same light
HIGHLIGHT_COLOR = (236, 254, 255)  # near-white, very slightly cyan -- a reflected highlight,
                                    # not a second light source

EXPRESSION_EYE_COLOR = {
    "idle": EYE_IDLE,
    "attentive": EYE_ATTENTIVE,
    "greeting_known": EYE_GREETING_KNOWN,
    "greeting_unknown": EYE_GREETING_UNKNOWN,
}

# Per-expression styling of everything that is NOT the eye color: how high
# the brows sit, how hard the eyes glow, whether the cheeks warm up. This
# is the table to edit to re-tune the face's "mood" -- the geometry below
# reads from it and nothing else hardcodes an expression name.
#
#   brow_lift   fraction of screen height the brows rise above resting
#   brow_tilt   fraction of brow length the OUTER end rises (positive =
#               friendly/open; negative would read as angry, so don't)
#   brow_alpha  0-255; idle brows are deliberately faint, a greeting's are
#               nearly solid
#   glow        multiplier on the eye's bloom radius/alpha
#   cheek_alpha 0-255 on the warmth patches under the eyes; 0 = absent
EXPRESSION_STYLE = {
    "idle": dict(brow_lift=0.000, brow_tilt=0.00, brow_alpha=105, glow=0.55, cheek_alpha=0),
    "attentive": dict(brow_lift=0.015, brow_tilt=0.05, brow_alpha=165, glow=0.90, cheek_alpha=0),
    "greeting_unknown": dict(brow_lift=0.030, brow_tilt=0.10, brow_alpha=200, glow=1.05, cheek_alpha=58),
    "greeting_known": dict(brow_lift=0.036, brow_tilt=0.12, brow_alpha=215, glow=1.20, cheek_alpha=80),
}
EXPRESSION_STYLE_DEFAULT = EXPRESSION_STYLE["idle"]


@dataclass(frozen=True)
class GlowSpec:
    """The eye's bloom: its own shape grown by `expand` pixels, blurred,
    at peak `alpha`, drawn behind the eye.

    This started as a stack of concentric flat rings, which is what you
    reach for when there's no GPU (Architecture §3). It looked like onion
    rings -- uniform-alpha shapes stacked never reads as a falloff, however
    many you use. The renderer blurs a single sprite instead and caches it,
    which is both smoother and cheaper."""
    expand: int
    alpha: int


@dataclass(frozen=True)
class HighlightSpec:
    cx: int
    cy: int
    radius: int
    color: tuple  # RGBA


@dataclass(frozen=True)
class SheenSpec:
    """A soft band across the upper part of the eye -- reads as glass over
    a lit panel. Rounded rect, same corner treatment as the eye."""
    x: int
    y: int
    width: int
    height: int
    radius: int
    color: tuple  # RGBA


@dataclass(frozen=True)
class RimSpec:
    """A lighter outline hugging the eye's edge. Without it the eye is a
    flat block of color; with it the shape has an edge and reads as a lit
    panel sitting in the face."""
    thickness: int
    color: tuple  # RGBA


@dataclass(frozen=True)
class EyeLayout:
    cx: int
    cy: int
    half_width: int
    half_height: int   # scaled by eye_openness -- this is what "closes" the eye
    color: tuple
    # --- detail pass; renderers that ignore these draw the old flat ellipse ---
    corner_radius: int = 0            # 0 = ellipse, >0 = rounded rectangle
    glow: object = None               # GlowSpec | None
    highlights: tuple = ()            # tuple[HighlightSpec]
    sheen: object = None              # SheenSpec | None
    rim: object = None                # RimSpec | None


@dataclass(frozen=True)
class BrowLayout:
    points: tuple  # polyline, outer end -> inner end
    width: int
    color: tuple  # RGBA


@dataclass(frozen=True)
class CheekLayout:
    x: int
    y: int
    width: int
    height: int
    radius: int
    color: tuple  # RGBA


@dataclass(frozen=True)
class MouthLayout:
    points: tuple  # sequence of (x, y) for a polyline/polygon
    color: tuple
    width: int
    cap_radius: int = 0  # >0: renderer rounds the stroke ends and joints


@dataclass(frozen=True)
class FrameLayout:
    bg_color: tuple
    left_eye: EyeLayout
    right_eye: EyeLayout
    mouth: MouthLayout
    camera_dot: tuple  # (x, y, radius, color) or None if not camera_active
    # --- detail pass ---
    bg_gradient: tuple = ()      # ((r,g,b) top, (r,g,b) bottom); () = flat bg_color
    vignette_alpha: int = 0      # 0 = none; darkening at the panel's edges
    brows: tuple = ()            # (left, right) BrowLayout
    cheeks: tuple = ()           # (left, right) CheekLayout, or () when not greeting


# Fractions of screen size -- keeps the face proportional across whatever
# the real LCD's resolution turns out to be (see config.py's screen_width/
# height caveat).
_EYE_SPACING_FRAC = 0.22     # half-distance between eye centers, of width
_EYE_HALF_WIDTH_FRAC = 0.095
_EYE_HALF_HEIGHT_FRAC = 0.16
_EYE_CORNER_FRAC = 0.62      # of the eye's smaller half-dimension
_GAZE_RANGE_FRAC = 0.06      # how far eyes can shift off-center, of width/height
_MOUTH_WIDTH_FRAC = 0.17
_MOUTH_Y_FRAC = 0.24         # below vertical center
_MIN_EYE_HALF_HEIGHT_PX = 3  # never fully zero -- a closed eye is a thin line, not invisible

# Detail-pass tuning. Grouped here rather than inline so the whole look can
# be retuned without reading the geometry.
_GLOW_EXPAND_FRAC = 0.72     # bloom radius around the eye, of half_width
_GLOW_ALPHA = 135            # peak alpha at the eye's edge, before the style multiplier
_RIM_THICKNESS_FRAC = 0.055              # of eye half_height
_RIM_LIGHTEN = 0.45                      # how far the rim blends toward white
_RIM_ALPHA = 95
_HIGHLIGHT_MAIN = (-0.40, -0.44, 0.23)   # (x, y as frac of half w/h; radius as frac of half_width)
_HIGHLIGHT_SECOND = (0.44, 0.40, 0.115)
_HIGHLIGHT_PARALLAX = 0.10               # how much highlights lag the gaze, frac of half_width
_HIGHLIGHT_FADE_BELOW = 0.45             # eye_openness under which highlights disappear
_SHEEN_ALPHA = 26
_BROW_LENGTH_FRAC = 1.05                 # of eye width (2 * half_width)
_BROW_THICKNESS_FRAC = 0.020             # of screen height
_BROW_GAP_FRAC = 0.090                   # brow's resting distance above the eye, of height
_BROW_BLINK_DROP_FRAC = 0.012            # brows dip a little while the eye is shut
_BROW_ARCH_FRAC = 0.085                  # middle of the brow rises this much, of its length
_BROW_SAMPLES = 5                        # a straight brow reads as a drawn-on dash
_CHEEK_WIDTH_FRAC = 1.45                 # of eye half_width
_CHEEK_HEIGHT_FRAC = 0.32                # of eye half_height
_CHEEK_DROP_FRAC = 1.62                  # below eye center, of eye half_height
# Neutral shouldn't be as wide as a grin -- a full-width flat line reads as
# a dash floating under the face rather than a closed mouth.
_MOUTH_SPAN = {"neutral": 0.62, "smile": 0.85, "big_smile": 1.0}
_VIGNETTE_ALPHA = 85
_MOUTH_SAMPLES = 9           # was 5 -- a visible polyline kink at big_smile
_MOUTH_DEPTH_FRAC = 0.05     # vertical scale of the smile cup, of height


def _clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def _blend(c1, c2, t):
    """Linear RGB blend, t=0 -> c1, t=1 -> c2. Used to sit the brows a
    shade back from the eyes so they support the expression instead of
    competing with it."""
    return tuple(int(round(a + (b - a) * t)) for a, b in zip(c1[:3], c2[:3]))


def _eye_details(cx, cy, half_w, half_h, color, openness, style):
    """Everything drawn on/around one eye that isn't the eye's own body."""
    glow_scale = style["glow"]
    glow = GlowSpec(expand=max(1, int(half_w * _GLOW_EXPAND_FRAC * glow_scale)),
                     alpha=max(1, min(255, int(_GLOW_ALPHA * glow_scale))))

    highlights = ()
    if openness >= _HIGHLIGHT_FADE_BELOW:
        # Highlights are a *reflection*, so they shouldn't ride the eye
        # rigidly. The caller passes a `cx` already nudged against the gaze
        # direction (see `parallax` in compute_frame), which sells the eye
        # as a curved surface rather than a sticker.
        highlights = tuple(
            HighlightSpec(cx=int(cx + half_w * fx), cy=int(cy + half_h * fy),
                           radius=max(1, int(half_w * fr)),
                           color=HIGHLIGHT_COLOR + (alpha,))
            for (fx, fy, fr), alpha in ((_HIGHLIGHT_MAIN, 235), (_HIGHLIGHT_SECOND, 120))
        )

    sheen = None
    if openness > 0.6:
        sheen_h = max(1, int(half_h * 0.42))
        sheen = SheenSpec(
            x=int(cx - half_w * 0.72), y=int(cy - half_h * 0.78),
            width=max(1, int(half_w * 1.44)), height=sheen_h,
            radius=max(1, int(sheen_h * 0.5)),
            color=(255, 255, 255, _SHEEN_ALPHA),
        )

    rim = RimSpec(thickness=max(1, int(half_h * _RIM_THICKNESS_FRAC)),
                   color=_blend(color, (255, 255, 255), _RIM_LIGHTEN) + (_RIM_ALPHA,))
    return glow, highlights, sheen, rim


def _brow(outer_x, inner_x, y, thickness, tilt, color):
    """One brow as a gently arched polyline, sampled outer end -> inner
    end. `tilt` raises the OUTER end and `_BROW_ARCH_FRAC` lifts the
    middle; the caller passes the two x's in outer->inner order so left and
    right mirror without a sign flip here.

    Arched rather than straight because a straight segment reads as a dash
    stuck above the eye, and because the arch is what carries "friendly"
    when the brows rise for a greeting."""
    length = abs(inner_x - outer_x)
    tilt_dy = tilt * length / 2.0
    arch = _BROW_ARCH_FRAC * length
    points = []
    for i in range(_BROW_SAMPLES):
        t = -1.0 + 2.0 * i / (_BROW_SAMPLES - 1)   # -1 at the outer end
        x = outer_x + (inner_x - outer_x) * (t + 1.0) / 2.0
        points.append((int(x), int(y + tilt_dy * t - arch * (1 - t * t))))
    return BrowLayout(points=tuple(points), width=max(1, int(thickness)), color=color)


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

    style = EXPRESSION_STYLE.get(params.expression, EXPRESSION_STYLE_DEFAULT)
    eye_color = EXPRESSION_EYE_COLOR.get(params.expression, EYE_IDLE)
    half_h = max(_MIN_EYE_HALF_HEIGHT_PX, int(height * _EYE_HALF_HEIGHT_FRAC * params.eye_openness))
    half_w = int(width * _EYE_HALF_WIDTH_FRAC)
    spacing = width * _EYE_SPACING_FRAC
    corner = max(1, int(min(half_w, half_h) * _EYE_CORNER_FRAC))

    left_cx = int(cx - spacing + dx)
    right_cx = int(cx + spacing + dx)
    eye_cy = int(cy + dy + breathing_dy)

    # Highlights lag the gaze slightly (see _eye_details) -- computed here
    # because only this scope knows the gaze.
    parallax = -params.eye_x * half_w * _HIGHLIGHT_PARALLAX

    eyes = []
    for eye_cx in (left_cx, right_cx):
        glow, highlights, sheen, rim = _eye_details(eye_cx + parallax, eye_cy, half_w, half_h,
                                                     eye_color, params.eye_openness, style)
        eyes.append(EyeLayout(cx=eye_cx, cy=eye_cy, half_width=half_w, half_height=half_h,
                               color=eye_color, corner_radius=corner, glow=glow,
                               highlights=highlights, sheen=sheen, rim=rim))
    left_eye, right_eye = eyes

    # --- brows -----------------------------------------------------------
    # Resting height is measured from the FULLY OPEN eye, not the current
    # one: otherwise the brows would slam down onto the eyes every blink.
    open_half_h = max(_MIN_EYE_HALF_HEIGHT_PX, int(height * _EYE_HALF_HEIGHT_FRAC))
    brow_y = (eye_cy - open_half_h - height * _BROW_GAP_FRAC
              - height * style["brow_lift"]
              + height * _BROW_BLINK_DROP_FRAC * (1.0 - params.eye_openness))
    brow_half_len = half_w * _BROW_LENGTH_FRAC
    brow_color = _blend(eye_color, BG_TOP, 0.30) + (style["brow_alpha"],)
    brow_thickness = height * _BROW_THICKNESS_FRAC
    brows = (
        _brow(left_cx - brow_half_len, left_cx + brow_half_len, brow_y,
              brow_thickness, style["brow_tilt"], brow_color),
        _brow(right_cx + brow_half_len, right_cx - brow_half_len, brow_y,
              brow_thickness, style["brow_tilt"], brow_color),
    )

    # --- cheeks ----------------------------------------------------------
    cheeks = ()
    if style["cheek_alpha"] > 0:
        ch_w = max(1, int(half_w * _CHEEK_WIDTH_FRAC))
        ch_h = max(1, int(open_half_h * _CHEEK_HEIGHT_FRAC))
        ch_y = int(eye_cy + open_half_h * _CHEEK_DROP_FRAC)
        cheek_color = eye_color + (style["cheek_alpha"],)
        cheeks = tuple(
            CheekLayout(x=int(ex - ch_w / 2), y=ch_y, width=ch_w, height=ch_h,
                         radius=max(1, ch_h // 2), color=cheek_color)
            for ex in (left_cx, right_cx)
        )

    # --- mouth -----------------------------------------------------------
    mouth_cx, mouth_cy = cx, cy + height * _MOUTH_Y_FRAC + breathing_dy
    mouth_half_w = width * _MOUTH_WIDTH_FRAC * _MOUTH_SPAN.get(params.mouth, 1.0)
    # Was 0.3 / 0.55: at 800x480 that put ~7px of sag in a "smile", which
    # reads as a flat line once the face is moving. Deepened, and the
    # stroke now scales with the panel instead of being 3px forever.
    if params.mouth == "big_smile":
        curve, stroke = 1.25, height * 0.019
    elif params.mouth == "smile":
        curve, stroke = 0.75, height * 0.015
    else:  # "neutral"
        curve, stroke = 0.0, height * 0.012
    # A shallow quadratic cup sampled at _MOUTH_SAMPLES points -- enough to
    # read as a smile at small sizes without needing a bezier/arc
    # dependency. A smile is a "cup" (like unicode U+2323 SMILE, "⌣"): the
    # middle of the mouth sits LOWER (larger y, screen coords) than the
    # corners, not higher -- +curve here, not -curve.
    ts = tuple(-1.0 + 2.0 * i / (_MOUTH_SAMPLES - 1) for i in range(_MOUTH_SAMPLES))
    points = tuple(
        (mouth_cx + t * mouth_half_w,
         mouth_cy + curve * height * _MOUTH_DEPTH_FRAC * (1 - (t ** 2)))
        for t in ts
    )
    if params.mouth == "talk":
        # An open mouth: a closed ellipse whose height follows mouth_open.
        rx = width * _MOUTH_WIDTH_FRAC * 0.45
        ry = height * (0.012 + 0.055 * params.mouth_open)
        points = tuple(
            (mouth_cx + rx * math.cos(2 * math.pi * i / 24), mouth_cy + ry * math.sin(2 * math.pi * i / 24))
            for i in range(25)
        )
    mouth_w = max(1, int(stroke))
    mouth = MouthLayout(points=points, color=MOUTH_COLOR, width=mouth_w,
                         cap_radius=max(1, mouth_w // 2))

    camera_dot = None
    if params.camera_active:
        r = max(2, int(min(width, height) * 0.012))
        camera_dot = (int(width * 0.04) + r, int(height * 0.04) + r, r, (34, 197, 94))  # small green dot, top-left

    return FrameLayout(bg_color=BG_COLOR, left_eye=left_eye, right_eye=right_eye,
                        mouth=mouth, camera_dot=camera_dot,
                        bg_gradient=(BG_TOP, BG_BOTTOM), vignette_alpha=_VIGNETTE_ALPHA,
                        brows=brows, cheeks=cheeks)
