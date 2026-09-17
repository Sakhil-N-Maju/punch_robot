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

## 2026-09-17 -- tools/face_preview.py: watch the face move, no board needed

Per Emo: wanted a face animation script to look at. `tools/render_smoke_test.py`
already covered *still* frames (one PNG per expression); what was missing was
anything that showed the face **over time** -- blink cadence, gaze lerp,
breathing sway, and how one expression hands off to the next.

`tools/face_preview.py` drives the real pipeline (`state.py` -> `layout.py` ->
`renderer_pygame.py`) from a scripted visitor timeline. It owns only the face
*signal*, standing in for Emotion/'s publisher, and deliberately does not
import `animation_service.py` or `face_source.py` -- so it needs no zmq, no
sdnotify, no camera, no AXON. Two modes: a live pygame window with keys that
inject signals (`n`/`u`/`k`/`p` for nobody/unknown/known/late-recognition,
`m` for mouse-driven gaze, arrows to scrub), and `--gif` for a headless
animated GIF via SDL's dummy driver, seeded so output is reproducible.
Pillow is needed only for `--gif`.

**Finding, unresolved -- the gold greeting may be unreachable in practice.**
`state.py` picks the greeting kind on a track's rising edge (README consumer
rule 4) and adds the track to `_greeted_tracks` immediately. So a visitor
whose *first* published message carries `identity.status="pending"` gets
`greeting_unknown`, and `greeting_known` never fires for them even when
recognition resolves 200ms later -- there is no second rising edge. Scene 6 of
the preview timeline (`late`) reproduces this next to scene 4 (identity known
from the first message) for direct comparison; confirmed by stepping the state
machine over that window: only `attentive` and `greeting_unknown` appear.
Whether this bites depends on whether Emotion/ ever publishes a face before
its identity resolves -- unconfirmed, and `animation_service.py`'s own
`_MOCK_SCRIPT` assumes it does (its track 1 starts `pending`). If it does, the
fix is a re-decision on identity transition, not on the rising edge alone.
Not changed here: that is a behaviour decision, not a preview concern.

**Also visible now that it moves:** the `smile` mouth curve
(`layout.py`, `curve=0.3`) reads as almost flat at 800x480 -- the difference
between `neutral` and `smile` is a few pixels of sag at the centre. Worth
raising the curve constants or giving the mouth a thicker stroke once the real
LCD resolution is known.

## 2026-09-17, later same day -- face design detail pass

Per Emo: "give more detailing to the design". The face was two flat
ellipses, a hairline mouth and a flat near-black fill. Changed `layout.py`
(geometry + palette) and `renderer_pygame.py` (compositing); `state.py` and
the whole signal path are untouched, so nothing about *when* an expression
appears changed -- only what it looks like.

Added, in rough order of how much they buy:
- **Eyebrows.** Arched polylines above each eye, with per-expression lift,
  tilt and opacity from the new `_EXPRESSION_STYLE` table. Far and away the
  biggest readability win per pixel: idle vs attentive was previously only
  a ~25-unit color shift that nobody would notice across a hall.
- **Rounded-rectangle eyes** (`corner_radius`) instead of bare ellipses,
  with a lighter rim outline, a glass "sheen" band across the top, and two
  specular highlights that shift slightly against the gaze (parallax) so
  the eye reads as curved rather than as a sticker.
- **Glow/bloom** behind each eye, brighter as Punch pays more attention.
- **Cheek warmth** patches during a greeting; gold for a known visitor.
- **Background gradient + vignette** instead of a flat fill.
- **Mouth**: deeper curve (the old `smile` was ~7px of sag at 800x480 --
  the flat-smile problem noted this morning), 9 sample points instead of 5,
  a stroke that scales with the panel instead of being 3px forever, rounded
  caps and joints, a narrower neutral, and a faintly cyan off-white instead
  of pure white so it belongs to the same light as the highlights.

Two renderer-level changes worth knowing about:
- **Supersampling** (`ANIM_SUPERSAMPLE`, default 2): the whole face is drawn
  offscreen at 2x and scaled down once per frame. pygame has no antialiased
  fill and this face is all curves, so at 1x every corner and brow end is a
  staircase. `ANIM_SUPERSAMPLE=1` turns it off.
- **Glow started as stacked flat rings and looked like onion rings.**
  Uniform-alpha shapes stacked never read as a falloff, however many you
  use. Replaced with a single sprite blurred by scale-down-then-up and
  cached per (color, size, alpha) -- both smoother *and* 3x faster than the
  6-ring version (41 -> 117 fps in the cloud container at 800x480, 2x
  supersampled). The cheek patches go through the same helper.

`ANIM_DETAIL=0` falls back to the old flat two-ellipse face, deliberately
kept working as the cheap path if the board turns out to be frame-starved.

