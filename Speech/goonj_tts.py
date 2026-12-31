"""The robot's Indian English voice: goonj-1-82M (Apache 2.0), voice "en_priya".

goonj is a Kokoro fine-tune by BH-Builds, converted to ONNX by
tools/convert_goonj.py. The model folder holds goonj.onnx, en_priya.bin and
config.json; none of them are in git.

Names are given as sounds (pronunciations.py), which sherpa-onnx cannot take,
so this voice runs on onnxruntime directly. It runs in a second process,
because sherpa-onnx (speech recognition) carries its own onnxruntime and two
copies in one process can clash, notably on Windows.
"""

import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import wave

from pronunciations import NAMES

SAMPLE_RATE = 24000
FILES = ("goonj.onnx", "en_priya.bin", "config.json")
_MAX_SOUNDS = 500  # the model takes 510
_PUNCTUATION = ",.!?;:—…"

# espeak's symbols -> the ones Kokoro was trained on.
# Taken from misaki's EspeakFallback (Apache 2.0, hexgrad/misaki).
_E2M = sorted({
    "ʔˌn\u0329": "tn", "ʔn\u0329": "tn", "ʔn": "tn", "ʔ": "t",
    "a^ɪ": "I", "a^ʊ": "W", "d^ʒ": "ʤ", "e^ɪ": "A", "e": "A", "t^ʃ": "ʧ",
    "ɔ^ɪ": "Y", "ə^l": "ᵊl", "ʲo": "jo", "ʲə": "jə", "ʲ": "", "ɚ": "əɹ",
    "r": "ɹ", "x": "k", "ç": "k", "ɐ": "ə", "ɬ": "l", "\u0303": "",
}.items(), key=lambda kv: -len(kv[0]))


def to_kokoro(espeak):
    ps = espeak.strip()
    for old, new in _E2M:
        ps = ps.replace(old, new)
    ps = re.sub(r"(\S)\u0329", r"ᵊ\1", ps).replace("\u0329", "")
    for old, new in (("o^ʊ", "O"), ("ɜːɹ", "ɜɹ"), ("ɜː", "ɜɹ"), ("ɪə", "iə"), ("ː", ""), ("o", "ɔ"), ("^", "")):
        ps = ps.replace(old, new)
    return ps


def split_names(text):
    """Cut text into (piece, sounds or None, speed)."""
    found = []
    for pattern, sounds, speed in NAMES:
        for m in re.finditer(pattern, text, flags=re.IGNORECASE):
            found.append((m.start(), m.end(), sounds, speed))
    out, at = [], 0
    for start, end, sounds, speed in sorted(found):
        if start < at:
            continue
        if text[at:start].strip():
            out.append((text[at:start].strip(), None, 1.0))
        out.append((text[start:end], sounds, speed))
        at = end
    if text[at:].strip():
        out.append((text[at:].strip(), None, 1.0))
    return out


def sounds_for(text, phonemize):
    """The whole sentence as sounds, with one speed for each sound."""
    ps, speeds = "", []
    for piece, sounds, speed in split_names(text):
        if sounds is None:
            if re.search(r"\w", piece):
                sounds = to_kokoro(phonemize(piece))
            else:
                sounds = "".join(c for c in piece if c in _PUNCTUATION)
        if not sounds:
            continue
        if ps and sounds[0] not in _PUNCTUATION:
            sounds = " " + sounds
        ps += sounds
        speeds += [speed] * len(sounds)
    if ps and ps[-1] not in _PUNCTUATION:
        ps += "."
        speeds.append(speeds[-1])
    return ps, speeds


