"""Pure go-to-goal controller: current Pose2D + goal Pose2D -> a velocity
command. No ZMQ, no serial, no threads, no clock reads -- everything it
needs is passed in, so it's the most exhaustively unit-testable piece of
Navigation/ (same reasoning as pose2d.py). navigator_service.py is the thin
wiring around this: read pose_source.py, call compute_command, write the
result into motion_link.py.

Two-phase strategy, standard for a differential-ish drivetrain that can't
strafe (UNVERIFIED which drivetrain ShrikeFi actually ends up driving --
see README; this controller only assumes "one linear speed, one turn
rate", true of almost anything):

  1. If heading error to the goal exceeds heading_lock_rad, turn in place
     (linear=0) rather than driving an arc -- avoids carving a wide circle
     when the goal starts out behind the robot.
  2. Otherwise drive forward proportional to distance while continuing to
     correct heading, and once within position tolerance, optionally
     rotate in place to match the goal's final heading before declaring
     `reached`.

Both proportional gains (Config.kp_linear/kp_angular) are untuned
placeholders -- there's no real drivetrain yet to tune them against.
"""

import math
from dataclasses import dataclass

from pose2d import Pose2D, angle_delta


@dataclass(frozen=True)
class NavCommand:
    linear_mps: float
    angular_rps: float
    reached: bool


def _clamp(value, limit):
    if limit <= 0:
        return 0.0
    return max(-limit, min(limit, value))


def compute_command(current: Pose2D, goal: Pose2D, config, align_final_heading=True) -> NavCommand:
    dx = goal.x - current.x
    dy = goal.y - current.y
    distance = math.hypot(dx, dy)

    if distance > config.goal_reached_tolerance_m:
        heading_to_goal = math.atan2(dy, dx)
        heading_error = angle_delta(current.theta, heading_to_goal)

        angular = _clamp(config.kp_angular * heading_error, config.max_angular_rps)
        if abs(heading_error) > config.heading_lock_rad:
            linear = 0.0
        else:
            linear = _clamp(config.kp_linear * distance, config.max_linear_mps)
        return NavCommand(linear, angular, reached=False)

    if align_final_heading:
        heading_error = angle_delta(current.theta, goal.theta)
        if abs(heading_error) > config.goal_reached_tolerance_rad:
            angular = _clamp(config.kp_angular * heading_error, config.max_angular_rps)
            return NavCommand(0.0, angular, reached=False)

    return NavCommand(0.0, 0.0, reached=True)
