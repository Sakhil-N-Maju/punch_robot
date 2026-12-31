"""The punch-speechd <-> kiosk WebSocket wire protocol.

One JSON object per WebSocket text frame, always with a "type" key. Kept in
one place (not scattered as string literals through ws_server.py/session.py)
so the kiosk-side hook and this service can't silently drift apart, and so
tests can assert against the same constants the server sends.

Client (kiosk browser) -> server:
    {"type": "start_listening"}        begin one push-to-talk capture
    {"type": "stop_listening"}         cancel an in-progress capture early
    {"type": "speak", "text": "..."}   synthesize + play text through the
                                        robot speaker (half-duplex: refused
                                        while a capture is in progress)
    {"type": "prepare", "text": "..."} make the audio now, play nothing; add
                                      "background": true if nobody is waiting
    {"type": "stop_speaking"}          cut off the current "speak"; it still
                                        ends with speaking_finished

Server -> client:
    {"type": "hello", "service": "punch-speechd", "version": PROTOCOL_VERSION}
        Sent once, immediately on connect. Lets the browser-side hook tell a
        real punch-speechd apart from "something answered on port 8765" —
        see useSpeechRecognition.js.
    {"type": "listening_started"}
    {"type": "listening_stopped"}
        VAD detected end-of-utterance, the speech timeout elapsed with no
        speech, max_utterance_s was hit, or stop_listening was received.
        Always followed by (or preceded immediately by) a "transcript"
        message except when stop_listening cancelled before any transcript
        was produced.
    {"type": "transcript", "text": "..."}
        Final transcript. "" (empty string) means nothing was understood —
        the kiosk hook must NOT call sendMessage() for an empty transcript;
        chatEngine's own fallback is not meant to be reached this way.
    {"type": "speaking_started"}
    {"type": "speaking_finished"}
    {"type": "error", "message": "..."}
        Something recoverable went wrong (e.g. start_listening while mic
        already busy, or while TTS is speaking). The session stays open.
"""

import json

PROTOCOL_VERSION = "1"
SERVICE_NAME = "punch-speechd"

# Message types
HELLO = "hello"
START_LISTENING = "start_listening"
STOP_LISTENING = "stop_listening"
LISTENING_STARTED = "listening_started"
LISTENING_STOPPED = "listening_stopped"
TRANSCRIPT = "transcript"
SPEAK = "speak"
STOP_SPEAKING = "stop_speaking"
PREPARE = "prepare"
SPEAKING_STARTED = "speaking_started"
SPEAKING_FINISHED = "speaking_finished"
ERROR = "error"

_KNOWN_CLIENT_TYPES = {START_LISTENING, STOP_LISTENING, SPEAK, STOP_SPEAKING, PREPARE}


def hello_message():
    return {"type": HELLO, "service": SERVICE_NAME, "version": PROTOCOL_VERSION}


def transcript_message(text):
    return {"type": TRANSCRIPT, "text": text}


def error_message(message):
    return {"type": ERROR, "message": message}


def simple(type_name):
    return {"type": type_name}


def encode(message):
    return json.dumps(message)


class ProtocolError(ValueError):
    pass


def parse_client_message(raw):
    """Parse and validate one raw text frame from the kiosk browser.

    Raises ProtocolError with a human-readable reason on anything malformed
    or unrecognized, so the caller can send back an `error` message instead
    of crashing the connection on a stray/garbled frame.
    """
    try:
        msg = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as exc:
        raise ProtocolError(f"invalid JSON: {exc}") from exc
    if not isinstance(msg, dict) or "type" not in msg:
        raise ProtocolError("message missing \"type\"")
    if msg["type"] not in _KNOWN_CLIENT_TYPES:
        raise ProtocolError(f"unknown message type {msg['type']!r}")
    if msg["type"] in (SPEAK, PREPARE):
        if not isinstance(msg.get("text"), str) or not msg["text"].strip():
            raise ProtocolError("\"speak\" requires a non-empty \"text\" string")
    return msg
