#!/usr/bin/env python3
"""One-shot enrolment CLI: turn a single reference photo into a gallery entry.

    python3 enroll.py --name "Dr. Sarika S" --photo sarika.jpg \
        --consent-by "Dr. Sarika S" --consent-note "verbal, lab, 2026-08-19"

    python3 enroll.py --list
    python3 enroll.py --check some_photo.jpg      # quality gates only, no write
    python3 enroll.py --forget "Dr. Sarika S"

Two things this tool is opinionated about:

**Consent is mandatory.** `--consent-by` is required to write an entry. This
is not bureaucracy: the robot stands in a public hall at a college, the repo
is public, and "we enrolled whoever walked past" is the version of this
project that should never exist. See README "Consent policy".

**Bad reference photos are rejected, not silently accepted.** A one-shot
gallery has no averaging to hide behind -- if the single reference is a
blurred profile shot, that person simply never matches, and the failure
shows up weeks later as "the robot doesn't recognise me" with no error
anywhere. So the quality gates below run first and explain exactly what is
wrong, in words the person holding the camera can act on.
"""

import argparse
import datetime as _dt
import logging
import os
import sys

import numpy as np

import align
import backends
import scrfd
from config import Config
from gallery import Gallery
from recogniser import Recogniser

log = logging.getLogger("enroll")

# --- quality gate thresholds -------------------------------------------------
# All tuned to reject the failure that actually happens (a phone snap taken
# at an angle across a desk) without rejecting a decent indoor portrait.
MIN_FACE_PX = 112          # below the recogniser's native 112x112 input, the
                           # crop is upsampled and detail is invented
MIN_BLUR_VAR = 60.0        # variance of Laplacian on the aligned crop
MAX_POSE_RATIO = 1.8       # eye-to-nose horizontal asymmetry; >1.8 is a
                           # noticeable profile
MIN_MEAN_LUMA, MAX_MEAN_LUMA = 45, 215
MAX_CLIPPED_FRAC = 0.20    # fraction of pixels at 0 or 255


class QualityError(Exception):
    pass


def load_image(path):
    import cv2
    bgr = cv2.imread(path, cv2.IMREAD_COLOR)
    if bgr is None:
        raise QualityError(f"could not read image: {path}")
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)   # uint8 RGB, per the contract


def detect_single_face(frame, detector, cfg):
    det_in, scale = scrfd.letterbox(frame, cfg.detector_input)
    outputs = detector.infer(det_in, min_dynamic_range=cfg.min_dynamic_range)
    dets = scrfd.decode(outputs, input_size=cfg.detector_input,
                        score_thr=cfg.det_score_thr, nms_thr=cfg.det_nms_thr)
    dets = [scrfd.to_frame_coords(d, scale) for d in dets]
    if not dets:
        raise QualityError(
            "no face found. Use a photo where the face is clearly visible, "
            "facing the camera, and fills a good part of the frame.")
    if len(dets) > 1:
        raise QualityError(
            f"{len(dets)} faces found. A reference photo must contain exactly "
            f"one person -- crop the photo, or take a new one.")
    det = dets[0]
    if det.kps is None:
        raise QualityError(
            "detector returned no landmarks. The model must be an SCRFD "
            "*_bnkps variant -- alignment is impossible without 5 points.")
    return det


def check_pose(kps):
    """Reject profiles using landmark symmetry.

    A profile reference is the single most common cause of a gallery entry
    that never matches: the embedding encodes a view of the face the robot
    will rarely see head-on. We measure it without a pose model by comparing
    how far the nose sits from each eye horizontally. Head-on those two
    distances are near-equal; in profile one collapses toward zero.
    """
    left_eye, right_eye, nose = kps[0], kps[1], kps[2]
    dl = abs(nose[0] - left_eye[0])
    dr = abs(right_eye[0] - nose[0])
    lo, hi = sorted((dl, dr))
    ratio = float(hi / max(lo, 1e-6))
    if ratio > MAX_POSE_RATIO:
        raise QualityError(
            f"face is turned too far to one side (asymmetry {ratio:.1f}x, "
            f"limit {MAX_POSE_RATIO}x). Use a photo looking at the camera.")
    return ratio


def check_size(det):
    w = det.width
    if w < MIN_FACE_PX:
        raise QualityError(
            f"face is only {w:.0f} px wide; needs at least {MIN_FACE_PX} px. "
            f"Stand closer or use a higher-resolution photo.")
    return w


def check_blur(crop):
    """Variance of the Laplacian: the classic cheap focus measure. A sharp
    image has strong second derivatives everywhere; a blurred one does not."""
    import cv2
    gray = cv2.cvtColor(crop, cv2.COLOR_RGB2GRAY)
    var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    if var < MIN_BLUR_VAR:
        raise QualityError(
            f"photo is too blurred (sharpness {var:.0f}, needs {MIN_BLUR_VAR:.0f}). "
            f"Hold the camera still, or use better light so the shutter is faster.")
    return var


def check_exposure(crop):
    gray = crop.mean(axis=2)
    mean = float(gray.mean())
    clipped = float(((gray <= 2) | (gray >= 253)).mean())
    if mean < MIN_MEAN_LUMA:
        raise QualityError(f"photo is too dark (mean brightness {mean:.0f}). "
                           f"Add light -- shadowed faces embed poorly.")
    if mean > MAX_MEAN_LUMA:
        raise QualityError(f"photo is too bright / washed out (mean {mean:.0f}).")
    if clipped > MAX_CLIPPED_FRAC:
        raise QualityError(
            f"{clipped * 100:.0f}% of the face is pure black or pure white "
            f"(limit {MAX_CLIPPED_FRAC * 100:.0f}%). Avoid backlight and direct flash.")
    return mean, clipped


