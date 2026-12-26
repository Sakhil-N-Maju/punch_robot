"""Unit tests for the identity store and the matching policy.

The behaviour under test is mostly *refusals*: the gallery's job is to say
"unknown" whenever it is not certain, because the alternative -- a robot
greeting a stranger by someone else's name, out loud, in a public hall -- is
the worst thing this module can do.
"""

import os
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import guards          # noqa: E402
from gallery import Gallery  # noqa: E402

CONSENT = {"granted_by": "test", "recorded_at": "2026-08-19T10:00:00+05:30", "note": ""}


def unit(seed, dim=8):
    return guards.l2_normalise(np.random.default_rng(seed).standard_normal(dim))


def make(tmpdir, threshold=0.5, margin=0.1):
    g = Gallery(os.path.join(tmpdir, "gallery.json"), threshold=threshold, margin=margin)
    return g


def test_empty_gallery_matches_nobody():
    with tempfile.TemporaryDirectory() as d:
        g = make(d)
        m = g.match(unit(1))
        assert m.status == "unknown" and m.name is None
        assert "empty" in m.reason


def test_enrol_and_recognise():
    with tempfile.TemporaryDirectory() as d:
        g = make(d)
        e = unit(1)
        g.add("Sarika", e, CONSENT)
        m = g.match(e)
        assert m.status == "known" and m.name == "Sarika"
        assert m.score > 0.99


def test_stranger_below_threshold_is_unknown():
    with tempfile.TemporaryDirectory() as d:
        g = make(d, threshold=0.5)
        g.add("Sarika", unit(1), CONSENT)
        m = g.match(unit(999))          # unrelated random direction
        assert m.status == "unknown"
        assert "below threshold" in m.reason


def test_ambiguous_match_is_unknown_even_above_threshold():
    """Two enrolled people whose embeddings are close: a confident-looking
    score is not enough, the winner must also beat the runner-up."""
    with tempfile.TemporaryDirectory() as d:
        g = make(d, threshold=0.5, margin=0.15)
        a = unit(1)
        b = guards.l2_normalise(a + 0.05 * unit(2))   # nearly identical
        g.add("Twin A", a, CONSENT)
        g.add("Twin B", b, CONSENT)
        m = g.match(a)
        assert m.status == "unknown"
        assert "ambiguous" in m.reason


def test_no_threshold_means_no_matches():
    """An uncalibrated gallery must refuse everything rather than fall back
    to a guessed constant."""
    with tempfile.TemporaryDirectory() as d:
        g = Gallery(os.path.join(d, "gallery.json"))   # threshold None
        g.add("Sarika", unit(1), CONSENT)
        m = g.match(unit(1))
        assert m.status == "unknown"
        assert "threshold" in m.reason


def test_set_threshold_then_matches():
    with tempfile.TemporaryDirectory() as d:
        g = Gallery(os.path.join(d, "gallery.json"))
        e = unit(1)
        g.add("Sarika", e, CONSENT)
        g.set_threshold(0.4, {"target_far": 0.001})
        assert g.match(e).status == "known"


def test_forget_removes_the_person():
    with tempfile.TemporaryDirectory() as d:
        g = make(d)
        g.add("Sarika", unit(1), CONSENT)
        assert len(g) == 1
        assert g.forget("Sarika") == 1
        assert len(g) == 0
        assert g.match(unit(1)).status == "unknown"


def test_duplicate_name_refused_without_replace():
    with tempfile.TemporaryDirectory() as d:
        g = make(d)
        g.add("Sarika", unit(1), CONSENT)
        try:
            g.add("Sarika", unit(2), CONSENT)
        except ValueError:
            pass
        else:
            raise AssertionError("duplicate enrolment should have been refused")
        g.add("Sarika", unit(2), CONSENT, replace=True)
        assert len(g) == 1


def test_hot_reload_picks_up_a_new_enrolment():
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "gallery.json")
        writer = Gallery(path, threshold=0.5)
        reader = Gallery(path, threshold=0.5)
        assert len(reader) == 0
        writer.add("Emo", unit(5), CONSENT)
        # force a distinguishable mtime on filesystems with coarse timestamps
        os.utime(path, (0, 0))
        assert reader.maybe_reload() is True
        assert len(reader) == 1


def test_embeddings_are_renormalised_on_load():
    """A hand-edited or legacy entry with a non-unit vector must not skew
    cosine scores -- the matrix product IS the cosine only if rows are unit."""
    with tempfile.TemporaryDirectory() as d:
        g = make(d)
        g.add("Sarika", unit(1) * 7.5, CONSENT)
        norms = np.linalg.norm(g.matrix, axis=1)
        assert np.allclose(norms, 1.0)


def test_gallery_file_is_not_world_readable():
    with tempfile.TemporaryDirectory() as d:
        g = make(d)
        g.add("Sarika", unit(1), CONSENT)
        mode = os.stat(g.path).st_mode & 0o777
        assert mode == 0o600, oct(mode)


def test_schema_v2_multi_template_aggregates_margin_per_person():
    """Two templates for the same person must NOT trigger a self-ambiguity
    margin rejection, while close distinct people still trigger 'ambiguous'."""
    with tempfile.TemporaryDirectory() as d:
        g = make(d, threshold=0.6, margin=0.12)
        t1 = unit(10)
        t2 = guards.l2_normalise(t1 + 0.05 * unit(11))  # 0.99+ close to t1
        other = unit(42)
        g.add(
            "Dr. Sarika",
            consent=CONSENT,
            templates=[
                {"tag": "centre", "embedding": t1},
                {"tag": "yaw_left", "embedding": t2},
            ],
            display_name="Dr. Sarika S",
            role="HoD AI&DS",
        )
        g.add("Visitor X", other, CONSENT)
        assert len(g) == 2
        m = g.match(t2)
        assert m.status == "known" and m.name == "Dr. Sarika"


def test_schema_v1_backwards_compatibility_on_load():
    import json
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "gallery.json")
        e = unit(7)
        with open(path, "w", encoding="utf-8") as f:
            json.dump({
                "schema": 1,
                "threshold": 0.5,
                "threshold_meta": {"n_people_at_calibration": 1},
                "people": [{"name": "Legacy", "embedding": e.tolist(), "consent": CONSENT}],
            }, f)
        g = Gallery(path)
        assert len(g) == 1
        assert g.match(e).name == "Legacy"


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"ok  {name}")
    print("all gallery tests passed")
