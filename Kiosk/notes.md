# Kiosk workstream notes

## 2026-07-07 — UI/UX + code-quality pass on punch-kiosk (High-priority items)

Full review across visual design / touch usability / code quality; implemented
all High items. Build verified (`vite build` passes). Rule-based chat engine and
asietContent.js untouched; no excluded data (fees, placements, library hours,
HR/leave) added.

### Files touched

- `src/styles/tokens.css` — new `--punch-text-muted: #737373`,
  `--punch-turquoise-text: #0F766E`, `--punch-gradient-deep`; user-bubble
  gradient darkened to `#0F766E → #115E59`.
- `src/styles/global.css` — `touch-action: manipulation` + `user-select: none`
  on buttons; AA-passing `::placeholder` color.
- `src/App.jsx` — exit transition on Back (slideDownOut, element kept mounted,
  reduced-motion backstop); 3-minute idle reset to a fresh Home (clears the
  previous visitor's chat/search).
- `src/features/home/HomeFrame.jsx` — greeting now uses the live `useClock`
  instead of a Date frozen at mount ("Good Morning" forever bug).
- `src/features/home/Carousel.jsx` — slides recompute on day change (stale
  events bug); fadeInUp between slides instead of a hard cut; dots got 44×44
  hit areas + AA inactive color; pointer press feedback on the big card.
- `src/components/cards/QuickAccessCard.jsx` — featured "Ask Punch" tile now
  carries its gradient border/tint at rest (hover never fires on touch);
  pointer-event press feedback.
- `src/features/chat/OnScreenKeyboard.jsx` — per-key press feedback via a Key
  component (pointer events); shift auto-releases after one letter; 44×44
  close button; enter/shift-active bg `#0D9488` (white glyph ≥3:1); aria-labels.
- `src/components/core/IconButton.jsx`, `Button.jsx` — deep gradients so white
  text/icons pass AA/3:1; pointer press feedback.
- `src/components/feedback/Tag.jsx`, `StatusDot.jsx`, `Chip.jsx`,
  `MessageBubble.jsx` — AA text colors; Chip gets minHeight 44 + press feedback.
- `src/features/chat/ChatFrame.jsx`, `src/features/detail/DetailPanel.jsx` —
  back buttons and header "Ask Punch" enlarged to ≥44px targets; muted text
  `#A3A3A3 → #737373`.
- `src/features/detail/panels/AcademicsPanel.jsx` — DeptChip: 44px target,
  AA active color (`#0F766E`), press feedback; PhD pills / HOD line AA colors.
- `src/features/detail/panels/DepartmentProfile.jsx` — every section guarded
  (`detail.mission?.length` etc.) so partial profiles for the 10 remaining
  departments render what they have instead of crashing the Academics panel.
- `src/features/home/Header.jsx`, `Greeting.jsx`, `QuickAccess.jsx`,
  `AssistantBar.jsx` — muted/label text moved to AA colors ("PUNCH" label
  `#14B8A6 → #0F766E`).
- `src/hooks/useSpeechRecognition.js` — onResult held in a ref so the
  recognizer isn't torn down/recreated every render (could abort a capture
  mid-sentence).

### Key decisions

- Contrast: `#A3A3A3` (2.5:1) → `#737373` (4.6:1) for all muted TEXT;
  `#14B8A6`/`#0D9488` as text → `#0F766E` (5.5:1). Bright turquoise stays for
  backgrounds, icons, and decorative accents — the brand look is preserved,
  only text-bearing uses darkened. White-on-gradient surfaces darkened to keep
  17px chat text ≥4.5:1 and icon glyphs ≥3:1.
- Press feedback standardized on pointer events (mouse events fire late/never
  under touch). Hover styles kept for desktop dev.
- Idle reset chosen at 180 s — long enough to read a department profile,
  short enough that the next visitor never sees a stranger's conversation.
- Deliberately NOT done: chat engine untouched; no swipe gestures yet; no
  token migration of the remaining hardcoded hex (Medium, follow-up).

### Medium/Low follow-up list

