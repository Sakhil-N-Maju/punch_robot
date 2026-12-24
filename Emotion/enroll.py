#!/usr/bin/env python3
"""One-shot (or few-shot) enrolment CLI: turn one or more reference photos
into a single gallery entry.

    python3 enroll.py --name "Dr. Sarika S" --photo sarika.jpg \
        --consent-by "Dr. Sarika S" --consent-note "verbal, lab, 2026-08-19"

    # multi-angle: frontal + a bit of left/right turn, glasses on/off, etc.
    python3 enroll.py --name "Dr. Sarika S" \
        --photo sarika_front.jpg sarika_left.jpg sarika_right.jpg \
        --consent-by "Dr. Sarika S" --consent-note "verbal, lab, 2026-08-19"

    python3 enroll.py --list
    python3 enroll.py --check photo1.jpg photo2.jpg   # quality gates only
    python3 enroll.py --forget "Dr. Sarika S"

Two things this tool is opinionated about:

**Consent is mandatory.** `--consent-by` is required to write an entry. This
is not bureaucracy: the robot stands in a public hall at a college, the repo
is public, and "we enrolled whoever walked past" is the version of this
project that should never exist. See README "Consent policy".

**Bad reference photos are rejected, not silently accepted.** A single-photo
gallery entry has no averaging to hide behind -- if the one reference is a
blurred profile shot, that person simply never matches, and the failure
shows up weeks later as "the robot doesn't recognise me" with no error
anywhere. So the quality gates below run first and explain exactly what is
wrong, in words the person holding the camera can act on. Passing more than
one `--photo` does not relax this: EVERY photo must pass every gate on its
own. Averaging is for combining several good views (different angles,
glasses on/off, indoor/outdoor light) into one steadier embedding -- it is
never a way to launder one bad photo through several good ones.
"""

import argparse
import datetime as _dt
import logging
import os
import sys

import numpy as np

import align
import backends
import guards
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
# A second face at least this large, relative to the subject's, makes "the
# largest face is the subject" a coin toss rather than a rule. See
# select_subject().
MAX_OTHER_FACE_RATIO = 0.5


class QualityError(Exception):
    pass


def load_image(path):
    import cv2
    bgr = cv2.imread(path, cv2.IMREAD_COLOR)
    if bgr is None:
        raise QualityError(f"could not read image: {path}")
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)   # uint8 RGB, per the contract


def select_subject(dets):
    """Pick the subject out of everything the detector found.

    CHANGED 2026-09-16. This used to reject any photo containing more than
    one face. Right instinct, wrong rule: real footage shot in a real office
    contains framed group photographs on the wall behind the subject and a
    portrait on the subject's own ID badge. On the Principal's enrolment
    clip that rejected 23 of 39 otherwise-perfect frames, for reasons having
    nothing whatsoever to do with the Principal.

    So the largest face is taken as the subject, and the photo is rejected
    only when a second face is close enough in size that "largest" stops
    being a meaningful distinction -- which is precisely the group-photo
    case the original rule existed to catch. A wall portrait or an ID badge
    is a fraction of the width of someone standing in front of the lens; a
    second person standing beside them is not. (For calibration: on the
    Principal's clip the subject was ~626 px and the widest background face
    ~285 px, a ratio of 0.45.)

    Pure -- takes decoded detections, returns one -- so the rule can be
    tested without a model. See tests/test_enroll.py.

    Returns (subject, n_faces, widest_other_px).
    """
    if not dets:
        raise QualityError(
            "no face found. Use a photo where the face is clearly visible, "
            "facing the camera, and fills a good part of the frame.")
    ordered = sorted(dets, key=lambda d: d.width, reverse=True)
    subject = ordered[0]
    other = float(ordered[1].width) if len(ordered) > 1 else 0.0
    if other >= MAX_OTHER_FACE_RATIO * subject.width:
        raise QualityError(
            f"two faces of similar size ({subject.width:.0f} px and "
            f"{other:.0f} px). A reference photo needs one unambiguous "
            f"subject -- crop the photo, or take a new one.")
    if subject.kps is None:
        raise QualityError(
            "detector returned no landmarks. The model must be an SCRFD "
            "*_bnkps variant -- alignment is impossible without 5 points.")
    return subject, len(dets), other


def detect_single_face(frame, detector, cfg):
    """Run the detector and hand the decoded faces to select_subject()."""
    det_in, scale = scrfd.letterbox(frame, cfg.detector_input)
    outputs = detector.infer(det_in, min_dynamic_range=cfg.min_dynamic_range)
    dets = scrfd.decode(outputs, input_size=cfg.detector_input,
                        score_thr=cfg.det_score_thr, nms_thr=cfg.det_nms_thr)
    dets = [scrfd.to_frame_coords(d, scale) for d in dets]
    return select_subject(dets)


def check_pose(kps):
    """Reject profiles using landmark symmetry.

    A profile reference is the single most common cause of a gallery entry
    that never matches: the embedding encodes a view of the face the robot
    will rarely see head-on. We measure it without a pose model by comparing
    how far the nose sits from each eye horizontally (align.py's
    pose_asymmetry_ratio, shared with the live per-frame gate in
    emotion_service.py). Head-on those two distances are near-equal; in
    profile one collapses toward zero.
    """
    ratio = align.pose_asymmetry_ratio(kps)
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
    det, n_faces, other_px = detect_single_face(frame, detector, cfg)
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
        # Recorded rather than rejected -- see select_subject(). If an entry
        # ever turns out to have been built from the wrong face, this is
        # what tells you the photo had another one in it.
        "n_faces": int(n_faces),
        "other_face_px": round(float(other_px), 1),
    }


