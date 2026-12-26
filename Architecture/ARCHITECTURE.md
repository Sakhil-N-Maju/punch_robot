# ARCHITECTURE.md — Punch Robot, single-source-of-truth

Last updated: 2026-12-26 (chatbot rebuilt as rules + campus RAG + general model with free-cloud-then-on-board providers — §5); earlier: 2026-09-03 (Animation/ and Navigation/ implemented — §3/§4/§5/§6/§8; Dr. Sarika's face-recognition sign-off confirmed — §5/§8; LiDAR flagged as being explored, not yet decided — §8; chat RAG/LLM direction agreed and hardware-placement plan set, then **built** as `Kiosk/ragd/` — §5/§6/§8; 2026-09-11: enrolment programme for the founding gallery — HODs/deans/leadership — architected and locked, see `Emotion/ENROLMENT_PLAN.md` and §5/§6/§8 item 12). This file is the canonical reference for what's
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

**Naming note:** "Emotion-Responsive Social Interaction Robot" was the
project's original plan when it started. The scope was later changed —
full facial emotion classification simplified to face detection plus (from
2026-08-19) consented one-shot recognition, plus a warm/personalized
greeting trigger, not emotion classification (see §5) — and Dr. Sarika
agreed to that change (per Emo, 2026-09-03). Officially approved/submitted
documents still carry the original "Emotion-Responsive" title, though;
whether that title gets formally updated to match is an open administrative
question, not a pending scope-approval one — the scope change itself is
already agreed.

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
handles real-time motor control/safety. The AXON↔ShrikeFi command interface
is now designed and built: newline-delimited JSON over serial with a
dead-man's-switch heartbeat (`Navigation/motion_protocol.py`,
`Navigation/motion_link.py`) — see Navigation/notes.md and §4/§8. The
ShrikeFi-side firmware implementing it (`Navigation/firmware/shrikefi_firmware.ino`)
is an unverified stub — no board available to build/flash it against yet.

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
  face_detected/position          beacon pose estimate
  signal, LAN (ZMQ)               (Navigation/beacon_service.py,
          │                        ZMQ, port 5557) — DECIDED, built
    ┌─────┴──────┐                          │
    ▼            ▼                          ▼
 Animation/         Kiosk/greetingd    Navigation/navigator_service.py
 (direct ZMQ sub    (localhost WS      (go-to-goal controller)
  → gaze-driven      bridge → kiosk           │
  pygame face LCD:   browser: camera-         ▼
  eyes/blink/        active dot +       movement command, serial
  recognition cue)   personalised       (dead-man's-switch heartbeat)
  — DECIDED, built   greeting)                │
                     — DECIDED, built          ▼
                                          ShrikeFi (ESP32S3+FPGA)
                                          → drives motors via 2x
                                          BTS7960 H-bridge drivers
                                          — hardware DECIDED, serial
                                          protocol DECIDED + built,
                                          firmware unverified stub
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
(no camera, no LCD purchased). `Navigation/` is now built end to end:
`beacon_service.py` (camera → ArUco marker detection → beacon-map lookup →
pose, published over ZMQ) and `navigator_service.py` (pose → go-to-goal
controller → ShrikeFi over the now-designed serial dead-man's-switch
protocol) — see Navigation/notes.md 2026-09-03 entry and
Navigation/README.md. None of it has run against real hardware (no
dedicated camera, no printed/surveyed beacon markers, no camera
calibration, no ShrikeFi board available for firmware testing).

## 5. Software Stack

| Layer | Choice | Status |
|---|---|---|
| Face detection | SCRFD-500M, compiled to `.rknn` via RKNN-Toolkit2 (INT8), run on AXON's NPU via RKNN**Lite** at inference time. `det_2.5g`/`det_10g` are config options for benchmarking. | Built, in `Emotion/` |
| Face tracking | IoU tracker, stable per-visitor track IDs. Runs every frame; it's what makes recognition affordable (one embedding per visitor, not per frame). | Built, in `Emotion/` |
| Face recognition | **One-shot**, InsightFace `w600k_r50` ArcFace at **FP16**, cosine match against a consented enrolment gallery. k-of-n vote, latched per track, re-verified every 30 s. Added 2026-08-19. Hardened 2026-08-28: live pose gate before spending an embedding, multi-photo enrolment (averaged), systemd watchdog (`sdnotify.py`), optional thermal soft-throttle (off by default). **Enrolment programme locked 2026-09-11 — `Emotion/ENROLMENT_PLAN.md`** (video-based enrolment, K-templates-per-person schema v2, per-person margin, identification-FAR calibration, queued on-robot additions); none of that is built yet. | Built, in `Emotion/`; unverified without the board |
| Face-service output | v3 payload: `face_detected` (bool), `position` (left/center/right), `gaze` (normalised x/y eye-tracking target), `track_id`, `identity` (status + name). No raw video, no embeddings on the wire. | Built, in `Emotion/` |
| Greeting trigger | Consumer-side heuristic: face detected + roughly centered → greeting. If `identity.status == "known"`, greet by name; **every other status greets anonymously**. Still no gaze/landmark *model* — `gaze` is just the face-box centre. | Both halves built: `Kiosk/greetingd` (personalised Home-screen greeting + camera-active indicator) and `Animation/` (gaze → face-LCD eyes, blink, recognition cue, pygame). Neither verified without a camera/LCD |
| Speech-to-text | Vosk (`vosk-model-small-en-in` for English; per-language config added 2026-09-03, see below), offline, streaming, bridged to the kiosk over a localhost WebSocket (`punch-speechd`) | Built, in `Speech/`; unverified without hardware (no mic purchased) |
| Text-to-speech | Piper, local neural TTS, same WebSocket bridge | Built, in `Speech/`; unverified without hardware (no speaker purchased) |
| Chat / Q&A engine | Rule-based `chatEngine.js` (whole-word matching against `asietContent.js`) plus offline emergency replies, clock and arithmetic (`localSkills.js`). Answers first. | Built, in `punch_kiosk/src/data/` |
| Chat service (`punch-ragd`) | Questions no rule matched. Campus questions: retrieval over verified content, numbers checked. General questions: the model's own knowledge. Model: Gemini free tier, then Groq free tier, then on-board. Streams checked sentences. Generation off by default. | Built in `Kiosk/ragd/`, tested with a stand-in model (95 tests). **No real model, API key or board tested yet** — see §8 item 11 |
| Kiosk UI | React + Vite (`punch-kiosk/`) | Built |
| Localization | Beacon-based (ArUco), fixed markers in the one operating hall, weighted-average pose over solvePnP; go-to-goal controller; serial dead-man's-switch link to ShrikeFi | Built, in `Navigation/`; unverified without hardware (no dedicated camera, no printed/surveyed markers, no calibration, no ShrikeFi board) |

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

**Dr. Sarika signed off on this.** Confirmed by Emo 2026-09-03: she
approved both face detection and face recognition in advance. The separate
§1 naming question ("Emotion-Responsive" vs. the actual mechanism) is still
open. A visible sign near the robot explaining what the camera does is
recommended either way.

**RKNN, not Hailo.** Earlier design work (pre-AXON) assumed a Raspberry Pi 5
+ Hailo AI HAT+ and used the Hailo Dataflow Compiler / HailoRT. AXON's NPU
uses Rockchip's RKNN toolchain instead — a different SDK, different model
format (`.rknn` vs `.hef`), different runtime (RKNNLite vs HailoRT). `Emotion/`
has been migrated to RKNN; see `Emotion/notes.md` (2026-08-17 entry) for what
changed.

**Software additions, 2026-09-03 (companion-robot features, parallel to hardware sourcing):**
- `Animation/`: idle "breathing" motion added to the face-LCD state machine (§ see Animation/notes.md).
- `Kiosk/` (`punch-kiosk/src/data/chatEngine.js`): light rule-based session
  memory so a short follow-up ("what about CSE?") resolves against the
  previous turn's department — still fully keyword/rule-based, not an
  LLM (see below and Kiosk/notes.md).
- `Kiosk/`: "Ask Punch" accessibility toggle — larger text + read every
  reply aloud, not just voice-initiated ones (Kiosk/notes.md).
- `Speech/`: per-language model config (`SPEECH_LANGUAGE`: en/hi/ml) —
  config scaffolding only, not live language-switching and not actual
  Malayalam/Hindi model files or translated content yet. Vosk has no
  official Malayalam STT model as of this date; Piper does have both
  Hindi and Malayalam TTS voices. See Speech/notes.md for the full
  breakdown and what's still open.

**On using an LLM instead of/alongside the rule-based chat engine — raised
2026-09-03, direction agreed, and BUILT the same day as `Kiosk/ragd/`
(`punch-ragd`). What is built is the software; no model has been chosen and
no board has been benchmarked — see §8 item 11.** Emo asked about an AI model with no recurring
cost that answers everything about the college and auto-updates its
knowledge. §5's "deliberately not an LLM" choice exists specifically so
every answer is traceable to a verified fact on a public-facing college
kiosk (`punch-kiosk/README.md` "About the chat" already spells this out).
A hosted LLM API is billed per call — a real recurring cost even though
it isn't a flat "subscription" — which is why the agreed direction is a
**locally-hosted, retrieval-grounded (RAG) model, added behind the
existing rule engine rather than replacing it**: `chatEngine.js`'s rules
stay the fast, guaranteed-correct first pass; a small quantized
open-weight LLM (candidates discussed: Qwen2.5 1.5B/3B, Phi-3.5-mini,
Gemma2 2B — permissively licensed, 4-bit quantized; served locally via
Ollama/llama.cpp) only fires for questions the rules don't match, and
answers ONLY from retrieved verified content (`asietContent.js` + the
official site, via sentence-transformers embeddings + FAISS/Chroma),
refusing rather than guessing when nothing relevant is retrieved — a
small local model is *more* prone to hallucinating than a large hosted
one, not less, so this grounding isn't optional polish. Auto-updating the
knowledge base means a scheduled local re-ingestion script rebuilding the
vector index, no paid service.

*Implemented 2026-09-03 in `Kiosk/ragd/` — read that folder's README.md for
the full argument; the parts that change what this file says:*

- **The rules still answer first.** `chatEngine.js` now returns `matched`
  alongside its reply, and `ChatFrame.jsx` consults `punch-ragd` only when
  `matched` is false. Nothing a rule can answer ever reaches a model.
- **Three refusal points, not one.** Retrieval refuses below a score
  threshold and the model is never called; the prompt asks for a refusal
  sentinel; and every generated answer is checked so that each phone number,
  email, URL, year, percentage and bare number in it appears verbatim in the
  retrieved text — otherwise it is discarded. That last check is what keeps
  `chatEngine.js`'s original promise ("Punch never invents a phone number")
  true rather than merely likely. What it does *not* cover — misattributed
  numbers, wrong non-numeric facts, stale content, anything about dates —
  is listed in `Kiosk/ragd/README.md` and should not be assumed away.
- **Generation is off by default** (`RAG_LLM_ENABLED=0`). A fresh checkout
  retrieves and refuses. Turning it on is a deliberate per-deployment act.
- **No FAISS or Chroma** (a few hundred chunks do not need an ANN index) and
  **no web crawler** — ingestion reads `asietContent.js` via node plus an
  optional folder of human-reviewed text. Auto-updating means re-ingesting
  *reviewed* sources on a timer (`punch-ragd-reindex.timer`, daily 04:30);
  adding a source stays a human act, because a crawler would index whatever
  the site said that day and Punch would quote it in the lobby.
- **Runtime-agnostic**: `llm_client.py` speaks the OpenAI-compatible
  `/v1/chat/completions` endpoint that both llama.cpp's server and Ollama
  expose, so the runtime choice stays one environment variable while §8
  item 11 is open.

Originally floated as capstone work for ASIET's own CSE-AI students; Emo
asked for it to be built as production code instead (2026-09-03). Students
extending it should start from `Kiosk/ragd/README.md` "What this does not
guarantee" and "Open items".

**2026-12-26 — chatbot scope widened (supersedes "local model only" above).**
The team requires the robot to answer any question, with no subscription the
college has to pay. So: (1) general questions now have their own path, which
uses model knowledge; the rule that facts never come from a model's memory
still holds for everything about ASIET; (2) free cloud tiers are tried first
and the on-board model is the offline fallback. A free tier is not a paid
recurring cost, but its limits can change without notice, and it sends visitor
questions off the robot (details and limits: `Kiosk/ragd/README.md`).
`punch-ragd.service` stays localhost-only unless `punch-ragd-cloud.conf` is
installed. Still open: which on-board model, measured on AXON.


## 6. Folder Map

- `Budget/` — `ledger.md`, the real-spend tracker against the ₹1,30,000 total budget.
- `Hardware/` — component sourcing/vendor enquiry work. Not yet started (scaffold only).
- `Kiosk/` — the touchscreen UI (`punch-kiosk/`, React/Vite), its UX/perf notes, `greetingd/` — the bridge that brings Emotion/'s face signal into the kiosk browser — and `ragd/` — `punch-ragd`, the retrieval-grounded chat fallback that sits behind `chatEngine.js`'s rules (built and unit-tested, 81 tests; no model or board tested — see §8 item 11).
- `Animation/` — face-LCD expression/animation logic (`animation_service.py`, pygame), subscribing directly to Emotion/'s ZMQ face signal (own README "Design decisions" for why not through Kiosk/greetingd's bridge). Built and unit-tested (29 tests); unverified on real hardware — no LCD purchased, display setup (kmsdrm vs. sharing a session with Kiosk/'s Chromium) unconfirmed.
- `Emotion/` — camera-driven face detection + tracking + gaze + one-shot recognition service, runs on AXON. (Folder name kept for continuity with the approved project title; there is no emotion classification in it — see §1.) `ENROLMENT_PLAN.md` is the locked-but-unbuilt specification for how the founding gallery (HODs, deans, leadership) gets collected and how faculty get added after commissioning.
- `Speech/` — Vosk STT + Piper TTS voice pipeline (`punch-speechd`), bridged into the kiosk's existing chat engine over a localhost WebSocket. Built and unit-tested (33 tests, mocked backends); unverified on real hardware — no mic/speaker purchased yet.
- `Navigation/` — ArUco beacon localization (`beacon_service.py`) + go-to-goal driving over a serial dead-man's-switch link to ShrikeFi (`navigator_service.py`, `motion_protocol.py`, `motion_link.py`), plus the ShrikeFi-side firmware stub (`firmware/shrikefi_firmware.ino`). Built and unit-tested (57 tests); unverified on real hardware — no dedicated camera, no printed/surveyed beacon markers, no camera calibration, no ShrikeFi board available yet. Also open: nothing in the repo yet decides *when* the robot should move (see `Navigation/README.md` "Where do goals come from?").
- `Other/` — catch-all for anything that doesn't fit the above. Not yet started (scaffold only).
- `Architecture/` — this file: the cross-cutting, single-source-of-truth reference.
- `punch-kiosk/` — the actual React app backing `Kiosk/`.
- `punch-kiosk/Punch_Campus_Map_Kiosk_FULL_UPDATED_v3/` — standalone 3D campus map (plain HTML + three.js, no build step; **not yet wired into the React app's "Campus Map" panel**). Shows the campus, the Sri Bharati Tirtha (Main) block and the Sri Abhinava Vidyatirtha (Mech & AI) block as 3D cut-away floors, and gives part-by-part walking directions that always start from Punch on the Main Block ground floor. All map content is in its `map-data.js`. Unverified items (2026-11-10): the Main Block ground floor has no room map (corridors/stairs/lobby copied from the first floor), Punch's parking spot and the Abhinava block's roundabout-facing entrance are assumed — see that folder's README.

## 7. Budget Snapshot

Total sanctioned outlay ₹1,30,000. Phase 1 released ₹75,000 and is
**fully utilised** — balance in hand: nil. Reconciled 2026-09-17 against the
official Phase 1 accounts statement, which corrected three entries the ledger
was missing (21.5" body display ₹26,780.10, an earlier Claude subscription
payment ₹1,999, chassis base fabrication ₹8,292.85) and the AXON board's
figure (₹20,060 incl. GST/discount, not ₹20,000).

₹55,000 of the sanction remains unreleased. Completing the robot costs more
than that: `Budget/Phase2_Funding_Proposal.docx` (2026-09-17) puts the Phase 2
requirement at ₹93,100, or ₹64,600 if two contingency lines resolve
favourably — a shortfall of ₹38,100 or ₹9,600 against the approved outlay.
The two contingencies are §8 item 11's AXON benchmark (if AXON holds, no
Raspberry Pi 5 is needed: −₹22,000) and §8 item 8's shared-camera question
(if Emotion/ and Navigation/ share one capture process, no second camera:
−₹4,389). Both are engineering decisions that remove money from the ask.

Full itemized ledger, running totals, and any future purchases:
`Budget/ledger.md` — that file is the source of truth; this is a snapshot
only and will drift out of date.

## 8. Open Decisions

1. ~~Navigation/movement hardware~~ — **DECIDED 2026-08-16: ShrikeFi
   (ESP32S3 + FPGA)**, see §3. ~~AXON↔ShrikeFi command interface~~ —
   **DECIDED + BUILT 2026-09-03**: newline-delimited JSON over serial with
   a dead-man's-switch heartbeat, see §3/§4 and `Navigation/motion_protocol.py`.
   Remaining sub-items, not full open decisions: the ShrikeFi-side firmware
   is an unverified stub (no board to build/flash against), and several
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
   a Pi 5 might have filled are covered. Update 2026-09-03: a candidate
   task now exists — item 11's RAG/LLM server, as AXON's fallback if it
   can't hold up alongside its other jobs — but this is still unconfirmed
   until that benchmark actually runs, not a settled assignment.
5. **Camera — still not purchased.** Nothing in the ledger. `Emotion/` is
   fully built and unit-tested but has no hardware to run on. Recognition
   raises the bar slightly over detection: it wants roughly ≥112 px of face
   at 1–2 m (so ≥720p) and reasonable low-light behaviour for an indoor
   hall. Blocks every on-device item in `Emotion/README.md` §"What could not
   be verified here". For `Hardware/` to source. **Also blocks the match
   threshold** for the founding gallery (item 12): a threshold calibrated
   from phone footage is a threshold for a phone, and it is the number
   standing between a visitor and a dean's name being said out loud to
   them — see `Emotion/ENROLMENT_PLAN.md` §1. Collecting the enrolment
   media does not have to wait; shipping a threshold does.
6. ~~Dr. Sarika sign-off on face recognition~~ — **DECIDED: approved.**
   Confirmed by Emo 2026-09-03 — Dr. Sarika approved both face detection and
   face recognition in advance. See §5 for the consent/privacy posture the
   feature still has to follow regardless.
7. **Face LCD — still not purchased, resolution unknown.** Nothing in the
   ledger. `Animation/` is fully built and unit-tested against a
   placeholder 800x480 resolution (see `Animation/README.md` "What could
   not be verified here") but has no hardware to run on, and no confirmed
   pixel size to render at. Also open: whether `Animation/`'s pygame
   process can own a DRM/KMS display directly, or needs to share a
   windowing session with `Kiosk/`'s Chromium if both end up on AXON — see
   `Animation/README.md` item 2. For `Hardware/` to source; the
   display-sharing question needs a decision, not just a purchase.
8. **Navigation/'s camera — dedicated or shared with Emotion/?** Not
   decided. `Navigation/capture.py` currently assumes its own
   `cv2.VideoCapture` device; only one process can hold a given camera
   device, so if the robot ends up with a single camera, either
   `Emotion/` and `Navigation/` need to share frames/detections through
   one process, or a second camera needs to be purchased/mounted for
   beacon detection specifically. Related to #3/#5. Also needs a real
   `cv2.calibrateCamera` pass before any beacon pose estimate can be
   trusted — see `Navigation/README.md` "What could not be verified here"
   item 1.
9. **What triggers the robot to move?** Not decided, and not this
   codebase's call to make on its own — see `Navigation/README.md`
   "Where do goals come from?". `navigator_service.py` is built and ready
   to drive toward a goal it's given (CLI arg or a goal file), but nothing
   in the project yet defines when that should happen (greet-and-approach
   a visitor? patrol the hall? something else?).
10. **LiDAR for navigation — being explored, NOT decided.** Per Emo,
    2026-09-03: the team is planning/considering LiDAR for navigation.
    Nothing about this is settled yet — in particular whether it would
    *replace* the beacon-based (AprilTag/ArUco) localization documented as
    decided in §2/§5, or *supplement* it (e.g. an obstacle/safety layer
    while beacons keep doing localization). Until this is resolved, §2/§5's
    beacon-based localization remains the documented decision and
    `Navigation/`'s built-and-tested beacon code is unaffected. Revisit
    this item once the team has a direction.
11. **Where the chat's RAG/LLM layer (see §5 above) should physically
    run — direction set 2026-09-03, software now built, STILL NOT tested.** Reasoned through
    with Emo: AXON's genuinely continuous workload is face detection (plus
    the cheap-by-design animation render loop); Navigation's beacon
    detection and Speech's STT/TTS are bursty, and Navigation specifically
    is likely idle while the robot is stationary engaging a visitor at the
    kiosk (though item 9 above means that's not confirmed) — so the real
    question narrows to "can AXON run continuous face detection alongside
    one short burst of small-LLM inference per question," not "can it run
    everything in the architecture at once." Plan: benchmark a small
    quantized model (0.5-1.5B, 4-bit) on AXON specifically *while face
    detection is actively running*, before assuming a second board is
    needed. Fall back to one of the two spare, currently-unassigned
    Raspberry Pi 5 units (see §3) as a dedicated RAG/LLM server if AXON
    can't hold up — general-purpose Linux compute, no contention with
    AXON's other jobs, already-approved hardware. No benchmark run yet.

    Update 2026-09-03: the harness now exists —
    `Kiosk/ragd/tools/benchmark.py`. Run it twice on AXON, once with
    `emotion.service` stopped and once with it running and confirmed to be
    processing frames; the gap between the two is the answer, and the idle
    number alone tells you almost nothing. It prints p50/p90/p95 and no
    verdict, on purpose. Two further unknowns are now explicit rather than
    implied: **no model has been chosen** (Qwen2.5-1.5B-Instruct is the
    config default because it is Apache-2.0 and widely available in 4-bit
    GGUF, not because it was compared against Phi-3.5-mini or Gemma-2-2b on
    this corpus — and Gemma's licence is not OSI-style, which matters for a
    public deployment), and **storage is a real constraint**: a 4-bit 1.5B is
    roughly 1GB plus ~90MB for the embedding model, against AXON's 32GB total
    already shared with the OS and the RKNN models. Check free space before
    pulling several models to compare.

12. **Enrolment programme for the founding gallery — ARCHITECTURE LOCKED
    2026-09-11, NOT BUILT.** Full specification in
    `Emotion/ENROLMENT_PLAN.md`. Decided with Emo: (a) HODs, deans and
    leadership are enrolled offline from posed stills plus a short
    side-to-side video each, shot at roughly the robot's camera height and
    in the hall; (b) faculty added after commissioning are **queued** —
    captured at the robot, activated only after an admin approves them on
    the laptop, so a bypassed screen gate can only create a pending file,
    never a gallery entry; (c) the kiosk ships a **provision** for that
    capture, disabled by default, rather than the whole flow; (d) source
    media is **kept off-robot** on one department machine until the end of
    the project, because a model or quantisation change invalidates every
    embedding and re-enrolment without the media means chasing deans a
    second time — this specific needs Dr. Sarika's explicit yes, the
    earlier recognition sign-off does not obviously cover it; (e) how many
    templates to store per person (1 vs 3 vs more) is deliberately **not**
    decided up front — schema v2 supports K templates and
    `tools/eval_gallery.py` measures the options on the project's own data.

    Three things in that plan are corrections to what is already built, not
    additions, and they are the reason this is an open item rather than a
    closed one: `gallery.match()`'s margin check **must** aggregate per
    person before multi-template ships (two templates of one face sit
    inside the margin, so everyone would resolve to `unknown` forever);
    `calibrate_threshold.py` currently fixes a *verification* FAR while the
    robot does *identification*, which understates the real per-visitor
    risk roughly N-fold; and the threshold goes stale as the gallery grows,
    so the gallery size at calibration needs recording and warning on.

    Not an open decision, but the expectation attached to it should be set
    before the demo, not after: no threshold gives 100% recognition and 0%
    wrong-name greetings, and this module is built to buy the second with
    the first. See `Emotion/ENROLMENT_PLAN.md` §0.

---

Should the project Instructions be updated to formally point future tasks
at this file as the canonical architecture reference? Flag this back to Emo
for a decision rather than assuming.
