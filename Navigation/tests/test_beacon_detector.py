import math

import cv2
import numpy as np

from beacon_detector import (
    combine_pose_estimates,
    detect_markers_in_frame,
    estimate_pose,
    get_aruco_dictionary,
    make_detector,
)
from beacon_map import BeaconMap
from marker_pose import marker_object_points
from pose2d import Pose2D


def _approx(a, b, tol=1e-6):
    return abs(a - b) < tol


def test_combine_pose_estimates_empty_is_none():
    assert combine_pose_estimates([]) is None
    assert combine_pose_estimates([(Pose2D(1, 1, 0), 0.0)]) is None  # zero weight ignored


def test_combine_pose_estimates_simple_average():
    poses = [(Pose2D(0.0, 0.0, 0.0), 1.0), (Pose2D(2.0, 4.0, 0.0), 1.0)]
    combined = combine_pose_estimates(poses)
    assert _approx(combined.x, 1.0) and _approx(combined.y, 2.0)


def test_combine_pose_estimates_weighted_favors_higher_weight():
    poses = [(Pose2D(0.0, 0.0, 0.0), 3.0), (Pose2D(4.0, 0.0, 0.0), 1.0)]
    combined = combine_pose_estimates(poses)
    assert _approx(combined.x, 1.0)  # (0*3 + 4*1) / 4


def test_combine_pose_estimates_theta_wraps_at_boundary():
    # average of (pi - 0.1) and (-pi + 0.1) should be pi (or -pi), not 0
    poses = [(Pose2D(0, 0, math.pi - 0.1), 1.0), (Pose2D(0, 0, -math.pi + 0.1), 1.0)]
    combined = combine_pose_estimates(poses)
    assert _approx(abs(combined.theta), math.pi, tol=1e-3)


def test_estimate_pose_with_synthetic_projected_corners():
    # One beacon, at the hall origin facing +x (theta=0). Put the robot's
    # camera 2m out along the marker's face normal, looking straight at it
    # (the same head-on case marker_pose's own test hand-derives) -- here
    # the corners come from cv2.projectPoints instead of being hand-picked,
    # exercising solvePnP itself (test_marker_pose.py never calls solvePnP,
    # only the post-solvePnP math).
    beacon_map = BeaconMap.from_dict({"beacons": [
        {"id": 9, "x": 0.0, "y": 0.0, "theta_deg": 0.0, "size_m": 0.2},
    ]})
    camera_matrix = np.array([[600.0, 0, 320.0], [0, 600.0, 240.0], [0, 0, 1.0]])
    dist_coeffs = np.zeros((5, 1))

    # marker->camera rotation/translation for the head-on case (see
    # test_marker_pose.py's derivation): R = diag(-1, 1, -1), t = (0, 0, d).
    d = 2.0
    R = np.array([[-1.0, 0, 0], [0, 1.0, 0], [0, 0, -1.0]])
    t = np.array([0.0, 0.0, d])
    rvec, _ = cv2.Rodrigues(R)

    obj_pts = marker_object_points(0.2)
    img_pts, _ = cv2.projectPoints(obj_pts, rvec, t, camera_matrix, dist_coeffs)
    corners = [img_pts.reshape(4, 2)]
    ids = [9]

    result = estimate_pose(corners, ids, beacon_map, camera_matrix, dist_coeffs, timestamp_s=1.0)
    assert result.marker_ids == (9,)
    assert result.pose is not None
    assert _approx(result.pose.x, d, tol=1e-3)
    assert _approx(result.pose.y, 0.0, tol=1e-3)
    assert _approx(result.pose.theta, 0.0, tol=1e-3)


def test_estimate_pose_ignores_markers_not_in_beacon_map():
    beacon_map = BeaconMap.from_dict({"beacons": []})
    camera_matrix = np.array([[600.0, 0, 320.0], [0, 600.0, 240.0], [0, 0, 1.0]])
    dist_coeffs = np.zeros((5, 1))
    corners = [np.array([[100, 100], [150, 100], [150, 150], [100, 150]], dtype=np.float64)]
    result = estimate_pose(corners, [42], beacon_map, camera_matrix, dist_coeffs)
    assert result.pose is None
    assert result.marker_ids == ()


def test_detect_markers_in_frame_finds_a_real_generated_marker():
    dictionary = get_aruco_dictionary("DICT_4X4_50")
    marker_img = cv2.aruco.generateImageMarker(dictionary, 5, 200)
    # Paste it into a plain background so it's not edge-to-edge (detection
    # tends to be fussier about markers touching the image border).
    frame = np.full((400, 400), 255, dtype=np.uint8)
    frame[100:300, 100:300] = marker_img
    frame_bgr = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)

    detector = make_detector(dictionary)
    corners, ids = detect_markers_in_frame(frame_bgr, detector)
    assert 5 in ids
    idx = ids.index(5)
    assert corners[idx].shape == (4, 2)