def enrol_person(cfg, detector, rec, gal, name, photos, consent, replace=False):
    """Assess, embed and average one or more photos of ONE person, and write
    the resulting gallery entry. Raises QualityError (naming the offending
    photo) if any photo fails a gate -- averaging combines good views, it
    never launders one bad one through several good ones.

    Factored out of cmd_enrol so tools/bulk_enroll.py can enrol many people
    against one already-built detector/recogniser/gallery instead of paying
    model-load cost per person -- the CLI's --photo path and the bulk path
    share this one implementation rather than drifting into two.
    """
    embeddings, reports = [], []
    for photo in photos:
        try:
            crop, report = assess(photo, detector, cfg)
        except QualityError as exc:
            raise QualityError(f"{os.path.basename(photo)}: {exc}") from exc
        label = f" ({os.path.basename(photo)})" if len(photos) > 1 else ""
        print(f"quality report{label}:")
        for k, v in report.items():
            print(f"  {k:16} {v}")
        embeddings.append(rec.embed_with_flip(crop))
        reports.append({"source_photo": os.path.basename(photo), **report})

    # Average the (already flip-augmented) per-photo embeddings and
    # re-project onto the unit hypersphere. This is the same test-time-
    # augmentation idea as embed_with_flip's mirror trick, just applied
    # across explicit head poses/lighting instead of only a horizontal
    # flip -- it helps most exactly where a single reference is weakest.
    # With one photo this is a no-op: mean of one vector, renormalised.
    emb = guards.l2_normalise(np.mean(np.stack(embeddings), axis=0))

    # A new entry that is already very close to an existing one means either
    # the same person enrolled twice or two people the recogniser cannot
    # separate. Both are worth stopping for.
    if len(gal):
        m = gal.person_similarities(emb)
        i = int(np.argmax(m))
        if float(m[i]) > 0.75 and gal.names[i] != name:
            print(f"\nWARNING: this face is very close to enrolled "
                  f"'{gal.names[i]}' (cosine {float(m[i]):.3f}). If they are "
                  f"different people, the robot will confuse them -- consider "
                  f"a better reference photo for one of them.")

    gal.add(name, emb, consent,
            meta={"enrolled_at": consent["recorded_at"],
                  "source_photos": [os.path.basename(p) for p in photos],
                  "quality": reports},
            replace=replace)
    print(f"\nenrolled {name!r} into {cfg.gallery_path} "
          f"({len(gal)} people total, from {len(photos)} photo"
          f"{'s' if len(photos) != 1 else ''})")
    if gal.threshold is None:
        print("NOTE: no calibrated threshold yet -- run calibrate_threshold.py "
              "or nobody will ever match.")


def cmd_enrol(args, cfg):
    detector = backends.make_detector(cfg)
    rec = Recogniser(backends.make_recogniser(cfg), cfg.embedding_dim,
                     cfg.min_dynamic_range)
    from emotion_service import model_fingerprint
    gal = Gallery(cfg.gallery_path, model_fingerprint(cfg),
                  threshold=cfg.match_threshold, margin=cfg.match_margin)

    consent = {
        "granted_by": args.consent_by,
        "recorded_at": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "note": args.consent_note or "",
    }
    enrol_person(cfg, detector, rec, gal, args.name, args.photo, consent,
                replace=args.replace)
    detector.close()
    rec.backend.close()


def cmd_check(args, cfg):
    detector = backends.make_detector(cfg)
    photos = args.check
    failed = False
    for photo in photos:
        label = f" ({os.path.basename(photo)})" if len(photos) > 1 else ""
        try:
            _crop, report = assess(photo, detector, cfg)
        except QualityError as exc:
            print(f"REJECT{label}: {exc}")
            failed = True
            continue
        print(f"ACCEPT{label} -- this photo would enrol cleanly:")
        for k, v in report.items():
            print(f"  {k:16} {v}")
    detector.close()
    return 1 if failed else 0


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
        n_photos = len(p.get("source_photos") or ([p["source_photo"]] if p.get("source_photo") else []))
        photo_note = f", {n_photos} photo{'s' if n_photos != 1 else ''}" if n_photos else ""
        print(f"  {p['name']:24} enrolled {p.get('enrolled_at', '?')} "
              f"consent by {c.get('granted_by', 'MISSING')}{photo_note}")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", help="person's display name, as the robot will say it")
    ap.add_argument("--photo", nargs="+", metavar="PHOTO",
                    help="one or more reference photos of the same person "
                         "(different angles/lighting are averaged into one "
                         "embedding; every photo must individually pass the "
                         "quality gates)")
    ap.add_argument("--consent-by", help="who granted consent (required to enrol)")
    ap.add_argument("--consent-note", help="how/when consent was given")
    ap.add_argument("--replace", action="store_true", help="overwrite an existing entry")
    ap.add_argument("--check", nargs="+", metavar="PHOTO",
                    help="run quality gates on one or more photos, enrol nothing")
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
