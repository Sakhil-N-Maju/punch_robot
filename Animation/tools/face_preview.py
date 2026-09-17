#!/usr/bin/env python3
"""Animated preview of the face LCD -- the whole face, moving, on a laptop.

Sits next to tools/render_smoke_test.py, which renders one still PNG per
expression. This one runs the *real* pipeline over time:

    face signal (scripted here) -> state.py -> layout.py -> renderer_pygame.py

so what you watch is exactly what the LCD will do on the robot. Nothing is
faked at the drawing end and nothing is re-implemented here: this file owns
only the face *signal*, standing in for Emotion/'s ZMQ publisher. It
deliberately does NOT import animation_service.py or face_source.py, so it
needs no zmq, no sdnotify, no Emotion/ instance, no camera and no AXON --
just pygame (plus Pillow for --gif).

    python3 tools/face_preview.py                  # live window, scripted visitor loop
    python3 tools/face_preview.py --gif out.gif    # headless, writes an animated GIF
    python3 tools/face_preview.py --width 800 --height 480

Keys in the live window (they inject a face signal, they do not paint an
expression directly -- so what you see is still the state machine deciding):

    n            nobody there (idle)
    u            an unknown visitor arrives  -> greeting_unknown, then attentive
    k            a known visitor arrives     -> greeting_known, then attentive
    p            a visitor whose identity resolves a beat LATE (see note below)
    r            back to the scripted loop
    m            toggle: mouse position drives gaze
    h            toggle the HUD text
    s            save a PNG snapshot next to this script
    space        pause / resume time
    left/right   scrub 1s
    esc / q      quit

Note on `p` -- worth watching once. state.py picks the greeting kind on the
rising edge of a track (README consumer rule 4), so a visitor whose first
message says identity.status="pending" gets the *unknown* greeting, and the
known-visitor gold greeting never plays for them even when recognition
lands 200ms later: the track is already in _greeted_tracks by then. Scene 6
of the scripted loop shows this next to scene 4 (identity known from the
first message) so the two are directly comparable. Whether that matters
depends on whether Emotion/ ever publishes a face before its identity is
resolved -- unconfirmed, see notes.md.
"""

import argparse
import math
import os
import sys
from dataclasses import replace

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from config import Config  # noqa: E402
from state import FaceAnimationState  # noqa: E402

SNAPSHOT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "face_preview_out")

# Blink timing is random by design (state.py schedules the next blink from
# an RNG). Seeded here so --gif is byte-reproducible and two runs can be
# compared honestly.
DEFAULT_SEED = 7


# --------------------------------------------------------------------------
# The face signal -- this file's only job. Payloads follow Emotion/'s v3
# schema exactly (README.md), because state.py reads them field by field.
# --------------------------------------------------------------------------

# A visitor stands still, shifts, stands still again -- and Emotion/'s
# `gaze` is a face-box centre, which jitters frame to frame even when
# nobody moves. A smooth sine (what this used to be) is neither, and it
# hides what the gaze model does: with a continuously-moving target the
# eyes never have to make a decision. Piecewise-constant positions plus
# box jitter is both closer to the real signal and the honest test of it.
_DWELL_S = 1.15
_BOX_JITTER = 0.018


def _gaze(t):
    """A visitor's position as Emotion/ would report it -- not Punch's own
    idle sway (that's state.py's _idle_drift). Deterministic: the same t
    always gives the same position, so --gif stays reproducible."""
    step = int(t / _DWELL_S)
    # Cheap deterministic hash -> a stable position per dwell.
    x = 0.62 * math.sin(step * 12.9898) 
    y = 0.28 * math.sin(step * 78.233 + 2.1)
    jitter_x = _BOX_JITTER * math.sin(2 * math.pi * t / 0.21)
    jitter_y = _BOX_JITTER * math.sin(2 * math.pi * t / 0.17 + 1.3)
    return {"x": x + jitter_x, "y": y + jitter_y}


def _face(track_id, status, name, t, score=0.0):
    return {
        "v": 3,
        "face_detected": True,
        "position": "center",
        "gaze": _gaze(t),
        "track_id": track_id,
        "identity": {"status": status, "name": name, "score": score},
    }


