# Animation/ — the face-LCD animation renderer

Renders an animated face (eyes that track visitors, blinking, a brief
recognition cue) to the robot's 10"x6" face LCD, driven by `Emotion/`'s
face-detection/recognition signal. Implements the half of
`Emotion/README.md`'s "Nothing consumes this yet -- Animation/ and Kiosk/
have not been built against it" that `Kiosk/greetingd` explicitly left for
this folder: gaze-driven eye animation (`Emotion/README.md` consumer rule
3), which is a face-LCD concern, not a kiosk-UI one.

This folder had no prior design (unlike `Speech/`, which had a 2026-07-08
design note before implementation, or `Kiosk/greetingd`, built against an
already-decided "Greeting trigger" design row in `Architecture/ARCHITECTURE.md`
§5). Both the design and the implementation happened together here — see
"Design decisions and why" for the calls made and flag anything that needs
review before this ships.

**The face art here is a placeholder, not final.** `renderer_pygame.py`
draws plain circles and a curve so the rest of the pipeline (ZMQ
subscription, staleness handling, the expression/gaze state machine) has
something to render and be proven against. A teammate is designing the
real animated-face artwork in Blender, to follow separately -- see
`notes.md`'s 2026-09-03 entry for how the swap is expected to land
depending on what that turns out to be (sprite sheets, a rigged 3D model,
or baked clips), and why `state.py`/`layout.py` are kept separate from
`renderer_pygame.py` specifically so that swap doesn't touch either.

## Contents

- Quick start
- What it renders
- Configuration reference
- Testing
- What could not be verified here
- Design decisions and why
- Files

## Quick start

No board, no camera, no `Emotion/` instance -- opens a real window (or a
headless SDL surface) and plays a scripted demo visitor:

```
cd Animation
pip install pygame          # pyzmq NOT needed for --mock, see requirements.txt
python3 animation_service.py --mock
```

You should see: an idle face (slow eye drift, periodic blinking) for ~2s,
then eyes snap toward center-ish and a big gold-eyed smile (a "known"
visitor greeting), settling to plain teal attentive eyes tracking a fixed
gaze point, then idle again, then a second unknown visitor (plain teal
greeting smile, no gold) from the left, then idle. Ctrl+C or Esc to quit.

No display attached (e.g. this sandbox, or a headless CI box)? Render five
named expression states to PNG instead of opening a window:

```
python3 tools/render_smoke_test.py
```

Run the test suite (no pygame or pyzmq needed for any of it):

```
python3 tests/run_all.py
```

Against a real `Emotion/` instance:

```
pip install -r requirements.txt
python3 animation_service.py
# ANIM_ZMQ_ENDPOINT=tcp://<axon-hostname>:5556 python3 animation_service.py
#   only if this somehow runs on a different board than emotion_service.py
#   (unlikely -- see "Design decisions")
```

## What it renders

Four expressions, driven by `state.FaceAnimationState` (pure logic,
`Emotion/README.md`'s consumer rules 1/3/4 applied here — rule 2 is a
Kiosk/greetingd concern, this module never shows a name):

| Expression | When | Eyes | Mouth |
|---|---|---|---|
| `idle` | no face detected (or no signal at all) | slow ambient drift, occasional blink | neutral |
| `attentive` | face detected, past the greeting window | Lerp-tracks `gaze` every frame (rule 3) | neutral |
| `greeting_known` | rising edge (new `track_id`) AND `identity.status == "known"` with a name | gold, brief (`ANIM_GREETING_DURATION_S`, default 1.6s) | big smile |
| `greeting_unknown` | rising edge, any other identity status | teal, same duration | smile |

"Rising edge" and the greeting debounce are this module's own copy of
`Emotion/README.md` rule 4 (own `track_id` set, cleared on a
`face_detected:false` gap) — deliberately kept in step with
`Kiosk/greetingd`'s `GreetingDecider` behavior (same re-arm-on-gap rule)
even though the two don't share code, so a visitor who steps out of frame
and back gets a fresh greeting cue on *both* the kiosk screen and the face
LCD, not just one.

A small green dot in the top-left corner is a camera-active indicator —
same idea as `Kiosk/`'s Header camera dot, present whenever the `Emotion/`
signal is fresh (not stale), regardless of whether a face is currently
detected.

