# Animation — face-LCD expression/animation logic for the 10"x6" display.

## 2026-09-03 — Design + implementation: pygame face renderer, gaze-driven

This folder had no prior design entry (unlike `Speech/`, which had a
design-first note before implementation) — design and implementation
happened together in one pass. Full rationale in `README.md` "Design
decisions and why"; summary here.

**What it does.** Subscribes directly to `Emotion/publisher.py`'s ZMQ
"face" topic (payload v3) and renders an animated face — eyes that Lerp
toward `gaze` every frame (`Emotion/README.md` consumer rule 3, the piece
`Kiosk/greetingd/README.md` explicitly left for this folder), periodic
blinking, slow idle drift when no one's there, and a brief
gold-eyes/big-smile pulse on a newly recognized (`identity.status ==
"known"`) visitor vs. a plain teal smile for anyone else. No name is ever
shown here — that's `Kiosk/`'s job (consumer rule 2); this module only
ever reads `identity.status`, never `identity.name`.

**Biggest call made without prior review: pygame, not a browser page.**
`Kiosk/` and `Kiosk/greetingd` are both React/WebSocket-based; this
deliberately isn't, on the reasoning that AXON is already being asked
whether it alone can carry face detection + the Kiosk UI (a full Chromium)
+ Speech + this — a second Chromium instance for two circles and a curve
seemed like the wrong place to spend that budget. `README.md` flags this
as the least-reviewed decision in the module; worth a second opinion once
someone's looked at AXON's actual display/compute headroom.

**Hardware status: nothing purchased.** No line item in
`Architecture/ARCHITECTURE.md` §8 or `Budget/ledger.md` for a face LCD yet
— this is further from hardware than any other module in the repo. Screen
resolution (`ANIM_SCREEN_WIDTH`/`HEIGHT`, default 800x480) is a guess at
the right aspect ratio, not a spec'd number; `layout.py` is written so
that's a one-line config change later, not a rewrite, but the actual
shapes have only been eyeballed at the placeholder resolution via
`tools/render_smoke_test.py`.

**Testing.** 29 tests, all pure logic (`state.py`'s animation state
machine with synthetic time, `layout.py`'s pixel geometry, `face_source.py`'s
staleness handling) — no pygame or zmq import needed to run them.
`renderer_pygame.py` itself is the one file with no automated coverage;
`tools/render_smoke_test.py` renders five expression states to PNG for a
human to check (used during development to catch a real bug: the mouth
curve's sign was backwards on the first pass — read as a frown, not a
smile, until caught by actually looking at the rendered output rather than
trusting the math).

Open items, all hardware/human-decision, not code (see README "What could
not be verified here" for the full list): no LCD purchased; whether
`kmsdrm` is even the right SDL video driver for AXON's setup, or whether
this needs to coexist with Kiosk/'s Chromium under one windowing session;
whether this genuinely runs on the same board as Emotion/ (assumed
throughout); real visitor-timing/UX tuning.

## 2026-09-03, later same day -- a teammate is designing the real face art in Blender

Emo flagged that a teammate has been designing the actual animated-face
artwork in Blender, to be sent separately. `renderer_pygame.py`'s plain
circles/line were never meant as final art -- they exist so the rest of
the pipeline (ZMQ subscription, staleness handling, the state machine, the
expression logic) has something to draw and be proven against end to end.

This is exactly why `state.py` (expression/gaze/blink state) and
`layout.py` (pure pixel geometry) are kept separate from
`renderer_pygame.py` (the actual draw calls): swapping in the Blender
assets should mean replacing `renderer_pygame.py`'s contents, not touching
`state.py`/`layout.py` or their tests. What the swap actually looks like
depends on what the Blender files turn out to be:

- **Pre-rendered sprite sheets / frame sequences** (e.g. one PNG sequence
  per expression, or per blend of eye-openness x gaze bucket) -- the
  easiest fit: `renderer_pygame.py` picks a frame from `RenderParams`
  instead of computing a `FrameLayout` from `layout.py`, still inside the
  same pygame surface/loop.
- **A rigged 3D model** meant to be driven live (gaze as a bone rotation,
  blink as a shape key) -- a bigger change: pygame has no 3D pipeline, so
  this would likely mean swapping the whole renderer for a real-time 3D
  engine (Blender's own game engine successor, a glTF viewer, or similar),
  while `state.py`'s `RenderParams` output (or an extended version of it)
  stays the interface the new renderer consumes.
- **A short baked animation loop per expression** (rendered video/GIF) --
  closer to the sprite-sheet case: `renderer_pygame.py` (or a video-capable
  replacement) selects and plays the right clip for the current
  `expression`, restarting on a state change.

Not guessing further until the files arrive -- noting the shape of the
decision here so whoever picks this up next isn't starting from zero.

## 2026-09-03, later same day -- idle/"breathing" motion added

Per Emo: wanted the face LCD to feel less frozen when idle. Turned out
idle eye-drift (a slow sine-wave gaze target) and continuous blinking were
*already* built and running regardless of face_detected -- see `state.py`'s
`_idle_drift`. What was missing was a "breathing" cue: a slow, subtle
vertical sway of the whole face, independent of gaze.

Added `_breathing()` to `state.py` (own sine wave, own period/amplitude
config, `ANIM_BREATHING_AMPLITUDE`/`ANIM_BREATHING_PERIOD_S`) feeding a new
`RenderParams.breathing_offset` field (default 0.0, so every existing
caller/test that doesn't pass it keeps its exact prior behavior).
`layout.py` applies it as a shared vertical pixel offset to both eyes and
the mouth together, so the face reads as one thing gently rising/falling,
not eyes and mouth drifting independently.

Deliberately NOT gated on face_detected/expression -- runs during
"attentive" and "greeting" too, same reasoning as blinking: a person
breathes whether or not they're paying attention to someone. Kept as its
own sine wave (different default period from idle_drift) so the two
motions don't visually lock into one bigger pulse.

5 new tests (29 -> 34): bounds-checking, "still nonzero while a face is
present" (proves it's not accidentally idle-only), determinism given
synthetic time, and a layout-level check that eyes+mouth shift by the
exact same pixel amount together, plus an explicit "zero offset reproduces
prior behavior" pin.
