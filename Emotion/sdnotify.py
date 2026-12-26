"""Minimal systemd `sd_notify` client -- no `python-systemd` dependency.

Speaks the tiny protocol systemd's readiness/watchdog mechanism actually
uses: one UNIX datagram, to the path in `$NOTIFY_SOCKET`, containing a
newline-delimited `KEY=VALUE` payload. That is the whole wire format; the
`python-systemd` package wraps it in a C extension that is one more thing to
build on aarch64 for four lines of socket code.

If `$NOTIFY_SOCKET` is not set -- not running under systemd at all, or
running `emotion_service.py --mock` by hand from a terminal -- every
function here is a silent no-op. This must never be the reason the service
fails to start off-board; see README "Quick start".

Used by emotion_service.py for exactly two things, both about turning a
hang into a restart instead of a wedged process that looks alive:

  * `ready()` once, after the pipeline is built and the loop is about to
    start (paired with `Type=notify` in emotion.service, so systemd's
    startup ordering waits for the real thing, not just process spawn).
  * `watchdog()` once per loop iteration, no more often than
    `Config.watchdog_interval_s`. If `cam.frame()` or any stage hangs, this
    stops firing, `WatchdogSec` in emotion.service elapses, and systemd
    kills and restarts the unit -- the same "fail loudly, do not sit there
    silently" posture as everything in guards.py, just at the process level
    instead of the tensor level.
"""

import os
import socket

_SOCK_PATH = os.environ.get("NOTIFY_SOCKET")


def notify(message):
    """Send one raw sd_notify message, e.g. notify("READY=1").

    Returns True if a datagram was sent, False if there was nothing to send
    to (no NOTIFY_SOCKET) or the send failed. The return value exists for
    tests; callers in the service should not branch on it -- a failed
    notify is not this module's problem to solve, systemd's watchdog timeout
    already covers "something is wrong and nobody is saying so".
    """
    if not _SOCK_PATH or not hasattr(socket, "AF_UNIX"):
        return False
    addr = _SOCK_PATH
    if addr.startswith("@"):
        addr = "\0" + addr[1:]  # abstract-namespace socket
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sock:
            sock.sendto(message.encode("utf-8"), addr)
        return True
    except OSError:
        return False


def ready():
    """Tell systemd startup is complete (pairs with Type=notify)."""
    return notify("READY=1")


def watchdog():
    """Pet the watchdog. Call at least twice per WatchdogSec interval."""
    return notify("WATCHDOG=1")


def stopping():
    """Tell systemd a graceful shutdown is in progress."""
    return notify("STOPPING=1")


def status(text):
    """Set the one-line status systemctl status shows for this unit."""
    return notify(f"STATUS={text}")
