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
