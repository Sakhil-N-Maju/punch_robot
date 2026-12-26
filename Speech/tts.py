"""Text-to-speech backends.

PiperTTS shells out to the `piper` binary rather than binding its C++/onnx
runtime directly — same tradeoff Emotion/ made for RKNN vs. hand-rolling a
runtime binding: one subprocess call is a lot less to get wrong than a
native extension, and Piper's own CLI is the thing documented/supported
upstream. See README "Design decisions".
"""

import subprocess
import wave
from io import BytesIO

from audio_io import parse_wav_pcm16


class PiperError(RuntimeError):
    pass


class PiperTTS:
    def __init__(self, binary, model_path, config_path=None):
        self._binary = binary
        self._model_path = model_path
        self._config_path = config_path

    def synth(self, text):
        """Run Piper on `text`, return (sample_rate, mono int16 PCM bytes).

        Piper's CLI reads the sentence on stdin and, with
        `--output_file -`, writes a WAV file to stdout. Raises PiperError
        with the binary's stderr on a non-zero exit so callers get a
        message worth logging instead of a bare CalledProcessError.
        """
        cmd = [self._binary, "--model", self._model_path, "--output_file", "-"]
        if self._config_path:
            cmd += ["--config", self._config_path]
        try:
            proc = subprocess.run(
                cmd, input=text.encode("utf-8"),
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                timeout=20, check=False,
            )
        except FileNotFoundError as exc:
            raise PiperError(
                f"piper binary not found: {self._binary!r} "
                "(install piper-tts, or set SPEECH_TTS_BINARY to its path)") from exc
        except subprocess.TimeoutExpired as exc:
            raise PiperError("piper timed out after 20s") from exc
        if proc.returncode != 0:
            raise PiperError(f"piper exited {proc.returncode}: {proc.stderr.decode('utf-8', 'replace')}")
        if not proc.stdout:
            raise PiperError("piper produced no audio output")
        return parse_wav_pcm16(proc.stdout)


class PiperLibTTS:
    """Piper loaded once in this process. The CLI reloads the voice for every
    sentence, which is most of the delay before the robot starts talking."""

    def __init__(self, model_path, config_path=None):
        try:
            from piper_tts import PiperVoice  # noqa: PLC0415
        except ImportError:
            from piper import PiperVoice  # noqa: PLC0415
        self._voice = PiperVoice.load(model_path, config_path=config_path)

    def synth(self, text):
        buf = BytesIO()
        with wave.open(buf, "wb") as wav:
            # Older releases call it synthesize(text, wav_file).
            getattr(self._voice, "synthesize_wav", self._voice.synthesize)(text, wav)
        return parse_wav_pcm16(buf.getvalue())


class MockTTS:
    """Records what would have been spoken; produces near-silent audio of a
    plausible duration instead of calling out to a real binary. For tests
    and `speechd.py --mock`."""

    def __init__(self, sample_rate=22050):
        self.sample_rate = sample_rate
        self.spoken = []

    def synth(self, text):
        self.spoken.append(text)
        # ~60ms/word of near-silence, just enough that play_pcm16() has
        # something plausible to do in an end-to-end test.
        n_samples = max(1, int(len(text.split()) * 0.06 * self.sample_rate))
        return self.sample_rate, b"\x00\x00" * n_samples