def assess(path, detector, cfg):
    """Run every gate. Returns (aligned_crop, report). Raises QualityError."""
    frame = load_image(path)
    det = detect_single_face(frame, detector, cfg)
    width = check_size(det)
    ratio = check_pose(det.kps)
    crop = align.align_face(frame, det.kps, cfg.recog_input)
    if crop is None:
        raise QualityError("alignment failed -- landmarks were degenerate.")
    blur = check_blur(crop)
    mean, clipped = check_exposure(crop)
    # Cast every value through float(): these land in JSON, and numpy scalars
    # are not JSON-serialisable.
    return crop, {
        "face_px": round(float(width), 1),
        "det_score": round(float(det.score), 3),
        "pose_asymmetry": round(float(ratio), 2),
        "sharpness": round(float(blur), 1),
        "mean_luma": round(float(mean), 1),
        "clipped_frac": round(float(clipped), 4),
    }


def cmd_enrol(args, cfg):
    detector = backends.make_detector(cfg)
    rec = Recogniser(backends.make_recogniser(cfg), cfg.embedding_dim,
                     cfg.min_dynamic_range)
    from emotion_service import model_fingerprint
    gal = Gallery(cfg.gallery_path, model_fingerprint(cfg),
                  threshold=cfg.match_threshold, margin=cfg.match_margin)

    crop, report = assess(args.photo, detector, cfg)
    print("quality report:")
    for k, v in report.items():
        print(f"  {k:16} {v}")

    emb = rec.embed_with_flip(crop)

    # A new entry that is already very close to an existing one means either
    # the same person enrolled twice or two people the recogniser cannot
    # separate. Both are worth stopping for.
    if len(gal):
        m = gal.matrix @ emb
        i = int(np.argmax(m))
        if float(m[i]) > 0.75 and gal.names[i] != args.name:
            print(f"\nWARNING: this face is very close to enrolled "
                  f"'{gal.names[i]}' (cosine {float(m[i]):.3f}). If they are "
                  f"different people, the robot will confuse them -- consider "
                  f"a better reference photo for one of them.")

    consent = {
        "granted_by": args.consent_by,
        "recorded_at": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "note": args.consent_note or "",
    }
    gal.add(args.name, emb, consent,
            meta={"enrolled_at": consent["recorded_at"],
                  "source_photo": os.path.basename(args.photo),
                  "quality": report},
            replace=args.replace)
    print(f"\nenrolled {args.name!r} into {cfg.gallery_path} "
          f"({len(gal)} people total)")
    if gal.threshold is None:
        print("NOTE: no calibrated threshold yet -- run calibrate_threshold.py "
              "or nobody will ever match.")
    detector.close()
    rec.backend.close()


def cmd_check(args, cfg):
    detector = backends.make_detector(cfg)
    try:
        _crop, report = assess(args.check, detector, cfg)
    except QualityError as exc:
        print(f"REJECT: {exc}")
        return 1
    print("ACCEPT -- this photo would enrol cleanly:")
    for k, v in report.items():
        print(f"  {k:16} {v}")
    detector.close()
    return 0


def cmd_list(cfg):
    gal = Gallery(cfg.gallery_path)
    doc = gal.read_doc()
    people = doc.get("people", [])
    if not people:
        print(f"{cfg.gallery_path}: no one enrolled")
        return 0
    print(f"{cfg.gallery_path}: {len(people)} enrolled, "
          f"threshold={doc.get('threshold')}")
    for p in people:
        c = p.get("consent", {})
        print(f"  {p['name']:24} enrolled {p.get('enrolled_at', '?')} "
              f"consent by {c.get('granted_by', 'MISSING')}")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", help="person's display name, as the robot will say it")
    ap.add_argument("--photo", help="single reference photo")
    ap.add_argument("--consent-by", help="who granted consent (required to enrol)")
    ap.add_argument("--consent-note", help="how/when consent was given")
    ap.add_argument("--replace", action="store_true", help="overwrite an existing entry")
    ap.add_argument("--check", metavar="PHOTO", help="run quality gates only, enrol nothing")
    ap.add_argument("--list", action="store_true", help="list enrolled people")
    ap.add_argument("--forget", metavar="NAME", help="delete an entry")
    args = ap.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    cfg = Config()

    if args.list:
        return cmd_list(cfg)
    if args.forget:
        n = Gallery(cfg.gallery_path).forget(args.forget)
        print(f"removed {n} entry/entries for {args.forget!r}")
        return 0
    if args.check:
        return cmd_check(args, cfg)

    if not (args.name and args.photo):
        ap.error("--name and --photo are required to enrol")
    if not args.consent_by:
        ap.error("--consent-by is required. Every gallery entry records who "
                 "agreed to be recognised; see README 'Consent policy'.")
    try:
        cmd_enrol(args, cfg)
    except QualityError as exc:
        print(f"REJECTED: {exc}", file=sys.stderr)
        print("\nNothing was enrolled. A bad reference photo fails silently "
              "later -- that is why this is a hard stop.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
