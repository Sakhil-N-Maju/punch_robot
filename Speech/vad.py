"""End-of-utterance detection: turns a stream of fixed-size PCM frames into
complete utterances.

Split into a pure state machine (`UtteranceSegmenter`, no dependency on
webrtcvad or any audio library — takes an `is_speech_fn(frame_bytes) -> bool`
callback) plus a thin `webrtcvad`-backed factory for the real one. This is
the same split Emotion/ uses between guards.py's pure checks and the model
backends: the state machine is exactly the part worth unit-testing, and it
can be tested with a fake is_speech_fn and no audio hardware, no webrtcvad
build, no CI dependency at all.
"""

from dataclasses import dataclass, field


class SegmenterResult:
    """Sentinel outcomes `UtteranceSegmenter.push()` can return."""
    ONGOING = "ongoing"          # still accumulating, not done yet
    COMPLETE = "complete"        # got a full utterance (speech then silence)
    TIMED_OUT = "timed_out"      # no speech at all within vad_speech_timeout_ms
    MAX_LENGTH = "max_length"    # hit max_utterance_s while still speaking


@dataclass
class UtteranceSegmenter:
    """Feed 16-bit PCM frames of a fixed duration via push(); get back a
    SegmenterResult each time, and the accumulated utterance bytes once a
    terminal result (COMPLETE or MAX_LENGTH) is reached.

    frame_ms/silence_hangover_ms/speech_timeout_ms/max_utterance_s are all
    plain milliseconds/seconds — the segmenter itself never touches wall-
    clock time, it only counts frames, so it's fully deterministic under
    test (no sleeping, no real audio needed).
    """
    is_speech_fn: callable
    frame_ms: int
    silence_hangover_ms: int
    speech_timeout_ms: int
    max_utterance_s: float

    _frames: list = field(default_factory=list, init=False, repr=False)
    _heard_speech: bool = field(default=False, init=False, repr=False)
    _silence_run_ms: int = field(default=0, init=False, repr=False)
    _elapsed_ms: int = field(default=0, init=False, repr=False)
    _done: bool = field(default=False, init=False, repr=False)

    def push(self, frame_bytes):
        """Feed one frame. Returns a SegmenterResult. Once a terminal result
        (COMPLETE/TIMED_OUT/MAX_LENGTH) is returned, further push() calls
        raise RuntimeError — call reset() (or build a new segmenter) first.
        """
        if self._done:
            raise RuntimeError("push() called after a terminal result; call reset() first")

        speech = bool(self.is_speech_fn(frame_bytes))
        self._elapsed_ms += self.frame_ms

        if speech:
            self._frames.append(frame_bytes)
            self._heard_speech = True
            self._silence_run_ms = 0
        elif self._heard_speech:
            # Silence that follows speech: keep the frame (natural pauses
            # mid-sentence shouldn't be clipped out of the audio we hand to
            # Vosk) and count it toward the hangover.
            self._frames.append(frame_bytes)
            self._silence_run_ms += self.frame_ms
        # else: silence before any speech has started — dropped, not part
        # of the utterance and not counted toward the hangover.

        if self._heard_speech and self._elapsed_ms >= self.max_utterance_s * 1000:
            self._done = True
            return SegmenterResult.MAX_LENGTH
        if not self._heard_speech and self._elapsed_ms >= self.speech_timeout_ms:
            self._done = True
            return SegmenterResult.TIMED_OUT
        if self._heard_speech and self._silence_run_ms >= self.silence_hangover_ms:
            self._done = True
            return SegmenterResult.COMPLETE
        return SegmenterResult.ONGOING

    def utterance_bytes(self):
        """Concatenated PCM for everything accumulated so far. Valid to call
        after a terminal result (that's the whole point); calling it earlier
        just gives you the partial buffer, which callers shouldn't do."""
        return b"".join(self._frames)

    def reset(self):
        self._frames.clear()
        self._heard_speech = False
        self._silence_run_ms = 0
        self._elapsed_ms = 0
        self._done = False


def webrtcvad_is_speech_fn(aggressiveness, sample_rate):
    """Build an is_speech_fn backed by the real webrtcvad library. Imported
    lazily so importing this module doesn't require webrtcvad to be
    installed (tests/dev machines can run the segmenter with a fake
    function; only the real service needs the real VAD)."""
    import webrtcvad  # noqa: PLC0415 (intentionally lazy, see docstring)

    vad = webrtcvad.Vad(aggressiveness)

    def is_speech(frame_bytes):
        return vad.is_speech(frame_bytes, sample_rate)

    return is_speech
