"""Unit tests for SCRFD decode + NMS + landmark decode (no hardware needed)."""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import scrfd  # noqa: E402


def synthetic_outputs(input_size=640, cy=40, cx=40, score=0.9, stride=8, kps=False):
    s = input_size // stride
    sc = np.zeros((s, s, 2), np.float32)
    bb = np.zeros((s, s, 8), np.float32)
    sc[cy, cx, 0] = score
    bb[cy, cx, :4] = [10, 10, 10, 10]  # l,t,r,b in stride units
    out = {"score8": sc, "bbox8": bb}
    if kps:
        kp = np.zeros((s, s, 20), np.float32)
        # 5 (dx, dy) offsets in stride units from the anchor centre
        kp[cy, cx, :10] = [-4, -5, 4, -5, 0, 0, -3, 5, 3, 5]
        out["kps8"] = kp
    return out


def test_decodes_single_face():
    dets = scrfd.decode(synthetic_outputs(), input_size=640, score_thr=0.5)
    assert len(dets) == 1
    d = dets[0]
    # center = (40*8, 40*8) = (320, 320); distances 10*8 = 80 px
    assert (d.x1, d.y1, d.x2, d.y2) == (240, 240, 400, 400)
    assert abs(d.score - 0.9) < 1e-6
    assert d[4] == d.score          # index 4 stays the score, as in v2 code
    assert d.kps is None            # no landmark head in this fixture


def test_below_threshold_returns_nothing():
    dets = scrfd.decode(synthetic_outputs(score=0.3), score_thr=0.5)
    assert dets == []


def test_nms_merges_overlapping():
    out = synthetic_outputs()
    out["score8"][40, 41, 0] = 0.8            # heavily overlapping neighbor
    out["bbox8"][40, 41, :4] = [10, 10, 10, 10]
    dets = scrfd.decode(out, score_thr=0.5, nms_thr=0.4)
    assert len(dets) == 1
    assert abs(dets[0][4] - 0.9) < 1e-6       # kept the higher score


def test_decodes_landmarks_when_head_present():
    dets = scrfd.decode(synthetic_outputs(kps=True), score_thr=0.5)
    assert len(dets) == 1
    kps = dets[0].kps
    assert kps is not None and kps.shape == (5, 2)
    # anchor centre (320, 320) + offset * stride
    expected = np.array([[320 - 32, 320 - 40], [320 + 32, 320 - 40],
                         [320, 320], [320 - 24, 320 + 40], [320 + 24, 320 + 40]],
                        dtype=np.float32)
    assert np.allclose(kps, expected), kps


def test_accepts_list_outputs_from_backends():
    """backends.py returns a list; the older code passed a dict. Both must work."""
    out = synthetic_outputs(kps=True)
    as_list = list(out.values())
    assert len(scrfd.decode(as_list, score_thr=0.5)) == 1


def test_to_frame_coords_scales_box_and_landmarks():
    det = scrfd.decode(synthetic_outputs(kps=True), score_thr=0.5)[0]
    scaled = scrfd.to_frame_coords(det, 0.5)
    assert scaled.x1 == det.x1 * 2
    assert np.allclose(scaled.kps, det.kps * 2)
    assert scaled.score == det.score


def flat_outputs(**kw):
    """The layout REAL SCRFD ONNX emits: 2-D `(H*W*A, C)` per head.

    Every fixture above is in the "grid" layout `(H, W, C*A)`, which is what
    an RKNN conversion is expected to produce. Until 2026-09-15 that was the
    only layout the tests covered *and* the only one `_group_outputs`
    accepted, so `EMOTION_BACKEND=onnx` silently decoded nothing on every
    frame and every test still passed. These fixtures exist so that cannot
    happen again.

    Built by inverting the exact reshape `_group_outputs` performs, so a
    disagreement between the two layouts is a bug in the grouping rather
    than in two hand-written fixtures drifting apart.
    """
    grid = synthetic_outputs(**kw)
    flat = {}
    for name, a in grid.items():
        s, _, ca = a.shape
        flat[name] = a.reshape(s * s * scrfd.NUM_ANCHORS, ca // scrfd.NUM_ANCHORS)
    return flat


def test_decodes_flat_onnx_layout():
    """The regression: real ONNX heads are (N,1)/(N,4)/(N,10), not (H,W,C)."""
    flat = flat_outputs(kps=True)
    assert flat["score8"].shape == (80 * 80 * 2, 1)
    assert flat["bbox8"].shape == (80 * 80 * 2, 4)
    assert flat["kps8"].shape == (80 * 80 * 2, 10)
    dets = scrfd.decode(flat, input_size=640, score_thr=0.5)
    assert len(dets) == 1, "flat ONNX outputs decoded to nothing"
    assert (dets[0].x1, dets[0].y1, dets[0].x2, dets[0].y2) == (240, 240, 400, 400)


def test_flat_and_grid_layouts_agree():
    grid = scrfd.decode(synthetic_outputs(kps=True), score_thr=0.5)
    flat = scrfd.decode(flat_outputs(kps=True), score_thr=0.5)
    assert len(grid) == len(flat) == 1
    g, f = grid[0], flat[0]
    assert (g.x1, g.y1, g.x2, g.y2) == (f.x1, f.y1, f.x2, f.y2)
    assert abs(g.score - f.score) < 1e-6
    assert np.allclose(g.kps, f.kps)


def test_flat_score_head_survives_a_trailing_squeeze():
    """A (N, 1) score head that reaches us as (N,) must still be grouped.

    This is the precise shape that np.squeeze() used to destroy -- the bug
    was invisible because a dropped score head means an empty `grouped`,
    which means an empty list, which looks exactly like "no face here".
    """
    flat = flat_outputs(kps=True)
    flat["score8"] = flat["score8"].reshape(-1)     # (N,), as if squeezed
    assert len(scrfd.decode(flat, score_thr=0.5)) == 1


def test_batch_dimension_is_stripped():
    flat = {k: v[None, ...] for k, v in flat_outputs(kps=True).items()}
    assert flat["score8"].shape[0] == 1
    assert len(scrfd.decode(flat, score_thr=0.5)) == 1


def test_unrecognisable_head_is_skipped_not_fatal():
    """A head whose length is not side*side*A is not a stride we know; it
    must be ignored rather than crash the whole frame."""
    flat = flat_outputs(kps=True)
    flat["junk"] = np.zeros((1234, 4), np.float32)   # not square * anchors
    assert len(scrfd.decode(flat, score_thr=0.5)) == 1


def test_detection_geometry_helpers():
    d = scrfd.Detection(10.0, 20.0, 40.0, 60.0, 0.9)
    assert d.width == 30 and d.height == 40
    assert d.area == 1200
    assert d.center == (25.0, 40.0)


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"ok  {name}")
    print("all scrfd tests passed")
