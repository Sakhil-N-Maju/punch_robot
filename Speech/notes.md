# Speech — speech recognition, TTS, and voice interaction pipeline for the robot.

## 2026-07-08 — Voice pipeline architecture (design, not yet implemented)

### Constraint honored

Recognized speech routes into the **existing rule-based chatEngine.js**
(`punch-kiosk/src/data/chatEngine.js`, grounded in `asietContent.js`) — the
same `getResponse()` the touchscreen uses. No parallel LLM voice assistant.
Spoken and typed questions get byte-identical answers.

### Pipeline

```
USB mic ──▶ punch-speechd (Python service, systemd)
              ├─ audio capture (arecord/sounddevice, 16 kHz mono)
              ├─ VAD (webrtcvad) — end-of-utterance detection
              ├─ STT: Vosk, vosk-model-small-en-in (Indian English, ~40 MB,
              │        streaming, fully offline)
              └─ WebSocket (localhost:8765) ◀──▶ kiosk browser
                                                   │
                              transcript ──▶ ChatFrame.sendMessage()
                                                   │
                                             getResponse()  ← chatEngine.js
                                                   │
                              reply text ◀── back over same WebSocket
              ┌─ TTS: Piper (local neural TTS) ──▶ speaker
              └─ mic muted while TTS plays (half-duplex, prevents echo loop)
```

Key idea: the speech service never answers anything itself. It is a dumb
mic/speaker peripheral for the kiosk app. The transcript enters the kiosk
through the exact same `sendMessage()` path as typing, so the spoken
conversation also renders as chat bubbles on the touchscreen, and the reply
that gets spoken is the string the visitor sees.

**Interaction model: push-to-talk.** The existing mic button in the chat
footer triggers `start-listening` over the WebSocket. No open mic / wake word
in v1 — the hall is a public reception space; an always-on mic would
false-trigger constantly and raises privacy questions. Everything runs
offline; no audio ever leaves the robot.

### Which Pi (decision)

**Pi #1 — the kiosk Pi** (the one driving the 21.5" touchscreen and running
Chromium with the punch-kiosk build).

Reasons:

1. chatEngine.js lives in the kiosk app; localhost WebSocket means zero
   network hops and no cross-Pi failure mode for the core Q&A loop.
2. Pi #2 carries the AI HAT+ and is earmarked for the camera/emotion
   pipeline, face-LCD animation, and navigation — the heavy, latency-
   sensitive vision work. Vosk-small + Piper are light (CPU-only, well
   under one Pi 5 core combined) and coexist fine with Chromium on 8 GB.
3. Half-duplex mic muting needs tight coupling with TTS playback state —
   trivial in one process on one machine.

(Assumes the "Pi #1 = kiosk / Pi #2 = AI HAT+ vision" split; Hardware/ has
no formal role assignment yet — see open questions.)

### Why not the Web Speech API alone

`useSpeechRecognition.js` already wraps `webkitSpeechRecognition`, but stock
Chromium (what the Pi kiosk runs) ships **without** the Google API keys that
back it — `isSupported` will be `false` on the actual robot. It works on dev
machines' Chrome only, and it sends audio to Google's servers, which we don't
want on a public kiosk. Likewise `speechSynthesis` on Pi Chromium typically
has no usable voices. Hence the local service.

### Graceful failure (mirrors the existing fallback pattern)

- **Service down / mic unplugged / WebSocket won't connect** → the hook
  reports `isSupported = false` → mic button hidden/disabled, keyboard-only
  kiosk. Exactly today's behavior on unsupported browsers — never a dead
  button, never an error dialog. Plan: extend `useSpeechRecognition.js` so it
  tries the local WebSocket bridge first, falls back to Web Speech API (dev
  machines), else `isSupported=false`. Same return shape
  (`{isSupported, listening, start, stop}`), so `ChatFrame.jsx` needs no
  changes.
- **Mid-session drop** (service crashes while kiosk is up): WebSocket
  `onclose` → flip `isSupported` to false live; systemd `Restart=always`
  brings the service back and the hook reconnects (retry w/ backoff).
- **Empty/garbage transcript**: if Vosk returns empty → brief "didn't catch
  that" state on the mic button, no chat message sent. Non-empty nonsense
  falls through to chatEngine's own FALLBACK ("ask at the reception desk…"),
  which is already a safe answer.
