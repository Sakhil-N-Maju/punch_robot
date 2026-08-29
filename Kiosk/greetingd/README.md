# Kiosk/greetingd — Emotion/'s face signal, bridged into the kiosk browser

Bridges `Emotion/`'s ZMQ face-detection/recognition output (payload v3,
`Emotion/README.md` "Output interface") into the kiosk browser
(`punch-kiosk/`) over a localhost WebSocket, so a visitor standing in front
of the robot gets a personalised greeting and the kiosk can show a
camera-active indicator. Implements the design flagged as missing in
`Emotion/README.md`: *"Nothing consumes this yet -- Animation/ and Kiosk/
have not been built against it."* This is the Kiosk/ half of that; see
`Architecture/ARCHITECTURE.md` §4 for how it fits the whole data flow
(Animation/'s half -- driving the face LCD's eyes from `gaze` -- is
separate and not built here).

Same shape as `Speech/`'s `punch-speechd`: a small, independently
deployable Python/systemd bridge service, plus a React hook on the kiosk
side. The three-way split (`Emotion/`, `Speech/`, this) is deliberate --
see "Design decisions" below.

## Contents

- Quick start
- Protocol reference
- Configuration reference
- Testing
- What could not be verified here
- Design decisions and why
- Files

## Quick start

No board, no camera, no running Emotion/ instance -- proves the wiring
works end to end:

```
cd Kiosk/greetingd
pip install -r requirements.txt   # pyzmq + websockets, both needed even for --mock
python3 greetingd.py --mock       # listens on ws://127.0.0.1:8766, plays a scripted demo visitor
```

Then, in another terminal, point a kiosk dev build at it (`npm run dev` in
`punch-kiosk/`) and watch the Home screen: within a few seconds a
"Dr. Sarika S" personalised greeting should appear, then clear, matching
the demo sequence in `server.mock_message_source`.

Run the test suite (no zmq/websockets/board needed for any of it):

```
python3 tests/run_all.py
```

Against a real `Emotion/` instance:

```
pip install -r requirements.txt
python3 greetingd.py
# GREETING_ZMQ_ENDPOINT=tcp://<axon-hostname>:5556 python3 greetingd.py
#   if this runs on a different board than emotion_service.py
```

## Protocol reference

Full wire format, message-by-message, is documented in `protocol.py`'s
module docstring (kept there, not duplicated here, so the two can't drift).
Summary:

- One WebSocket per kiosk browser tab; all connected tabs get the same
  broadcast (unlike `punch-speechd`, there's no exclusive resource to
  arbitrate here -- see "Design decisions").
- Server sends `hello` once on connect, then `presence` (camera-active +
  face-detected + coarse position) on every meaningful change, and `greet`
  once per visitor (debounced server-side, not per-tab).
- No client -> server messages in v1.

## Configuration reference

All via environment variables, `GREETING_*` prefix -- see `config.py`.

| Variable | Default | Meaning |
|---|---|---|
| `GREETING_ZMQ_ENDPOINT` | `tcp://127.0.0.1:5556` | Where `Emotion/publisher.py` is bound. Override for a cross-board deployment. |
| `GREETING_STALENESS_S` | `2.0` | Matches `Emotion/README.md` consumer rule 1 exactly -- change both together if you change this. |
| `GREETING_WS_HOST` | `127.0.0.1` | Localhost only, matches `punch-speechd`'s posture. |
| `GREETING_WS_PORT` | `8766` | One above `punch-speechd`'s `8765`. |
| `GREETING_WATCHDOG_INTERVAL_S` | `5.0` | systemd watchdog pet interval; keep below `WatchdogSec/2` in `punch-greetingd.service`. |

## Testing

```
python3 tests/run_all.py
```

23 tests, all pure logic -- `face_client.GreetingDecider` (all four consumer
rules from `Emotion/README.md`, including edge cases: known-without-a-name,
pending-then-resolves, a `face_detected:false` gap re-arming the same
`track_id`, staleness) and `protocol.py`'s message builders/encoding.
Neither `zmq` nor `websockets` is imported at module scope in either file
under test, so this suite needs neither installed. `server.py` itself has
no dedicated unit tests -- see its module docstring for why: its only
non-trivial logic is a thin dispatch wrapper around `GreetingDecider`,
already covered here.

Manually verified end to end during development (not part of the automated
suite): `python3 greetingd.py --mock` plus a scripted `websockets` client
connecting mid-sequence -- confirmed presence-on-change (not per-frame),
the pending-then-known transition emitting exactly one `greet`, and
staleness firing a `face_detected:false` presence after the demo sequence
goes quiet.

## What could not be verified here

- **A real `Emotion/` instance.** Everything here is proven against
  `--mock`'s scripted sequence, never against `emotion_service.py` actually
  running (which itself is "Built, in `Emotion/`; unverified without the
  board" per `Emotion/README.md`). The ZMQ wire format is a contract
  (payload v3), not something this service's own tests can independently
  confirm Emotion/ actually sends.
- **Real visitor timing/UX.** Whether a `~2s` staleness window and
  server-side debounce feel right in the hall (does a visitor who steps out
  of frame for a second and back get re-greeted awkwardly, or does the same
  gap feel natural?) needs a real camera and real foot traffic to judge.
- **Multiple simultaneous kiosk connections in practice.** The fan-out
  broadcast is unit-untested beyond "it's a set of websockets" -- there is
  exactly one kiosk browser in the real deployment, so this only matters
  for dev tooling (a second tab watching the feed alongside the kiosk).
- **Cross-board latency**, if Kiosk/ ends up running on a different board
  than `Emotion/` (`GREETING_ZMQ_ENDPOINT` pointed over the LAN rather than
  localhost) -- `Architecture/ARCHITECTURE.md` §8 item 3/4 territory, not
  decided yet.

## Design decisions and why

**Why a separate bridge service instead of extending `punch-speechd`, or
having the kiosk browser subscribe to ZMQ directly?**
Browsers cannot open raw ZMQ sockets, so *some* WebSocket bridge is
required either way. Folding this into `punch-speechd` would couple two
unrelated concerns (voice I/O vs. presence/greeting) behind one process and
one port, and `Speech/notes.md`'s own "Design decisions" section is
explicit that `Emotion/` and `Speech/` are independently deployable on
purpose -- adding a third small, independent service continues that
pattern rather than breaking it for convenience.

**Why debounce/staleness server-side (in `GreetingDecider`) rather than in
the kiosk's React hook, the way `useSpeechRecognition.js` handles its own
reconnect state?**
`useSpeechRecognition.js`'s state is inherently per-tab (each tab owns its
own mic session). A greeting is not: it's about the visitor standing in
front of the robot, not about any one browser tab watching. Deciding once,
centrally, is what makes "a kiosk page reload doesn't re-greet the same
visitor" true by construction instead of by convention every consumer has
to remember.

**Why fan-out to every connected client instead of `punch-speechd`'s
"one connection at a time, newer supersedes older" model?**
`SpeechServer` supersedes because there's a real exclusive resource (one
physical microphone) two sessions could otherwise fight over.
`GreetingBridge` has no such resource -- it's a read-only broadcast of
Emotion/'s state -- so there's nothing to arbitrate and no reason to
disconnect a second listener.

