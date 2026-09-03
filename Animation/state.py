"""FaceAnimationState -- the pure animation state machine.

Turns Emotion/'s face signal (already staleness-filtered by face_source.py,
per Emotion/README.md consumer rule 1) into RenderParams: the numbers a
renderer needs to draw one frame. No pygame, no zmq, no wall-clock reads --
every timestamp is passed in, so this is fully deterministic and testable
with synthetic time (see tests/test_state.py).

Applies Emotion/README.md's consumer rules 3 and 4 directly (this module
IS "Animation/'s job" that Kiosk/greetingd/README.md's "Design decisions"
section points to):

  Rule 3: `gaze` is a raw target, Lerp toward it here every frame -- don't
          snap, don't smooth it a second time upstream.
  Rule 4: debounce the greeting pulse on your own rising edge (a new
          track_id, or a face_detected=False gap), not on every message.
"""

import math
import random
from dataclasses import dataclass


@dataclass(frozen=True)
class RenderParams:
    eye_x: float          # [-1, 1], gaze/idle-drift target, lerped
    eye_y: float          # [-1, 1]
    eye_openness: float   # 0 (closed, mid-blink) .. 1 (open)
    mouth: str            # "neutral" | "smile" | "big_smile"
    expression: str       # "idle" | "attentive" | "greeting_known" | "greeting_unknown"
    camera_active: bool   # face signal is currently fresh (Emotion/ is running and reachable)
    breathing_offset: float = 0.0  # [-amplitude, amplitude], vertical "alive" sway -- see _breathing()


def _clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


class FaceAnimationState:
    def __init__(self, config=None, rng=None):
        # config is any object with the ANIM_* fields config.Config has --
        # duck-typed so tests can pass a lightweight stand-in instead of
        # importing config.py's env-reading dataclass.
        self._gaze_lerp = getattr(config, "gaze_lerp", 0.25)
        self._blink_min_s = getattr(config, "blink_min_interval_s", 2.5)
        self._blink_max_s = getattr(config, "blink_max_interval_s", 5.5)
        self._blink_duration_s = getattr(config, "blink_duration_s", 0.12)
        self._greeting_duration_s = getattr(config, "greeting_duration_s", 1.6)
        self._idle_amplitude = getattr(config, "idle_drift_amplitude", 0.15)
        self._idle_period_s = getattr(config, "idle_drift_period_s", 6.0)
        self._breathing_amplitude = getattr(config, "breathing_amplitude", 0.02)
        self._breathing_period_s = getattr(config, "breathing_period_s", 4.0)

        self._rng = rng if rng is not None else random.Random()
        self._eye_x = 0.0
        self._eye_y = 0.0
        self._next_blink_at = self._schedule_next_blink(0.0)
        self._blink_until = None
        self._greeting_until = None
        self._greeting_kind = None  # "known" | "unknown"
        self._greeted_tracks = set()
        self._last_face_detected = False
        self._last_track_id = None

    def _schedule_next_blink(self, now_s):
        return now_s + self._rng.uniform(self._blink_min_s, self._blink_max_s)

    def _idle_drift(self, now_s):
        # Deterministic slow sway, not random -- looks like idle attention
        # (a person's gaze drifts, it doesn't jitter) and is trivial to
        # assert bounds on in tests. x and y use different phases/periods
        # so the drift traces an ellipse rather than a straight line.
        phase = 2 * math.pi * now_s / self._idle_period_s
        x = self._idle_amplitude * math.sin(phase)
        y = self._idle_amplitude * 0.5 * math.sin(phase * 0.6 + 1.0)
        return x, y

    def _breathing(self, now_s):
        # Deterministic vertical sway, independent of face_detected --
        # unlike idle drift (a gaze target only used when nobody's there),
        # this runs at all times, same as blinking, so Punch reads as
        # "alive" while attentive too, not just when idle. A different
        # period from idle_drift's default on purpose so the two motions
        # don't visually sync into one distracting pulse.
        phase = 2 * math.pi * now_s / self._breathing_period_s
        return self._breathing_amplitude * math.sin(phase)

    def update(self, now_s, face):
        """Advance the state machine to `now_s` given the current face
        signal. `face` is the parsed payload dict (Emotion/README.md v3
        schema) or None -- None means "no signal / stale", already decided
        by face_source.py's staleness check (rule 1), not this method's
        job to re-derive from a timestamp.
        """
        face_detected = bool(face and face.get("face_detected"))
        gaze = (face or {}).get("gaze")
        track_id = (face or {}).get("track_id")
        identity = (face or {}).get("identity") or {}

        rising_edge = face_detected and (not self._last_face_detected or track_id != self._last_track_id)
        if rising_edge and track_id is not None and track_id not in self._greeted_tracks:
            known = identity.get("status") == "known" and bool(identity.get("name"))
            self._greeting_until = now_s + self._greeting_duration_s
            self._greeting_kind = "known" if known else "unknown"
            self._greeted_tracks.add(track_id)

        if not face_detected:
            # A face_detected=False gap re-arms every track -- mirrors
            # Kiosk/greetingd's GreetingDecider so the same visitor walking
            # off and back on gets greeted again, consistent behavior
            # across both consumers of the same signal.
            self._greeted_tracks.clear()

        self._last_face_detected = face_detected
        self._last_track_id = track_id

        target_x, target_y = (gaze["x"], gaze["y"]) if gaze else self._idle_drift(now_s)
        self._eye_x += (target_x - self._eye_x) * self._gaze_lerp
        self._eye_y += (target_y - self._eye_y) * self._gaze_lerp

        if self._blink_until is not None and now_s >= self._blink_until:
            self._blink_until = None
            self._next_blink_at = self._schedule_next_blink(now_s)
        if self._blink_until is None and now_s >= self._next_blink_at:
            self._blink_until = now_s + self._blink_duration_s
        blinking = self._blink_until is not None and now_s < self._blink_until
        eye_openness = 0.0 if blinking else 1.0

        greeting_active = self._greeting_until is not None and now_s < self._greeting_until
        if self._greeting_until is not None and now_s >= self._greeting_until:
            self._greeting_until = None
            self._greeting_kind = None

        if greeting_active and self._greeting_kind == "known":
            expression, mouth = "greeting_known", "big_smile"
        elif greeting_active:
            expression, mouth = "greeting_unknown", "smile"
        elif face_detected:
            expression, mouth = "attentive", "neutral"
        else:
            expression, mouth = "idle", "neutral"

        return RenderParams(
            eye_x=_clamp(self._eye_x, -1.0, 1.0),
            eye_y=_clamp(self._eye_y, -1.0, 1.0),
            eye_openness=eye_openness,
            mouth=mouth,
            expression=expression,
            camera_active=face is not None,
            breathing_offset=self._breathing(now_s),
        )
