# Speech/ — punch-speechd: STT + TTS bridge between the mic/speaker and the kiosk

Implements the voice pipeline designed in `notes.md` (2026-07-08 entry):
push-to-talk speech recognition (Vosk) and text-to-speech (Piper), bridged
into the existing rule-based `chatEngine.js` over a localhost WebSocket, so
a spoken question and a typed question get byte-identical answers. No
parallel voice assistant, no LLM, nothing that changes what Punch can say.

## Contents

- Quick start (mock, then real deps)
- Protocol reference
- Board setup from scratch
- Configuration reference
- Grammar word list (and why it's off by default)
- Testing
- Troubleshooting
- What could not be verified here
- Design decisions and why
- Files

## Quick start

No hardware, no models -- proves the wiring works:

```
cd Speech
pip install websockets          # the only dependency --mock actually needs
python3 speechd.py --mock       # listens on ws://127.0.0.1:8765
```

Then, in another terminal, point a kiosk dev build at it (`npm run dev` in
`punch-kiosk/`) and open the chat -- the mic button should appear (backend
picked up as "local", confirmed by the hello handshake, see "Protocol
reference"). `--mock` transcribes silence as `""` (there's no real mic), so
you won't get a real transcript this way, but you can exercise `speak()` by
watching the kiosk request an anonymous voice-initiated reply, or by
running `tests/test_ws_server.py`'s scenarios directly.

Run the test suite (no hardware needed for any of it):

```
pip install websockets          # tests/test_ws_server.py needs a real socket
python3 tests/run_all.py
```

Real backends, on the board:

```
pip install -r requirements.txt
# vosk-model-small-en-in: download and extract to /opt/punch/models/vosk-model-small-en-in
#   https://alphacephei.com/vosk/models -> "vosk-model-small-en-in-0.4" (or newer)
# piper + a voice model:
pip install piper-tts
#   download e.g. en_GB-alan-low.onnx + .onnx.json to /opt/punch/models/piper/
python3 speechd.py
```

`tools/mic_check.py` exercises the real mic/speaker directly (no kiosk, no
WebSocket) -- see "What could not be verified here" for exactly which
checks still need to run there.

## The Indian English voice

`SPEECH_TTS_BACKEND=goonj` uses goonj-1-82M (Apache 2.0, a Kokoro fine-tune by
BH-Builds), voice `en_priya`, chosen on 29 December 2026 after listening tests.

- **Model folder** (`SPEECH_GOONJ_DIR`): `goonj.onnx`, `en_priya.bin`,
  `config.json`. Not in git. Make them with `tools/convert_goonj.py`.
- **Names** are written as sounds in `pronunciations.py`. Add a name there when
  the voice says it wrongly, then listen to it in a full sentence.
- **If it cannot start**, the service logs why and uses Kokoro.
- **Measured** on a 2-core cloud PC, not on the board: about 560 MB for the
  voice's process, and a 4 second sentence made in about 1.4 seconds.

## Running it with the kiosk, and keeping it quick

`npm run dev` in `punch_kiosk` starts this service too (`speechPlugin.js`), if
the models are in `punch_models` in the home folder. `PUNCH_SPEECH=0` turns
that off. The page uses the browser's voice until the service has loaded, then
switches by itself.

With the goonj voice the next sentence is made while one is playing, a long
first sentence is cut at a comma, and the kiosk sends `prepare` for answers it
already knows. Audio is kept in the cache folder, so a repeated answer starts
at once. The service logs `first sound after N s` for each reply.

## Protocol reference

One JSON object per WebSocket text frame; the full reference (every message
type, when each is sent, what an empty transcript means) lives as the
module docstring in `protocol.py` -- read that first, this is the short
version:

```
kiosk                                  punch-speechd
  │  connect ws://localhost:8765            │
  │ <──────────────────── hello ────────────┤  service="punch-speechd" -- the
  │                                          │  kiosk hook (useSpeechRecognition.js)
  │                                          │  waits for this before trusting
  │                                          │  anything else on port 8765 is real
  │
  │  visitor presses the mic button
  ├─── start_listening ─────────────────────>│
  │ <──────────── listening_started ─────────┤
  │                     (mic capture + VAD + Vosk, on a background thread)
  │ <──────────── listening_stopped ─────────┤
  │ <──────────── transcript {text} ─────────┤  "" if nothing was understood
  │
  │  chatEngine.getResponse(transcript) computes the reply, kiosk-side
  ├─── speak {text: reply} ─────────────────>│  only if this Q started by voice
  │ <──────────── speaking_started ──────────┤
  │                          (Piper synth + playback, mic implicitly muted:
  │                           see session.py docstring for why no separate
  │                           mute flag is needed)
  │ <──────────── speaking_finished ─────────┤
```

`stop_listening` cancels a capture early (visitor let go of the mic button,
or navigated away); whatever was captured up to that point is still
best-effort transcribed rather than discarded -- see `session.py`. A
`start_listening` or `speak` sent while the session is already busy gets
back `{"type": "error", "message": "already busy"}` instead of being
queued -- there's exactly one visitor at the kiosk at a time, and queuing
voice actions would just mean answering a question nobody's still asking.

## Board setup from scratch

Not yet run for real -- see "What could not be verified here". The
intended sequence:

```
# 1. Python venv (matches Emotion/'s convention)
python3 -m venv /opt/punch/venv --system-site-packages
/opt/punch/venv/bin/pip install -r requirements.txt

# 2. STT model
mkdir -p /opt/punch/models
cd /opt/punch/models
curl -LO https://alphacephei.com/vosk/models/vosk-model-small-en-in-0.4.zip
unzip vosk-model-small-en-in-0.4.zip && mv vosk-model-small-en-in-0.4 vosk-model-small-en-in

# 3. TTS voice
/opt/punch/venv/bin/pip install piper-tts
mkdir -p /opt/punch/models/piper
# download en_GB-alan-low.onnx + .onnx.json (or your preferred voice) from
# the Piper project's voice releases into that folder

# 4. Deploy
sudo mkdir -p /opt/punch/Speech
sudo cp *.py data/grammar_words.json /opt/punch/Speech/
sudo cp punch-speechd.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now punch-speechd
systemctl status punch-speechd     # Type=notify -- "active (running)" means
                                    # the WebSocket server is actually up,
                                    # not just that the process started
```

Mic/speaker device selection (`SPEECH_INPUT_DEVICE` / `SPEECH_OUTPUT_DEVICE`,
see "Configuration reference") isn't set to anything specific here because
no USB mic/speaker has been purchased yet -- Hardware/ needs to source
those first (Speech/notes.md "Hardware needed").

## Configuration reference

Every `SPEECH_*` environment variable `config.py` reads, with defaults:

| Variable | Default | Meaning |
|---|---|---|
| `SPEECH_WS_HOST` | `127.0.0.1` | WebSocket bind address -- localhost only, on purpose (see notes.md "Interaction model": this never needs to be reachable off-board) |
| `SPEECH_WS_PORT` | `8765` | Must match `SPEECHD_URL` in `useSpeechRecognition.js` |
| `SPEECH_SAMPLE_RATE` | `16000` | Vosk's small models expect 16kHz mono |
| `SPEECH_FRAME_MS` | `30` | webrtcvad only accepts 10/20/30 |
| `SPEECH_INPUT_DEVICE` / `SPEECH_OUTPUT_DEVICE` | `""` (system default) | sounddevice device name/index, once a mic/speaker exist to name |
| `SPEECH_VAD_AGGRESSIVENESS` | `2` | 0-3, webrtcvad's own scale |
| `SPEECH_VAD_SILENCE_HANGOVER_MS` | `500` | How much silence after speech means "done talking" -- notes.md's latency budget assumption |
| `SPEECH_VAD_SPEECH_TIMEOUT_MS` | `6000` | Give up if nobody says anything after pressing the mic button |
| `SPEECH_MAX_UTTERANCE_S` | `12.0` | Hard cap regardless of VAD |
| `SPEECH_STT_BACKEND` | `vosk` | `vosk` or `mock` (see `speechd.py --mock`) |
| `SPEECH_STT_MODEL_PATH` | `/opt/punch/models/vosk-model-small-en-in` | |
| `SPEECH_STT_GRAMMAR_ENABLED` | `false` | See "Grammar word list" below -- deliberately off |
| `SPEECH_STT_GRAMMAR_PATH` | `data/grammar_words.json` | |
| `SPEECH_TTS_BACKEND` | `piper` | `piper` or `mock` |
| `SPEECH_TTS_BINARY` | `piper` | Resolved via `$PATH` |
| `SPEECH_TTS_MODEL_PATH` | `/opt/punch/models/piper/en_GB-alan-low.onnx` | No Indian-English voice exists yet, see notes.md |
| `SPEECH_TTS_CONFIG_PATH` | `""` (`<model>.json`) | |
| `SPEECH_WATCHDOG_INTERVAL_S` | `5.0` | systemd watchdog pet interval, see `speechd.py`'s `_watchdog_loop` |

## Grammar word list

`tools/extract_grammar.py` regenerates `data/grammar_words.json` (checked
in, 837 words as of this writing) from every quoted string literal in
`chatEngine.js`/`asietContent.js`. It exists because notes.md's original
design proposed feeding chatEngine's keyword vocabulary to Vosk as a
constrained grammar to fix proper-noun mis-transcription ("ASIET",
"Kalady", HOD surnames).

**That word list is intentionally not wired into the main recognizer** —
`SPEECH_STT_GRAMMAR_ENABLED` defaults to `false`. Vosk's grammar mode
doesn't *bias* recognition toward a word list, it *restricts* decoding to
only sequences drawn from it. Turning it on for open-ended visitor
questions ("what are the hostel fees for the CSE department") would mean
only the content words ("hostel", "fees", "cse", "department") stand a
chance of being recognized at all — "what", "are", "the", "for" aren't in
the list. That's a correct tool for a closed-vocabulary prompt (a future
yes/no confirmation, say) and a broken one for free dictation. This is a
deliberate deviation from the original design note, not an oversight — see
"Design decisions" below. Proper-noun mis-transcription is instead left to
chatEngine's own keyword matching (which only needs a handful of words in a
sentence right, not the whole sentence) and its FALLBACK response for
anything that doesn't match.

