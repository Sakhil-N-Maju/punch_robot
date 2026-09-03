# ARCHITECTURE.md — Punch Robot, single-source-of-truth

Last updated: 2026-08-29 (Kiosk/greetingd implemented — §4/§5/§6). This file is the canonical reference for what's
actually decided vs. still open. When in doubt about current project state,
check here first, then the per-subfolder `notes.md` files for history/detail.

## 1. Project Overview

This is the AI-Powered "Emotion-Responsive" Social Interaction Robot for Adi
Shankara Institute of Engineering and Technology, Dept. of AI & Data Science,
guided by Dr. Sarika S. It's a wheeled reception robot for a single fixed
hall: a 21.5" touchscreen on its body runs a rule-based Q&A kiosk (Punch)
answering questions about the college, a 10"x6" face LCD gives it an
animated presence, and a camera lets it notice and greet visitors. It
navigates the hall using fixed visual beacons rather than open-ended SLAM,
since it never leaves that one space.

**Naming note:** officially approved project documents call this the
"Emotion-Responsive Social Interaction Robot." The actual mechanism has
since been simplified — see §5 — to face detection plus a warm/responsive
greeting trigger, not emotion classification. The two names are now out of
sync; worth flagging to Dr. Sarika if "Emotion-Responsive" is meant to stay
the permanent, official name.

## 2. Physical Spec

| Attribute | Spec |
|---|---|
| Height | 5 ft |
| Base | 22"×20" wheeled base, 4-wheel (2 driven + 2 free-swiveling casters), differential drive |
| Face display | 10"×6" animated-expression LCD |
| Body display | 21.5" touchscreen, tilted ~12°, mounted 28"–47" from floor |
| Arms | Decorative only — non-functional |
| Head | PETG, 3D-printed |
| Base shell | Laser-cut perforated acrylic mesh (3–5mm), ventilation + lighter/cheaper than solid |
| Localization | Beacon-based (AprilTag/ArUco fixed markers) — the robot only operates in one fixed hall, so this replaces depth camera/LiDAR/SLAM |

## 3. Compute Architecture

| Board | Qty | Status | Role |
|---|---|---|---|
| AXON AI-Edge Computer (Vicharak) | 1 | **Purchased — ₹20,000** | Primary board. 8GB RAM / 32GB storage, 6 TOPS NPU, octa-core CPU, triple HDMI, dual MIPI-CSI. Being tested to see if it alone can run face detection + response, the Kiosk UI, Speech, and the face LCD together. |
| ShrikeFi (ESP32S3 + 1KLUT FPGA) | 1 | **Purchased — ₹1,000** | Movement-control board. Runs real-time motor control/safety for the differential-drive base — see below. |
| Raspberry Pi 5 (8GB) | 2 | Approved, Phase 1 | Held in reserve. Role still undecided — AXON (perception/UI) and ShrikeFi (movement control) now cover the two previously-open compute roles, so a Pi 5 role is less likely than before, but not ruled out. |
| ~~Raspberry Pi AI HAT+~~ | ~~1~~ | **Dropped — not purchased** | AXON's built-in NPU covers this job, so the AI HAT+ that Phase 1 originally budgeted for is no longer needed. Saves ~₹9,000 against the budget as long as it's confirmed unbought (see Budget/ledger.md). |

**Navigation/movement hardware is DECIDED: ShrikeFi (ESP32S3 + FPGA).**
Resolved 2026-08-16 when the drive motors, motor drivers, and ShrikeFi were
purchased together (Budget/ledger.md); confirmed by Emo 2026-08-19. AXON
still handles perception (face detection, marker/beacon detection); ShrikeFi
handles real-time motor control/safety. The exact AXON↔ShrikeFi command
interface isn't designed yet — see Navigation/notes.md and §4/§8.

## 4. Data Flow

```
Camera (CSI or USB — undecided, §8)
      │
      ▼
  ┌─────────────────────────────────────────────────────────┐
  │ AXON                                                     │
  │                                                           │
  │  Face detection (SCRFD-500M, RKNN INT8)       — DECIDED   │
  │   + IoU tracking + one-shot recognition       — DECIDED   │
  │     (ArcFace w600k_r50 FP16, consented gallery)           │
  │     → face_detected / position / gaze /                   │
  │       track_id / identity  (Emotion/, payload v3)         │
  │                                                           │
  │  Marker detection (AprilTag/ArUco)            — DECIDED   │
  │     → beacon-based position estimate (Navigation/)        │
  └───────┬───────────────────────────────┬───────────────────┘
          │                               │
          ▼                               ▼
  face_detected/position          movement command
  signal, LAN (ZMQ)               → ShrikeFi (ESP32S3+FPGA) — DECIDED
          │                         → drives motors via 2x BTS7960
    ┌─────┴──────┐                  H-bridge drivers (Navigation/)
    ▼            ▼
 Animation/         Kiosk/greetingd
 (direct ZMQ sub    (localhost WS bridge
  → gaze-driven      → kiosk browser:
  pygame face LCD:   camera-active dot +
  eyes/blink/        personalised greeting)
  recognition cue)   — DECIDED, built
 — DECIDED, built
```

