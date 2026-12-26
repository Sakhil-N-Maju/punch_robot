"""Central config for the face-LCD animation service.

Same pattern as Emotion/config.py, Speech/config.py, Kiosk/greetingd/config.py:
everything overridable via environment variables (ANIM_*) so nothing
machine-specific needs to be committed.
"""

import os
from dataclasses import dataclass


def _env(name, default, cast=str):
    v = os.environ.get(f"ANIM_{name}")
    return cast(v) if v is not None else default


@dataclass
class Config:
    # --- Emotion/'s face signal (subscribed directly, see README "Design
    # decisions" for why this doesn't go through Kiosk/greetingd's bridge) ---
    zmq_endpoint: str = _env("ZMQ_ENDPOINT", "tcp://127.0.0.1:5556")
    zmq_topic: str = "face"
    # Speech/speaking_pub.py: whether Punch is talking right now.
    speech_endpoint: str = _env("SPEECH_ENDPOINT", "tcp://127.0.0.1:5558")

    # --- eye tracking: camera coordinates -> screen (state.py _screen_gaze) ---
    # Mirror is right for a normal (unmirrored) camera facing the visitor.
    gaze_mirror: bool = bool(_env("GAZE_MIRROR", 1, int))
    gaze_gain: float = _env("GAZE_GAIN", 1.4, float)        # >1: eyes move more
    gaze_offset_y: float = _env("GAZE_OFFSET_Y", 0.0, float)  # camera mounted low/high
    # Matches Emotion/README.md consumer rule 1 exactly -- change both
    # together if you change this (same convention as
    # Kiosk/greetingd/config.py's GREETING_STALENESS_S).
    staleness_s: float = _env("STALENESS_S", 2.0, float)

    # --- display ---
    # 10"x6" is the physical panel size from Architecture/ARCHITECTURE.md
    # §2; its pixel resolution has never been confirmed (no LCD purchased
    # yet -- see README "What could not be verified here"). 800x480 is a
    # placeholder matching a common small HDMI panel at that aspect ratio,
    # NOT a spec'd number -- override once real hardware is in hand.
    screen_width: int = _env("SCREEN_WIDTH", 1280, int)
    screen_height: int = _env("SCREEN_HEIGHT", 800, int)
    fullscreen: bool = _env("FULLSCREEN", "0") == "1"
    target_fps: int = _env("TARGET_FPS", 60, int)
    # --- render quality (2026-09-17 detail pass) ---
    # Draw offscreen at Nx panel size and scale down once per frame.
    # pygame has no antialiased fill, and this face is all curves, so at
    # 1x every eye corner and brow end is a staircase. 2 costs ~4x the
    # fill area plus one smoothscale; 1 disables it. Benchmark on the real
    # panel before trusting 2 on AXON (Architecture §3).
    supersample: int = _env("SUPERSAMPLE", 2, int)
    # Master switch for the detail pass (glow, sheen, highlights, brows,
    # cheeks, gradient, vignette). 0 falls back to the flat two-ellipses
    # face, which is the cheapest thing this renderer can draw -- keep it
    # working as the fallback if the board turns out to be frame-starved.
    detail: bool = _env("DETAIL", "1") == "1"

    # --- dot first, then the eye (sprite face) ---
    centre_hold_s: float = _env("CENTRE_HOLD_S", 0.4, float)  # dot centres before tracking
    head_delay_s: float = _env("HEAD_DELAY_S", 0.3, float)
    head_follow_rate: float = _env("HEAD_FOLLOW_RATE", 8.0, float)

    # --- which renderer (see renderers.py) ---
    # "drawn"   face drawn from primitives (renderer_pygame.py)
    # "sprites" Emo's artwork (renderer_sprites.py), needs assets/ built by
    #           tools/slice_base_face.py
    renderer: str = _env("RENDERER", "sprites")
    assets_dir: str = _env("ASSETS_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets"))

    # --- animation timing ---
    # "saccade" (default) moves the eyes the way eyes move: a fast flick,
    # then a near-still fixation. "lerp" restores the original constant
    # per-frame glide, which gaze_lerp below still controls.
    gaze_model: str = _env("GAZE_MODEL", "saccade")
    gaze_lerp: float = _env("GAZE_LERP", 0.25, float)  # ANIM_GAZE_MODEL=lerp only
    saccade_threshold: float = _env("SACCADE_THRESHOLD", 0.07, float)      # target distance that triggers a flick
    saccade_min_duration_s: float = _env("SACCADE_MIN_DURATION_S", 0.045, float)
    saccade_duration_per_unit_s: float = _env("SACCADE_DURATION_PER_UNIT_S", 0.09, float)
    saccade_overshoot: float = _env("SACCADE_OVERSHOOT", 0.06, float)      # real saccades overshoot, then correct
    fixation_rate: float = _env("FIXATION_RATE", 4.0, float)               # per SECOND, not per frame
    microtremor_amplitude: float = _env("MICROTREMOR_AMPLITUDE", 0.012, float)
    blink_min_interval_s: float = _env("BLINK_MIN_INTERVAL_S", 2.5, float)
    blink_max_interval_s: float = _env("BLINK_MAX_INTERVAL_S", 5.5, float)
    blink_duration_s: float = _env("BLINK_DURATION_S", 0.12, float)
    greeting_duration_s: float = _env("GREETING_DURATION_S", 1.6, float)
    idle_drift_amplitude: float = _env("IDLE_DRIFT_AMPLITUDE", 0.0, float)  # 0: dot rests centred
    idle_drift_period_s: float = _env("IDLE_DRIFT_PERIOD_S", 6.0, float)
    # Slow, always-on vertical sway (a "breathing" cue) -- see state.py's
    # _breathing() docstring. Separate from idle_drift: that's a gaze
    # target only used when no face signal is present; this runs
    # regardless of face_detected, same as blinking.
    breathing_amplitude: float = _env("BREATHING_AMPLITUDE", 0.02, float)
    breathing_period_s: float = _env("BREATHING_PERIOD_S", 4.0, float)

    # --- systemd watchdog ---
    watchdog_interval_s: float = _env("WATCHDOG_INTERVAL_S", 5.0, float)