Regenerate after editing kiosk content:

```
python3 tools/extract_grammar.py            # writes data/grammar_words.json
python3 tools/extract_grammar.py --check     # exit 1 if it's stale, don't write
```

## Testing

```
pip install websockets
python3 tests/run_all.py
```

33 tests, all pure-logic or Mock-backend -- no mic, speaker, Vosk model, or
Piper binary needed for any of them (see `tests/run_all.py`'s docstring).
`webrtcvad`, `sounddevice`, and `vosk` are exercised only through their real
classes' *import* path in a couple of places (`stt.py`'s `VoskRecognizer`,
`audio_io.py`'s `MicStream`/`play_pcm16`) -- those classes are never
instantiated in the test suite, only `MockRecognizer`/`MockMic`/`MockTTS`
are, so an environment without those three packages installed still runs
every test.

## Troubleshooting the silent failures

- **Mic button never appears on the kiosk.** Either punch-speechd isn't
  running (check `systemctl status punch-speechd`), or the browser's own
  Web Speech API fallback also isn't available (expected on the actual
  robot's Chromium -- see notes.md "Why not the Web Speech API alone").
  Check the browser console for `[punch-speechd]` warnings.
- **Mic button appears, then disappears mid-session.** The WebSocket
  dropped (service crashed/restarted) -- `useSpeechRecognition.js`
  reconnects with backoff automatically; it should reappear within ~2-14s
  if the service comes back (`Restart=always` in the unit file).
- **`already busy` errors.** Two `start_listening`/`speak` calls landed
  while a previous one was still running -- shouldn't happen from the
  kiosk UI itself (the mic button is disabled while `speaking`, see
  `ChatFrame.jsx`), but a stale browser tab left open elsewhere talking to
  the same service would cause this. Only one connection is serviced at a
  time (`ws_server.SpeechServer`); a new one closes the old.
- **Empty transcript every time.** Either the visitor genuinely didn't say
  anything before `SPEECH_VAD_SPEECH_TIMEOUT_MS` elapsed, or the mic/VAD
  aggressiveness needs tuning (`SPEECH_VAD_AGGRESSIVENESS`) -- both need
  real hardware to diagnose, see below.
- **`piper binary not found`.** `SPEECH_TTS_BINARY` doesn't resolve --
  either install `piper-tts` (gives a `piper` console script) or set the
  env var to wherever the standalone binary lives.

## What could not be verified here

No camera-adjacent hardware exists for Emotion/, and the same is true here,
one level further back: **no mic and no speaker have been purchased**
(Architecture/ARCHITECTURE.md §8, Speech/notes.md "Hardware needed" — still
untouched in Budget/ledger.md). Every item below needs real hardware and
cannot be simulated by this test suite or `--mock`:

1. Whether `SPEECH_VAD_AGGRESSIVENESS=2` is actually a good default for the
   hall's real ambient noise (foot traffic, other conversations, HVAC).
   `tools/mic_check.py listen` with a few different values is the way to
   tune it once a mic exists.
2. Real end-to-end latency (visitor stops talking -> robot starts
   responding). notes.md's ~1-1.5s estimate is unverified; `mic_check.py`
   prints elapsed time for both `listen` and `speak` to measure it.
3. Vosk `vosk-model-small-en-in`'s actual accuracy on ASIET-specific proper
   nouns ("ASIET", "Kalady", HOD surnames) in a noisy hall — the whole
   reason the grammar word list exists as an option, even though it isn't
   wired in by default (see "Grammar word list").
4. Piper voice quality and time-to-first-audio on AXON's/the kiosk board's
   actual CPU — notes.md assumes ~0.3-0.8s for a `low`-quality voice; not
   measured on any target hardware.
5. Whether `SupplementaryGroups=audio` + `DeviceAllow=char-alsa rw` in
   `punch-speechd.service` actually grants ALSA access on whatever kernel
   image the board runs — flagged as unverified in the unit file itself.
6. Which board this service actually runs on. It was designed against
   "Pi #1, the kiosk Pi" (notes.md "Which Pi (decision)"), written when a
   two-Pi split was still the working assumption. Since then AXON+ShrikeFi
   replaced that split for perception/UI and movement control
   (Architecture/ARCHITECTURE.md §3), and whether either Pi 5 gets used at
   all is now an open question (§8 item 4) — nothing in this service is
   Pi-specific (it only needs Python, a mic, and a speaker), but
   `WorkingDirectory=/opt/punch/Speech` in the unit file and the kiosk-Pi
   assumption in notes.md should be revisited once that's settled, likely
   alongside where the kiosk build itself (`punch-kiosk/`) ends up running.
7. Half-duplex in practice: whether muting the mic during TTS playback
   (implicit — see `session.py`'s docstring) actually prevents the mic from
   picking up the robot's own voice off room echo before capture starts
   again, or whether an explicit cooldown after `speaking_finished` is
   needed. Can't be tested without a real speaker + mic in the same room.

## Design decisions and why

- **Vosk grammar/word-list bias left disabled by default.** See "Grammar
  word list" above — this is the one place implementation diverged from
  notes.md's original design after digging into how Vosk's grammar API
  actually behaves. `tools/extract_grammar.py` and `SPEECH_STT_GRAMMAR_ENABLED`
  are kept for a genuinely closed-vocabulary future use (e.g. a yes/no
  confirmation prompt), not removed outright.
- **One background thread, not asyncio all the way down, for mic/STT/TTS.**
  `sounddevice`, `vosk`, and subprocess calls to `piper` are all blocking
  APIs; wrapping each in async-native bindings would be far more code for
  no real benefit here (one visitor at a time, one blocking operation at a
  time) — see `session.py`'s and `ws_server.py`'s docstrings for the
  specific reasoning (why the executor is single-worker, why
  `start_listening`/`speak` are dispatched as asyncio tasks rather than
  awaited inline).
- **`sdnotify.py` duplicated from `Emotion/`, not imported.** Two
  independently deployable systemd services shouldn't share a Python
  package between their venvs for four lines of socket code — see that
  file's docstring.
- **No shared state/IPC with Emotion/.** notes.md's "Emotion tie-in" open
  question (should detected identity/emotion modulate TTS or greeting) is
  deliberately not addressed here — it's cross-module scope that needs its
  own design, not something to bolt onto the STT/TTS bridge as a side
  effect.
- **`piper` invoked as a subprocess, not a Python binding.** Matches
  Emotion/'s RKNN-via-subprocess-boundary reasoning: one CLI call is much
  less to get wrong than binding Piper's native runtime directly, and it's
  the officially documented way to run it.
- **Kiosk-side reconnect uses a fixed backoff schedule, not exponential
  with jitter.** There's exactly one client (the kiosk browser) and one
  server on localhost — no thundering-herd risk, so the simpler fixed
  schedule (`RECONNECT_DELAYS_MS` in `useSpeechRecognition.js`) is enough.

## Files

- `speechd.py` — entrypoint (`python3 speechd.py [--mock]`)
- `config.py` — `SPEECH_*` env-driven settings
- `protocol.py` — the WebSocket wire format (source of truth — read this
  before touching `ws_server.py` or the kiosk hook)
- `vad.py` — end-of-utterance detection (pure state machine + webrtcvad backend)
- `audio_io.py` — mic capture / speaker playback (real + mock)
- `stt.py` — Vosk wrapper + mock + grammar loader
- `tts.py` — Piper wrapper (subprocess) + mock
- `session.py` — one connection's listen/speak state machine
- `ws_server.py` — asyncio WebSocket server wiring session <-> protocol
- `sdnotify.py` — systemd readiness/watchdog (duplicated from Emotion/, see above)
- `tools/extract_grammar.py` — regenerates `data/grammar_words.json`
- `tools/mic_check.py` — manual on-device mic/speaker smoke test
- `data/grammar_words.json` — generated, checked in, optional (see "Grammar word list")
- `punch-speechd.service` — systemd unit
- `requirements.txt`
- `tests/` — `python3 tests/run_all.py`, no pytest needed

Kiosk side (in `punch-kiosk/`, not this folder — see `Kiosk/notes.md` for
the change log there):

- `src/hooks/useSpeechRecognition.js` — local WebSocket bridge, falls back
  to the Web Speech API, falls back to unsupported
- `src/features/chat/ChatFrame.jsx` — wires voice-initiated replies to
  `speech.speak()`, disables the mic button while Punch is talking