# (duration_s, scene_kind) -- one full loop of an empty hall, an unknown
# visitor, a known one, and the late-recognition case.
SCRIPT = (
    (3.0, "none"),        # 1. empty hall: idle drift + blinking + breathing
    (4.0, "unknown"),     # 2. stranger walks up: teal smile greeting, then attentive
    (1.5, "none"),        # 3. leaves -- this gap is what re-arms the greeting
    (4.5, "known"),       # 4. Dr. Sarika, recognized immediately: gold greeting
    (2.0, "none"),        # 5. leaves again
    (4.0, "late"),        # 6. recognized 0.8s too late -- greeting stays teal
    (2.0, "none"),        # 7. back to idle, loop
)
LOOP_S = sum(d for d, _ in SCRIPT)


class PreviewSource:
    """Stands in for face_source.FaceSource: hand it a time, it hands back
    the face payload Emotion/ would have published at that moment (or None
    for "nobody there / no signal", which is what a staleness timeout also
    looks like to state.py)."""

    def __init__(self):
        self._manual = None       # None = follow SCRIPT
        self._manual_since = 0.0
        self._manual_track = 100  # bumped per key press so each is a new track
        self._gaze_override = None

    # -- interactive overrides -------------------------------------------
    def set_manual(self, kind, now_s):
        self._manual = kind
        self._manual_since = now_s
        self._manual_track += 1

    def follow_script(self):
        self._manual = None

    def set_gaze_override(self, gaze):
        self._gaze_override = gaze

    @property
    def mode(self):
        return "script" if self._manual is None else f"manual:{self._manual}"

    # -- the signal itself -----------------------------------------------
    def face_at(self, now_s):
        if self._manual is not None:
            face = self._scene(self._manual, self._manual_track, now_s - self._manual_since, now_s)
        else:
            face = self._scripted(now_s)
        if face is not None and self._gaze_override is not None:
            face["gaze"] = dict(self._gaze_override)
        return face

    def _scripted(self, now_s):
        t = now_s % LOOP_S
        track = 1 + int(now_s // LOOP_S) * 10  # fresh track ids each loop pass
        for duration, kind in SCRIPT:
            if t < duration:
                return self._scene(kind, track, t, now_s)
            t -= duration
            track += 1
        return None

    def _scene(self, kind, track, scene_t, now_s):
        if kind == "none":
            return None
        if kind == "unknown":
            return _face(track, "unknown", None, now_s)
        if kind == "known":
            return _face(track, "known", "Dr. Sarika S", now_s, score=0.71)
        if kind == "late":
            # Identity resolves 0.8s after the face is first published --
            # by which point state.py has already committed to a greeting.
            if scene_t < 0.8:
                return _face(track, "pending", None, now_s)
            return _face(track, "known", "Dr. Sarika S", now_s, score=0.69)
        raise ValueError(f"unknown scene kind: {kind!r}")


# --------------------------------------------------------------------------
# HUD -- preview only, never drawn on the robot
# --------------------------------------------------------------------------

def _draw_hud(pygame, screen, params, source, now_s, paused):
    font = _draw_hud.font
    lines = [
        f"t={now_s:6.2f}s  {'PAUSED' if paused else ''}",
        f"expression: {params.expression}",
        f"mouth: {params.mouth}   eye_openness: {params.eye_openness:.2f}",
        f"gaze: ({params.eye_x:+.2f}, {params.eye_y:+.2f})  breath: {params.breathing_offset:+.3f}",
        f"source: {source.mode}   camera_active: {params.camera_active}",
    ]
    y = 6
    for line in lines:
        surf = font.render(line, True, (120, 130, 140))
        screen.blit(surf, (8, y))
        y += surf.get_height() + 2


def main(argv=None):
    parser = argparse.ArgumentParser(description="Animated preview of the face LCD.")
    parser.add_argument("--gif", metavar="PATH", help="render headless to an animated GIF instead of opening a window")
    parser.add_argument("--seconds", type=float, default=LOOP_S, help=f"GIF length (default: one full loop, {LOOP_S:g}s)")
    parser.add_argument("--fps", type=int, default=12, help="GIF frame rate (default 12; the live window uses ANIM_TARGET_FPS)")
    parser.add_argument("--scale", type=float, default=0.5, help="GIF scale vs screen size (default 0.5)")
    parser.add_argument("--width", type=int, help="override ANIM_SCREEN_WIDTH")
    parser.add_argument("--height", type=int, help="override ANIM_SCREEN_HEIGHT")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="blink RNG seed (0 = system random)")
    parser.add_argument("--no-hud", action="store_true", help="hide the HUD text in the live window")
    parser.add_argument("--renderer", choices=("drawn", "sprites"), help="override ANIM_RENDERER")
    args = parser.parse_args(argv)

    if args.gif:
        # Same trick as render_smoke_test.py: render into an offscreen
        # buffer so this works over SSH / in CI with no display attached.
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

    config = Config()
    if args.width:
        config = replace(config, screen_width=args.width)
    if args.height:
        config = replace(config, screen_height=args.height)
    if args.renderer:
        config = replace(config, renderer=args.renderer)

    import random  # noqa: PLC0415

    import pygame  # noqa: PLC0415

    from renderers import make_renderer  # noqa: PLC0415 (lazy, as in animation_service.py)

    rng = random.Random(args.seed) if args.seed else random.Random()
    state = FaceAnimationState(config, rng=rng)
    source = PreviewSource()
    renderer = make_renderer(config)

    if args.gif:
        _render_gif(pygame, renderer, state, source, config, args)
        renderer.close()
        return

    _run_window(pygame, renderer, state, source, config, args)
    renderer.close()


