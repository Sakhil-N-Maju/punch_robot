"""The punch-ragd <-> kiosk WebSocket wire protocol.

One JSON object per text frame, always with a "type" key, kept in one place so
the browser hook and this service cannot drift -- same reasoning as
Speech/protocol.py and Kiosk/greetingd/protocol.py, and the tests assert
against these constants.

Unlike punch-greetingd (a one-way broadcast), this service is
request/response: the kiosk asks a question and waits for one answer. Each
request carries a client-chosen ``id`` echoed back on the reply, because the
kiosk may let a visitor type a second question while the first is still
generating -- on AXON a small-model reply is expected to take seconds, not
milliseconds, and a reply that arrives after the visitor has moved on must be
discardable by id rather than shown.

    client -> server
    {"type": "ask", "id": "<client id>", "query": "..."}
        A visitor's question. The server answers exactly once per ask.

    server -> client
    {"type": "hello", "service": "punch-ragd", "version": PROTOCOL_VERSION,
     "ready": bool, "llm_enabled": bool}
        Sent once on connect. `ready` is false when the index failed to load;
        the kiosk should then simply not use this service, and its rule engine
        keeps working untouched -- see ragClient.js.

    {"type": "answer", "id": "<echoed>", "reply": "...", "grounded": bool,
     "sources": ["Title (source)", ...]}
        `grounded` is TRUE only when a model produced this reply AND it passed
        every check in guards.py. It is FALSE for every refusal, including the
        ones where `reply` is the ordinary fallback sentence. The kiosk uses it
        to decide whether to show the sources line -- it must never be used to
        decide whether to show the reply, which is always safe to show.

    {"type": "error", "id": "<echoed>", "message": "..."}
        Malformed request only. A failure inside the pipeline is NOT an error
        frame: it is an ordinary `answer` with grounded=false and the fallback
        sentence, because that is what the visitor should see. Only the kiosk
        developer ever sees this type.

Deliberately absent: any streaming/partial-token message. Tokens cannot be
shown to a visitor before guards.py has seen the whole answer -- streaming
would put an unverified number on the screen and then take it back.
"""

import json

PROTOCOL_VERSION = "1"
SERVICE_NAME = "punch-ragd"

ASK = "ask"
HELLO = "hello"
ANSWER = "answer"
ERROR = "error"
# Optional: one checked sentence of an answer still being written. Sent only
# to a client that asked with "stream": true; the "answer" frame still follows
# with the whole reply.
CHUNK = "chunk"

MAX_QUERY_CHARS = 400
MAX_HISTORY_TURNS = 6


def hello_message(ready, llm_enabled):
    return {"type": HELLO, "service": SERVICE_NAME, "version": PROTOCOL_VERSION,
            "ready": bool(ready), "llm_enabled": bool(llm_enabled)}


def answer_message(request_id, reply, grounded, sources):
    return {"type": ANSWER, "id": request_id, "reply": reply,
            "grounded": bool(grounded), "sources": list(sources or [])}


def error_message(request_id, message):
    return {"type": ERROR, "id": request_id, "message": message}


def encode(message):
    return json.dumps(message)


def decode_ask(raw):
    """Parse one client frame into (request_id, query).

    Raises ValueError with a message safe to hand back in an error frame.
    Validating here rather than in server.py keeps the wire contract testable
    without a running WebSocket -- and the length cap matters: the query goes
    into a model prompt, and an unbounded one from a browser is both a latency
    problem and the obvious place to try to talk past the system prompt.
    """
    try:
        msg = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        raise ValueError("not valid JSON")
    if not isinstance(msg, dict):
        raise ValueError("expected a JSON object")
    if msg.get("type") != ASK:
        raise ValueError(f"unsupported type {msg.get('type')!r}")
    request_id = msg.get("id")
    if request_id is not None and not isinstance(request_id, (str, int)):
        raise ValueError("id must be a string or number")
    query = msg.get("query")
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be a non-empty string")
    if len(query) > MAX_QUERY_CHARS:
        raise ValueError(f"query longer than {MAX_QUERY_CHARS} characters")
    return request_id, query.strip()


def chunk_message(request_id, text):
    return {"type": CHUNK, "id": request_id, "text": text}


def decode_options(raw):
    """(stream, history) from an ask frame that decode_ask already accepted.

    History is what was on screen, oldest first: [{"role": "user"|"assistant",
    "text": ...}]. Anything malformed is dropped rather than rejected, and both
    the number of turns and their length are capped.
    """
    msg = json.loads(raw)
    history = []
    turns = msg.get("history")
    for turn in turns if isinstance(turns, list) else []:
        if (isinstance(turn, dict) and turn.get("role") in ("user", "assistant")
                and isinstance(turn.get("text"), str) and turn["text"].strip()):
            history.append({"role": turn["role"],
                            "text": turn["text"].strip()[:MAX_QUERY_CHARS]})
    return msg.get("stream") is True, history[-MAX_HISTORY_TURNS:]
