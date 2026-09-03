"""Verifies marker_pose.py's sign conventions against hand-derived synthetic
cases, the same way Animation/layout.py's mouth-curve sign bug was caught by
looking at actual rendered output instead of trusting the math -- there's no
camera or printed marker here, so the closest equivalent is: work out by
hand, from the module's own documented axis convention, what R/t a specific
physical arrangement should produce, feed that in, and check what comes out.

Two independent scenarios (not round-trips through the function's own
inverse logic -- the R/t matrices below are built from scratch each time):

1. Camera dead ahead of the marker, facing it head-on, no yaw.
2. Camera off to the marker's local +X ("right") side, turned 90 degrees to
   look back at the marker's origin.

If these fail, the fix belongs in camera_pose_in_marker_frame's sign
choices, not in this test.
"""

import math

import cv2
import numpy as np

from marker_pose import camera_pose_in_marker_frame


def _approx(a, b, tol=1e-6):
    return abs(a - b) < tol


def test_camera_head_on_gives_forward_distance_zero_offset_zero_theta():
    # Camera sits at (0, 0, d) in the marker's local frame (d meters straight
    # out along the marker's face normal), oriented with no yaw relative to
    # the marker other than the 180-degree flip needed to face it (its own
    # +Z, "into the scene", points back along the marker's -Z).
    d = 2.0
    R = np.array([
        [-1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0],
        [0.0, 0.0, -1.0],
    ])
    # marker origin must land at camera-frame (0, 0, d): P_cam = R@0 + t = t.
    t = np.array([0.0, 0.0, d])

    rvec, _ = cv2.Rodrigues(R)
    pose = camera_pose_in_marker_frame(rvec, t)

    assert _approx(pose.x, d), f"expected forward={d}, got {pose.x}"
    assert _approx(pose.y, 0.0), f"expected left=0, got {pose.y}"
    assert _approx(pose.theta, 0.0), f"expected theta=0, got {pose.theta}"


def test_camera_off_to_marker_right_turned_to_face_it():
    # Camera sits at marker-local (d, 0, 0) -- straight out along the
    # marker's own +X ("right") axis, level with the marker's face (zero
    # depth) -- and is yawed to look back at the marker's origin, i.e. its
    # forward axis in the marker frame is (-1, 0, 0).
    d = 3.0

    # R_inv (camera's orientation IN the marker frame) has that forward
    # direction as its Z column; build a consistent right-handed rotation
    # (yaw only, level camera) with that Z column via Rodrigues from a
    # chosen y-axis angle, rather than hand-assembling all 9 entries.
    # cf = (-1, 0, 0) = (sin a, 0, cos a) => a = -pi/2.
    a = -math.pi / 2
    R_inv = np.array([
        [math.cos(a), 0.0, math.sin(a)],
        [0.0, 1.0, 0.0],
        [-math.sin(a), 0.0, math.cos(a)],
    ])
    cf = R_inv[:, 2]
    assert _approx(cf[0], -1.0) and _approx(cf[2], 0.0), "test setup sanity check"

    R = R_inv.T  # marker->camera is the inverse of camera's pose-in-marker
    t_inv = np.array([d, 0.0, 0.0])
    t = -R @ t_inv

    rvec, _ = cv2.Rodrigues(R)
    pose = camera_pose_in_marker_frame(rvec, t)

    assert _approx(pose.x, 0.0), f"expected forward=0, got {pose.x}"
    assert _approx(pose.y, -d), f"expected left={-d}, got {pose.y}"
    assert _approx(pose.theta, math.pi / 2), f"expected theta=pi/2, got {pose.theta}"


def test_round_trip_arbitrary_pose_is_self_consistent():
    # Broader sanity net: pick an arbitrary camera pose-in-marker-frame
    # (forward, left, theta), build the R/t solvePnP would have returned for
    # it via the same inverse-rigid-transform relationship the function
    # itself documents, and check we get the original pose back. This
    # catches transcription slips in the two hand-derived cases above but is
    # NOT a substitute for them (it never touches the atan2 sign choice
    # independently -- see the two tests above for that).
    for forward, left, theta in (
        (1.5, 0.4, 0.3),
        (0.8, -0.6, -1.0),
        (4.0, 0.0, math.pi - 0.05),
        (0.5, 1.2, -math.pi + 0.2),
    ):
        a = theta + math.pi
        R_inv = np.array([
            [math.cos(a), 0.0, math.sin(a)],
            [0.0, 1.0, 0.0],
            [-math.sin(a), 0.0, math.cos(a)],
        ])
        t_inv = np.array([forward, 0.0, -left])  # left = -t_inv[0] => t_inv[0] = -left... see below

        # marker_pose.py: forward = t_inv[2], left = -t_inv[0]. Build t_inv
        # from (forward, left) accordingly: t_inv[2] = forward, t_inv[0] = -left.
        t_inv = np.array([-left, 0.0, forward])

        R = R_inv.T
        t = -R @ t_inv

        rvec, _ = cv2.Rodrigues(R)
        pose = camera_pose_in_marker_frame(rvec, t)

        assert _approx(pose.x, forward, 1e-6), (forward, pose.x)
        assert _approx(pose.y, left, 1e-6), (left, pose.y)
        # theta may be recovered off by the normalize_angle wrap at the
        # +-pi boundary; compare via the shortest-angle distance instead of
        # raw equality.
        diff = math.atan2(math.sin(pose.theta - theta), math.cos(pose.theta - theta))
        assert _approx(diff, 0.0, 1e-6), (theta, pose.theta)
