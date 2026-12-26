"""FaceSource -- subscribes directly to Emotion/publisher.py's ZMQ "face"
topic and applies Emotion/README.md consumer rule 1 (staleness): no
message for `staleness_s` means "treat as no face", never latch stale
data.

Direct ZMQ, not through Kiosk/greetingd's WebSocket bridge -- see README
"Design decisions" for why (short version: greetingd deliberately drops
`gaze`, which is this module's entire reason to exist, and this is meant
to run on the same board as Emotion/, so there's no browser/cross-board
boundary to bridge across).

Runs the actual `recv()` loop on a background thread (blocking pyzmq API,
same reasoning Speech/ws_server.py gives for using a thread instead of
async for blocking C-library calls) and exposes a non-blocking
`get_current(now_s)` the 60fps render loop polls every frame -- so a slow
or stalled ZMQ connection can never stall a rendered frame, it just reads
as "no face" once staleness_s elapses.
"""

import json
import logging
import threading
import time

log = logging.getLogger("animation.face_source")


class FaceSource:
    def __init__(self, endpoint, topic, staleness_s, socket_factory=None):
        self._endpoint = endpoint
        self._topic = topic
        self._staleness_s = staleness_s
        self._socket_factory = socket_factory or self._real_socket

        self._lock = threading.Lock()
        self._latest = None
        self._received_at = None
        self._thread = None
        self._stop = threading.Event()

    def _real_socket(self):
        import zmq  # noqa: PLC0415 (lazy: dev/test code paths never need pyzmq installed)

        ctx = zmq.Context.instance()
        sock = ctx.socket(zmq.SUB)
        sock.connect(self._endpoint)
        sock.setsockopt_string(zmq.SUBSCRIBE, self._topic)
        # Short recv timeout so the loop wakes up regularly to check
        # self._stop instead of blocking forever on a socket that will
        # never receive anything again (Emotion/ never started, or died).
        sock.setsockopt(zmq.RCVTIMEO, 500)
        return sock

    def start(self):
        if self._thread is not None:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True, name="face-source")
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
            self._thread = None

    def _run(self):
        sock = None
        while not self._stop.is_set() and sock is None:
            try:
                sock = self._socket_factory()
            except Exception as exc:  # noqa: BLE001
                log.warning("face_source socket init failed: %s (retrying)", exc)
                self._stop.wait(1.0)
        if sock is None:
            return
        try:
            try:
                import zmq
                again_exc = zmq.Again
            except Exception:  # noqa: BLE001
                again_exc = ()
            while not self._stop.is_set():
                try:
                    _topic, payload = sock.recv_multipart()
                except again_exc:
                    continue
                except Exception as exc:  # noqa: BLE001
                    if isinstance(exc, TimeoutError):
                        continue
                    log.warning("face_source recv error: %s", exc)
                    self._stop.wait(0.25)
                    continue
                self.handle_message(payload)
        finally:
            close = getattr(sock, "close", None)
            if close:
                close()

    def handle_message(self, payload, received_at=None):
        """Parse and record one raw ZMQ payload. Split out from `_run` so
        tests can feed messages directly -- no thread, no socket, no zmq
        import needed (see tests/test_face_source.py)."""
        try:
            msg = json.loads(payload)
        except (ValueError, TypeError):
            return  # a malformed frame is dropped, not fatal -- next message wins
        if not isinstance(msg, dict):
            return
        with self._lock:
            self._latest = msg
            self._received_at = received_at if received_at is not None else time.monotonic()

    def get_current(self, now_s=None):
        """Non-blocking: the most recent message, or None if there has
        never been one, or the most recent one is older than staleness_s.
        Safe to call every render frame."""
        now_s = time.monotonic() if now_s is None else now_s
        with self._lock:
            latest, received_at = self._latest, self._received_at
        if latest is None or received_at is None:
            return None
        if now_s - received_at > self._staleness_s:
            return None
        return latest


class MockSocket:
    """Feeds a scripted sequence of (delay_s, payload_dict) pairs to a
    FaceSource as if they arrived over the wire, for `animation_service.py
    --mock` and for local dev without a board. Raises zmq.Again-shaped
    behavior (via a plain Exception the real code already treats as
    timeout) once the script is exhausted, so the render loop settles into
    "stale, no face" exactly like a real disconnected socket would."""

    def __init__(self, script, topic=b"face"):
        self._script = list(script)
        self._topic = topic
        self._i = 0

    def recv_multipart(self):
        if self._i >= len(self._script):
            # Sleep before raising, same as a real socket's RCVTIMEO would
            # block before giving up -- without this, the background
            # thread in face_source.py busy-spins at 100% CPU once the
            # script runs out instead of idling like a real disconnected
            # socket would.
            time.sleep(0.5)
            raise TimeoutError("mock script exhausted")
        delay_s, payload = self._script[self._i]
        self._i += 1
        if delay_s:
            time.sleep(delay_s)
        return [self._topic, json.dumps(payload).encode("utf-8")]

    def close(self):
        pass
