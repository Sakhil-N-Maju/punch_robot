# Enrolment plan — who the robot knows, and how it learns them

Status: **architecture locked 2026-09-11** (decisions confirmed by Emo).
Nothing in here is built yet. This file is the specification the
implementation tasks work from; `README.md` stays the description of what
the module *currently does*.

Two populations, two paths, one policy engine:

| | Who | When | Path |
|---|---|---|---|
| **A. Founding gallery** | HODs, deans, leadership | before commissioning | posed stills + a short side-to-side video per person, enrolled offline on the admin laptop |
| **B. Additions** | faculty | after commissioning | captured at the robot, **queued**, activated only after an admin approves it on the laptop |

Both paths end in the same `enrol_person()` call that `enroll.py` and
`tools/bulk_enroll.py` already share. There is deliberately no second
enrolment implementation to drift out of sync.

---

## 0. The thing to be honest about first

The expectation attached to this work is "after the data collection each of
them expects to identify them correctly." That expectation cannot be met as
stated, and the gap should be explained to Dr. Sarika *before* the demo, not
after it.

A 1:N face identifier has two error types and they trade against each other:

- **Miss** — a dean walks up, the robot greets them warmly but anonymously.
- **False accept** — the robot greets someone by a dean's name. In public.
  Out loud. To the wrong person.

There is no threshold that drives both to zero. This module is already
built to buy safety with recognition rate (`calibrate_threshold.py` fixes
the false-accept rate and accepts whatever recognition rate that buys), and
that is the correct direction for a robot in a lobby. So the honest promise
is: *most approaches by an enrolled person, where they actually stop and
look at the robot, produce their name; a minority produce a warm anonymous
greeting; a stranger essentially never gets someone else's name.*

Two consequences for the build:

1. **The anonymous greeting must not read as a failure.** If the fallback
   is "Hello there! How can I help?", a miss is invisible. If it is
   anything like "I don't recognise you", every miss becomes a visible
   defect in front of the person it matters most with. This is a
   `Kiosk/greetingd` concern, flagged here because it is the difference
   between a 92% system that feels perfect and a 92% system that feels
   broken.
2. **Recognition needs look-time.** A name latches after k-of-n agreeing
   embeddings (default 3 of 5). Someone walking past at an angle will not
   be named; someone who stops at the kiosk will. That is the right
   allocation — the name matters most exactly when they stop.

---

## 1. What blocks what

The camera has still not been purchased (`ARCHITECTURE.md` §8 item 5), and
that splits this work cleanly in two.

**Safe to do now, without the camera:**

- write the consent form,
- shoot the HOD/dean/leadership media,
- build every code change in §3–§6 (all of it runs on a laptop with
  `EMOTION_BACKEND=onnx`),
- build the gallery and compare template layouts (§5).

**Blocked on the camera, and must not be faked:**

- **the threshold.** The threshold is the single number standing between a
  visitor and a dean's name being said out loud to them. It is sensitive to
  sensor, lens, mounting height, distance and the hall's lighting. A
  threshold calibrated from phone footage is a threshold for a phone.
  Calibration happens once, with the robot's own camera, mounted at final
  height, in the hall it will stand in.
- the re-check of the template layout chosen in §5 — the answer can move
  once the probe imagery comes from the real camera.

Enrolling *from* phone media is fine and normal — ArcFace generalises
across sensors, that is the whole point of a fixed embedding function.
Calibrating *from* phone media is not. Those two are easy to conflate and
expensive to conflate.

Mitigation that costs nothing: shoot the media with the phone held at
roughly the robot's camera height and in the hall itself (§2). It will not
remove the need to recalibrate, but it stops the founding gallery from
being enrolled at a pitch angle the robot will never see.

---

## 2. Media capture protocol (Path A)

Budget **90 seconds per person**. These are busy people; a protocol that
takes five minutes will get abandoned halfway through and the last few
names will be enrolled from whatever photo someone had.

Per person:

1. **One still**, frontal, neutral expression, eyes open, looking at the
   lens. This is the anchor and must clear every gate in
   `enroll.py --check` on its own.
2. **One video, ~12 seconds.** Start looking at the lens. Turn slowly to
   one side to roughly 30°, back through centre, to the other side, back to
   centre. **Slower than feels natural** — motion blur is the enemy and a
   video frame is already softer than a still (rolling shutter, compression).
3. **If they wear glasses**, a second ~6 s video without them (or with, if
   the first was without). Glasses are the largest within-person variation
   after pose, and a dean who takes them off for the camera and wears them
   in the corridor is a miss waiting to happen.
