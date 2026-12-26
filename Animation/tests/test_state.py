"""Tests for state.FaceAnimationState -- pure logic, synthetic time."""

import os
import random

from state import FaceAnimationState


class _Cfg:
    """Duck-typed config stand-in -- see state.py's constructor docstring."""
    gaze_lerp = 0.5
    blink_min_interval_s = 10.0  # long enough that blink tests don't fire by accident
    blink_max_interval_s = 10.0
    blink_duration_s = 0.1
    greeting_duration_s = 1.0
    idle_drift_amplitude = 0.2
    idle_drift_period_s = 4.0
    breathing_amplitude = 0.05
    breathing_period_s = 2.0


def _known_face(track_id=1):
    return {"face_detected": True, "position": "center", "gaze": {"x": 0.5, "y": -0.3},
            "track_id": track_id, "identity": {"status": "known", "name": "Dr. Sarika S", "score": 0.7}}


def _unknown_face(track_id=1):
    return {"face_detected": True, "position": "center", "gaze": {"x": 0.0, "y": 0.0},
            "track_id": track_id, "identity": {"status": "unknown", "name": None, "score": 0.0}}


def test_no_face_is_idle_with_camera_inactive():
    state = FaceAnimationState(_Cfg(), rng=random.Random(0))
    params = state.update(0.0, None)
    assert params.expression == "idle"
    assert params.camera_active is False


def test_face_signal_present_but_undetected_is_idle_with_camera_active():
    state = FaceAnimationState(_Cfg(), rng=random.Random(0))
    face = {"face_detected": False, "position": None, "gaze": None, "track_id": None,
            "identity": {"status": "disabled", "name": None, "score": 0.0}}
    params = state.update(0.0, face)
    assert params.expression == "idle"
    assert params.camera_active is True  # signal exists (not stale), just no one there


def test_new_track_triggers_greeting_known():
    state = FaceAnimationState(_Cfg(), rng=random.Random(0))
    params = state.update(0.0, _known_face())
    assert params.expression == "greeting_known"
    assert params.mouth == "big_smile"


def test_new_track_triggers_greeting_unknown_when_not_known():
    state = FaceAnimationState(_Cfg(), rng=random.Random(0))
    params = state.update(0.0, _unknown_face())
    assert params.expression == "greeting_unknown"
    assert params.mouth == "smile"


def test_greeting_settles_to_attentive_after_duration():
    state = FaceAnimationState(_Cfg(), rng=random.Random(0))
    state.update(0.0, _known_face())
    params = state.update(0.5, _known_face())
    assert params.expression == "greeting_known"  # still within greeting_duration_s=1.0
    params = state.update(1.5, _known_face())
    assert params.expression == "attentive"
    assert params.mouth == "smile"


def test_same_track_does_not_regreet_without_a_gap():
    state = FaceAnimationState(_Cfg(), rng=random.Random(0))
    state.update(0.0, _known_face())
    state.update(1.5, _known_face())  # greeting window elapsed -> attentive
    params = state.update(2.0, _known_face())  # same track_id, still present
    assert params.expression == "attentive"  # not re-greeted


def test_face_detected_false_gap_rearms_the_same_track():
    state = FaceAnimationState(_Cfg(), rng=random.Random(0))
    state.update(0.0, _known_face(track_id=7))
    state.update(1.5, None)  # visitor steps out of frame
    params = state.update(3.0, _known_face(track_id=7))  # same track_id, back again
    assert params.expression == "greeting_known"  # re-greeted, per Kiosk/greetingd parity


def test_gaze_lerps_toward_target_not_snaps():
    state = FaceAnimationState(_Cfg(), rng=random.Random(0))  # gaze_lerp=0.5
    face = {"face_detected": True, "position": "center", "gaze": {"x": 1.0, "y": 0.0},
            "track_id": 1, "identity": {"status": "known", "name": "X", "score": 0.9}}
    p1 = state.update(0.0, face)
    assert 0.0 < p1.eye_x < 1.0  # halfway there (lerp=0.5), not snapped to 1.0
    p2 = state.update(0.033, face)
    assert p1.eye_x < p2.eye_x < 1.0  # converging closer each frame


def test_idle_drift_stays_within_amplitude_bounds():
    state = FaceAnimationState(_Cfg(), rng=random.Random(0))
    # Run enough frames for the lerp to fully catch up to the drift target.
    for i in range(200):
        params = state.update(i * 0.05, None)
    assert abs(params.eye_x) <= _Cfg.idle_drift_amplitude + 1e-6
    assert abs(params.eye_y) <= _Cfg.idle_drift_amplitude * 0.5 + 1e-6


def test_blink_closes_and_reopens_eyes():
    cfg = _Cfg()
    cfg.blink_min_interval_s = 1.0
    cfg.blink_max_interval_s = 1.0
    state = FaceAnimationState(cfg, rng=random.Random(0))
    before = state.update(0.0, None)
    assert before.eye_openness == 1.0
    during = state.update(1.05, None)  # just past the scheduled blink
    assert during.eye_openness == 0.0
    after = state.update(1.3, None)  # past blink_duration_s=0.1
    assert after.eye_openness == 1.0


def test_render_params_eye_values_are_clamped():
    state = FaceAnimationState(_Cfg(), rng=random.Random(0))
    face = {"face_detected": True, "position": "center", "gaze": {"x": 5.0, "y": -5.0},
            "track_id": 1, "identity": {"status": "known", "name": "X", "score": 0.9}}
    for i in range(50):
        params = state.update(i * 0.5, face)
    assert -1.0 <= params.eye_x <= 1.0
    assert -1.0 <= params.eye_y <= 1.0