- **TTS failure**: reply still renders on screen; speech is silently skipped.
  Voice is an enhancement layer — the kiosk must never be worse than
  keyboard-only because voice broke.

### Latency flags

- **Vosk (streaming)**: transcribes while you speak; final result ~300–500 ms
  after end-of-speech (mostly the VAD hangover). Fine.
- **Piper TTS**: time-to-first-audio ~0.3–0.8 s per sentence on a Pi 5 with a
  low/medium-quality voice. Fine; use a `low` voice if it creeps up.
- **Total** (stop speaking → robot starts talking): ~1–1.5 s expected.
  Acceptable, but must be measured on hardware.
- **Rejected on latency**: Whisper (even tiny/base via whisper.cpp) is
  batch-mode — 3–8 s per utterance on Pi 5. Too slow for a walk-up kiosk,
  despite better accuracy.
- **Note**: ChatFrame has an artificial `TYPING_DELAY_MS` before the reply
  renders. For voice we should start TTS immediately and let the bubble keep
  its typing animation — don't stack the fake delay on top of real latency.

### Language / accent limitations

- **Vosk `small-en-in`** is trained on Indian English — the right default for
  this hall. But it's a *small* model: proper nouns will suffer. "ASIET",
  "Kalady", "Adi Shankara", HOD surnames will often mis-transcribe.
  Mitigation: Vosk accepts a **constrained grammar / word-list bias** — feed
  it the keyword vocabulary chatEngine actually matches on (dept aliases,
  "admission", "hostel", "library"…). Since the engine is keyword-based, we
  only need those words right, not perfect dictation.
- **English only in v1.** No Malayalam or Hindi STT: Vosk has no official
  Malayalam model (only unofficial community ones of unknown quality), and
  the kiosk content/engine is English anyway. A visitor speaking Malayalam
  gets no recognition — mic button should probably say "English" somewhere.
- **Piper has no Indian-English voice** (en_GB/en_US only as of now). It will
  mangle Malayalam place/person names ("Kalady", "Mattoor"). Mitigation:
  Piper supports per-word phoneme overrides — build a small lexicon for the
  ~20 proper nouns in asietContent.js.
- Web Speech API on dev machines uses `lang='en-IN'` (already set in the
  hook) — good accent match there, but again, dev-only.

### Hardware needed (not yet purchased — ledger untouched, ₹1,30,000 remains)

- USB omnidirectional conference/boundary mic (echo-tolerant, far-field
  ~1 m), est. ₹1,500–3,500.
- Powered speaker or small amp + driver if not already covered by Hardware/.
  Will propose exact items + cost against Budget/ledger.md before buying.

### Open questions

1. **Pi role naming**: is "Pi #1 = kiosk, Pi #2 = AI HAT+/vision" the agreed
   split? Hardware/ has no notes yet. This design assumes it.
2. **Should the robot speak every answer aloud by default**, or only when the
   question came in by voice? (Design assumes: speak only voice-initiated
   answers; typed Q&A stays silent.)
3. **Wake word later?** "Hey Punch" via openWakeWord is feasible on Pi 5, but
   open-mic in a public hall has privacy/false-trigger costs. Parked for v2.
4. **Malayalam support** — wanted at all? Would need a different STT/TTS
   stack and translated content in asietContent.js. Big scope; needs a call.
5. **Barge-in**: v1 is half-duplex (mic dead while robot speaks). Is letting
   visitors cut the robot off worth the echo-cancellation complexity? Assume
   no for v1.
