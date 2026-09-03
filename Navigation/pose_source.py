"""Subscribes to publisher.py's ZMQ "position" topic on a background
thread and exposes the latest pose with staleness handling -- same shape as
Animation/face_source.py (background-thread SUB + get_current(now_s), a
MockSocket test double, handle_message() split out for testability).
"""

import json
import threading
import time


class MockSocket:
    """Replays a scripted sequence of (topic, payload_dict) messages, one
    per recv_multipart() call, then blocks (like a real SUB socket with
    RCVTIMEO would) rather than busy-spinning -- see Animation/face_source.py's
    MockSocket, which had exactly this bug on the first pass: exhausting the
    script raised TimeoutError instantly forever, pinning a CPU core."""

    def __init__(self, script, topic="position"):
        self._script = list(script)
        self._idx = 0
        self._topic = topic.encode("utf-8")

    def recv_multipart(self):
        if self._idx < len(self._script):
            payload = self._script[self._idx]
            self._idx += 1
            return [self._topic, json.dumps(payload).encode("utf-8")]
        time.sleep(0.5)
        raise TimeoutError("mock script exhausted")

    def close(self, linger=0):
        pass


class PoseSource:
    def __init__(self, config, zmq_module=None, socket=None):
        self._config = config
        self._staleness_s = config.pose_staleness_s
        self._lock = threading.Lock()
        self._latest = None          # last decoded message dict, or None
        self._latest_received_at = None
        self._stop = threading.Event()
        self._thread = None

        if socket is not None:
            self._sock = socket
            self._owns_socket = False
        else:
            zmq = zmq_module
            if zmq is None:
                import zmq as zmq  # noqa: PLC0414
            ctx = zmq.Context.instance()
            sock = ctx.socket(zmq.SUB)
            sock.connect(config.pose_zmq_endpoint)
            sock.setsockopt_string(zmq.SUBSCRIBE, config.pose_zmq_topic)
            try:
                sock.setsockopt(zmq.RCVTIMEO, 500)
            except AttributeError:
                pass
            self._sock = sock
            self._owns_socket = True

    def handle_message(self, payload, received_at=None):
        received_at = time.monotonic() if received_at is None else received_at
        with self._lock:
            self._latest = payload
            self._latest_received_at = received_at

    def get_current(self, now_s=None):
        """Returns (pose_dict_or_None, fresh: bool). pose_dict_or_None is
        the raw decoded payload (see publisher.py's schema) -- None if
        nothing has ever been received OR the last message said
        pose_known=false. fresh=False if the last message is older than
        pose_staleness_s (or nothing has been received yet) -- callers
        should treat a stale pose the same as no pose."""
        now_s = time.monotonic() if now_s is None else now_s
        with self._lock:
            latest, received_at = self._latest, self._latest_received_at
        if latest is None or received_at is None:
            return None, False
        fresh = (now_s - received_at) <= self._staleness_s
        if not fresh or not latest.get("pose_known"):
            return None, fresh
        return latest["pose"], fresh

    def _run(self):
        while not self._stop.is_set():
            try:
                _topic, raw = self._sock.recv_multipart()
            except Exception:  # noqa: BLE001 -- timeout or closed socket
                continue
            try:
                payload = json.loads(raw.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                continue
            self.handle_message(payload)

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        if self._owns_socket:
            self._sock.close(linger=0)
