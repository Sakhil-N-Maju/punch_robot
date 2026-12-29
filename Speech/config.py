"""Central config for punch-speechd (STT + TTS bridge service).

Same pattern as Emotion/config.py: everything overridable via environment
variables (SPEECH_*) so nothing machine-specific needs to be committed.
Kept as a plain, dependency-free module (no import of Emotion/config.py) —
these are two independently deployable systemd services on the same board;
see notes.md "Design decisions" for why they don't share code.
"""

import os
from dataclasses import dataclass


def _env(name, default, cast=str):
    v = os.environ.get(f"SPEECH_{name}")
    return cast(v) if v is not None else default


def _env_bool(name, default):
    v = os.environ.get(f"SPEECH_{name}")
    if v is None:
        return default
    return v.strip().lower() in ("1", "true", "yes", "on")


# --- Language model registry -----------------------------------------
# One punch-speechd process serves ONE language for its lifetime -- live
# language-switching mid-session (a new protocol message, tearing down and
# rebuilding the recognizer/TTS mid-connection) is a bigger, separate,
# NOT-built feature -- see notes.md "Multilingual (2026-09-03)". Setting
# SPEECH_LANGUAGE picks sensible default model paths for that language;
# SPEECH_STT_MODEL_PATH/SPEECH_TTS_MODEL_PATH still override individually
# if you'd rather point at a specific file regardless of SPEECH_LANGUAGE.
#
# Model files themselves are NOT in this repo (see the existing en
# defaults below, already outside the repo under /opt/punch/models) --
# download and place them on the device yourself; paths here are where
# to put them, not a promise the file already exists there.
_LANGUAGE_DEFAULTS = {
    "en": {
        "stt_model_path": "/opt/punch/models/vosk-model-small-en-in",
        "tts_model_path": "/opt/punch/models/piper/en_GB-alan-low.onnx",
    },
    "hi": {
        # vosk-model-small-hi-0.22 (~42MB) -- confirmed available at
        # https://alphacephei.com/vosk/models as of 2026-09-03.
        "stt_model_path": "/opt/punch/models/vosk-model-small-hi-0.22",
        # Piper ships Hindi voices (hi_IN, https://huggingface.co/rhasspy/
        # piper-voices/tree/main/hi) -- pick a specific voice/quality
        # before deploying; exact filename not pinned here yet.
        "tts_model_path": "/opt/punch/models/piper/hi_IN-voice-medium.onnx",
    },
    "ml": {
        # No official small Vosk Malayalam model exists as of 2026-09-03
        # (checked https://alphacephei.com/vosk/models -- Malayalam isn't
        # among the 40+ languages listed). Malayalam voice INPUT needs a
        # community/self-trained STT model sourced first; this path is a
        # placeholder for wherever that ends up, not a working default.
        "stt_model_path": "/opt/punch/models/vosk-model-small-ml",
        # Unlike STT, Piper DOES ship Malayalam voices (ml_IN,
        # https://huggingface.co/rhasspy/piper-voices/tree/main/ml_IN) --
        # so Malayalam OUTPUT (TTS) is realistic today even before a
        # Malayalam STT model is sourced. Exact filename not pinned yet.
        "tts_model_path": "/opt/punch/models/piper/ml_IN-voice-medium.onnx",
    },
}


def _language_default(language, key):
    return _LANGUAGE_DEFAULTS.get(language, _LANGUAGE_DEFAULTS["en"])[key]