**Not yet measured on real hardware.** The fps numbers above are from a
cloud container CPU, which tells us nothing reliable about AXON -- and no
LCD has been bought, so the 800x480 panel size is still the placeholder
from `config.py`. Before trusting the defaults on-device: run
`tools/face_preview.py` on AXON, watch for dropped frames at
`ANIM_TARGET_FPS=60`, and if it can't hold it, try `ANIM_SUPERSAMPLE=1`
first (biggest single saving) and `ANIM_DETAIL=0` only if that isn't
enough.

All 34 existing tests still pass unchanged: every new field on `EyeLayout`
/ `FrameLayout` / `MouthLayout` has a default, and the eye/mouth/camera-dot
numbers the tests pin are the same ones they always were.

## 2026-09-17, later still -- Emo's base face wired in (ANIM_RENDERER=sprites)

Emo sent a base face she designed: neon cyan ring eyes with a white
highlight dot, arched brows, a small smile. It arrived as ONE flattened
1774x887 RGB image on opaque black -- not as separate parts. Flagged that,
then cut it up rather than sitting on it, because the parts have to move
independently (gaze, blink, breathing) and a flat render can't.

### What was added

- `tools/slice_base_face.py` -- cuts the render into parts and writes
  `assets/`. Re-run it on new art.
- `sprite_layout.py` -- pure geometry, the sibling of `layout.py`: where
  each part goes. No pygame, same as layout.py, for the same reason.
- `renderer_sprites.py` -- blits them. Same render/pump_events/close
  interface as `renderer_pygame.py`.
- `renderers.py` -- `make_renderer(config)`, picked by `ANIM_RENDERER`
  (`drawn`, the default, or `sprites`). `animation_service.py` and
  `tools/face_preview.py` now both go through it;
  `tools/face_preview.py --renderer sprites` previews the art.

`state.py` and the whole signal path are untouched. The two renderers are
a look, never a behaviour: same RenderParams, same timings, same states.

### Two things the slicer gets right that are worth not re-deriving

**The art is already premultiplied alpha.** It is emissive-on-pure-black,
so `alpha = max(r,g,b)` and `colour = pixel * 255 / alpha` recovers a
straight-alpha sprite that, blitted over a dark background, reproduces the
original pixel for pixel -- glow tail included. Nothing is redrawn or
guessed, and no one has to re-export with transparency for this to work.

**Box crops steal the neighbours' glow.** First version cropped each
part's threshold bounding box plus 48px of padding, which swallowed the
top of the eye's halo into the brow sprite. Invisible in a still, obvious
the moment the brow moved: a bright smear hanging under it. Fixed by
thresholding for seeds and then assigning every pixel to its NEAREST seed
(distance transform), so overlapping haloes are split down the middle and
each part carries only its own light.

### Fitting the art to a panel it wasn't drawn for

Her canvas is 2.00:1; the panel is 10"x6" = 1.67:1. Fitting the face's
bounding box to the panel scaled the eyes to 54% of panel height when she
drew them at 37% -- because her canvas has deep empty margins that a
bounding box throws away, and those margins are composition, not waste.
Now: scale so the canvas COVERS the panel (the overflow is empty margin
and gets cropped, ~9% off each side, all of it black), clamped so the face
can't be pushed off a panel with a very different aspect. Her proportions
survive exactly; the code contributes only the motion.

