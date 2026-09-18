#!/usr/bin/env python3
"""Survey collected enrolment media and say, per person, whether it is
usable -- BEFORE anyone is enrolled and before the people who need
re-shooting have gone back to their offices.

    # on a laptop, no board needed
    export EMOTION_BACKEND=onnx
    python3 tools/survey_media.py --folder "/path/to/assets" --out ~/enrol_survey

    python3 tools/survey_media.py --folder ... --out ... --stride 2   # denser
    python3 tools/survey_media.py --folder ... --out ... --no-crops   # text only

What it does NOT do: enrol anybody, write a gallery, or pick an anchor for
you. It ranks candidate frames and writes the top few out as images so a
human can look at them. That last part is not laziness -- see "Why a human
still picks" below.

WHY THIS EXISTS
---------------
`enroll.py --check` answers "would this one photo enrol cleanly?". That is
the wrong question for a folder of 4K sweep videos of twenty-odd senior
staff, where the real questions are "which frame of this video is the
anchor", "is anyone's footage unusable", and "who do we need to book
again". Those have to be answered while a second session is still
schedulable.

THREE THINGS IT HANDLES THAT `enroll.py` DELIBERATELY DOES NOT
--------------------------------------------------------------
1. **More than one face in frame.** `enroll.py` rejects outright, which is
   correct for a reference photo: a group shot would enrol whoever the
   detector liked most. But real footage shot in a real office has framed
   group photographs on the wall behind the subject and a portrait on the
   subject's own ID badge. Rejecting those frames throws out usable
   footage for a reason that has nothing to do with the subject. Here the
   LARGEST face is taken as the subject and every other face is *reported*
   with its size, so a human can see whether anything in the background is
   big enough to be a genuine risk.

2. **Rotation metadata.** Phone video is shot portrait and stored
   landscape with a display-matrix flag. Modern OpenCV honours it, but the
   behaviour is version- and build-dependent, and a silently un-rotated
   frame hands the recogniser a sideways face -- which still produces an
   embedding, just a meaningless one. This checks and says so.

3. **Inter-frame motion.** Variance-of-Laplacian catches a soft frame. It
   does not catch rolling-shutter shear, where a CMOS sensor reads the top
   of the face a few milliseconds before the bottom while the head is
   turning. The result is affine shear, and `align.py`'s similarity
   transform is 4-DOF -- it structurally cannot correct shear, so it fits
   the landmarks anyway and warps the geometry the recogniser measures.
   Landmark velocity between consecutive frames is the cheap proxy, and it
   is reported per candidate.

WHY A HUMAN STILL PICKS
-----------------------
The detector gives 5 landmarks: two eyes, nose tip, two mouth corners.
Five points cannot tell you whether the eyes are OPEN. There is no eye
aspect ratio to compute, and a frame with downcast eyes or a half-blink
passes sharpness, exposure and pose while making a poor anchor. So this
tool writes the top candidates out as images and a person spends ten
seconds per face choosing. That is cheaper and more reliable than any
heuristic available from five points.

THRESHOLDS ARE IMPORTED, NOT COPIED
-----------------------------------
Every gate limit comes from `enroll.py` by import, so this tool can never
drift from the gates that actually run at enrolment. The metric
computations are repeated here (six lines) only because `enroll.py`'s
versions raise on failure, and a survey needs the number even when it
fails.
"""

import argparse
import datetime as _dt
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import align  # noqa: E402
import backends  # noqa: E402
import scrfd  # noqa: E402
from config import Config  # noqa: E402

# The gates themselves. Imported so there is exactly one definition of
# "good enough" in the repo.
from enroll import (  # noqa: E402
    MIN_FACE_PX, MIN_BLUR_VAR, MAX_POSE_RATIO,
    MIN_MEAN_LUMA, MAX_MEAN_LUMA, MAX_CLIPPED_FRAC,
)

IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".bmp", ".webp")
VIDEO_EXTS = (".mp4", ".mov", ".m4v", ".avi", ".mkv")

