"""Camera capture. Frames live in RAM only -- never written to disk, never
encoded to video, never leave this process except as the face signal
(face_detected / position / gaze / name), never raw pixels.

AXON is not a Raspberry Pi, so the Picamera2/libcamera stack this module
used in the earlier Pi+Hailo design doesn't apply here. CSI vs. USB camera
is still an open hardware decision (see Architecture/ARCHITECTURE.md §8) --
this defaults to OpenCV's V4L2 backend, which works out of the box for USB
UVC webcams (the documented safer fallback) and *may* also work for a CSI
camera if Vicharak exposes it as a /dev/video node. Confirm against AXON's
actual camera SDK once hardware is in hand, and swap this class for a
vendor-specific capture path if V4L2 doesn't cover CSI.

Everything here returns uint8 RGB HWC -- the uint8 contract (backends.py)
starts at the camera.
"""

import numpy as np


class USBCamera:
    """OpenCV VideoCapture wrapper (V4L2 backend)."""

    def __init__(self, width, height, device=0):
        import cv2
        # A device given as "0" means index 0; anything else is a path
        # like /dev/video2.
        dev = int(device) if str(device).isdigit() else str(device)
        self.cap = cv2.VideoCapture(dev)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        # Keep the queue shallow: a backlogged buffer means the eyes track
        # where the visitor *was*, which reads as the robot being slow.
        try:
            self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        except Exception:
            pass
        if not self.cap.isOpened():
            raise RuntimeError(f"could not open camera device {device}")

    def frame(self):
        import cv2
        ok, bgr = self.cap.read()
        if not ok:
            raise RuntimeError("camera read failed")
        return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)  # keep RGB convention used downstream

    def close(self):
        self.cap.release()


class MockCamera:
    """Synthetic frames for dev machines without a camera.

    Not flat noise: a moving blob on a textured background, so the dynamic-
    range guard (guards.assert_dynamic_range) sees something a real camera
    could plausibly produce and the alignment stage gets non-uniform pixels
    to warp.
    """

    def __init__(self, width, height):
        self.w, self.h = width, height
        self._rng = np.random.default_rng(0)
        yy, xx = np.mgrid[:height, :width]
        self._bg = ((xx * 0.3 + yy * 0.2) % 200).astype(np.uint8)
        self._t = 0

    def frame(self):
        self._t += 1
        img = np.stack([self._bg, np.roll(self._bg, 7, 1), np.roll(self._bg, 13, 0)], -1)
        noise = self._rng.integers(0, 24, img.shape, dtype=np.uint8)
        return np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)

    def close(self):
        pass
