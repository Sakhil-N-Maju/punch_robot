"""One kiosk connection's mic/speaker state machine.

Deliberately NOT asyncio-aware — ws_server.py runs `listen_once()` and
`speak_once()` on a background thread (one at a time, via a single-worker
executor) so mic capture, VAD, Vosk inference, and Piper synthesis/playback
never block the asyncio event loop that's also trying to service WebSocket
frames. Testable synchronously with no event loop at all: see
tests/test_session.py.

Half-duplex is enforced two ways: `state` refuses a second listen/speak
while one is already running (ws_server checks this before even submitting
work), and because the executor is single-worker, the mic is never actually
being read while TTS audio is playing, or vice versa — matching the "mic
muted while TTS plays" design in notes.md without needing a separate mute
flag threaded through audio_io.
"""

import logging
import queue
import re
import threading
import time

from textnorm import fix_transcript, for_speech, mood_of
from vad import SegmenterResult, UtteranceSegmenter, webrtcvad_is_speech_fn

# One mic and one speaker, but a new session per connection: this keeps a
# superseded connection's playback from being recorded by the next one.
_AUDIO = threading.Lock()
logger = logging.getLogger("punch-speechd")

_FIRST_PIECE = 60  # characters; a longer first sentence is cut at a comma


def split_for_speech(text):
    """Sentences, with a long first one cut short so the first sound comes sooner."""
    parts = re.split(r"(?<=[.!?])\s+", text)
    first = parts[0]
    if len(first) > _FIRST_PIECE:
        for comma in re.finditer(r"(?<=[,;:])\s+", first):
            if comma.start() >= 20:
                parts[0:1] = [first[:comma.start()], first[comma.end():]]
                break
    return parts


class SpeechSession:
    def __init__(self, config, mic_factory, recognizer, tts, is_speech_fn=None, player=None, on_speaking=None,
                 on_sentence=None, on_listening=None):
        self._config = config
        self._mic_factory = mic_factory
        self._recognizer = recognizer
        self._tts = tts
        self._is_speech_fn = is_speech_fn or webrtcvad_is_speech_fn(
            config.vad_aggressiveness, config.sample_rate)
        self._stop_speech = threading.Event()
        if player is None:
            from audio_io import play_pcm16  # noqa: PLC0415 (lazy: sounddevice)

            def player(pcm, sample_rate, device):
                play_pcm16(pcm, sample_rate, device, stop=self._stop_speech)
        self._player = player
        self._on_speaking = on_speaking or (lambda _speaking: None)
        self._on_sentence = on_sentence or (lambda *_: None)
        self._on_listening = on_listening or (lambda _listening: None)
        self.state = "idle"  # idle | listening | speaking
        self._cancel_requested = False

    def request_stop_listening(self):
        """Called from the asyncio side (thread-safe: just a flag write) to
        end an in-progress listen_once() early, e.g. on stop_listening or
        on disconnect."""
        self._cancel_requested = True

    def request_stop_speaking(self):
        """Thread-safe: cut off the speak_once() that is running or about to."""
        self._stop_speech.set()

    def listen_once(self):
        """Blocking: capture -> VAD segment -> transcribe. Returns the
        transcript ("" if nothing was understood, timed out, or was
        cancelled before any speech was heard). Always leaves state back at
        'idle', even on an exception raised out of the mic/recognizer."""
        if self.state != "idle":
            raise RuntimeError(f"listen_once() called while state={self.state!r}")
        self.state = "listening"
        self._cancel_requested = False
        segmenter = UtteranceSegmenter(
            is_speech_fn=self._is_speech_fn,
            frame_ms=self._config.frame_ms,
            silence_hangover_ms=self._config.vad_silence_hangover_ms,
            speech_timeout_ms=self._config.vad_speech_timeout_ms,
            max_utterance_s=self._config.max_utterance_s,
        )
        _AUDIO.acquire()
        try:
            self._on_listening(True)
            result = SegmenterResult.ONGOING
            with self._mic_factory() as mic:
                for frame in mic:
                    if self._cancel_requested:
                        break
                    result = segmenter.push(frame)
                    if result != SegmenterResult.ONGOING:
                        break

            if result in (SegmenterResult.COMPLETE, SegmenterResult.MAX_LENGTH):
                pcm = segmenter.utterance_bytes()
                return fix_transcript(self._recognizer.transcribe(pcm)) if pcm else ""
            if self._cancel_requested:
                # Cancelled mid-utterance: best-effort transcribe whatever
                # was captured so far rather than throwing it away.
                pcm = segmenter.utterance_bytes()
                return fix_transcript(self._recognizer.transcribe(pcm)) if pcm else ""
            return ""  # TIMED_OUT: no speech at all
        finally:
            self._on_listening(False)
            _AUDIO.release()
            self.state = "idle"

    def _parts(self, text):
        respell = not getattr(self._tts, "says_names", False)
        spoken = for_speech(text, respell) or text
        if getattr(self._tts, "can_prepare", False):
            return split_for_speech(spoken)
        if getattr(self._tts, "by_sentence", False):
            return re.split(r"(?<=[.!?])\s+", spoken)
        return [spoken]

    def prepare(self, text, background=False):
        """Make the audio for `text` ahead of time, without playing it."""
        if not getattr(self._tts, "can_prepare", False):
            return
        try:
            for part in self._parts(text):
                self._tts.synth(part, background=background)
        except Exception:  # noqa: BLE001 - speak_once() will report it
            logger.exception("could not prepare speech")

    def _audio(self, parts, done):
        """The audio of each part. A voice that can_prepare makes the next
        part while this one is playing, so there is no wait between them."""
        if not getattr(self._tts, "can_prepare", False):
            for part in parts:
                if self._stop_speech.is_set():
                    return
                yield self._tts.synth(part)
            return
        ready = queue.Queue()

        def make():
            try:
                for part in parts:
                    if done.is_set() or self._stop_speech.is_set():
                        break
                    ready.put(self._tts.synth(part))
            except Exception as exc:  # noqa: BLE001 - raised where it is played
                ready.put(exc)
            ready.put(None)

        threading.Thread(target=make, name="punch-speechd-tts", daemon=True).start()
        while (item := ready.get()) is not None:
            if isinstance(item, Exception):
                raise item
            yield item

    def speak_once(self, text):
        """Blocking: synthesize `text` and play it. Always leaves state back
        at 'idle'."""
        if self.state != "idle":
            raise RuntimeError(f"speak_once() called while state={self.state!r}")
        self.state = "speaking"
        done = threading.Event()
        asked = time.monotonic()
        try:
            for number, (sample_rate, pcm) in enumerate(self._audio(self._parts(text), done)):
                if self._stop_speech.is_set():
                    break
                if number == 0:
                    logger.info("first sound after %.1f s", time.monotonic() - asked)
                with _AUDIO:
                    self._on_sentence(pcm, sample_rate, mood_of(text))
                    self._on_speaking(True)  # after synthesis: only while audio plays
                    self._player(pcm, sample_rate, self._config.output_device or None)
        finally:
            done.set()
            self._stop_speech.clear()
            self._on_speaking(False)
            self.state = "idle"
