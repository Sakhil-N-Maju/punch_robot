# Emotion/ — face detection, tracking, gaze, and one-shot recognition

The camera-facing service for the Punch robot. Runs on AXON (Vicharak,
RK3588), publishes a small JSON signal over ZMQ, and never sends a pixel
anywhere.

```
camera ──► detect (SCRFD, every frame) ──► track (IoU, every frame) ──┬─► gaze  ──► Animation/
                                                     │                └─► trigger ─► Kiosk/, Speech/
                                                     └─► align + embed (ArcFace, once per person)
                                                                  └─► gallery match ──► name
```

Naming note: the folder is called `Emotion/` for continuity with the
officially approved project title ("Emotion-Responsive Social Interaction
Robot"). There is no emotion classification in here and has not been since
2026-08-17 — see `Architecture/ARCHITECTURE.md` §1.

---

## Contents

1. [Quick start](#quick-start)
2. [Consent policy](#consent-policy) — read before enrolling anyone
3. [Output interface (v3)](#output-interface-v3)
4. [Board setup from scratch](#board-setup-from-scratch)
5. [Version pinning](#version-pinning)
6. [Model conversion procedure](#model-conversion-procedure)
7. [The uint8 contract](#the-uint8-contract)
8. [Enrolment: what makes a good reference photo](#enrolment-what-makes-a-good-reference-photo)
9. [Threshold tuning](#threshold-tuning)
10. [Testing with real photos, no board](#testing-with-real-photos-no-board)
11. [Configuration reference](#configuration-reference)
12. [Troubleshooting the silent failures](#troubleshooting-the-silent-failures)
13. [Hardware integration notes](#hardware-integration-notes)
14. [What could not be verified here](#what-could-not-be-verified-here)
15. [Design decisions and why](#design-decisions-and-why)

---

## Quick start

On any laptop, no models and no camera needed:

```bash
cd Emotion
python3 tests/run_all.py                 # 89 unit tests, no hardware
python3 emotion_service.py --mock        # terminal 1: fake camera + fake models
python3 examples/consumer_example.py     # terminal 2: watch the payload
```

On AXON, once the models are built (see below):

```bash
python3 emotion_service.py               # real camera, real NPU
python3 emotion_service.py --no-recognition   # detection/gaze only
```

Off-board with real models but no NPU (x86 or aarch64, CPU only):

```bash
EMOTION_BACKEND=onnx EMOTION_DETECTOR_ONNX=models/det_500m.onnx \
EMOTION_RECOGNISER_ONNX=models/w600k_r50.onnx python3 emotion_service.py
```

---

## Consent policy

**Changed 2026-08-19.** This module previously carried a blanket "no
identification, ever" guardrail. Adding one-shot recognition reverses that,
so it is replaced with an explicit and narrower rule rather than quietly
dropped:

> **Recognition is consented enrolment only.** Nobody is enrolled by walking
> past the robot. Enrolment is a deliberate, offline act performed by a
> person with a name and a recorded consent entry. Anyone not enrolled is
> `unknown` forever, and nothing about them survives the frame they appeared
> in.

Concretely, and enforced in code:

| Rule | Where it is enforced |
|---|---|
| No auto-enrolment. The service can read the gallery; it can never write to it. | `emotion_service.py` never calls `Gallery.add` |
| Every entry records who consented, when, and how | `enroll.py` refuses to run without `--consent-by` |
| No photographs are stored — only a 512-float embedding | `enroll.py` writes `embedding`, never the image |
| The gallery lives outside the repo and is not world-readable | default `/opt/punch/identities/`, chmod 0600, in `.gitignore` |
| Deletion is one command | `python3 enroll.py --forget "Name"` |
| Live embeddings are never retained past the frame | `identity.IdentityResolver.prune` |
| The robot never guesses a name | `gallery.match` returns `unknown` on any ambiguity |

**This repository is public. Never commit `gallery.json`, model files,
calibration frames, or validation photos.** `.gitignore` covers all of them;
check `git status` before committing anyway.

One thing still needing a human decision, not a code change:

- **Tell visitors.** A visible sign near the robot saying what the camera
  does costs nothing and is the difference between a demo people enjoy and
  one they feel surveilled by. The `analyzing` flag in the payload exists so
  the kiosk UI can show a camera-active indicator too.

(Dr. Sarika's sign-off on face recognition — previously listed here as
open — was confirmed 2026-09-03: she approved both detection and
recognition in advance.)

Sign-off is in hand (see above), but you can still run with
`EMOTION_RECOGNITION_ENABLED=0` (or `--no-recognition`) any time you want
detection-only behaviour: `identity.status` is `"disabled"` and no embedding
is ever computed.

---

## Output interface (v3)

Transport: **ZeroMQ PUB/SUB** (brokerless — nothing to babysit) plus a
**tmpfs JSON snapshot** for anything that prefers polling.

- Push: `tcp://<axon>:5556`, topic `face`, multipart `[topic, json]`.
- Pull: `/run/punch/face.json` (atomic replace; RAM-backed, gone on reboot).

```json
{
  "v": 3,
  "seq": 1234,
  "ts": 1787155080.257,
  "analyzing": true,
  "face_detected": true,
  "position": "center",
  "gaze": {"x": -0.21, "y": 0.37},
  "track_id": 7,
  "identity": {"status": "known", "name": "Dr. Sarika S", "score": 0.612}
}
```

| Field | Meaning |
|---|---|
| `face_detected` | Debounced. Already hysteresis-filtered; do not add your own. |
| `position` | `left` / `center` / `right` / `null`. Coarse, for the greeting heuristic. |
| `gaze` | Newest bounding-box centre, `[-1, 1]`, origin at frame centre. `null` when no face. |
| `track_id` | Stable per visitor. Use it to debounce greetings. |
| `identity.status` | `known` / `unknown` / `pending` / `disabled` / `unavailable` |

**Consumer rules** (also in `examples/consumer_example.py`, which implements
all four):

1. **Staleness**: no message for ~2 s → treat as `face_detected: false`.
   Never latch a face, a gaze target, or a name.
2. **Only use `identity.name` when `status == "known"`.** `unknown` means
   "we looked and it is not anyone we know" → greet warmly and anonymously.
   `pending` means "still deciding" → say nothing yet. `unavailable` means
   the recogniser failed to load → there is no identity information at all.
3. **`gaze` is a raw target, not a position.** Lerp toward it in your own
   render loop. It is deliberately unsmoothed here so 15 Hz publishing and
   60 fps animation do not stack two lags on top of each other.
4. **Debounce your own greeting** on your rising edge — a new `track_id`, or
   a `face_detected: false` gap.

v3 is additive over v2: a v2 consumer reading only
`face_detected`/`position` keeps working. Nothing consumes this yet —
`Animation/` and `Kiosk/` have not been built against it.

---

## Board setup from scratch

Assumes a fresh AXON with Vicharak's OS image.

```bash
# 1. Basics
sudo apt update
sudo apt install -y python3-venv python3-pip python3-opencv v4l-utils

# 2. Confirm the camera enumerates (CSI vs USB is still open — ARCHITECTURE §8)
v4l2-ctl --list-devices

# 3. Confirm the NPU driver is present and note its version — you need this
#    number to pick the matching RKNN-Toolkit2 on the host.
sudo cat /sys/kernel/debug/rknpu/version    # or: dmesg | grep -i rknpu

# 4. Project venv, with system packages visible so the apt OpenCV is reachable
python3 -m venv --system-site-packages /opt/punch/venv
/opt/punch/venv/bin/pip install numpy pyzmq

# 5. RKNN on-device runtime. Get the wheel matching AXON's Python version
#    from Vicharak's AXON SDK, or from
#    https://github.com/airockchip/rknn-toolkit2 (rknn_toolkit_lite2/packages/)
/opt/punch/venv/bin/pip install rknn_toolkit_lite2-<ver>-cp3XX-*.whl

# 6. Runtime library. librknnrt.so must come from the SAME toolkit release.
sudo cp runtime/Linux/librknn_api/aarch64/librknnrt.so /usr/lib/
sudo ldconfig

# 7. Deploy
sudo mkdir -p /opt/punch/{models,identities}
sudo cp -r Emotion /opt/punch/
sudo cp Emotion/emotion.service /etc/systemd/system/
sudo systemctl enable --now emotion
journalctl -u emotion -f
```

---

## Version pinning

**The host's RKNN-Toolkit2 version must match the board's `librknnrt.so` and
`rknn_toolkit_lite2`.** A mismatch does not produce a clear error; it
produces cryptic runtime failures or, worse, a model that loads and returns
wrong numbers. Pin all three and record them here:

| Component | Where | Version used |
|---|---|---|
| RKNN-Toolkit2 (host, x86, model conversion) | conversion PC | _fill in_ |
| rknn-toolkit-lite2 (board, inference) | AXON | _fill in_ |
| `librknnrt.so` (board, runtime library) | `/usr/lib` | _fill in_ |
| NPU driver | AXON kernel | _fill in_ |
| Python (must match the wheel's cpXX tag) | AXON | _fill in_ |

The Vicharak AXON NPU documentation references RKNN-Toolkit2 in the 2.2.x /
2.3.x range with Python 3.10 (`cp310`) wheels — **verify against what the
board image actually ships** and write the real numbers in the table. Do not
assume the doc and the image agree.

Also record the model file hashes (`tools/fetch_models.py` prints them). A
model that silently changes underneath a calibrated threshold invalidates
the entire gallery.

| Model | sha256 | Purpose |
|---|---|---|
| `det_500m.onnx` | _fill in_ | detector source |
| `w600k_r50.onnx` | _fill in_ | recogniser source |

---

## Model conversion procedure

Conversion runs on an **x86 Linux host** with `rknn-toolkit2` installed. AXON
only ever sees the compiled `.rknn`.

```bash
# --- on the host ---
pip install rknn-toolkit2 onnx onnxruntime
python3 tools/fetch_models.py --out ./models
#   -> models/det_500m.onnx      (from buffalo_s)
#   -> models/w600k_r50.onnx     (from buffalo_l)

# --- on AXON: capture calibration frames from the ROBOT'S OWN camera ---
python3 tools/capture_calib.py --out ./calib --count 300
# copy ./calib back to the host

# --- on the host: build both models ---
python3 tools/convert_detector.py \
    --onnx models/det_500m.onnx --dataset calib/dataset.txt \
    --out models/scrfd_500m.rknn                       # INT8

python3 tools/convert_recogniser.py \
    --onnx models/w600k_r50.onnx \
    --out models/w600k_r50_fp16.rknn                   # FP16, no calibration

# --- copy both .rknn to AXON:/opt/punch/models, then ON AXON ---
python3 tools/verify_conversion.py --recogniser \
    --onnx models/w600k_r50.onnx --rknn /opt/punch/models/w600k_r50_fp16.rknn \
    --images ./test_faces --detector-onnx models/det_500m.onnx

python3 tools/verify_conversion.py --detector \
    --onnx models/det_500m.onnx --rknn /opt/punch/models/scrfd_500m.rknn \
    --images ./test_frames
```

**Do not skip `verify_conversion.py`.** It is the only thing standing between
a bad conversion and a robot that confidently calls people by the wrong name.
It checks two independent properties: that RKNN agrees with ONNX on the same
input (cosine ≥ 0.99), and that RKNN still produces *different* outputs for
*different* inputs. A collapsed model passes the first check on a single
image and fails the second.

Calibration data must come from the robot's own camera, in the actual hall,
under the actual lighting. INT8 scale factors are derived from the sample
distribution; calibrating on WIDER FACE or FER2013 tunes them for a
distribution the robot never sees.

**Hybrid quantisation is deliberately not used.** `hybrid_quantization_step1`
/ `step2` only earns its cost when a model is *both* too slow in FP16 *and*
too inaccurate in INT8. Neither holds here. Its workflow also requires
hand-editing a `.quantization.cfg` using post-optimisation internal layer
names that do not match the ONNX graph — days of layer-name archaeology to
reach an accuracy plain FP16 gives for free.

---

## The uint8 contract

Every backend takes exactly one thing: **uint8, NHWC, RGB, `[0, 255]`.
Application code never normalises.**

`mean_values`/`std_values` are declared in `rknn.config()` at build time,
which compiles normalisation *into the model*, where it runs on the NPU
before the first convolution. If Python normalises too, the model normalises
an already-normalised tensor. A documented RK3588 ArcFace deployment did
exactly this — Python scaled to `[-1, 1]`, RKNN applied `mean=127.5 /
std=127.5` again, and the input range collapsed to `[-1.008, -0.992]`. That
is roughly a 125× dynamic-range compression. Every face produced a
near-identical embedding and unrelated people matched at 99–100% similarity.

It raised no error. It returned confident garbage.

The ONNX path is the mirror image — ONNX graphs carry no baked-in
normalisation, so `OnnxBackend` does the float conversion, the `(x-mean)/std`
and the NHWC→NCHW transpose *internally*. Both backends therefore accept the
identical uint8 tensor and no call site can confuse them.

Three defences, all in code:

- `guards.assert_uint8_nhwc` — rejects float input and NCHW layout on every
  inference.
- `guards.assert_dynamic_range` — rejects near-constant tensors (dead
  camera, lens cap, or a range collapsed by double normalisation).
- `guards.EmbeddingCollapseDetector` — watches live embeddings from
  *different* tracks and logs loudly if two people embed to the same point.

The constants live in exactly one place, `backends.DET_MEAN/DET_STD` and
`REC_MEAN/REC_STD`, and the conversion scripts import them from there so the
build and the runtime cannot drift apart.

---

## Enrolment: what makes a good reference photo

```bash
python3 enroll.py --check photo.jpg          # test a photo, enrol nothing
python3 enroll.py --name "Dr. Sarika S" --photo sarika.jpg \
    --consent-by "Dr. Sarika S" --consent-note "verbal, lab, 2026-08-19"
python3 enroll.py --list
python3 enroll.py --forget "Dr. Sarika S"

# multi-angle: pass more than one --photo of the same person and they are
# embedded and averaged into one steadier reference (frontal + a bit of
# left/right turn, glasses on/off, indoor/outdoor light, etc).
python3 enroll.py --name "Dr. Sarika S" \
    --photo sarika_front.jpg sarika_left.jpg sarika_right.jpg \
    --consent-by "Dr. Sarika S" --consent-note "verbal, lab, 2026-08-19"
```

A weak reference does not produce an error — it produces a person the robot
never recognises, discovered weeks later with nothing in the logs. So
`enroll.py` rejects and explains rather than silently accepting:

| Gate | Limit | Why |
|---|---|---|
| one unambiguous subject | 2nd face < 0.5x the subject's width | the largest face is taken as the subject; a second face of *similar size* means "largest" is a coin toss, which is the group-photo case this catches. **Changed 2026-09-16** — the rule used to be "exactly one face, or reject", which threw out 23 of 39 perfectly good frames of the Principal because of a framed group photograph on the wall behind him and the portrait on his own ID badge. Extra faces are now recorded in the quality report (`n_faces`, `other_face_px`) instead of rejected |
| face width | ≥ 112 px | below the recogniser's native input, detail is invented by upsampling |
| pose asymmetry | ≤ 1.8× | **the most common cause of a gallery entry that never matches** — a profile encodes a view the robot rarely sees |
| sharpness (var. of Laplacian) | ≥ 60 | blur destroys the fine texture ArcFace keys on |
| mean brightness | 45–215 | |
| clipped pixels | ≤ 20% | backlight and direct flash both erase the face |

Practical advice for whoever holds the camera: face the lens straight on,
indoor light from the front (not a window behind), neutral expression, fill
a good part of the frame, glasses on if they are usually worn.

Every photo is embedded **and its mirror**, averaged (`embed_with_flip`) —
standard test-time augmentation, and it helps most exactly where a single
reference is weakest: left/right lighting and pose asymmetry that multiple
photos would otherwise average out. Passing several `--photo` values goes
one step further and averages *across* those already-flip-augmented
embeddings too, the same idea applied to explicit head-pose/lighting
variation instead of only a horizontal flip.

**Averaging combines good views; it never rescues a bad one.** Every photo
passed to `--photo` must individually clear every gate above — one blurry or
profile shot in the batch fails the whole enrolment, naming which file and
why, rather than quietly diluting the average with a weak reference. This is
the same "no averaging to hide behind" posture as the single-photo case,
just applied per-photo instead of to the group.

**Enrolling several people at once:** `tools/bulk_enroll.py --folder
./photos` scans a folder (one subfolder per person, or flat files named by
person with an optional `_1`/`_2` counter) and enrols everyone it finds,
reusing `enroll.py`'s exact quality gates and averaging per person. Always
run it with `--dry-run` first — it prints exactly who was discovered and how
many photos each person has, before anything is written. Read the CONSENT
warning at the top of that file before using it for the actual robot's
gallery: it takes one `--consent-by` for the whole batch, which is fine for
standing up a local test gallery quickly but is not a substitute for
`enroll.py`'s per-person consent on the gallery the robot ships with.

---

## Threshold tuning

```bash
python3 calibrate_threshold.py --validation ./validation --far 0.001 --write
```

```
validation/
  Dr Sarika S/     <- folder named exactly as enrolled -> genuine scores
  Emo/             <- ditto
  strangers/       <- NOT enrolled -> impostor scores
```

There is no default threshold and no fallback constant. An uncalibrated
gallery matches nobody, on purpose: the "right" ArcFace cosine threshold is
quoted anywhere between 0.28 and 0.6 depending on model, quantisation,
camera and lighting, so any number copied from the internet is wrong for
this robot in this hall.

The tool fixes the **false-accept rate** and accepts whatever recognition
rate that buys, because the two errors are not symmetric: a threshold too
low makes the robot greet a stranger by someone else's name in public; too
high, it just fails to recognise a friend. Aim for ≥5 images per enrolled
person and ≥20 non-enrolled people, photographed in the actual hall.

Two further safety nets are always on:

- **Margin check** (`EMOTION_MATCH_MARGIN`, default 0.10): the best match
  must beat the second-best, or the frame votes `unknown`.
- **k-of-n voting** (default 3 of 5): a name latches to a track only after
  3 agreeing embeddings. `unknown` votes fill the window but can never latch
  a name.

---

## Testing with real photos, no board

Everything above can be exercised with the real detector and recogniser —
real SCRFD, real ArcFace, real quality gates, real cosine similarities —
without an AXON, an NPU, or even a camera. `EMOTION_BACKEND=mock` (used in
"Quick start") fakes a face on every frame regardless of what's actually in
the image, which is fine for testing the ZMQ/tracking/voting plumbing but
tells you nothing about whether a real photo would enrol or match.
`EMOTION_BACKEND=onnx` runs the real models on CPU instead, which is the
useful one for a laptop:

```bash
# 1. one-time: download the real ONNX models (x86 host, needs internet)
python3 tools/fetch_models.py --out ./models

# 2. point every tool at them instead of RKNN
export EMOTION_BACKEND=onnx
export EMOTION_DETECTOR_ONNX=./models/det_500m.onnx
export EMOTION_RECOGNISER_ONNX=./models/w600k_r50.onnx
export EMOTION_GALLERY_PATH=./test_gallery.json   # keep test data out of the real one

# 3. try a real photo against the real quality gates
python3 enroll.py --check some_photo.jpg

# 4. enrol one or several people
python3 enroll.py --name "Alice" --photo alice1.jpg alice2.jpg --consent-by "Alice"
python3 tools/bulk_enroll.py --folder ./photos --dry-run     # or a whole folder at once

# 5. calibrate a threshold from a handful of validation photos (see
#    "Threshold tuning" above for the folder layout), then check who matches
python3 calibrate_threshold.py --validation ./validation --far 0.01 --write
python3 enroll.py --list

# 6. optional: a live loop using the laptop's own webcam instead of a photo
#    (capture.py's USBCamera is plain OpenCV VideoCapture, which works on a
#    laptop webcam too, not only V4L2 boards)
python3 emotion_service.py
```

This is a real, meaningful test of the pipeline — the only things it cannot
tell you are RKNN-specific (INT8 vs FP16 accuracy, NPU latency, the
conversion round-trip itself; see "What could not be verified here"). A
sanity check worth doing first: point `enroll.py --check` at a photo that
has *no* face in it (a wall, a landscape) and confirm it says "no face
found" rather than accepting something — that's the real detector actually
looking at pixels, unlike the mock backend.

---

## Configuration reference

Everything is an `EMOTION_*` environment variable (see `config.py`).

| Variable | Default | Notes |
|---|---|---|
| `EMOTION_BACKEND` | `rknn` | `rknn` \| `onnx` \| `mock` |
| `EMOTION_MOCK` | — | `1` forces the mock backend |
| `EMOTION_TARGET_FPS` | `15.0` | detect+track rate; measure before raising |
| `EMOTION_DETECTOR_VARIANT` | `500m` | `500m` \| `2.5g` \| `10g` |
| `EMOTION_DETECTOR_RKNN` | `/opt/punch/models/scrfd_500m.rknn` | |
| `EMOTION_RECOGNISER_RKNN` | `/opt/punch/models/w600k_r50_fp16.rknn` | |
| `EMOTION_DETECTOR_CORE` / `_RECOGNISER_CORE` | `0` / `1` | separate NPU cores so the two models do not serialise |
| `EMOTION_RECOGNITION_ENABLED` | `1` | `0` = detection only |
| `EMOTION_RECOG_QUANT` | `fp16` | `int8` is for measurement, not shipping |
| `EMOTION_GALLERY_PATH` | `/opt/punch/identities/gallery.json` | never inside the repo |
| `EMOTION_MATCH_THRESHOLD` | from gallery | override for experiments only |
| `EMOTION_MATCH_MARGIN` | `0.10` | best minus second-best |
| `EMOTION_VOTE_K` / `_VOTE_N` | `3` / `5` | agreement before latching |
| `EMOTION_REVERIFY_S` | `30.0` | bounds how long a track swap goes unnoticed |
| `EMOTION_MIN_FACE_PX` | `48` | ignore distant faces |
| `EMOTION_MAX_POSE_RATIO` | `2.2` | live pre-recognition pose gate — skip embedding a frame where the visitor is turned too far away; looser than enrolment's 1.8× on purpose, see `align.pose_asymmetry_ratio` |
| `EMOTION_GAZE_DEADZONE` | `0.03` | stops the eyes twitching when centred |
| `EMOTION_THERMAL_ZONE` | *(empty = off)* | path to a Linux thermal-zone file (e.g. `/sys/class/thermal/thermal_zone0/temp`); enables the soft-throttle guard once the right zone is known for AXON's image |
| `EMOTION_THERMAL_WARN_C` / `_MAX_C` | `75.0` / `85.0` | warn, then halve frame rate, above these SoC temperatures |
| `EMOTION_WATCHDOG_INTERVAL_S` | `5.0` | how often to pet the systemd watchdog; inert unless `NOTIFY_SOCKET` is set (i.e. unless actually run under `Type=notify`) |
| `EMOTION_ZMQ_BIND` | `tcp://0.0.0.0:5556` | |
| `EMOTION_STATE_FILE` | `/run/punch/face.json` | tmpfs only, never real disk |

---

## Troubleshooting the silent failures

| Symptom | Almost certainly | Fix |
|---|---|---|
| Everyone matches everyone at 0.99+ | Double normalisation, or NCHW passed to RKNN | Nothing in Python may normalise. Check `rknn.config` mean/std against `backends.DET_MEAN`/`REC_MEAN`. Re-run `verify_conversion.py`. |
| Log says `EMBEDDING COLLAPSE` | Same as above, caught at runtime | Identity output is not trustworthy until this stops. |
| `GuardError: input dynamic range is 0` | Dead camera / lens cap / unwritten buffer, or a pre-normalised tensor | `v4l2-ctl --list-devices`; check nothing normalises upstream. |
| Nobody is ever recognised | No calibrated threshold (the log says so at startup) | `calibrate_threshold.py --write` |
| One specific person is never recognised | Bad reference photo | `enroll.py --check` their photo; re-enrol with a frontal, sharp one |
| Two people get confused | Margin too low, or a poor reference for one of them | Raise `EMOTION_MATCH_MARGIN`; re-enrol |
| `init_runtime` fails cryptically | RKNN-Toolkit2 / `librknnrt.so` version mismatch | Rebuild with the matching toolkit; fill in the pinning table |
| `recogniser returned N values, expected 512` | Wrong `.rknn`, or built from a different ONNX | Rebuild; check `EMOTION_RECOGNISER_RKNN` |
| `GALLERY/MODEL MISMATCH` in the log | Gallery enrolled with a different model/quant | Re-enrol everyone, or switch back |
| Eyes lag behind the visitor | Smoothing applied twice, or camera buffer backlog | Do not smooth `gaze` before Lerping; `CAP_PROP_BUFFERSIZE=1` is already set |
| Identity flickers between names | Track swap | Lower `EMOTION_REVERIFY_S`; check `EMOTION_TRACK_IOU_THR` |
| A visitor is never recognised even with a good reference | They may rarely face the camera dead-on | Check for repeated "no usable evidence" — lower `EMOTION_MAX_POSE_RATIO` cautiously, or reposition the camera at the kiosk's natural eye line |
| Service keeps restarting (`journalctl -u emotion`) | Watchdog killed a hung process (see `WatchdogSec` in `emotion.service`) | Find *why* it hung first — a frozen V4L2 read is the prime suspect (see `capture.py`'s open CSI/USB item) — don't just raise `WatchdogSec` to hide it |
| `SoC at N C -- halving frame rate` in the log | `EMOTION_THERMAL_ZONE` is configured and the board is hot | If this fires often, it's an airflow/enclosure problem, not something to tune away with `EMOTION_THERMAL_MAX_C` |

---

## Hardware integration notes

A hardware/architecture review of this module (2026-08-25) raised nine
recommendations. Some were already this repo's design; some were concrete
enough to implement in software without a board; the rest are procurement or
board-bring-up decisions that need hardware in hand, and are recorded here
rather than guessed at.

| Recommendation | Status |
|---|---|
| NPU core pinning (detector and recogniser on separate RK3588 cores) | **Already implemented** — `EMOTION_DETECTOR_CORE`/`_RECOGNISER_CORE`, `backends.RKNNBackend`. Predates the review. |
| Native FP16 on the recogniser, not INT8 | **Already this repo's decision** — see "Design decisions" below; `EMOTION_RECOG_QUANT=int8` exists only to measure the alternative. |
| Pre-recognition pose/quality filtering before spending an embedding | **Implemented** — `EMOTION_MAX_POSE_RATIO` (default 2.2×), checked in `emotion_service.embed_and_match` via the same `align.pose_asymmetry_ratio` enrolment already used. |
| Multi-angle enrolment (average several reference photos) | **Implemented** — `enroll.py --photo a.jpg b.jpg c.jpg`; see "Enrolment" above. Every photo still passes every quality gate individually. |
| Service watchdog / heartbeat so a hung camera read gets restarted, not left wedged | **Implemented** — `sdnotify.py` (no new dependency), `Type=notify` + `WatchdogSec=20` in `emotion.service`, `EMOTION_WATCHDOG_INTERVAL_S`. |
| Thermal throttling guard | **Implemented, off by default** — `guards.ThermalGuard`, `EMOTION_THERMAL_ZONE` (empty = disabled until a deployer confirms which zone maps to AXON's SoC). |
| Automatic RKNN→ONNX/CPU fallback on NPU init failure | **Deliberately not implemented this way.** See below. |
| Tracker IoU/hysteresis tuning for occlusion and glare | **Already tunable** (`EMOTION_TRACK_IOU_THR`, `EMOTION_TRACK_MAX_MISSED`), not re-tuned here — real values need real occlusion/glare on the board, which is exactly what's missing in this environment (see "What could not be verified here"). |
| Camera sensor: MIPI-CSI + ISP 3.0 hardware WDR instead of a USB webcam; boot from NVMe/eMMC, not microSD | **Not actionable here** — procurement and board-bring-up decisions, not code. Recorded below. |

**Why no automatic backend fallback.** The recommendation was: if RKNN init
fails (NPU busy, driver hiccup, thermal), fall back to ONNX on CPU rather
than crash. This module's one deliberate design stance is "fail loudly,
never degrade quietly" (see below) — a silent switch to a different backend
changes *accuracy characteristics* (a different recogniser implementation,
no NPU acceleration) without anyone being told, which is precisely the class
of bug this whole module exists to avoid. It's also not available by default
in practice: a production AXON deploy only ships the `.rknn` files (see
"Board setup from scratch"), so there is usually no `.onnx` on disk to fall
back to. What *is* implemented instead: `emotion_service.main()` now logs a
clean, timestamped error and exits (rather than a bare interpreter
traceback), and `Restart=on-failure` + `RestartSec=3` in `emotion.service`
already turns that into a fast, visible restart. A transient NPU hiccup
becomes a few seconds of downtime and a log line, not a silent accuracy
change or (previously) a hard crash with an unhelpful stack trace.

**Camera and storage, for whoever buys the hardware:**

- The recommendation to prefer a MIPI-CSI sensor with hardware WDR/ISP 3.0
  processing (e.g. an IMX327/IMX415-class sensor) over a USB UVC webcam is
  reasonable for exactly the failure mode `enroll.py`'s exposure gate exists
  to catch: backlit/glare-washed faces embed poorly regardless of
  resolution. `capture.py` currently defaults to USB/V4L2 as the documented
  safe fallback (`Architecture/ARCHITECTURE.md` §8) because CSI-on-AXON is
  unverified in this environment (no camera, no board). If CSI with the
  Rockchip ISP is chosen, `capture.py` needs a new capture path (likely
  `v4l2` against the ISP's output node, or a vendor SDK) — flagged here, not
  built blind against hardware nobody has confirmed yet.
- Booting the OS/models/gallery from NVMe or eMMC rather than microSD is a
  board-setup choice (see "Board setup from scratch") with no code
  dependency here; the gallery and state file paths are already
  filesystem-location-agnostic (`EMOTION_GALLERY_PATH`, `EMOTION_STATE_FILE`).

---

## What could not be verified here

No RK3588 hardware, no camera, and no model files were available in the
environment this was built in. Everything below is **unverified** and needs
running on the board. This list is the honest boundary of what "done" means
for this module.

| # | Not verified | Exact command on AXON |
|---|---|---|
| 1 | `rknn-toolkit-lite2` installs and imports | `python3 -c "from rknnlite.api import RKNNLite; print(RKNNLite)"` |
| 2 | Toolkit / runtime / driver versions actually match | `python3 -c "import rknnlite; print(rknnlite.__version__)"; strings /usr/lib/librknnrt.so \| grep -i version` |
| 3 | SCRFD ONNX → INT8 `.rknn` conversion succeeds | `python3 tools/convert_detector.py --onnx models/det_500m.onnx --dataset calib/dataset.txt --out models/scrfd_500m.rknn` |
| 4 | ArcFace ONNX → FP16 `.rknn` conversion succeeds | `python3 tools/convert_recogniser.py --onnx models/w600k_r50.onnx --out models/w600k_r50_fp16.rknn` |
| 5 | **Converted recogniser is faithful AND discriminative** | `python3 tools/verify_conversion.py --recogniser --onnx models/w600k_r50.onnx --rknn models/w600k_r50_fp16.rknn --images ./test_faces --detector-onnx models/det_500m.onnx` |
| 6 | Detector recall survives INT8 | `python3 tools/verify_conversion.py --detector --onnx models/det_500m.onnx --rknn models/scrfd_500m.rknn --images ./test_frames` |
| 7 | Real `.rknn` output tensor shapes match the shape-based grouping in `scrfd.py` | `python3 -c "from rknnlite.api import RKNNLite; r=RKNNLite(); r.load_rknn('/opt/punch/models/scrfd_500m.rknn'); r.init_runtime(); print([o.shape for o in r.inference(inputs=[__import__('numpy').zeros((1,640,640,3),'uint8')], data_format='nhwc')])"` |
| 8 | Per-stage latency; whether 15 fps is sustainable | `python3 tools/benchmark.py --iters 200` |
| 9 | det_500m vs det_2.5g on real faces at 2 m | `python3 tools/benchmark.py --compare-detectors --rknn 500m=... --rknn 2.5g=...` |
| 10 | NPU core pinning works and actually parallelises | run 8, with `EMOTION_DETECTOR_CORE=0 EMOTION_RECOGNISER_CORE=1` vs both `auto` |
| 11 | Camera enumerates at all; CSI vs USB (ARCHITECTURE §8) | `v4l2-ctl --list-devices && v4l2-ctl --list-formats-ext` |
| 12 | Whether AXON can run this *and* Kiosk *and* Speech *and* the face LCD together | run all four, watch `top` and `journalctl -u emotion` for the slow-frame warning |
| 13 | Real one-shot accuracy with real people in the real hall | `calibrate_threshold.py` on a validation set shot in the hall |
| 14 | INT8-vs-FP16 recogniser accuracy (the FP16 decision is reasoned, not measured) | build both, run 5 on each, compare worst-case cosine |
| 15 | Which thermal zone (if any) tracks the RK3588 SoC/NPU under this vision load | `for f in /sys/class/thermal/thermal_zone*/type; do echo "$f: $(cat $f)"; done`, then point `EMOTION_THERMAL_ZONE` at the right `.../temp` sibling |
| 16 | `WatchdogSec=20` is the right margin for real frame-time variance (not just the mock's) | `systemctl status emotion` after a few hours; watch for unexpected `WATCHDOG=` restarts in `journalctl -u emotion` |

There are **no measured millisecond figures anywhere in this repo**. The
15–25 ms range quoted for R50 FP16 in `convert_recogniser.py` is described
there as an expectation to be checked, not a result. `tools/benchmark.py`
exists to fill the gaps in.

---

## Design decisions and why

**Recognition is one-shot embedding + nearest-neighbour, not a trained
classifier.** The "obvious" way to do face ID, coming from standard image
classification, is a softmax layer with one output neuron per known person.
That approach was rejected, not overlooked:

- *Closed-set by construction.* The output layer size is fixed at training
  time. Enrolling a new person means adding a class — retraining, at minimum
  the final layer. `enroll.py`'s entire design point is that a person can be
  added with one CLI command and one photo, offline, in seconds; `enroll.py
  --forget` deletes them just as fast. A classifier can do neither without
  retraining.
- *Needs many images per class to generalise*, typically dozens; this
  project's premise is one reference photo (README "Enrolment" above).
- *Cannot honestly say "I don't know."* A softmax always distributes
  probability over its known classes, so a total stranger still gets
  confidently mapped to whichever known face is closest — you'd need an
  explicit N+1 "unknown" class representing "not any of these specific
  people," which is an unbounded, badly-defined category that doesn't train
  well. Softmax confidence is also known to be poorly calibrated on inputs
  unlike training data. This is precisely this module's core failure mode
  ("the robot greets a stranger by someone else's name") and it is
  structural to softmax classifiers, not fixable by thresholding harder.

Instead, ArcFace (`w600k_r50`) is trained once, offline, on a large dataset
of many identities with an angular-margin loss that pulls same-person
embeddings together and pushes different-person embeddings apart on a
hypersphere — for faces it has never seen, not just its training set. The
model then stays frozen: enrolment is a forward pass and a stored vector
(zero training), recognition is nearest-neighbour cosine similarity, and
"unknown" is a real, calibratable decision (`calibrate_threshold.py`, the
margin check in `gallery.py`) rather than a hack. This is also why the
gallery can be a small file outside the repo instead of baked into model
weights: the generic face model (public, same for every deployment) never
encodes *who this particular robot knows* (private, per-deployment) — a
classifier's final layer would fuse the two. The honest tradeoff: a
classifier trained on a small, fixed, never-changing population with
abundant labelled photos per person could in principle be marginally more
accurate for exactly that population, since it optimises the precise
boundary it needs rather than relying on a generic embedding space. That
describes essentially no real deployment, and certainly not a robot meeting
new people from a single consented photo.

**Detector stays SCRFD-500M.** The build plan specified InsightFace
`buffalo_l` and argued for `det_2.5g` over `det_10g` because a companion
robot sees 1–3 faces at 0.5–2 m, not a crowd at distance. That argument
applies even more strongly to 500m, which is cheaper still and was already
this repo's decision. All three are config values and `tools/benchmark.py`
compares them — this is a default, not a verdict.

**Recogniser is `w600k_r50` at FP16.** Accuracy matters most for one-shot,
and ArcFace's same-person/different-person margin is often only 0.1–0.2
cosine — small enough that INT8 error accumulated across ~50 layers can
consume it, silently. FP16 needs no calibration set and is affordable
because recognition is not per-frame. `EMOTION_RECOG_QUANT=int8` exists so
this can be measured, not assumed.

**Recognition runs once per person, not once per frame.** Detect and track
every frame (that drives the eyes); embed only when a new track appears,
vote across ~5 frames, latch to the track ID, re-verify every 30 s. That is
roughly a 100× reduction in recognition load, which is what makes FP16 free.

**Processes, not threads — already true here.** The build plan asked for a
`multiprocessing` skeleton with a shared-memory frame ring, on the reasoning
that CPython's GIL would not run a vision loop, a 60 fps animation loop and
an audio/motor loop in parallel. That reasoning is right and this repo
already satisfies it a different way: `Emotion/` is its own systemd service,
`Kiosk/` is a React app in a browser, `Speech/` is a separate module, and
motor control is on a **different board entirely** (ShrikeFi ESP32S3+FPGA —
`Architecture/ARCHITECTURE.md` §3). Separate OS processes have no shared GIL.
A shared-memory frame ring would also serve nobody: no consumer wants raw
frames, they want a 200-byte JSON message. So the existing ZMQ + tmpfs
interface was extended (gaze, track_id, identity) rather than replaced.

If `Animation/` is later built as a Python process on AXON that needs actual
pixels, the hook is: add a `multiprocessing.shared_memory` ring beside the
publisher, keep ZMQ for discrete events, and give the animation side a
latest-wins slot rather than a queue. Nothing in the current design blocks
that.

**Similarity transform, not full affine, for alignment.** 4 DOF cannot
shear; 6 DOF can, and shear stretches the face, changing the very geometry
the recogniser measures. Umeyama is implemented directly in `align.py`
rather than imported from scikit-image, which drags scipy onto aarch64 for
25 lines of maths.

**Fail loudly, never degrade quietly.** This pipeline's characteristic
failure is confident wrongness, so: guards raise instead of warning, an
uncalibrated gallery matches nobody, ambiguity always resolves to `unknown`,
and a missing recogniser reports `unavailable` rather than pretending
everyone is a stranger.

---

## Files

| File | What |
|---|---|
| `emotion_service.py` | entrypoint; the frame loop |
| `config.py` | every knob, all `EMOTION_*` env-overridable |
| `backends.py` | RKNN / ONNX / mock behind one interface; **the uint8 contract** |
| `guards.py` | runtime checks against silent garbage |
| `capture.py` | camera (V4L2) + mock camera |
| `scrfd.py` | SCRFD decode, NMS, landmarks, letterbox |
| `align.py` | Umeyama 5-point alignment to ArcFace canonical layout |
| `tracker.py` | IoU tracker, stable IDs, gaze normalisation |
| `recogniser.py` | ArcFace embedding + flip augmentation |
| `gallery.py` | identity store + matching policy |
| `identity.py` | per-track voting, latching, re-verification |
| `smoothing.py` | `face_detected` hysteresis + gaze target |
| `publisher.py` | ZMQ PUB + tmpfs JSON snapshot |
| `sdnotify.py` | minimal systemd watchdog/readiness client, no extra dependency |
| `enroll.py` | one-shot (or multi-photo) enrolment CLI with quality gates |
| `calibrate_threshold.py` | threshold from measured FAR |
| `tools/` | fetch, calibrate-capture, convert, verify, benchmark, bulk-enrol |
| `tests/` | 89 unit tests, no hardware required |
| `examples/consumer_example.py` | reference consumer for Animation/ and Kiosk/ |
