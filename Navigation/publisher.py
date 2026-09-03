"""ZMQ PUB for the robot's beacon-derived pose -- same pattern as
Emotion/publisher.py (multipart [topic, json], PUB/SUB, fire-and-forget: a
consumer that isn't listening just misses frames, there's no queue to back
up). Separate socket/port from Emotion's face topic (5556) and
Kiosk/greetingd's WS bridge (8766) -- this is a different kind of signal
(robot pose, not face/visitor state) with its own consumer (navigator_service.py,
and potentially Kiosk/ for an on-screen "where am I" debug view later).

Payload schema (v1):
    {
      "v": 1,
      "seq": int,               # monotonically increasing, wraps never (int)
      "ts": float,               # time.time() when the estimate was computed
      "pose_known": bool,
      "pose": {"x": float, "y": float, "theta": float} | null,
      "marker_ids": [int, ...],  # which beacons contributed, empty if none
    }

Consumer rules (mirroring Emotion/README.md's "how to consume this"):
  1. Staleness: if you haven't received a message in
     Config.pose_staleness_s, treat the last known pose as untrustworthy
     (stop, don't dead-reckon indefinitely) -- same reasoning as Emotion's
     face staleness rule, same failure mode (a frozen/crashed publisher
     should not look like "robot is still exactly here").
  2. pose_known=false means markers were checked and none matched the
     beacon map this tick -- different from staleness (the publisher is
     alive and looked, it just didn't see a beacon). Callers should
     distinguish "no fresh message" from "fresh message saying unknown".
"""

import json
import time


class PosePublisher:
    def __init__(self, config, zmq_module=None):
        zmq = zmq_module
        if zmq is None:
            import zmq as zmq  # noqa: PLC0414 -- local import, same as Emotion/publisher.py
        self._zmq = zmq
        self._ctx = zmq.Context.instance()
        self._sock = self._ctx.socket(zmq.PUB)
        self._sock.bind(config.pose_zmq_bind)
        self._topic = config.pose_zmq_topic.encode("utf-8")
        self._seq = 0

    def publish(self, estimate, now_s=None):
        """estimate: a beacon_detector.RobotPoseEstimate (or None for
        pose_known=false with no marker_ids)."""
        now_s = time.time() if now_s is None else now_s
        payload = encode_pose_message(estimate, self._seq, now_s)
        self._sock.send_multipart([self._topic, json.dumps(payload).encode("utf-8")])
        self._seq += 1
        return payload

    def close(self):
        self._sock.close(linger=0)


def encode_pose_message(estimate, seq, ts):
    """Pure function, split out from PosePublisher.publish so the payload
    shape is directly unit-testable without a real zmq socket."""
    if estimate is None or estimate.pose is None:
        return {
            "v": 1, "seq": seq, "ts": ts,
            "pose_known": False, "pose": None,
            "marker_ids": list(estimate.marker_ids) if estimate else [],
        }
    p = estimate.pose
    return {
        "v": 1, "seq": seq, "ts": ts,
        "pose_known": True,
        "pose": {"x": p.x, "y": p.y, "theta": p.theta},
        "marker_ids": list(estimate.marker_ids),
    }
