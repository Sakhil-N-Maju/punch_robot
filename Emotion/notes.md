# Emotion — facial emotion recognition and emotion-responsive behavior logic for the robot.

## 2026-07-08 — Module built: on-device emotion pipeline + output interface

### Pi assignment (DECISION — affects Animation/ and Kiosk/)

| Pi | Role | Runs |
|----|------|------|
| **Pi #1 — "Interaction Pi"** | 21.5" body touchscreen | Kiosk (Chromium/punch-kiosk), Speech |
| **Pi #2 — "Perception Pi"** | AI HAT+ mounted here | **Emotion service (this module)**, Navigation vision (AprilTag), Animation face-LCD state machine |

Rationale: there is one AI HAT+, so all NPU work lands on one Pi. The kiosk's
Chromium is the heaviest CPU/GPU load and deserves its own Pi (Kiosk notes
already flag blur-perf concerns). Putting **Animation on the same Pi as
Emotion** gives the face LCD the lowest-latency mood reaction (localhost),
while Kiosk reads emotion over the LAN — where a little latency is fine since
it only nudges tone. Navigation's AprilTag detection can share the camera/NPU
Pi later; the emotion loop budgets ~10 fps precisely to leave headroom.

Consequence for Animation/: subscribe to `tcp://127.0.0.1:5556`.
Consequence for Kiosk/: subscribe to `tcp://<perception-pi>:5556` (mDNS
hostname TBD when the Pis are set up; suggest `punch-perception.local`).

### Model approach (DECISION — no training from scratch)

Two-stage, both on the Hailo-8L NPU:

