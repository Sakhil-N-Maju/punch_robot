import time

from config import Config
from pose_source import MockSocket, PoseSource


def _cfg(**overrides):
    c = Config()
    c.pose_staleness_s = 1.0
    for k, v in overrides.items():
        setattr(c, k, v)
    return c


def test_no_message_yet_is_not_fresh():
    src = PoseSource(_cfg(), socket=MockSocket([]))
    pose, fresh = src.get_current(now_s=0.0)
    assert pose is None and fresh is False


def test_handle_message_with_known_pose_is_fresh_and_returns_pose():
    src = PoseSource(_cfg(), socket=MockSocket([]))
    payload = {"v": 1, "seq": 0, "ts": 0.0, "pose_known": True,
               "pose": {"x": 1.0, "y": 2.0, "theta": 0.5}, "marker_ids": [3]}
    src.handle_message(payload, received_at=10.0)
    pose, fresh = src.get_current(now_s=10.2)
    assert fresh is True
    assert pose == {"x": 1.0, "y": 2.0, "theta": 0.5}


def test_pose_known_false_returns_none_pose_but_fresh_true():
    src = PoseSource(_cfg(), socket=MockSocket([]))
    payload = {"v": 1, "seq": 0, "ts": 0.0, "pose_known": False, "pose": None, "marker_ids": []}
    src.handle_message(payload, received_at=5.0)
    pose, fresh = src.get_current(now_s=5.1)
    assert fresh is True
    assert pose is None


def test_stale_message_reports_not_fresh():
    src = PoseSource(_cfg(pose_staleness_s=1.0), socket=MockSocket([]))
    payload = {"v": 1, "seq": 0, "ts": 0.0, "pose_known": True,
               "pose": {"x": 0.0, "y": 0.0, "theta": 0.0}, "marker_ids": [1]}
    src.handle_message(payload, received_at=0.0)
    pose, fresh = src.get_current(now_s=5.0)
    assert fresh is False
    assert pose is None


def test_end_to_end_with_mock_socket_via_run_loop():
    script = [
        {"v": 1, "seq": 0, "ts": 0.0, "pose_known": True,
         "pose": {"x": 0.5, "y": -0.5, "theta": 1.0}, "marker_ids": [2]},
    ]
    src = PoseSource(_cfg(), socket=MockSocket(script))
    src.start()
    try:
        deadline = time.monotonic() + 2.0
        pose = None
        while time.monotonic() < deadline:
            pose, fresh = src.get_current()
            if pose is not None:
                break
            time.sleep(0.01)
        assert pose == {"x": 0.5, "y": -0.5, "theta": 1.0}
    finally:
        src.stop()
