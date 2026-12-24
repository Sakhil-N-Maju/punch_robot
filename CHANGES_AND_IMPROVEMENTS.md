# Punch Robot — Detailed Change Log & Subsystem Improvement Report

> Last updated: 2026-12-15  
> Repository: `punch_robot` (ASIET AI-Powered Receptionist & Companion Robot)  
> Scope: Part 1 documents all changes implemented in the `punch_kiosk` React/Vite application since commit `57f0db9`. Part 2 documents each High-Priority Software Fix applied across the non-kiosk subsystems (`Kiosk/ragd/`, `Emotion/`, `Animation/`, `Navigation/`, `Speech/`, `Kiosk/greetingd/`, and `Architecture/`), along with automated verification results.

---

## Part 1 — Changes Implemented So Far (`punch_kiosk/`)

All UI, content, offline-asset, and companion-avatar changes below were built on top of commit `57f0db9` in [punch_kiosk/](punch_kiosk/).

### 1. Typography & Greeting Presentation
- **Added bundled offline serif display font**: Installed `@fontsource/libre-baskerville` (`400` and `700` weights) in [package.json](punch_kiosk/package.json) and imported it in [main.jsx](punch_kiosk/src/main.jsx), defining `--punch-font-serif: 'Libre Baskerville', Georgia, serif` in [tokens.css](punch_kiosk/src/styles/tokens.css).
- **Updated Home Greeting Headline**: Styled the primary greeting headline (`"Good Morning/Afternoon/Evening, ASIET!"`) in [Greeting.jsx](punch_kiosk/src/features/home/Greeting.jsx) with `var(--punch-font-serif)`, `fontSize: 52`, `fontWeight: 700`, `letterSpacing: '-0.6px'`.
- **Passed click handlers safely**: Updated [App.jsx](punch_kiosk/src/App.jsx) (`openChat`) and [DetailPanel.jsx](punch_kiosk/src/features/detail/DetailPanel.jsx) so React click `SyntheticEvent` objects are never treated as initial chat query strings (`typeof query === 'string'`).

### 2. Pure-SVG Animated Punch AI Companion & Chatbot Avatar
- **Ported HTML-rigged SVG robot to React**: Created [PunchArtwork.jsx](punch_kiosk/src/components/core/PunchArtwork.jsx) containing the complete 3D-shaded vector robot rig (`PunchRobotStageSvg`), scoped gradient/filter IDs (`useId()`), miniature chest ASIET kiosk screen, glowing cyan ear pods/waist band, articulated shoulder/elbow/wrist/finger/thumb kinematics (`ArticulatedArm`), Hermite spline tracks (`PUNCH_TRACKS`), blinking eyes, and 4 cross-fading SVG facial expressions (`Round`, `Happy`, `Wink`, `Think`).
- **Removed video/poster runtime overhead**: Avoided `<video>` element decoder and RAM overhead (no `.mp4` or `.webm` runtime buffers) and removed generated media files from `public/assets/`.
- **Standing Home Mascot with Expression-Synced Elevated Cloud**: Created [PunchMascot.jsx](punch_kiosk/src/components/core/PunchMascot.jsx) driven cleanly by `requestAnimationFrame` (pausing cleanly under `prefers-reduced-motion: reduce`), paired with an elevated sculpted `#cloudShapes` speech bubble (`PunchCloudBackdrop`, `z-index: 60`) anchored above adjacent cards whose writing updates in real time alongside Punch's active expression (`GREETING`, `WELCOME`, `CAMPUS INFO`, `QUICK HELP`, `THINKING`).
- **Placed companion beside Carousel**: Integrated `<PunchMascot>` into the right companion column (`274px`) of [Carousel.jsx](punch_kiosk/src/features/home/Carousel.jsx) (`z-index: 6`, `overflow: visible`) wired via `onOpenChat` from [HomeFrame.jsx](punch_kiosk/src/features/home/HomeFrame.jsx).
- **Reused SVG Headshot Across Chatbot & Footer**:
  - Created [PunchAvatar.jsx](punch_kiosk/src/components/core/PunchAvatar.jsx) wrapping `PunchHeadSvg` inside a circular mint-turquoise badge.
  - Updated [ChatFrame.jsx](punch_kiosk/src/features/chat/ChatFrame.jsx) (`ChatHeader` `50px` and `EmptyState` `128px`), [MessageBubble.jsx](punch_kiosk/src/components/feedback/MessageBubble.jsx) (`38px`, switching automatically between `'thinking'` while typing and `'happy'` on reply), and [AssistantBar.jsx](punch_kiosk/src/features/home/AssistantBar.jsx) (`58px` beside `"PUNCH · Your AI Receptionist"`).
  - Added `@keyframes punchFloat`, `punchArmWave`, `punchBlink`, and `punchCloudPop` in [tokens.css](punch_kiosk/src/styles/tokens.css).

