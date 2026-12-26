"""Parakeet (speech to text) and Kokoro (text to speech), both run by sherpa-onnx.

Kokoro sounds natural but is slow on a small CPU, so every sentence it speaks
is saved and replayed from disk next time. Only the robot's own replies are
saved, never anything a visitor said.
"""

import array
import hashlib
import os
import wave


def _require(*paths):
    for path in paths:
        if not os.path.exists(path):
            raise FileNotFoundError(path)


class ParakeetRecognizer:
    def __init__(self, model_dir, sample_rate, num_threads=4):
        files = [os.path.join(model_dir, n) for n in (
            "encoder.int8.onnx", "decoder.int8.onnx", "joiner.int8.onnx", "tokens.txt")]
        _require(*files)  # sherpa-onnx exits the process on a missing file
        import numpy  # noqa: PLC0415
        import sherpa_onnx  # noqa: PLC0415
        self._np = numpy
        self._sample_rate = sample_rate
        self._recognizer = sherpa_onnx.OfflineRecognizer.from_transducer(
            encoder=files[0], decoder=files[1], joiner=files[2], tokens=files[3],
            num_threads=num_threads, model_type="nemo_transducer")

    def transcribe(self, pcm16_bytes):
        if not pcm16_bytes:
            return ""
        samples = self._np.frombuffer(pcm16_bytes, "<i2").astype("float32") / 32768
        stream = self._recognizer.create_stream()
        stream.accept_waveform(self._sample_rate, samples)
        self._recognizer.decode_stream(stream)
        # Lower case, no closing punctuation: what the chat rules got from Vosk.
        return stream.result.text.strip().lower().rstrip(".?!")


class KokoroTTS:
    by_sentence = True  # session.py plays each sentence as soon as it is ready

    def __init__(self, model_dir, speaker_id, cache_dir, num_threads=4, speed=1.0):
        files = [os.path.join(model_dir, n) for n in (
            "model.onnx", "voices.bin", "tokens.txt", "espeak-ng-data")]
        _require(*files)
        import sherpa_onnx  # noqa: PLC0415
        self._tts = sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(
            model=sherpa_onnx.OfflineTtsModelConfig(
                kokoro=sherpa_onnx.OfflineTtsKokoroModelConfig(
                    model=files[0], voices=files[1], tokens=files[2], data_dir=files[3],
                    lang="en"),  # eSpeak calls British English "en"
                num_threads=num_threads)))
        self._speaker_id, self._speed, self._cache_dir = speaker_id, speed, cache_dir

    def _cache_path(self, text):
        key = "%s|%s|%s" % (self._speaker_id, self._speed, text)
        return os.path.join(self._cache_dir, hashlib.sha256(key.encode("utf-8")).hexdigest() + ".wav")

    def synth(self, text):
        path = self._cache_path(text)
        try:
            with wave.open(path, "rb") as f:
                return f.getframerate(), f.readframes(f.getnframes())
        except (OSError, EOFError, wave.Error):
            pass
        audio = self._tts.generate(text, sid=self._speaker_id, speed=self._speed)
        pcm = array.array("h", (int(max(-1.0, min(1.0, s)) * 32767) for s in audio.samples)).tobytes()
        if not pcm:
            raise RuntimeError("Kokoro produced no audio")
        try:
            os.makedirs(self._cache_dir, exist_ok=True)
            with wave.open(path + ".tmp", "wb") as f:
                f.setnchannels(1)
                f.setsampwidth(2)
                f.setframerate(audio.sample_rate)
                f.writeframes(pcm)
            os.replace(path + ".tmp", path)
        except OSError:
            pass  # a full or read-only disk only costs the replay speed-up
        return audio.sample_rate, pcm
