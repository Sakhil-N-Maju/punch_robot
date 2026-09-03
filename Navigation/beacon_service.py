#!/usr/bin/env python3
"""Entrypoint: camera -> ArUco detection -> beacon map -> pose -> ZMQ
publish. Mirrors Emotion/*_service.py's shape (Type=notify systemd unit,
--mock flag, SIGTERM/SIGINT handling, watchdog petted from inside the main
loop) -- see punch-beacond.service.

    python3 beacon_service.py            # real camera, real map
    python3 beacon_service.py --mock     # synthetic frames, no camera/display needed
"""

import argparse
import signal
import sys
import time

import numpy as np

import sdnotify
from beacon_detector import detect_markers_in_frame, estimate_pose, make_detector
from beacon_map import BeaconMap
from capture import MockCamera, USBCamera
from config import Config
from publisher import PosePublisher

_running = True


def _handle_signal(signum, frame):  # noqa: ARG001
    global _running
    _running = False


def _camera_matrix(config):
    return np.array([
        [config.camera_fx, 0.0, config.camera_cx],
        [0.0, config.camera_fy, config.camera_cy],
        [0.0, 0.0, 1.0],
    ], dtype=np.float64)


def _mock_frames():
    """A handful of blank frames -- enough to exercise the read/detect/
    publish loop end to end without a camera. detectMarkers() will
    correctly find zero markers in a blank frame; that's the point (the
    loop must handle "nothing detected this tick" cleanly, which is the
    common case even with a real camera whenever no beacon is in view)."""
    blank = np.zeros((480, 640, 3), dtype=np.uint8)
    return [blank] * 20


def run(config, mock=False, zmq_module=None):
    global _running
    _running = True

    beacon_map = BeaconMap.from_json_file(config.beacon_map_path) if not mock else BeaconMap([])
    detector = make_detector()
    camera_matrix = _camera_matrix(config)
    dist_coeffs = np.zeros((5, 1))  # UNVERIFIED placeholder -- see README

    camera = MockCamera(_mock_frames()) if mock else USBCamera(
        config.camera_device_index, config.camera_width, config.camera_height)
    publisher = PosePublisher(config, zmq_module=zmq_module)

    period = 1.0 / config.detect_hz
    last_watchdog = time.monotonic()
    sdnotify.ready()
    sdnotify.status(f"beacon_service running (mock={mock}, {len(beacon_map)} beacons known)")

    try:
        while _running:
            tick_start = time.monotonic()
            frame, ts = camera.read()
            if frame is not None:
                corners, ids = detect_markers_in_frame(frame, detector)
                estimate = estimate_pose(corners, ids, beacon_map, camera_matrix, dist_coeffs, timestamp_s=ts)
                publisher.publish(estimate)

            now = time.monotonic()
            if now - last_watchdog >= config.watchdog_interval_s / 2:
                sdnotify.watchdog()
                last_watchdog = now

            elapsed = time.monotonic() - tick_start
            sleep_for = period - elapsed
            if sleep_for > 0:
                time.sleep(sleep_for)
    finally:
        sdnotify.stopping()
        camera.close()
        publisher.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mock", action="store_true", help="synthetic frames, no camera/beacon map file needed")
    args = parser.parse_args(argv)

    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    config = Config()
    run(config, mock=args.mock)
    return 0


if __name__ == "__main__":
    sys.exit(main())
