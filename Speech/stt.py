"""Speech-to-text backends.

VoskRecognizer wraps vosk-model-small-en-in (offline, streaming-capable,
but used here in one-shot batch mode: session.py already hands it a
complete utterance's worth of PCM from the VAD segmenter, so there's no
value in threading partial results through the WebSocket for a kiosk that
only acts on the final transcript).
"""

import json


class VoskRecognizer:
    def __init__(self, model_path, sample_rate, grammar_words=None):
        import vosk  # noqa: PLC0415 (lazy: dev machines/tests don't need vosk installed)

        vosk.SetLogLevel(-1)  # Vosk logs to stderr by default; systemd journal is noisy enough
        self._model = vosk.Model(model_path)
        if grammar_words:
            # See config.py stt_grammar_enabled docstring: closed-grammar
            # decoding, not a soft bias. Only meant for a future closed-
            # vocabulary prompt, never wired into the main Q&A path.
            self._recognizer_factory = lambda: vosk.KaldiRecognizer(
                self._model, sample_rate, json.dumps(list(grammar_words)))
        else:
            self._recognizer_factory = lambda: vosk.KaldiRecognizer(self._model, sample_rate)
        self._sample_rate = sample_rate

    def transcribe(self, pcm16_bytes):
        """One-shot transcription of a complete utterance. Returns "" if
        nothing was recognized (silence, noise, or too short)."""
        rec = self._recognizer_factory()
        rec.AcceptWaveform(pcm16_bytes)
        result = json.loads(rec.FinalResult())
        return result.get("text", "").strip()


class MockRecognizer:
    """For tests and `speechd.py --mock`: no model, no vosk dependency.

    Deterministic and inspectable: returns a fixed transcript unless the
    input is all-zero bytes (silence), matching how MockMic pads with
    silence — so a mock end-to-end test can distinguish "the visitor said
    something" from "they didn't"."""

    def __init__(self, canned_transcript="what are the admission requirements"):
        self.canned_transcript = canned_transcript
        self.calls = []

    def transcribe(self, pcm16_bytes):
        self.calls.append(pcm16_bytes)
        if not pcm16_bytes or pcm16_bytes == b"\x00" * len(pcm16_bytes):
            return ""
        return self.canned_transcript


def load_grammar_words(path):
    """Load the word list built by tools/extract_grammar.py. Returns []
    (not an error) if the file doesn't exist yet — grammar is optional and
    off by default, see config.py."""
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return []