Positions come from `assets/anchors.json` -- the artwork's own anchors --
not from `layout.py`'s fractions, which were invented before there was any
art. Tinting is baked per expression at slice time, so the board still
needs only pygame (numpy/scipy/Pillow are the slicer's, dev-machine only).

### What is a placeholder, and what is missing

- `mouth_neutral` and `mouth_big_smile` are her smile scaled (flattened /
  enlarged). The base render has one mouth. The service prints a warning
  naming them at startup and `assets/README.md` says so too.
- **There is no closed-eye shape, and a ring does not blink.** Squashing
  it vertically collapses it to a flat outline with a hole in it. Needs a
  drawn arc, swapped in below an openness threshold, instead of a squash.
- **No pupil.** Her eye is a hollow ring, so gaze currently moves the
  whole eye a few percent of panel width. A separate pupil/iris part
  moving inside the ring would read far more alive -- worth asking before
  she draws more.
- Her cyan (~#00C9C9) is brighter than the kiosk's brand turquoise
  (#2DD4BF). Left as drawn; the `attentive` and gold tints come from
  `layout.EXPRESSION_EYE_COLOR` and do apply.

### .gitignore narrowed, deliberately

`.gitignore` had a bare, repo-wide `assets/` rule written for Emotion/'s
enrolment media. That also hid `Animation/assets/`, which is face artwork
with nothing identifying anyone in it. Added `!Animation/assets/` +
`!Animation/assets/**` immediately after it, with a comment explaining the
scope. `Emotion/assets/` is still ignored -- verified both ways with
`git add -n` before committing, not just by reading the patterns.

Renamed `layout._EXPRESSION_STYLE` / `_EXPRESSION_EYE_COLOR` to public
`EXPRESSION_STYLE` / `EXPRESSION_EYE_COLOR` so the sprite path and the
slicer share one source of truth for per-expression mood and colour. All
34 tests still pass.

## 2026-09-17, evening -- real mouths, real blink, and a gaze that saccades

Emo sent three more renders (neutral mouth, big smile, closed eyes) with
two instructions: **make the gazing more natural**, and **don't change the
colour or remove the glow**.

### Her colour and glow, left alone

Per-expression tinting is now OFF by default. `tools/slice_base_face.py`
only writes recoloured copies with `--tints`, and `renderer_sprites.py`
loads the untinted part unless `anchors.json` says tints exist. All four
expression states now wear the cyan she drew.

The cost, stated plainly: `greeting_known` no longer has gold eyes, so a
recognised visitor reads only through the brows and the big smile. Turning
it back on is `slice_base_face.py --tints`, nothing else.

The brows were also being dimmed to alpha 105 in idle by
`layout.EXPRESSION_STYLE` -- a half-transparent brow is a colour change in
all but name. Remapped to 200-255 in `sprite_layout.py`, so expression
still reads in the brows without fading her art.

### Real parts, no placeholders left

- `mouth_neutral` <- neutral.png, `mouth_big_smile` <- big_smile.png. The
  scaled stand-ins are gone.
- `eye_closed_left/right` <- closed_eyes.png. The blink no longer squashes
  the ring flat; below `_CLOSED_BELOW` openness the renderer swaps to her
  drawn closed eye.
- `pupil_left/right` -- the white highlight is now its OWN sprite, cut out
  of the eye ring. This is what makes the gaze work (below).

The slicer now reads several renders and knows which part comes from
which, and it **checks that shared parts agree across renders**. That check
immediately caught something real: the brows in `closed_eyes.png` sit ~40px
lower than in the open renders. Not a mistake -- that is Emo drawing the
brows dropping with a blink. Only the closed eyes are taken from that file,
and `sprite_layout.py` reproduces the drop in code
(`_BROW_BLINK_DROP_FRAC`) so it applies to a blink from any expression.

### "More natural gazing" -- two changes, one per layer

**1. Motion (`state.py`): saccades, not a lerp.** The old model moved the
eyes toward the target by a constant fraction every frame. Smooth -- and
smooth is the problem: real eyes don't glide, they flick (40-150ms
ballistic) and then hold almost still. Measured step response, target
jumping 0 -> 0.8:

    saccade   0.31 0.53 0.68 0.76 0.79 0.80 0.80 ...   settles in ~67ms
    lerp      0.20 0.35 0.46 0.55 0.61 0.66 0.69 ...   still creeping at 250ms

Ease-out with a small overshoot-and-correct, duration scaled by distance.
Under the threshold it's a fixation: a slow approach plus a deterministic
microtremor (two detuned sines per axis, added to the OUTPUT so it can't
accumulate into drift). The fixation approach is now per-SECOND rather than
per-frame -- the old lerp silently ran at a different speed at 30fps than
at 60. `ANIM_GAZE_MODEL=lerp` restores the old behaviour exactly.

**2. Layering (`sprite_layout.py`): the face is not one rigid sticker.**
Gaze moves the eye 100%, the highlight 72% (so relative to the eye it
slides the *other* way -- which is how a reflection behaves on a rotating
sphere, and is what sells the eye as round rather than flat), the brows
45%, the mouth 15%. That last one suggests the head turning with the eyes
instead of the eyes swimming in a frozen face.

`tools/face_preview.py`'s scripted visitor was also wrong for judging any
of this: it moved the gaze target along a smooth sine, so the eyes never
had to *decide* anything. Replaced with piecewise-constant dwell positions
plus face-box jitter, which is much closer to what Emotion/ actually
publishes (a face-box centre, which jitters frame to frame even when nobody
moves).

All 34 tests still pass, including the two that pin gaze behaviour. The
idle path clamps its output to the drift envelope explicitly, because a
saccade's overshoot could otherwise poke a hair through the bound that
`test_idle_drift_stays_within_amplitude_bounds` asserts -- the clamp is
noted in the code as pinned by that test.

### Still open

- No hardware measurement of any of this; no LCD bought.
- The gold recognition cue is off (above) -- a design decision for Emo.
- Blinks are still independent of saccades. Real blinks often ride along
  with a large gaze shift; coupling them would be a few lines in `state.py`
  if it's wanted.
