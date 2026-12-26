"""Draws one FrameLayout (layout.py) to a pygame window/framebuffer.

This is the one file in Animation/ that isn't unit-tested (see README
"What could not be verified here") -- it's a mechanical translation of
already-tested pixel geometry into `pygame.draw.*` calls, and pygame
itself needs a real (or dummy) display driver to import meaningfully.
tools/render_smoke_test.py and tools/face_preview.py exercise it manually.

2026-09-17 detail pass. Two things changed here:

1. **Supersampling.** Everything is drawn to an offscreen canvas at
   `ANIM_SUPERSAMPLE`x the panel size and `smoothscale`d down once per
   frame. pygame has no antialiased fill primitive, so at 1x every eye
   corner, brow and mouth stroke is a visible staircase -- and the face is
   nothing *but* curved edges. 2x costs 4x the fill area plus one scale;
   measure on the real panel before assuming AXON can afford it
   (`ANIM_SUPERSAMPLE=1` turns it off and looks like the old build).

2. **Alpha compositing.** Glow, sheen, highlights, brows and cheeks all
   carry alpha, which `pygame.draw.*` ignores when drawing straight to an
   opaque surface. Each is drawn on a small SRCALPHA scratch surface and
   blitted. Scratch surfaces are allocated per shape, per frame -- fine at
   60fps for ~12 small shapes, but this is the first thing to pool if the
   frame budget gets tight.

The background gradient and vignette are built once and cached: they only
depend on panel size and the palette, neither of which changes at runtime.
"""

from collections import OrderedDict

import pygame

from layout import compute_frame


