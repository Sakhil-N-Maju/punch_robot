"""asyncio glue: subscribes to Emotion/'s ZMQ face topic, runs each payload
through face_client.GreetingDecider, and broadcasts the resulting events to
every connected kiosk browser over WebSocket.

One bridge instance, fan-out to N connections -- deliberately NOT
Speech/ws_server.py's "one connection at a time, a newer connection
supersedes the older one" model. There is no exclusive hardware resource
here (no mic to arbitrate), so a second kiosk browser tab or a dev tab
watching the feed alongside the real kiosk should just work rather than
kicking the real kiosk off.

zmq_message_source() uses zmq.asyncio (pyzmq's native asyncio socket)
rather than a background thread -- unlike Speech/ws_server.py, which needs
a ThreadPoolExecutor because sounddevice/vosk/piper are blocking C
libraries with no asyncio API, pyzmq ships one, so there is no blocking
call here to push off the event loop.
"""

import asyncio
import json
import logging

import protocol
from face_client import GreetingDecider

logger = logging.getLogger("punch-greetingd")


def _as_list(event):
    return [] if event is None else [event]


def _event_to_message(event):
    if event["kind"] == "presence":
        return protocol.presence_message(event["analyzing"], event["face_detected"], event["position"])
    return protocol.greet_message(event["status"], event["name"])


class GreetingBridge:
    def __init__(self, message_source):
        """message_source: an async iterator yielding either a v3 payload
        dict (a message arrived) or None (the staleness timeout elapsed
        with nothing) -- see zmq_message_source()/mock_message_source()
        below. Injected so this class doesn't know or care whether frames
        come from a real ZMQ socket or a scripted test/demo sequence --
        see tests/test_face_client.py for the decision logic itself, and
        this file's lack of any GreetingBridge unit tests: there is
        nothing left to test here that isn't either GreetingDecider (pure,
        tested there) or the `websockets` library itself.
        """
        self._source = message_source
        self._decider = GreetingDecider()
        self._clients = set()

    async def register(self, websocket):
        """websockets.serve's per-connection handler."""
        self._clients.add(websocket)
        try:
            await self._send(websocket, protocol.hello_message())
            async for _ in websocket:
                pass  # v1 is server -> client only -- see protocol.py's module docstring
        finally:
            self._clients.discard(websocket)

    async def run(self):
        """Drains message_source forever, broadcasting whatever
        GreetingDecider decides. Run as a background task alongside the
        WebSocket server -- see greetingd.py."""
        async for item in self._source:
            events = self._decider.decide(item) if item is not None else _as_list(self._decider.stale())
            for event in events:
                await self._broadcast(_event_to_message(event))

    async def _broadcast(self, message):
        if not self._clients:
            return
        encoded = protocol.encode(message)
        dead = []
        for ws in self._clients:
            try:
                await ws.send(encoded)
            except Exception:  # noqa: BLE001 - a dropped client is not this loop's problem
                dead.append(ws)
        for ws in dead:
            self._clients.discard(ws)

    async def _send(self, websocket, message):
        try:
            await websocket.send(protocol.encode(message))
        except Exception:  # noqa: BLE001 - connection may already be gone
            pass


async def zmq_message_source(config):
    """Real transport. Connects to Emotion/'s ZMQ PUB socket (payload v3,
    Emotion/README.md "Output interface") and yields each decoded payload,
    or None whenever config.staleness_s elapses with nothing -- Emotion/
    README.md consumer rule 1. zmq imported lazily so nothing else in this
    module (or its tests) requires pyzmq to be installed.
    """
    import zmq
    import zmq.asyncio

    ctx = zmq.asyncio.Context.instance()
    sock = ctx.socket(zmq.SUB)
    sock.connect(config.zmq_endpoint)
    sock.setsockopt_string(zmq.SUBSCRIBE, config.zmq_topic)
    try:
        while True:
            try:
                _topic, raw = await asyncio.wait_for(sock.recv_multipart(), timeout=config.staleness_s)
            except asyncio.TimeoutError:
                yield None
                continue
            try:
                yield json.loads(raw)
            except (json.JSONDecodeError, TypeError):
                logger.warning("dropped malformed frame from Emotion/ (%r)", raw[:120])
    finally:
        sock.close(0)


async def mock_message_source(config):
    """Scripted demo sequence -- no zmq, no running Emotion/ instance
    needed. Lets `python3 greetingd.py --mock` prove the WebSocket/
    broadcast wiring end to end (same purpose as Speech/speechd.py --mock),
    and gives something to point a kiosk dev build at without a board. NOT
    a substitute for testing against a real emotion_service.py -- see
    README "What could not be verified here".
    """
    demo = [
        {"face_detected": False, "position": None, "analyzing": True, "track_id": None,
         "identity": {"status": "disabled", "name": None, "score": 0.0}},
        {"face_detected": True, "position": "center", "analyzing": True, "track_id": 1,
         "identity": {"status": "pending", "name": None, "score": 0.0}},
        {"face_detected": True, "position": "center", "analyzing": True, "track_id": 1,
         "identity": {"status": "known", "name": "Dr. Sarika S", "score": 0.61}},
        {"face_detected": False, "position": None, "analyzing": True, "track_id": None,
         "identity": {"status": "disabled", "name": None, "score": 0.0}},
    ]
    for payload in demo:
        yield payload
        await asyncio.sleep(2.0)
    while True:
        yield None  # then sit stale, like an idle hall with no Emotion/ instance
        await asyncio.sleep(config.staleness_s)
