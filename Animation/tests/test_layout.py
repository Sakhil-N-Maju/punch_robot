"""Tests for layout.compute_frame -- pure pixel geometry, no pygame."""

from layout import EYE_GREETING_KNOWN, compute_frame
from state import RenderParams


def _params(**overrides):
    defaults = dict(eye_x=0.0, eye_y=0.0, eye_openness=1.0, mouth="neutral",
                     expression="idle", camera_active=False)
    defaults.update(overrides)
    return RenderParams(**defaults)


def test_centered_gaze_centers_both_eyes_vertically_and_symmetrically():
    frame = compute_frame(_params(), width=800, height=480)
    assert frame.left_eye.cy == frame.right_eye.cy
    center_x = 400
    assert frame.left_eye.cx < center_x < frame.right_eye.cx
    # Symmetric around center when gaze is centered.
    assert (center_x - frame.left_eye.cx) == (frame.right_eye.cx - center_x)


def test_gaze_shifts_both_eyes_the_same_direction():
    frame = compute_frame(_params(eye_x=0.8, eye_y=0.0), width=800, height=480)
    centered = compute_frame(_params(eye_x=0.0), width=800, height=480)
    assert frame.left_eye.cx > centered.left_eye.cx
    assert frame.right_eye.cx > centered.right_eye.cx


def test_closed_eye_is_thin_but_never_zero_height():
    frame = compute_frame(_params(eye_openness=0.0), width=800, height=480)
    assert frame.left_eye.half_height > 0
    open_frame = compute_frame(_params(eye_openness=1.0), width=800, height=480)
    assert frame.left_eye.half_height < open_frame.left_eye.half_height


def test_expression_selects_eye_color():
    frame = compute_frame(_params(expression="greeting_known"), width=800, height=480)
    assert frame.left_eye.color == EYE_GREETING_KNOWN


def test_unrecognized_expression_falls_back_to_idle_color_not_a_crash():
    from layout import EYE_IDLE
    frame = compute_frame(_params(expression="something_new"), width=800, height=480)
    assert frame.left_eye.color == EYE_IDLE


def test_mouth_curve_differs_by_shape():
    neutral = compute_frame(_params(mouth="neutral"), width=800, height=480)
    smile = compute_frame(_params(mouth="smile"), width=800, height=480)
    big_smile = compute_frame(_params(mouth="big_smile"), width=800, height=480)
    # A smile is a "cup" shape (like unicode "⌣"): the middle point sits
    # LOWER (larger y, screen coords) than the flat neutral line's middle,
    # with corners relatively higher; big_smile dips further than smile.
    mid_neutral_y = neutral.mouth.points[2][1]
    mid_smile_y = smile.mouth.points[2][1]
    mid_big_y = big_smile.mouth.points[2][1]
    assert mid_smile_y > mid_neutral_y
    assert mid_big_y > mid_smile_y


def test_camera_dot_present_only_when_active():
    active = compute_frame(_params(camera_active=True), width=800, height=480)
    inactive = compute_frame(_params(camera_active=False), width=800, height=480)
    assert active.camera_dot is not None
    assert inactive.camera_dot is None


def test_layout_scales_with_screen_size_not_hardcoded_pixels():
    small = compute_frame(_params(), width=400, height=240)
    large = compute_frame(_params(), width=800, height=480)
    assert large.left_eye.half_width > small.left_eye.half_width
    assert large.left_eye.cx > small.left_eye.cx


def test_breathing_offset_shifts_eyes_and_mouth_together():
    base = compute_frame(_params(), width=800, height=480)
    breathing = compute_frame(_params(breathing_offset=0.05), width=800, height=480)
    dy = breathing.left_eye.cy - base.left_eye.cy
    assert dy != 0
    assert breathing.right_eye.cy - base.right_eye.cy == dy
    assert breathing.mouth.points[2][1] - base.mouth.points[2][1] == dy


def test_zero_breathing_offset_matches_prior_behavior():
    # Default RenderParams (no breathing_offset override) must reproduce
    # the exact pixel positions every pre-existing test in this file
    # already asserts -- this just names that invariant explicitly.
    default_frame = compute_frame(_params(), width=800, height=480)
    explicit_zero = compute_frame(_params(breathing_offset=0.0), width=800, height=480)
    assert default_frame == explicit_zero
