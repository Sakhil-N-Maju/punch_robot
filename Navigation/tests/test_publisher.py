from beacon_detector import RobotPoseEstimate
from publisher import encode_pose_message
from pose2d import Pose2D


def test_encode_with_known_pose():
    estimate = RobotPoseEstimate(pose=Pose2D(1.0, 2.0, 0.5), marker_ids=(3, 7), timestamp_s=100.0)
    msg = encode_pose_message(estimate, seq=5, ts=123.0)
    assert msg["v"] == 1
    assert msg["seq"] == 5
    assert msg["ts"] == 123.0
    assert msg["pose_known"] is True
    assert msg["pose"] == {"x": 1.0, "y": 2.0, "theta": 0.5}
    assert msg["marker_ids"] == [3, 7]


def test_encode_with_no_markers_seen():
    estimate = RobotPoseEstimate(pose=None, marker_ids=(), timestamp_s=100.0)
    msg = encode_pose_message(estimate, seq=0, ts=1.0)
    assert msg["pose_known"] is False
    assert msg["pose"] is None
    assert msg["marker_ids"] == []


def test_encode_with_none_estimate():
    msg = encode_pose_message(None, seq=0, ts=1.0)
    assert msg["pose_known"] is False
    assert msg["pose"] is None
    assert msg["marker_ids"] == []