class _Engine:
    """Lives in the worker process."""

    def __init__(self, model_dir, num_threads):
        import espeakng_loader  # noqa: PLC0415
        import numpy  # noqa: PLC0415
        import onnxruntime  # noqa: PLC0415
        from phonemizer.backend import EspeakBackend  # noqa: PLC0415
        from phonemizer.backend.espeak.wrapper import EspeakWrapper  # noqa: PLC0415

        EspeakWrapper.set_library(espeakng_loader.get_library_path())
        os.environ["ESPEAK_DATA_PATH"] = str(espeakng_loader.get_data_path())
        if hasattr(EspeakWrapper, "set_data_path"):
            EspeakWrapper.set_data_path(espeakng_loader.get_data_path())
        self._espeak = EspeakBackend(language="en-us", preserve_punctuation=True,
                                     with_stress=True, tie="^")
        self._np = numpy
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = num_threads
        self._session = onnxruntime.InferenceSession(
            os.path.join(model_dir, "goonj.onnx"), options, providers=["CPUExecutionProvider"])
        with open(os.path.join(model_dir, "config.json"), encoding="utf-8") as f:
            self._vocab = json.load(f)["vocab"]
        self._style = numpy.fromfile(
            os.path.join(model_dir, "en_priya.bin"), numpy.float32).reshape(-1, 1, 256)

    def pcm(self, text):
        np = self._np
        ps, speeds = sounds_for(text, lambda t: self._espeak.phonemize([t])[0])
        known = [(self._vocab[c], s) for c, s in zip(ps, speeds) if c in self._vocab]
        if not known:
            return b""
        if len(known) > _MAX_SOUNDS:
            words = text.split()
            half = len(words) // 2
            return self.pcm(" ".join(words[:half])) + self.pcm(" ".join(words[half:]))
        audio = self._session.run(None, {
            "tokens": np.array([[0] + [i for i, _ in known] + [0]], np.int64),
            "style": self._style[len(known) - 1],
            "speed": np.array([1.0] + [s for _, s in known] + [1.0], np.float32),
        })[0]
        # The model leaves about 0.2 s of silence before and 0.5 s after, which
        # delays the first word and drags the pause between sentences.
        loud = np.flatnonzero(np.abs(audio) > 0.005)
        if loud.size:
            audio = audio[max(0, loud[0] - SAMPLE_RATE // 20):loud[-1] + SAMPLE_RATE * 3 // 20]
        return (np.clip(audio, -1.0, 1.0) * 32767).astype("<i2").tobytes()


def _serve(model_dir, num_threads):
    """Worker loop: one JSON line in, a length line and raw PCM out."""
    out = sys.stdout.buffer
    sys.stdout = sys.stderr  # anything a library prints must not mix with audio
    engine = _Engine(model_dir, num_threads)
    engine.pcm("Hello.")  # the first run is the slowest; spend it now
    out.write(b"ready\n")
    out.flush()
    for line in sys.stdin.buffer:
        try:
            pcm = engine.pcm(json.loads(line.decode("utf-8"))["text"])
        except Exception as exc:  # noqa: BLE001 - one bad sentence, not the voice
            print("goonj voice failed: %r" % exc, file=sys.stderr)
            pcm = b""
        out.write(b"%d\n" % len(pcm) + pcm)
        out.flush()


class GoonjTTS:
    by_sentence = True  # session.py plays each sentence as soon as it is ready
    says_names = True   # so textnorm must not respell them first
    can_prepare = True  # synth() is safe from several threads

    def __init__(self, model_dir, cache_dir, num_threads=4):
        for name in FILES:
            path = os.path.join(model_dir, name)
            if not os.path.exists(path):
                raise FileNotFoundError(path)
        self._command = [sys.executable, os.path.abspath(__file__), model_dir, str(num_threads)]
        self._cache_dir = cache_dir
        self._lock = threading.Lock()
        self._turn = threading.Condition()
        self._urgent = 0  # sentences someone is waiting to hear
        self._worker = None
        # A changed pronunciation or voice must not replay old audio.
        with open(__file__, "rb") as f, open(os.path.join(os.path.dirname(__file__) or ".", "pronunciations.py"), "rb") as g:
            self._version = hashlib.sha256(f.read() + g.read()).hexdigest()[:12]
        self._start()  # fail here, not at the first visitor

    def _start(self):
        self._worker = subprocess.Popen(self._command, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        if self._worker.stdout.readline().strip() != b"ready":
            self._worker.kill()
            raise RuntimeError("the goonj voice did not start (see the message above)")

    def _ask(self, text):
        if self._worker.poll() is not None:
            self._start()
        self._worker.stdin.write(json.dumps({"text": text}).encode("utf-8") + b"\n")
        self._worker.stdin.flush()
        size = int(self._worker.stdout.readline())
        return self._worker.stdout.read(size)

    def close(self):
        if self._worker and self._worker.poll() is None:
            self._worker.stdin.close()
            self._worker.wait(timeout=5)

    def _cache_path(self, text):
        key = "goonj|%s|%s" % (self._version, text)
        return os.path.join(self._cache_dir, hashlib.sha256(key.encode("utf-8")).hexdigest() + ".wav")

    def _cached(self, path):
        try:
            with wave.open(path, "rb") as f:
                return f.getframerate(), f.readframes(f.getnframes())
        except (OSError, EOFError, wave.Error):
            return None

    def synth(self, text, background=False):
        """background=True is for audio nobody is waiting for yet: it lets
        everything else go first."""
        path = self._cache_path(text)
        hit = self._cached(path)
        if hit:
            return hit
        with self._turn:
            if background:
                self._turn.wait_for(lambda: not self._urgent)
            else:
                self._urgent += 1
        try:
            with self._lock:
                return self._cached(path) or self._make(text, path)
        finally:
            if not background:
                with self._turn:
                    self._urgent -= 1
                    self._turn.notify_all()

    def _make(self, text, path):
        pcm = self._ask(text)
        if not pcm:
            raise RuntimeError("the goonj voice produced no audio")
        try:
            os.makedirs(self._cache_dir, exist_ok=True)
            with wave.open(path + ".tmp", "wb") as f:
                f.setnchannels(1)
                f.setsampwidth(2)
                f.setframerate(SAMPLE_RATE)
                f.writeframes(pcm)
            os.replace(path + ".tmp", path)
        except OSError:
            pass  # a full or read-only disk only costs the replay speed-up
        return SAMPLE_RATE, pcm


if __name__ == "__main__":
    _serve(sys.argv[1], int(sys.argv[2]))
