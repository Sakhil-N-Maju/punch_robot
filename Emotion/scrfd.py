"""SCRFD output decoding (face detection + 5-point landmarks).

Public SCRFD ONNX (500m / 2.5g / 10g -- selectable, see config.py), converted
to .rknn via RKNN-Toolkit2 for AXON's NPU. The model's raw heads per stride
(8/16/32) are: scores (2 anchors), bbox distances (4 per anchor), landmarks
(10 per anchor = 5 points x/y).

CHANGED 2026-08-19: landmarks are now decoded, not discarded. The earlier
build dropped them deliberately because the module did no identity work; one-
shot recognition needs them for ArcFace alignment (see align.py) and the
privacy posture changed from "no identification, ever" to "consented
enrolment only" -- see README "Consent policy" and notes.md.

NOTE: output tensor names/order can vary between conversions -- verify
against the actual .rknn on AXON. We therefore group outputs by SHAPE, not
by name, which is robust to that.

TWO OUTPUT LAYOUTS, AND WHY BOTH ARE HANDLED (fixed 2026-09-15)
---------------------------------------------------------------
The same nine heads reach this module in two different shapes depending on
where they came from:

  * **flat** -- what real SCRFD ONNX emits, and therefore what
    `EMOTION_BACKEND=onnx` produces: 2-D `(H*W*A, C)` per head, i.e.
    `(12800, 1)`, `(12800, 4)`, `(12800, 10)` for stride 8 at 640 input.
  * **grid** -- 4-D NHWC that squeezes to `(H, W, C*A)`, which is what an
    RKNN conversion is expected to give (unverified -- no board).

Until 2026-09-15 this function squeezed every array and kept only
`ndim == 3`. A flat score head is `(N, 1)`, which squeezes to `(N,)` and was
dropped; the bbox and kps heads stayed 2-D and were dropped too. Nothing
was ever grouped, so `decode()` returned `[]` for every frame, always, with
no error anywhere -- the off-board path in README "Testing with real
photos, no board" detected nothing at all. The unit tests did not catch it
because their fixtures were built in the grid layout, encoding the same
assumption as the code; `tests/test_scrfd.py` now covers both layouts and
asserts they agree.

The grid branch is kept exactly as it was, because which layout RKNN
actually produces has still never been checked on hardware.
"""

from typing import NamedTuple, Optional

import numpy as np

STRIDES = (8, 16, 32)
NUM_ANCHORS = 2  # per spatial position, both with ratio 1.0
NUM_KPS = 5      # SCRFD's *_bnkps variants emit 5 landmarks per face


class Detection(NamedTuple):
    """One detected face.

    Indexes 0..4 are (x1, y1, x2, y2, score) so `det[4]` still reads the
    score the way the pre-landmark code did. `kps` is (5, 2) float32 in the
    same coordinate space as the box, or None if the model has no landmark
    head (plain SCRFD without -bnkps).
    """
    x1: float
    y1: float
    x2: float
    y2: float
    score: float
    kps: Optional[np.ndarray] = None

    @property
    def width(self):
        return self.x2 - self.x1

    @property
    def height(self):
        return self.y2 - self.y1

    @property
    def area(self):
        return max(0.0, self.width) * max(0.0, self.height)

    @property
    def center(self):
        return ((self.x1 + self.x2) / 2.0, (self.y1 + self.y2) / 2.0)


def _group_outputs(outputs, input_size):
    """Group raw output arrays by stride.

    Accepts either a list of arrays (what backends.py returns) or the
    {name: array} dict the older code used -- both are in circulation in
    tests and tools, and the grouping is by shape either way.
    """
    arrays = outputs.values() if isinstance(outputs, dict) else outputs
    grouped = {}
    for arr in arrays:
        a = np.asarray(arr)

        # Drop BATCH dimensions only. np.squeeze() cannot be used here: it
        # would also collapse the trailing size-1 axis of a flat score head
        # (N, 1) -> (N,), which is exactly the bug this function had.
        while a.ndim > 1 and a.shape[0] == 1:
            a = a[0]
        if a.ndim == 1:                      # a (N, 1) head that arrived squeezed
            a = a[:, None]

        if a.ndim == 3:                      # grid layout: (H, W, C*A)
            h, w, c = a.shape
        elif a.ndim == 2:                    # flat layout: (H*W*A, C)
            n, c = a.shape
            # A flat head is square by construction: N = side*side*A.
            side = int(round((n / NUM_ANCHORS) ** 0.5))
            if side <= 0 or side * side * NUM_ANCHORS != n:
                continue
            h = w = side
            # Row-major reshape preserves the (y, x, anchor) interleave that
            # _anchor_centers() reproduces with np.repeat(..., NUM_ANCHORS),
            # so both layouts land in the same element order downstream.
            a = a.reshape(h, w, c * NUM_ANCHORS)
            c = c * NUM_ANCHORS
        else:
            continue

        if h == 0:
            continue
        stride = input_size // h
        if stride not in STRIDES:
            continue
        slot = grouped.setdefault(stride, {})
        if c == NUM_ANCHORS:
            slot["score"] = a
        elif c == 4 * NUM_ANCHORS:
            slot["bbox"] = a
        elif c == 2 * NUM_KPS * NUM_ANCHORS:
            slot["kps"] = a
    return grouped


