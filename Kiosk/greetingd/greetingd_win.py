#!/usr/bin/env python3
"""Windows-compatible entrypoint for punch-greetingd.

Identical to greetingd.py except it replaces loop.add_signal_handler()
(not supported on Windows/ProactorEventLoop) with a KeyboardInterrupt
catch on asyncio.run(), which works on all platforms.

Use this script on Windows for dev/demo. On Linux (the board), use
greetingd.py directly.
"""

import argparse
import asyncio
import logging

import sdnotify
import websockets
from config import Config
from server import GreetingBridge, mock_message_source, zmq_message_source


async def _watchdog_loop(interval_s):
    while True:
        await asyncio.sleep(max(1.0, interval_s / 2))
        sdnotify.watchdog()


async def _run(config, mock):
    source = mock_message_source(config) if mock else zmq_message_source(config)
    bridge = GreetingBridge(source)

    async with websockets.serve(bridge.register, config.ws_host, config.ws_port):
        logging.getLogger("punch-greetingd").info(
            "punch-greetingd listening on %s:%s (mock=%s), upstream %s",
            config.ws_host, config.ws_port, mock, config.zmq_endpoint)
        sdnotify.ready()
        sdnotify.status("listening")
        bridge_task = asyncio.ensure_future(bridge.run())
        watchdog_task = asyncio.ensure_future(_watchdog_loop(config.watchdog_interval_s))
        try:
            # Run until cancelled (KeyboardInterrupt → asyncio.run raises it)
            await asyncio.Event().wait()
        finally:
            bridge_task.cancel()
            watchdog_task.cancel()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mock", action="store_true",
        help="scripted demo payload sequence instead of a real Emotion/ ZMQ endpoint")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    config = Config()
    try:
        asyncio.run(_run(config, args.mock))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