4. **A second short recording a few minutes later**, if they will sit for
   it. This is the only way to get held-out validation frames that are not
   near-duplicates of the enrolment frames (§5). If it is one session only,
   say so — the numbers in §5 then read as optimistic and are useful for
   *comparing* layouts, not for predicting field accuracy.

Conditions:

- Phone at **≈145–150 cm**, subject **1.0–1.5 m** away. (The robot is 5 ft;
  exact camera height is not fixed yet — §8. If it lands somewhere else,
  this number moves, but anything near head height beats a desk-level snap.)
- **In the hall**, under the hall's own lighting, if at all possible.
- Front light. Never a window or a bright doorway behind them. No direct
  flash.
- 1080p, highest quality the phone offers. Do not send it through WhatsApp —
  recompression eats exactly the fine texture ArcFace keys on. AirDrop, a
  cable, or a shared drive.

Also collect, in writing, per person:

- the **name the robot should say** (not necessarily the name on the
  nameplate — "Dr. Sarika" not "Dr. Sarika S, HOD, AI&DS"),
- a **pronunciation hint** if Piper is likely to mangle it. Malayalam names
  through an English TTS voice are a real problem and the fix belongs in
  `Speech/`, not here — but the data has to be collected while the person
  is standing in front of you.

Folder layout, one folder per person, matching what `bulk_enroll.py` and
`calibrate_threshold.py` already expect:

```
media/
  Dr Sarika S/
    still_front.jpg
    sweep_1.mp4
    sweep_2_noglasses.mp4
  Dr <Dean>/
    ...
```

---

## 3. Video → embeddings

New module: `Emotion/video_frames.py`, plus
`Emotion/tools/enrol_from_media.py` as the CLI. Deliberately **not** new
quality logic — it reuses `enroll.py`'s `assess()` gates unchanged.

Per video:

1. **Decode at a stride**, not every frame. 30 fps → every 3rd frame is
   plenty; a 12 s sweep gives ~120 candidates.
2. **Exactly one face per frame**, same rule as `enroll.py`. A colleague
   wandering through the background is a real failure mode and it must drop
   the frame, not pick the bigger box.
3. **Every existing gate applies, unrelaxed** — ≥112 px, sharpness ≥60,
   exposure, pose ≤1.8×. Video frames are softer than stills, so the
   temptation will be to loosen `MIN_BLUR_VAR` for video. Don't. Shoot a
   slower sweep instead. A blurred template is the failure that shows up
   weeks later as "the robot never knows me" with nothing in the logs.
4. **Bucket by signed yaw** (§4).
5. **Temporal spread**: selected frames must be ≥0.4 s apart, so a bucket
   does not fill up with six copies of the same instant.
6. **Embed** with `embed_with_flip`, exactly as the photo path does.

Everything above happens on the admin laptop. No video is ever copied to
the robot.

---

## 4. Signed yaw — a small addition to `align.py`

`pose_asymmetry_ratio()` returns `hi/lo` and is therefore **unsigned**: it
knows how far off-axis a face is, not which way. Bucketing needs the sign.

```python
def signed_yaw(kps):
    """Signed horizontal pose, -1..+1. 0 is frontal; the sign says which
    way the head is turned. Same three landmarks and the same geometry as
    pose_asymmetry_ratio, which stays the gate -- this is only the bucket
    key, so the two can never disagree about how off-axis a face is."""
    left_eye, right_eye, nose = kps[0], kps[1], kps[2]
    dl = abs(nose[0] - left_eye[0])
    dr = abs(right_eye[0] - nose[0])
    return float((dr - dl) / max(dr + dl, 1e-6))
```

The two measures are the same quantity in different clothes:

```
ratio = (1 + |y|) / (1 - |y|)
```

which makes the bucket edges fall out of the gate they already have rather
than being invented:

