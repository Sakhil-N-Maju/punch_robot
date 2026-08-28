"""Unit tests for the minimal sd_notify client (no hardware, no systemd
needed -- these bind a real UNIX datagram socket and read from it directly).

sdnotify reads NOTIFY_SOCKET at import time, so every test here runs the
module fresh in a subprocess with the environment variable set (or
deliberately unset) before import, rather than importing the module once and
monkeypatching a module-level constant afterward.
"""

import os
import socket
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")


def _run(code, env_extra):
    env = os.environ.copy()
    env.update(env_extra)
    env["PYTHONPATH"] = ROOT + os.pathsep + env.get("PYTHONPATH", "")
    return subprocess.run([sys.executable, "-c", code], env=env,
                          capture_output=True, text=True, timeout=10)


def test_notify_is_a_silent_no_op_without_notify_socket():
    env = os.environ.copy()
    env.pop("NOTIFY_SOCKET", None)
    result = _run(
        "import sdnotify; "
        "assert sdnotify.ready() is False; "
        "assert sdnotify.watchdog() is False; "
        "assert sdnotify.stopping() is False; "
        "print('ok')",
        env)
    assert result.returncode == 0, result.stderr
    assert "ok" in result.stdout


def test_notify_sends_a_real_datagram_when_notify_socket_is_set():
    sock_path = "/tmp/_test_sdnotify.sock"
    if os.path.exists(sock_path):
        os.remove(sock_path)
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    srv.bind(sock_path)
    srv.settimeout(5.0)
    try:
        result = _run(
            "import sdnotify; "
            "assert sdnotify.ready() is True; "
            "assert sdnotify.status('running') is True; "
            "assert sdnotify.watchdog() is True; "
            "assert sdnotify.stopping() is True",
            {"NOTIFY_SOCKET": sock_path})
        assert result.returncode == 0, result.stderr

        messages = []
        for _ in range(4):
            data, _ = srv.recvfrom(4096)
            messages.append(data.decode())
        assert messages == ["READY=1", "STATUS=running", "WATCHDOG=1", "STOPPING=1"]
    finally:
        srv.close()
        os.remove(sock_path)


def test_notify_failure_to_send_is_swallowed_not_raised():
    """A stale/unreachable NOTIFY_SOCKET path must never crash the caller --
    sd_notify is a best-effort side channel, not part of the service's
    correctness contract."""
    result = _run(
        "import sdnotify; "
        "assert sdnotify.ready() is False; "
        "print('ok')",
        {"NOTIFY_SOCKET": "/tmp/_definitely_not_a_real_notify_socket_path"})
    assert result.returncode == 0, result.stderr
    assert "ok" in result.stdout


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"ok  {name}")
    print("all sdnotify tests passed")