def _render_gif(pygame, renderer, state, source, config, args):
    from PIL import Image  # noqa: PLC0415 (only --gif needs Pillow)

    n_frames = max(1, int(args.seconds * args.fps))
    size = (max(1, int(config.screen_width * args.scale)), max(1, int(config.screen_height * args.scale)))
    frames = []
    for i in range(n_frames):
        t = i / args.fps
        params = state.update(t, source.face_at(t))
        renderer.render(params)
        img = Image.frombytes("RGB", (config.screen_width, config.screen_height),
                               pygame.image.tostring(renderer.screen, "RGB"))
        if args.scale != 1.0:
            img = img.resize(size, Image.LANCZOS)
        # The face is a handful of flat colors; 64 is plenty and keeps the
        # file small enough to attach to a chat/issue.
        frames.append(img.convert("P", palette=Image.ADAPTIVE, colors=64))

    os.makedirs(os.path.dirname(os.path.abspath(args.gif)) or ".", exist_ok=True)
    frames[0].save(args.gif, save_all=True, append_images=frames[1:],
                    duration=int(round(1000 / args.fps)), loop=0, optimize=True)
    print(f"wrote {args.gif}: {n_frames} frames, {size[0]}x{size[1]} @ {args.fps}fps, "
          f"{os.path.getsize(args.gif) / 1024:.0f} KB")


def _run_window(pygame, renderer, state, source, config, args):
    import time  # noqa: PLC0415

    pygame.font.init()
    _draw_hud.font = pygame.font.Font(None, 20)
    pygame.mouse.set_visible(True)  # renderer hides it; a preview wants it back

    show_hud = not args.no_hud
    mouse_gaze = False
    paused = False
    clock = pygame.time.Clock()
    started = time.monotonic()
    now_s = 0.0
    snapshots = 0

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                key = event.key
                if key in (pygame.K_ESCAPE, pygame.K_q):
                    running = False
                elif key == pygame.K_n:
                    source.set_manual("none", now_s)
                elif key == pygame.K_u:
                    source.set_manual("unknown", now_s)
                elif key == pygame.K_k:
                    source.set_manual("known", now_s)
                elif key == pygame.K_p:
                    source.set_manual("late", now_s)
                elif key == pygame.K_r:
                    source.follow_script()
                elif key == pygame.K_m:
                    mouse_gaze = not mouse_gaze
                    if not mouse_gaze:
                        source.set_gaze_override(None)
                elif key == pygame.K_h:
                    show_hud = not show_hud
                elif key == pygame.K_SPACE:
                    paused = not paused
                    started = time.monotonic() - now_s
                elif key in (pygame.K_LEFT, pygame.K_RIGHT):
                    now_s = max(0.0, now_s + (1.0 if key == pygame.K_RIGHT else -1.0))
                    started = time.monotonic() - now_s
                elif key == pygame.K_s:
                    os.makedirs(SNAPSHOT_DIR, exist_ok=True)
                    path = os.path.join(SNAPSHOT_DIR, f"snapshot_{snapshots:03d}.png")
                    pygame.image.save(renderer.screen, path)
                    print(f"saved {path}")
                    snapshots += 1

        if not paused:
            now_s = time.monotonic() - started

        if mouse_gaze:
            mx, my = pygame.mouse.get_pos()
            source.set_gaze_override({
                "x": max(-1.0, min(1.0, (mx / config.screen_width) * 2 - 1)),
                "y": max(-1.0, min(1.0, (my / config.screen_height) * 2 - 1)),
            })

        params = state.update(now_s, source.face_at(now_s))
        renderer.render(params)
        if show_hud:
            _draw_hud(pygame, renderer.screen, params, source, now_s, paused)
            pygame.display.flip()
        clock.tick(config.target_fps)


if __name__ == "__main__":
    main()