1. (M) Migrate remaining hardcoded hex in components to tokens.css variables.
2. (M) Carousel swipe gesture support.
3. (M) React error boundary around the app shell.
4. (M) Test Atmosphere blur blobs on the actual Pi 5 — 5 animated 60px-blur
   layers may jank Chromium there; drop `intensity`/count if so.
5. (M) On-screen keyboard: backspace key-repeat on hold.
6. (L) Guard `facultyDirectory[0]` in AcademicsPanel against an empty array.
7. (L) Focus-visible outlines (matters if a physical keyboard is ever attached).
8. (L) Consider bumping InfoCard detail text 14→15px for standing distance.
9. (L) MessageBubble uses array index as key (fine while append-only).
10. (L) SUGGESTED_QUESTIONS could rotate/randomize for variety.

## 2026-07-08 — Atmosphere blur performance: proxy profile + low-power fallback

### 1. Proxy signal (NOT verified on real Pi 5 hardware)

Method: built kiosk page profiled in headless Chromium (software/SwiftShader
rendering) at 1080×1920 with CDP CPU throttling at 4x and 6x, comparing the
default 5-blur-layer Atmosphere vs the new `?lowPower=true` static fallback.
rAF frame-time sampling (4s idle Home + 800ms windows around panel
open/close) plus renderer trace category sums.

Results (frame times in ms):

| Scenario                | mean | p95  | max  | % frames >16.7ms |
|-------------------------|------|------|------|------------------|
| 4x idle, default        | 19.3 | 33.3 | 333  | 22%              |
| 4x idle, lowPower       | 17.5 | 16.8 | 50   | 21%              |
| 6x idle, default        | 27.0 | 33.4 | 400  | 44%              |
| 6x idle, lowPower       | 19.7 | 33.4 | 67   | 37%              |

Panel-open transition: at 6x default the 0.42s slide produced only 4 frames
in 800ms (median 317ms — a slideshow); lowPower produced 12 frames
(median 16.7ms). At 4x: 6 frames default vs 15 lowPower. The fallback
consistently collapses worst-case frame times by 5-8x.

Attribution caveats (why this is a proxy, not a verdict):
- Blur compositing happens in Chromium's GPU/viz process, which page-level
  tracing does not capture — renderer-side Paint/Commit sums were similar in
  both modes (~1.3-1.6s busy per 4s). The A/B frame-time difference is the
  meaningful signal, and it points squarely at the blur layers.
- Headless SwiftShader rasterizes blur on CPU; the Pi 5's VideoCore VII GPU
  behaves differently (possibly better at compositing, possibly worse on
  five 520-700px blur radius-60 layers). Real numbers require the device.
- Side observation: `dotPulse` animates box-shadow (repaints every frame
  even in lowPower) — added to follow-ups.

### 2. Fallback mechanism added

- `src/hooks/usePerformanceMode.js` (new): reads `?lowPower=true|false`
  (true forces the fallback, false pins the full effect and disables the
  auto-switch — needed for clean A/B); otherwise runs a one-shot
  self-benchmark 1.5s after mount (60 rAF frames; median >24ms ≈ can't hold
  ~42fps → switches to low power, logged to console).
- `src/features/home/Atmosphere.jsx`: `lowPower` prop swaps the 5 animated
  60px-blur layers for a single static two-stop radial-gradient wash — no
  filter, no animation, painted once. Same turquoise mood; full effect
  remains the default (guardrail 2: animation must never slow the visitor).
- `src/components/debug/FpsCounter.jsx` (new): `?debug=true` overlay —
  FPS / avg / max frame time, color-coded, plus a LOW POWER (URL|AUTO) badge.
- `src/App.jsx`, `HomeFrame.jsx`: wire lowPower + debug overlay through.

### 3. Manual test steps on the actual Pi 5

1. Boot the Pi with the kiosk build served, open Chromium at
   `http://<kiosk-url>/?debug=true&lowPower=false` (full effect pinned,
   FPS counter on, auto-switch off so you measure the true default).
2. Let Home idle 60s. Read the counter: green (avg ≤17ms) = fine; amber
   (17-34ms) = borderline; red (>34ms) or max spikes repeatedly >50ms = the
   blur layers are a real problem on this hardware.
