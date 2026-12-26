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
from collections import deque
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
    mouth_open: float = 0.0  # 0..1, only non-zero while mouth == "talk"
    # Where the whole eye has got to. eye_x/eye_y lead (the white dot); this
    # follows a moment later.
    head_x: float = 0.0
    head_y: float = 0.0
    # 0: resting, dot where the artwork has it. 1: looking at someone.
    attention: float = 1.0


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
        # --- gaze motion model (see _advance_gaze) ---
        self._gaze_model = getattr(config, "gaze_model", "saccade")
        # Camera-image coordinates -> face-screen coordinates (see _screen_gaze).
        self._gaze_mirror = getattr(config, "gaze_mirror", False)
        self._gaze_gain = getattr(config, "gaze_gain", 1.0)
        self._gaze_offset_y = getattr(config, "gaze_offset_y", 0.0)
        self._saccade_threshold = getattr(config, "saccade_threshold", 0.07)
        self._saccade_min_s = getattr(config, "saccade_min_duration_s", 0.045)
        self._saccade_per_unit_s = getattr(config, "saccade_duration_per_unit_s", 0.09)
        self._saccade_overshoot = getattr(config, "saccade_overshoot", 0.06)
        self._fixation_rate = getattr(config, "fixation_rate", 4.0)
        self._tremor_amplitude = getattr(config, "microtremor_amplitude", 0.012)
        self._breathing_amplitude = getattr(config, "breathing_amplitude", 0.02)
        self._breathing_period_s = getattr(config, "breathing_period_s", 4.0)

        self._head_delay_s = getattr(config, "head_delay_s", 0.3)
        self._head_rate = getattr(config, "head_follow_rate", 8.0)
        self._head_x = 0.0
        self._head_y = 0.0
        self._centre_hold_s = getattr(config, "centre_hold_s", 0.0)
        self._mood_hold_s = getattr(config, "mood_hold_s", 2.0)
        self._attention = 0.0
        self._appeared_at = None
        self._mood = "neutral"
        self._mood_until = 0.0
        self._mouth_open = 0.0
        self._gaze_history = deque()  # (time, x, y), for the delayed follow

        self._rng = rng if rng is not None else random.Random()
        self._eye_x = 0.0
        self._eye_y = 0.0
        self._next_blink_at = self._schedule_next_blink(0.0)
        self._blink_until = None
        self._greeting_until = None
        self._greeting_kind = None  # "known" | "unknown"
        self._greeted_tracks = {}  # track_id -> "pending" | "known" | "unknown"
        self._last_face_detected = False
        self._last_track_id = None
        self._last_now = None
        self._saccade = None  # (t0, from_xy, to_xy, duration_s) while one is in flight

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

    def _advance_gaze(self, now_s, dt, target_x, target_y):
        """Move the eyes toward the target the way eyes actually move.

        The original model was a constant lerp toward the target every
        frame (README consumer rule 3). It is smooth, and smooth is the
        problem: real eyes do not glide, they SACCADE -- a fast ballistic
        flick of 40-150ms, then a fixation where they hold almost still.
        A constant lerp reads as a face being dragged rather than one that
        looks at you, which is what "make the gaze more natural" is about.

        So:
        * target further away than `saccade_threshold` -> start a saccade,
          duration scaled by how far it has to go, eased so it leaves fast
          and settles slowly, with a small overshoot-and-return (real
          saccades overshoot and correct).
        * otherwise -> fixation: creep toward the target at a rate that is
          per-SECOND, not per-frame, so the motion no longer changes if the
          frame rate does. (The old lerp was per-frame: the same config
          meant different speeds at 30 and 60fps.)

        The microtremor on top is added to the OUTPUT, not to this stored
        position, so it can never accumulate into drift.

        `ANIM_GAZE_MODEL=lerp` restores the old constant-lerp behaviour
        exactly, for comparison or if this turns out to read badly on the
        real panel at a distance."""
        saccade = self._saccade
        if saccade is None:
            distance = math.hypot(target_x - self._eye_x, target_y - self._eye_y)
            if distance >= self._saccade_threshold:
                duration = self._saccade_min_s + self._saccade_per_unit_s * distance
                # Started one frame in the past, so the first frame that
                # renders it already shows movement rather than a stall.
                saccade = (now_s - dt, (self._eye_x, self._eye_y), (target_x, target_y), duration)
                self._saccade = saccade

        if saccade is not None:
            t0, (from_x, from_y), (to_x, to_y), duration = saccade
            p = min(1.0, (now_s - t0) / duration)
            eased = 1.0 - (1.0 - p) ** 3
            eased += self._saccade_overshoot * math.sin(math.pi * p) * (1.0 - p)
            self._eye_x = from_x + (to_x - from_x) * eased
            self._eye_y = from_y + (to_y - from_y) * eased
            if p >= 1.0:
                self._saccade = None
            return

        # Fixation. Exponential approach, framerate-independent.
        k = 1.0 - math.exp(-self._fixation_rate * dt)
        self._eye_x += (target_x - self._eye_x) * k
        self._eye_y += (target_y - self._eye_y) * k

    def _microtremor(self, now_s):
        """The small, constant unrest of a fixating eye. Deterministic (two
        detuned sines per axis, not noise) so the state machine stays
        reproducible under synthetic time, same as every other motion here."""
        a = self._tremor_amplitude
        x = a * (0.6 * math.sin(2 * math.pi * now_s / 0.37)
                 + 0.4 * math.sin(2 * math.pi * now_s / 0.13 + 1.7))
        y = a * (0.5 * math.sin(2 * math.pi * now_s / 0.29 + 0.9)
                 + 0.5 * math.sin(2 * math.pi * now_s / 0.11 + 2.3))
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

    def _follow(self, now_s, dt):
        """Move the whole eye to where the dot was `head_delay_s` ago."""
        self._gaze_history.append((now_s, self._eye_x, self._eye_y))
        cutoff = now_s - self._head_delay_s
        while len(self._gaze_history) > 1 and self._gaze_history[1][0] <= cutoff:
            self._gaze_history.popleft()
        t, x, y = self._gaze_history[0]
        if t > cutoff:
            return  # nothing old enough yet
        k = 1.0 - math.exp(-self._head_rate * dt)
        self._head_x += (x - self._head_x) * k
        self._head_y += (y - self._head_y) * k

    def _screen_gaze(self, gaze):
        """Where on the face screen to look for a face seen at `gaze`.

        The camera looks out from the robot, so a visitor on the left of the
        camera image is standing to the RIGHT as they look at the screen:
        x has to be mirrored or the eyes turn away from them."""
        x = -gaze["x"] if self._gaze_mirror else gaze["x"]
        return (_clamp(x * self._gaze_gain, -1.0, 1.0),
                _clamp(gaze["y"] * self._gaze_gain + self._gaze_offset_y, -1.0, 1.0))

    def update(self, now_s, face, speaking=False, level=None, mood="neutral", listening=False):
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

        status = identity.get("status")
        known = status == "known" and bool(identity.get("name"))
        rising_edge = face_detected and (not self._last_face_detected or track_id != self._last_track_id)
        if face_detected and track_id is not None:
            prior = self._greeted_tracks.get(track_id)
            if prior is None and rising_edge:
                self._greeting_until = now_s + self._greeting_duration_s
                self._greeting_kind = "known" if known else "unknown"
                self._greeted_tracks[track_id] = "known" if known else (
                    "pending" if status == "pending" else "unknown"
                )
            elif prior == "pending" and known:
                # Pending identity resolved to known while still in frame:
                # upgrade the greeting instead of dropping the personalised smile.
                self._greeting_until = now_s + self._greeting_duration_s
                self._greeting_kind = "known"
                self._greeted_tracks[track_id] = "known"

        if not face_detected:
            # A face_detected=False gap re-arms every track -- mirrors
            # Kiosk/greetingd's GreetingDecider so the same visitor walking
            # off and back on gets greeted again, consistent behavior
            # across both consumers of the same signal.
            self._greeted_tracks.clear()

        if face_detected and not self._last_face_detected:
            self._appeared_at = now_s
        self._last_face_detected = face_detected
        self._last_track_id = track_id

        dt = 1.0 / 60.0 if self._last_now is None else max(1e-4, now_s - self._last_now)
        self._last_now = now_s
        target_x, target_y = self._screen_gaze(gaze) if gaze else self._idle_drift(now_s)
        # Someone has just arrived: the dot comes to the centre first, then tracks.
        if face_detected and now_s - self._appeared_at < self._centre_hold_s:
            target_x, target_y = 0.0, 0.0
        self._attention += ((1.0 if face_detected else 0.0) - self._attention) * (1.0 - math.exp(-12.0 * dt))
        if self._gaze_model == "lerp":
            self._eye_x += (target_x - self._eye_x) * self._gaze_lerp
            self._eye_y += (target_y - self._eye_y) * self._gaze_lerp
        else:
            self._advance_gaze(now_s, dt, target_x, target_y)

        self._follow(now_s, dt)

        eye_x, eye_y = self._eye_x, self._eye_y
        if face_detected:
            # Tremor only while actually looking at someone. Left out of the
            # idle case on purpose: idle already has its own drift, and the
            # two together would fight.
            tremor_x, tremor_y = self._microtremor(now_s)
            eye_x += tremor_x
            eye_y += tremor_y
        else:
            # Idle output stays inside the drift envelope, which a saccade's
            # overshoot could otherwise poke through by a hair. Pinned by
            # tests/test_state.py::test_idle_drift_stays_within_amplitude_bounds.
            eye_x = _clamp(eye_x, -self._idle_amplitude, self._idle_amplitude)
            eye_y = _clamp(eye_y, -self._idle_amplitude * 0.5, self._idle_amplitude * 0.5)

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
            expression, mouth = "attentive", "smile"
        else:
            expression, mouth = "idle", "smile"

        # The mouth follows what is going on: talking, listening, or the
        # feeling of what was just said.
        mouth_open = 0.0
        if speaking:
            self._mood, self._mood_until = mood, now_s + self._mood_hold_s
            if level is None:  # no loudness in the feed: two detuned waves
                wave = 0.6 * math.sin(2 * math.pi * 4.3 * now_s) + 0.4 * math.sin(2 * math.pi * 6.7 * now_s + 1.0)
                level = 0.5 + 0.6 * wave
            # Opens at once, closes gradually, so syllables don't chatter.
            mouth_open = max(_clamp(level, 0.0, 1.0), self._mouth_open - 5.0 * dt)
            mouth = "talk"
        elif listening:
            mouth = "neutral"
        elif now_s < self._mood_until and self._mood != "neutral":
            mouth = "big_smile" if self._mood == "happy" else "neutral"

        self._mouth_open = mouth_open

        return RenderParams(
            eye_x=_clamp(eye_x, -1.0, 1.0),
            eye_y=_clamp(eye_y, -1.0, 1.0),
            eye_openness=eye_openness,
            mouth=mouth,
            expression=expression,
            camera_active=face is not None,
            breathing_offset=self._breathing(now_s),
            mouth_open=mouth_open,
            attention=self._attention,
            head_x=_clamp(self._head_x, -1.0, 1.0),
            head_y=_clamp(self._head_y, -1.0, 1.0),
        )
