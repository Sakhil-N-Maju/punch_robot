import math

from pose2d import IDENTITY, Pose2D, angle_delta, normalize_angle


def _approx(a, b, tol=1e-9):
    return abs(a - b) < tol


def test_normalize_angle_wraps_to_pi_range():
    assert _approx(normalize_angle(0.0), 0.0)
    assert _approx(normalize_angle(math.pi), math.pi)
    # Exactly +-pi is the one boundary point where atan2(sin, cos)'s result
    # is a floating-point coin flip (sin(-pi) computes as a tiny negative
    # epsilon, not exactly 0) -- either sign is a correct wrap, so just
    # check magnitude here rather than a specific sign.
    assert _approx(abs(normalize_angle(-math.pi)), math.pi)
    assert _approx(normalize_angle(3 * math.pi), math.pi)
    assert _approx(normalize_angle(2 * math.pi), 0.0)
    assert _approx(normalize_angle(-2 * math.pi), 0.0)


def test_compose_with_identity_is_noop():
    p = Pose2D(1.5, -2.5, 0.7)
    assert p.compose(IDENTITY) == p
    r = IDENTITY.compose(p)
    assert _approx(r.x, p.x) and _approx(r.y, p.y) and _approx(r.theta, p.theta)


def test_compose_pure_translation():
    a = Pose2D(1.0, 2.0, 0.0)
    b = Pose2D(3.0, 4.0, 0.0)
    r = a.compose(b)
    assert _approx(r.x, 4.0) and _approx(r.y, 6.0) and _approx(r.theta, 0.0)


def test_compose_pure_rotation_then_offset():
    # a is rotated 90 degrees (ccw) at the origin; b is "1 forward" in a's
    # local frame -> in the outer frame that's "1 to the left" (+y).
    a = Pose2D(0.0, 0.0, math.pi / 2)
    b = Pose2D(1.0, 0.0, 0.0)
    r = a.compose(b)
    assert _approx(r.x, 0.0) and _approx(r.y, 1.0) and _approx(r.theta, math.pi / 2)


def test_inverse_composes_to_identity():
    for pose in (
        Pose2D(0.0, 0.0, 0.0),
        Pose2D(3.2, -1.1, 0.4),
        Pose2D(-5.0, 5.0, math.pi / 3),
        Pose2D(2.0, 2.0, math.pi),
        Pose2D(-1.0, -1.0, -2.5),
    ):
        r = pose.compose(pose.inverse())
        assert _approx(r.x, 0.0, 1e-9) and _approx(r.y, 0.0, 1e-9)
        assert _approx(r.theta, 0.0, 1e-9)

        r2 = pose.inverse().compose(pose)
        assert _approx(r2.x, 0.0, 1e-9) and _approx(r2.y, 0.0, 1e-9)
        assert _approx(r2.theta, 0.0, 1e-9)


def test_transform_point_matches_compose():
    pose = Pose2D(1.0, -2.0, math.pi / 4)
    px, py = 3.0, 0.5
    x, y = pose.transform_point(px, py)
    # transform_point(p) should equal pose.compose(Pose2D(px, py, 0)).x/.y
    composed = pose.compose(Pose2D(px, py, 0.0))
    assert _approx(x, composed.x) and _approx(y, composed.y)


def test_transform_point_identity():
    assert IDENTITY.transform_point(5.0, -3.0) == (5.0, -3.0)


def test_angle_delta_shortest_path():
    assert _approx(angle_delta(0.0, math.pi / 2), math.pi / 2)
    assert _approx(angle_delta(math.pi / 2, 0.0), -math.pi / 2)
    # crossing the wraparound boundary should still take the short way
    assert _approx(angle_delta(math.pi - 0.1, -math.pi + 0.1), 0.2)
    assert _approx(angle_delta(-math.pi + 0.1, math.pi - 0.1), -0.2)


def test_compose_associativity_roughly():
    a = Pose2D(1.0, 0.5, 0.3)
    b = Pose2D(-0.5, 2.0, -0.6)
    c = Pose2D(2.0, -1.0, 1.1)
    left = a.compose(b).compose(c)
    right = a.compose(b.compose(c))
    assert _approx(left.x, right.x, 1e-9)
    assert _approx(left.y, right.y, 1e-9)
    assert _approx(normalize_angle(left.theta - right.theta), 0.0, 1e-9)


def test_double_inverse_is_original():
    pose = Pose2D(4.0, -3.0, 1.2)
    back = pose.inverse().inverse()
    assert _approx(back.x, pose.x) and _approx(back.y, pose.y)
    assert _approx(normalize_angle(back.theta - pose.theta), 0.0)


def test_pose_is_frozen():
    pose = Pose2D(0.0, 0.0, 0.0)
    try:
        pose.x = 5.0
        raised = False
    except Exception:
        raised = True
    assert raised, "Pose2D should be immutable (frozen dataclass)"