### 3. Academics, Programs & Faculty Directory
- **Separated B.Tech AI & Data Science**: Updated [asietContent.js](punch_kiosk/src/data/asietContent.js) so `Artificial Intelligence and Data Science` (`AI&DS`) is its own distinct B.Tech entry while sharing the CSE/AI faculty list.
- **Removed redundant `PROGRAMS & INTAKE` section**: Removed the `detail.programs` (`PROGRAMS & INTAKE`) block from [DepartmentProfile.jsx](punch_kiosk/src/features/detail/panels/DepartmentProfile.jsx) inside program detail pages so B.Tech/M.Tech/Ph.D subsections do not repeat inside individual course views.
- **Centered HoD + 3-Column Faculty Grid**: Replaced the compact horizontal list rows in [AcademicsPanel.jsx](punch_kiosk/src/features/detail/panels/AcademicsPanel.jsx) (`FacultyPortrait`, `FacultyCard`, `ProgramDetailPage`) with a featured centered HoD portrait card at top followed by a symmetric 3-column grid (`gridTemplateColumns: 'repeat(3, minmax(0, 1fr))'`) showing larger portraits, bold faculty names, and designations beneath each portrait across every department.

### 4. Quick Access Placement Section & Offline Official Images
- **Replaced Home "Ask Punch" Quick Access card**: Updated [QuickAccess.jsx](punch_kiosk/src/features/home/QuickAccess.jsx) and [App.jsx](punch_kiosk/src/App.jsx) (`PANELS.placement`) so the 6th Quick Access card opens **Placements & Training** (with `Icon.jsx` support for `'briefcase'`).
- **Created dedicated Placements panel**: Added [PlacementPanel.jsx](punch_kiosk/src/features/detail/panels/PlacementPanel.jsx) backed by rich placement stats, major recruiters, recruiter/student testimonial/drive photo galleries, and cell contact info in [asietContent.js](punch_kiosk/src/data/asietContent.js) and local assets under `punch_kiosk/public/assets/placement/`.
- **Pulled offline institutional photography**: Downloaded and wired local offline images from `adishankara.ac.in` across `public/assets/about/`, `public/assets/events/`, `public/assets/campus/clubs/`, `public/assets/campus/ieee/`, `public/assets/campus/iipc/`, `public/assets/campus/nss/`, `public/assets/campus/social/`, `public/assets/campus/support/`, and `public/assets/campus/fests/`.

### 5. Campus Life, IEEE, Clubs, Social Service, Student Support & Grievances
- **Complete directory sub-pages & photo galleries**: Expanded [CampusPanel.jsx](punch_kiosk/src/features/detail/panels/CampusPanel.jsx) (`DirectoryItemCard`, `FacilityGalleryPage`, `PhotoLightbox`) and [asietContent.js](punch_kiosk/src/data/asietContent.js) with full structured profiles (descriptions, office bearers/coordinators, activities, highlights, contact info, and offline gallery photos) for:
  - **IEEE Student Branch ASIET (STB64841)** (`ieee` data + dedicated IEEE chapters/awards view).
  - **Clubs & Professional Associations (23 clubs)**: IEEE, ASME, SEEM, ISME, GDSC, SAE INDIA, BMESI, AI Club, CodeX, RAS, ISA, TRS, CSI Club, Photography Club, Electoral Literacy Club, Drone Club, TinkerHub, Arts & Theatre Club, Literary Club, Quiz Club, Mathematics Club, Science Club, and Entrepreneurship Club.
  - **Social Service Initiatives (11 groups)**: NSS, Bhoomithra Sena, Unnat Bharat Abhiyan, Swachh Bharat, Red Ribbon Club, River Rejuvenation, Mappathon, Tourism Club Kerala, Standards Club, Bhumi Club, and ASAAD Sena.
  - **Student Support & Welfare (8 committees/programs)**: Anti-Ragging Cell, Student Grievance Redressal Committee (SGRC), Gender & Equity Cell, SC/ST Committee, Women Empowerment Cell, Internal Complaints Committee, Student Welfare Committee, and Scholarship Programs.
