"""Unit tests for the guards that turn silent garbage into a loud failure.

Each test here corresponds to a real, documented RK3588 failure mode rather
than a hypothetical one -- see backends.py's "uint8 contract" comment.
"""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import guards  # noqa: E402


def frame(v=None, shape=(112, 112, 3)):
    if v is None:
        return np.random.default_rng(0).integers(0, 255, shape, dtype=np.uint8)
    return np.full(shape, v, np.uint8)


def raises(fn):
    try:
        fn()
    except guards.GuardError:
        return True
    return False


def test_accepts_a_normal_uint8_frame():
    guards.assert_uint8_nhwc(frame())
    guards.assert_dynamic_range(frame(), 16)


def test_rejects_float_input():
    """A float tensor at the backend boundary means someone normalised in
    Python -- the double-normalisation bug in the making."""
    assert raises(lambda: guards.assert_uint8_nhwc(frame().astype(np.float32)))


def test_rejects_nchw_layout():
    """RKNN silently reinterprets an NCHW tensor. Catch it on shape."""
    nchw = np.transpose(frame()[None], (0, 3, 1, 2))
    assert raises(lambda: guards.assert_uint8_nhwc(nchw))


def test_rejects_flat_tensor():
    """The signature of a dead camera or of a range collapsed to
    [-1.008, -0.992] by double normalisation."""
    assert raises(lambda: guards.assert_dynamic_range(frame(v=128), 16))


def test_accepts_low_but_sufficient_contrast():
    dim = np.random.default_rng(1).integers(100, 140, (112, 112, 3), dtype=np.uint8)
    guards.assert_dynamic_range(dim, 16)


def test_l2_normalise_makes_unit_vectors():
    v = np.array([3.0, 4.0], np.float32)
    assert abs(np.linalg.norm(guards.l2_normalise(v)) - 1.0) < 1e-6


def test_cosine_of_identical_vectors_is_one():
    v = guards.l2_normalise(np.random.default_rng(2).standard_normal(512))
    assert abs(guards.cosine(v, v) - 1.0) < 1e-5


def test_collapse_detector_is_quiet_on_healthy_embeddings():
    det = guards.EmbeddingCollapseDetector(threshold=0.97)
    rng = np.random.default_rng(3)
    for tid in range(1, 5):
        e = guards.l2_normalise(rng.standard_normal(512))
        assert det.observe(tid, e) is True
    assert det.collapsed is False


def test_collapse_detector_fires_when_two_people_embed_the_same():
    det = guards.EmbeddingCollapseDetector(threshold=0.97)
    e = guards.l2_normalise(np.random.default_rng(4).standard_normal(512))
    det.observe(1, e)
    assert det.observe(2, e + 1e-6) is False
    assert det.collapsed is True


def test_same_track_embedding_twice_is_not_a_collapse():
    """Two embeddings of the SAME person should be near-identical -- that is
    the system working, not failing."""
    det = guards.EmbeddingCollapseDetector(threshold=0.97)
    e = guards.l2_normalise(np.random.default_rng(5).standard_normal(512))
    det.observe(7, e)
    assert det.observe(7, e) is True
    assert det.collapsed is False


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"ok  {name}")
    print("all guard tests passed")
