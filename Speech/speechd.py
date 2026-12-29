"""punch-speechd entrypoint.

Push-to-talk STT/TTS bridge between the robot's mic/speaker and the kiosk
browser (punch-kiosk), over a localhost WebSocket. See README.md for the
protocol and Speech/notes.md for the design this implements.

    python3 speechd.py            # real vosk/piper/sounddevice backends
    python3 speechd.py --mock     # MockRecognizer/MockTTS/MockMic -- for a
                                   # dev machine with no models, mic, or
                                   # speaker; same code path otherwise
"""

import argparse
import asyncio
import logging
import signal

import sdnotify
from config import Config
from session import SpeechSession
from speaking_pub import SpeakingPublisher
from ws_server import SpeechServer

logger = logging.getLogger("punch-speechd")


def build_recognizer(config):
    if config.stt_backend == "mock":
        from stt import MockRecognizer  # noqa: PLC0415
        return MockRecognizer()
    if config.stt_backend == "parakeet":
        try:
            from sherpa_backends import ParakeetRecognizer  # noqa: PLC0415
            return ParakeetRecognizer(config.parakeet_dir, config.sample_rate, config.num_threads)
        except Exception as exc:  # noqa: BLE001 - keep the robot listening
            logger.error("Parakeet unavailable (%s); using Vosk", exc)
    from stt import VoskRecognizer, load_grammar_words  # noqa: PLC0415
    grammar = load_grammar_words(config.stt_grammar_path) if config.stt_grammar_enabled else None
    return VoskRecognizer(config.stt_model_path, config.sample_rate, grammar_words=grammar)


def build_tts(config):
    if config.tts_backend == "mock":
        from tts import MockTTS  # noqa: PLC0415
        return MockTTS()
    backend = config.tts_backend
    if backend == "goonj":
        try:
            from goonj_tts import GoonjTTS  # noqa: PLC0415
            return GoonjTTS(config.goonj_dir, config.tts_cache_dir, config.num_threads)
        except Exception as exc:  # noqa: BLE001 - keep the robot speaking
            logger.error("Indian English voice unavailable (%s); using Kokoro", exc)
            backend = "kokoro"
    if backend == "kokoro":
        try:
            from sherpa_backends import KokoroTTS  # noqa: PLC0415
            return KokoroTTS(config.kokoro_dir, config.kokoro_speaker,
                             config.tts_cache_dir, config.num_threads)
        except Exception as exc:  # noqa: BLE001 - keep the robot speaking
            logger.error("Kokoro unavailable (%s); using Piper", exc)
    from tts import PiperLibTTS, PiperTTS  # noqa: PLC0415
    try:
        return PiperLibTTS(config.tts_model_path, config.tts_config_path or None)
    except Exception as exc:  # noqa: BLE001 - no library or no voice: try the CLI
        logger.warning("in-process Piper unavailable (%s); using %s", exc, config.tts_binary)
    return PiperTTS(config.tts_binary, config.tts_model_path, config.tts_config_path or None)


def build_mic_factory(config, mock):
    if mock:
        from audio_io import MockMic  # noqa: PLC0415
        # An empty-then-silence MockMic on its own would only ever produce
        # empty transcripts. That's fine for --mock's purpose (proving the
        # WebSocket/session/threading wiring works end-to-end without
        # hardware) -- it is NOT a substitute for on-device testing with a
        # real mic. See README "What could not be verified here".
        return lambda: MockMic(config, frames=[])
    from audio_io import MicStream  # noqa: PLC0415
    return lambda: MicStream(config)


def make_session_factory(config, mock, on_speaking=None, **face_hooks):
    recognizer = build_recognizer(config)
    tts = build_tts(config)
    mic_factory = build_mic_factory(config, mock)
    is_speech_fn = None
    player = None
    if mock:
        # Real webrtcvad needs no hardware but the package still needs to be
        # installed; --mock is meant to run with none of this service's
        # third-party deps present at all, so fall back to a trivial
        # non-silence check.
        is_speech_fn = lambda frame: frame != b"\x00" * len(frame)  # noqa: E731
        # Same reasoning for playback: the real player pulls in sounddevice
        # (PortAudio) unconditionally on import. Without this override,
        # --mock's own "speak" path would still try to open real audio
        # hardware and fail on a plain dev machine.
        from audio_io import mock_play_pcm16  # noqa: PLC0415
        player = mock_play_pcm16

    def factory():
        return SpeechSession(config, mic_factory, recognizer, tts, is_speech_fn=is_speech_fn, player=player,
                             on_speaking=on_speaking, **face_hooks)

    return factory


async def _watchdog_loop(interval_s):
    # Unlike Emotion's per-frame watchdog pet (which proves the camera read
    # is still alive), this service is idle between kiosk interactions --
    # there is no continuous frame loop to hang. Petting on a fixed timer
    # instead proves the asyncio event loop itself hasn't wedged (e.g. a
    # backend call that forgot to run in the executor and blocked the
    # loop). Real mic/model/TTS hangs during a session still show up as
    # slow/failed responses to the kiosk, just not as a systemd restart --
    # see README "What could not be verified here".
    while True:
        await asyncio.sleep(max(1.0, interval_s / 2))
        sdnotify.watchdog()


async def _run(config, mock):
    import websockets  # noqa: PLC0415 (lazy: --mock's whole point is not requiring every dep)

    speaking = SpeakingPublisher()
    speaking.start()
    server = SpeechServer(config, make_session_factory(
        config, mock, speaking.set,
        on_sentence=speaking.sentence, on_listening=speaking.set_listening))
    loop = asyncio.get_running_loop()
    stop = loop.create_future()

    def _on_signal():
        sdnotify.stopping()
        if not stop.done():
            stop.set_result(None)

    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            loop.add_signal_handler(sig, _on_signal)
        except NotImplementedError:  # Windows test laptops: Ctrl+C still stops it
            break

    async with websockets.serve(server.handler, config.ws_host, config.ws_port):
        logger.info("punch-speechd listening on %s:%s (mock=%s)", config.ws_host, config.ws_port, mock)
        sdnotify.ready()
        sdnotify.status("listening")
        watchdog_task = asyncio.ensure_future(_watchdog_loop(config.watchdog_interval_s))
        try:
            await stop
        finally:
            watchdog_task.cancel()
            speaking.stop()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mock", action="store_true",
        help="use mock STT/TTS/mic backends instead of vosk/piper/sounddevice")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    config = Config()
    if args.mock:
        config.stt_backend = "mock"
        config.tts_backend = "mock"

    asyncio.run(_run(config, args.mock))


if __name__ == "__main__":
    main()
