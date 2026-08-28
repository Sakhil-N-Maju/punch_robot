"""Tests for protocol.py's wire-format parsing/building."""

import json

import protocol


def test_hello_message_shape():
    msg = protocol.hello_message()
    assert msg["type"] == protocol.HELLO
    assert msg["service"] == "punch-speechd"
    assert msg["version"] == protocol.PROTOCOL_VERSION


def test_encode_roundtrips_through_json():
    msg = protocol.transcript_message("what is the admission process")
    assert json.loads(protocol.encode(msg)) == msg


def test_parse_start_listening():
    msg = protocol.parse_client_message('{"type": "start_listening"}')
    assert msg["type"] == protocol.START_LISTENING


def test_parse_speak_requires_text():
    msg = protocol.parse_client_message('{"type": "speak", "text": "hello"}')
    assert msg["text"] == "hello"

    for bad in ('{"type": "speak"}', '{"type": "speak", "text": ""}', '{"type": "speak", "text": "   "}'):
        try:
            protocol.parse_client_message(bad)
            raise AssertionError(f"expected ProtocolError for {bad!r}")
        except protocol.ProtocolError:
            pass


def test_parse_rejects_garbage():
    for bad in ("not json", "42", '{"no_type": true}', '{"type": "delete_everything"}', "[]"):
        try:
            protocol.parse_client_message(bad)
            raise AssertionError(f"expected ProtocolError for {bad!r}")
        except protocol.ProtocolError:
            pass


def test_simple_and_error_messages():
    assert protocol.simple(protocol.LISTENING_STARTED) == {"type": protocol.LISTENING_STARTED}
    err = protocol.error_message("boom")
    assert err == {"type": protocol.ERROR, "message": "boom"}
