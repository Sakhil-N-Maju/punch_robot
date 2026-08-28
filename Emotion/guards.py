"""Runtime guards against the failure modes that produce *confident garbage*
rather than an error.

This pipeline's characteristic failure is not a crash. It is a working-
looking service that greets strangers by the wrong name, because a
preprocessing mistake collapsed every embedding onto the same point. These
checks exist to turn that silent failure into a loud one.

All of them are cheap (a min/max, a dot product) and run in the hot loop.
"""

import logging
import time

import numpy as np

log = logging.getLogger("guards")


class GuardError(RuntimeError):
    """A guard tripped. Fail loudly rather than degrade silently."""


def assert_uint8_nhwc(arr, who="input"):
    """Half of the RK3588 silent-garbage bug is handing RKNN an NCHW tensor
    when it expects NHWC. RKNN does not complain -- it happily reinterprets
    the memory. Catch it by shape: a real image tensor has 1 or 3 channels
    LAST, and a 3-channel-first tensor is almost certainly NCHW."""
    a = np.asarray(arr)
    if a.dtype != np.uint8:
        raise GuardError(
            f"{who}: expected uint8 input (the uint8 contract -- see "
            f"backends.py), got {a.dtype}. Application code must not "
            f"normalise; normalisation is compiled into the RKNN model.")
    if a.ndim not in (3, 4):
        raise GuardError(f"{who}: expected HWC or NHWC, got shape {a.shape}")
    hwc = a.shape[1:] if a.ndim == 4 else a.shape
    if hwc[-1] not in (1, 3):
        raise GuardError(
            f"{who}: last axis is {hwc[-1]}, expected 1 or 3 channels. "
            f"Shape {a.shape} looks like NCHW -- this backend takes NHWC.")
    if hwc[0] == 3 and hwc[-1] == 3 and a.ndim == 4:
        # 3x3xN is pathological but ambiguous; only warn.
        log.warning("%s: ambiguous 3-channel-first-and-last shape %s", who, a.shape)
    return a


def assert_dynamic_range(arr, min_range, who="input"):
    """Reject near-constant input tensors.

    A uint8 frame of a real scene spans most of [0, 255]. A tensor with
    almost no spread means one of:
      - the camera is dead / disconnected / lens-capped,
      - a normalisation was applied that should not have been (the
        [-1.008, -0.992] collapse described in backends.py),
      - the frame buffer was never written.
    All three produce identical embeddings for every face, which is exactly
    the bug this module exists to prevent."""
    a = np.asarray(arr)
    spread = int(a.max()) - int(a.min())
    if spread < min_range:
        raise GuardError(
            f"{who}: input dynamic range is {spread} (< {min_range}). "
            f"The tensor is nearly constant -- dead camera, or the input was "
            f"normalised before reaching the backend. Refusing to infer on it, "
            f"because this failure returns confident garbage rather than an error.")
    return a


def l2_normalise(v, eps=1e-10):
    """Project onto the unit hypersphere. ArcFace embeddings are only
    comparable by cosine similarity after this."""
    v = np.asarray(v, dtype=np.float32)
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + eps)


def cosine(a, b):
    """Cosine similarity of two already-L2-normalised vectors."""
    return float(np.dot(np.asarray(a).ravel(), np.asarray(b).ravel()))


