"""Tests for face_source.FaceSource -- no zmq import needed: handle_message()
is called directly (see face_source.py's docstring for why it's split out
from the thread loop), and get_current() takes an explicit now_s."""

import json

from face_source import FaceSource, MockSocket


def _source(staleness_s=2.0):
    return FaceSource("tcp://127.0.0.1:5556", "face", staleness_s)


def test_no_message_yet_returns_none():
    src = _source()
    assert src.get_current(now_s=0.0) is None


def test_fresh_message_is_returned():
    src = _source(staleness_s=2.0)
    src.handle_message(json.dumps({"face_detected": True}).encode(), received_at=10.0)
    assert src.get_current(now_s=10.5) == {"face_detected": True}


def test_message_older_than_staleness_is_none():
    src = _source(staleness_s=2.0)
    src.handle_message(json.dumps({"face_detected": True}).encode(), received_at=10.0)
    assert src.get_current(now_s=12.1) is None  # 2.1s old > 2.0s staleness


def test_message_exactly_at_staleness_boundary_is_still_fresh():
    src = _source(staleness_s=2.0)
    src.handle_message(json.dumps({"face_detected": True}).encode(), received_at=10.0)
    assert src.get_current(now_s=12.0) == {"face_detected": True}  # exactly 2.0s -- not > staleness


def test_malformed_json_is_dropped_not_raised():
    src = _source()
    src.handle_message(b"not json", received_at=1.0)
    assert src.get_current(now_s=1.0) is None


def test_non_dict_json_is_dropped():
    src = _source()
    src.handle_message(b"[1, 2, 3]", received_at=1.0)
    assert src.get_current(now_s=1.0) is None


def test_a_later_message_replaces_the_earlier_one():
    src = _source()
    src.handle_message(json.dumps({"track_id": 1}).encode(), received_at=1.0)
    src.handle_message(json.dumps({"track_id": 2}).encode(), received_at=1.5)
    assert src.get_current(now_s=1.5) == {"track_id": 2}


def test_mock_socket_delivers_scripted_messages_in_order():
    script = [(0, {"a": 1}), (0, {"a": 2})]
    sock = MockSocket(script)
    topic, payload = sock.recv_multipart()
    assert topic == b"face"
    assert json.loads(payload) == {"a": 1}
    _topic, payload2 = sock.recv_multipart()
    assert json.loads(payload2) == {"a": 2}


def test_mock_socket_raises_once_exhausted():
    sock = MockSocket([(0, {"a": 1})])
    sock.recv_multipart()
    try:
        sock.recv_multipart()
        raise AssertionError("expected an exception once the script is exhausted")
    except TimeoutError:
        pass


def test_end_to_end_with_mock_socket_via_run_loop():
    # Exercises _run()/start()/stop() for real (a real background thread),
    # unlike the other tests here which call handle_message() directly --
    # this is the one test that would catch a bug in the thread wiring
    # itself, not just the pure logic it calls into.
    script = [(0, {"face_detected": True, "track_id": 1})]
    src = FaceSource("unused", "face", staleness_s=5.0, socket_factory=lambda: MockSocket(script))
    src.start()
    try:
        import time
        deadline = time.monotonic() + 2.0
        seen = None
        while time.monotonic() < deadline:
            seen = src.get_current()
            if seen is not None:
                break
            time.sleep(0.01)
        assert seen == {"face_detected": True, "track_id": 1}
    finally:
        src.stop()
