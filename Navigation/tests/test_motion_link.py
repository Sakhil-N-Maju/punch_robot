import time

import motion_protocol as proto
from config import Config
from motion_link import FakeSerial, MotionLink


def _cfg(**overrides):
    c = Config()
    c.heartbeat_hz = 50.0  # fast, so tests don't need to sleep long
    for k, v in overrides.items():
        setattr(c, k, v)
    return c


def test_heartbeat_sends_cmd_vel_continuously_while_idle():
    serial_obj = FakeSerial()
    link = MotionLink(_cfg(), serial_obj)
    link.start()
    try:
        time.sleep(0.15)
    finally:
        link.stop()
    assert len(serial_obj.sent) >= 3, "heartbeat should have ticked several times in 150ms at 50Hz"
    msgs = [proto.decode_line(line) for line in serial_obj.sent]
    assert all(m["type"] == "cmd_vel" for m in msgs)
    assert all(m["linear_mps"] == 0.0 and m["angular_rps"] == 0.0 for m in msgs)


def test_set_velocity_is_picked_up_by_next_heartbeat_tick():
    serial_obj = FakeSerial()
    link = MotionLink(_cfg(), serial_obj)
    link.start()
    try:
        time.sleep(0.05)
        link.set_velocity(0.5, -0.2)
        time.sleep(0.1)
    finally:
        link.stop()
    msgs = [proto.decode_line(line) for line in serial_obj.sent]
    assert any(m["linear_mps"] == 0.5 and m["angular_rps"] == -0.2 for m in msgs)


def test_estop_zeroes_velocity_immediately_and_latches():
    serial_obj = FakeSerial()
    link = MotionLink(_cfg(), serial_obj)
    link.set_velocity(0.5, 0.5)
    link.estop()
    assert link.is_estopped()
    link.start()
    try:
        time.sleep(0.1)
    finally:
        link.stop()
    msgs = [proto.decode_line(line) for line in serial_obj.sent]
    # An explicit "estop" message was sent immediately by estop() itself...
    assert any(m["type"] == "estop" for m in msgs)
    # ...and every subsequent heartbeat cmd_vel stays zeroed even though
    # set_velocity(0.5, 0.5) was called first -- the dead-man's-switch
    # heartbeat must never resume a nonzero command on its own once
    # estopped.
    cmd_vels = [m for m in msgs if m["type"] == "cmd_vel"]
    assert cmd_vels, "expected at least one heartbeat tick"
    assert all(m["linear_mps"] == 0.0 and m["angular_rps"] == 0.0 for m in cmd_vels)


def test_clear_estop_allows_motion_again():
    serial_obj = FakeSerial()
    link = MotionLink(_cfg(), serial_obj)
    link.estop()
    link.clear_estop()
    assert not link.is_estopped()
    link.set_velocity(0.3, 0.0)
    link.start()
    try:
        time.sleep(0.1)
    finally:
        link.stop()
    msgs = [proto.decode_line(line) for line in serial_obj.sent]
    cmd_vels = [m for m in msgs if m["type"] == "cmd_vel"]
    assert any(m["linear_mps"] == 0.3 for m in cmd_vels)


def test_incoming_status_messages_are_parsed_and_stored():
    serial_obj = FakeSerial()
    link = MotionLink(_cfg(), serial_obj)
    serial_obj.push_incoming(proto.encode_status(estopped=False, uptime_ms=999, battery_v=8.1))
    link.start()
    try:
        time.sleep(0.08)
    finally:
        link.stop()
    assert link.last_status is not None
    assert link.last_status["uptime_ms"] == 999
    assert link.last_status["battery_v"] == 8.1


def test_stop_closes_the_serial_object():
    serial_obj = FakeSerial()
    link = MotionLink(_cfg(), serial_obj)
    link.start()
    link.stop()
    assert serial_obj.closed
