"""animation_service entrypoint.

Renders the face-LCD animation, driven by Emotion/'s face signal
(subscribed directly over ZMQ -- see README "Design decisions" for why
this doesn't go through Kiosk/greetingd's WebSocket bridge).

    python3 animation_service.py            # real pygame + zmq
    python3 animation_service.py --mock     # scripted demo visitor, no
                                             # Emotion/ instance or camera
                                             # needed -- still opens a real
                                             # pygame window (nothing to
                                             # mock on the rendering side,
                                             # unlike Speech's --mock)
"""

import argparse
import logging
import signal
import time

import sdnotify
from config import Config
from face_source import FaceSource, MockSocket
from state import FaceAnimationState

logger = logging.getLogger("punch-animationd")

# A scripted visitor for --mock: idle, then a face appears (still deciding
# who it is), resolves to a known visitor, lingers, leaves, then a second,
# unknown visitor arrives -- exercises every expression state
# (idle/attentive/greeting_known/greeting_unknown) without a board.
_MOCK_SCRIPT = [
    (2.0, {"v": 3, "face_detected": True, "position": "center", "gaze": {"x": 0.1, "y": -0.1},
           "track_id": 1, "identity": {"status": "pending", "name": None, "score": 0.0}}),
    (0.6, {"v": 3, "face_detected": True, "position": "center", "gaze": {"x": 0.05, "y": -0.05},
           "track_id": 1, "identity": {"status": "known", "name": "Dr. Sarika S", "score": 0.71}}),
    (0.3, {"v": 3, "face_detected": True, "position": "center", "gaze": {"x": -0.15, "y": 0.1},
           "track_id": 1, "identity": {"status": "known", "name": "Dr. Sarika S", "score": 0.68}}),
    (4.0, {"v": 3, "face_detected": False, "position": None, "gaze": None,
           "track_id": None, "identity": {"status": "disabled", "name": None, "score": 0.0}}),
    (3.0, {"v": 3, "face_detected": True, "position": "left", "gaze": {"x": -0.4, "y": 0.0},
           "track_id": 2, "identity": {"status": "unknown", "name": None, "score": 0.0}}),
    (5.0, {"v": 3, "face_detected": False, "position": None, "gaze": None,
           "track_id": None, "identity": {"status": "disabled", "name": None, "score": 0.0}}),
]


def _make_source(config, mock):
    if mock:
        return FaceSource(config.zmq_endpoint, config.zmq_topic, config.staleness_s,
                           socket_factory=lambda: MockSocket(_MOCK_SCRIPT))
    return FaceSource(config.zmq_endpoint, config.zmq_topic, config.staleness_s)


def run(config, mock):
    from renderers import make_renderer  # noqa: PLC0415 (lazy: keeps pygame off the import
    # path for anything that only needs config/state/face_source, e.g. tests)

    source = _make_source(config, mock)
    source.start()
    # Mouth movement is extra: the mock demo runs without a speech feed.
    speech = None if mock else FaceSource(config.speech_endpoint, "speech", 0.5)
    if speech:
        speech.start()
    state = FaceAnimationState(config)
    renderer = make_renderer(config)

    stop_requested = {"flag": False}

    def _on_signal(signum, _frame):
        stop_requested["flag"] = True

    signal.signal(signal.SIGTERM, _on_signal)
    signal.signal(signal.SIGINT, _on_signal)

    clock_start = time.monotonic()
    frame_interval = 1.0 / config.target_fps
    last_watchdog = 0.0
    sdnotify.ready()
    sdnotify.status("rendering")
    logger.info("punch-animationd running (mock=%s, %dx%d @ %dfps)",
                mock, config.screen_width, config.screen_height, config.target_fps)
    try:
        running = True
        while running and not stop_requested["flag"]:
            frame_start = time.monotonic()
            running = renderer.pump_events()
            face = source.get_current(frame_start)
            said = speech.get_current(frame_start) if speech else None
            said = said or {}
            params = state.update(frame_start - clock_start, face, bool(said.get("speaking")),
                                  level=said.get("level"), mood=said.get("mood", "neutral"),
                                  listening=bool(said.get("listening")))
            renderer.render(params)
            if frame_start - last_watchdog >= config.watchdog_interval_s / 2:
                sdnotify.watchdog()
                last_watchdog = frame_start
            elapsed = time.monotonic() - frame_start
            time.sleep(max(0.0, frame_interval - elapsed))
    finally:
        sdnotify.stopping()
        source.stop()
        if speech:
            speech.stop()
        renderer.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mock", action="store_true",
                         help="scripted demo visitor instead of a real Emotion/ ZMQ feed")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    try:
        run(Config(), args.mock)
    except Exception:
        logger.exception("fatal error in punch-animationd")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
