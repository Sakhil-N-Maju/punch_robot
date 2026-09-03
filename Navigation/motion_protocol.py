"""AXON <-> ShrikeFi motion protocol: newline-delimited JSON over serial
(115200 baud, see config.py's serial_baud). Deliberately as simple as
possible -- one line, one JSON object, no framing/checksum beyond what the
UART link and JSON parsing already give for free -- because the actual
safety property lives in the *timing* contract below, not in the message
format:

  Dead-man's switch: AXON is expected to send a `cmd_vel` message
  continuously (every 1/Config.heartbeat_hz seconds) for as long as it
  wants the robot moving at all -- even to hold a constant velocity. If
  ShrikeFi does not receive a valid message within Config.command_timeout_s
  of the last one, it must independently zero the motors and hold zero,
  REGARDLESS of what the last commanded velocity was. This makes "AXON
  crashed / froze / the USB cable fell out" fail safe (robot stops) instead
  of failing dangerous (robot keeps executing the last command forever).
  ShrikeFi enforcing this itself (not trusting AXON to send an explicit
  stop) is the whole point -- see firmware/shrikefi_firmware.ino, which is
  UNVERIFIED (no board to test against; see README).

Message types, AXON -> ShrikeFi:
    {"type": "cmd_vel", "seq": int, "linear_mps": float, "angular_rps": float}
    {"type": "estop"}          -- immediate hard stop, latched until cleared
    {"type": "clear_estop"}    -- explicit human/software action to resume

Message types, ShrikeFi -> AXON (telemetry, best-effort, not required for
safety -- the dead-man's switch above is enforced entirely on ShrikeFi's
side without needing to hear back from AXON):
    {"type": "status", "estopped": bool, "uptime_ms": int, "battery_v": float | null}
"""

import json

PROTOCOL_VERSION = 1

_CMD_VEL = "cmd_vel"
_ESTOP = "estop"
_CLEAR_ESTOP = "clear_estop"
_STATUS = "status"


def encode_cmd_vel(seq, linear_mps, angular_rps):
    return _encode({"type": _CMD_VEL, "seq": seq,
                     "linear_mps": float(linear_mps), "angular_rps": float(angular_rps)})


def encode_estop():
    return _encode({"type": _ESTOP})


def encode_clear_estop():
    return _encode({"type": _CLEAR_ESTOP})


def encode_status(estopped, uptime_ms, battery_v=None):
    return _encode({"type": _STATUS, "estopped": bool(estopped),
                     "uptime_ms": int(uptime_ms), "battery_v": battery_v})


def _encode(obj):
    return (json.dumps(obj, separators=(",", ":")) + "\n").encode("ascii")


class ProtocolError(ValueError):
    pass


def decode_line(line):
    """line: str or bytes, one line (with or without trailing newline).
    Raises ProtocolError on anything malformed -- callers (motion_link.py)
    are expected to log and drop, never crash the link over one bad line."""
    if isinstance(line, bytes):
        try:
            line = line.decode("ascii")
        except UnicodeDecodeError as e:
            raise ProtocolError(f"non-ascii line: {e}") from e
    line = line.strip()
    if not line:
        raise ProtocolError("empty line")
    try:
        obj = json.loads(line)
    except ValueError as e:
        raise ProtocolError(f"invalid json: {e}") from e
    if not isinstance(obj, dict) or "type" not in obj:
        raise ProtocolError("missing 'type'")

    t = obj["type"]
    if t == _CMD_VEL:
        for key in ("seq", "linear_mps", "angular_rps"):
            if key not in obj:
                raise ProtocolError(f"cmd_vel missing '{key}'")
        return obj
    if t in (_ESTOP, _CLEAR_ESTOP):
        return obj
    if t == _STATUS:
        for key in ("estopped", "uptime_ms"):
            if key not in obj:
                raise ProtocolError(f"status missing '{key}'")
        return obj
    raise ProtocolError(f"unknown type '{t}'")