| bucket | \|y\| | equivalent `pose_asymmetry_ratio` |
|---|---|---|
| centre | ≤ 0.10 | ≤ 1.22 |
| side | 0.12 – 0.286 | 1.27 – **1.80** (`enroll.py`'s `MAX_POSE_RATIO`) |
| rejected | > 0.286 | > 1.80 |

Note the sweep deliberately does not enrol anything past 1.8×, even though
the video contains it. Two reasons: the live pipeline already declines to
spend an embedding past 2.2× (`Config.max_pose_ratio`), so near-profile
templates would rarely be matched against; and a near-profile template is
disproportionately likely to match a *stranger's* near-profile, because
profiles carry less identity information. Wider coverage would buy misses
back at the cost of the error that must not happen.

**Confirm the sign against a known image before trusting the labels.**
Image-coordinate left/right, the subject's own left/right, and whether the
phone mirrored the preview are three different things, and getting it wrong
silently swaps the two side buckets. It costs one test image and it is the
kind of mistake that survives review.

---

## 5. Gallery layout: templates per person, and how K gets chosen

This is the decision Emo asked to settle from data rather than up front,
which is the right call. So the architecture supports both and ships a tool
that measures them.

### Schema v2

```json
{
  "schema": 2,
  "model": { "...": "unchanged fingerprint" },
  "threshold": 0.42,
  "threshold_meta": { "n_people_at_calibration": 12, "...": "..." },
  "people": [
    {
      "name": "Dr Sarika S",
      "display_name": "Dr. Sarika",
      "role": "HOD, AI & Data Science",
      "consent": { "granted_by": "...", "recorded_at": "...", "note": "..." },
      "templates": [
        { "embedding": [512 floats], "pose": "centre", "n_frames": 6 },
        { "embedding": [512 floats], "pose": "side_a", "n_frames": 5 },
        { "embedding": [512 floats], "pose": "side_b", "n_frames": 4 }
      ],
      "enrolled_at": "...",
      "source": { "stills": 1, "videos": 2, "quality": [ "..." ] }
    }
  ]
}
```

- **Backward compatible.** A v1 entry carries `embedding` instead of
  `templates`; the loader reads it as a single unnamed template. No flag
  day, no re-enrolment to upgrade.
- **A template is a bucket centroid**, not a single frame: the selected
  frames in a bucket are embedded, averaged, re-normalised. Averaging
  *within* a pose cancels per-frame noise; averaging *across* poses is the
  thing being tested, not assumed.
- **Variable K per person.** A bucket with fewer than 2 usable frames is
  dropped rather than padded. Someone who barely turned their head gets one
  template, and that is a correct outcome, not an error.
- **Merge near-identical templates**: if two centroids sit above 0.95
  cosine of each other they are not adding information — merge them.
- `display_name` and `role` are optional and exist so a rename never
  orphans an entry: `name` is the stable key, `display_name` is what gets
  spoken.

Size: 40 people × 3 templates × 512 floats ≈ 1.2 MB of JSON. Irrelevant.
Matching cost: one (T × 512) mat-vec where T ≈ 120. Also irrelevant.

### The change that MUST ship with multi-template

`gallery.match()` currently takes the best and second-best **rows** and
requires `best - second ≥ margin`. With several templates per person, the
two best rows are usually two templates *of the same person*, sitting a few
hundredths apart — so the margin check fails and **everyone resolves to
`unknown`, always**. Multi-template without this fix is not a degraded
system, it is a dead one.

So matching becomes:

1. `sims = matrix @ e` — unchanged, one mat-vec over all templates.
2. Collapse to a **per-person score** = `max` over that person's own
   templates.
3. Threshold and margin are then applied **between people**, exactly as
   today.

Keep a parallel `owner` array (template index → person index) built at
load time. The public behaviour of `Match` does not change.

### Choosing K — `tools/eval_gallery.py`

Input: the media set, split into enrolment frames, held-out genuine frames,
and impostor frames. For each candidate layout — **K=1** (today's
behaviour: one centroid over all selected frames), **K=3** (centre +
two sides), and optionally K=5 — build a gallery and report, on the
held-out probes:

- **rank-1 identification rate** (was the top-scoring person the right one),
- **TAR at a fixed per-probe FAR** (§6),
- the **confusion pairs** — who is mistaken for whom, and at what score.
  With a gallery of colleagues this is the number that matters most; two
  people the recogniser cannot separate is a specific, fixable problem
  (better media for one of them), not a global accuracy figure.

The tool **prints the table and no verdict**, same as
`Kiosk/ragd/tools/benchmark.py`. A human picks K from the numbers and
records the choice here.

**The split has to be honest.** Held-out frames taken from adjacent moments
in the same video are near-duplicates of the enrolment frames and will
report a number that has nothing to do with the hall. Preference order:

1. a second recording from a different session (§2 step 4) — best,
2. failing that, the last ~35% of the sweep timeline, contiguous, never
   interleaved,
3. and either way the result is a **comparison between layouts**, not a
   prediction of field accuracy, until §6 runs on real camera frames.

---

## 6. Threshold: fix the identification FAR, not the pairwise one

`calibrate_threshold.py` currently appends one score per *(probe,
enrolled-name)* pair to the impostor pool and picks a threshold at a target
FAR over that pool. That is a **verification** FAR — the error rate of one
1:1 comparison.

The robot does **identification**: every visitor is compared against the
whole gallery and the best match wins. The probability that *some* enrolled
person is falsely accepted for a given stranger is

```
P(false name) ≈ 1 - (1 - FAR_pair)^N
```

| enrolled (N) | FAR_pair = 0.001 | per-visitor risk |
|---|---|---|
| 6 | 0.001 | 0.6 % |
| 20 | 0.001 | 2.0 % |
| 40 | 0.001 | 3.9 % |

At 40 enrolled and a few hundred encounters a day, "1 in 1000" quietly
becomes several wrong-name greetings a day. Changes:

1. **Score per probe, not per pair.** Add `--metric identification`
   (and make it the default) which takes, for each impostor probe, the
   **max** over the gallery, and picks the threshold from *that*
   distribution. Keep the pairwise mode available for comparison — the gap
   between the two numbers is itself worth seeing once.
2. **Record the gallery size at calibration** in `threshold_meta`
   (`n_people_at_calibration`).
3. **Warn when it goes stale.** `Gallery.load()` already warns when there
   is no threshold; add a warning when `len(self) > n_people_at_calibration`
   — "calibrated with 12 enrolled, now 19; identification FAR has grown,
   recalibrate." Cheap, self-policing, and it catches the exact drift that
   Path B introduces one faculty member at a time.

### Where the impostor set comes from

≥20 non-enrolled people, photographed **by the robot's camera, in the
hall**, is the requirement `README.md` already states. Practically: a
volunteer session with students, on a one-line consent sheet whose text is
genuinely different from the enrolment consent —

> "Photographed to check that the robot does **not** recognise you. No name
> is stored. Images stay on the department machine until \<date\> and never
> go on the robot."

`calibrate_threshold.py` already reads, embeds and drops these images —
nothing about a volunteer ends up in the gallery.

One caveat worth designing around: an impostor set of 20-year-old students
measured against a gallery of 50-something faculty will report an
optimistic FAR, because the hardest impostors are the ones who resemble the
enrolled population. Include some **age-matched impostors** — other faculty
who consent to calibration but are not enrolled. A dozen of those is worth
more than fifty students.

---

## 7. Path B: the provision for on-robot enrolment

Per Emo's decision: **build the provision, not the flow.** Enrolment at the
robot is worth having available if faculty want it; it is not worth
building the full kiosk journey before anyone has asked for it. What
follows is a real seam with a defined interface, not a `TODO`.

Also per Emo's decision: captures at the robot are **queued, not live**. The
robot can only ever propose a person; nothing enters the gallery until an
admin approves it on the laptop. This is what makes the provision safe to
leave in place — even if the screen gate is bypassed, a student cannot
enrol themselves as the Principal, they can only create a pending file that
an admin will look at and reject.

### Interface (reserve now, implement if wanted)

- **Pending directory**: `/opt/punch/identities/pending/`, mode **0700**,
  alongside the gallery and covered by the same `identities/` gitignore
  rule. One JSON per proposed person: name, display name, role, the
  computed templates, the quality report per frame, `captured_at`,
  `captured_by` (the operator), the subject's `consent` record, and
  `status: "pending"`.
- **Embeddings only.** No frame, no crop, no preview image is written to
  the pending file or anywhere else on the robot. The pending file is the
  same kind of data the gallery holds, under the same permissions.
- **Expiry**: a pending entry older than 14 days is deleted unreviewed.
  An unapproved capture must not sit on the robot indefinitely.
- **Admin CLI**, on the laptop: `enroll.py --list-pending`,
  `--approve <file>`, `--reject <file>`. Approval runs the identical
  `enrol_person()` write path, so the gallery cannot contain an entry that
  bypassed the normal gates.
- **Near-duplicate becomes a hard block on this path.** `enroll.py` warns
  at cosine > 0.75 against a different enrolled person and continues,
  which is right when a human is reading the console. On an approval flow
  it must refuse, and say which existing person it collides with.
- **Kiosk side**: the entry point ships **disabled by default** behind a
  build flag (e.g. `VITE_ENROL_PROVISION=0`), so nothing changes in the
  public UI today. When enabled, it posts to a localhost endpoint on a
  separate privileged `enrold` process. `emotion_service.py` gains
  nothing and still never writes anything.

### The camera question this provision defers

Only one process can hold the camera device, and `emotion_service.py` holds
it. Whoever implements Path B picks one of these; neither is being built
now:

- **(a) An enrolment channel in the service** — a localhost-only socket
  (`ipc://`, 0600) that returns *embeddings plus quality metrics*, never
  imagery. `enrold` applies policy and writes the pending file. More code,
  but the robot keeps greeting people throughout, and a failed enrolment
  cannot take the face service down. **Recommended when this gets built.**
- **(b) Stop the service, enrol, restart** — far less code; the robot goes
  blind and silent for 30–60 s (model reload included), and a crash
  mid-flow leaves `emotion.service` stopped until someone SSHes in.

Related unknown, and a reason not to decide today: `ARCHITECTURE.md` §8
item 8 may yet put a second camera on the robot for `Navigation/`. If that
happens, this problem partly dissolves.

### UX note for whoever builds it

The body touchscreen is mounted **28–47 inches from the floor, tilted ~12°**
— roughly waist-to-chest height — while the camera is up in the head.
A live video preview on that screen is close to useless during enrolment:
the person cannot look at the lens and at their own preview at the same
time. Guidance should be **spoken** (`Speech/`'s Piper is already there)
and rendered as large text plus an abstract position/quality indicator —
"turn slightly left… hold still… got it" — driven by the same metrics the
gates already compute. That keeps imagery off every wire as a side effect,
which is the right posture anyway.

---

## 8. Media retention, and what the consent form must say

Decided: **source media is kept off-robot until the end of the project.**

Where: one department machine, one folder, not the repo, not the robot, not
a personal phone's camera roll after transfer. Add to `.gitignore`
alongside the existing biometric rules:

```
# Enrolment source media -- photographs and video of identifiable people,
# kept on the department machine only (see Emotion/ENROLMENT_PLAN.md §8).
media/
enrol_media/
pending/
*.mp4
*.mov
```

Why keep it at all, when the gallery deliberately stores no photographs:
the gallery is only valid for the recogniser that produced it —
`Gallery._check_model_fingerprint` exists precisely because embeddings from
two models are not comparable. If FP16 ever becomes INT8, or the model file
changes, **every entry is invalid and everyone must be re-enrolled**. With
the media kept, that is a script. Without it, it is chasing deans around
the campus a second time.

That trade has to be visible in the consent form. The form should state,
in plain language:

- what is captured (photos and a short video),
- that the robot stores **a mathematical signature, not a photograph**,
- that the **source media is kept on a department machine until \<explicit
  date\>** so the robot can be re-enrolled if the software changes, and is
  deleted then,
- that the robot uses it **only to greet them by name**, and that nothing
  leaves the robot — no cloud, no network,
- how to be **removed at any time**, and that removal is one command
  (`enroll.py --forget`),
- who to ask (Dr. Sarika, and the team).

Two things that are not code changes and should not be quietly skipped:

- **The sign near the robot.** Already flagged in `README.md`'s consent
  policy and still outstanding. A visible sign saying what the camera does
  costs nothing and is the whole difference between a demo people enjoy and
  one they feel surveilled by.
- **Dr. Sarika sees this plan.** She has already approved detection and
  recognition (`ARCHITECTURE.md` §8 item 6). Retaining source media of
  senior staff on a department machine is a new specific, and is worth her
  explicit yes rather than an assumption that the earlier sign-off covers
  it.

---

## 9. Sequencing

**Phase 0 — code, no hardware needed** (all runs with `EMOTION_BACKEND=onnx`
on a laptop):

1. `align.signed_yaw()` + tests, sign confirmed against a known image.
2. `video_frames.py` + `tools/enrol_from_media.py`, reusing `assess()`.
3. Gallery schema v2: `templates`, v1 read-compatible, `owner` array.
4. **`gallery.match()` per-person aggregation** — ships with 3, never after.
5. `tools/eval_gallery.py`.
6. `calibrate_threshold.py --metric identification`, `n_people_at_calibration`,
   stale-threshold warning.

**Phase 1 — data, no hardware needed:**

7. Consent form written and agreed with Dr. Sarika.
8. Media collected per §2. Start with 3–4 willing people and run them all
   the way through Phase 0's tooling *before* booking the deans — the first
   run always finds something, and it should find it on a colleague.

**Phase 2 — blocked on the camera (§1):**

9. Camera mounted at final height, in the hall.
10. Genuine + impostor probes captured with it.
11. `eval_gallery.py` → pick K, record it here.
12. `calibrate_threshold.py --write` → the first threshold anyone is
    allowed to ship.

**Phase 3 — after commissioning, only if wanted:**

13. Pending queue + admin approve/reject CLI.
14. Kiosk provision enabled, capture path (a) or (b) chosen.

---

## 10. What this plan does not change

- `emotion_service.py` never writes the gallery, on any path.
- No photographs in the gallery — templates are embeddings, same as today.
- Every ambiguity still resolves to `unknown`.
- Consent is still mandatory and still recorded per person.
- No enrolment from a passer-by, ever. Path B proposes; a human approves.
