"""End-to-end tests: a real websockets server (ws_server.SpeechServer) bound
to 127.0.0.1:0 (OS-assigned free port), a real websockets client, Mock
STT/TTS/mic backends. Proves the asyncio wiring in ws_server.py/session.py
actually works together, not just that each piece works in isolation.

Requires the `websockets` package -- see tests/run_all.py's module
docstring for why that's allowed to fail loudly rather than skip quietly.
"""

import asyncio
import json
import threading

import websockets

import protocol
from audio_io import MockMic
from config import Config
from session import SpeechSession
from stt import MockRecognizer
from tts import MockTTS
from ws_server import SpeechServer


def _non_silence_is_speech(frame):
    return frame != b"\x00" * len(frame)


class _Harness:
    """Spins up a real SpeechServer on a free localhost port with
    controllable Mock backends, for the duration of an `async with`."""

    def __init__(self, mic_frames=(), canned_transcript="what are the library hours"):
        self.config = Config(
            frame_ms=30, vad_silence_hangover_ms=60, vad_speech_timeout_ms=300, max_utterance_s=5.0)
        self.recognizer = MockRecognizer(canned_transcript=canned_transcript)
        self.tts = MockTTS()
        self._mic_frames = list(mic_frames)
        self._server_impl = SpeechServer(self.config, self._session_factory)
        self._ws_server = None
        self.uri = None

    def _session_factory(self):
        return SpeechSession(
            self.config, lambda: MockMic(self.config, frames=self._mic_frames),
            self.recognizer, self.tts, is_speech_fn=_non_silence_is_speech,
            player=lambda *a: None,
        )

    async def __aenter__(self):
        self._ws_server = await websockets.serve(self._server_impl.handler, "127.0.0.1", 0)
        port = self._ws_server.sockets[0].getsockname()[1]
        self.uri = f"ws://127.0.0.1:{port}"
        return self

    async def __aexit__(self, *exc):
        self._ws_server.close()
        await self._ws_server.wait_closed()


async def _recv_json(ws):
    return json.loads(await asyncio.wait_for(ws.recv(), timeout=5))


def test_hello_on_connect():
    async def scenario():
        async with _Harness() as h:
            async with websockets.connect(h.uri) as ws:
                hello = await _recv_json(ws)
                assert hello == {"type": "hello", "service": "punch-speechd", "version": "1"}

    asyncio.run(scenario())


