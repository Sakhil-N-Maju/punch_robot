"""The localhost WebSocket bridge between the kiosk browser and the pipeline.

Structured like Kiosk/greetingd/server.py and Speech/ws_server.py: bind to
127.0.0.1 only, greet every connection with a hello frame, and keep all the
interesting logic out of this file so it can be tested without a socket.

Two things here are specific to this service:

**Generation runs in a thread.** ``AnswerEngine.answer()`` is synchronous and,
once a real model is behind it, will block for seconds. Awaiting it directly
on the event loop would freeze every other connection -- including the kiosk's
own reconnect -- for the duration. ``asyncio.to_thread`` keeps the loop
responsive. The pipeline itself needs no locking: it holds no mutable state
between calls (the index is read-only, the HTTP client is stateless).

**One question at a time per connection.** A semaphore of 1 serialises
generation across all connections. There is one visitor at this kiosk and one
small model on a shared board; letting two generations overlap would double
the latency of both and contend with Emotion/'s continuous face detection,
which is the workload AXON must not lose (ARCHITECTURE.md section 8 item 11).
A queued question waits; it does not get dropped.
"""

import asyncio
import logging
import threading

import protocol

log = logging.getLogger("ragd.server")


class RagServer:
    def __init__(self, engine, config, ready=True):
        self.engine = engine
        self.config = config
        self.ready = ready
        self._gen_lock = asyncio.Semaphore(1)

    async def handle(self, websocket):
        peer = getattr(websocket, "remote_address", None)
        log.info("kiosk connected: %s", peer)
        await websocket.send(protocol.encode(
            protocol.hello_message(self.ready, self.config.llm_enabled)))
        try:
            async for raw in websocket:
                await self._handle_frame(websocket, raw)
        except Exception as exc:  # noqa: BLE001 - a dropped browser is normal
            log.debug("connection ended: %s", exc)
        finally:
            log.info("kiosk disconnected: %s", peer)

    async def _handle_frame(self, websocket, raw):
        try:
            request_id, query = protocol.decode_ask(raw)
        except ValueError as exc:
            log.debug("bad frame: %s", exc)
            await websocket.send(protocol.encode(
                protocol.error_message(None, str(exc))))
            return

        if not self.ready:
            # No index: answer with the fallback rather than an error, so a
            # half-installed board degrades into "Punch doesn't know that"
            # instead of a broken-looking kiosk.
            await websocket.send(protocol.encode(protocol.answer_message(
                request_id, self.engine.fallback_text, False, [])))
            return

        # Question text at DEBUG only -- a public kiosk should not keep a
        # transcript of what visitors typed (config.py, log_level).
        log.debug("ask id=%s query=%r", request_id, query)
        stream, history = protocol.decode_options(raw)
        async with self._gen_lock:
            answer = await self._generate(websocket, request_id, query,
                                          stream, history)
        log.info("answered id=%s route=%s reason=%s grounded=%s score=%.3f %dms",
                 request_id, answer.route, answer.reason, answer.grounded,
                 answer.best_score, answer.latency_ms)
        await websocket.send(protocol.encode(protocol.answer_message(
            request_id, answer.reply, answer.grounded, answer.sources)))


    async def _generate(self, websocket, request_id, query, stream, history):
        """Run the engine in a thread, forwarding sentences as they arrive.
        If the browser goes away mid-answer, generation is stopped."""
        loop = asyncio.get_running_loop()
        queue = asyncio.Queue()
        gone = threading.Event()

        def push(text):
            loop.call_soon_threadsafe(queue.put_nowait, text)

        job = asyncio.ensure_future(asyncio.to_thread(
            self.engine.answer, query, history, push if stream else None,
            gone.is_set))
        job.add_done_callback(lambda _: queue.put_nowait(None))
        while (text := await queue.get()) is not None:
            try:
                await websocket.send(protocol.encode(
                    protocol.chunk_message(request_id, text)))
            except Exception:  # noqa: BLE001 - visitor's page is gone
                gone.set()
        return await job


async def serve(server, host, port, on_ready=None):
    """Run until cancelled. `on_ready` fires once the socket is listening --
    that is the moment sd_notify READY=1 is honest (see ragd.py)."""
    import websockets  # imported here so tests/import of this module is free

    async with websockets.serve(server.handle, host, port):
        log.info("punch-ragd listening on ws://%s:%d", host, port)
        if on_ready:
            on_ready()
        await asyncio.Future()  # run forever
