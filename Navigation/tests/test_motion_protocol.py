import json

import motion_protocol as proto


def test_encode_cmd_vel_round_trips():
    line = proto.encode_cmd_vel(seq=42, linear_mps=0.3, angular_rps=-0.5)
    assert line.endswith(b"\n")
    msg = proto.decode_line(line)
    assert msg["type"] == "cmd_vel"
    assert msg["seq"] == 42
    assert msg["linear_mps"] == 0.3
    assert msg["angular_rps"] == -0.5


def test_encode_estop_and_clear_estop():
    assert proto.decode_line(proto.encode_estop())["type"] == "estop"
    assert proto.decode_line(proto.encode_clear_estop())["type"] == "clear_estop"


def test_encode_status_round_trips():
    line = proto.encode_status(estopped=True, uptime_ms=12345, battery_v=7.4)
    msg = proto.decode_line(line)
    assert msg == {"type": "status", "estopped": True, "uptime_ms": 12345, "battery_v": 7.4}


def test_decode_accepts_bytes_or_str_and_trailing_whitespace():
    obj = {"type": "estop"}
    as_str = json.dumps(obj) + "\r\n"
    assert proto.decode_line(as_str)["type"] == "estop"
    assert proto.decode_line(as_str.encode("ascii"))["type"] == "estop"


def test_decode_rejects_empty_line():
    raised = False
    try:
        proto.decode_line("   ")
    except proto.ProtocolError:
        raised = True
    assert raised


def test_decode_rejects_invalid_json():
    raised = False
    try:
        proto.decode_line("not json{")
    except proto.ProtocolError:
        raised = True
    assert raised


def test_decode_rejects_unknown_type():
    raised = False
    try:
        proto.decode_line(json.dumps({"type": "make_coffee"}))
    except proto.ProtocolError:
        raised = True
    assert raised


def test_decode_rejects_cmd_vel_missing_fields():
    raised = False
    try:
        proto.decode_line(json.dumps({"type": "cmd_vel", "seq": 1}))
    except proto.ProtocolError:
        raised = True
    assert raised


def test_decode_rejects_non_ascii():
    raised = False
    try:
        proto.decode_line("café".encode("utf-8"))
    except proto.ProtocolError:
        raised = True
    assert raised
