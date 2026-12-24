"""Minimal systemd `sd_notify` client -- no `python-systemd` dependency.

Byte-for-byte the same module as Emotion/sdnotify.py, Speech/sdnotify.py,
Kiosk/greetingd/sdnotify.py, and Animation/sdnotify.py, duplicated on
purpose (five times now): each is an independently deployable systemd
service on the same board, and none of them should depend on another
existing for four lines of socket code -- see Speech/sdnotify.py's
docstring for the original reasoning.

If `$NOTIFY_SOCKET` is not set -- not running under systemd, or running
one of Navigation/'s services `--mock` by hand -- every function here is a
silent no-op.
"""

import os
import socket

_SOCK_PATH = os.environ.get("NOTIFY_SOCKET")


def notify(message):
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
    return notify("READY=1")


def watchdog():
    return notify("WATCHDOG=1")


def stopping():
    return notify("STOPPING=1")


def status(text):
    return notify(f"STATUS={text}")
