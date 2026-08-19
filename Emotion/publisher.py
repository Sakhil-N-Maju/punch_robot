"""Output interface: ZMQ PUB (push) + tmpfs JSON snapshot (pull).

Consumers (Animation/ on the same board, Kiosk/ over the LAN) subscribe to
the "face" topic, or poll /run/punch/face.json.

Payload is labels only -- no frames, no crops, no embeddings. As of v3 it
carries an identity *name* for people who have consented to enrolment (see
gallery.py and README "Consent policy"); it still never carries an embedding
or anything a face could be reconstructed from.

Schema history:
  v1 (2026-07-08) emotion classification: display_state/raw_label/probs.
  v2 (2026-08-17) face detection only: face_detected + position.
  v3 (2026-08-19) adds gaze (eye-tracking target), track_id, identity.

`v` is bumped on every breaking change and the ZMQ topic was renamed once
already (emotion -> face) so a stale subscriber cannot silently
misinterpret a new shape. v3 is additive over v2: a v2 consumer that reads
only face_detected/position keeps working.
"""

import json
import os
import tempfile
import time

SCHEMA_VERSION = 3


class EmotionPublisher:
    def __init__(self, cfg):
        self.cfg = cfg
        import zmq
        self._ctx = zmq.Context.instance()
        self._sock = self._ctx.socket(zmq.PUB)
        self._sock.bind(cfg.zmq_bind)
        self._seq = 0
        self._last_sent = 0.0
        self._last_key = None
        self._state_dir_ok = self._ensure_state_dir()
        self._min_interval = 1.0 / cfg.publish_hz if cfg.publish_hz > 0 else 0.0

    def _ensure_state_dir(self):
        d = os.path.dirname(self.cfg.state_file)
        try:
            os.makedirs(d, exist_ok=True)
            return True
        except OSError:
            return False  # e.g. /run not writable on a dev box -- ZMQ still works

    def publish(self, state, analyzing, identity=None, track_id=None, force=False):
        """Send the current state. Returns the payload, or None if throttled.

        Throttling exists so a fast detection loop does not flood slower
        consumers, but any *change* in the discrete fields is sent
        immediately: a greeting must not wait on a rate limiter.
        """
        now = time.monotonic()
        key = (state.get("face_detected"), state.get("position"),
               (identity or {}).get("status"), (identity or {}).get("name"), track_id)
        changed = key != self._last_key
        if not (force or changed) and (now - self._last_sent) < self._min_interval:
            return None

        self._seq += 1
        self._last_sent = now
        self._last_key = key
        payload = {
            "v": SCHEMA_VERSION,
            "seq": self._seq,
            "ts": round(time.time(), 3),
            "analyzing": bool(analyzing),  # drive the camera-active UI dot
            "track_id": track_id,
            "identity": identity or {"status": "disabled", "name": None, "score": 0.0},
            **state,
        }
        # default=float is a backstop, not the fix: numpy scalars (np.float32
        # box coordinates, scores) are not JSON-serialisable and would
        # otherwise crash the service mid-loop. Producers still cast at the
        # source; this stops one missed cast from taking the robot down.
        msg = json.dumps(payload, separators=(",", ":"), default=float)
        self._sock.send_multipart([self.cfg.zmq_topic.encode(), msg.encode()])
        if self._state_dir_ok:
            self._write_atomic(msg)
        return payload

    def _write_atomic(self, msg):
        # atomic replace so a reader never sees a half-written file
        d = os.path.dirname(self.cfg.state_file)
        try:
            fd, tmp = tempfile.mkstemp(dir=d, prefix=".face.")
            with os.fdopen(fd, "w") as f:
                f.write(msg)
            os.replace(tmp, self.cfg.state_file)
        except OSError:
            self._state_dir_ok = False

    def close(self):
        self._sock.close(0)
