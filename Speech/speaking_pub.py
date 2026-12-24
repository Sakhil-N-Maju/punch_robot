"""Tells the face LCD when Punch is talking, so its mouth can move.

Publishes `speech {"speaking", "level", "mood", "listening"}` over ZMQ twenty
times a second, so a subscriber that starts late or misses a message corrects
itself. `level` is how loud the sentence is right now, for lip movement. Needs
pyzmq; without it this is a no-op and speech works as before.
"""

import json
import logging
import threading
import time
from array import array

logger = logging.getLogger("punch-speechd")

FRAME_S = 0.05


def envelope(pcm, sample_rate):
    """Loudness (0..1) of each FRAME_S slice of mono 16-bit PCM."""
    samples = array("h", pcm[:len(pcm) // 2 * 2])
    step = max(1, int(sample_rate * FRAME_S))
    rms = []
    for i in range(0, len(samples), step):
        chunk = samples[i:i + step]
        rms.append((sum(v * v for v in chunk) / len(chunk)) ** 0.5)
    if not rms:
        return []
    # Scale to the loud parts of this sentence, so a quiet voice still moves.
    top = sorted(rms)[int(len(rms) * 0.9)] or 1.0
    return [round(min(1.0, v / top), 2) for v in rms]


class SpeakingPublisher:
    def __init__(self, bind="tcp://127.0.0.1:5558", interval_s=FRAME_S):
        self.speaking = False
        self.listening = False
        self._sentence = ([], "neutral")
        self._started = 0.0
        self._bind = bind
        self._interval_s = interval_s
        self._stop = threading.Event()
        self._thread = None

    def set(self, speaking):
        self._started = time.monotonic()
        self.speaking = bool(speaking)

    def sentence(self, pcm, sample_rate, mood):
        """What is about to be played; call before set(True)."""
        self._sentence = (envelope(pcm, sample_rate), mood)

    def set_listening(self, listening):
        self.listening = bool(listening)

    def message(self):
        levels, mood = self._sentence
        level = 0.0
        if self.speaking:
            i = int((time.monotonic() - self._started) / FRAME_S)
            level = levels[i] if i < len(levels) else 0.0
        return {"speaking": self.speaking, "level": level, "mood": mood,
                "listening": self.listening}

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
                sock.send_multipart([b"speech", json.dumps(self.message()).encode()])
        finally:
            sock.close()

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
