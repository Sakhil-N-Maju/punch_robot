"""Temporal smoothing + hysteresis for the face-detection/greeting-trigger
signal, and the gaze target that drives the face LCD's eyes.

Design goals (unchanged since the 2026-08-17 rewrite):
- Never guess: default is "no face". A face is only reported once it has
  been seen consistently for switch_hold_s.
- No flicker: face_detected only flips after switch_hold_s of consistent
  evidence in the new direction.
- Graceful no-face: a brief dropout (occlusion, blink, glare) within
  no_face_grace_s is bridged rather than immediately reported as gone.

ADDED 2026-08-19: `gaze`, a normalised (x, y) target in [-1, 1] with the
origin at the frame centre. Note what is deliberately NOT done here: no
smoothing, no easing, no velocity limit. The gaze value is the raw latest
measurement, because the consumer (Animation/, at 60 fps) must Lerp toward
it in its own render loop. Smoothing it twice -- once here at 15 Hz, again
there at 60 Hz -- produces eyes that lag noticeably behind the visitor. The
publisher's job is to deliver the newest target; the animator's job is to
move gracefully toward it.

Pure Python, no hardware deps -- unit-testable anywhere.
"""

import time


class FaceTrigger:
    def __init__(self, cfg, clock=time.monotonic):
        self.cfg = cfg
        self.clock = clock
        self._detected = False          # debounced, public state
        self._last_seen_ts = None       # last frame a face was actually seen
        self._candidate = False         # raw, un-debounced instantaneous reading
        self._candidate_since = clock()
        self._position = None
        self._gaze = None               # (x, y) in [-1, 1], None when no face

    def update(self, face, frame_width, frame_height=None):
        """face: anything indexable as (x1, y1, x2, y2, ...) in frame pixel
        coords -- a scrfd.Detection or a plain tuple -- or None.

        Returns the current state dict (also available via .snapshot()).
        """
        now = self.clock()
        raw_present = face is not None
        frame_height = frame_height or getattr(self.cfg, "frame_height", None) or frame_width

        if raw_present:
            self._last_seen_ts = now
            x1, y1, x2, y2 = face[0], face[1], face[2], face[3]
            cx = (x1 + x2) / 2.0
            cy = (y1 + y2) / 2.0

            frac = cx / frame_width if frame_width else 0.5
            if frac < self.cfg.left_frac:
                self._position = "left"
            elif frac > self.cfg.right_frac:
                self._position = "right"
            else:
                self._position = "center"

            self._gaze = self._normalise_gaze(cx, cy, frame_width, frame_height)

        # bridge brief dropouts before treating the face as gone. The gaze
        # target is *held*, not zeroed, through the bridge -- snapping the
        # eyes to centre for one blink and back again looks like a twitch.
        face_present_bridged = raw_present or (
            self._last_seen_ts is not None
            and (now - self._last_seen_ts) < self.cfg.no_face_grace_s
        )

        if face_present_bridged != self._candidate:
            self._candidate = face_present_bridged
            self._candidate_since = now

        held_long_enough = (now - self._candidate_since) >= self.cfg.switch_hold_s
        if self._candidate != self._detected and held_long_enough:
            self._detected = self._candidate
            if not self._detected:
                self._position = None
                self._gaze = None

        return self.snapshot()

    def _normalise_gaze(self, cx, cy, w, h):
        dz = getattr(self.cfg, "gaze_deadzone", 0.0)
        # float() because box coords arrive as numpy scalars and numpy floats
        # are not JSON-serialisable -- this payload goes straight to json.dumps.
        x = float((cx / w) * 2.0 - 1.0) if w else 0.0
        y = float((cy / h) * 2.0 - 1.0) if h else 0.0
        if abs(x) < dz:
            x = 0.0
        if abs(y) < dz:
            y = 0.0
        return (max(-1.0, min(1.0, x)), max(-1.0, min(1.0, y)))

    def snapshot(self):
        gaze = None
        if self._detected and self._gaze is not None:
            gaze = {"x": round(self._gaze[0], 4), "y": round(self._gaze[1], 4)}
        return {
            "face_detected": bool(self._detected),
            "position": self._position if self._detected else None,
            "gaze": gaze,
        }