# A background face this wide (px) is worth a human looking at: big enough
# that the detector could plausibly prefer it on some frame. Not a gate --
# selection is always largest-face -- purely a reporting threshold.
OTHER_FACE_WARN_PX = 80

# Pose bucket edges, in signed yaw. |y| and the pose_asymmetry_ratio gate
# are the same quantity: ratio = (1+|y|)/(1-|y|), so |y| = 0.286 IS the
# 1.8x limit enroll.py already enforces. Nothing new is being invented.
CENTRE_YAW = 0.10
SIDE_YAW_MIN = 0.12
SIDE_YAW_MAX = 0.286


# --------------------------------------------------------------------------
# metrics (values, not exceptions -- see module docstring)
# --------------------------------------------------------------------------

def signed_yaw(kps):
    """Signed horizontal pose, -1..+1; 0 is frontal, sign says which way.

    Same three landmarks as align.pose_asymmetry_ratio, which stays the
    gate. This only labels the bucket, so the two can never disagree about
    how far off-axis a face is.

    NOTE ON SIGN: image-coordinate left/right, the subject's own
    left/right, and whether the camera mirrored the preview are three
    different things. The magnitude is what the buckets use; the sign is
    only ever used to keep the two side buckets apart from each other, so
    a flipped sign swaps two labels and changes nothing else.
    """
    dl = abs(kps[2][0] - kps[0][0])
    dr = abs(kps[1][0] - kps[2][0])
    return float((dr - dl) / max(dr + dl, 1e-6))


def frame_metrics(frame, det, cfg):
    """Every gate metric for one detected face. Returns None if unalignable."""
    import cv2
    crop = align.align_face(frame, det.kps, cfg.recog_input)
    if crop is None:
        return None
    gray = cv2.cvtColor(crop, cv2.COLOR_RGB2GRAY)
    blur = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    g = crop.mean(axis=2)
    luma = float(g.mean())
    clipped = float(((g <= 2) | (g >= 253)).mean())
    ratio = align.pose_asymmetry_ratio(det.kps)
    return {
        "face_px": round(float(det.width), 1),
        "det_score": round(float(det.score), 3),
        "pose_asymmetry": round(float(ratio), 2),
        "yaw": round(signed_yaw(det.kps), 3),
        "sharpness": round(blur, 1),
        "mean_luma": round(luma, 1),
        "clipped_frac": round(clipped, 4),
    }, crop


def gate_failures(m):
    """Which of enroll.py's gates this frame would fail. Empty list = passes."""
    f = []
    if m["face_px"] < MIN_FACE_PX:
        f.append("small")
    if m["pose_asymmetry"] > MAX_POSE_RATIO:
        f.append("pose")
    if m["sharpness"] < MIN_BLUR_VAR:
        f.append("blur")
    if not (MIN_MEAN_LUMA <= m["mean_luma"] <= MAX_MEAN_LUMA):
        f.append("exposure")
    if m["clipped_frac"] > MAX_CLIPPED_FRAC:
        f.append("clipped")
    return f


def anchor_score(m):
    """Heuristic ranking for 'which frame should a human look at first'.

    Explicitly NOT a quality gate and never used to accept anything -- it
    only orders the shortlist. Frontality dominates, because an anchor's
    job is to be the cleanest representation of the identity; sharpness
    saturates rather than rewarding a single over-sharpened frame; face
    size stops rewarding extra pixels past the point they stop helping.
    """
    frontality = 1.0 - min(abs(m["yaw"]), SIDE_YAW_MAX) / SIDE_YAW_MAX
    sharp = m["sharpness"] / (m["sharpness"] + 500.0)
    size = min(m["face_px"] / 300.0, 1.0)
    exposure = 1.0 - min(abs(m["mean_luma"] - 128.0) / 128.0, 1.0)
    return round(float(frontality ** 2 * sharp * size * exposure), 4)


# --------------------------------------------------------------------------
# detection
# --------------------------------------------------------------------------