def _rounded_rect(surface, color, rect, radius):
    """Rounded rect that degrades to an ellipse when the radius would
    exceed the shape (a nearly-shut eye), because pygame refuses a
    border_radius larger than half the smaller side."""
    w, h = rect[2], rect[3]
    if w <= 0 or h <= 0:
        return
    r = max(0, min(int(radius), w // 2, h // 2))
    pygame.draw.rect(surface, color, rect, border_radius=r)


def _blurred(surface, factor=9):
    """Cheap box-ish blur: scale down hard, scale back up. `smoothscale` is
    a bilinear filter, so down-then-up averages neighbourhoods -- which is
    all a bloom needs, and it costs one pair of scales on a small surface
    instead of a convolution per pixel."""
    w, h = surface.get_size()
    small = pygame.transform.smoothscale(surface, (max(1, w // factor), max(1, h // factor)))
    return pygame.transform.smoothscale(small, (w, h))


def _blit_alpha_shape(target, rect, draw_fn, scratch_pool=None):
    """Run `draw_fn(surface)` on a transparent scratch surface the size of
    `rect`, then blit it at rect's origin. Reuses pooled SRCALPHA surfaces when
    available so 60fps rendering avoids repeated allocations."""
    x, y, w, h = rect
    if w <= 0 or h <= 0:
        return
    key = (w, h)
    if scratch_pool is not None:
        scratch = scratch_pool.get(key)
        if scratch is None:
            if len(scratch_pool) >= 24:
                scratch_pool.popitem(last=False)
            scratch = pygame.Surface(key, pygame.SRCALPHA)
            scratch_pool[key] = scratch
        else:
            scratch_pool.move_to_end(key)
            scratch.fill((0, 0, 0, 0))
    else:
        scratch = pygame.Surface(key, pygame.SRCALPHA)
    draw_fn(scratch)
    target.blit(scratch, (x, y))


class PygameRenderer:
    def __init__(self, config):
        pygame.init()
        pygame.mouse.set_visible(False)
        flags = pygame.FULLSCREEN if config.fullscreen else 0
        self.screen = pygame.display.set_mode((config.screen_width, config.screen_height), flags)
        pygame.display.set_caption("Punch — face")
        self._width = config.screen_width
        self._height = config.screen_height

        self._ss = max(1, int(getattr(config, "supersample", 2)))
        self._cw, self._ch = self._width * self._ss, self._height * self._ss
        # At 1x the canvas IS the screen -- no copy, byte-for-byte the old
        # behavior of this file.
        self._canvas = self.screen if self._ss == 1 else pygame.Surface((self._cw, self._ch))
        self._detail = bool(getattr(config, "detail", True))
        self._bg_cache = None      # (key, Surface)
        self._vignette_cache = None
        # Blurred sprites keyed by shape+color+alpha. state.py's blink is
        # binary, so in practice this holds two sizes per expression color
        # -- but face_preview.py can feed continuous openness, so the cache
        # is bounded rather than trusted to stay small.
        self._blur_cache = OrderedDict()
        self._scratch_pool = OrderedDict()

    def _blur_sprite(self, key, width, height, draw_fn, alpha):
        """A blurred, alpha-scaled sprite, built once per distinct key."""
        cached = self._blur_cache.get(key)
        if cached is None:
            if len(self._blur_cache) >= 96:
                self._blur_cache.popitem(last=False)
            surface = pygame.Surface((max(1, width), max(1, height)), pygame.SRCALPHA)
            draw_fn(surface)
            surface = _blurred(surface)
            # Uniformly scale the blurred shape's alpha to the peak we want.
            surface.fill((255, 255, 255, alpha), special_flags=pygame.BLEND_RGBA_MULT)
            self._blur_cache[key] = surface
            cached = surface
        else:
            self._blur_cache.move_to_end(key)
        return cached

    # -- cached, size-invariant layers ------------------------------------

    def _background(self, frame):
        if not frame.bg_gradient or not self._detail:
            self._canvas.fill(frame.bg_color)
            return
        key = (frame.bg_gradient, self._cw, self._ch)
        if self._bg_cache is None or self._bg_cache[0] != key:
            top, bottom = frame.bg_gradient
            # One pixel wide, one row per output row, then stretched: the
            # cheapest way to get a smooth vertical ramp out of pygame.
            strip = pygame.Surface((1, self._ch))
            for y in range(self._ch):
                t = y / max(1, self._ch - 1)
                strip.set_at((0, y), tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)))
            self._bg_cache = (key, pygame.transform.smoothscale(strip, (self._cw, self._ch)))
        self._canvas.blit(self._bg_cache[1], (0, 0))

    def _vignette(self, alpha):
        """Concentric transparent ellipses, darkest at the corners. Built
        once; a per-frame radial gradient would be far too slow here."""
        key = (alpha, self._cw, self._ch)
        if self._vignette_cache is None or self._vignette_cache[0] != key:
            layer = pygame.Surface((self._cw, self._ch), pygame.SRCALPHA)
            layer.fill((0, 0, 0, alpha))
            steps = 48
            for i in range(steps):
                t = i / steps
                inset_x = int(self._cw * 0.5 * t * 0.62)
                inset_y = int(self._ch * 0.5 * t * 0.62)
                rect = pygame.Rect(inset_x, inset_y, self._cw - 2 * inset_x, self._ch - 2 * inset_y)
                # Punch a progressively clearer hole in the middle.
                pygame.draw.ellipse(layer, (0, 0, 0, int(alpha * (1 - t))), rect)
            self._vignette_cache = (key, layer)
        self._canvas.blit(self._vignette_cache[1], (0, 0))

    # -- per-frame pieces --------------------------------------------------

    def _draw_eye(self, eye):
        rect = pygame.Rect(eye.cx - eye.half_width, eye.cy - eye.half_height,
                            eye.half_width * 2, eye.half_height * 2)
        if not self._detail:
            pygame.draw.ellipse(self._canvas, eye.color, rect)
            return

        glow = eye.glow
        if glow is not None:
            grect = rect.inflate(glow.expand * 2, glow.expand * 2)
            pad = glow.expand
            sprite = self._blur_sprite(
                ("glow", eye.color, rect.width, rect.height, glow.expand, glow.alpha,
                 eye.corner_radius),
                grect.width, grect.height,
                lambda s: _rounded_rect(s, eye.color + (255,),
                                         (pad * 0.5, pad * 0.5,
                                          rect.width + pad, rect.height + pad),
                                         eye.corner_radius + pad * 0.5),
                glow.alpha,
            )
            self._canvas.blit(sprite, (grect.x, grect.y))

        _rounded_rect(self._canvas, eye.color, rect, eye.corner_radius)

        rim = eye.rim
        if rim is not None:
            _blit_alpha_shape(
                self._canvas, (rect.x, rect.y, rect.width, rect.height),
                lambda s: pygame.draw.rect(
                    s, rim.color, (0, 0, rect.width, rect.height), width=rim.thickness,
                    border_radius=max(0, min(eye.corner_radius, rect.width // 2, rect.height // 2))),
                scratch_pool=self._scratch_pool,
            )

        sheen = eye.sheen
        if sheen is not None:
            _blit_alpha_shape(
                self._canvas, (sheen.x, sheen.y, sheen.width, sheen.height),
                lambda s: _rounded_rect(s, sheen.color, (0, 0, sheen.width, sheen.height), sheen.radius),
                scratch_pool=self._scratch_pool,
            )

        for hl in eye.highlights:
            d = hl.radius * 2
            _blit_alpha_shape(
                self._canvas, (hl.cx - hl.radius, hl.cy - hl.radius, d, d),
                lambda s, hl=hl: pygame.draw.circle(s, hl.color, (hl.radius, hl.radius), hl.radius),
                scratch_pool=self._scratch_pool,
            )

    def _draw_brow(self, brow):
        pad = brow.width
        xs = [p[0] for p in brow.points]
        ys = [p[1] for p in brow.points]
        x, y = min(xs) - pad, min(ys) - pad
        w, h = max(xs) - min(xs) + 2 * pad, max(ys) - min(ys) + 2 * pad
        local = [(p[0] - x, p[1] - y) for p in brow.points]

        def draw(s):
            pygame.draw.lines(s, brow.color, False, local, brow.width)
            # pygame strokes are butt-capped and mitre-free, so an arched
            # polyline shows notches at every joint and snapped-off ends.
            r = brow.width // 2
            if r > 0:
                for point in local:
                    pygame.draw.circle(s, brow.color, point, r)

        _blit_alpha_shape(self._canvas, (x, y, w, h), draw, scratch_pool=self._scratch_pool)

    def _draw_cheek(self, cheek):
        # Blurred and elliptical: a rounded rectangle under each eye reads
        # as a bar of UI however soft its corners are, and a hard edge on a
        # translucent patch reads as a shadow rather than warmth.
        pad = int(cheek.height * 1.6)
        sprite = self._blur_sprite(
            ("cheek", cheek.color, cheek.width, cheek.height),
            cheek.width + 2 * pad, cheek.height + 2 * pad,
            lambda s: pygame.draw.ellipse(s, cheek.color[:3] + (255,),
                                           (pad, pad, cheek.width, cheek.height)),
            cheek.color[3],
        )
        self._canvas.blit(sprite, (cheek.x - pad, cheek.y - pad))

    def _draw_mouth(self, mouth):
        if len(mouth.points) < 2:
            return
        pygame.draw.lines(self._canvas, mouth.color, False, mouth.points, mouth.width)
        if self._detail and mouth.cap_radius > 0:
            # Round the ends and smooth the joints between segments -- at
            # big_smile's stroke width the raw polyline shows its corners.
            for point in mouth.points:
                pygame.draw.circle(self._canvas, mouth.color,
                                    (int(point[0]), int(point[1])), mouth.cap_radius)

    # -- frame -------------------------------------------------------------

    def render(self, params):
        frame = compute_frame(params, self._cw, self._ch)
        self._background(frame)
        if self._detail and frame.vignette_alpha:
            self._vignette(frame.vignette_alpha)

        for eye in (frame.left_eye, frame.right_eye):
            self._draw_eye(eye)
        if self._detail:
            # Cheeks go on TOP of the eyes' bloom, not under it: drawn
            # first they sit behind ~60 alpha of glow and vanish.
            for cheek in frame.cheeks:
                self._draw_cheek(cheek)
            for brow in frame.brows:
                self._draw_brow(brow)
        self._draw_mouth(frame.mouth)

        if frame.camera_dot is not None:
            x, y, r, color = frame.camera_dot
            pygame.draw.circle(self._canvas, color, (x, y), r)

        if self._ss != 1:
            pygame.transform.smoothscale(self._canvas, (self._width, self._height), self.screen)
        pygame.display.flip()

    def pump_events(self):
        """Returns False if the app should quit (window closed, or Esc --
        useful for dev; a real kiosk deployment has no window manager to
        send a quit event, so this rarely fires on-device)."""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                return False
        return True

    def close(self):
        pygame.quit()