def test_listen_flow_with_speech():
    frame_bytes = Config().frame_bytes()
    speech = b"\x01\x02" * (frame_bytes // 2)
    silence = b"\x00" * frame_bytes

    async def scenario():
        async with _Harness(mic_frames=[speech, silence, silence], canned_transcript="hello punch") as h:
            async with websockets.connect(h.uri) as ws:
                await _recv_json(ws)  # hello
                await ws.send(protocol.encode(protocol.simple(protocol.START_LISTENING)))
                assert await _recv_json(ws) == {"type": "listening_started"}
                assert await _recv_json(ws) == {"type": "listening_stopped"}
                assert await _recv_json(ws) == {"type": "transcript", "text": "hello punch"}

    asyncio.run(scenario())


def test_listen_flow_no_speech_gives_empty_transcript():
    async def scenario():
        async with _Harness(mic_frames=[]) as h:  # MockMic pads with silence -> times out
            h.config.vad_speech_timeout_ms = 90
            async with websockets.connect(h.uri) as ws:
                await _recv_json(ws)
                await ws.send(protocol.encode(protocol.simple(protocol.START_LISTENING)))
                assert await _recv_json(ws) == {"type": "listening_started"}
                assert await _recv_json(ws) == {"type": "listening_stopped"}
                assert await _recv_json(ws) == {"type": "transcript", "text": ""}

    asyncio.run(scenario())


def test_speak_flow():
    async def scenario():
        async with _Harness() as h:
            async with websockets.connect(h.uri) as ws:
                await _recv_json(ws)
                await ws.send(protocol.encode({"type": "speak", "text": "the library is open"}))
                assert await _recv_json(ws) == {"type": "speaking_started"}
                assert await _recv_json(ws) == {"type": "speaking_finished"}
            assert h.tts.spoken == ["the library is open"]

    asyncio.run(scenario())


def test_stop_speaking_then_listen():
    frame_bytes = Config().frame_bytes()
    speech = b"\x01\x02" * (frame_bytes // 2)
    silence = b"\x00" * frame_bytes

    async def scenario():
        stop = threading.Event()

        class SlowSession(SpeechSession):
            def request_stop_speaking(self):
                super().request_stop_speaking()
                stop.set()

        async with _Harness(mic_frames=[speech, silence, silence], canned_transcript="next question") as h:
            def factory():
                return SlowSession(
                    h.config, lambda: MockMic(h.config, frames=h._mic_frames), h.recognizer, h.tts,
                    is_speech_fn=_non_silence_is_speech, player=lambda *a: stop.wait(10))
            h._server_impl._session_factory = factory
            async with websockets.connect(h.uri) as ws:
                await _recv_json(ws)  # hello
                await ws.send(json.dumps({"type": "speak", "text": "a long answer"}))
                assert (await _recv_json(ws))["type"] == "speaking_started"
                await ws.send(json.dumps({"type": "stop_speaking"}))
                await ws.send(json.dumps({"type": "start_listening"}))
                seen = [await _recv_json(ws) for _ in range(4)]
                assert [m["type"] for m in seen] == [
                    "speaking_finished", "listening_started", "listening_stopped", "transcript"]
                assert seen[-1]["text"] == "next question"

    asyncio.run(scenario())


def test_second_start_listening_rejected_while_busy():
    # A MockMic (or any mock without real-time pacing) races through frames
    # in microseconds, so "make the hangover long" can't reliably keep a
    # capture "in progress" long enough to land a second message during it.
    # A mic that blocks on an Event until the test explicitly releases it
    # gives a deterministic window instead.
    import threading

    class _BlockingMic:
        def __init__(self, frame_bytes, release_event):
            self._frame_bytes = frame_bytes
            self._release = release_event
            self._served_first = False

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def __iter__(self):
            return self

        def __next__(self):
            if not self._served_first:
                self._served_first = True
                return b"\x01\x02" * (self._frame_bytes // 2)  # one speech frame
            self._release.wait(timeout=5)
            return b"\x00" * self._frame_bytes  # then silence, so it wraps up once released

    async def scenario():
        config = Config(frame_ms=30, vad_silence_hangover_ms=60, vad_speech_timeout_ms=5000, max_utterance_s=5.0)
        release_event = threading.Event()
        recognizer = MockRecognizer(canned_transcript="hello")

        def session_factory():
            mic = _BlockingMic(config.frame_bytes(), release_event)
            return SpeechSession(config, lambda: mic, recognizer, MockTTS(),
                                  is_speech_fn=_non_silence_is_speech, player=lambda *a: None)

        server_impl = SpeechServer(config, session_factory)
        ws_server = await websockets.serve(server_impl.handler, "127.0.0.1", 0)
        try:
            port = ws_server.sockets[0].getsockname()[1]
            async with websockets.connect(f"ws://127.0.0.1:{port}") as ws:
                await _recv_json(ws)  # hello
                await ws.send(protocol.encode(protocol.simple(protocol.START_LISTENING)))
                assert await _recv_json(ws) == {"type": "listening_started"}
                # The background thread is now blocked inside _BlockingMic
                # waiting on release_event -- guaranteed still "listening".
                await ws.send(protocol.encode(protocol.simple(protocol.START_LISTENING)))
                assert await _recv_json(ws) == {"type": "error", "message": "already busy"}
                release_event.set()
                assert await _recv_json(ws) == {"type": "listening_stopped"}
                assert await _recv_json(ws) == {"type": "transcript", "text": "hello"}
        finally:
            ws_server.close()
            await ws_server.wait_closed()

    asyncio.run(scenario())


def test_malformed_message_gets_error_not_disconnect():
    async def scenario():
        async with _Harness() as h:
            async with websockets.connect(h.uri) as ws:
                await _recv_json(ws)
                await ws.send("not valid json")
                err = await _recv_json(ws)
                assert err["type"] == "error"
                # connection should still be alive afterward
                await ws.send(protocol.encode({"type": "speak", "text": "still here"}))
                assert await _recv_json(ws) == {"type": "speaking_started"}

    asyncio.run(scenario())


def test_new_connection_supersedes_previous():
    async def scenario():
        async with _Harness() as h:
            async with websockets.connect(h.uri) as ws1:
                await _recv_json(ws1)  # hello
                async with websockets.connect(h.uri) as ws2:
                    await _recv_json(ws2)  # hello
                    # ws1 should be closed by the server now that ws2 connected
                    closed = False
                    try:
                        await asyncio.wait_for(ws1.recv(), timeout=2)
                    except websockets.exceptions.ConnectionClosed:
                        closed = True
                    assert closed

    asyncio.run(scenario())