def detect_all(frame, detector, cfg):
    """Every face in a frame, in full-frame coords, largest first."""
    det_in, scale = scrfd.letterbox(frame, cfg.detector_input)
    outputs = detector.infer(det_in, min_dynamic_range=cfg.min_dynamic_range)
    dets = scrfd.decode(outputs, input_size=cfg.detector_input,
                        score_thr=cfg.det_score_thr, nms_thr=cfg.det_nms_thr)
    dets = [scrfd.to_frame_coords(d, scale) for d in dets]
    dets = [d for d in dets if d.kps is not None]
    return sorted(dets, key=lambda d: d.area, reverse=True)


def analyse_frame(frame, detector, cfg, source, index, prev_kps):
    """One frame -> a candidate record (or a skip reason)."""
    dets = detect_all(frame, detector, cfg)
    if not dets:
        return {"source": source, "index": index, "skip": "no face"}, None, None
    subject, others = dets[0], dets[1:]
    out = frame_metrics(frame, subject, cfg)
    if out is None:
        return {"source": source, "index": index, "skip": "unalignable"}, None, None
    m, crop = out

    # Landmark motion since the previous analysed frame, in units of
    # inter-ocular distance so it is resolution-independent. High values
    # mean rolling-shutter shear the 4-DOF warp cannot undo.
    iod = float(np.linalg.norm(np.asarray(subject.kps[1]) - np.asarray(subject.kps[0])))
    if prev_kps is not None and iod > 1e-6:
        m["motion"] = round(float(
            np.linalg.norm(np.asarray(subject.kps) - prev_kps, axis=1).mean() / iod), 3)
    else:
        m["motion"] = None

    m["n_faces"] = len(dets)
    m["other_face_px"] = round(float(others[0].width), 1) if others else 0.0
    m["source"] = source
    m["index"] = index
    m["fails"] = gate_failures(m)
    m["score"] = anchor_score(m)
    return m, crop, np.asarray(subject.kps)


# --------------------------------------------------------------------------
# media walking
# --------------------------------------------------------------------------

def discover_people(root):
    """{label: {'images': [...], 'videos': [...]}} for every directory that
    directly contains media. Handles arbitrary nesting, so
    CATEGORY/Name - Role/clip.mp4 works without configuration."""
    people = {}
    for dirpath, _dirnames, filenames in os.walk(root):
        imgs = sorted(os.path.join(dirpath, f) for f in filenames
                      if f.lower().endswith(IMAGE_EXTS))
        vids = sorted(os.path.join(dirpath, f) for f in filenames
                      if f.lower().endswith(VIDEO_EXTS))
        if imgs or vids:
            rel = os.path.relpath(dirpath, root)
            # Keyed by relative path, not basename: two people can sit in
            # different category folders under the same name, and one
            # silently overwriting the other is exactly the kind of quiet
            # data loss this tool exists to catch.
            people[rel] = {"images": imgs, "videos": vids, "rel": rel,
                           "label": os.path.basename(dirpath.rstrip(os.sep))}
    return people


def find_empty_folders(root):
    """Leaf directories holding no media at all.

    Reported separately and loudly, because an empty folder is a person
    somebody meant to capture and did not -- which is invisible in a
    report that only lists what was found, and is the one finding that
    still has a deadline attached to it.
    """
    empty = []
    for dirpath, dirnames, filenames in os.walk(root):
        if dirnames:
            continue
        if any(f.lower().endswith(IMAGE_EXTS + VIDEO_EXTS) for f in filenames):
            continue
        empty.append(os.path.relpath(dirpath, root))
    return sorted(empty)


def split_label(label):
    """'Sarika S - AI and DS' -> ('Sarika S', 'AI and DS')."""
    if " - " in label:
        name, role = label.split(" - ", 1)
        return name.strip(), role.strip()
    return label.strip(), ""


def read_image(path):
    import cv2
    bgr = cv2.imread(path, cv2.IMREAD_COLOR)
    if bgr is None:
        return None
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)


