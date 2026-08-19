"""IoU tracker: stable per-person IDs across frames.

Why a tracker exists at all in a module whose output is mostly a boolean:
recognition is expensive and detection is cheap. Detect and track every
frame (that is what drives the eyes on the face LCD); compute an embedding
only when a *new* track appears, then latch the identity to the track ID.
For a visitor standing at the kiosk for a minute at 15 fps that is one
embedding instead of ~900 -- roughly a 100x reduction in recognition load,
which is what makes the more accurate FP16 recogniser affordable.

Deliberately simple: greedy IoU association, no Kalman filter, no appearance
model. At 0.5-2 m with 1-3 faces and 15 fps, faces move a few pixels between
frames and IoU is unambiguous. A Kalman filter would add tuning surface and
a failure mode for no measurable gain at this scale. Revisit only if
on-device testing shows ID switches.
"""

import itertools

import numpy as np


def iou(a, b):
    """Intersection-over-union of two (x1, y1, x2, y2) boxes."""
    ix1 = max(a[0], b[0])
    iy1 = max(a[1], b[1])
    ix2 = min(a[2], b[2])
    iy2 = min(a[3], b[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    if inter <= 0.0:
        return 0.0
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    return float(inter / (area_a + area_b - inter + 1e-9))


class Track:
    """One tracked face. `det` is always the most recent Detection."""

    __slots__ = ("id", "det", "age", "missed", "hits")

    def __init__(self, track_id, det):
        self.id = track_id
        self.det = det
        self.age = 0        # frames since the track was created
        self.missed = 0     # consecutive frames without a matching detection
        self.hits = 1       # frames where it did match

    @property
    def box(self):
        return (self.det.x1, self.det.y1, self.det.x2, self.det.y2)

    def __repr__(self):
        return f"<Track {self.id} hits={self.hits} missed={self.missed}>"


class IoUTracker:
    def __init__(self, iou_thr=0.3, max_missed=8):
        self.iou_thr = iou_thr
        self.max_missed = max_missed
        self.tracks = []
        self._ids = itertools.count(1)

    def update(self, detections):
        """Associate this frame's detections with existing tracks.

        Returns (live_tracks, new_track_ids). Tracks are returned in
        descending face-area order, so `[0]` is the primary/engaged visitor.
        """
        for t in self.tracks:
            t.age += 1

        # Greedy association by descending IoU. With <=3 faces this is
        # equivalent to the Hungarian assignment and far easier to read.
        pairs = []
        for ti, t in enumerate(self.tracks):
            for di, d in enumerate(detections):
                score = iou(t.box, (d.x1, d.y1, d.x2, d.y2))
                if score >= self.iou_thr:
                    pairs.append((score, ti, di))
        pairs.sort(reverse=True)

        used_tracks, used_dets = set(), set()
        for _score, ti, di in pairs:
            if ti in used_tracks or di in used_dets:
                continue
            used_tracks.add(ti)
            used_dets.add(di)
            t = self.tracks[ti]
            t.det = detections[di]
            t.missed = 0
            t.hits += 1

        for ti, t in enumerate(self.tracks):
            if ti not in used_tracks:
                t.missed += 1

        new_ids = []
        for di, d in enumerate(detections):
            if di not in used_dets:
                t = Track(next(self._ids), d)
                self.tracks.append(t)
                new_ids.append(t.id)

        # Drop tracks that have been missing too long. max_missed frames at
        # 15 fps is about half a second -- long enough to ride out a blink,
        # a turned head or a glare frame, short enough that the next visitor
        # does not inherit the last one's identity.
        self.tracks = [t for t in self.tracks if t.missed <= self.max_missed]
        self.tracks.sort(key=lambda t: t.det.area, reverse=True)
        return self.tracks, new_ids

    def visible(self):
        """Tracks matched on the current frame (missed == 0)."""
        return [t for t in self.tracks if t.missed == 0]

    def primary(self, min_px=0):
        """Largest currently-visible face -- the engaged visitor."""
        for t in self.visible():
            if t.det.width >= min_px:
                return t
        return None

    def reset(self):
        self.tracks = []


def bbox_center_normalised(det, frame_w, frame_h, deadzone=0.0):
    """Gaze target for Animation/: face-box centre in [-1, 1], origin at the
    frame centre.

    x = -1 is the far left of the frame, +1 the far right; y = -1 is the top.
    This maps directly onto an eye-offset for the face LCD, so the animation
    side only has to Lerp toward it -- no coordinate maths, no knowledge of
    the camera resolution.

    The deadzone stops the eyes twitching on sub-pixel detector noise when
    someone is standing still and roughly centred.
    """
    cx, cy = det.center
    x = (cx / max(frame_w, 1)) * 2.0 - 1.0
    y = (cy / max(frame_h, 1)) * 2.0 - 1.0
    if abs(x) < deadzone:
        x = 0.0
    if abs(y) < deadzone:
        y = 0.0
    return float(np.clip(x, -1.0, 1.0)), float(np.clip(y, -1.0, 1.0))