- **About, Admissions, Events, Grievance & Chatbot knowledge sync**:
  - [AboutPanel.jsx](punch_kiosk/src/features/detail/panels/AboutPanel.jsx): added `LeaderPortraitCard` leadership photos, institutional vision/mission, statutory affiliations, and directory details.
  - [AdmissionsPanel.jsx](punch_kiosk/src/features/detail/panels/AdmissionsPanel.jsx): expanded eligibility, PG fees (`M.Tech`, `MBA`, `MCA`), scholarships, and reception/admissions contact cards.
  - [EventsPanel.jsx](punch_kiosk/src/features/detail/panels/EventsPanel.jsx): added `EventPhotoCard` and `EventLightbox` interactive photo previews for all events and campus news.
  - [GrievancePanel.jsx](punch_kiosk/src/features/detail/panels/GrievancePanel.jsx): added national AICTE/UGC Anti-Ragging Helpline (`1800-180-5522`) and coordinator contact (`+91 94477 10028`).
  - [chatEngine.js](punch_kiosk/src/data/chatEngine.js): synchronized keyword intents/responses for IEEE STB64841, clubs, placements, anti-ragging/helplines, scholarships, and AI&DS updates.

---

## Part 2 — High-Priority Subsystem Software Fixes Applied

Below are the concrete, software-only fixes implemented across the non-kiosk subsystems (`Kiosk/ragd/`, `Emotion/`, `Animation/`, `Navigation/`, `Speech/`, `Kiosk/greetingd/`, `punch_kiosk/` bridges, and architecture docs), along with unit-test verification results.

---

### 1. `Kiosk/ragd/` — Broken Path Repair, Full Corpus Ingestion, Index Rebuild & Guard Hardening
- **Fixed `punch-kiosk` → `punch_kiosk` directory rename drift**:
  - Updated `Config.content_js` default path in [Kiosk/ragd/config.py](Kiosk/ragd/config.py) and `_CONTENT` in [Kiosk/ragd/tests/test_ingest.py](Kiosk/ragd/tests/test_ingest.py) from `punch-kiosk/src/data/asietContent.js` to `punch_kiosk/src/data/asietContent.js`.
- **Expanded structure-aware ingestion (`chunks_from_content` in [Kiosk/ragd/ingest.py](Kiosk/ragd/ingest.py))**:
  - Added handlers for all newly added exports in `punch_kiosk/src/data/asietContent.js`: `phdProgramMeta`, `helplines`, `studentSupportDetails`, `grievance`, `clubDetails`, `ieee` (`overview`, `societies`, `highlights`), `campusActivities`, `socialServiceDetails`, `placement` (`contact`, `overview`, `drives`), and `campusFests`, via a shared `add_rich_list()` helper so summaries and highlights are ingested uniformly.
  - Enriched existing handlers to include newly added fields: `institution` (`establishedDate`, `trust`, `affiliation`, `workingHours`, `vision`, `mission`, `sisterInstitutions`), `contact` (`principalEmail`), `facilities` & `innovationCenters` (`summary` and `highlights`), and `admissions` (`applicationFeePG`, `eligibility`, `scholarships`).
- **Rebuilt derived vector index ([Kiosk/ragd/data/index/](Kiosk/ragd/data/index/))**:
  - Ran `tools/build_index.py` against `punch_kiosk/src/data/asietContent.js`, expanding the index from **111** stale chunks to **274 self-contained chunks** (`hashing:2048` embedder: `6` accreditation, `6` admission, `51` club, `20` contact, `61` department, `27` event, `38` facility, `31` faculty, `7` institution, `27` program).
- **Hardened temporal & currency guards**:
  - Updated `build_messages()` in [Kiosk/ragd/prompt.py](Kiosk/ragd/prompt.py) with an optional `today` ISO date parameter (defaulting to `date.today().isoformat()`) instructing the model not to present dates before today as upcoming.
  - Expanded `_MONEY_RE` in [Kiosk/ragd/guards.py](Kiosk/ragd/guards.py) to extract `INR` and `rupees` amounts in addition to `₹` and `Rs.`, and tightened `_claim_supported()` so masked digit strings under 6 digits inside `"phone"` are still word-boundary checked against `context` instead of passing unconditionally.
