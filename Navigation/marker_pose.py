"""Converts one ArUco marker's pose-relative-to-camera (cv2.solvePnP's
rvec/tvec) into a flattened 2D Pose2D: where the camera is, relative to
the marker's own local 2D frame.

Marker-local 2D frame (matches beacon_map.json's per-marker pose meaning):
origin at the marker's center, +x pointing straight out of the marker's
face (the direction a camera looking at the marker head-on approaches
from), +y to the marker's left as you face it, theta=0 means the camera is
looking squarely at the marker (its optical axis anti-parallel to the
marker's face normal).

ASSUMPTION, unverified without a real camera+markers rig (see README "What
could not be verified here"): the camera and the marker are both
level/upright (a wall-mounted marker, a forward-facing camera on the
robot), so dropping the vertical axis and keeping only the floor-plane
components is a reasonable flattening. A meaningfully tilted camera or
marker would need real 3D fusion instead of this shortcut.
"""

import math

import cv2
import numpy as np

from pose2d import Pose2D, normalize_angle


def marker_object_points(size_m):
    """4 corners of a `size_m` x `size_m` square marker in ITS OWN local
    3D frame: center at origin, +X right, +Y down, +Z toward the camera
    (out of the marker face) -- matches cv2.aruco's detected corner order
    (top-left, top-right, bottom-right, bottom-left), and this module's
    "+z = out of the face" convention above."""
    h = size_m / 2.0
    return np.array([
        [-h, h, 0.0],   # top-left
        [h, h, 0.0],    # top-right
        [h, -h, 0.0],   # bottom-right
        [-h, -h, 0.0],  # bottom-left
    ], dtype=np.float64)


def camera_pose_in_marker_frame(rvec, tvec):
    """rvec/tvec: solvePnP's output for `marker_object_points` against the
    detected image corners of ONE marker -- i.e. the transform that carries
    points FROM the marker's local frame INTO the camera's frame
    (P_cam = R @ P_marker + t). Returns the camera's Pose2D as seen from
    the marker (see module docstring for the axis convention)."""
    R, _ = cv2.Rodrigues(np.asarray(rvec, dtype=np.float64))
    t = np.asarray(tvec, dtype=np.float64).reshape(3)

    # Invert marker->camera to get camera's pose IN the marker's frame:
    # R_inv = R.T, t_inv = -R.T @ t  (standard rigid-transform inverse).
    R_inv = R.T
    t_inv = -R_inv @ t

    # t_inv is the camera's position expressed in the marker's local frame
    # (+X right, +Y down, +Z out of the face). Flatten to floor-plane:
    forward = t_inv[2]   # distance out along the marker's face normal
    left = -t_inv[0]     # marker's local +X is "right", so left = -X

    # The camera's own forward axis (+Z, camera-frame) expressed in the
    # marker's frame is column 2 of R_inv. theta=0 should mean "camera
    # looking straight at the marker", i.e. camera's forward is
    # anti-parallel to the marker's +Z (face normal) -- see
    # tests/test_marker_pose.py for the synthetic case this is checked
    # against directly.
    cam_forward_in_marker = R_inv[:, 2]
    theta = normalize_angle(math.atan2(-cam_forward_in_marker[0], -cam_forward_in_marker[2]))

    return Pose2D(x=float(forward), y=float(left), theta=float(theta))
