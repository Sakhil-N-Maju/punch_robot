"""Minimal systemd `sd_notify` client -- no `python-systemd` dependency.

Byte-for-byte the same module as Emotion/sdnotify.py and Speech/sdnotify.py,
duplicated rather than imported across folders on purpose: Emotion/,
Speech/, and this service are three independently deployable systemd
services on the same board (see Speech/notes.md "Design decisions" -- no
shared package between them, so none of the three's install/venv depends on
another existing). It's four lines of socket code; the docstring below is
unchanged from the original.

If $NOTIFY_SOCKET is not set -- not running under systemd at all, or
running `greetingd.py --mock` by hand from a terminal -- every function
here is a silent no-op. This must never be the reason the service fails to
start off-board.

Used by greetingd.py for the same two things Emotion/ and Speech/ use it
for, both about turning a hang into a restart instead of a wedged process
that looks alive:

  * `ready()` once, after the WebSocket server is actually listening
    (paired with `Type=notify` in punch-greetingd.service).
  * `watchdog()` on a fixed timer -- this service has no continuous
    per-frame loop to prove alive (same reasoning as Speech/speechd.py's
    _watchdog_loop), so it pets on a timer instead.
"""

import os
import socket

_SOCK_PATH = os.environ.get("NOTIFY_SOCKET")


def notify(message):
    """Send one raw sd_notify message, e.g. notify("READY=1").

    Returns True if a datagram was sent, False if there was nothing to send
    to (no NOTIFY_SOCKET) or the send failed. The return value exists for
    tests; callers in the service should not branch on it -- a failed
    notify is not this module's problem to solve, systemd's watchdog
    timeout already covers "something is wrong and nobody is saying so".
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