class EmbeddingCollapseDetector:
    """Watches embeddings from *different* live tracks.

    Two different people standing in front of the robot must not produce
    near-identical embeddings. If they do, the recogniser has collapsed
    (double normalisation, wrong layout, a botched INT8 quantisation) and
    every identity decision downstream is worthless. We cannot fix it at
    runtime, but we can refuse to keep pretending it works.

    Deliberately keyed on track_id: two embeddings from the *same* track
    being near-identical is correct and expected.
    """

    def __init__(self, threshold=0.97, window=8):
        self.threshold = threshold
        self.window = window
        self._recent = []          # [(track_id, embedding)]
        self.collapsed = False
        self._last_warn = 0.0

    def observe(self, track_id, embedding):
        """Returns True if the recogniser looks healthy, False if collapsed."""
        for other_id, other in self._recent:
            if other_id == track_id:
                continue
            if cosine(embedding, other) >= self.threshold:
                self.collapsed = True
                now = time.monotonic()
                if now - self._last_warn > 10.0:
                    self._last_warn = now
                    log.error(
                        "EMBEDDING COLLAPSE: tracks %s and %s produced embeddings "
                        "with cosine >= %.2f. Distinct faces are being mapped to "
                        "the same point. Identity output is NOT trustworthy. "
                        "Check preprocessing (uint8 contract) and re-run "
                        "tools/verify_conversion.py.",
                        track_id, other_id, self.threshold)
        self._recent.append((track_id, np.asarray(embedding)))
        if len(self._recent) > self.window:
            self._recent.pop(0)
        return not self.collapsed


def read_thermal_c(zone_path):
    """Read a Linux thermal zone's temperature in Celsius, or None if the
    path is empty, missing, or unreadable.

    RK3588 board images expose several zones under
    /sys/class/thermal/thermal_zoneN/temp -- which one corresponds to the
    SoC/NPU varies by board and image, so the path is a config value
    (EMOTION_THERMAL_ZONE), not a guess baked in here. An empty or wrong
    path must never crash the service; it just means this optional guard
    stays off, same as any other unverified-on-this-hardware feature in this
    module (see README "What could not be verified here")."""
    if not zone_path:
        return None
    try:
        with open(zone_path, "r") as f:
            raw = f.read().strip()
        value = float(raw)
    except (OSError, ValueError):
        return None
    # Most kernels report millidegrees C (e.g. 45000); a few report whole
    # degrees. A real SoC temperature is never above 1000 C either way, so
    # this distinguishes the two without needing a per-board config flag.
    return value / 1000.0 if value > 1000 else value


class ThermalGuard:
    """Optional soft throttle: if the SoC gets hot, slow the loop down and
    say so loudly, rather than let the board hard-throttle (or worse, brown
    out) silently under a sustained 15 fps vision workload.

    Disabled by default (EMOTION_THERMAL_ZONE unset) -- not every board
    image exposes the same thermal-zone layout, and this must be something a
    deployer opts into once they know the right path for their board, not
    something this module guesses at and gets wrong.
    """

    def __init__(self, zone_path, warn_c, max_c, check_interval_s=5.0,
                clock=time.monotonic):
        self.zone_path = zone_path
        self.warn_c = warn_c
        self.max_c = max_c
        self.check_interval_s = check_interval_s
        self.clock = clock
        self._last_check = float("-inf")
        self._warned = False
        self._throttled = False

    def period_multiplier(self):
        """Call once per frame loop iteration. Returns a multiplier >= 1.0
        for the target frame period: 1.0 means run at the configured
        target_fps, 1.5 means the loop should sleep 50% longer this frame
        because the SoC is over its throttle point."""
        if not self.zone_path:
            return 1.0
        now = self.clock()
        if now - self._last_check < self.check_interval_s:
            return 1.5 if self._throttled else 1.0
        self._last_check = now

        temp = read_thermal_c(self.zone_path)
        if temp is None:
            return 1.0  # unreadable this time; do not throttle on a guess

        if temp >= self.max_c:
            if not self._throttled:
                log.warning(
                    "SoC at %.1f C (throttle point %.0f C) -- halving frame "
                    "rate until it cools. This is a stopgap, not a fix: if it "
                    "triggers often the board needs better airflow or a lower "
                    "target_fps, not a permanent software throttle.",
                    temp, self.max_c)
            self._throttled = True
        elif temp < self.warn_c:
            if self._throttled:
                log.info("SoC back to %.1f C -- resuming target_fps", temp)
            self._throttled = False
            self._warned = False
        elif not self._warned:
            log.warning("SoC at %.1f C, approaching the %.0f C throttle point",
                        temp, self.max_c)
            self._warned = True

        return 1.5 if self._throttled else 1.0
