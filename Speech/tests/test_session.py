"""Tests for session.SpeechSession using MockMic/MockRecognizer/MockTTS --
no real audio hardware, no asyncio (listen_once/speak_once are plain
blocking calls; ws_server.py is what puts them on a thread)."""

from audio_io import MockMic
from config import Config
from session import SpeechSession
from stt import MockRecognizer
from tts import MockTTS


def _make_config(**overrides):
    kwargs = dict(frame_ms=30, vad_silence_hangover_ms=90, vad_speech_timeout_ms=300, max_utterance_s=5.0)
    kwargs.update(overrides)
    return Config(**kwargs)


def _non_silence_is_speech(frame):
    return frame != b"\x00" * len(frame)


def test_listen_once_returns_canned_transcript_when_speech_heard():
    config = _make_config()
    frame_bytes = config.frame_bytes()
    speech_frame = b"\x01\x02" * (frame_bytes // 2)
    silence_frame = b"\x00" * frame_bytes
    # speech, then enough silence frames to cross the 90ms hangover (3 frames @ 30ms)
    frames = [speech_frame, silence_frame, silence_frame, silence_frame]

    recognizer = MockRecognizer(canned_transcript="where is the library")
    tts = MockTTS()
    session = SpeechSession(
        config, lambda: MockMic(config, frames=frames), recognizer, tts,
        is_speech_fn=_non_silence_is_speech,
    )

    assert session.state == "idle"
    transcript = session.listen_once()
    assert transcript == "where is the library"
    assert session.state == "idle"  # always returns to idle
    assert len(recognizer.calls) == 1


def test_listen_once_returns_empty_on_timeout_no_speech():
    config = _make_config(vad_speech_timeout_ms=90)  # 3 silent frames @ 30ms
    session = SpeechSession(
        config, lambda: MockMic(config, frames=[]), MockRecognizer(), MockTTS(),
        is_speech_fn=_non_silence_is_speech,
    )
    # MockMic with no frames pads with silence forever, so this exercises
    # the speech_timeout_ms path, not "ran out of frames".
    transcript = session.listen_once()
    assert transcript == ""
    assert session.state == "idle"


def test_listen_once_rejects_reentrant_call():
    config = _make_config()
    session = SpeechSession(
        config, lambda: MockMic(config, frames=[]), MockRecognizer(), MockTTS(),
        is_speech_fn=_non_silence_is_speech,
    )
    session.state = "listening"  # simulate an in-flight call from another thread
    try:
        session.listen_once()
        raise AssertionError("expected RuntimeError")
    except RuntimeError:
        pass


def test_speak_once_calls_tts_and_player():
    config = _make_config()
    tts = MockTTS()
    played = []

    def fake_player(pcm, sample_rate, device):
        played.append((len(pcm), sample_rate, device))

    session = SpeechSession(
        config, lambda: MockMic(config, frames=[]), MockRecognizer(), tts,
        is_speech_fn=_non_silence_is_speech, player=fake_player,
    )
    session.speak_once("hi there")
    assert tts.spoken == ["hi there"]
    assert len(played) == 1
    assert session.state == "idle"


def test_speaking_flag_is_on_only_during_playback():
    config = _make_config()
    events = []
    session = SpeechSession(
        config, lambda: MockMic(config, frames=[]), MockRecognizer(), MockTTS(),
        is_speech_fn=_non_silence_is_speech,
        player=lambda *a: events.append("play"), on_speaking=events.append,
    )
    session.speak_once("hi")
    assert events == [True, "play", False]


def test_stop_speaking_skips_the_remaining_sentences():
    config = _make_config()
    tts = MockTTS()
    tts.by_sentence = True
    played = []
    session = SpeechSession(
        config, lambda: MockMic(config, frames=[]), MockRecognizer(), tts,
        is_speech_fn=_non_silence_is_speech,
        player=lambda *a: (played.append(1), session.request_stop_speaking()),
    )
    session.speak_once("One. Two. Three.")
    assert len(played) == 1
    assert session.state == "idle"
    session.speak_once("Four.")  # the stop does not carry over
    assert len(played) == 2


def test_speak_once_rejects_while_listening():
    config = _make_config()
    session = SpeechSession(
        config, lambda: MockMic(config, frames=[]), MockRecognizer(), MockTTS(),
        is_speech_fn=_non_silence_is_speech, player=lambda *a: None,
    )
    session.state = "listening"
    try:
        session.speak_once("hi")
        raise AssertionError("expected RuntimeError")
    except RuntimeError:
        pass


def test_request_stop_listening_ends_capture_early():
    config = _make_config(vad_speech_timeout_ms=999999, max_utterance_s=999)  # would hang forever otherwise
    frame_bytes = config.frame_bytes()
    speech_frame = b"\x01\x02" * (frame_bytes // 2)

    class CancellingMic:
        """A mock mic that asks the session to stop after the first frame,
        simulating stop_listening arriving mid-capture from the WS thread."""

        def __init__(self, session):
            self._session = session
            self._served = False

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def __iter__(self):
            return self

        def __next__(self):
            if not self._served:
                self._served = True
                return speech_frame
            self._session.request_stop_listening()
            return b"\x00" * frame_bytes

    recognizer = MockRecognizer(canned_transcript="hello")
    session = SpeechSession(
        config, None, recognizer, MockTTS(), is_speech_fn=_non_silence_is_speech,
    )
    session._mic_factory = lambda: CancellingMic(session)
    transcript = session.listen_once()
    assert transcript == "hello"  # best-effort transcribe of what was captured before cancel
    assert session.state == "idle"
