"""Turns a camera frame into a robot pose estimate in the hall's frame:
detect ArUco markers -> solvePnP each one against the beacon map -> combine.

Split into three layers on purpose, so the two that don't need a live
camera (or even a real image) are directly unit-testable:

  detect_markers_in_frame  -- the only part that touches a real frame
  estimate_pose             -- cv2.solvePnP per marker + beacon-map lookup
  combine_pose_estimates    -- pure Pose2D averaging, no cv2 at all

UNVERIFIED without a real camera + printed markers + calibration (see
README "What could not be verified here"): the camera intrinsics
(camera_matrix/dist_coeffs) below are NOT calibrated for any real camera --
they must come from an actual OpenCV camera calibration (checkerboard
capture) run against AXON's specific camera+lens before any of this can be
trusted on real hardware. Everything here is tested with synthetic
corners/poses instead.
"""

import math
from dataclasses import dataclass

import numpy as np

from beacon_map import BeaconMap
from marker_pose import camera_pose_in_marker_frame, marker_object_points
from pose2d import Pose2D, normalize_angle


@dataclass(frozen=True)
class RobotPoseEstimate:
    pose: Pose2D            # None if no known marker was detected
    marker_ids: tuple       # ids of markers that contributed, for diagnostics
    timestamp_s: float


def get_aruco_dictionary(name="DICT_4X4_50"):
    import cv2
    return cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco, name))


def make_detector(dictionary=None):
    """Returns a cv2.aruco.ArucoDetector with default parameters. Only
    called from real code paths (beacon_service.py) -- tests construct
    corners/ids directly and never need this."""
    import cv2
    if dictionary is None:
        dictionary = get_aruco_dictionary()
    return cv2.aruco.ArucoDetector(dictionary, cv2.aruco.DetectorParameters())


def detect_markers_in_frame(frame, detector):
    """Returns (corners, ids) -- ids is a flat list of ints (possibly
    empty), corners[i] is a (4, 2) array of pixel coordinates for ids[i],
    in cv2.aruco's standard order (top-left, top-right, bottom-right,
    bottom-left) -- matches marker_object_points's convention."""
    corners, ids, _rejected = detector.detectMarkers(frame)
    if ids is None:
        return [], []
    flat_ids = [int(i) for i in ids.reshape(-1)]
    flat_corners = [c.reshape(4, 2) for c in corners]
    return flat_corners, flat_ids


def combine_pose_estimates(weighted_poses):
    """weighted_poses: iterable of (Pose2D, weight). Weighted average of
    x/y, weighted circular mean of theta (via sin/cos, so it wraps
    correctly through +-pi). Returns None for an empty input."""
    total_w = 0.0
    sx = sy = 0.0
    ssin = scos = 0.0
    for pose, w in weighted_poses:
        if w <= 0:
            continue
        total_w += w
        sx += w * pose.x
        sy += w * pose.y
        ssin += w * math.sin(pose.theta)
        scos += w * math.cos(pose.theta)
    if total_w <= 0:
        return None
    theta = normalize_angle(math.atan2(ssin, scos))
    return Pose2D(sx / total_w, sy / total_w, theta)


def estimate_pose(corners, ids, beacon_map: BeaconMap, camera_matrix, dist_coeffs, timestamp_s=0.0):
    import cv2

    weighted = []
    seen_ids = []
    for marker_corners, marker_id in zip(corners, ids):
        beacon = beacon_map.get(marker_id)
        if beacon is None:
            continue  # a marker we can see but haven't surveyed -- ignore
        obj_pts = marker_object_points(beacon.size_m)
        ok, rvec, tvec = cv2.solvePnP(
            obj_pts, np.asarray(marker_corners, dtype=np.float64),
            camera_matrix, dist_coeffs,
        )
        if not ok:
            continue
        marker_t_camera = camera_pose_in_marker_frame(rvec, tvec)
        hall_pose = beacon.pose.compose(marker_t_camera)
        # Closer markers give a more accurate pose (pixel-noise sensitivity
        # grows with distance); weight by inverse forward-distance, floored
        # so a marker seen nearly edge-on doesn't get a runaway weight.
        weight = 1.0 / max(marker_t_camera.x, 0.1)
        weighted.append((hall_pose, weight))
        seen_ids.append(marker_id)

    combined = combine_pose_estimates(weighted)
    return RobotPoseEstimate(pose=combined, marker_ids=tuple(seen_ids), timestamp_s=timestamp_s)