- **Verification**:
  - Added `test_ingests_expanded_asiet_sections` ([test_ingest.py](Kiosk/ragd/tests/test_ingest.py)) and `test_guards_extract_inr_and_rupees_money_and_reject_short_ungrounded_mask` ([test_guards.py](Kiosk/ragd/tests/test_guards.py)).
  - Executed `python tests/run_all.py` (Python 3.10 with Node on PATH): **`83/83 passed`** (`test_answer`: 12, `test_guards`: 25, `test_ingest`: 11, `test_prompt`: 5, `test_protocol`: 8, `test_retrieval`: 22).

---

### 2. `Emotion/` — Schema v2 Multi-Template Gallery, `signed_yaw()`, Capture & Detector Crash Hardening
- **Migrated gallery storage to Schema v2 (`SCHEMA_VERSION = 2` in [Emotion/gallery.py](Emotion/gallery.py))**:
  - Updated `Gallery.load()` to read both Schema v2 multi-template entries (`templates: [{"embedding": ...}, ...]`) and legacy Schema v1 single-vector entries (`embedding: [...]`), while keeping `len(gal)` equal to the number of enrolled people and tracking a row-to-person `self.owner` index array.
  - Updated `Gallery.add()` to write Schema v2 `templates`, optional `display_name`/`role`, and normalised template vectors cleanly while remaining backward compatible with single-embedding callers.
- **Resolved the multi-template self-ambiguity margin bug**:
  - Added `Gallery.person_similarities(embedding)` computing `np.maximum.at` cosine similarity grouped by `self.owner` so `Gallery.match()` compares top-1 vs runner-up **across distinct enrolled people** rather than competing two templates of the same person against each other.
  - Updated sibling callers in [Emotion/calibrate_threshold.py](Emotion/calibrate_threshold.py) (`collect()`) and [Emotion/enroll.py](Emotion/enroll.py) (`enrol_person()` near-duplicate check) to consume `gallery.person_similarities(emb)`.
- **Centralized horizontal yaw estimation ([Emotion/align.py](Emotion/align.py))**:
  - Moved `signed_yaw(kps)` into `Emotion/align.py` alongside `pose_asymmetry_ratio(kps)` and delegated `Emotion/tools/survey_media.py`'s local `signed_yaw()` helper to `align.signed_yaw(kps)`.
- **Hardened runtime camera, detector guards & Windows compatibility**:
  - Updated `USBCamera` in [Emotion/capture.py](Emotion/capture.py) to fall back to `cv2.CAP_DSHOW` when opening integer camera indexes on Windows, retry up to `max_read_retries=3` transient read failures, and attempt one device reopen before raising `RuntimeError`.
  - Wrapped `detector.infer()` in [Emotion/emotion_service.py](Emotion/emotion_service.py) with a `guards.GuardError` handler so a lens-capped/dark frame warns and publishes `face_detected=False` (`analyzing=True`) rather than crashing the systemd process.
  - Added `hasattr(socket, "AF_UNIX")` guard in [Emotion/sdnotify.py](Emotion/sdnotify.py) so dev/off-board runs on Windows no-op safely instead of raising `AttributeError`.
- **Verification**:
  - Added `test_signed_yaw_tracks_left_right_symmetry` ([test_align.py](Emotion/tests/test_align.py)) and `test_schema_v2_multi_template_aggregates_margin_per_person` + `test_schema_v1_backwards_compatibility_on_load` ([test_gallery.py](Emotion/tests/test_gallery.py)).
  - Executed `python tests/run_all.py` (Python 3.14, Windows sandbox): **`98/104 passed`** — all unit tests in `test_align` (11), `test_bulk_enroll` (6), `test_enroll` (10), `test_identity` (12), `test_scrfd` (12), `test_smoothing` (11), `test_tracker` (10), plus all 12 new/existing logic tests in `test_gallery` and 12 in `test_guards` passed. The 6 remaining failures are Windows-host POSIX/filesystem mismatches (`0o600` NTFS mode in `test_gallery_file_is_not_world_readable`, 4 hardcoded `/tmp/...` writes in `test_guards`, and `socket.AF_UNIX` server creation in `test_sdnotify.py`).

