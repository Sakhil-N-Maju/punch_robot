"""Automated tests for GreetingBridge WebSocket fan-out and dead-client pruning."""

import asyncio
import json

import protocol
from server import GreetingBridge


class _FakeWebSocket:
    def __init__(self, fail_after_hello=False):
        self.sent = []
        self.fail_after_hello = fail_after_hello

    async def send(self, payload):
        if self.fail_after_hello and len(self.sent) >= 1:
            raise ConnectionError("client disconnected")
        self.sent.append(json.loads(payload))

    def __aiter__(self):
        return self

    async def __anext__(self):
        await asyncio.sleep(0)
        raise StopAsyncIteration


async def _run_fanout_scenario():
    messages = [
        {
            "face_detected": True,
            "position": "center",
            "gaze": {"x": 0.0, "y": 0.0},
            "track_id": 1,
            "identity": {"status": "known", "name": "Dr. Sarika S"},
        },
        None,  # simulates staleness timeout
    ]

    async def _source():
        for m in messages:
            yield m

    bridge = GreetingBridge(_source())
    healthy_ws = _FakeWebSocket()
    dropping_ws = _FakeWebSocket(fail_after_hello=True)

    await bridge.register(healthy_ws)
    await bridge.register(dropping_ws)
    # Re-add clients manually because _FakeWebSocket exits __aiter__ immediately
    bridge._clients.add(healthy_ws)
    bridge._clients.add(dropping_ws)

    await bridge.run()
    return bridge, healthy_ws, dropping_ws


def test_greeting_bridge_broadcasts_hello_presence_greet_and_prunes_dead_client():
    bridge, healthy_ws, dropping_ws = asyncio.run(_run_fanout_scenario())

    assert healthy_ws.sent[0]["type"] == "hello"
    assert healthy_ws.sent[0]["service"] == protocol.SERVICE_NAME
    types = [m["type"] for m in healthy_ws.sent]
    assert "presence" in types
    assert "greet" in types
    # Dead client was pruned during broadcast after failing send
    assert dropping_ws not in bridge._clients
    assert healthy_ws in bridge._clients
    # Stale None item reset presence to face_detected=False
    assert healthy_ws.sent[-1]["type"] == "presence"
    assert healthy_ws.sent[-1]["face_detected"] is False