def iter_video(path, stride, warnings):
    """Yield (index, RGB frame) at a stride, checking rotation handling."""
    import cv2
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        warnings.append(f"{os.path.basename(path)}: could not open "
                        f"(codec not supported by this OpenCV build?)")
        return
    try:
        meta = cap.get(cv2.CAP_PROP_ORIENTATION_META)
        auto = cap.get(cv2.CAP_PROP_ORIENTATION_AUTO)
    except Exception:
        meta, auto = 0.0, 1.0
    if meta and not auto:
        warnings.append(
            f"{os.path.basename(path)}: rotation flag {meta:.0f} deg present but "
            f"OpenCV auto-rotate is OFF -- every frame will be sideways and the "
            f"embeddings will be meaningless. Set CAP_PROP_ORIENTATION_AUTO=1 or "
            f"rotate manually before trusting anything below.")
    i = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if i % stride == 0:
            yield i, cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        i += 1
    cap.release()


# --------------------------------------------------------------------------
# per-person survey
# --------------------------------------------------------------------------

def survey_person(media, detector, cfg, stride):
    label = media["label"]
    name, role = split_label(label)
    warnings = []
    candidates, skips = [], []
    crops = {}

    for path in media["images"]:
        frame = read_image(path)
        if frame is None:
            warnings.append(f"{os.path.basename(path)}: unreadable")
            continue
        rec, crop, _ = analyse_frame(frame, detector, cfg,
                                     os.path.basename(path), 0, None)
        if "skip" in rec:
            skips.append(rec)
        else:
            candidates.append(rec)
            # Only the 112x112 crop is kept. Holding the source frames
            # would be ~25 MB each at 4K and would exhaust RAM long before
            # the folder was finished.
            crops[(rec["source"], rec["index"])] = crop

    for path in media["videos"]:
        prev = None
        for idx, frame in iter_video(path, stride, warnings):
            rec, crop, kps = analyse_frame(frame, detector, cfg,
                                           os.path.basename(path), idx, prev)
            prev = kps
            if "skip" in rec:
                skips.append(rec)
            else:
                candidates.append(rec)
                crops[(rec["source"], rec["index"])] = crop

    clean = [c for c in candidates if not c["fails"]]
    clean.sort(key=lambda c: c["score"], reverse=True)

    yaws = np.array([c["yaw"] for c in clean]) if clean else np.array([])
    buckets = {
        "centre": int((np.abs(yaws) <= CENTRE_YAW).sum()) if yaws.size else 0,
        "side_a": int(((yaws > SIDE_YAW_MIN) & (yaws <= SIDE_YAW_MAX)).sum()) if yaws.size else 0,
        "side_b": int(((yaws < -SIDE_YAW_MIN) & (yaws >= -SIDE_YAW_MAX)).sum()) if yaws.size else 0,
    }

    big_others = [c for c in candidates if c["other_face_px"] >= OTHER_FACE_WARN_PX]
    if big_others:
        widest = max(c["other_face_px"] for c in big_others)
        warnings.append(
            f"another face is in frame on {len(big_others)}/{len(candidates)} "
            f"analysed frames (widest {widest:.0f} px). Background portrait or "
            f"an ID badge. Harmless as long as it stays well under half the "
            f"subject's width -- that is the line enroll.py's select_subject() "
            f"draws before it calls 'largest face wins' a coin toss.")

    if clean:
        verdict = "READY" if buckets["centre"] >= 1 else "USABLE, NO FRONTAL FRAME"
    elif candidates:
        verdict = "RESHOOT -- frames found, none clear the gates"
    else:
        verdict = "RESHOOT -- no usable face detected"

    return {
        "label": label, "name": name, "role": role, "rel": media["rel"],
        "n_images": len(media["images"]), "n_videos": len(media["videos"]),
        "analysed": len(candidates) + len(skips),
        "with_face": len(candidates), "clean": len(clean),
        "buckets": buckets, "verdict": verdict, "warnings": warnings,
        "top": clean[:5],
        "fail_counts": _count_fails(candidates),
    }, crops


