#!/usr/bin/env python3
"""Manual visual check for renderer_pygame.py -- the one file in Animation/
with no automated test (see README "What could not be verified here").

Renders one PNG per named expression state to ./render_smoke_out/ so a
human can eyeball them without a real display attached. Works headless via
SDL's dummy video driver -- set automatically here unless SDL_VIDEODRIVER
is already set (so it still opens a real window if you run this on a
machine with a display and want to watch it live instead).

    python3 tools/render_smoke_test.py             # headless, writes PNGs
    SDL_VIDEODRIVER=x11 python3 tools/render_smoke_test.py   # live window
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from config import Config  # noqa: E402
from state import RenderParams  # noqa: E402

OUT_DIR = os.path.join(os.path.dirname(__file__), "render_smoke_out")

_STATES = {
    "idle_open": RenderParams(0.0, 0.0, 1.0, "neutral", "idle", False),
    "idle_blink": RenderParams(0.0, 0.0, 0.0, "neutral", "idle", False),
    "attentive_gaze_left": RenderParams(-0.6, 0.1, 1.0, "neutral", "attentive", True),
    "greeting_known": RenderParams(0.0, 0.0, 1.0, "big_smile", "greeting_known", True),
    "greeting_unknown": RenderParams(0.2, -0.1, 1.0, "smile", "greeting_unknown", True),
}


def main():
    import pygame  # noqa: PLC0415

    from renderer_pygame import PygameRenderer  # noqa: PLC0415

    os.makedirs(OUT_DIR, exist_ok=True)
    config = Config(screen_width=800, screen_height=480, fullscreen=False)
    renderer = PygameRenderer(config)
    try:
        for name, params in _STATES.items():
            renderer.render(params)
            path = os.path.join(OUT_DIR, f"{name}.png")
            pygame.image.save(renderer.screen, path)
            print(f"wrote {path}")
    finally:
        renderer.close()
    print(f"\n{len(_STATES)} frames written to {OUT_DIR} -- open them to eyeball the face.")


if __name__ == "__main__":
    main()