---

### 3. `Animation/` — Pending → Known Greeting Upgrade, ZMQ Resilience & LRU Cache Pooling
- **Fixed `pending` → `known` greeting upgrade in `FaceAnimationState.update()` ([Animation/state.py](Animation/state.py))**:
  - Replaced `self._greeted_tracks = set()` with `dict` tracking `{track_id: "pending" | "known" | "unknown"}`. When a visitor enters while recognition is `"pending"`, the initial `"greeting_unknown"` triggers as before, and once ArcFace finishes voting `"known"` on that same `track_id`, `FaceAnimationState` now upgrades cleanly to `"greeting_known"` without re-greeting tracks that already resolved as `"unknown"` or `"known"`.
- **Hardened background ZMQ thread ([Animation/face_source.py](Animation/face_source.py)) & service entry ([Animation/animation_service.py](Animation/animation_service.py))**:
  - Added startup retry loop (`self._stop.wait(1.0)`) on `_socket_factory()`, explicit `zmq.Again` / `TimeoutError` filtering, logging + `0.25s` backoff on unexpected socket errors to avoid silent thread death or CPU busy-spinning, top-level exception logging in `animation_service.py:main()`, and `hasattr(socket, "AF_UNIX")` guard in [Animation/sdnotify.py](Animation/sdnotify.py).
- **Eliminated per-frame allocations & cache-wipe spikes**:
  - Updated [Animation/renderer_pygame.py](Animation/renderer_pygame.py) to use `collections.OrderedDict` LRU eviction on `_blur_cache` (cap 96) and added a bounded 24-entry `SRCALPHA` `_scratch_pool` reused across `_blit_alpha_shape()` calls.
  - Updated [Animation/renderer_sprites.py](Animation/renderer_sprites.py) to include `placement.alpha` in `_transformed()`'s `OrderedDict` LRU key (cap 128), removing per-frame `surface.copy(); surface.set_alpha(...)` allocations for dimmed brows.
- **Verification**:
  - Added `test_pending_identity_upgrades_to_greeting_known` and `test_resolved_unknown_does_not_regreet_on_later_frames` ([test_state.py](Animation/tests/test_state.py)).
  - Executed `python tests/run_all.py`: **`36/36 passed`** (`test_face_source`: 10, `test_layout`: 10, `test_state`: 16). *(Note: `renderer_pygame.py` and `renderer_sprites.py` do not run under automated unit tests here and remain visually/manually verified when pygame + display hardware are present.)*

---

### 4. `Navigation/` — Live `NAV_GOAL_FILE` Hot-Reload & ShrikeFi Serial Firmware Guards
- **Live goal reloading ([Navigation/navigator_service.py](Navigation/navigator_service.py))**:
  - Added `GoalWatcher` (polled every tick inside `run()` when no CLI `--goal` override is set) watching `NAV_GOAL_FILE` `mtime` so external processes can write new `{"x": ..., "y": ..., "theta_deg": ...}` goals or `{"clear": true}` live without restarting `punch-navigatord`. Malformed JSON overwrites log a warning and preserve the last valid goal cleanly.
- **Firmware frame safety & zero-heap parsing ([Navigation/firmware/shrikefi_firmware.ino](Navigation/firmware/shrikefi_firmware.ino))**:
  - Replaced `Arduino String` heap concatenations in `extractString()` / `extractNumber()` with stack-only `findJsonValue()` (handling optional whitespace around `:` and escaped quotes).
  - Parsed `"seq"` in `handleLine()` to drop stale/duplicate out-of-order packets (`seq > 1 && seq <= lastSeq`) and included `"last_seq"` in `sendStatus()` telemetry.
  - Fixed silent serial line truncation in `loop()` by tracking `lineOverflow` and discarding the entire frame when a line reaches `sizeof(lineBuf)` (256 bytes). *(Note: motor output `applyMotorCommand()` and `battery_v` ADC remain documented hardware stubs until physical wiring/board arrive.)*
