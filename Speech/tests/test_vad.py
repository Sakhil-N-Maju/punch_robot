"""Pure-logic tests for vad.UtteranceSegmenter -- no webrtcvad, no audio."""

from vad import SegmenterResult, UtteranceSegmenter


def _scripted_is_speech(script):
    """Returns an is_speech_fn that ignores its argument and instead
    replays `script` (a list of bools), one per call, then stays False."""
    it = iter(script)

    def fn(_frame):
        return next(it, False)

    return fn


def _segmenter(script, **overrides):
    kwargs = dict(frame_ms=30, silence_hangover_ms=90, speech_timeout_ms=300, max_utterance_s=5.0)
    kwargs.update(overrides)
    return UtteranceSegmenter(is_speech_fn=_scripted_is_speech(script), **kwargs)


def test_ongoing_while_speaking():
    seg = _segmenter([True, True, True, True, True])
    assert seg.push(b"a") == SegmenterResult.ONGOING
    assert seg.push(b"b") == SegmenterResult.ONGOING


def test_complete_after_speech_then_hangover():
    # hangover=90ms, frame=30ms -> 3 silent frames end the utterance
    seg = _segmenter([True, False, False, False, True])  # last True unused
    assert seg.push(b"speech") == SegmenterResult.ONGOING
    assert seg.push(b"silence1") == SegmenterResult.ONGOING
    assert seg.push(b"silence2") == SegmenterResult.ONGOING
    assert seg.push(b"silence3") == SegmenterResult.COMPLETE
    # the speech frame plus all 3 silence frames (trailing silence is kept,
    # it's part of the natural pause the visitor made) should be in the buffer
    assert seg.utterance_bytes() == b"speechsilence1silence2silence3"


def test_leading_silence_is_dropped_not_counted():
    # Silence before any speech never starts the hangover clock and is
    # dropped from the buffer entirely.
    seg = _segmenter([False, False, True, False, False, False])
    assert seg.push(b"lead1") == SegmenterResult.ONGOING
    assert seg.push(b"lead2") == SegmenterResult.ONGOING
    assert seg.push(b"speech") == SegmenterResult.ONGOING
    assert seg.push(b"s1") == SegmenterResult.ONGOING
    assert seg.push(b"s2") == SegmenterResult.ONGOING
    assert seg.push(b"s3") == SegmenterResult.COMPLETE
    assert seg.utterance_bytes() == b"speechs1s2s3"


def test_timed_out_when_no_speech_ever_heard():
    seg = _segmenter([False] * 20, speech_timeout_ms=90)  # 3 frames @ 30ms
    assert seg.push(b"x") == SegmenterResult.ONGOING
    assert seg.push(b"x") == SegmenterResult.ONGOING
    assert seg.push(b"x") == SegmenterResult.TIMED_OUT
    assert seg.utterance_bytes() == b""  # nothing worth transcribing


def test_max_length_caps_a_long_talker():
    seg = _segmenter([True] * 20, max_utterance_s=0.09)  # 3 frames @ 30ms
    assert seg.push(b"x") == SegmenterResult.ONGOING
    assert seg.push(b"x") == SegmenterResult.ONGOING
    assert seg.push(b"x") == SegmenterResult.MAX_LENGTH


def test_push_after_terminal_result_raises():
    seg = _segmenter([False, False, False], speech_timeout_ms=60)
    seg.push(b"x")
    result = seg.push(b"x")
    assert result == SegmenterResult.TIMED_OUT
    try:
        seg.push(b"x")
        raise AssertionError("expected RuntimeError")
    except RuntimeError:
        pass


def test_reset_allows_reuse():
    seg = _segmenter([False, False, False], speech_timeout_ms=60)
    seg.push(b"x")
    seg.push(b"x")
    seg.reset()
    seg.is_speech_fn = _scripted_is_speech([True])
    assert seg.push(b"y") == SegmenterResult.ONGOING
