# Software finishing plan (written 2026-12-24)

Assumes about five working days. Each day ends with something demonstrable.

## State found on 2026-12-24
- Tests: Emotion 104/104, Animation 36/36, Navigation 58/58, ragd 83/83,
  greetingd 24/24. Speech stopped at `test_ws_server.py` (no `websockets` in
  the test environment), so it is not fully verified.
- Kiosk changes and subsystem fixes described in
  `CHANGES_AND_IMPROVEMENTS.md` are not committed.
- No ROS package is in this repo. `Navigation/` is the earlier Python + ZMQ,
  ArUco implementation.
- Speech, face display and face recognition have no recorded run on the AXON.
- Chat engine, tried with real questions:

| Question | Answers with |
|---|---|
| how do I get to the AI department | the college's postal address |
| where is the principal office | names of the leadership |
| where is the library / canteen | a description or facility list, no directions |
| what are the library hours | no hours |
| what is the fee for btech cse | list of programmes |
| where is the washroom, what can you do, how are you, who made you, i want to complain | fallback |

## Progress, 2026-12-24 (tested on a PC, not on the AXON)
- Done: the chat answers in the table above (washroom, library, who made you
  and the rest), "Show me the way" from chat to the 3D map, the mouth moving
  while Punch speaks, face LCD default 1280×800, boot scripts in `Kiosk/deploy/`.
- Still open: everything needing the board, microphone, speaker or enrolled
  faces; the ROS package; mapping the Main Block ground floor and the Central
  Library.

## Day 1 — protect the work, bring up the AXON
1. Commit and push the kiosk work. Add the ROS workspace.
2. On the AXON: serve the built kiosk full screen on the 21.5" touchscreen.
3. Plug in mic, speaker, webcam; record and play back a test (`Speech/tools/mic_check.py`).

## Day 2 — chat and map
1. Fix the answers in the table above; put specific rules before general ones.
2. Add a `campus-map:go-to` message so "where is X" opens the map with the
   route drawn (today the map only accepts search text).
3. Add a test file of visitor questions and expected answers.

## Day 3 — voice
1. Install Vosk (Indian English) and a Piper voice; run `speechd.py` for real.
2. Test the lavalier mic at visitor distance in a noisy hall. It is made to be
   clipped on; compare with the webcam's built-in mics.
3. Keep the mic closed while Punch speaks.

## Day 4 — face
1. Run the face LCD at 1280×800 (`ANIM_SCREEN_WIDTH`, `ANIM_SCREEN_HEIGHT`)
   and check the layout by eye; the code default is 800×480.
2. Have the mouth move while Punch speaks (speechd does not tell the animation yet).
3. Convert the face models to RKNN, enrol consenting people, calibrate.

## Day 5 — integration
1. Start everything on boot (systemd units + kiosk browser).
2. Check load with face detection, speech and kiosk running together.
3. Decide the one link to ROS needed for the demo, e.g. hold still while a
   visitor is talking.
4. Full rehearsal; record a backup video.

## Leave out unless time remains
- The local LLM (`Kiosk/ragd/`): not yet run with any model. Rules cover the demo.
- Hindi / Malayalam speech.
- "Walk me there" guiding.

## 2026-12-24: eye tracking, voice, remaining gaps

- Eyes: the screen gaze is now mirrored (they turned away from the visitor).
  CPU detection is wired into the installer; no `.rknn` needed for tracking.
  Laptop trial: `python Emotion/tools/eye_demo.py`.
- Voice: text clean-up before speaking, spelled-letter fix on transcripts,
  Piper loaded once, spoken greeting on the home screen.
- Grievances are saved on the robot by `Kiosk/deploy/serve.py`.
- Not yet run on the AXON or with a real microphone and voice model.