def _count_fails(candidates):
    counts = {}
    for c in candidates:
        for f in c["fails"]:
            counts[f] = counts.get(f, 0) + 1
    return dict(sorted(counts.items(), key=lambda kv: -kv[1]))


# --------------------------------------------------------------------------
# output
# --------------------------------------------------------------------------

def write_crops(out_dir, label, report, crops):
    """Write the top candidates as face crops, for a human to eyeball.

    A crop, not the full frame: the point of looking is to check the eyes
    are open and the face is sharp, and a 112x112 aligned crop upscaled is
    exactly what the recogniser will see.
    """
    import cv2
    person_dir = os.path.join(out_dir, "candidates", _safe(label))
    os.makedirs(person_dir, exist_ok=True)
    for rank, c in enumerate(report["top"], 1):
        crop = crops.get((c["source"], c["index"]))
        if crop is None:
            continue
        big = cv2.resize(crop, (448, 448), interpolation=cv2.INTER_CUBIC)
        cv2.imwrite(os.path.join(person_dir, f"rank{rank}.jpg"),
                    cv2.cvtColor(big, cv2.COLOR_RGB2BGR),
                    [cv2.IMWRITE_JPEG_QUALITY, 95])
    return person_dir


def _safe(s):
    return "".join(ch if ch.isalnum() or ch in " -_." else "_" for ch in s).strip()


