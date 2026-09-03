"""Pure 2D rigid-body pose math (SE(2)): composition, inversion, point
transforms. No OpenCV, no camera, no hardware -- this is the part of the
beacon localization pipeline worth unit-testing exhaustively (see
tests/test_pose2d.py), and everything downstream (marker_pose.py,
beacon_detector.py, navigator.py) is built on top of it rather than each
reimplementing its own transform math.

Convention: x/y in meters in the hall's fixed frame (origin and axes are
whatever `data/beacon_map.json` was authored against -- this module has no
opinion), theta in radians, counterclockwise from +x, matching the usual
robotics/math convention (not screen/image convention).
"""

import math
from dataclasses import dataclass


def normalize_angle(theta):
    """Wrap to (-pi, pi]."""
    return math.atan2(math.sin(theta), math.cos(theta))


@dataclass(frozen=True)
class Pose2D:
    x: float
    y: float
    theta: float  # radians

    def compose(self, other):
        """self * other -- `other` expressed in self's frame, result in the
        frame self is expressed in. Standard SE(2) composition: apply
        self's rotation+translation to `other`."""
        cos_t, sin_t = math.cos(self.theta), math.sin(self.theta)
        x = self.x + cos_t * other.x - sin_t * other.y
        y = self.y + sin_t * other.x + cos_t * other.y
        theta = normalize_angle(self.theta + other.theta)
        return Pose2D(x, y, theta)

    def inverse(self):
        """The pose that, composed with self, gives the identity -- i.e.
        "where is the origin, as seen from self"."""
        cos_t, sin_t = math.cos(self.theta), math.sin(self.theta)
        x = -(cos_t * self.x + sin_t * self.y)
        y = -(-sin_t * self.x + cos_t * self.y)
        return Pose2D(x, y, normalize_angle(-self.theta))

    def transform_point(self, px, py):
        """A point expressed in self's local frame -> the outer frame."""
        cos_t, sin_t = math.cos(self.theta), math.sin(self.theta)
        return (self.x + cos_t * px - sin_t * py, self.y + sin_t * px + cos_t * py)


IDENTITY = Pose2D(0.0, 0.0, 0.0)


def angle_delta(a, b):
    """Shortest signed angle from a to b, in (-pi, pi]."""
    return normalize_angle(b - a)