6. **Emotion tie-in**: should detected emotion (Pi #2) modulate TTS voice or
   greeting? Cross-module; not designed here.


## 2026-08-28 — Implemented: punch-speechd (STT + TTS bridge) + kiosk wiring

Built the pipeline this file designed on 2026-07-08. New: `Speech/speechd.py`
and friends (config.py, protocol.py, vad.py, audio_io.py, stt.py, tts.py,
session.py, ws_server.py, sdnotify.py, punch-speechd.service, tools/,
tests/ — 33 tests, all pass with Mock backends, no hardware). Changed:
`punch-kiosk/src/hooks/useSpeechRecognition.js` (rewritten to try the local
WebSocket bridge first, fall back to the Web Speech API, else unsupported —
same return shape as before plus `speak`/`speaking`) and
`punch-kiosk/src/features/chat/ChatFrame.jsx` (voice-initiated replies call
`speech.speak()`, mic disabled while Punch is talking). Full protocol,
config reference, and design rationale: `Speech/README.md`.

One deliberate deviation from this file's original design, found while
implementing rather than assumed going in: the "Vosk accepts a constrained
grammar / word-list bias" idea above doesn't do what it sounds like — Vosk's
grammar mode *restricts* decoding to only sequences drawn from the word
list, it doesn't *bias toward* those words while still allowing open
dictation. Turned on for free-form visitor questions, it would break
recognition of every word NOT in the list ("what", "are", "the"...), not
just improve proper nouns. `tools/extract_grammar.py` and
`SPEECH_STT_GRAMMAR_ENABLED` still exist (word list built from chatEngine's
own content, 837 words) but default OFF — see README "Grammar word list"
for the full reasoning. Proper-noun mis-transcription is left to
chatEngine's own keyword matching instead, which only needs a handful of
words right per question, not the whole sentence.

Everything else in this file's design shipped as originally specified:
push-to-talk (no wake word), half-duplex (mic inert while TTS plays — no
separate mute flag needed, see session.py's docstring for why), voice-only
replies stay silent for typed questions (open question #2, resolved: speak
only voice-initiated), English-only, no barge-in.

Still open (hardware, not code — see README "What could not be verified
here" for the full list): no mic or speaker purchased yet
(Budget/ledger.md untouched); which board this runs on is unresolved now
that AXON+ShrikeFi replaced the two-Pi split this design assumed (open
question #1 below is now Architecture/ARCHITECTURE.md §8 item 4, not
answered here); VAD aggressiveness, real latency, Vosk accuracy on ASIET
proper nouns, and Piper voice quality are all unmeasured without hardware.

## 2026-09-03 — Multilingual: per-language model config (English/Hindi/Malayalam)

Per Emo: wanted Malayalam (and Hindi) support alongside English, since
Punch is a reception robot for a Kerala college. Scoped this pass down to
what's real and low-risk: `config.py` now has a `SPEECH_LANGUAGE` setting
(`en`/`hi`/`ml`) with a small `_LANGUAGE_DEFAULTS` registry picking
sensible default `stt_model_path`/`tts_model_path` values per language --
`SPEECH_STT_MODEL_PATH`/`SPEECH_TTS_MODEL_PATH` still override
individually as before if you'd rather point at one specific file. 4 new
tests (3 -> 7): English default unchanged, Hindi picks Hindi paths, an
explicit path override still wins, an unrecognized language code falls
back to English rather than crashing.

**What this is NOT (yet), on purpose:**

1. **Not live language-switching.** One punch-speechd process still serves
   ONE language for its whole lifetime -- the recognizer/TTS are built
   once at startup (`speechd.py`) from whatever `SPEECH_LANGUAGE` resolves
   to. A visitor-facing language switch mid-conversation would need a new
   protocol message (protocol.py) and rebuilding the recognizer/TTS on the
   fly (ws_server.py/session.py) -- a real, separate feature, not
   attempted here. Today, "multilingual" means: deploy separate instances
   per language, or redeploy with a different `SPEECH_LANGUAGE`.
2. **Not actual model files, and not chatEngine.js/asietContent.js content
   translated into Malayalam/Hindi.** Checked https://alphacephei.com/vosk/models
   (2026-09-03): Vosk has a small Hindi STT model
   (`vosk-model-small-hi-0.22`, ~42MB) but **no official Malayalam STT
   model at all**. Checked https://huggingface.co/rhasspy/piper-voices
   (2026-09-03): Piper DOES ship both Hindi (`hi_IN`) and Malayalam
   (`ml_IN`) TTS voices -- exact voice/quality filenames not pinned in
   config.py yet, pick one before deploying. Net effect: Hindi can
   round-trip (STT+TTS) today once the model file is downloaded; Malayalam
   OUTPUT (Punch speaking Malayalam) is realistic today, but Malayalam
   VOICE INPUT has no ready-made small offline model -- needs sourcing a
   community/self-trained one, a real open decision, not solved here.
3. Translating `chatEngine.js`'s rule responses and `asietContent.js`'s
   facts into Malayalam/Hindi is a content task, not a config one -- and
   one I'm not comfortable generating unreviewed for a real college's
   official answers (a wrong translated fee/deadline is exactly the
   failure mode chatEngine.js's own design tries to avoid in English).
   Needs a native-speaker review pass; flagged, not attempted.
