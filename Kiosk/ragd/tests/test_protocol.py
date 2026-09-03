"""protocol.py -- the wire contract with the kiosk browser.

Pure logic: no websockets import, no running service (same as
Kiosk/greetingd/tests/test_protocol.py).
"""

import json

import protocol


def test_hello_names_the_service_and_its_state():
    msg = protocol.hello_message(ready=True, llm_enabled=False)
    assert msg["service"] == "punch-ragd"
    assert msg["version"] == protocol.PROTOCOL_VERSION
    # The kiosk needs both: ready=false means "don't use me", llm_enabled=false
    # means "I will only ever fall back". They are different situations.
    assert msg["ready"] is True and msg["llm_enabled"] is False


def test_answer_message_shape():
    msg = protocol.answer_message("abc", "Hello.", True, ["Title (src)"])
    assert msg == {"type": "answer", "id": "abc", "reply": "Hello.",
                   "grounded": True, "sources": ["Title (src)"]}
    json.dumps(msg)  # must be serialisable as-is


def test_answer_message_coerces_grounded_to_a_real_bool():
    # grounded gates whether the kiosk shows a sources line; a truthy string
    # crossing the wire would be a subtle UI bug.
    assert protocol.answer_message("i", "r", 1, None)["grounded"] is True
    assert protocol.answer_message("i", "r", 0, None)["sources"] == []


def test_decode_ask_accepts_a_well_formed_request():
    rid, query = protocol.decode_ask(
        json.dumps({"type": "ask", "id": "7", "query": "  where is the library "}))
    assert rid == "7"
    assert query == "where is the library", "query should be stripped"


def test_decode_ask_rejects_malformed_frames():
    for bad in ["not json", json.dumps([1, 2]), json.dumps({"type": "greet"}),
                json.dumps({"type": "ask"}),
                json.dumps({"type": "ask", "query": ""}),
                json.dumps({"type": "ask", "query": "   "}),
                json.dumps({"type": "ask", "query": 5})]:
        try:
            protocol.decode_ask(bad)
        except ValueError:
            continue
        raise AssertionError(f"should have rejected: {bad!r}")


def test_decode_ask_caps_query_length():
    # The query goes into a model prompt. An unbounded one from a browser is a
    # latency problem and the obvious place to try to talk past the system
    # prompt.
    long = json.dumps({"type": "ask", "query": "x" * (protocol.MAX_QUERY_CHARS + 1)})
    try:
        protocol.decode_ask(long)
    except ValueError as exc:
        assert str(protocol.MAX_QUERY_CHARS) in str(exc)
    else:
        raise AssertionError("expected the length cap to reject this")


def test_missing_id_is_allowed():
    rid, query = protocol.decode_ask(json.dumps({"type": "ask", "query": "hi"}))
    assert rid is None and query == "hi"


def test_error_message_shape():
    msg = protocol.error_message(None, "not valid JSON")
    assert msg["type"] == "error" and msg["message"] == "not valid JSON"