3. Tap through 5-6 panel opens/closes and the chat. Watch `max` during the
   slide transitions — repeated 100ms+ maxima mean visitors see stutter.
4. Change the URL to `?debug=true&lowPower=true` and repeat steps 2-3 with
   the same interactions. Compare readings side by side.
5. Auto-switch check: load with only `?debug=true`. If the self-benchmark
   trips, a "LOW POWER (AUTO)" badge appears within ~5s of load and the
   console logs `[punch] self-benchmark: ...`.
6. Optional DevTools view: Ctrl+Shift+I → Performance → gear icon → no CPU
   throttling (you're on real hardware) → Record 10s of idle + a panel
   open → look at the frame chart (red striped = dropped frames) and the
   GPU/Raster tracks while the blobs drift.
7. Decision: if default is red/amber and lowPower is green, either ship the
   kiosk launch URL with `lowPower=true` or simply trust the auto-benchmark
   (it makes the same call on every boot).

### Follow-ups added

11. (M) `dotPulse` keyframe animates box-shadow → per-frame repaint even in
    low-power mode; switch to a transform/opacity pulse.
12. (L) Consider `will-change: transform` on Atmosphere blobs (full mode) if
    Pi testing shows raster churn rather than composite cost.


## 2026-08-28 — Voice input/output wired into punch-kiosk

`Speech/` shipped a real punch-speechd service (Vosk STT + Piper TTS over a
localhost WebSocket — see Speech/notes.md and Speech/README.md for the
full design/protocol). Two files here changed to talk to it:

- `src/hooks/useSpeechRecognition.js` — was a thin wrapper over the
  browser's Web Speech API only. Now tries punch-speechd first (confirmed
  via a "hello" handshake, not just "something answered on port 8765"),
  falls back to the Web Speech API (dev machines), else reports
  unsupported — same fallback posture as before, just with a real backend
  in front of it. Reconnects with backoff if the service drops mid-session
  and restarts (systemd `Restart=always`). Same return shape as before
  (`{isSupported, listening, start, stop}`) plus two additions: `speak(text)`
  and `speaking` (true while Punch is talking).
