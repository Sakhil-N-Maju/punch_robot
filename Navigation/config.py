"""Config for both Navigation/ services (beacon_service.py, navigator_service.py),
one dataclass, same `_env()` env-var-override pattern as Emotion/config.py,
Speech/config.py, Kiosk/greetingd/config.py, Animation/config.py. Prefix is
NAV_ for everything -- the two services share this one file/class rather
than getting their own, since most of the values (the ZMQ pose topic, the
beacon map path) are meaningful to both.
"""

import os
from dataclasses import dataclass, field


def _env(name, default, cast=str):
    raw = os.environ.get(name)
    if raw is None:
        return default
    if cast is bool:
        return raw.strip().lower() in ("1", "true", "yes", "on")
    return cast(raw)


@dataclass
class Config:
    # --- beacon_service.py (camera + ArUco -> pose) ---
    camera_device_index: int = field(default_factory=lambda: _env("NAV_CAMERA_DEVICE", 0, int))
    camera_width: int = field(default_factory=lambda: _env("NAV_CAMERA_WIDTH", 640, int))
    camera_height: int = field(default_factory=lambda: _env("NAV_CAMERA_HEIGHT", 480, int))
    aruco_dictionary: str = field(default_factory=lambda: _env("NAV_ARUCO_DICT", "DICT_4X4_50", str))
    beacon_map_path: str = field(default_factory=lambda: _env(
        "NAV_BEACON_MAP", os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "beacon_map.json"), str))
    # UNVERIFIED placeholders -- see README "What could not be verified
    # here": must be replaced with a real cv2 camera calibration for
    # whatever camera actually ships on the robot. fx/fy/cx/cy assume a
    # simple pinhole model with the principal point at image center and no
    # lens distortion, which is never true of a real webcam.
    camera_fx: float = field(default_factory=lambda: _env("NAV_CAMERA_FX", 600.0, float))
    camera_fy: float = field(default_factory=lambda: _env("NAV_CAMERA_FY", 600.0, float))
    camera_cx: float = field(default_factory=lambda: _env("NAV_CAMERA_CX", 320.0, float))
    camera_cy: float = field(default_factory=lambda: _env("NAV_CAMERA_CY", 240.0, float))
    detect_hz: float = field(default_factory=lambda: _env("NAV_DETECT_HZ", 10.0, float))

    # --- pose publish (beacon_service.py -> ZMQ) ---
    pose_zmq_bind: str = field(default_factory=lambda: _env("NAV_POSE_ZMQ_BIND", "tcp://0.0.0.0:5557", str))
    pose_zmq_topic: str = field(default_factory=lambda: _env("NAV_POSE_ZMQ_TOPIC", "position", str))

    # --- pose subscribe (navigator_service.py <- ZMQ) ---
    pose_zmq_endpoint: str = field(default_factory=lambda: _env("NAV_POSE_ZMQ_ENDPOINT", "tcp://127.0.0.1:5557", str))
    pose_staleness_s: float = field(default_factory=lambda: _env("NAV_POSE_STALENESS_S", 1.0, float))

    # --- navigator_service.py -> ShrikeFi serial link ---
    serial_port: str = field(default_factory=lambda: _env("NAV_SERIAL_PORT", "/dev/ttyUSB0", str))
    serial_baud: int = field(default_factory=lambda: _env("NAV_SERIAL_BAUD", 115200, int))
    heartbeat_hz: float = field(default_factory=lambda: _env("NAV_HEARTBEAT_HZ", 10.0, float))
    # Must match (or be tighter than) the watchdog timeout ShrikeFi's own
    # firmware uses to zero the motors -- see firmware/shrikefi_firmware.ino
    # and motion_link.py's module docstring for the dead-man's-switch design.
    command_timeout_s: float = field(default_factory=lambda: _env("NAV_COMMAND_TIMEOUT_S", 0.5, float))

    # --- navigator.py go-to-goal controller ---
    max_linear_mps: float = field(default_factory=lambda: _env("NAV_MAX_LINEAR_MPS", 0.3, float))
    max_angular_rps: float = field(default_factory=lambda: _env("NAV_MAX_ANGULAR_RPS", 1.0, float))
    goal_reached_tolerance_m: float = field(default_factory=lambda: _env("NAV_GOAL_TOLERANCE_M", 0.15, float))
    goal_reached_tolerance_rad: float = field(default_factory=lambda: _env("NAV_GOAL_TOLERANCE_RAD", 0.2, float))
    # Below this heading error, drive forward while turning; above it, spin
    # in place first. Keeps the robot from carving a huge arc when it's
    # pointed almost the opposite way from the goal.
    heading_lock_rad: float = field(default_factory=lambda: _env("NAV_HEADING_LOCK_RAD", 0.6, float))
    # Proportional gains for navigator.py's controller. Untuned defaults
    # (see README) -- real values depend on the drivetrain ShrikeFi ends up
    # controlling, which doesn't exist yet.
    kp_linear: float = field(default_factory=lambda: _env("NAV_KP_LINEAR", 0.6, float))
    kp_angular: float = field(default_factory=lambda: _env("NAV_KP_ANGULAR", 1.5, float))

    watchdog_interval_s: float = field(default_factory=lambda: _env("NAV_WATCHDOG_INTERVAL_S", 5.0, float))
