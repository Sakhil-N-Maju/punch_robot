import math

from config import Config
from navigator import compute_command
from pose2d import Pose2D


def _cfg(**overrides):
    c = Config()
    for k, v in overrides.items():
        setattr(c, k, v)
    return c


def test_already_at_goal_with_matching_heading_is_reached():
    cfg = _cfg()
    current = Pose2D(1.0, 1.0, 0.0)
    goal = Pose2D(1.0, 1.0, 0.0)
    cmd = compute_command(current, goal, cfg)
    assert cmd.reached
    assert cmd.linear_mps == 0.0 and cmd.angular_rps == 0.0


def test_goal_directly_ahead_drives_forward_no_turn():
    cfg = _cfg()
    current = Pose2D(0.0, 0.0, 0.0)
    goal = Pose2D(5.0, 0.0, 0.0)
    cmd = compute_command(current, goal, cfg)
    assert not cmd.reached
    assert cmd.linear_mps > 0
    assert abs(cmd.angular_rps) < 1e-9


def test_goal_behind_beyond_heading_lock_spins_in_place_first():
    cfg = _cfg(heading_lock_rad=0.6)
    current = Pose2D(0.0, 0.0, 0.0)
    goal = Pose2D(-5.0, 0.0, 0.0)  # directly behind -> heading error = pi
    cmd = compute_command(current, goal, cfg)
    assert not cmd.reached
    assert cmd.linear_mps == 0.0, "should turn in place, not arc, when far off-heading"
    assert cmd.angular_rps != 0.0


def test_goal_to_the_left_turns_left_positive_angular():
    cfg = _cfg()
    current = Pose2D(0.0, 0.0, 0.0)
    goal = Pose2D(1.0, 1.0, 0.0)  # up and to the left of a robot facing +x
    cmd = compute_command(current, goal, cfg)
    assert cmd.angular_rps > 0, "turning toward +y from heading 0 should be positive angular rate"


def test_goal_to_the_right_turns_right_negative_angular():
    cfg = _cfg()
    current = Pose2D(0.0, 0.0, 0.0)
    goal = Pose2D(1.0, -1.0, 0.0)
    cmd = compute_command(current, goal, cfg)
    assert cmd.angular_rps < 0


def test_linear_and_angular_are_clamped_to_config_max():
    cfg = _cfg(max_linear_mps=0.2, max_angular_rps=0.5, kp_linear=10.0, kp_angular=10.0, heading_lock_rad=3.2)
    current = Pose2D(0.0, 0.0, 0.0)
    goal = Pose2D(100.0, 50.0, 0.0)
    cmd = compute_command(current, goal, cfg)
    assert cmd.linear_mps <= cfg.max_linear_mps + 1e-9
    assert abs(cmd.angular_rps) <= cfg.max_angular_rps + 1e-9


def test_position_reached_but_heading_not_aligned_rotates_in_place():
    cfg = _cfg(goal_reached_tolerance_m=0.15, goal_reached_tolerance_rad=0.1)
    current = Pose2D(1.0, 1.0, 0.0)
    goal = Pose2D(1.0, 1.0, math.pi / 2)
    cmd = compute_command(current, goal, cfg)
    assert not cmd.reached
    assert cmd.linear_mps == 0.0
    assert cmd.angular_rps > 0


def test_align_final_heading_false_skips_rotation_phase():
    cfg = _cfg()
    current = Pose2D(1.0, 1.0, 0.0)
    goal = Pose2D(1.0, 1.0, math.pi / 2)
    cmd = compute_command(current, goal, cfg, align_final_heading=False)
    assert cmd.reached


def test_within_position_and_heading_tolerance_is_reached():
    cfg = _cfg(goal_reached_tolerance_m=0.2, goal_reached_tolerance_rad=0.2)
    current = Pose2D(1.05, 1.0, 0.05)
    goal = Pose2D(1.0, 1.0, 0.0)
    cmd = compute_command(current, goal, cfg)
    assert cmd.reached


def test_goal_watcher_hot_reloads_and_survives_malformed_json():
    import json
    import os
    import tempfile
    from navigator_service import GoalWatcher

    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "goal.json")
        watcher = GoalWatcher(path)
        assert watcher.poll() is None

        with open(path, "w", encoding="utf-8") as f:
            json.dump({"x": 2.5, "y": 1.0, "theta_deg": 90}, f)
        os.utime(path, (1000, 1000))
        g1 = watcher.poll()
        assert g1 is not None and abs(g1.x - 2.5) < 1e-6

        # Malformed overwrite must preserve the last valid goal safely.
        with open(path, "w", encoding="utf-8") as f:
            f.write("{corrupt")
        os.utime(path, (2000, 2000))
        g2 = watcher.poll()
        assert g2 is not None and abs(g2.x - 2.5) < 1e-6

        # Explicit clear resets active goal to None.
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"clear": True}, f)
        os.utime(path, (3000, 3000))
        assert watcher.poll() is None
