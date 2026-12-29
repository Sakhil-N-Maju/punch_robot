# Punch: project documentation

Last updated: 29 Dec 2026. See [How to update this file](#how-to-update-this-file).

## Project overview

Punch is a wheeled reception robot for one college hall. It greets visitors, answers questions about Adi Shankara Institute of Engineering and Technology (ASIET) by touch and voice, shows an animated face, and guides people with a 3D campus map.

Its approved title is *AI-Powered Emotion-Responsive Social Interaction Robot*. The delivered behaviour is face detection, consent-based recognition and a warm greeting; it does not classify emotions.

| Item | Detail |
| --- | --- |
| Department | Artificial Intelligence and Data Science, ASIET |
| Guide | Dr. Sarika S., HoD |
| Team (S7 CSE-AI) | Nima Fathima, Sakhil N Maju, Ashna Thajudheen |
| Code | Git repository on GitHub, first commit 7 Jul 2026 |

### Physical design (specification)

| Part | Specification |
| --- | --- |
| Height | 5 ft |
| Base | 22 × 20 in, differential drive: 2 driven wheels and 2 casters |
| Body screen | 21.5 in touchscreen, tilted about 12°, mounted 28 to 47 in from the floor |
| Face screen | 10.1 in LCD, 1280 × 800 |
| Head | 3D-printed |
| Base shell | Laser-cut perforated acrylic mesh, 3 to 5 mm |
| Arms | Decorative, non-moving |

## Goals and guiding decisions

The team wants a robot that visitors would not take for a student build and that shows its CSE-AI skills.

- **Priorities (26 Dec):** interfaces, voice, face identification, eye tracking and, above all, a chatbot that answers any question graciously.
- **Cost:** no paid chatbot subscription for the college.
- **Voice:** natural, understandable both ways, and correct with Indian names, using compact models.
- **Trust:** college facts come from verified sources, no fee figures are given, and replies speak of the college as “we” and “our”.
- **Local knowledge:** places in Kerala and college fest names.
- **Privacy:** consent for face enrolment and voice recordings; recordings stay local and out of the repository.
- **Literature survey (26 Dec):** a targeted web search, not a systematic review, of public-facing and conversational robots from 1997 to 2026. It concluded that a campus robot should answer from verified data first, and be judged on response delay and turn-taking as much as on the model.

## Timeline of the work

The project moved from design and a touchscreen kiosk in July to an integrated, voice-enabled assistant in December 2026.

| When (2026) | Milestone |
| --- | --- |
| 7 to 8 Jul | Repository set up; kiosk accessibility and touch pass; first emotion-recognition pipeline and voice design |
| 31 Jul to 17 Aug | AXON board, motors, drivers and ShrikeFi bought; scope and compute redesigned around face detection on AXON |
| 19 to 29 Aug | Consent-based face recognition, voice service, face-greeting link to the kiosk |
| 3 to 5 Sep | Animated face, beacon navigation code, chatbot retrieval service; LiDAR bought |
| 11 to 22 Sep | Enrolment plan; enrolment photos and video collected and checked for 20 HoDs, deans and leadership; cut-ready base drawings, custom face art, Phase 2 funding request |
| 10 Nov | 3D campus map with indoor and outdoor directions |
| 24 Nov to 16 Dec | Battery, displays, camera, microphone, power and fabrication purchases |
| 12 to 24 Dec | Campus Life galleries, Punch mascot, eye tracking, boot scripts; ROS and LiDAR navigation reported done |
| 25 to 26 Dec | New speech recognition and voice; chatbot rebuilt to answer general questions; website content added; literature survey of similar robots |
| 27 to 29 Dec | Interface redesign, first voice tests on a laptop, Indian-name pronunciation work |

## System architecture and compute

One AXON board (8 GB RAM, 32 GB storage, 6 TOPS NPU) runs the visitor-facing software, and a Raspberry Pi runs navigation.

```mermaid
flowchart LR
  cam["Webcam: sees visitors"] --> axon
  mic["USB microphone: hears questions"] --> axon
  touch["Touch input: taps and typing"] --> axon
  subgraph axon["AXON AI-Edge Computer"]
    face["Face service: detect, track, recognise, gaze"]
    kiosk["Kiosk app and campus map"]
    chat["Chatbot: rules, college search, language model"]
    speech["Speech service: speech to text and text to speech"]
    anim["Face animation: eyes follow, mouth talks"]
  end
  axon --> body["Body screen: 21.5 in touchscreen"]
  axon --> lcd["Face screen: 10.1 in LCD"]
  axon --> spk["Speaker: 40 W"]
  subgraph nav["Navigation"]
    lidar["LiDAR: RPLiDAR C1"] --> pi["Raspberry Pi: ROS navigation"] --> drive["Drive hardware: ShrikeFi and motors"]
  end
```

AXON software has so far been run on a PC or laptop.

Services talk over local ZeroMQ and WebSocket links, so each can be restarted on its own.

### How the compute plan evolved

| Iteration | Plan |
| --- | --- |
| 1 (early Jul) | Two Raspberry Pi 5 boards with a Hailo AI HAT+ |
| 2 (17 Aug) | AXON as the main board; its NPU replaces the AI HAT+ |
| 3 (16 to 19 Aug) | ShrikeFi (ESP32-S3 with FPGA) added for motor control |
| 4 (25 to 27 Dec) | A Raspberry Pi dedicated to ROS navigation; Pi 4B and Pi 5 both tried |
| 5 (27 Dec) | Raspberry Pi 5 (8 GB) recommended for the navigation board: navigation used about 4 GB of memory in trials, so a 4 GB board would be too small. No purchase recorded as of 29 Dec |

## Face detection and recognition

The face service finds visitors, tracks them, tells the eyes where to look, and recognises only people who have consented to enrolment.

**How it works:** SCRFD-500M detects faces, a tracker gives each visitor a stable ID, and ArcFace (w600k\_r50) compares one face sample with the enrolled gallery. Recognition needs several agreeing frames before it greets anyone by name. If no enrolled face is a clear enough match, Punch greets the visitor warmly without using a name rather than guessing.

**Speed and accuracy choices:** detection uses a smaller, faster 8-bit form of the model, since a box a pixel or two out makes no difference to the eyes or the greeting. The recogniser is kept at higher precision, because telling two people apart depends on small differences. Each converted model is checked against the original before it is used, and the match threshold comes from measured data rather than a fixed number.

**Privacy rules built into the code:** enrolment requires a recorded consent, only numeric face embeddings are stored (no photographs), the running service cannot write to the gallery, and a person can be removed. Dr. Sarika approved face detection and recognition.

| Iteration | What changed |
| --- | --- |
| 1 (8 Jul) | Designed emotion classification (SCRFD plus FER+) for a Hailo accelerator and built the first camera-to-label pipeline, tested with a mock camera and mock models only. Frames stayed in memory; the face screen and kiosk were to receive only labels, over ZeroMQ. Unclear or missing faces defaulted to neutral |
| 2 (17 Aug) | Scope changed to face detection plus a warm greeting; moved to AXON’s RKNN runtime |
| 3 (19 Aug) | Added recognition from a single reference photo, visitor tracking with stable IDs, gaze output for the eyes, and the consent-only rules above. Detection, tracking and gaze run on every frame; recognition runs about once per visitor, which is what makes the higher-precision recogniser affordable |
| 4 (25 to 28 Aug) | Pose check before recognising, multi-photo and bulk enrolment, watchdog, thermal protection; real detector and recogniser models tried on a PC |
| 5 (11 Sep) | Wrote the enrolment plan for HoDs, deans and leadership |
| 6 (15 Sep) | Found that the face service had been detecting nothing at all when run on a PC or laptop: the step that reads the detector's output was discarding every real result, so no face was ever found. The automated tests had not caught it, because they were written in the shape the code expected rather than the shape the real model produces. Fixed, with tests added for the real shape. Enrolment photos and video were then collected for 20 of the 22 HoDs, deans and leadership, and checked with a new survey tool that reports, per person, whether the media is usable and offers the best frames for someone to choose between |
| 7 (16 to 17 Sep) | A reference photo may now hold a second, smaller face, such as a framed photograph on the wall or the subject's own ID badge, instead of being refused; the previous rule discarded 23 of 39 good frames of the Principal for that reason. The match threshold is now measured the way the robot works, each visitor compared against the whole gallery rather than against one person at a time, and the number of enrolled people is stored with it, so the threshold is flagged once more people are added. A preview tool shows what the service sees, with names and match scores, for checking without the board |
| 8 (Dec) | Gallery holds several face samples per person; eye tracking follows the visitor; CPU detection wired into the installer; NPU use enabled |

### Enrolment design (decided 11 Sep, not yet built)

- HoDs, deans and leadership are enrolled first, offline, from posed photos and a short video.
- Faculty added later are queued at the robot and activated only after an admin approves them on a laptop. The kiosk keeps a provision for this, switched off by default.
- Source media is to stay on one department machine until the project ends, subject to Dr. Sarika’s approval.
- The number of face samples per person will be chosen from test data.

**Still to do:** run and measure on AXON, enrol consenting people, and set the match threshold using the hall camera. Two of the 22 were on leave when the media was collected, the Dean for Campus Affairs and the HoD of Civil Engineering, and are still to be photographed.

**Open from the laptop test (17 Sep):** match scores from a live webcam were much lower than those from photographs, so a threshold set from photographs does not carry over to a camera. Once the service answers "unknown" it keeps that answer for 30 seconds, so a visitor first seen across a room stays unrecognised while they walk up; checking an "unknown" again sooner than a recognised name is the suggested fix.

## Animated face

The face screen shows neon ring eyes that follow the visitor, blink, and a mouth that moves while Punch speaks.

**How it works:** the animation reads the face service’s gaze and identity signal directly. State and timing, layout geometry, and drawing are separate parts, so new artwork can replace the look without changing behaviour. New artwork goes in as ordinary flat drawings and is cut into its parts by a tool, which also checks that the parts still line up with each other. Blender is used only for design work, not on the robot.

| Iteration | What changed |
| --- | --- |
| 1 (3 Sep) | Pygame face with simple eyes and mouth, gaze following and blinking; idle “breathing” motion added; subscribes to the face service's signal directly rather than through the kiosk's bridge, so AXON does not need a second browser instance for it; a brief highlighted pulse marks a newly recognised visitor, never showing a name |
| 2 (17 Sep) | Preview tool to watch the face without the board |
| 3 (17 Sep) | Detail pass: eyebrows, rounded eyes, highlights, glow, smoother edges |
| 4 (17 Sep) | Team-designed face art cut into separate parts; real neutral, smile and closed-eye shapes; quick eye jumps like real eyes, with layered depth |
| 5 (24 Dec) | 1280 × 800 layout; drawn artwork made the default. The white dot rests upper left as drawn, moves to the centre when a face appears, then looks toward the visitor first and the whole eye follows. The mouth follows the context: small smile at rest, straight line while listening, big smile after a greeting or thanks, and one open shape while talking that follows the loudness of the voice and closes gradually. A laptop demo (`Emotion/tools/eye_demo.py`) runs eye tracking from a webcam |

**Design choice:** the art is layered as 2D parts, not run as live 3D or video, so the gaze stays live and light on the board. The brief was a natural gaze with the drawn colour and glow kept. The earlier simple face is kept alongside it as a lighter option that can be switched on if the board cannot keep up.

**Related design work:** A teammate made Blender expression files (idle, happy, angry, sad) during face design.

## Voice and chatbot

Spoken and typed questions go through the same chat path, and facts about the college come only from verified content.

### Order of answering

1. Emergency replies, which work offline.
2. Clock and simple sums.
3. Fixed rules on verified college data, including staff and department lookups.
4. The retrieval service (punch-ragd): college questions are answered from retrieved facts; general questions use a language model.

The model order is Gemini free tier, then Groq free tier, then an on-board model, so the college pays no subscription. Current work is on the on-board model; the cloud tiers will be tested later.

### Chatbot iterations

| Iteration | What changed |
| --- | --- |
| 1 (Jul) | Rule-based question answering, chosen so every answer traces to a verified fact |
| 2 (3 Sep) | Short follow-ups (“what about ECE?”), larger-text and read-aloud option |
| 3 (3 Sep) | Retrieval service behind the rules, with checks that numbers, emails and links appear in the source text |
| 4 (24 Dec) | Better answers for directions and common questions, “Show me the way” into the map; knowledge index grown from 111 to 274 entries |
| 5 (26 Dec) | General-question path and model fallback chain, streamed replies; facts from the college website added (1,100 pages and 196 PDFs collected, then reviewed); fee questions sent to the college office |
| 6 (28 Dec) | Speaks as “we / our”; local places, fest names and common mishearings; staff names matched by sound with “Did you mean?”; asks the visitor to repeat unclear speech |
| 7 (28 Dec) | A local test log of questions and answers, kept out of the repository, with no words saved for safety or emergency turns; questions about students’ results and pass figures sent to the college office; a general-model answer that speaks about the college is not shown, so college claims come from verified content; one double-click starts a voice test on a laptop |

### Voice iterations

| Iteration | Listening (speech to text) | Speaking (text to speech) |
| --- | --- | --- |
| 1 (8 Jul, design only) | Vosk, Indian English, offline. Push-to-talk rather than a wake word, for privacy in a public hall. Speech goes through the same rule-based chat as typing; if voice is unavailable, the mic button is hidden and typing still works | Piper, offline. Only spoken questions were to be answered aloud, with the microphone off while Punch talks; the reply also stays on screen |
| 2 (28 Aug) | Vosk service (`punch-speechd`) wired into the kiosk over a local WebSocket, confirmed by a hello handshake before use, with the browser's own recogniser as a fallback and backoff reconnect on a mid-session drop; a Vosk word-list bias was built (`tools/extract_grammar.py`) but shipped off by default, since Vosk's grammar mode would restrict recognition to only those words rather than just favour them, breaking free-form questions | Piper over the same link; only voice-initiated replies were spoken aloud, typed replies stayed silent, by design |
| 3 (3 Sep) | Per-language model-path config added (English, Hindi, Malayalam), one language per running service; no small Vosk Malayalam model exists, so that path stayed a placeholder | Piper has Hindi and Malayalam voices, so Malayalam replies were realistic even before Malayalam listening was. Superseded by iteration 5's move to Parakeet and Kokoro |
| 4 (24 Dec) | Letters heard one by one (“h o d”) are joined into one word | On-screen text is prepared for speaking (titles, department short forms, rupee amounts, phone numbers, emails); the Piper voice loads once instead of for every sentence; visitors are greeted aloud on the home screen; loudness and mood are sent to the face for the mouth. Covered by automated tests; not tried with a real microphone and speaker at this stage |
| 5 (25 Dec) | Parakeet TDT 0.6B v2 (int8) through sherpa-onnx, picked over Whisper small.en for speed; Vosk stays as the fallback | Kokoro-82M, British female voice, picked over Piper to sound more natural; speaks sentence by sentence and saves replies; “Adi Shankara” is respelled for the voice only; Piper stays as the fallback. Compared on a cloud PC, not AXON |
| 6 (28 Dec) | Tap to interrupt, one message per turn | Mute button, typed replies read aloud |
| 7 (29 Dec, in progress) |  | Compared AI4Bharat Indic-TTS and Kokoro voices; now tuning an Indian-English Kokoro variant with hand-set pronunciations for local names |

Replies are read aloud by default. The speaker button mutes them, even mid-sentence, and sound comes back on for the next visitor; accessibility guidance (WCAG 1.4.2) asks for such a control for sound longer than 3 seconds. A typed message of distress is answered on screen only. Names and places are being taught to a female voice from the team’s own recordings, pending their check.

## Touchscreen kiosk and campus map

The kiosk is a portrait React app that works offline, with quick-access pages, a chat screen, a grievance form and a 3D campus map.

**Contents:** About, Academics with HoD and faculty directory, Admissions, Placements, Events, Campus Life (IEEE, 23 clubs, 11 social-service groups, 8 student-support bodies) and Grievance.

### Interface iterations

| Iteration | What changed |
| --- | --- |
| 1 (7 Jul) | Readable contrast, 44 px touch targets, press feedback, 3-minute reset for the next visitor; smooth page and slide transitions, Ask Punch card highlighted, greeting and events that follow the clock and date, department pages that show whichever sections have content |
| 2 (8 Jul) | Low-power mode, designed to switch on automatically on slower hardware by timing its own frames (a still background replaces the animated one; it can also be set from the page address), with a frame-rate overlay and written steps for testing on a Raspberry Pi 5 |
| 3 (29 Aug) | Camera-active indicator and greeting by name for enrolled visitors |
| 4 (Dec) | Campus Life galleries, offline college photos, Placements page, grievances saved on the robot |
| 5 (24 to 26 Dec) | Punch mascot: drawn vector robot, then pictures from the animation video, peeking from the right edge with speech bubbles |
| 6 (26 to 27 Dec) | Icon styles tried: glassy 3D, previous set restored, clear glass, frosted teal, then a single light glass shape; header typeface and logo refined |
| 7 (28 Dec) | College and department photos in place of icons; swipes, scroll cues, larger targets, idle warning; speaker and text-size buttons |
| 8 (28 Dec) | Sharper photos from the college website: its banner images on most home cards and page headers and on the library card, and its department and lab photos on the programme cards, with the AI department’s Hinton Lab on the AI card. `punch_kiosk/get_college_photos.bat` downloads and crops them into the app, so they show offline. The image files are not stored in the repository, so a fresh copy needs one run of the script |

### Campus map iterations

| Iteration | What changed |
| --- | --- |
| 1 | Flat 2D map made by a friend of the team (kept in the repository, in the map's `legacy-2d/` folder since 10 Nov) |
| 2 (10 Nov) | 3D cut-away model in three.js, bundled so it works offline. The campus view, traced from the ASIET campus plan, shows every block, the walkways and the roundabout. The main block's ground, first and second floors and the Mech and AI block's ground and first floors, traced from the wall signboards, have walls with door gaps, stepped stairs and room names on the floor. Routes follow the corridors and campus walkways; directions start at Punch and show one part at a time: to the stairs or exit, the campus walk, then the other block's floors. Search, tap to select, rotate and a 2D top view. The main block ground floor had no plan, so its corridors, stairs and entrance lobby were drawn from the first floor; Punch's spot in that lobby and the Mech and AI block's entrance are assumptions, still to be confirmed on site |
| 3 (24 Dec) | Second floor of the Mech and AI block and the Civil block added; map opens inside the kiosk and from chat |
| 4 (26 Dec) | Map checked against the CAD drawings and floor-plan PDFs. MBA block added, ground to third floor, traced from the CAD drawing, and the chat can point to its rooms; Mech and AI floors corrected to match their plans; Civil ground, first and second floors matched their plans. New visual style: new colours, soft shadows, icons for toilets, stairs and water, a flatter 2D view, and trees, roofs and roads on the campus view. An automated route check found a route to every selectable room and block. Still to confirm on site: the MBA block entrance, the way into its ground-floor ladies’ common room and toilet, and that the Mech and AI second floor has no opening from the west corridor to the bridge. The Civil third floor is still to be checked against a plan |

**Requirements for the map:** a 3D model with correct edges and rooms, matching the reference pictures. Punch stands on the ground floor of Sri Bharati Tirtha (main) block. For a place in Sri Abhinava Vidyatirtha (Mech and AI) block, it shows the campus walk first, then that block’s floors.

## Navigation and mechanical hardware

Navigation now runs on ROS with LiDAR on a Raspberry Pi, while the 3D printing of the body is still in progress.

### Navigation iterations

| Iteration | What changed |
| --- | --- |
| 1 (design) | Fixed visual beacons (ArUco markers) instead of open mapping, since the robot stays in one hall |
| 2 (16 Aug) | Drive motors, BTS7960 motor drivers and ShrikeFi control board chosen and bought |
| 3 (3 Sep) | Beacon localisation and go-to-goal driving written: the robot turns on the spot first if it is facing far from the goal, then drives while correcting heading; a serial safety heartbeat stops the motors if commands stop, regardless of the last command sent. Drives toward a goal it is given; nothing yet decides when or why the robot should move on its own |
| 4 (5 Sep) | RPLiDAR C1 and caster wheels bought; LiDAR under evaluation |
| 5 (by 24 Dec) | ROS programming for navigation and LiDAR completed by the team (held outside this repository) |
| 6 (24 Dec) | Motors upgraded; goal can be changed while running and firmware input checks added to the beacon code |
| 7 (reported 27 Dec) | Navigation tried on both a Raspberry Pi 4B and a Pi 5: both ran it well, using about 4 GB of memory |

### Mechanical work

- **Base plate (measured 14 Sep):** 520 × 414 mm rounded deck, 4 mm thick, round with one side flattened. Two 74 × 150 mm wheel openings, their centres 364 mm apart, joined by a 290 × 75 mm channel. Eight 10 mm holes in two groups of four, spaced 27 × 44 mm, and nine 4.2 mm holes around the rim.
- **Motor bracket (measured 14 Sep):** 55 × 125 mm plate, 4 mm thick, with a 24 mm centre bore and four 4.2 mm holes on a 35 mm bolt circle for the motor face. Two 4 mm slots, open to the top and bottom edges, let it slide up to 25 mm before it is tightened.
- **Drawings (14 Sep):** DXF and STEP files from the team, read and checked against each other, with a 9-sheet explanatory PDF; cut-ready DXF files, one per part, prepared from them.
- **Fabrication:** CNC cutting, welding and painting of the chassis; steel pipe and L-bar frame; 3D printing (in progress); display cutting and welding.
- **Power:** 24 V 60 Ah LiFePO4 battery with charger, 12 V and 5 V converters, circuit breakers.

**3D printing status (29 Dec):** about a quarter of the height is printed. The rest of the height and the hands are pending and yet to be received. An advance of ₹15,000 was paid on 3 Nov.

## Budget and funding

The college has released ₹1,85,000 in two phases: ₹75,000 in Phase 1 and ₹1,10,000 in Phase 2.

| Category | Phase 1 (₹) | Phase 2 (₹) | Main items |
| --- | --- | --- | --- |
| Touch and face screens | 26,780.10 | 5,291.00 | 21.5 in touchscreen, 10.1 in LCD |
| Frame, fabrication, 3D printing | 8,292.85 | 22,816.00 | Chassis, printing advance, filament |
| Power | 0.00 | 28,242.89 | Battery, converters, breakers |
| Drive and navigation | 15,869.06 | 6,000.00 | Motors, drivers, ShrikeFi, LiDAR, casters |
| Compute | 20,060.00 | 1,176.00 | AXON, SD card, hub, fan |
| Software subscriptions | 3,998.00 | 1,999.00 | Claude Pro |
| Camera and microphone | 0.00 | 2,658.99 | Lenovo 300 webcam, lavalier microphone |
| Travel, tools, consumables | 0.00 | 1,706.00 | Travel, spanner, finishing supplies |
| **Recorded total** | **75,000.00** | **69,889.88** |  |

The 40 W speaker has been bought and its price is still to be added. Category figures include tax and may differ from the total by one paisa through rounding. The Phase 1 column was reconciled against the official Phase 1 accounts statement on 17 Sep; `Budget/ledger.md` holds the itemised record.

### Phase 2 request (22 Sep)

All three team members signed a request to Dr. Sarika for ₹1,10,200 across 13 items; ₹1,10,000 was released. The request was costed once before that letter.

| Iteration | What changed |
| --- | --- |
| 1 (17 Sep) | First costing: ₹93,100 across six groups, written up as `Budget/Phase2_Funding_Proposal.docx`. Camera, face screen and spare compute board were priced from current retailer listings; battery, charger, acrylic shell and vertical column were marked as estimates awaiting quotations. The spare compute board was costed as a Raspberry Pi 5 |
| 2 (22 Sep) | Rewritten as the 13-item letter below; the spare compute board became a second AXON board |
| 3 (after 22 Sep) | The same 13 items and ₹1,10,200 written up for the college management in the 13-point Lab Request Proposal format (new capital need), addressed to the Principal and routed through the HoD, as a black-and-white Word document with the three team members' signature blocks. Supplier basis recorded in it: 3D printing continues with Humynex Robotics Private Limited, the vendor chosen in Phase 1 (Blue Bott 3D Printing Works and SculpteX were the alternatives the team named); the second compute board is sourced from Vicharak, maker of the AXON already in use, with the earlier dual Raspberry Pi 5 plus Hailo-8L layout and the NVIDIA Jetson Orin Nano named as alternatives not pursued; the other electronics were to go to a minimum of three quotes, with Robu.in, Robocraze and Hubtronics as prospective suppliers. As drafted, those quotes had not yet been collected |

Grouped by what it was requested for:

| Requested for | Estimate (₹) |
| --- | --- |
| 3D printing | 35,000 |
| Battery, battery management, converters | 26,700 |
| Second AXON board (compute fallback) | 20,000 |
| Head display and camera | 12,000 |
| Speakers, amplifier, microphone | 4,500 |
| Tyres | 3,000 |
| Cooler, power supply, memory card | 3,000 |
| Claude and Colab Pro subscriptions | 2,000 |
| Miscellaneous | 4,000 |
| **Total** | **1,10,200** |

The 22 Sep letter also states that the project was approved with an estimated cost range of ₹1,35,000 to ₹1,93,000, and that Phase 1 (₹75,000 released) plus this request (₹1,10,200) comes to ₹1,85,200, inside that range.

## Testing, current status and next steps

The software passes its automated tests on a PC or laptop; running and measuring it on the AXON board is the next stage.

| Module | Latest recorded automated tests passed | Tried so far |
| --- | --- | --- |
| Face service | 105 (29 Dec) | Mock camera; real models on the collected photos and video; one live run on a laptop webcam |
| Face animation | 42 (29 Dec) | Preview renders on a PC; live run on a laptop webcam (24 Dec) |
| Kiosk and chat rules | 47 (28 Dec) | Laptop and headless browser |
| Chatbot service | 105 (28 Dec) | Local model on a laptop |
| Speech service | 46 (28 Dec) | First voice tests on a laptop |
| Greeting link | 24 (26 Dec) | Mock signals |
| Navigation (beacon code) | 58 (24 Dec) | Mock sensors |

### Measurements so far (laptop, not AXON)

- **Local model:** qwen3.5:2b starts answering in a median 304 ms. An old and a new prompt, and the 4B size, were compared on 26 Dec; the new prompt was adopted.
- **College search:** the right fact was returned for 24 of 25 tuning questions and 18 of 25 held-back ones. These test questions were written with AI help, not collected from visitors.
- **Speech recognition:** first check on 5 clips from 2 speakers gave 14.4% word error.
- **Face recognition:** the 20 collected people were enrolled on a PC and checked against their official college photographs. The right person came top for all 19 test photographs, and their scores stayed clear of those of 139 other staff who are not enrolled. Not yet repeated with the robot's own camera.

### Kiosk check (26 Dec)

In a headless browser with mock services, these worked: the six quick-access pages, map search and directions, “Show me the way” from chat, the grievance form, the on-screen keyboard and the idle reset.

### Voice quality targets (proposed, to be measured on AXON)

| Measure | Target |
| --- | --- |
| Right intent, speakers not used for tuning | 90% or more |
| Confident wrong answers | 3% or less |
| Campus and staff names spoken correctly | 95% or more |
| End of speech to first sound | 1.5 s median |
| Continuous running without a crash | 8 hours |
| Free memory with everything running | 2 GB or more |

A change is kept only if it scores better than what it replaces.

**How they will be measured (tool built 25 Dec):** a local page records consenting speakers asking in their own words, and a script scores word error and intent. Every fourth speaker is held back from tuning.

### Next steps

1. Run everything together on AXON and measure speed, memory and 8-hour stability.
2. Record about 10 volunteers, with consent, and keep some voices for testing only.
3. Finish the voice and name pronunciations.
4. Confirm the fest names and the current list of principal, management and HoDs.
5. Enrol consenting people and set the face-match threshold in the hall.
6. Connect navigation with the visitor-facing software, so the robot holds still while someone is talking.
7. Complete the Main Block ground-floor map and receive and assemble the remaining 3D-printed body and hands.

*Compiled from the repository history (7 Jul to 28 Dec 2026), the architecture and subsystem notes, the budget ledger and project notes.*

## How to update this file

This is the team's working copy of the documentation. Each chat or team member updates the part it worked on.

| Work area | Sections to update | Where to check facts |
| --- | --- | --- |
| Face detection and recognition | Face detection and recognition | `Emotion/` |
| Face animation | Animated face | `Animation/` |
| Voice | Voice iterations, voice quality targets | `Speech/` |
| Chatbot | Order of answering, chatbot iterations | `Kiosk/ragd/`, `punch_kiosk/` |
| Kiosk and campus map | Touchscreen kiosk and campus map, kiosk check | `punch_kiosk/`, `Kiosk/` |
| Navigation and hardware | Navigation and mechanical hardware, physical design | `Navigation/`, `Hardware/` |
| Budget | Budget and funding | `Budget/ledger.md` |
| Compute and design decisions | System architecture and compute, goals | `Architecture/` |

Rules:

1. Edit only the sections for your work area. In the timeline, testing and next steps, change only your own rows and items.
2. Add a new iteration as a new row with its date. Correct an earlier row only if it is wrong.
3. Write only what the repository, the work itself or a team member shows. Mark planned or untested things as such.
4. Check with the team before adding problems, failures or delays.
5. This repository is public: no keys, personal contact details, face images or voice recordings.
6. Change the "Last updated" date, then commit only this file and the files you changed.