**Why does `greet` collapse `unknown`/`disabled`/`unavailable` (and any
unrecognised status) into one `"anonymous"` value instead of forwarding
`identity.status` verbatim?**
Kiosk/ has exactly one thing to do differently based on identity: say a
name, or don't. `Emotion/README.md`'s own consumer rule 2 groups those
three statuses together for exactly this reason ("greet warmly and
anonymously"). Forwarding the raw status would tempt a future kiosk change
to treat `"unavailable"` differently from `"unknown"`, which is the
"treating an unrecognised face as a near-match" failure class
`Emotion/README.md`'s "Consent policy" section is built to prevent, just
one layer further downstream. Failing an unrecognised/missing status open
to `"anonymous"` (rather than silently never greeting) follows the same
logic: a malformed frame should degrade to "greet warmly, generically", not
"say nothing forever".

**Why is `gaze` dropped at this bridge instead of forwarded (even if
unused today)?**
Two reasons. First, it keeps this protocol an honest description of what
Kiosk/ actually consumes -- Emotion/README.md's consumer rule 3 makes clear
`gaze` wants an unsmoothed 60fps render-loop Lerp, which is a face-LCD
animation concern (`Animation/`), not a kiosk-UI concern; a Home-screen
greeting has no eyes to move. Second, forwarding it "just in case" would
be scope creep this service doesn't need: `Animation/` isn't built yet
either, and when it is, it almost certainly runs on the same board as
`Emotion/` and can subscribe to the ZMQ topic directly (as
`Emotion/examples/consumer_example.py` already demonstrates) rather than
through a kiosk-specific WebSocket bridge.

**Why `zmq.asyncio` instead of a background thread the way
`Speech/ws_server.py` uses a `ThreadPoolExecutor`?**
`Speech/ws_server.py` needs a thread because `sounddevice`/`vosk`/`piper`
are blocking C libraries with no asyncio API. `pyzmq` ships a native
asyncio socket (`zmq.asyncio.Socket`), so there's no blocking call to push
off the event loop here -- using a thread anyway would just be extra
complexity for nothing.

## Files

| File | Purpose |
|---|---|
| `config.py` | `GREETING_*` env-driven config, same pattern as `Emotion/config.py`/`Speech/config.py`. |
| `protocol.py` | Wire format -- message types, builders, JSON encode. No client->server messages in v1. |
| `face_client.py` | `GreetingDecider` -- the four consumer rules, pure logic, no transport imports. |
| `server.py` | `GreetingBridge` (fan-out broadcast) + `zmq_message_source`/`mock_message_source`. |
| `sdnotify.py` | systemd `sd_notify`, duplicated from `Emotion/`/`Speech/` on purpose -- see their docstrings. |
| `greetingd.py` | Entrypoint: wires config, source (real or `--mock`), the WebSocket server, and the watchdog together. |
| `punch-greetingd.service` | systemd unit. `Wants=`, not `Requires=`, `emotion.service` -- see the unit file's own comments. |
| `tests/` | 23 tests, pure logic, no board/zmq/websockets needed to run them. |
