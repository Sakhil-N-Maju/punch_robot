#!/usr/bin/env python3
"""Manual on-device smoke test for the mic -> VAD -> Vosk and Piper ->
speaker paths, run directly (no WebSocket, no kiosk needed). This is the
tool the exact commands in README "What could not be verified here" refer
to -- run it once real hardware exists; nothing in this repo can exercise
it without a mic and a speaker.

    python3 tools/mic_check.py listen        # one push-to-talk capture, prints the transcript
    python3 tools/mic_check.py speak "hello, I'm Punch"   # synthesize + play

Uses the real config.py (SPEECH_* env vars) and the real vosk/webrtcvad/
sounddevice/piper backends -- no --mock here, that's the point.
"""

import argparse
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from audio_io import MicStream  # noqa: E402
from config import Config  # noqa: E402
from session import SpeechSession  # noqa: E402
from stt import VoskRecognizer, load_grammar_words  # noqa: E402
from tts import PiperTTS  # noqa: E402


def cmd_listen(config):
    print("Loading Vosk model from", config.stt_model_path, "...")
    grammar = load_grammar_words(config.stt_grammar_path) if config.stt_grammar_enabled else None
    recognizer = VoskRecognizer(config.stt_model_path, config.sample_rate, grammar_words=grammar)
    tts = PiperTTS(config.tts_binary, config.tts_model_path, config.tts_config_path or None)
    session = SpeechSession(config, lambda: MicStream(config), recognizer, tts)

    print(f"Speak now (up to {config.max_utterance_s:.0f}s, stops after "
          f"{config.vad_silence_hangover_ms}ms of silence)...")
    t0 = time.monotonic()
    transcript = session.listen_once()
    elapsed = time.monotonic() - t0
    print(f"[{elapsed:.2f}s] transcript: {transcript!r}")
    if not transcript:
        print("(empty -- either no speech was detected, or Vosk didn't understand it)")


def cmd_speak(config, text):
    tts = PiperTTS(config.tts_binary, config.tts_model_path, config.tts_config_path or None)
    from audio_io import MicStream as _Unused  # noqa: F401,E402 (keeps import shape consistent with listen)
    session = SpeechSession(config, lambda: MicStream(config), object(), tts)  # recognizer unused for speak
    t0 = time.monotonic()
    session.speak_once(text)
    print(f"spoke {len(text)} chars in {time.monotonic() - t0:.2f}s (measure time-to-first-audio "
          f"separately -- this is total synth+playback)")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("listen")
    speak_p = sub.add_parser("speak")
    speak_p.add_argument("text")
    args = parser.parse_args(argv)

    config = Config()
    if args.cmd == "listen":
        cmd_listen(config)
    elif args.cmd == "speak":
        cmd_speak(config, args.text)


if __name__ == "__main__":
    main()
