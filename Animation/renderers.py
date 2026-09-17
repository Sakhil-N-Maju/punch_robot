"""Picks the renderer. One line of indirection so animation_service.py and
tools/face_preview.py don't each grow a branch.

    ANIM_RENDERER=drawn    (default) face drawn from primitives, renderer_pygame.py
    ANIM_RENDERER=sprites            Emo's artwork, renderer_sprites.py

Both implement the same render/pump_events/close interface over the same
RenderParams, so the choice is purely a look, never a behaviour.

Imports are deliberately inside the function: pygame is only imported when
a renderer is actually being built, which keeps it off the import path for
config/state/face_source and therefore out of the test suite.
"""


def make_renderer(config):
    name = getattr(config, "renderer", "drawn")
    if name == "sprites":
        from renderer_sprites import SpriteRenderer  # noqa: PLC0415
        return SpriteRenderer(config)
    if name != "drawn":
        raise ValueError(f"ANIM_RENDERER must be 'drawn' or 'sprites', got {name!r}")
    from renderer_pygame import PygameRenderer  # noqa: PLC0415
    return PygameRenderer(config)
