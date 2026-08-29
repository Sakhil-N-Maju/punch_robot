"""Tests for protocol.py's message builders and encoding."""

import json

import protocol


def test_hello_message():
    msg = protocol.hello_message()
    assert msg == {"type": "hello", "service": "punch-greetingd", "version": protocol.PROTOCOL_VERSION}


def test_presence_message_coerces_bools():
    # analyzing/face_detected come in as GreetingDecider's python bools
    # already, but this is the wire boundary -- worth locking down that a
    # truthy/falsy non-bool (e.g. from a hand-rolled test payload) doesn't
    # leak a non-JSON-bool onto the wire.
    msg = protocol.presence_message(1, 0, "center")
    assert msg == {"type": "presence", "analyzing": True, "face_detected": False, "position": "center"}


def test_presence_message_null_position():
    msg = protocol.presence_message(False, False, None)
    assert msg["position"] is None


def test_greet_message_known():
    msg = protocol.greet_message("known", "Dr. Sarika S")
    assert msg == {"type": "greet", "status": "known", "name": "Dr. Sarika S"}


def test_greet_message_anonymous():
    msg = protocol.greet_message("anonymous", None)
    assert msg == {"type": "greet", "status": "anonymous", "name": None}


def test_error_message():
    msg = protocol.error_message("boom")
    assert msg == {"type": "error", "message": "boom"}


def test_encode_round_trips_through_json():
    msg = protocol.greet_message("known", "Dr. Sarika S")
    assert json.loads(protocol.encode(msg)) == msg
