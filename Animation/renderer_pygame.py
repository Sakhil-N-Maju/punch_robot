"""Draws one FrameLayout (layout.py) to a pygame window/framebuffer.

This is the one file in Animation/ that isn't unit-tested (see README
"What could not be verified here") -- it's a thin, mechanical translation
of already-tested pixel geometry into `pygame.draw.*` calls, and pygame
itself needs a real (or dummy) display driver to import meaningfully.
tools/render_smoke_test.py exercises this manually.
"""

import pygame

from layout import compute_frame


class PygameRenderer:
    def __init__(self, config):
        pygame.init()
        pygame.mouse.set_visible(False)
        flags = pygame.FULLSCREEN if config.fullscreen else 0
        self.screen = pygame.display.set_mode((config.screen_width, config.screen_height), flags)
        pygame.display.set_caption("Punch — face")
        self._width = config.screen_width
        self._height = config.screen_height

    def render(self, params):
        frame = compute_frame(params, self._width, self._height)
        self.screen.fill(frame.bg_color)
        for eye in (frame.left_eye, frame.right_eye):
            rect = pygame.Rect(eye.cx - eye.half_width, eye.cy - eye.half_height,
                                eye.half_width * 2, eye.half_height * 2)
            pygame.draw.ellipse(self.screen, eye.color, rect)
        if len(frame.mouth.points) >= 2:
            pygame.draw.lines(self.screen, frame.mouth.color, False, frame.mouth.points, frame.mouth.width)
        if frame.camera_dot is not None:
            x, y, r, color = frame.camera_dot
            pygame.draw.circle(self.screen, color, (x, y), r)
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