def write_report(out_dir, reports, cfg, args, empty):
    lines = []
    w = lines.append
    w("# Enrolment media survey\n")
    w(f"Generated {_dt.datetime.now().astimezone().isoformat(timespec='seconds')}  ")
    w(f"Source: `{args.folder}`  ")
    w(f"Backend: `{cfg.backend}`, detector `{cfg.detector_variant}`, "
      f"stride {args.stride}\n")
    w("Nothing was enrolled and no gallery was written. Face crops under "
      "`candidates/` are for choosing an anchor by eye -- **they are "
      "photographs of identifiable people, so keep this folder wherever the "
      "source media lives, never in the repo.**\n")

    ready = [r for r in reports if r["verdict"].startswith("READY")]
    reshoot = [r for r in reports if r["verdict"].startswith("RESHOOT")]
    w(f"**{len(ready)} ready, {len(reports) - len(ready)} need attention "
      f"({len(reshoot)} need re-shooting), {len(empty)} never captured.**\n")

    if empty:
        w("## Never captured\n")
        w("Folders exist but hold no media — someone was meant to be shot "
          "and was not. Book these before the session is cold:\n")
        for e in empty:
            w(f"- `{e}`")
        w("")

    w("| Person | Role | media | frames w/ face | clean | centre | side A | side B | verdict |")
    w("|---|---|---|---|---|---|---|---|---|")
    for r in sorted(reports, key=lambda r: r["label"]):
        media = f"{r['n_images']}i/{r['n_videos']}v"
        b = r["buckets"]
        w(f"| {r['name']} | {r['role']} | {media} | {r['with_face']}/{r['analysed']} "
          f"| {r['clean']} | {b['centre']} | {b['side_a']} | {b['side_b']} "
          f"| {r['verdict']} |")
    w("")

    w("## Per person\n")
    for r in sorted(reports, key=lambda r: r["label"]):
        w(f"### {r['name']}" + (f" — {r['role']}" if r["role"] else ""))
        w(f"`{r['rel']}` · {r['n_images']} image(s), {r['n_videos']} video(s) · "
          f"**{r['verdict']}**\n")
        if r["clean"]:
            w("Top candidates (see `candidates/%s/`):\n" % _safe(r["label"]))
            w("| rank | frame | face px | pose | yaw | sharp | luma | motion |")
            w("|---|---|---|---|---|---|---|---|")
            for i, c in enumerate(r["top"], 1):
                mot = "-" if c["motion"] is None else f"{c['motion']:.3f}"
                w(f"| {i} | {c['source']} #{c['index']} | {c['face_px']:.0f} "
                  f"| {c['pose_asymmetry']:.2f} | {c['yaw']:+.3f} "
                  f"| {c['sharpness']:.0f} | {c['mean_luma']:.0f} | {mot} |")
            w("")
        if r["fail_counts"]:
            w("Gate failures across analysed frames: "
              + ", ".join(f"{k} {v}" for k, v in r["fail_counts"].items()) + "\n")
        for warn in r["warnings"]:
            w(f"> **Note:** {warn}\n")

    w("## Reading this\n")
    w("- **centre / side A / side B** count clean frames in each pose bucket "
      "(|yaw| <= 0.10, and 0.12-0.286 either side). `side` maps exactly onto "
      "enroll.py's 1.8x limit -- it is the same number in different units.")
    w("- **motion** is landmark movement between analysed frames, in "
      "inter-ocular distances. High values mean rolling-shutter shear, which "
      "the 4-DOF alignment cannot correct. Prefer a low-motion anchor.")
    w("- **The ranking cannot see closed eyes.** Five landmarks give no eye "
      "aspect ratio. Look at the crops before choosing.")
    w("- A `READY` verdict means usable frames exist, not that the person "
      "will be recognised reliably. Nothing here measures recognition -- "
      "that needs the robot's own camera and a calibrated threshold.")

    path = os.path.join(out_dir, "SURVEY.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return path


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--folder", required=True,
                    help="root of the collected media (nesting is fine)")
    ap.add_argument("--out", required=True,
                    help="where to write SURVEY.md, survey.json and face crops. "
                         "Keep it with the source media, NOT in the repo.")
    ap.add_argument("--stride", type=int, default=3,
                    help="analyse every Nth video frame (default 3)")
    ap.add_argument("--no-crops", action="store_true",
                    help="text report only, write no face images")
    ap.add_argument("--force", action="store_true",
                    help="allow --out inside a git working tree (it will "
                         "contain photographs of identifiable people)")
    args = ap.parse_args()

    out = os.path.abspath(args.out)
    if not args.force and _inside_git(out):
        sys.exit(
            f"refusing to write face crops into a git working tree:\n  {out}\n"
            f"This repo is public. Point --out at the department machine's "
            f"media folder, or pass --force if you are certain.")
    os.makedirs(out, exist_ok=True)

    cfg = Config()
    people = discover_people(args.folder)
    if not people:
        sys.exit(f"no media found under {args.folder}")

    print(f"{len(people)} folder(s) with media under {args.folder}")
    print(f"backend={cfg.backend} detector={cfg.detector_variant} stride={args.stride}\n")

    detector = backends.make_detector(cfg)
    reports = []
    try:
        for key in sorted(people):
            print(f"  {key} ... ", end="", flush=True)
            report, crops = survey_person(people[key], detector, cfg, args.stride)
            if not args.no_crops:
                write_crops(out, report["label"], report, crops)
            reports.append(report)
            print(f"{report['clean']} clean frame(s) -- {report['verdict']}")
    finally:
        detector.close()

    empty = find_empty_folders(args.folder)
    with open(os.path.join(out, "survey.json"), "w", encoding="utf-8") as f:
        json.dump({"people": reports, "empty_folders": empty}, f, indent=2)
    path = write_report(out, reports, cfg, args, empty)

    print(f"\nwrote {path}")
    reshoot = [r for r in reports if r["verdict"].startswith("RESHOOT")]
    if empty:
        print(f"NO MEDIA AT ALL for {len(empty)}: " + ", ".join(empty))
    if reshoot:
        print(f"RESHOOT needed for {len(reshoot)}: "
              + ", ".join(r["name"] for r in reshoot))
    return 1 if (reshoot or empty) else 0


def _inside_git(path):
    p = os.path.abspath(path)
    while True:
        if os.path.isdir(os.path.join(p, ".git")):
            return True
        parent = os.path.dirname(p)
        if parent == p:
            return False
        p = parent


if __name__ == "__main__":
    sys.exit(main())
