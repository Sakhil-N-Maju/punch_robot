"""Camera capture for beacon detection -- deliberately mirrors
Emotion/capture.py's USBCamera/MockCamera split (same reasoning: keep the
one part that needs real hardware behind a tiny interface so everything
downstream can be tested without a camera attached).

UNVERIFIED (see README "What could not be verified here"): whether
Navigation/ gets its own USB camera or shares Emotion/'s. Sharing one
cv2.VideoCapture handle between two independent services is not safe (only
one process can hold the device), so as written this assumes Navigation/
has its own camera. If it turns out to share Emotion/'s, this needs to
become a consumer of Emotion/'s frames (or its detections) instead of
opening a device itself -- flagged, not resolved, here.
"""

import time


class USBCamera:
    """Thin wrapper around cv2.VideoCapture. Only imports cv2 when
    constructed, so nothing else in this module requires it at import time."""

    def __init__(self, device_index=0, width=640, height=480):
        import cv2  # local import: keep cv2 optional for pure-logic callers
        self._cv2 = cv2
        self._cap = cv2.VideoCapture(device_index)
        if width:
            self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        if height:
            self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        if not self._cap.isOpened():
            raise RuntimeError(f"could not open camera device {device_index}")

    def read(self):
        """Returns (frame_bgr, timestamp_s) or (None, timestamp_s) on a
        dropped/failed read -- callers should treat None as "no frame this
        tick", not a fatal error (matches Emotion/capture.py's contract)."""
        ok, frame = self._cap.read()
        now = time.monotonic()
        return (frame if ok else None), now

    def close(self):
        self._cap.release()


class MockCamera:
    """Replays a fixed sequence of frames (e.g. synthetic ArUco-marker
    images, or None for "no frame") on each read() call, holding the last
    frame once the sequence is exhausted. Used by tests and
    beacon_service.py --mock; never touches cv2.VideoCapture or any real
    device."""

    def __init__(self, frames, frame_interval_s=1.0 / 15):
        self._frames = list(frames)
        self._idx = 0
        self._interval = frame_interval_s

    def read(self):
        if self._frames:
            frame = self._frames[min(self._idx, len(self._frames) - 1)]
            self._idx += 1
        else:
            frame = None
        return frame, time.monotonic()

    def close(self):
        pass