def test_breathing_offset_stays_within_amplitude_bounds():
    state = FaceAnimationState(_Cfg(), rng=random.Random(0))
    for i in range(200):
        params = state.update(i * 0.05, None)
        assert abs(params.breathing_offset) <= _Cfg.breathing_amplitude + 1e-6


def test_breathing_continues_while_face_is_attentive():
    # Unlike idle drift (a gaze target only used when nobody's there),
    # breathing is not just an idle-state behavior -- it should still be
    # nonzero at some point during a run against a continuously-present
    # face, not frozen at 0.0 the moment someone's detected.
    state = FaceAnimationState(_Cfg(), rng=random.Random(0))
    face = {"face_detected": True, "position": "center", "gaze": {"x": 0.0, "y": 0.0},
            "track_id": 1, "identity": {"status": "known", "name": "X", "score": 0.9}}
    seen_nonzero = False
    for i in range(50):
        params = state.update(i * 0.2, face)
        if abs(params.breathing_offset) > 1e-6:
            seen_nonzero = True
    assert seen_nonzero


def test_breathing_is_deterministic_given_time():
    state_a = FaceAnimationState(_Cfg(), rng=random.Random(0))
    state_b = FaceAnimationState(_Cfg(), rng=random.Random(0))
    pa = state_a.update(0.7, None)
    pb = state_b.update(0.7, None)
    assert pa.breathing_offset == pb.breathing_offset


def test_pending_identity_upgrades_to_greeting_known():
    state = FaceAnimationState(_Cfg(), rng=random.Random(0))
    pending = {
        "face_detected": True, "position": "center", "gaze": {"x": 0.0, "y": 0.0},
        "track_id": 5, "identity": {"status": "pending", "name": None, "score": 0.0},
    }
    p1 = state.update(0.0, pending)
    assert p1.expression == "greeting_unknown"
    p2 = state.update(0.4, _known_face(track_id=5))
    assert p2.expression == "greeting_known"
    # Does not re-trigger again after already upgraded.
    state.update(1.5, _known_face(track_id=5))
    assert state.update(1.6, _known_face(track_id=5)).expression == "attentive"


def test_resolved_unknown_does_not_regreet_on_later_frames():
    state = FaceAnimationState(_Cfg(), rng=random.Random(0))
    p1 = state.update(0.0, _unknown_face(track_id=9))
    assert p1.expression == "greeting_unknown"
    p2 = state.update(1.2, _unknown_face(track_id=9))
    assert p2.expression == "attentive"


def test_mouth_moves_only_while_speaking():
    state = FaceAnimationState(_Cfg(), rng=random.Random(0))
    opens = [state.update(i * 0.05, None, speaking=True) for i in range(20)]
    assert all(p.mouth == "talk" and 0.0 <= p.mouth_open <= 1.0 for p in opens)
    assert max(p.mouth_open for p in opens) - min(p.mouth_open for p in opens) > 0.5
    quiet = state.update(2.0, None)
    assert quiet.mouth == "smile" and quiet.mouth_open == 0.0


def test_eyes_turn_toward_a_visitor_when_mirrored():
    class Mirrored(_Cfg):
        gaze_mirror = True

    state = FaceAnimationState(Mirrored(), rng=random.Random(0))
    face = _known_face()
    face["gaze"] = {"x": -0.6, "y": 0.0}  # left of the camera image
    for i in range(60):
        params = state.update(i / 30, face)
    assert params.eye_x > 0.4             # viewer's right


def test_dot_moves_before_the_whole_eye():
    state = FaceAnimationState(_Cfg(), rng=random.Random(0))
    face = _known_face()
    face["gaze"] = {"x": 0.8, "y": 0.0}
    early = [state.update(i / 30, face) for i in range(8)][-1]
    assert early.eye_x > 0.4 and early.head_x == 0.0
    late = [state.update(i / 30, face) for i in range(8, 60)][-1]
    assert late.head_x > 0.7


def test_dot_rests_then_centres_then_tracks():
    class Holds(_Cfg):
        centre_hold_s = 0.4

    state = FaceAnimationState(Holds(), rng=random.Random(0))
    assert state.update(0.0, None).attention == 0.0
    face = _known_face()
    face["gaze"] = {"x": 0.8, "y": 0.0}
    early = [state.update(i / 30, face) for i in range(1, 10)][-1]
    assert early.attention > 0.9 and abs(early.eye_x) < 0.05
    late = [state.update(i / 30, face) for i in range(10, 45)][-1]
    assert late.eye_x > 0.7


def test_mouth_follows_context():
    state = FaceAnimationState(_Cfg(), rng=random.Random(0))
    assert state.update(0.0, None).mouth == "smile"
    assert state.update(0.1, None, listening=True).mouth == "neutral"
    talking = state.update(0.2, None, True, level=0.7, mood="happy")
    assert talking.mouth == "talk" and talking.mouth_open == 0.7
    assert state.update(0.3, None).mouth == "big_smile"
    assert state.update(9.0, None).mouth == "smile"


def test_mouth_stays_one_shape_through_quiet_gaps():
    from sprite_layout import compute_sprite_frame, load_atlas

    atlas = load_atlas(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets"))
    state = FaceAnimationState(_Cfg(), rng=random.Random(0))
    for i, level in enumerate((1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.9, 0.0)):
        params = state.update(i / 30, None, True, level=level)
        mouths = [p.part for p in compute_sprite_frame(params, 1280, 800, atlas).placements
                  if p.part.startswith("mouth")]
        assert mouths == ["mouth_big_smile"]