@dataclass
class Config:
    # --- WebSocket bridge (talks to the kiosk browser, localhost only) ---
    ws_host: str = _env("WS_HOST", "127.0.0.1")
    ws_port: int = _env("WS_PORT", 8765, int)

    # --- audio capture ---
    sample_rate: int = _env("SAMPLE_RATE", 16000, int)
    channels: int = 1  # Vosk/webrtcvad both require mono
    frame_ms: int = _env("FRAME_MS", 30, int)  # webrtcvad only accepts 10/20/30
    input_device: str = _env("INPUT_DEVICE", "")  # "" = sounddevice default

    # --- VAD / end-of-utterance ---
    # 0-3, higher = more aggressive about classifying audio as non-speech.
    # 2 is webrtcvad's own suggested default for a noisy-ish room.
    vad_aggressiveness: int = _env("VAD_AGGRESSIVENESS", 2, int)
    # How much continuous silence after speech means "they're done talking".
    # Vosk notes.md latency budget assumes ~300-500ms here (VAD hangover).
    vad_silence_hangover_ms: int = _env("VAD_SILENCE_HANGOVER_MS", 500, int)
    # Speech must start within this long after start_listening, or we give
    # up and report an empty transcript (visitor pressed the mic and walked
    # off, or didn't speak).
    vad_speech_timeout_ms: int = _env("VAD_SPEECH_TIMEOUT_MS", 6000, int)
    # Hard cap on one utterance regardless of VAD, so a stuck-open mic or a
    # visitor who just keeps talking can't wedge the session forever.
    max_utterance_s: float = _env("MAX_UTTERANCE_S", 12.0, float)

    # --- Language (see "Language model registry" above) ---
    language: str = _env("LANGUAGE", "en")

    # --- STT backend ---
    # "vosk" = real model (production). "mock" = canned/deterministic
    # transcript, no model download needed — for dev machines and tests,
    # same idea as Emotion's BACKEND=mock. See speechd.py --mock.
    stt_backend: str = _env("STT_BACKEND", "vosk")
    stt_model_path: str = _env("STT_MODEL_PATH", _language_default(_env("LANGUAGE", "en"), "stt_model_path"))
    # Closed-grammar word-list bias. Deliberately OFF by default — see
    # notes.md 2026-08-28 entry and README "Design decisions" for why a
    # Vosk grammar restricts recognition to ONLY sequences of these words,
    # which breaks free-form questions. Left here for a future closed-
    # vocabulary use case (e.g. yes/no confirmation prompts), not for the
    # main Q&A recognizer.
    stt_grammar_enabled: bool = _env_bool("STT_GRAMMAR_ENABLED", False)
    stt_grammar_path: str = _env("STT_GRAMMAR_PATH", os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "data", "grammar_words.json"))

    # --- TTS backend ---
    # "piper" = real binary (production). "mock" = no-op, records what would
    # have been spoken — for dev/tests without the piper binary or a voice
    # model present.
    tts_backend: str = _env("TTS_BACKEND", "piper")
    tts_binary: str = _env("TTS_BINARY", "piper")  # resolved via $PATH by default
    tts_model_path: str = _env("TTS_MODEL_PATH", _language_default(_env("LANGUAGE", "en"), "tts_model_path"))
    tts_config_path: str = _env("TTS_CONFIG_PATH", "")  # "" = <model>.json
    output_device: str = _env("OUTPUT_DEVICE", "")  # "" = sounddevice default

    # --- sherpa-onnx backends (stt_backend="parakeet", tts_backend="kokoro") ---
    parakeet_dir: str = _env("PARAKEET_DIR", "/opt/punch/models/parakeet")
    kokoro_dir: str = _env("KOKORO_DIR", "/opt/punch/models/kokoro")
    kokoro_speaker: int = _env("KOKORO_SPEAKER", 7, int)  # 7 = bf_emma, British female
    goonj_dir: str = _env("GOONJ_DIR", "/opt/punch/models/goonj")  # Indian English voice
    tts_cache_dir: str = _env("TTS_CACHE_DIR", "/var/cache/punch/tts")
    num_threads: int = _env("NUM_THREADS", 4, int)  # the Axon's four fast cores

    # --- systemd watchdog ---
    watchdog_interval_s: float = _env("WATCHDOG_INTERVAL_S", 5.0, float)

    def frame_bytes(self):
        """Bytes per audio frame: 16-bit mono PCM at frame_ms."""
        samples_per_frame = int(self.sample_rate * self.frame_ms / 1000)
        return samples_per_frame * 2  # 2 bytes/sample (int16)
