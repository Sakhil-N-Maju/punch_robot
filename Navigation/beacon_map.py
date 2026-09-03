"""Loads and represents the hall's beacon map: which ArUco marker id sits at
which fixed Pose2D in the hall's frame, and how big each marker physically
is (needed by marker_pose.marker_object_points for solvePnP).

The map is just data -- authoring it (measuring where each printed marker
actually got stuck to a wall, and at what heading) is a one-time manual
survey job, not something this code can do or verify. See
data/beacon_map.example.json for the format and README "What could not be
verified here" for how that survey is expected to happen.
"""

import json
from dataclasses import dataclass

from pose2d import Pose2D


@dataclass(frozen=True)
class Beacon:
    marker_id: int
    pose: Pose2D          # this marker's pose in the hall's fixed frame
    size_m: float          # physical side length of the printed marker, meters


class BeaconMap:
    """marker_id -> Beacon lookup, loaded from a JSON file."""

    def __init__(self, beacons):
        self._by_id = {b.marker_id: b for b in beacons}
        if len(self._by_id) != len(beacons):
            raise ValueError("duplicate marker_id in beacon map")

    def __len__(self):
        return len(self._by_id)

    def __contains__(self, marker_id):
        return marker_id in self._by_id

    def get(self, marker_id):
        return self._by_id.get(marker_id)

    def marker_ids(self):
        return list(self._by_id.keys())

    @classmethod
    def from_dict(cls, data):
        """data: {"beacons": [{"id": int, "x": float, "y": float,
        "theta_deg": float, "size_m": float}, ...]}. theta_deg (not
        radians) because a human is expected to type this in by hand during
        the wall survey -- degrees are what a tape-measure-and-protractor
        survey naturally produces."""
        import math
        beacons = []
        for entry in data.get("beacons", []):
            pose = Pose2D(
                x=float(entry["x"]),
                y=float(entry["y"]),
                theta=math.radians(float(entry["theta_deg"])),
            )
            beacons.append(Beacon(
                marker_id=int(entry["id"]),
                pose=pose,
                size_m=float(entry["size_m"]),
            ))
        return cls(beacons)

    @classmethod
    def from_json_file(cls, path):
        with open(path, "r", encoding="utf-8") as f:
            return cls.from_dict(json.load(f))
