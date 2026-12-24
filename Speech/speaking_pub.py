"""Tells the face LCD when Punch is talking, so its mouth can move.

Publishes `speech {"speaking": true|false}` over ZMQ about ten times a second,
so a subscriber that starts late or misses a message corrects itself. Needs
pyzmq; without it this is a no-op and speech works as before.
"""

import json
import logging
import threading

logger = logging.getLogger("punch-speechd")


class SpeakingPublisher:
    def __init__(self, bind="tcp://127.0.0.1:5558", interval_s=0.1):
        self.speaking = False
        self._bind = bind
        self._interval_s = interval_s
        self._stop = threading.Event()
        self._thread = None

    def set(self, speaking):
        self.speaking = bool(speaking)

    def start(self):
        try:
            import zmq  # noqa: PLC0415 (optional dependency)
        except ImportError:
            logger.warning("pyzmq not installed; the face will not move its mouth")
            return
        sock = zmq.Context.instance().socket(zmq.PUB)
        sock.setsockopt(zmq.LINGER, 0)
        try:
            sock.bind(self._bind)
        except zmq.ZMQError as exc:
            logger.warning("cannot publish speaking state on %s: %s", self._bind, exc)
            sock.close()
            return
        self._thread = threading.Thread(target=self._run, args=(sock,), daemon=True)
        self._thread.start()

    def _run(self, sock):
        # The socket is used only on this thread after bind (zmq sockets are
        # not thread-safe).
        try:
            while not self._stop.wait(self._interval_s):
                sock.send_multipart([b"speech", json.dumps({"speaking": self.speaking}).encode()])
        finally:
            sock.close()

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
