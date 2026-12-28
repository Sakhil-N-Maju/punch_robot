"""Microphone capture and speaker playback.

Real backend uses `sounddevice` (PortAudio bindings) for both directions —
one audio library instead of two, and it works identically on a dev laptop
and on AXON. Mirrors Emotion/capture.py's USBCamera/MockCamera split: a real
class that touches hardware, a mock that doesn't, same call shape.
"""

import queue
import wave
from io import BytesIO


class MicStream:
    """Blocking iterator of fixed-size 16-bit mono PCM frames from the
    default (or configured) input device. Frame size comes from
    Config.frame_bytes() so it lines up with what webrtcvad requires
    (10/20/30ms of audio).

    Usage:
        mic = MicStream(config)
        with mic:
            for frame in mic:
                ...
                if done:
                    break   # __exit__ stops/closes the stream
    """

    def __init__(self, config):
        self._config = config
        self._frame_bytes = config.frame_bytes()
        self._queue = queue.Queue()
        self._stream = None

    def __enter__(self):
        import sounddevice as sd  # noqa: PLC0415 (lazy: no PortAudio on dev boxes without a mic)

        device = self._config.input_device or None
        samples_per_frame = self._frame_bytes // 2

        def callback(indata, frames, time_info, status):
            # indata is int16 mono; .tobytes() copies out of PortAudio's
            # reused buffer before it's overwritten on the next callback.
            self._queue.put(bytes(indata))

        self._stream = sd.RawInputStream(
            samplerate=self._config.sample_rate,
            blocksize=samples_per_frame,
            device=device,
            channels=self._config.channels,
            dtype="int16",
            callback=callback,
        )
        self._stream.start()
        return self

    def __exit__(self, exc_type, exc, tb):
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None
        # Drain so a stale frame can't leak into the next capture session.
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break
        return False

    def __iter__(self):
        return self

    def __next__(self):
        # No timeout: the caller (session.py) is expected to run this loop
        # under an asyncio-executor thread with its own overall deadline via
        # the VAD segmenter's speech_timeout_ms/max_utterance_s, not here.
        return self._queue.get()


class MockMic:
    """Replays a pre-supplied list of frames, then raises StopIteration.
    For tests and for `speechd.py --mock` on machines with no microphone."""

    def __init__(self, config, frames=()):
        self._frame_bytes = config.frame_bytes()
        self._frames = list(frames)
        self._i = 0

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def __iter__(self):
        return self

    def __next__(self):
        if self._i >= len(self._frames):
            # A silent frame keeps the segmenter's speech_timeout_ms path
            # exercisable in tests instead of raising StopIteration, which
            # would look like a hardware error to session.py.
            return b"\x00" * self._frame_bytes
        frame = self._frames[self._i]
        self._i += 1
        return frame


def parse_wav_pcm16(wav_bytes):
    """Return (sample_rate, mono int16 PCM bytes) from a WAV byte string,
    e.g. Piper's stdout. Raises ValueError on anything not 16-bit PCM."""
    with wave.open(BytesIO(wav_bytes), "rb") as w:
        if w.getsampwidth() != 2:
            raise ValueError(f"expected 16-bit PCM WAV, got sampwidth={w.getsampwidth()}")
        sample_rate = w.getframerate()
        channels = w.getnchannels()
        pcm = w.readframes(w.getnframes())
    if channels != 1:
        pcm = _downmix_to_mono(pcm, channels)
    return sample_rate, pcm


def _downmix_to_mono(pcm, channels):
    import numpy as np  # noqa: PLC0415

    samples = np.frombuffer(pcm, dtype="<i2").reshape(-1, channels)
    mono = samples.mean(axis=1).astype("<i2")
    return mono.tobytes()


def play_pcm16(pcm_bytes, sample_rate, device=None, stop=None):
    """Blocking playback of mono 16-bit PCM through the speaker. Lazy
    sounddevice/numpy import for the same reason as MicStream. Setting the
    `stop` event (from another thread) cuts playback short."""
    import numpy as np  # noqa: PLC0415
    import sounddevice as sd  # noqa: PLC0415

    samples = np.frombuffer(pcm_bytes, dtype="<i2")
    if stop is None:
        sd.play(samples, samplerate=sample_rate, device=device or None, blocking=True)
        return
    sd.play(samples, samplerate=sample_rate, device=device or None)
    while sd.get_stream().active and not stop.wait(0.03):
        pass
    sd.stop()


def mock_play_pcm16(pcm_bytes, sample_rate, device=None):
    """Drop-in no-op replacement for play_pcm16 -- logs instead of touching
    PortAudio. Used by `speechd.py --mock` so mock mode never imports
    sounddevice at all, matching MockMic/MockRecognizer/MockTTS's promise
    of running with no hardware-specific dependency installed."""
    import logging

    logging.getLogger("punch-speechd").info(
        "[mock] would play %d bytes of PCM at %d Hz on device=%r", len(pcm_bytes), sample_rate, device)
