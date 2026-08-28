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


# --- optional thermal soft-throttle (guards.ThermalGuard) --------------

def _write_millidegrees(path, celsius):
    with open(path, "w") as f:
        f.write(str(int(celsius * 1000)))


def test_read_thermal_c_parses_millidegrees():
    path = "/tmp/_test_thermal_zone_millideg"
    _write_millidegrees(path, 47.5)
    try:
        assert abs(guards.read_thermal_c(path) - 47.5) < 1e-6
    finally:
        os.remove(path)


def test_read_thermal_c_parses_whole_degrees():
    """A few kernels/boards report whole-degree C rather than millidegrees;
    a real SoC temperature is never above 1000 C either way, so this is
    distinguishable without a per-board config flag."""
    path = "/tmp/_test_thermal_zone_wholedeg"
    with open(path, "w") as f:
        f.write("62")
    try:
        assert abs(guards.read_thermal_c(path) - 62.0) < 1e-6
    finally:
        os.remove(path)


def test_read_thermal_c_is_none_when_disabled_or_missing():
    assert guards.read_thermal_c("") is None
    assert guards.read_thermal_c("/tmp/_definitely_does_not_exist_zone") is None


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def test_thermal_guard_disabled_by_default_never_throttles():
    guard = guards.ThermalGuard("", warn_c=75, max_c=85)
    assert guard.period_multiplier() == 1.0


def test_thermal_guard_throttles_above_max_and_recovers_below_warn():
    path = "/tmp/_test_thermal_zone_guard"
    clock = FakeClock()
    guard = guards.ThermalGuard(path, warn_c=75, max_c=85,
                                check_interval_s=5.0, clock=clock)
    try:
        _write_millidegrees(path, 50.0)
        assert guard.period_multiplier() == 1.0

        clock.t = 5.0
        _write_millidegrees(path, 90.0)
        assert guard.period_multiplier() == 1.5

        clock.t = 10.0
        _write_millidegrees(path, 60.0)
        assert guard.period_multiplier() == 1.0
    finally:
        os.remove(path)


def test_thermal_guard_does_not_recheck_inside_the_interval():
    """Cheap by design: the sysfs read only happens once per
    check_interval_s, not once per frame -- proven here by deleting the file
    mid-interval and confirming the cached throttle state survives."""
    path = "/tmp/_test_thermal_zone_interval"
    clock = FakeClock()
    guard = guards.ThermalGuard(path, warn_c=75, max_c=85,
                                check_interval_s=5.0, clock=clock)
    _write_millidegrees(path, 90.0)
    assert guard.period_multiplier() == 1.5
    os.remove(path)
    clock.t = 1.0  # still inside the 5s interval
    assert guard.period_multiplier() == 1.5


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"ok  {name}")
    print("all guard tests passed")
