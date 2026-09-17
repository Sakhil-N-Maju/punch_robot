"""Blits Emo's face artwork, positioned by sprite_layout.py.

The drawn-from-primitives face (renderer_pygame.py) stays exactly as it
is; this is a second renderer with the same three-method interface
(render / pump_events / close), chosen with ANIM_RENDERER=sprites. Both
consume the same RenderParams from the same state machine, so switching
between them changes nothing about *when* the face does anything.

What this renderer deliberately does NOT do:

* **No glow, rim, sheen or cheeks.** Emo's art has its own baked-in neon
  bloom. Adding layout.py's bloom on top would double it.
* **No tinting at runtime.** tools/slice_base_face.py writes one
  pre-tinted copy of every part per expression, so a colour change here is
  picking a different file, not a per-pixel pass. Nothing needs numpy on
  the robot.
* **No supersampling.** The source parts are far larger than the panel
  (the eye is 427px for a ~150px slot), so every blit is already a
  downscale through smoothscale, which antialiases for free.

Scaled/rotated surfaces are cached. state.py's blink is binary and the
brow tilt only takes four values, so in practice the cache fills once and
is then read-only -- worth knowing before adding a continuously-varying
transform, which would thrash it.
"""

import os

import pygame

from sprite_layout import compute_sprite_frame, load_atlas


class SpriteRenderer:
    def __init__(self, config):
        pygame.init()
        pygame.mouse.set_visible(False)
        flags = pygame.FULLSCREEN if config.fullscreen else 0
        self.screen = pygame.display.set_mode((config.screen_width, config.screen_height), flags)
        pygame.display.set_caption("Punch — face")
        self._width = config.screen_width
        self._height = config.screen_height

        self._assets_dir = config.assets_dir
        self._atlas = load_atlas(self._assets_dir)
        self._sources = {}       # (part, tint) -> unscaled Surface
        self._cache = {}         # (part, tint, w, h, rot) -> transformed Surface
        if self._atlas.placeholders:
            print(f"punch-animationd: using placeholder art for "
                   f"{', '.join(self._atlas.placeholders)} -- see {self._assets_dir}/README.md")

    def _source(self, part, tint):
        # With tints off (the default) every expression loads the same file:
        # Emo's colour, unchanged. `tint` still keys the cache so turning
        # tints on needs no other change here.
        key = (part, tint if self._atlas.tinted else None)
        surface = self._sources.get(key)
        if surface is None:
            path = os.path.join(self._assets_dir, f"{part}__{tint}.png")
            if not self._atlas.tinted or not os.path.exists(path):
                path = os.path.join(self._assets_dir, f"{part}.png")
            surface = pygame.image.load(path).convert_alpha()
            self._sources[key] = surface
        return surface

    def _transformed(self, placement):
        key = (placement.part, placement.tint, placement.width, placement.height,
               round(placement.rotation, 1))
        surface = self._cache.get(key)
        if surface is None:
            surface = pygame.transform.smoothscale(
                self._source(placement.part, placement.tint),
                (placement.width, placement.height))
            if placement.rotation:
                # rotozoom rather than rotate: it smooths the rotated edge,
                # and a brow's edge is the whole shape.
                surface = pygame.transform.rotozoom(surface, placement.rotation, 1.0)
            if len(self._cache) > 128:
                self._cache.clear()
            self._cache[key] = surface
        return surface

    def render(self, params):
        frame = compute_sprite_frame(params, self._width, self._height, self._atlas)
        self.screen.fill(frame.bg_color)
        for placement in frame.placements:
            surface = self._transformed(placement)
            if placement.alpha < 255:
                # set_alpha composes with per-pixel alpha in pygame 2, so
                # this dims the whole part without touching its shape.
                surface = surface.copy()
                surface.set_alpha(placement.alpha)
            rect = surface.get_rect(center=(placement.cx, placement.cy))
            self.screen.blit(surface, rect)
        if frame.camera_dot is not None:
            x, y, r, color = frame.camera_dot
            pygame.draw.circle(self.screen, color, (x, y), r)
        pygame.display.flip()

    # pump_events/close are duplicated from renderer_pygame.py rather than
    # shared through a base class: they are six lines of pygame boilerplate
    # and keeping the two renderers independent means neither can break the
    # other.
    def pump_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                return False
        return True

    def close(self):
        pygame.quit()
