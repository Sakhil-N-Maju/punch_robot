#!/usr/bin/env python3
"""Entrypoint: beacon pose (via ZMQ) -> go-to-goal controller -> ShrikeFi
serial link. Mirrors the other punch-*.service entrypoints (Type=notify,
--mock flag, SIGTERM/SIGINT, watchdog) -- see punch-navigatord.service.

OPEN PRODUCT QUESTION, not a code gap: nothing in the repo yet decides
*when* or *where* the robot should drive itself -- there's no "go greet
whoever's at the door" or "patrol the hall" trigger defined anywhere
(Kiosk/, Speech/, and Animation/ all react to a visitor; none of them
currently issue a movement goal). Rather than guess at that product
decision, this entrypoint takes a single goal from the command line
(--goal X Y THETA_DEG) or NAV_GOAL_FILE (a JSON {"x":,"y":,"theta_deg":}
that can be rewritten by whatever ends up deciding goals later) and drives
to it once; with neither, it idles -- connects to ShrikeFi, sends a
zero-velocity heartbeat forever, and holds position. That keeps the
dead-man's-switch link alive and testable without inventing the "what
decides to move" piece that isn't this module's call to make.

    python3 navigator_service.py                          # idle, holds position
    python3 navigator_service.py --goal 1.0 2.0 90         # drive to (1, 2), face 90 deg
    python3 navigator_service.py --mock --goal 1.0 0.0 0   # FakeSerial, no ShrikeFi needed
"""

import argparse
import json
import logging
import math
import os
import signal
import sys
import time

log = logging.getLogger("navigator_service")

import sdnotify
from config import Config
from motion_link import FakeSerial, MotionLink
from navigator import compute_command
from pose2d import Pose2D
from pose_source import PoseSource

_running = True


def _handle_signal(signum, frame):  # noqa: ARG001
    global _running
    _running = False


def _parse_goal_data(data):
    if not data or data.get("clear"):
        return None
    return Pose2D(float(data["x"]), float(data["y"]), math.radians(float(data.get("theta_deg", 0.0))))


class GoalWatcher:
    """Hot-reloads NAV_GOAL_FILE when modified so goals can be pushed live."""

    def __init__(self, goal_file=None, initial_goal=None):
        self.goal_file = goal_file
        self.goal = initial_goal
        self._mtime = None
        if initial_goal is None and goal_file:
            self.poll()

    def poll(self):
        if not self.goal_file:
            return self.goal
        try:
            st = os.stat(self.goal_file)
        except FileNotFoundError:
            if self._mtime is not None:
                self._mtime = None
                self.goal = None
            return self.goal
        except OSError:
            return self.goal

        if self._mtime == st.st_mtime:
            return self.goal
        self._mtime = st.st_mtime
        try:
            with open(self.goal_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.goal = _parse_goal_data(data)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            log.warning("ignoring malformed NAV_GOAL_FILE %s: %s", self.goal_file, exc)
        return self.goal


def _load_goal(args, config):
    if args.goal is not None:
        x, y, theta_deg = args.goal
        return Pose2D(x, y, math.radians(theta_deg))
    goal_file = os.environ.get("NAV_GOAL_FILE")
    if goal_file and os.path.exists(goal_file):
        with open(goal_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        return _parse_goal_data(data)
    return None


def _open_serial(config, mock):
    if mock:
        return FakeSerial()
    import serial  # pyserial -- only imported for the real (non-mock) path
    return serial.Serial(config.serial_port, config.serial_baud, timeout=0.05)


def run(config, goal, mock=False, zmq_module=None, pose_socket=None, tick_hz=20.0,
        goal_file=None):
    global _running
    _running = True

    pose_source = PoseSource(config, zmq_module=zmq_module, socket=pose_socket)
    pose_source.start()

    serial_obj = _open_serial(config, mock)
    link = MotionLink(config, serial_obj)
    link.start()

    watched_file = goal_file if goal_file is not None else (os.environ.get("NAV_GOAL_FILE") if goal is None else None)
    watcher = GoalWatcher(watched_file, initial_goal=goal)

    period = 1.0 / tick_hz
    last_watchdog = time.monotonic()
    sdnotify.ready()
    sdnotify.status(f"navigator_service running (mock={mock}, goal={'set' if watcher.goal else 'none (idle)'})")

    try:
        while _running:
            tick_start = time.monotonic()
            active_goal = watcher.poll() if goal is None else goal
            pose_dict, fresh = pose_source.get_current()

            if active_goal is None or pose_dict is None or not fresh:
                # No goal, or we don't currently know where we are: hold
                # still. This is the safe default, not an error state --
                # see motion_protocol.py's dead-man's-switch note for why
                # sending zero explicitly (rather than just stopping the
                # heartbeat) is still worth doing while we're connected.
                link.set_velocity(0.0, 0.0)
            else:
                current = Pose2D(pose_dict["x"], pose_dict["y"], pose_dict["theta"])
                cmd = compute_command(current, active_goal, config)
                link.set_velocity(cmd.linear_mps, cmd.angular_rps)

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
        link.set_velocity(0.0, 0.0)
        link.stop()
        pose_source.stop()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mock", action="store_true", help="FakeSerial + no real ShrikeFi needed")
    parser.add_argument("--goal", nargs=3, type=float, metavar=("X", "Y", "THETA_DEG"), default=None)
    args = parser.parse_args(argv)

    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    config = Config()
    goal = _load_goal(args, config) if args.goal is not None else None
    run(config, goal, mock=args.mock, goal_file=os.environ.get("NAV_GOAL_FILE") if args.goal is None else None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