- `src/features/chat/ChatFrame.jsx` — voice-initiated replies now get
  spoken aloud (`speech.speak(reply)`), typed replies stay silent (matches
  Speech/notes.md's open question #2, resolved there). Mic button is
  visually and functionally inert while `speech.speaking` is true
  (half-duplex, mirrors the service side).

Chat engine (`chatEngine.js`/`asietContent.js`) untouched — voice and typed
questions still get byte-identical answers, same as the original design
required.

Not done here: no on-device testing (no mic/speaker purchased — see
Speech/README.md "What could not be verified here"); `punch-kiosk`'s own
build was re-verified (`npm run build` passes) but not run against a real
punch-speechd instance outside `--mock`.

## 2026-08-29 — Kiosk/greetingd: Emotion/'s face signal wired into the kiosk

Implemented the consumer Emotion/README.md flags as missing ("Nothing
consumes this yet — Animation/ and Kiosk/ have not been built against it")
and Architecture/ARCHITECTURE.md §4 lists as not yet built (the Kiosk/ half
of it; Animation/'s half — driving the face LCD's eyes from `gaze` — is a
separate, still-unstarted workstream). New: `Kiosk/greetingd/` — a small
bridge service in the same shape as `Speech/`'s punch-speechd: subscribes
to `Emotion/publisher.py`'s ZMQ face topic (payload v3), applies all four
of Emotion/README.md's consumer rules server-side (staleness, identity.status
handling, ignoring gaze entirely — that's Animation/'s concern not
Kiosk/'s —, and debouncing each visitor's greeting once centrally rather
than per browser tab), and broadcasts two small message types
(`presence`, `greet`) to every connected kiosk browser over a localhost
WebSocket (`ws://127.0.0.1:8766`, one port above punch-speechd's 8765).
`config.py`, `protocol.py`, `face_client.py` (the pure decision logic —
23 tests, no zmq/websockets needed to run them), `server.py`, `sdnotify.py`
(duplicated per the existing Emotion/Speech convention), `greetingd.py`
(entrypoint, `--mock` mode with a scripted demo visitor), `requirements.txt`,
`punch-greetingd.service`, full design rationale in `Kiosk/greetingd/README.md`.

Kiosk side: `punch-kiosk/src/hooks/useFaceGreeting.js` (new — same
hello-handshake-confirms-the-real-service pattern as
`useSpeechRecognition.js`, but retries forever on any disconnect rather
than falling back to something else, since there's no fallback for this
feature — see the hook's own docstring for why that's a deliberate
divergence from useSpeechRecognition.js's split retry behavior). Wired into
`HomeFrame.jsx` (owns the connection), `Header.jsx` (camera-active
indicator, only rendered once the bridge actually confirms itself — no
indicator at all reads as more honest than one that's always on),
`Greeting.jsx` (personalised "Hello, {name}!" replaces the default
time-of-day greeting for ~10s when `identity.status == "known"`; an
anonymous greet — everyone else — leaves the existing warm generic
greeting untouched, since Emotion/README.md consumer rule 2 already treats
those the same way and there's nothing more specific to say). `StatusDot`
got an `active` prop (default `true`, so both existing call sites are
unaffected) to render dimmed/non-pulsing when the camera has no face in
frame right now.

Chat engine, asietContent.js, and everything voice-related (Speech/,
useSpeechRecognition.js) untouched — this only touches the Home screen.

### Key decisions

- Debounce/staleness live in `GreetingDecider` (Kiosk/greetingd/
  face_client.py), not in the React hook — one instance for the whole
  bridge means a page reload, a second dev tab, or a WebSocket reconnect
  can never re-fire a greeting for a visitor already greeted. Full
  reasoning for this and every other non-obvious call (fan-out broadcast
  instead of punch-speechd's single-connection model, zmq.asyncio instead
  of a thread, collapsing unknown/disabled/unavailable/malformed into one
  "anonymous" value, dropping `gaze` entirely): Kiosk/greetingd/README.md
  "Design decisions and why".
- `useFaceGreeting.js` retries the WebSocket forever with a capped backoff
  (max 8s) regardless of whether the *first* connection attempt failed or
  a later one dropped — deliberately simpler than
  `useSpeechRecognition.js`'s split behavior, because this feature has no
  fallback backend to settle on either way; retrying forever means the
  kiosk picks greetingd up automatically whenever it starts, at negligible
  cost.
- Personalisation is greeting-only, one screen (Home), ~10s, then reverts —
  no chat-engine tie-in, no voice tie-in. `Speech/notes.md`'s own open
  question #6 ("should detected emotion modulate TTS voice or greeting?")
  is *not* what this implements — this is presence/identity, not emotion,
  and it doesn't touch Speech/ at all. A TTS-spoken greeting (piping a
  `greet` event into `useSpeechRecognition.js`'s `speak()`) was considered
  and deliberately left out of this pass — see follow-ups below.

### Follow-up list (not done here)

1. (M) Speak the greeting aloud via Speech/'s TTS bridge when both services
   are up (`speech.speak("Hello, Dr. Sarika S!")` on a `known` greet) —
   needs HomeFrame or App to hold a `useSpeechRecognition` instance, which
   today only ChatFrame does; needs its own design pass on where that
   instance should live once two components want it.
2. (M) Visual transition when a greeting times out back to the generic
   text — today it's an instant swap back (fadeInUp plays on the way in,
   nothing on the way out).
3. (L) `Animation/`'s consumption of the same face signal (gaze → face-LCD
   eyes) is a separate, still fully unstarted workstream — not touched by
   this change, deliberately (see Kiosk/greetingd/README.md "Design
   decisions": Animation/ should subscribe to Emotion/'s ZMQ topic
   directly, same board, not through this kiosk-specific bridge).
4. (L) `punch-greetingd.service`, like `emotion.service` and
   `punch-speechd.service`, is unverified on real hardware — see
   Kiosk/greetingd/README.md "What could not be verified here".

Not done here: no on-device testing (no board, no camera — see
Kiosk/greetingd/README.md "What could not be verified here");
`punch-kiosk`'s build was re-verified (`vite build`, via a scratch
`--outDir` since this sandbox can't empty `dist/` in place — pre-existing
`dist/` artifact, not a regression) but never run against a real
Emotion/Kiosk/greetingd pair outside `--mock`.

## 2026-09-03 — chatEngine.js: light session memory for department follow-ups

Per Emo: wanted "Ask Punch" to handle a short spoken-style follow-up
("what about CSE?") without repeating the whole question, without adding
an LLM (chatEngine.js's header already explains why not — traceability to
verified facts on a reception kiosk).

`getResponse(rawQuery)` -> `getResponse(rawQuery, context)`, returning
`{ reply, context }` instead of a bare string. `context` is caller-held
state (`createChatContext()`, `{ lastTopic, lastDeptKey }`) threaded back
in on the next call — still a pure function, no hidden state inside
chatEngine.js itself, same discipline as Animation/'s state machine.
`ChatFrame.jsx` holds it in a ref scoped to the frame's own lifetime, so it
resets whenever a visitor backs out to Home and reopens the chat — exactly
the boundary a fresh conversation should reset at.

Only the `hod` rule actually uses it so far (`resolveDepartment()`): "who's
the HOD of CSE?" then "what about ECE?" now answers ECE's HOD, by
borrowing `lastDeptKey` when the new turn has no HOD-ish keyword at all but
does name a department and reads as a follow-up (`FOLLOWUP_CUE`: "what
about"/"and"/"also"/etc). Deliberately narrow: the borrow only fires when
`lastTopic === 'hod'`, so an unrelated question that merely omits a
department name never gets misanswered as if it were about the last one.

Checked manually (`node`, importing the module directly — punch-kiosk has
no JS test runner yet, see package.json) that: a HOD question followed by
a bare "what about <dept>?" resolves correctly; an unrelated follow-up
("what about the library?") isn't hijacked by the hod rule; the same bare
department follow-up with NO prior HOD turn correctly falls through to the
generic fallback instead of guessing. `npm run build` re-verified clean
(1609 modules transformed) — the only failure was the pre-existing
`dist/`-unlink sandbox issue noted above, not a regression.

Not done: broader context beyond department (e.g. carrying "hostel" vs.
"fees" topic across turns) — skipped because every concrete example tried
already matches directly via existing keywords (e.g. "what about hostel
fees?" hits the `hostel` rule's keyword regardless of context), so there
was no real gap to fix there yet.

## 2026-09-03, later same day — Ask Punch: accessibility toggle (larger text + read-aloud)

Per Emo: wanted a "read aloud"/larger-text toggle for accessibility. Added
one combined control in `ChatHeader` (the `accessibility` icon, already in
`Icon.jsx`'s set) rather than two separate toggles — a visitor who wants
either almost always wants both, and one clear control reads better on a
public kiosk than a row of small icons; easy to split into two later if
that turns out wrong.

- **Larger text:** `ChatFrame`'s root sets a `--punch-chat-text-scale` CSS
  custom property (1 normal, 1.35 when on); `MessageBubble.jsx`'s font-size
  is now `calc(17px * var(--punch-chat-text-scale, 1))` — defaults to
  normal size if the variable's ever missing.
- **Read aloud:** overrides Speech/notes.md's original rule (speak only
  voice-initiated answers) on purpose, as an explicit visitor opt-in — with
  the toggle on, every typed reply is spoken too, not just voice ones.

Verified with `npx vite build --outDir /tmp/...` (this sandbox can't empty
the real `dist/` in place — same pre-existing issue as the 2026-08-29
entry above): 1609 modules transformed, clean build. No on-device/voice
hardware to verify the read-aloud path against (same caveat as everywhere
else in Speech/'s stack).

## 2026-09-03, later same day — `ragd/`: the retrieval-grounded chat fallback (punch-ragd)

Per Emo: "start building the quantized model/RAG pipeline". Direction was
already agreed and recorded in `Architecture/ARCHITECTURE.md` §5; this is the
implementation. Built as production code, not a student scaffold — Emo chose
that explicitly when asked, overriding the earlier "capstone project for our
CSE-AI students" framing. Full design argument in `ragd/README.md`; the parts
worth having in the history:

**It sits behind the rules, and that placement is the design.** `chatEngine.js`
now returns `matched` alongside `reply`/`context`; `ChatFrame.jsx` consults
punch-ragd only when `matched` is false. Nothing a rule can answer reaches a
model. `chatEngine.js`'s header comment about "swapping this for a real LLM
(e.g. Claude) … needs an API key + network plan" was rewritten — that is no
longer the plan and a stale comment pointing at a hosted API is exactly the
kind of thing someone acts on a year later.

**Three refusal points.** Retrieval refuses below `RAG_MIN_SCORE` and the model
is never called; the prompt asks for a refusal sentinel; and `guards.py` checks
that every phone number, email, URL, year, percentage and bare number in a
generated answer appears verbatim in the retrieved text, discarding the answer
otherwise. That third one is the reason it was acceptable to put a model on
this kiosk at all — it converts `chatEngine.js`'s original promise ("Punch
never invents a phone number") from a hope about a 1.5B model into a check.
`ragd/README.md` "What this does not guarantee" lists what it misses
(misattributed-but-real numbers, wrong non-numeric facts, stale content,
anything time-relative) — that section is not padding, don't let it rot.

**Generation defaults to OFF** (`RAG_LLM_ENABLED=0`): a fresh checkout
retrieves and refuses. Turning it on is a deliberate per-deployment act,
because it is the moment answers stop being provably traceable.

**Two things were found by measurement, not designed.** Worth recording
because both looked fine in unit tests and were wrong on the real corpus:

1. The first lexical embedder used plain term frequency. "Who is the HOD of
   CSE?" — one of the four questions the kiosk prints on its own home screen —
   retrieved an *events* chunk. Fixed with corpus-fitted IDF.
2. Even with IDF, "How do I fix my laptop's wifi?" scored 0.160 against the
   hostels chunk on pure hash collisions, higher than several legitimate
   questions scored against their correct answers. A refusal gate cannot work
   when the noise is louder than the signal. Fixed by having the embedder
   learn the corpus vocabulary and drop query words that appear nowhere in it,
   so a wholly unknown question now scores exactly 0.000.

   The unit-test helper had pinned `hashing_dim=512` and every test still
   passed while this was true. It now uses the real default deliberately, with
   a comment saying why — a narrow width is not a harmless test-speed
   shortcut, it changes the behaviour the refusal gate depends on.

After both fixes, on the real 111-chunk corpus: on-topic 0.148–0.538,
off-topic 0.000–0.107. That gap is real but *narrow*, which is itself a reason
the hashing embedder is the fallback and `sentence-transformers` is what
should run on the board. `tools/build_index.py --report` prints both columns;
re-run it after any corpus or embedder change.

**No FAISS/Chroma** (a few hundred chunks do not need an ANN index — same
trade as SCRFD-500M in `Emotion/`) and **no web crawler**: ingestion reads
`asietContent.js` through node (`tools/export_content.mjs`, so the index can
never drift from what the detail panels show) plus an optional folder of
human-reviewed text. "Auto-updating" is `punch-ragd-reindex.timer` re-ingesting
*reviewed* sources daily at 04:30; adding a source stays a human act. A
crawler would index whatever the site said that day and Punch would quote it
to a visitor in the lobby — which reverses `asietContent.js`'s own stated
discipline ("anything not publicly verifiable … deliberately left out rather
than guessed") as a side effect of an infrastructure choice.

**Verified here:** 81 unit tests pass (`python3 tests/run_all.py`, standard
library only); `tools/build_index.py --report` builds a 111-chunk index and
separates on- from off-topic; `ragd.py --mock --ask` answers and refuses
end-to-end; `VITE_RAG_WS_URL=… npx vite build` is clean (1610 modules).

**NOT verified, and not guessable:** no model has been downloaded or run, so
there is not one real generated answer anywhere in this work — every
generation path was exercised with a mock or a scripted reply. No board has
been benchmarked (`tools/benchmark.py` is the harness; ARCHITECTURE.md §8
item 11). `RAG_MIN_SCORE`'s `sentence-transformers` default of 0.35 is a
conventional starting value, **not** a measurement against this corpus, and is
labelled as such in `config.py`. Same discipline as `Emotion/README.md`'s
"What could not be verified here": do not fill these in with plausible numbers.