## Configuration reference

All via environment variables, `ANIM_*` prefix — see `config.py`.

| Variable | Default | Meaning |
|---|---|---|
| `ANIM_ZMQ_ENDPOINT` | `tcp://127.0.0.1:5556` | Where `Emotion/publisher.py` is bound |
| `ANIM_STALENESS_S` | `2.0` | Matches `Emotion/README.md` consumer rule 1 — keep in sync with `Kiosk/greetingd`'s `GREETING_STALENESS_S` if either changes |
| `ANIM_SCREEN_WIDTH` / `ANIM_SCREEN_HEIGHT` | `800` / `480` | **Placeholder, not a spec'd number** — the 10"x6" LCD's actual pixel resolution has never been confirmed, see "What could not be verified here" |
| `ANIM_FULLSCREEN` | `0` | Set `1` for the real deployment (`punch-animationd.service` does this) |
| `ANIM_TARGET_FPS` | `60` | Render loop rate |
| `ANIM_GAZE_LERP` | `0.25` | Matches `Emotion/examples/consumer_example.py`'s stand-in value |
| `ANIM_BLINK_MIN_INTERVAL_S` / `ANIM_BLINK_MAX_INTERVAL_S` | `2.5` / `5.5` | Randomized blink scheduling window |
| `ANIM_BLINK_DURATION_S` | `0.12` | |
| `ANIM_GREETING_DURATION_S` | `1.6` | How long the greeting cue holds before settling to `attentive` |
| `ANIM_IDLE_DRIFT_AMPLITUDE` / `ANIM_IDLE_DRIFT_PERIOD_S` | `0.15` / `6.0` | Idle ambient eye sway (deterministic sine drift, not random — see `state.py`) |
| `ANIM_WATCHDOG_INTERVAL_S` | `5.0` | systemd watchdog pet interval |

## Testing

```
python3 tests/run_all.py
```

29 tests, all pure logic:

- `test_state.py` — `FaceAnimationState`: expression transitions, greeting
  debounce/re-arm, gaze lerp convergence, idle drift bounds, blink
  scheduling. All with synthetic `now_s`, no wall clock, no randomness
  beyond an explicitly seeded `random.Random`.
- `test_layout.py` — `compute_frame`: pixel geometry (eye position/size,
  mouth curve direction, camera dot presence), no pygame import.
- `test_face_source.py` — staleness boundary, malformed-frame handling,
  and one real-thread end-to-end test against `MockSocket`.

`renderer_pygame.py` is **not covered** by this suite — see below.

## What could not be verified here

No face-LCD has been purchased (`Architecture/ARCHITECTURE.md` §8 has no
line item for this yet, and `Budget/ledger.md` has nothing under
`Animation`), and this is the module furthest from any prior design
review. Everything below needs real hardware or a human decision:

1. **The LCD's actual pixel resolution.** `800x480` is a common small-HDMI
   placeholder for a landscape panel at roughly the 10"x6" aspect ratio,
   not a number from a datasheet. `layout.py`'s geometry is written as
   fractions of `width`/`height` specifically so this is a one-line config
   change once real hardware is in hand, not a rewrite — but the *shapes*
   (eye size, spacing, mouth curve) have only been eyeballed at 800x480 via
   `tools/render_smoke_test.py`, never at the real resolution.
2. **How pygame actually gets pixels onto the LCD.** `SDL_VIDEODRIVER=kmsdrm`
   (in `punch-animationd.service`) assumes this owns a DRM device directly,
   with no X11/Wayland session running. That assumption could be wrong two
   ways: (a) AXON's GPU/display driver might not support KMS/DRM cleanly —
   unverified, no board; (b) if `Kiosk/`'s Chromium and this both need
   their own display *and* both run on AXON (per the compute-consolidation
   question `Architecture/ARCHITECTURE.md` §3 raises — whether AXON alone
   can run "face detection + Kiosk UI + Speech + face LCD together"), they
   may need to coexist under one windowing session instead of each owning
   bare DRM. Not designed here; flagged, not solved.
