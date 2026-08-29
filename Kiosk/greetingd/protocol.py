"""The punch-greetingd <-> kiosk WebSocket wire protocol.

One JSON object per WebSocket text frame, always with a "type" key. Kept in
one place (not scattered as string literals through server.py) so the
kiosk-side hook and this service can't silently drift apart -- same
reasoning as Speech/protocol.py, and tests assert against these same
constants.

Server (punch-greetingd) -> client (kiosk browser). There are no client ->
server messages in v1: greetingd is a one-way broadcast of Emotion/'s face
signal, not a per-connection session like punch-speechd (no mic to
arbitrate, nothing for the browser to request). Any incoming client frame
is ignored rather than erroring -- see server.py -- so a future
client-initiated message type is backwards compatible without bumping
PROTOCOL_VERSION.

    {"type": "hello", "service": "punch-greetingd", "version": PROTOCOL_VERSION}
        Sent once, immediately on connect. Same purpose as
        Speech/protocol.py's hello: lets the browser-side hook tell a real
        punch-greetingd apart from "something answered on port 8766" -- see
        useFaceGreeting.js.

    {"type": "presence", "analyzing": bool, "face_detected": bool,
     "position": "left"|"center"|"right"|null}
        Sent once right after hello, and again on every meaningful change
        (see face_client.GreetingDecider). Drives the kiosk's camera-active
        indicator -- Emotion/README.md: "The analyzing flag in the payload
        exists so the kiosk UI can show a camera-active indicator too."
        analyzing=false, face_detected=false, position=null is also what
        greetingd sends on upstream staleness (Emotion/README.md consumer
        rule 1) -- the kiosk does not need to (and cannot) tell "no face
        right now" apart from "Emotion/ is unreachable right now"; both
        mean "no camera-driven UI right now".

    {"type": "greet", "status": "known"|"anonymous", "name": str|null}
        Fired once per visitor, on greetingd's own rising edge (Emotion/
        README.md consumer rule 4: a new track_id, or a face_detected
        False->True gap -- see face_client.py). "known" carries a name
        (upstream identity.status == "known", consumer rule 2). Every other
        upstream identity.status (unknown/disabled/unavailable) collapses to
        "anonymous" here -- Kiosk/ has no separate UI for "we don't
        recognise you" vs. "recognition is switched off"; both get the same
        warm, anonymous greeting. Upstream "pending" produces no greet
        event at all yet (rule 2: still deciding, say nothing).

    {"type": "error", "message": "..."}
        Reserved for parity with Speech/protocol.py's error message; not
        currently sent by anything in this service (there is no client
        request that can fail). Kept so the kiosk-side hook's message
        switch has one fewer surprise if a future revision adds one.

Nothing here ever carries `gaze`: gaze is Animation/'s concern (the face
LCD's eye-tracking target), not Kiosk/'s -- see Architecture/
ARCHITECTURE.md's data-flow diagram. Dropping the field at the bridge
rather than forwarding it unused keeps this protocol an honest description
of what Kiosk/ actually consumes.
"""

import json

PROTOCOL_VERSION = "1"
SERVICE_NAME = "punch-greetingd"

# Message types
HELLO = "hello"
PRESENCE = "presence"
GREET = "greet"
ERROR = "error"


def hello_message():
    return {"type": HELLO, "service": SERVICE_NAME, "version": PROTOCOL_VERSION}


def presence_message(analyzing, face_detected, position):
    return {"type": PRESENCE, "analyzing": bool(analyzing),
            "face_detected": bool(face_detected), "position": position}


def greet_message(status, name):
    return {"type": GREET, "status": status, "name": name}


def error_message(message):
    return {"type": ERROR, "message": message}


def encode(message):
    return json.dumps(message)