- **Cross-platform notifier safety**: Added `hasattr(socket, "AF_UNIX")` guard in [Navigation/sdnotify.py](Navigation/sdnotify.py).
- **Verification**:
  - Added `test_goal_watcher_hot_reloads_and_survives_malformed_json` ([test_navigator.py](Navigation/tests/test_navigator.py)).
  - Executed `python tests/run_all.py`: **`58/58 passed`** (`test_beacon_detector`: 7, `test_beacon_map`: 4, `test_marker_pose`: 3, `test_motion_link`: 6, `test_motion_protocol`: 9, `test_navigator`: 10, `test_pose2d`: 11, `test_pose_source`: 5, `test_publisher`: 3).

---

### 5. `Kiosk/greetingd/`, `Speech/`, Bridge Env Overrides & Architecture Docs Sync
- **GreetingBridge automated test coverage ([Kiosk/greetingd/tests/test_server.py](Kiosk/greetingd/tests/test_server.py))**:
  - Added async fan-out unit tests verifying `GreetingBridge.register()` sends `hello`, broadcasts `presence` + `greet` across clients, prunes failing/disconnected clients cleanly, and resets presence on staleness (`None`).
  - Executed `Kiosk/greetingd/tests/run_all.py`: **`24/24 passed`** (`test_face_client`: 16, `test_protocol`: 7, `test_server`: 1).
- **Configurable WebSocket endpoints & systemd `AF_UNIX` safety**:
  - Added `import.meta.env?.VITE_GREETINGD_URL` and `import.meta.env?.VITE_SPEECHD_URL` overrides (falling back to `ws://localhost:8766` and `ws://localhost:8765`) in [useFaceGreeting.js](punch_kiosk/src/hooks/useFaceGreeting.js) and [useSpeechRecognition.js](punch_kiosk/src/hooks/useSpeechRecognition.js).
  - Added `hasattr(socket, "AF_UNIX")` guards in [Speech/sdnotify.py](Speech/sdnotify.py), [Kiosk/greetingd/sdnotify.py](Kiosk/greetingd/sdnotify.py), and [Kiosk/ragd/sdnotify.py](Kiosk/ragd/sdnotify.py).
  - Executed `Speech/tests/run_all.py`: `test_config` (7), `test_extract_grammar` (4), `test_protocol` (6), `test_session` (6), and `test_vad` (7) (**30/30 passed**); execution halted importing `test_ws_server.py` (`ModuleNotFoundError: No module named 'websockets'` on the local Windows Python interpreters).
- **Architecture & 3D Campus Map documentation sync**:
  - Updated [Architecture/ARCHITECTURE.md](Architecture/ARCHITECTURE.md) §6 to reflect the `punch_kiosk/` directory rename and note that `Punch_Campus_Map_Kiosk_FULL_UPDATED_v3/` is integrated into `punch_kiosk` via `vite.config.js` (`/campus-map/`) and `MapPanel.jsx` (`<iframe>` + keyboard `postMessage` bridge), covering Main Block, Mech & AI Block (`abh-g`..`abh-2`), and Civil Block (`civil-g`..`civil-3`).
  - Updated [Punch_Campus_Map_Kiosk_FULL_UPDATED_v3/README.md](punch_kiosk/Punch_Campus_Map_Kiosk_FULL_UPDATED_v3/README.md) with the added Mech & AI 2nd floor, Civil Block (`civil-g`..`civil-3`), `CIVIL_STAIRS` assumption, and kiosk integration note.
- **Kiosk production bundle build**: `npm run build` inside [punch_kiosk/](punch_kiosk/) exited `0` (`dist/assets/index-KFmjt4kj.js`, built in `8.44s`).

---

## Summary of Remaining Hardware-Blocked Items (unchanged by software fixes)
- Physical camera selection/sharing (`Emotion/` + `Navigation/`) and `cv2.calibrateCamera` intrinsics + hall ArUco survey (`beacon_map.json`).
- AXON on-board RKNN model conversion (`det_500m.rknn`, `w600k_r50_fp16.rknn`), hall identification threshold calibration (`calibrate_threshold.py --write`), and `Kiosk/ragd/tools/benchmark.py` for local LLM selection vs. spare Raspberry Pi 5.
- Face LCD purchase, native resolution check, and DRM/KMS vs. shared display session verification for `Animation/`.
- Microphone/speaker purchase + ALSA echo/latency tuning for `Speech/`, and ShrikeFi board flashing, BTS7960 motor PWM kinematics, encoder feedback, battery ADC, and LiDAR integration for `Navigation/`.