3. **Whether this runs on the same board as `Emotion/` at all.** Assumed
   throughout (see "Design decisions") because AXON has dual MIPI-CSI +
   triple HDMI, suggesting one board for perception + both displays. If
   that assumption is wrong, `ANIM_ZMQ_ENDPOINT` needs to point across the
   LAN instead of localhost, and the "why not a WebSocket bridge like
   Kiosk/greetingd" reasoning below would need revisiting.
4. **Real visitor timing/UX** — same caveat `Kiosk/greetingd/README.md`
   gives: whether a 1.6s greeting pulse and the blink/idle-drift constants
   feel natural needs a real camera, a real LCD, and real foot traffic.
5. **CPU/GPU cost of pygame + SDL alongside everything else AXON is being
   asked to run** — not measured. `Emotion/config.py`'s comment on
   `target_fps` already flags this board's tight compute budget once
   Navigation's marker detection is added too.

## Design decisions and why

**Direct ZMQ subscription instead of going through `Kiosk/greetingd`'s
WebSocket bridge, or building a browser-based face like `punch-kiosk`.**
`Kiosk/greetingd/README.md`'s own "Design decisions" section already argues
this: greetingd drops `gaze` on purpose because a Home-screen greeting has
no eyes to move, and it expects `Animation/` to "almost certainly run on
the same board as `Emotion/` and subscribe to the ZMQ topic directly...
rather than through a kiosk-specific WebSocket bridge." This module does
exactly that — `face_source.py` is a direct `zmq.SUB` client, no bridge
process, no browser, no second WebSocket port to manage.

**pygame instead of a browser page (unlike `Kiosk/` and, by extension, a
`Kiosk/greetingd`-style bridge).** Three reasons: (1) AXON is already being
asked whether it alone can run face detection + Kiosk UI (a full Chromium
instance) + Speech + the face LCD — adding a *second* Chromium instance
just to draw two circles and a curve would compete for the same budget
that question is trying to answer; a ~60fps pygame/SDL loop is far
cheaper. (2) The face LCD has no interactive/touch requirement — nothing
`punch-kiosk`'s React/DOM/CSS stack buys over a direct draw loop. (3) A
direct ZMQ subscription (previous decision) pairs naturally with a
same-process render loop; routing it back through a WebSocket into a
browser would reintroduce the bridge this was just built to avoid. This is
the single least-reviewed call in this module — flagged in "What could not
be verified here" item 2 for exactly that reason.

**Gaze Lerp'd here, not upstream.** Directly per `Emotion/README.md`
consumer rule 3 — `gaze` is deliberately unsmoothed at the source so a
15Hz publish rate and a 60fps render loop don't stack two lags.

**Own copy of the greeting-debounce logic instead of importing
`Kiosk/greetingd/face_client.py`'s `GreetingDecider`.** Same reasoning
`Speech/sdnotify.py` and friends give for duplicating `sdnotify.py` four
times now: independently deployable services on (possibly) different
boards shouldn't share a Python import across folders. The behavior is
kept in step by convention (both re-arm on a `face_detected:false` gap),
not by shared code.

**Idle eye drift is a deterministic sine wave, not random jitter.** Looks
like natural, slow attention-wandering rather than a twitch, and — as a
side effect — makes `test_idle_drift_stays_within_amplitude_bounds`
possible to write as an exact bound instead of a statistical one.

**Mouth is 5 points on a shallow quadratic-ish curve, not a bezier/arc
library call.** `pygame.draw.lines` through 5 points is legible at these
sizes (confirmed via `tools/render_smoke_test.py`) without adding a
dependency for it.

## Files

- `config.py` — `ANIM_*` env-driven settings
- `state.py` — `FaceAnimationState` / `RenderParams`, the animation state
  machine (read this first — it's the actual design)
- `layout.py` — pure pixel geometry, `RenderParams` -> `FrameLayout`
- `face_source.py` — direct ZMQ subscriber + staleness (rule 1) + `MockSocket`
- `renderer_pygame.py` — the only untested file, see above
- `animation_service.py` — entrypoint (`python3 animation_service.py [--mock]`)
- `sdnotify.py` — systemd readiness/watchdog, duplicated on purpose (see its docstring)
- `tools/render_smoke_test.py` — headless PNG snapshots of each expression, for eyeballing
- `punch-animationd.service` — systemd unit
- `requirements.txt`
- `tests/` — `python3 tests/run_all.py`, no pytest needed
