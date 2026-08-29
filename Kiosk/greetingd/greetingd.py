#!/usr/bin/env python3
"""punch-greetingd entrypoint.

Bridges Emotion/'s ZMQ face signal (payload v3) into the kiosk browser over
a localhost WebSocket -- the Kiosk/ consumer Emotion/README.md flags as not
yet built ("Nothing consumes this yet -- Animation/ and Kiosk/ have not been
built against it"). See README.md for the protocol and Kiosk/notes.md for
the design this implements.

    python3 greetingd.py            # connects to the real Emotion/ ZMQ endpoint
    python3 greetingd.py --mock     # scripted demo payload sequence instead
                                     # of a real Emotion/ instance -- for a
                                     # dev machine with no camera/board; the
                                     # WebSocket/broadcast code path
                                     # (server.py, face_client.py,
                                     # protocol.py) is identical either way
"""

import argparse
import asyncio
import logging
import signal

import sdnotify
import websockets
from config import Config
from server import GreetingBridge, mock_message_source, zmq_message_source

logger = logging.getLogger("punch-greetingd")


async def _watchdog_loop(interval_s):
    # Fixed-timer pet, not per-message -- this service is idle between
    # visitors, same reasoning as Speech/speechd.py's _watchdog_loop.
    while True:
        await asyncio.sleep(max(1.0, interval_s / 2))
        sdnotify.watchdog()


async def _run(config, mock):
    source = mock_message_source(config) if mock else zmq_message_source(config)
    bridge = GreetingBridge(source)

    loop = asyncio.get_running_loop()
    stop = loop.create_future()

    def _on_signal():
        sdnotify.stopping()
        if not stop.done():
            stop.set_result(None)

    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, _on_signal)

    async with websockets.serve(bridge.register, config.ws_host, config.ws_port):
        logger.info("punch-greetingd listening on %s:%s (mock=%s), upstream %s",
                    config.ws_host, config.ws_port, mock, config.zmq_endpoint)
        sdnotify.ready()
        sdnotify.status("listening")
        bridge_task = asyncio.ensure_future(bridge.run())
        watchdog_task = asyncio.ensure_future(_watchdog_loop(config.watchdog_interval_s))
        try:
            await stop
        finally:
            bridge_task.cancel()
            watchdog_task.cancel()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mock", action="store_true",
        help="scripted demo payload sequence instead of a real Emotion/ ZMQ endpoint")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    config = Config()
    asyncio.run(_run(config, args.mock))


if __name__ == "__main__":
    main()