Decided: camera → AXON → face detection (RKNN) and marker detection both run
on AXON; beacon position estimates → movement commands → ShrikeFi → the two
drive motors via BTS7960 drivers. `Kiosk/greetingd` now consumes the face
signal (Emotion/ publishes it; the kiosk browser subscribes via this
bridge — see Kiosk/notes.md 2026-08-29 entry and Kiosk/greetingd/README.md).
`Animation/` now also consumes the face signal directly over ZMQ (gaze →
face-LCD eyes, blink, a recognition-status cue — never a name, that stays a
Kiosk/ concern) — see Animation/notes.md 2026-09-03 entry and
Animation/README.md. Neither consumer has run against real hardware yet
(no camera, no LCD purchased). Still not yet designed: the AXON↔ShrikeFi
command interface (serial/USB/network) — see Navigation/notes.md.

## 5. Software Stack

| Layer | Choice | Status |
|---|---|---|
| Face detection | SCRFD-500M, compiled to `.rknn` via RKNN-Toolkit2 (INT8), run on AXON's NPU via RKNN**Lite** at inference time. `det_2.5g`/`det_10g` are config options for benchmarking. | Built, in `Emotion/` |
| Face tracking | IoU tracker, stable per-visitor track IDs. Runs every frame; it's what makes recognition affordable (one embedding per visitor, not per frame). | Built, in `Emotion/` |
| Face recognition | **One-shot**, InsightFace `w600k_r50` ArcFace at **FP16**, cosine match against a consented enrolment gallery. k-of-n vote, latched per track, re-verified every 30 s. Added 2026-08-19. Hardened 2026-08-28: live pose gate before spending an embedding, multi-photo enrolment (averaged), systemd watchdog (`sdnotify.py`), optional thermal soft-throttle (off by default). | Built, in `Emotion/`; unverified without the board |
| Face-service output | v3 payload: `face_detected` (bool), `position` (left/center/right), `gaze` (normalised x/y eye-tracking target), `track_id`, `identity` (status + name). No raw video, no embeddings on the wire. | Built, in `Emotion/` |
| Greeting trigger | Consumer-side heuristic: face detected + roughly centered → greeting. If `identity.status == "known"`, greet by name; **every other status greets anonymously**. Still no gaze/landmark *model* — `gaze` is just the face-box centre. | Both halves built: `Kiosk/greetingd` (personalised Home-screen greeting + camera-active indicator) and `Animation/` (gaze → face-LCD eyes, blink, recognition cue, pygame). Neither verified without a camera/LCD |
| Speech-to-text | Vosk (`vosk-model-small-en-in`), offline, streaming, bridged to the kiosk over a localhost WebSocket (`punch-speechd`) | Built, in `Speech/`; unverified without hardware (no mic purchased) |
| Text-to-speech | Piper, local neural TTS, same WebSocket bridge | Built, in `Speech/`; unverified without hardware (no speaker purchased) |
| Chat / Q&A engine | Rule-based `chatEngine.js` (keyword-matched against `asietContent.js`) — deliberately not an LLM, so every answer is traceable to a verified fact | Built, in `punch-kiosk/src/data/` |
| Kiosk UI | React + Vite (`punch-kiosk/`) | Built |
| Localization | Beacon-based (AprilTag/ArUco), fixed markers in the one operating hall | Designed |

**Privacy posture changed 2026-08-19 — consented enrolment, not "no
identification".** Until 2026-08-19 this project's rule was a blanket "no
identification, no recognition/embedding model anywhere." Adding one-shot
recognition reverses that, so the rule was **replaced with a narrower,
enforceable one rather than deleted**: recognition is consented enrolment
only. Nobody is enrolled by walking past the robot; enrolment is a
deliberate offline act with a recorded consent entry; only a 512-float
embedding is stored (never a photograph); anyone not enrolled is `unknown`
forever and nothing about them survives the frame. The service can read the
gallery but can never write to it. Full posture, and how each rule is
enforced in code, in `Emotion/README.md` §"Consent policy".

**This needs Dr. Sarika's sign-off**, alongside the §1 naming question: the
approved project documents describe face *detection*. Until then,
`EMOTION_RECOGNITION_ENABLED=0` reproduces the previous detection-only
behaviour exactly. A visible sign near the robot explaining what the camera
does is recommended either way.

**RKNN, not Hailo.** Earlier design work (pre-AXON) assumed a Raspberry Pi 5
+ Hailo AI HAT+ and used the Hailo Dataflow Compiler / HailoRT. AXON's NPU
uses Rockchip's RKNN toolchain instead — a different SDK, different model
format (`.rknn` vs `.hef`), different runtime (RKNNLite vs HailoRT). `Emotion/`
has been migrated to RKNN; see `Emotion/notes.md` (2026-08-17 entry) for what
changed.

