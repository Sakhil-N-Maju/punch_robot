"""Unit tests for vote smoothing, latching, re-verification and pruning."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config import Config      # noqa: E402
from gallery import Match      # noqa: E402
from identity import IdentityResolver  # noqa: E402


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def known(name, score=0.7):
    return Match("known", name, score, 0.3, "")


def unknown(reason="below threshold"):
    return Match("unknown", None, 0.2, 0.0, reason)


def make(**over):
    cfg = Config()
    cfg.vote_n, cfg.vote_k, cfg.reverify_s = 5, 3, 30.0
    for k, v in over.items():
        setattr(cfg, k, v)
    clock = FakeClock()
    return IdentityResolver(cfg, gallery=None, clock=clock), clock


def test_new_track_wants_an_embedding():
    r, _ = make()
    assert r.needs_embedding(1) is True


def test_single_frame_does_not_latch_a_name():
    r, _ = make()
    st = r.observe(1, known("Sarika"))
    assert st.status == "pending"
    assert r.payload_for(1)["name"] is None


def test_k_of_n_agreement_latches():
    r, _ = make()
    for _ in range(3):
        st = r.observe(1, known("Sarika"))
    assert st.status == "known"
    assert r.payload_for(1)["name"] == "Sarika"


def test_disagreement_within_the_window_does_not_latch_early():
    r, _ = make()
    r.observe(1, known("Sarika"))
    r.observe(1, known("Emo"))
    st = r.observe(1, known("Sarika"))
    assert st.status == "pending", "2 of 3 for Sarika is not yet k=3"
    st = r.observe(1, known("Sarika"))
    assert st.status == "known" and st.name == "Sarika"


def test_all_unknown_votes_latch_unknown_never_a_name():
    r, _ = make()
    st = None
    for _ in range(5):
        st = r.observe(1, unknown())
    assert st.status == "unknown"
    assert st.name is None


def test_minority_name_cannot_latch():
    """2 votes for a name inside a window of 5 with k=3 must resolve unknown,
    not 'closest match'."""
    r, _ = make()
    st = None
    for m in [known("Sarika"), unknown(), known("Sarika"), unknown(), unknown()]:
        st = r.observe(1, m)
    assert st.status == "unknown" and st.name is None


def test_latched_track_stops_asking_for_embeddings():
    r, clock = make()
    for _ in range(3):
        r.observe(1, known("Sarika"))
    assert r.needs_embedding(1) is False
    clock.t += 5.0
    assert r.needs_embedding(1) is False


def test_reverification_fires_after_the_interval():
    r, clock = make()
    for _ in range(3):
        r.observe(1, known("Sarika"))
    clock.t += 31.0
    assert r.needs_embedding(1) is True


def test_reverification_can_correct_a_track_swap():
    r, clock = make()
    for _ in range(3):
        r.observe(1, known("Sarika"))
    clock.t += 31.0
    for _ in range(3):
        st = r.observe(1, known("Emo"))
    assert st.status == "known" and st.name == "Emo"


def test_prune_forgets_departed_people():
    r, _ = make()
    for _ in range(3):
        r.observe(1, known("Sarika"))
    r.observe(2, known("Emo"))
    r.prune([2])
    assert r.state(1) is None
    assert r.state(2) is not None


def test_select_for_embedding_respects_the_per_frame_cap():
    r, _ = make(max_embeds_per_frame=1)

    class T:
        def __init__(self, i):
            self.id, self.missed = i, 0

    chosen = r.select_for_embedding([T(1), T(2), T(3)])
    assert len(chosen) == 1


def test_payload_says_disabled_when_recognition_is_off():
    r, _ = make(recognition_enabled=False)
    assert r.payload_for(1)["status"] == "disabled"


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"ok  {name}")
    print("all identity tests passed")
