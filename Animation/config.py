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
    screen_width: int = _env("SCREEN_WIDTH", 800, int)
    screen_height: int = _env("SCREEN_HEIGHT", 480, int)
    fullscreen: bool = _env("FULLSCREEN", "0") == "1"
    target_fps: int = _env("TARGET_FPS", 60, int)

    # --- animation timing ---
    gaze_lerp: float = _env("GAZE_LERP", 0.25, float)  # matches consumer_example.py's stand-in value
    blink_min_interval_s: float = _env("BLINK_MIN_INTERVAL_S", 2.5, float)
    blink_max_interval_s: float = _env("BLINK_MAX_INTERVAL_S", 5.5, float)
    blink_duration_s: float = _env("BLINK_DURATION_S", 0.12, float)
    greeting_duration_s: float = _env("GREETING_DURATION_S", 1.6, float)
    idle_drift_amplitude: float = _env("IDLE_DRIFT_AMPLITUDE", 0.15, float)
    idle_drift_period_s: float = _env("IDLE_DRIFT_PERIOD_S", 6.0, float)
    # Slow, always-on vertical sway (a "breathing" cue) -- see state.py's
    # _breathing() docstring. Separate from idle_drift: that's a gaze
    # target only used when no face signal is present; this runs
    # regardless of face_detected, same as blinking.
    breathing_amplitude: float = _env("BREATHING_AMPLITUDE", 0.02, float)
    breathing_period_s: float = _env("BREATHING_PERIOD_S", 4.0, float)

    # --- systemd watchdog ---
    watchdog_interval_s: float = _env("WATCHDOG_INTERVAL_S", 5.0, float)
