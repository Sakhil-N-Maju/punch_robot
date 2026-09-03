"""Serial link to ShrikeFi implementing the AXON side of the dead-man's
switch described in motion_protocol.py: a background thread sends the
current commanded velocity as a `cmd_vel` heartbeat at
Config.heartbeat_hz, continuously, for as long as the link is open --
holding a velocity is "keep sending it", not "send it once". estop()/
clear_estop() are sent immediately, out of band from the heartbeat tick.

UNVERIFIED without real ShrikeFi hardware (see README "What could not be
verified here"): actual round-trip latency over the real UART link, and
whether firmware/shrikefi_firmware.ino's watchdog timeout value plays
nicely with this class's heartbeat_hz/command_timeout_s under real
scheduling jitter -- tested here only against FakeSerial, which has none of
a real link's timing behavior.
"""

import threading
import time

import motion_protocol as proto


class FakeSerial:
    """Minimal serial.Serial look-alike for tests: write() appends to
    `sent` (decoded, one entry per line) instead of touching a real port;
    readline() pops from an injectable `incoming` queue (encoded, matching
    what a real ShrikeFi would send) or returns b'' immediately (never
    blocks) if empty."""

    def __init__(self, incoming=None):
        self.sent = []
        self._incoming = list(incoming) if incoming else []
        self.closed = False

    def write(self, data):
        self.sent.append(data)
        return len(data)

    def readline(self):
        if self._incoming:
            return self._incoming.pop(0)
        return b""

    def close(self):
        self.closed = True

    def push_incoming(self, line_bytes):
        self._incoming.append(line_bytes)


class MotionLink:
    def __init__(self, config, serial_obj):
        """serial_obj: anything with write(bytes)/readline()->bytes/close()
        -- a real serial.Serial(port, baud) in production, FakeSerial in
        tests. Constructing the real serial.Serial is left to the caller
        (navigator_service.py) so this class never imports pyserial itself
        and stays testable without it installed."""
        self._config = config
        self._serial = serial_obj
        self._lock = threading.Lock()
        self._linear = 0.0
        self._angular = 0.0
        self._seq = 0
        self._estopped = False
        self._stop = threading.Event()
        self._thread = None
        self.last_status = None
        self.last_status_at = None

    def set_velocity(self, linear_mps, angular_rps):
        """Sets the velocity the next (and every subsequent) heartbeat tick
        will send. Does NOT send immediately -- the heartbeat thread picks
        it up on its next tick, at most 1/heartbeat_hz later. Clamped to
        the configured max in navigator.py, not here -- this class doesn't
        second-guess the caller's numbers."""
        with self._lock:
            self._linear = float(linear_mps)
            self._angular = float(angular_rps)

    def estop(self):
        with self._lock:
            self._estopped = True
            self._linear = 0.0
            self._angular = 0.0
        self._write(proto.encode_estop())

    def clear_estop(self):
        with self._lock:
            self._estopped = False
        self._write(proto.encode_clear_estop())

    def is_estopped(self):
        with self._lock:
            return self._estopped

    def _write(self, data):
        self._serial.write(data)

    def _tick(self):
        with self._lock:
            linear, angular, estopped, seq = self._linear, self._angular, self._estopped, self._seq
            self._seq += 1
        if estopped:
            linear = angular = 0.0
        self._write(proto.encode_cmd_vel(seq, linear, angular))

    def _read_available(self):
        """Drains whatever complete lines are currently available (never
        blocks on FakeSerial; a real serial.Serial should be opened with a
        short read timeout so this doesn't stall the heartbeat)."""
        while True:
            line = self._serial.readline()
            if not line:
                return
            try:
                msg = proto.decode_line(line)
            except proto.ProtocolError:
                continue
            if msg.get("type") == "status":
                self.last_status = msg
                self.last_status_at = time.monotonic()

    def _run(self):
        period = 1.0 / self._config.heartbeat_hz
        next_tick = time.monotonic()
        while not self._stop.is_set():
            self._tick()
            self._read_available()
            next_tick += period
            sleep_for = next_tick - time.monotonic()
            if sleep_for > 0:
                time.sleep(min(sleep_for, period))
            else:
                next_tick = time.monotonic()

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        self._serial.close()