1. **Face detection: SCRFD-500M** from the official
   [Hailo Model Zoo](https://github.com/hailo-ai/hailo_model_zoo)
   ([precompiled HEF list](https://github.com/hailo-ai/hailo_model_zoo/blob/master/docs/PUBLIC_MODELS.rst)) —
   download the Hailo-8L HEF directly, no compilation needed. ~0.5 GFLOPs,
   single-digit-ms on the NPU.
2. **Emotion classification: FER+ (`emotion-ferplus-8`)** from the ONNX Model
   Zoo — 64×64 grayscale in, 8 classes out (neutral, happiness, surprise,
   sadness, anger, disgust, fear, contempt). The official Hailo zoo has **no
   emotion model** (confirmed by search of zoo docs + community forum), so
   this one ONNX must be compiled to HEF ourselves with the **Hailo Dataflow
   Compiler (DFC)** — x86 Linux only ([conversion guide](https://www.cytron.io/tutorial/raspberry-pi-ai-kit-onnx-to-hef-conversion)),
   cannot compile on the Pi. Use a lab PC or WSL2; calibration set = a few
   hundred unlabeled face crops (FER2013 public set is fine — calibration
   images are used transiently on the x86 box, never deployed to the robot).

   Compile sketch (DFC ≥3.27, target hailo8l):
   ```
   hailo parser onnx emotion-ferplus-8.onnx
   hailo optimize --hw-arch hailo8l --calib-set-path calib/ emotion-ferplus-8.har
   hailo compiler --hw-arch hailo8l emotion-ferplus-8_optimized.har   # -> ferplus.hef
   ```
   Fallback if FER+ quantizes badly: retrain-free alternates in the same size
   class are MobileNetV2-FER or ResNet18-FER from HuggingFace; same pipeline.

**Latency budget:** SCRFD ~5 ms + FER+ ~2 ms on NPU; capture + pre/post on
CPU dominate. Loop is throttled to 10 fps (100 ms period) — comfortably
under the 200 ms/frame target; the service logs a warning if a frame ever
exceeds 200 ms.

### Pipeline (built, in this folder)

```
Picamera2 (RGB, 640×480, RAM only)
  → letterbox 640×640 → SCRFD-500M on NPU → decode+NMS (scrfd.py)
  → largest face ≥48 px (the engaged visitor; others ignored)
  → padded crop → 64×64 gray → FER+ on NPU → softmax (ferplus.py)
  → EMA + hysteresis (smoothing.py): switch only if conf ≥0.45 AND
    margin ≥0.15 AND state held ≥1.2 s; no face for 2 s → neutral/idle
  → publish (publisher.py)
```

Files: `emotion_service.py` (entrypoint), `config.py` (all knobs, env-overridable),
`capture.py`, `hailo_runtime.py` (+mocks), `scrfd.py`, `ferplus.py`,
`smoothing.py`, `publisher.py`, `emotion.service` (systemd unit),
`examples/consumer_example.py`, `tests/`.

### Output interface spec (v1) — for Animation/ and Kiosk/

Transport: **ZeroMQ PUB/SUB** (brokerless — no mosquitto to babysit) plus a
**tmpfs JSON snapshot** for anything that prefers polling.

- Push: `tcp://<perception-pi>:5556`, topic `emotion`, multipart
  `[topic, json]`, ~10 Hz.
- Pull: `/run/punch/emotion.json` (atomic replace; RAM-backed, local to the
  Perception Pi — Animation can read it, Kiosk should use ZMQ).

Payload (labels only — never pixels):

```json
{
  "v": 1,                      // schema version, bump on breaking change
  "seq": 1234,                 // monotonic, detect gaps/restarts
  "ts": 1783498797.7,          // unix seconds
  "analyzing": true,           // false only in shutdown farewell → hide camera dot
  "face_present": true,
  "display_state": "happy",    // neutral | happy | surprised | sad | concerned
  "raw_label": "happiness",    // FER+ class (8), null when no face
  "confidence": 0.89,          // smoothed prob of raw_label, 0.0 when no face
  "probs": { "neutral": 0.05, "happiness": 0.89, ... }  // null when no face
}
```

Consumer rules (keeps coupling loose):
1. Drive behavior from **`display_state` only**; `raw_label`/`probs` are
   informational. New display states may be added — treat unknown as `neutral`.
2. **Staleness = 2 s without a message → act as neutral/idle.** Never latch a
   mood.
3. `analyzing` drives the subtle "camera active" UI indicator (Kiosk: small
   dot near the header; Animation: optional tiny iris glint).
4. Kiosk tone mapping suggestion: `sad`/`concerned` → gentler, shorter
   replies; `happy` → default; never mirror negativity back.

Mapping decision: FER+'s anger/disgust map to display state **`concerned`**,
not "angry" — a campus helper robot should respond to a frustrated visitor
with concern, not mirror the frustration. `contempt` (noisy class) → neutral.

### Privacy guardrails — how each is enforced

1. **No identification:** no recognition/embedding model anywhere; SCRFD's
   landmark outputs are explicitly discarded in `scrfd.py`; payload carries
   no per-person or tracking ID.
2. **No persistent storage:** frames/crops are process-memory numpy arrays
   only — zero image-write calls in the module (`grep -rn "imwrite\|imsave\|
   VideoWriter\|\.save(" Emotion/` comes back empty); the only artifact is
   the JSON label snapshot on tmpfs (RAM, cleared at boot); systemd unit
   adds `ProtectHome` + read-only system as a backstop.
3. **On-device only:** HailoRT local inference; the process makes no
   outbound connections — it only *binds* a listening ZMQ socket on the LAN.
4. **Transparency indicator:** `analyzing` flag in every payload (see rule 3
   above).

### Verification done here (no robot hardware in this environment)

- `tests/test_smoothing.py` — 6/6 pass (default-neutral, confident switch,
  never-guess-on-ambiguity, min-hold hysteresis, no-face grace→idle,
  anger→concerned mapping).
- `tests/test_scrfd.py` — 4/4 pass (decode geometry, threshold, NMS,
  landmark head ignored).
- End-to-end mock run: service + `examples/consumer_example.py` over real
  ZMQ — 120 msgs in 12 s (~10 Hz), state transitions smoothed, clean
  shutdown farewell (`analyzing:false`), atomic state file verified.

### Needs on-device validation (open items)

1. SCRFD HEF output tensor names/shapes — grouping is shape-based so it
   should survive zoo-version drift, but confirm with `hailortcli parse-hef`.
2. FER+ quantization accuracy after DFC compile — sanity-check with a few
   live faces; swap to MobileNetV2-FER if degraded.
3. Real per-frame latency on the Pi 5 + Hailo-8L (expected ≪200 ms).
4. Whether both HEFs can stay configured on the VDevice concurrently or need
   the multi-network scheduler (`HailoSchedulingAlgorithm.ROUND_ROBIN`) —
   matters once Navigation shares the NPU.
5. Camera hardware: no camera purchase is in the ledger yet (₹0 spent,
   ₹1,30,000 remaining as of today). If the team doesn't already have one, a
   Pi Camera Module 3 (~₹3,500–4,000) is needed — flag for Hardware/, **not
   spent here**.

Budget check: read `Budget/ledger.md` before this task — no entries; this
task spends nothing.

## 2026-08-17 — Scope change: face detection + greeting trigger, not emotion classification; AXON/RKNN, not Pi/Hailo

### Why

The robot's scope simplified from the original plan (full facial emotion
classification) to face detection + a warm/responsive greeting trigger (e.g.
"face detected and roughly facing the robot" -> greeting), and later (see
below) added consented one-shot recognition on top of detection. Both scope
changes were agreed to by Dr. Sarika (per Emo, 2026-09-03). Officially
approved documents still call the project "Emotion-Responsive" — see
`Architecture/ARCHITECTURE.md` §1: whether that title gets formally updated
is an open administrative question, separate from the (already-agreed)
scope itself.

Separately, compute moved from "2x Pi 5 + one shared Hailo-8L AI HAT+" to
AXON (Vicharak) as the primary board. AXON's NPU uses Rockchip's RKNN
toolchain (RKNNLite on-device, RKNN-Toolkit2 for offline model conversion),
not Hailo's HailoRT/DFC. These are two independent changes that happened to
land together; both are reflected below.

### What changed

- **Dropped:** emotion classification entirely. `ferplus.py` (FER+
  pre/post-processing) and `hailo_runtime.py` (Hailo wrapper) are removed
  from active use — moved to `Emotion/_to_delete/` because this sandbox
  can't run `rm` on files synced from your machine; please delete that
  folder yourself once you've glanced at it.
- **Kept and reused:** face detection. SCRFD-500M is still the model; only
  its runtime changed (Hailo HEF -> RKNN). `scrfd.py`'s decode/NMS/letterbox
  logic is unchanged (it's backend-agnostic — operates on plain numpy
  arrays grouped by output shape), only its docstring was updated to
  reference RKNN instead of Hailo.
- **New:** `rknn_runtime.py` replaces `hailo_runtime.py` — wraps
  `rknnlite.api.RKNNLite` the same way the old module wrapped HailoRT
  (`RKNNModel.infer()` mirrors the old `HailoModel.infer()` shape), plus a
  `MockDetector` for dev-machine testing (now sweeps a fake face
  left/center/right across the frame so position bucketing is exercisable
  without hardware).
- **New:** `smoothing.py`'s `EmotionSmoother` (8-class EMA + hysteresis) is
  replaced by `FaceTrigger` — much simpler: debounced `face_detected`
  bool + `position` ("left"/"center"/"right", null when no face). Same
  never-guess / no-flicker / graceful-no-face design goals, just no
  probability smoothing since there's no classifier output anymore.
- **Changed:** `capture.py`'s `PiCamera` (Picamera2/libcamera, Pi-specific)
  is replaced by `USBCamera` (OpenCV/V4L2). AXON isn't a Raspberry Pi, so
  Picamera2 doesn't apply; V4L2 is the safe default per the vendor hardware
  doc's CSI-vs-USB guidance (USB is the documented fallback). CSI capture
  on AXON is still unverified — flagged in `Architecture/ARCHITECTURE.md`
  §8, not solved here.
- **Changed:** `emotion_service.py`'s pipeline drops the classifier stage
  entirely (`build()` now returns just a camera + one detector, not a
  detector + classifier). Otherwise the loop structure (capture -> detect
  -> largest face -> smooth/trigger -> publish, throttled to target_fps) is
  unchanged.
- **Changed:** output payload (`publisher.py`, `config.py`). New shape:
  ```json
  {
    "v": 2,
    "seq": 1234,
    "ts": 1755000000.0,
    "analyzing": true,
    "face_detected": true,
    "position": "center"
  }
  ```
  `v` bumped to 2 (breaking change from the old emotion-classification
  payload) and ZMQ topic renamed `emotion` -> `face` (state file
  `emotion.json` -> `face.json`) so a stale v1 subscriber can't silently
  misinterpret the new shape. No real consumer exists yet (Animation/ and
  Kiosk/ haven't built anything against this interface), so there's nothing
  to migrate.
- **Updated:** `requirements.txt` and `emotion.service` — Hailo apt
  packages (`hailo-all`, `python3-picamera2`) replaced with RKNN guidance
  (`rknn-toolkit-lite2`, exact source/version TBD until AXON's OS image is
  finalized) + `opencv-python`/`python3-opencv` for camera capture.
- **Updated:** `tests/test_smoothing.py` rewritten for `FaceTrigger`
  (default-no-face, centered/left/right position, no-flicker-on-single-
  frame, brief-dropout-bridged, sustained-absence-clears). `tests/
  test_scrfd.py` untouched — the decode logic it tests didn't change.

### Verification done here

- `tests/test_smoothing.py` — 6/6 pass (new `FaceTrigger` behavior).
- `tests/test_scrfd.py` — 4/4 pass (unchanged decode/NMS logic, confirms
  the RKNN migration didn't touch it).
- **Not re-verified:** the old end-to-end ZMQ mock run (service +
  `examples/consumer_example.py` talking over a real socket). This sandbox
  has no network access to install `pyzmq`/`opencv-python`, so that check
  couldn't be repeated here. Re-run it on a machine with those packages
  before trusting the ZMQ wiring: `python3 emotion_service.py --mock` in
  one terminal, `python3 examples/consumer_example.py` in another.

### Needs on-device validation (open items, supersedes the old Hailo-era list)

1. `rknn-toolkit-lite2` install path on AXON — exact wheel/version isn't
   confirmed; get it from Vicharak's AXON SDK docs or the upstream
   `airockchip/rknn-toolkit2` releases once the board's OS image is set up.
2. SCRFD-500M -> `.rknn` conversion (RKNN-Toolkit2, offline on an x86 host)
   hasn't been done yet — only the Hailo HEF path existed before. Needs an
   ONNX source model, a calibration set (same FER2013-style face crops
   would work for detector calibration too), and a build/quantize pass
   targeting AXON's NPU.
3. Real per-frame latency on AXON (expected comfortably under the 200 ms
   budget given SCRFD-500M's ~0.5 GFLOPs, but unmeasured on this
   hardware).
4. Camera: still no camera purchase in the ledger (see Budget/ledger.md).
   CSI vs. USB undecided — `capture.py` currently assumes USB/V4L2 as the
   safe default; revisit if CSI is chosen instead.
5. End-to-end ZMQ verification (see above) — rerun once `pyzmq` is
   available.

`Architecture/ARCHITECTURE.md` §3–5 already reflect this state (written in
the same session as this change).

## 2026-08-19 — One-shot face recognition added; privacy guardrail replaced, not dropped

Implements the attached `face_module_build_prompt.md`, with three deviations
agreed with Emo before building (all three flagged, none silently changed).

### The conflict this task had to resolve first

The build prompt specifies face *recognition* — embeddings, a named identity
gallery, greeting people by name. This module documented the opposite as
non-negotiable (2026-07-08 §Privacy guardrails, and
`Architecture/ARCHITECTURE.md` §5): *"no identification; no
recognition/embedding model anywhere; SCRFD's landmark outputs are explicitly
discarded; payload carries no per-person ID."* Recognition needs all three
reversed. That is a project decision, not an implementation detail, so it was
put to Emo rather than assumed.

**Decision (Emo, 2026-08-19): proceed, and replace the blanket rule with a
narrower, enforceable one** rather than deleting it:

> Recognition is **consented enrolment only**. Nobody is enrolled by walking
> past. Enrolment is a deliberate offline act with a recorded consent entry.
> Anyone not enrolled is `unknown` forever and nothing about them survives
> the frame.

Enforced in code, not just prose: the service can read the gallery but never
writes to it (`emotion_service.py` never calls `Gallery.add`); `enroll.py`
refuses to run without `--consent-by`; only a 512-float embedding is stored,
never the photo; the gallery is 0600, outside the repo, and gitignored;
`enroll.py --forget NAME` deletes; `IdentityResolver.prune` drops all state
when someone walks away. Full posture in `README.md` §Consent policy.

**Resolved 2026-09-03:** Dr. Sarika approved both face detection and face
recognition in advance (confirmed by Emo) — no further sign-off needed. The
separate "Emotion-Responsive" naming question (`ARCHITECTURE.md` §1) is
still open. A visible sign near the robot explaining what the camera does is
still recommended.

### Deviations from the build prompt (agreed, with reasons)

1. **Detector stays SCRFD-500M** rather than switching to buffalo_l's
   `det_2.5g`. The prompt's own argument — a companion robot sees 1–3 faces
   at 0.5–2 m, so `det_10g` is oversized — applies more strongly to 500m,
   which is cheaper still and was already this repo's decision. All three
   variants are config values; `tools/benchmark.py` compares them on-device.
   `w600k_r50` is kept for recognition exactly as specified.

2. **No `multiprocessing` skeleton.** The prompt asked for a shared-memory
   frame ring plus animation/audio/motor processes, because CPython's GIL
   would not run three loops in parallel in one process. The reasoning is
   right; this repo already satisfies it differently. `Emotion/` is its own
   systemd service, `Kiosk/` is a React app in a browser, `Speech/` is a
   separate module, and motor control is on a **different board** (ShrikeFi,
   `ARCHITECTURE.md` §3) — separate OS processes share no GIL. A frame ring
   would also serve nobody: no consumer wants pixels, they want a ~200-byte
   JSON message. So the existing ZMQ + tmpfs interface was extended instead.
   The hook for adding a frame ring later is written down in README
   §Design decisions.

3. **Payload v3 is additive, not a new IPC mechanism** — `gaze`, `track_id`
   and `identity` were added to the existing v2 shape. A v2 consumer reading
   only `face_detected`/`position` keeps working. (Nothing consumes it yet.)

### What was built

New: `backends.py` (RKNN/ONNX/mock behind one interface — replaces
`rknn_runtime.py`, moved to `_to_delete/`), `guards.py`, `align.py`
(Umeyama), `tracker.py`, `recogniser.py`, `gallery.py`, `identity.py`,
`enroll.py`, `calibrate_threshold.py`, `README.md`, `tools/` (fetch_models,
capture_calib, convert_detector, convert_recogniser, verify_conversion,
benchmark), and five new test files.

Changed: `scrfd.py` now decodes the 5-point landmark head it used to discard
(alignment needs it) and returns a `Detection` NamedTuple; `smoothing.py`
gained the `gaze` target; `publisher.py` bumped to v3 with change-triggered
throttling; `emotion_service.py` became detect+track-every-frame with
recognition only on new/stale tracks; `config.py`, `capture.py`,
`requirements.txt`, `emotion.service`, `examples/consumer_example.py`
updated to match; `.gitignore` extended to cover gallery/model/calibration
artefacts (this repo is public).

Design choices worth remembering, all argued in README §Design decisions:
FP16 recogniser (ArcFace's same/different margin is ~0.1–0.2 cosine, small
enough for accumulated INT8 error to eat silently); INT8 detector (box drift
is invisible, and it runs every frame); recognition ~once per visitor rather
than per frame (~100× less recognition load, which is what makes FP16 free);
similarity not affine alignment (4 DOF cannot shear the face).

### The failure mode designed out

A documented RK3588 ArcFace deployment produced 99–100% similarity between
unrelated people — not from quantisation, but from NCHW-vs-NHWC and double
normalisation collapsing the input range to [-1.008, -0.992]. It raised no
error; it returned confident garbage. Mitigations: a single **uint8 contract**
enforced in `backends.py` (raw uint8 NHWC RGB in, application code never
normalises; the ONNX path adapts internally so call sites cannot confuse the
two), preprocessing constants defined once and imported by the conversion
scripts, `guards.assert_uint8_nhwc` + `assert_dynamic_range` on every
inference, a live `EmbeddingCollapseDetector`, and
`tools/verify_conversion.py`, which checks both fidelity to the ONNX baseline
(cosine ≥ 0.99) *and* that different inputs still give different outputs — a
collapsed model passes the first check alone.

### Verification done here

- `python3 tests/run_all.py` → **68/68 pass** (SCRFD decode + landmark decode,
  Umeyama against InsightFace's canonical `arcface_dst` reference values,
  similarity-not-affine, tracker ID stability/occlusion/reacquisition, gallery
  refusal policy, k-of-n voting + latching + re-verification, uint8/NHWC and
  dynamic-range guards, collapse detector, gaze normalisation).
- End-to-end mock run over **real ZMQ** (unlike the 2026-08-17 entry, `pyzmq`
  was installable this time): service + `examples/consumer_example.py`, 91
  messages in ~11 s, track IDs stable, identity `pending → unknown`, greeting
  debounced to once per track, gaze Lerp behaving, clean shutdown farewell
  (`analyzing:false`), atomic tmpfs state file, no orphaned processes.
- Enrolment CLI exercised against the mock backend: quality report, consent
  record written, `--list`, `--check`. Two real bugs were caught this way and
  fixed (numpy float32 is not JSON-serialisable — it would have crashed the
  service mid-loop on the first detected face).

### Needs on-device validation

Superseded and expanded — see `README.md` §"What could not be verified here",
which lists 14 items with the exact command to run for each. Nothing in this
module quotes a measured latency; `tools/benchmark.py` exists to fill those
blanks in.

Budget: this task spends nothing. Checked `Budget/ledger.md` first
(₹1,01,980.94 remaining as of 2026-08-19). **Still no camera in the ledger** —
this whole module has no hardware to run on yet, and recognition raises the
bar slightly over detection (wants ≥112 px faces at ~1–2 m, so ≥720p and
decent low-light). Flagged for `Hardware/`, not purchased here.

## 2026-08-25 — Hardware-review recommendations actioned; no new hardware, still

A hardware/architecture review of the module came in (nine recommendations,
mixing already-satisfied design points, concretely implementable software
gaps, and pure procurement/board-bring-up items). All nine are logged with
their disposition in `README.md` §"Hardware integration notes"; this entry
is the "what changed and why" for the ones that turned into code.

### What was built

- **Live pre-recognition pose gate.** `emotion_service.embed_and_match` now
  skips spending an embedding on a frame where the visitor is turned too far
  from the camera (`align.pose_asymmetry_ratio(track.det.kps) >
  Config.max_pose_ratio`, default 2.2×). Returning `None` here already meant
  "no usable evidence this frame, don't advance the vote window" for a bad
  warp; a bad pose now takes the same path, for free, because a skipped
  frame costs nothing and the vote window can just wait for a better one.
  `check_pose` in `enroll.py` and this new gate now both call
  `align.pose_asymmetry_ratio` — one function instead of two copies of the
  same three lines that could quietly drift apart.
- **Multi-photo enrolment.** `enroll.py --photo` takes one or more paths.
  Each is embedded (with its own flip augmentation) and the results are
  averaged and re-projected onto the unit hypersphere. Every photo must
  individually clear every quality gate — averaging combines several good
  views, it does not launder one bad one through several good ones, the
  same posture the single-photo gates already had. `--check` accepts
  multiple photos too, for dry-running a whole batch before enrolling.
  Gallery entries now store `source_photos`/`quality` as lists (was a
  singular `source_photo`/`quality` dict); nothing currently deployed reads
  the old singular fields, since nothing is deployed yet.
- **systemd watchdog.** New `sdnotify.py` — a ~60-line raw-socket sd_notify
  client, no `python-systemd` dependency (one UNIX datagram to
  `$NOTIFY_SOCKET`, silent no-op if that's unset, which covers every
  off-board/`--mock` run). `emotion_service.py` calls `ready()` once the
  pipeline is up, `watchdog()` once per loop iteration gated by
  `Config.watchdog_interval_s` (default 5 s) and placed *after* a frame is
  captured/processed/published, and `stopping()` in the shutdown path.
  `emotion.service` changed `Type=simple` → `Type=notify` with
  `NotifyAccess=main` and added `WatchdogSec=20`. Net effect: a hung V4L2
  read (the open CSI/USB item in `capture.py`) now gets killed and restarted
  by systemd instead of leaving a process that looks alive in `systemctl
  status` but never publishes again. Verified against a real UNIX datagram
  socket standing in for systemd (see `tests/test_sdnotify.py`): READY,
  periodic WATCHDOG, then STOPPING arrive in order; with `NOTIFY_SOCKET`
  unset every call is a no-op; a bad socket path fails closed, never raises.
- **Optional thermal soft-throttle.** `guards.ThermalGuard` + `guards.
  read_thermal_c`: reads a configurable Linux thermal-zone file
  (`EMOTION_THERMAL_ZONE`, empty by default = disabled — board images vary
  in which zone maps to the SoC/NPU and this repo isn't going to guess),
  warns approaching the throttle point, and halves the frame period above
  it until the reading drops back below the warn threshold. Cheap: the
  sysfs read only happens once per `check_interval_s` (default 5 s), not
  once per frame. Verified with a fake thermal-zone file and a fake clock
  (`tests/test_guards.py`) — parses millidegree and whole-degree readings,
  throttles above max, recovers below warn, and caches between checks.
- **Cleaner crash exit.** `emotion_service.main()` now wraps `run(Config())`
  in try/except and logs a single `log.exception(...)` line instead of
  letting an unhandled exception print a bare interpreter traceback to
  stderr. Same exit code (1), same `Restart=on-failure` behaviour — this is
  purely about `journalctl -u emotion` being readable when the NPU detector
  itself (not just the recogniser, which already had this) fails to
  initialise. The recogniser's existing loud-fail-to-detection-only
  behaviour (`build_recognition`) was already correct and is unchanged.
- **`.gitignore` re-added.** The 2026-08-19 entry above states ".gitignore
  extended to cover gallery/model/calibration artefacts" — but no
  `.gitignore` file exists in this folder as of this pass. Whatever caused
  that (not synced, dropped somewhere between sessions), the record was
  wrong and is corrected here rather than left standing: a new `.gitignore`
  covers `gallery*.json`, `identities/`, `*.onnx`, `*.rknn`, `models/`,
  `calib/`, `validation/`, the tmpfs state filenames, `__pycache__/`, and
  `_to_delete/`. Run `git status` before committing anyway, same advice
  README already gives.

### What was deliberately not built

**No automatic RKNN→ONNX/CPU fallback on init failure.** The review's
reasoning (NPU init can fail transiently) is sound, but the fix conflicts
with this module's one non-negotiable design stance: fail loudly, never
degrade quietly (see README "Design decisions"). A silent backend switch
changes accuracy characteristics without telling anyone, which is the exact
shape of bug the uint8 contract and the guards exist to prevent — and in
practice there's usually no `.onnx` file on the board to fall back to
anyway, since a production deploy only ships `.rknn` (see "Board setup from
scratch"). What ships instead is the clean logged exit above plus the
watchdog and `Restart=on-failure` that already existed: a transient failure
becomes a few seconds of visible downtime, not a silent behaviour change.

**No tracker/hysteresis re-tuning.** `EMOTION_TRACK_IOU_THR` and
`EMOTION_TRACK_MAX_MISSED` are already config, not hardcoded — the review's
concern (occlusion, glare) is real but tuning them against synthetic mock
frames would be theatre. This is item 16 needing real hardware, added to
README "What could not be verified here" alongside a new item 15 for
picking the right `EMOTION_THERMAL_ZONE` once a board exists.

**Camera sensor choice (MIPI-CSI + ISP 3.0 WDR vs. USB UVC) and boot storage
(NVMe/eMMC vs. microSD)** are procurement/board-bring-up decisions, not code
changes, and are recorded in README rather than actioned blind. Still no
camera in `Budget/ledger.md` as of this entry.

### Verification done here

`python3 tests/run_all.py` → **83/83 pass** (68 prior + 15 new: 3 pose-ratio
geometry tests in `test_align.py`, 6 thermal-guard/read_thermal_c tests and
3 pose-gate-delegation tests split across `test_guards.py`/`test_enroll.py`,
3 sdnotify subprocess tests). Manually re-ran, against the mock backend:
`emotion_service.py --mock` end-to-end over real ZMQ (unchanged behaviour,
now also confirmed to emit READY/WATCHDOG/STOPPING against a real UNIX
datagram socket standing in for systemd); `enroll.py --check` and full
enrol/list/forget with one photo (regression, still works) and with three
photos of the same synthetic identity (averages correctly, reports "3
photos", rejects the whole batch when one photo in the set is undersized);
`calibrate_threshold.py --write` against a small synthetic validation set
(unchanged, still produces a sane threshold + FAR/TAR report).

### Needs on-device validation

Unchanged list, now 16 items — see README "What could not be verified here".
Nothing here required new hardware to build or verify; the two genuinely
hardware-gated pieces (thermal zone path, watchdog timing margin) are the
two new rows.

## 2026-08-25 (cont'd) — real ONNX models fetched and verified; bulk enrolment

Same day, follow-on to the entry above: Emo asked to actually test against a
real photo rather than the mock backend, which is the right question --
`EMOTION_MOCK`'s detector fakes a face on every frame regardless of image
content, so nothing above had touched a real model's actual accuracy.

- **`tools/fetch_models.py --out ./models` was run for real** (this sandbox
  has outbound internet to GitHub releases) and pulled real
  `det_500m.onnx` (2.5 MB), `det_10g.onnx` (17 MB, unused), and
  `w600k_r50.onnx` (167 MB) from InsightFace's official release archives.
  This is the first time in this module's history that a real model file
  has existed anywhere in the build environment.
- **Sanity check passed**: `EMOTION_BACKEND=onnx` pointed at the real
  `det_500m.onnx`, run against `enroll.py --check` on a synthetic
  gray-circle test image (no actual face), correctly returned "no face
  found" -- unlike the mock backend, which would have happily pretended
  there was one. This is real SCRFD actually looking at pixels, not a stub.
- **New: `tools/bulk_enroll.py`**, for enrolling several people from one
  folder in a single pass -- Emo's actual use case (~10 photos, filenames
  as person names). Supports two auto-detected layouts: one subfolder per
  person (matches `calibrate_threshold.py --validation`'s existing
  convention), or flat files grouped by stripping a trailing `_N`/`-N`/`
  (N)` counter so multiple photos of one person can sit loose in the same
  folder ("Alice_1.jpg", "Alice_2.jpg" -> person "Alice"). `--dry-run` runs
  every quality gate and prints the discovered grouping without writing
  anything -- meant to be run first, always, so a mis-grouped name (a real
  person's name that happens to end in a digit, e.g. "Room 2") gets caught
  by a human before it's baked into a gallery entry.
  `enroll.py`'s per-photo-averaging logic was extracted into a new
  `enrol_person()` function so the CLI's `--photo` path and this bulk path
  share one implementation instead of two that could drift. Consent is
  still mandatory (`--consent-by`), but the tool's docstring is explicit
  that one `--consent-by` covering a whole batch is for standing up a
  *local test* gallery quickly, not a substitute for `enroll.py`'s
  per-person consent on the gallery the robot actually ships with.
- **New README section**, "Testing with real photos, no board": the
  concrete `fetch_models.py` -> `EMOTION_BACKEND=onnx` -> `enroll.py`/
  `bulk_enroll.py` -> `calibrate_threshold.py` walkthrough, so this doesn't
  have to be reconstructed from scattered mentions each time someone wants
  to test off-board.

### Verification done here

`python3 tests/run_all.py` -> **89/89 pass** (83 prior + 6 new
`test_bulk_enroll.py` cases for the folder-grouping logic, filesystem-only,
no images needed). Manually verified end-to-end against the **real**
ONNX models: `bulk_enroll.py --dry-run` and a real enrol run over two
synthetic-but-multi-photo "people" in both supported folder layouts
(subfolder-per-person and flat-with-counter) using the mock backend to
stand in for "there is a detectable face here" (since no real human photo
was available in this sandbox), confirming the discovery, per-person
averaging, partial-failure handling (one person's bad photo doesn't block
another person's good ones), and gallery JSON shape (`source_photos`/
`quality` as lists) all work. Separately confirmed, with the **real**
detector and no mock involved, that a non-face image is correctly rejected
rather than accepted.

### Needs on-device validation

Unchanged, still 16 items. The one thing this entry adds outside that list:
nobody has yet run any of this against a real human face -- only against
real models with synthetic (non-face) or mock-backend test images. That is
the next concrete step, waiting on Emo's photos.

## 2026-08-25 (cont'd 2) — documentation pass before team handoff

No code changes. Emo asked, as a genuine question, why this module does
one-shot embedding + nearest-neighbour recognition instead of training a
per-person classifier -- a good question that exposed a real documentation
gap: README "Design decisions and why" argues about *which* recogniser and
quantisation to use, but never wrote down *why an embedding approach at
all*, even though that choice is upstream of everything else in
`gallery.py`/`identity.py`/`enroll.py` and is the reason enrolment can be a
one-photo, zero-training, offline CLI command in the first place.

Added a new lead entry to README "Design decisions and why" covering: why a
closed-set softmax classifier doesn't fit (fixed class count means
retraining to add/remove anyone; needs many images per class; cannot
produce a calibrated "unknown" the way nearest-neighbour-plus-threshold
can, which is directly this module's core failure mode); why ArcFace's
margin-loss embedding does fit (frozen generic model, enrolment is a
forward pass, "unknown" is a real tunable decision via
`calibrate_threshold.py`/`gallery.py`'s margin check, and the gallery can
live as a small file outside the repo instead of being fused into model
weights the way a classifier's final layer would be); and the honest
counter-case (a classifier could edge out accuracy for a small, fixed,
never-changing, richly-labelled population, which describes basically no
real deployment of this robot).

Also did a full consistency pass on README before handoff: TOC entries
against actual headings (all 15 resolve correctly), the `EMOTION_*` config
table, the Files table, and the "X unit tests" count in two places -- all
confirmed current at 89. `notes.md`'s own historical test-count mentions
(68/68, 83/83 in earlier dated entries) were deliberately left as-is: this
changelog records what was true at each point in time, not a running total.

Re-synced files that a mid-session bridge drop had only delivered as chat
attachments, not written to disk: `enroll.py` (the `enrol_person()`
refactor), `tools/bulk_enroll.py`, `tests/test_bulk_enroll.py`, plus this
file and `README.md`. Confirmed via `device_list_dir` that everything else
from the two prior 2026-08-25 entries had in fact landed correctly.

### Verification done here

`python3 tests/run_all.py` -> **89/89 pass** (no test changes this entry,
confirming the doc-only edits didn't touch any code path). No new
on-device-validation items.

## 2026-08-28 — Merged the `face_detection/` duplicate into this folder

Emo pointed at a `face_detection/` folder at the repo root, described as a
face-detection model a friend had contributed, and asked whether it should
replace what's here. It turned out to be a byte-for-byte copy of this
folder (`Emotion/`) plus the exact set of changes the two 2026-08-25 entries
above describe -- same filenames, same design language, same references to
"Emo" and to this module's own README sections. Whatever produced it (most
likely an earlier session's edits landing in a new sibling folder instead
of overwriting this one -- see `device_bash_file_writes.md` in project
memory for a related sync failure mode), it was not a second, independent
implementation to evaluate against this one; it *was* this one, further
along.

Diffed the two trees file-by-file rather than assuming: `align.py`,
`config.py`, `emotion.service`, `emotion_service.py`, `enroll.py`,
`guards.py`, plus this file and `README.md` differed (all in the direction
described above); `sdnotify.py`, `tools/bulk_enroll.py`, and three test
files were net-new; every other file (`gallery.py`, `identity.py`,
`scrfd.py`, `tracker.py`, `backends.py`, `capture.py`, `recogniser.py`,
`smoothing.py`, `calibrate_threshold.py`, `requirements.txt`, everything
under `tools/` and `examples/` not named above) was byte-identical.

Copied the newer/changed files over their counterparts here, added the
three new test files and `tools/bulk_enroll.py` and `sdnotify.py`, then
deleted `face_detection/` rather than leaving a second copy of the same
module to drift out of sync in a public repo. Folded its `.gitignore`
(`gallery*.json` wildcard, `face.json`/`emotion.json` tmpfs-snapshot
patterns) into the repo root `.gitignore` instead of adding a second
`.gitignore` file, since the root one already covers everything else this
module needs ignored.

### Verification done here

`python3 tests/run_all.py` -> **89/89 pass**, from this folder, after the
merge and after deleting `face_detection/` -- confirms nothing was lost or
left pointing at the old location.