def _anchor_centers(h, w, stride):
    ys, xs = np.mgrid[:h, :w]
    centers = np.stack([xs, ys], axis=-1).astype(np.float32) * stride
    # repeat per anchor -> (h*w*NUM_ANCHORS, 2)
    return np.repeat(centers.reshape(-1, 2), NUM_ANCHORS, axis=0)


def _distance2bbox(centers, dists):
    """SCRFD regresses distances from the anchor centre to each box edge
    (left, top, right, bottom), in stride units. Not offsets, not w/h."""
    return np.stack([
        centers[:, 0] - dists[:, 0], centers[:, 1] - dists[:, 1],
        centers[:, 0] + dists[:, 2], centers[:, 1] + dists[:, 3],
    ], axis=-1)


def _distance2kps(centers, dists):
    """Landmarks are regressed the same way: (dx, dy) per point from the
    anchor centre, in stride units. Returns (N, 5, 2)."""
    xs = centers[:, 0:1] + dists[:, 0::2]
    ys = centers[:, 1:2] + dists[:, 1::2]
    return np.stack([xs, ys], axis=-1)


def _nms(boxes, scores, thr):
    idx = scores.argsort()[::-1]
    keep = []
    while idx.size:
        i = idx[0]
        keep.append(i)
        if idx.size == 1:
            break
        xx1 = np.maximum(boxes[i, 0], boxes[idx[1:], 0])
        yy1 = np.maximum(boxes[i, 1], boxes[idx[1:], 1])
        xx2 = np.minimum(boxes[i, 2], boxes[idx[1:], 2])
        yy2 = np.minimum(boxes[i, 3], boxes[idx[1:], 3])
        inter = np.maximum(0, xx2 - xx1) * np.maximum(0, yy2 - yy1)
        area_i = (boxes[i, 2] - boxes[i, 0]) * (boxes[i, 3] - boxes[i, 1])
        areas = (boxes[idx[1:], 2] - boxes[idx[1:], 0]) * (boxes[idx[1:], 3] - boxes[idx[1:], 1])
        iou = inter / (area_i + areas - inter + 1e-9)
        idx = idx[1:][iou <= thr]
    return keep


def decode(outputs, input_size=640, score_thr=0.55, nms_thr=0.4):
    """Return a list of Detection in detector-input pixel coords."""
    grouped = _group_outputs(outputs, input_size)
    all_boxes, all_scores, all_kps = [], [], []

    for stride, heads in grouped.items():
        if "score" not in heads or "bbox" not in heads:
            continue
        h, w, _ = heads["score"].shape
        scores = heads["score"].reshape(-1)                      # (h*w*A,)
        dists = heads["bbox"].reshape(-1, 4) * stride            # l,t,r,b
        centers = _anchor_centers(h, w, stride)

        mask = scores >= score_thr
        if not mask.any():
            continue
        c, d, s = centers[mask], dists[mask], scores[mask]
        all_boxes.append(_distance2bbox(c, d))
        all_scores.append(s)

        if "kps" in heads:
            kd = heads["kps"].reshape(-1, 2 * NUM_KPS)[mask] * stride
            all_kps.append(_distance2kps(c, kd))
        else:
            all_kps.append(np.full((mask.sum(), NUM_KPS, 2), np.nan, np.float32))

    if not all_boxes:
        return []

    boxes = np.concatenate(all_boxes)
    scores = np.concatenate(all_scores)
    kps = np.concatenate(all_kps)
    keep = _nms(boxes, scores, nms_thr)

    out = []
    for i in keep:
        k = kps[i]
        out.append(Detection(*boxes[i], float(scores[i]),
                             None if np.isnan(k).any() else k.astype(np.float32)))
    return out


def letterbox(frame, size):
    """Resize keeping aspect ratio, pad to size x size. Returns (img, scale).

    Padding is bottom/right only, so mapping a detection back to frame
    coordinates is a plain divide by `scale` -- no offset to forget.
    """
    import cv2
    h, w = frame.shape[:2]
    scale = size / max(h, w)
    nh, nw = int(round(h * scale)), int(round(w * scale))
    resized = cv2.resize(frame, (nw, nh))
    canvas = np.zeros((size, size, 3), dtype=frame.dtype)
    canvas[:nh, :nw] = resized
    return canvas, scale


def to_frame_coords(det, scale):
    """Map a Detection from detector-input pixels back to frame pixels.

    Landmarks are mapped too, so alignment can crop from the full-resolution
    frame rather than the downscaled detector input (see align.align_face).
    """
    if scale == 1.0:
        return det
    return Detection(
        det.x1 / scale, det.y1 / scale, det.x2 / scale, det.y2 / scale,
        det.score,
        None if det.kps is None else (det.kps / scale).astype(np.float32),
    )