## 6. Folder Map

- `Budget/` — `ledger.md`, the real-spend tracker against the ₹1,30,000 total budget.
- `Hardware/` — component sourcing/vendor enquiry work. Not yet started (scaffold only).
- `Kiosk/` — the touchscreen UI (`punch-kiosk/`, React/Vite), its UX/perf notes, and `greetingd/` — the bridge that brings Emotion/'s face signal into the kiosk browser.
- `Animation/` — face-LCD expression/animation logic (`animation_service.py`, pygame), subscribing directly to Emotion/'s ZMQ face signal (own README "Design decisions" for why not through Kiosk/greetingd's bridge). Built and unit-tested (29 tests); unverified on real hardware — no LCD purchased, display setup (kmsdrm vs. sharing a session with Kiosk/'s Chromium) unconfirmed.
- `Emotion/` — camera-driven face detection + tracking + gaze + one-shot recognition service, runs on AXON. (Folder name kept for continuity with the approved project title; there is no emotion classification in it — see §1.)
- `Speech/` — Vosk STT + Piper TTS voice pipeline (`punch-speechd`), bridged into the kiosk's existing chat engine over a localhost WebSocket. Built and unit-tested (33 tests, mocked backends); unverified on real hardware — no mic/speaker purchased yet.
- `Navigation/` — beacon-based localization + movement control (ShrikeFi ESP32S3+FPGA board). Hardware decided and first parts purchased; AXON↔ShrikeFi command interface not yet designed.
- `Other/` — catch-all for anything that doesn't fit the above. Not yet started (scaffold only).
- `Architecture/` — this file: the cross-cutting, single-source-of-truth reference.
- `punch-kiosk/` — the actual React app backing `Kiosk/`.

## 7. Budget Snapshot

Total budget ₹1,30,000. Spent so far: ₹28,019.06 (AXON board ₹20,000 +
Claude subscription ₹1,999 + drive motors/BTS7960 drivers/wiring/ShrikeFi
₹6,020.06). Remaining: ₹1,01,980.94. Full itemized ledger, running totals,
and any future purchases: `Budget/ledger.md` — that file is the source of
truth; this is a snapshot only and will drift out of date.

## 8. Open Decisions

1. ~~Navigation/movement hardware~~ — **DECIDED 2026-08-16: ShrikeFi
   (ESP32S3 + FPGA)**, see §3. Remaining sub-items, not full open decisions:
   the AXON↔ShrikeFi command interface isn't designed yet, and several
   Mobility & Drive parts (driven wheels, casters, battery pack, battery
   management module) are still unpurchased — see Navigation/notes.md.
2. **AXON power input spec** — needs the datasheet or a direct question to
   Vicharak before assuming it matches the existing buck-converter/battery
   plan. Not yet verified.
3. **CSI vs. USB camera** — AXON has dual MIPI-CSI (lower latency), worth
   trying first, but it's a newer/less common board with less
   community-verified CSI driver support; USB is the safer fallback. Related:
   `Emotion/capture.py`'s current implementation targets USB (OpenCV/V4L2)
   as the safe default — CSI support depends on whatever camera SDK Vicharak
   ships for AXON, not evaluated yet.
4. **Whether either Raspberry Pi 5 unit gets used at all** — now that #1 is
   decided (AXON = perception/UI, ShrikeFi = movement control), both roles
   a Pi 5 might have filled are covered. A Pi 5 role isn't ruled out, but
   there's no clear task left for one unless something else comes up.
5. **Camera — still not purchased.** Nothing in the ledger. `Emotion/` is
   fully built and unit-tested but has no hardware to run on. Recognition
   raises the bar slightly over detection: it wants roughly ≥112 px of face
   at 1–2 m (so ≥720p) and reasonable low-light behaviour for an indoor
   hall. Blocks every on-device item in `Emotion/README.md` §"What could not
   be verified here". For `Hardware/` to source.
6. **Dr. Sarika sign-off on face recognition** — see §5. The approved
   documents describe face detection; recognition is a scope change with a
   privacy dimension. Not a technical blocker (the feature ships behind
   `EMOTION_RECOGNITION_ENABLED`), but it should be an explicit decision.
7. **Face LCD — still not purchased, resolution unknown.** Nothing in the
   ledger. `Animation/` is fully built and unit-tested against a
   placeholder 800x480 resolution (see `Animation/README.md` "What could
   not be verified here") but has no hardware to run on, and no confirmed
   pixel size to render at. Also open: whether `Animation/`'s pygame
   process can own a DRM/KMS display directly, or needs to share a
   windowing session with `Kiosk/`'s Chromium if both end up on AXON — see
   `Animation/README.md` item 2. For `Hardware/` to source; the
   display-sharing question needs a decision, not just a purchase.

---

Should the project Instructions be updated to formally point future tasks
at this file as the canonical architecture reference? Flag this back to Emo
for a decision rather than assuming.
