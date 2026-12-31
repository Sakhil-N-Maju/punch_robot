"""The asyncio WebSocket server: wires one SpeechSession per connection to
the wire protocol in protocol.py.

Listening and speaking run on a background thread (one at a time, via a
single-worker executor per connection) so the event loop stays free to
receive `stop_listening` while a capture is in progress — see the module
docstring in session.py for why the executor is single-worker, and
_run_listening()/_run_speaking() below for why they're dispatched as
asyncio tasks instead of awaited inline (awaiting inline would block the
`async for` receive loop and stop_listening could never arrive).
"""

import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor

import websockets

import protocol

logger = logging.getLogger("punch-speechd")


class ConnectionHandler:
    """One instance per WebSocket connection. Broken out of SpeechServer as
    its own class so tests can drive `_run_listening`/`_run_speaking`
    without spinning up a real socket."""

    def __init__(self, websocket, session):
        self._ws = websocket
        self._session = session
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="punch-speechd-io")
        # Audio made ahead of time, on threads of its own so it can happen during playback.
        self._soon = ThreadPoolExecutor(max_workers=1, thread_name_prefix="punch-speechd-soon")
        self._later = ThreadPoolExecutor(max_workers=1, thread_name_prefix="punch-speechd-later")
        self._active_task = None
        self._talking = False   # the active task is a "speak"
        self._stopping = False  # ...which has been told to stop
        self._finishing = False  # ...which is done but for its last message

    async def run(self):
        try:
            await self._send(protocol.hello_message())
            async for raw in self._ws:
                await self._on_message(raw)
        except websockets.exceptions.ConnectionClosed:
            # Normal for a kiosk page reload/navigation, and for the
            # connection SpeechServer.handler force-closes when a newer
            # connection supersedes it (see that class's docstring) --
            # nothing to log or propagate, just stop servicing this socket.
            pass
        finally:
            self._session.request_stop_listening()
            if self._talking and self._busy():
                self._session.request_stop_speaking()
            if self._active_task is not None:
                self._active_task.cancel()
            self._executor.shutdown(wait=False)
            for pool in (self._soon, self._later):
                pool.shutdown(wait=False, cancel_futures=True)

    async def _on_message(self, raw):
        try:
            msg = protocol.parse_client_message(raw)
        except protocol.ProtocolError as exc:
            await self._send(protocol.error_message(str(exc)))
            return

        t = msg["type"]
        if t == protocol.START_LISTENING:
            await self._start_listening()
        elif t == protocol.STOP_LISTENING:
            self._session.request_stop_listening()
        elif t == protocol.SPEAK:
            await self._start_speaking(msg["text"])
        elif t == protocol.PREPARE:
            background = bool(msg.get("background"))
            pool = self._later if background else self._soon
            pool.submit(self._session.prepare, msg["text"], background)
        elif t == protocol.STOP_SPEAKING:
            # Ignored when nothing is being said, so it cannot mute the next one.
            if self._talking and self._busy():
                self._stopping = True
                self._session.request_stop_speaking()

    async def _start_listening(self):
        # A visitor interrupting: let the cut-off speech finish closing first.
        if self._stopping and self._busy():
            await self._active_task
        if self._session.state != "idle" or self._busy():
            await self._send(protocol.error_message("already busy"))
            return
        self._talking = self._stopping = self._finishing = False
        await self._send(protocol.simple(protocol.LISTENING_STARTED))
        self._active_task = asyncio.ensure_future(self._run_listening())

    async def _start_speaking(self, text):
        # The kiosk answers "finished" with the next sentence at once.
        if self._finishing and self._busy():
            await self._active_task
        if self._session.state != "idle" or self._busy():
            await self._send(protocol.error_message("busy, cannot speak now"))
            return
        self._talking, self._stopping, self._finishing = True, False, False
        await self._send(protocol.simple(protocol.SPEAKING_STARTED))
        self._active_task = asyncio.ensure_future(self._run_speaking(text))

    def _busy(self):
        return self._active_task is not None and not self._active_task.done()

    async def _run_listening(self):
        loop = asyncio.get_running_loop()
        try:
            transcript = await loop.run_in_executor(self._executor, self._session.listen_once)
        except Exception as exc:  # noqa: BLE001 - hardware/model failures must not kill the connection
            logger.exception("listen_once failed")
            await self._send(protocol.error_message(f"listening failed: {exc}"))
            return
        self._finishing = True
        await self._send(protocol.simple(protocol.LISTENING_STOPPED))
        await self._send(protocol.transcript_message(transcript))

    async def _run_speaking(self, text):
        loop = asyncio.get_running_loop()
        try:
            await loop.run_in_executor(self._executor, self._session.speak_once, text)
        except Exception as exc:  # noqa: BLE001 - see _run_listening
            logger.exception("speak_once failed")
            await self._send(protocol.error_message(f"speaking failed: {exc}"))
            return
        self._finishing = True
        await self._send(protocol.simple(protocol.SPEAKING_FINISHED))

    async def _send(self, message):
        try:
            await self._ws.send(protocol.encode(message))
        except Exception:  # noqa: BLE001 - connection may already be gone
            pass


class SpeechServer:
    """Accepts connections, hands each one a fresh SpeechSession. Only one
    connection is serviced at a time (the kiosk browser is the only
    expected client): a new connection closes out whichever one preceded
    it — handles a kiosk page reload cleanly instead of two sockets
    fighting over the same microphone."""

    def __init__(self, config, session_factory):
        self._config = config
        self._session_factory = session_factory
        self._current_ws = None

    async def handler(self, websocket):
        previous = self._current_ws
        self._current_ws = websocket
        if previous is not None:
            try:
                await previous.close(code=1012, reason="superseded by a new connection")
            except Exception:  # noqa: BLE001
                pass

        session = self._session_factory()
        conn = ConnectionHandler(websocket, session)
        try:
            await conn.run()
        finally:
            if self._current_ws is websocket:
                self._current_ws = None
