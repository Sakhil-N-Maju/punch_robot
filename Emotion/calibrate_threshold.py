#!/usr/bin/env python3
"""Pick the match threshold from data instead of guessing it.

    python3 calibrate_threshold.py --validation ./validation --far 0.001 --write

Expected layout -- one folder per person, named exactly as they are enrolled,
plus any number of folders of people who are NOT enrolled:

    validation/
      Dr Sarika S/        <- enrolled: these give GENUINE scores
        canteen.jpg
        lab_2.jpg
      Emo/                <- enrolled
        desk.jpg
      strangers/          <- not enrolled: pure IMPOSTOR scores
        volunteer_01.jpg
        ...

Why this tool exists at all: the "right" cosine threshold for ArcFace is
quoted anywhere between 0.28 and 0.6 depending on the model, the
quantisation, the camera and the lighting. Any single number copied off the
internet is wrong for *this* robot in *this* hall. A threshold set too low
makes the robot greet strangers by name, which is the worst thing it can do;
set too high, it just never recognises anyone, which is merely disappointing.
Those two errors are not symmetric, so we fix the false-accept rate and
accept whatever recognition rate that buys.

TWO METRICS, AND WHY THE DEFAULT CHANGED (2026-09-15)
-----------------------------------------------------
    --metric identification   (default)
    --metric verification     (what this tool used to do, kept for comparison)

**Verification** asks "is this probe the same person as that one gallery
entry?" and pools one score per (probe, enrolled-name) PAIR. That is what
this tool measured until 2026-09-15.

**Identification** is what the robot actually does: every visitor is
compared against the WHOLE gallery and the best match wins. A false accept
happens if *any* enrolled person scores above threshold, so the risk per
visitor compounds with gallery size:

    P(some wrong name) ~= 1 - (1 - FAR_pair)^N

    N = 6   at FAR_pair 1e-3  ->  0.6% per visitor
    N = 25  at FAR_pair 1e-3  ->  2.5% per visitor
    N = 40  at FAR_pair 1e-3  ->  3.9% per visitor

At 25 enrolled and a few hundred encounters a day, "one in a thousand"
becomes several wrong-name greetings a day. So identification mode takes,
for each impostor probe, the MAXIMUM over the whole gallery, and picks the
threshold from that distribution instead. It also applies the same margin
rule `gallery.match()` enforces at run time, so the number describes the
pipeline the robot runs rather than a simplified version of it.

WHAT THE SAMPLE SIZE CAN AND CANNOT SUPPORT
-------------------------------------------
With K distinct non-enrolled identities you can observe a per-probe
false-accept rate no finer than about 1/K. Fifty volunteers cannot measure
a 1-in-1000 event, let alone 1-in-10000; they can only bound it. This tool
reports the bound honestly and refuses to extrapolate past the data. If a
stricter operating point is needed, the answer is more distinct impostor
identities, not a curve fitted to the tail of fifty samples.

Validation images are read, embedded, and dropped. Nothing is written except
the threshold number and its provenance into the gallery file -- including
the gallery size at calibration, so `gallery.py` can warn when the gallery
has since grown and the threshold has gone stale.
"""

import argparse
import datetime as _dt
import glob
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

log = logging.getLogger("calibrate")

IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".bmp", ".webp")


def embed_image(path, detector, rec, cfg):
    """Largest face in the image -> embedding, or None if unusable."""
    import cv2
    bgr = cv2.imread(path, cv2.IMREAD_COLOR)
    if bgr is None:
        return None
    frame = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    det_in, scale = scrfd.letterbox(frame, cfg.detector_input)
    dets = scrfd.decode(detector.infer(det_in, min_dynamic_range=cfg.min_dynamic_range),
                        input_size=cfg.detector_input,
                        score_thr=cfg.det_score_thr, nms_thr=cfg.det_nms_thr)
    dets = [scrfd.to_frame_coords(d, scale) for d in dets]
    dets = [d for d in dets if d.kps is not None]
    if not dets:
        return None
    det = max(dets, key=lambda d: d.area)
    crop = align.align_face(frame, det.kps, cfg.recog_input)
    if crop is None:
        return None
    # No flip augmentation here on purpose: live frames are not
    # flip-augmented either, so calibrating with it would measure a pipeline
    # the robot does not run.
    return rec.embed(crop)


def collect(validation_dir, gallery, detector, rec, cfg):
    """One record per PROBE IMAGE, not per comparison.

    Keeping the whole similarity vector per probe is what lets the same pass
    produce both metrics: verification pools the vector element-wise,
    identification reduces it with max() the way the robot does.
    """
    probes, skipped = [], []
    enrolled = set(gallery.names)

    for person_dir in sorted(glob.glob(os.path.join(validation_dir, "*"))):
        if not os.path.isdir(person_dir):
            continue
        label = os.path.basename(person_dir)
        images = [p for p in sorted(glob.glob(os.path.join(person_dir, "*")))
                  if p.lower().endswith(IMAGE_EXTS)]
        if not images:
            continue
        log.info("%s: %d images (%s)", label, len(images),
                 "enrolled" if label in enrolled else "not enrolled")
        for path in images:
            emb = embed_image(path, detector, rec, cfg)
            if emb is None:
                skipped.append(path)
                continue
            probes.append({"label": label, "path": path,
                           "sims": np.asarray(gallery.person_similarities(emb), np.float32),
                           "enrolled": label in enrolled})
    return probes, skipped


def pairwise_scores(probes, names):
    """The old behaviour: one score per (probe, enrolled-name) pair."""
    genuine, impostor = [], []
    for p in probes:
        for name, s in zip(names, p["sims"]):
            (genuine if name == p["label"] else impostor).append(float(s))
    return np.array(genuine), np.array(impostor)


def identification_scores(probes, names, margin):
    """Reduce each probe to one score, the way the robot resolves a visitor.

    The two sides are treated ASYMMETRICALLY, on purpose:

      genuine  -- the top score if the top-ranked entry is the right person
                  AND the margin rule passes; -1 otherwise. A rank-1 error
                  or a margin rejection is a miss at every operating point,
                  and scoring it as a near-miss would flatter the system.

      impostor -- the top score, ALWAYS, whether or not the margin rule
                  would have rejected it.

    The asymmetry is the point. The margin rule is a second safety net, and
    a second net must not be allowed to lower the bar for the first one: if
    margin-rejected impostors were scored -1, a gallery whose margin rule
    happens to catch everything would report a false-accept rate of zero and
    hand back a meaningless threshold. So the threshold is measured as if
    the margin never helps, and the margin's contribution is reported
    separately. Both sides are therefore conservative -- pessimistic about
    recognition, pessimistic about safety.

    Returns (genuine, impostor, rank1_correct, n_genuine, n_margin_saved).
    """
    genuine, impostor, rank1, margin_saved = [], [], 0, 0
    for p in probes:
        sims = p["sims"]
        order = np.argsort(sims)[::-1]
        best = float(sims[order[0]])
        second = float(sims[order[1]]) if order.size > 1 else -1.0
        passes_margin = (order.size < 2) or ((best - second) >= margin)
        if p["enrolled"]:
            correct = names[int(order[0])] == p["label"]
            rank1 += int(correct)
            genuine.append(best if (correct and passes_margin) else -1.0)
        else:
            impostor.append(best)
            margin_saved += int(not passes_margin)
    n_gen = sum(1 for p in probes if p["enrolled"])
    return np.array(genuine), np.array(impostor), rank1, n_gen, margin_saved


def choose_threshold(genuine, impostor, target_far):
    """Lowest threshold whose false-accept rate is <= target_far.

    Computed directly from the empirical impostor distribution -- no
    Gaussian fit, and no extreme-value extrapolation either. Impostor tails
    are not Gaussian, and fitting a curve to fifty samples in order to quote
    a 1-in-10000 rate produces a number that looks rigorous and is not. It
    is exactly the tail that decides whether a stranger gets greeted by
    name, so the tail is reported as measured or not at all.
    """
    if impostor.size == 0:
        raise SystemExit("no impostor scores -- add a folder of people who "
                         "are NOT enrolled, or the threshold is unmeasurable.")
    # How many impostors we are willing to let through.
    allowed = int(np.floor(target_far * impostor.size))
    ordered = np.sort(impostor)[::-1]          # highest (most dangerous) first
    if allowed >= ordered.size:
        thr = float(ordered[-1])
    else:
        # Sit just above the highest impostor we are not willing to accept.
        thr = float(ordered[allowed]) + 1e-4
    tar = float((genuine >= thr).mean()) if genuine.size else float("nan")
    far = float((impostor >= thr).mean())
    return thr, tar, far


def resolution_note(n_impostor_probes, target_far):
    """What the sample size can actually support, in one sentence."""
    floor = 1.0 / max(n_impostor_probes, 1)
    if target_far >= floor:
        return None
    return (f"target FAR {target_far:g} is below what {n_impostor_probes} "
            f"impostor probes can measure (finest resolvable rate ~{floor:.2g}). "
            f"The threshold below is a LOWER BOUND on safety, not a measured "
            f"rate: it says no impostor in this set scored above it, not that "
            f"only {target_far:g} would. Add more distinct non-enrolled "
            f"identities to tighten it.")


def describe(name, arr):
    if arr.size == 0:
        return f"{name}: none"
    return (f"{name}: n={arr.size} min={arr.min():.3f} "
            f"p05={np.percentile(arr, 5):.3f} mean={arr.mean():.3f} "
            f"p95={np.percentile(arr, 95):.3f} max={arr.max():.3f}")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--validation", required=True, help="validation folder (see docstring)")
    ap.add_argument("--far", type=float, default=0.001,
                    help="target false-accept rate (default 0.001 = 1 in 1000)")
    ap.add_argument("--metric", choices=("identification", "verification"),
                    default="identification",
                    help="identification (default): max over the gallery per "
                         "probe, which is what the robot does. verification: "
                         "one score per (probe, name) pair, the pre-2026-09-15 "
                         "behaviour, kept for comparison.")
    ap.add_argument("--margin", type=float, default=None,
                    help="margin rule to apply in identification mode "
                         "(default: EMOTION_MATCH_MARGIN / config)")
    ap.add_argument("--write", action="store_true",
                    help="write the chosen threshold into the gallery file")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    cfg = Config()
    margin = cfg.match_margin if args.margin is None else args.margin
    from emotion_service import model_fingerprint
    gal = Gallery(cfg.gallery_path, model_fingerprint(cfg))
    if len(gal) == 0:
        raise SystemExit(f"gallery {cfg.gallery_path} is empty -- enrol first.")

    detector = backends.make_detector(cfg)
    rec = Recogniser(backends.make_recogniser(cfg), cfg.embedding_dim,
                     cfg.min_dynamic_range)

    probes, skipped = collect(args.validation, gal, detector, rec, cfg)
    if not probes:
        raise SystemExit("no usable probe images found.")

    n_probe_gen = sum(1 for p in probes if p["enrolled"])
    n_probe_imp = len(probes) - n_probe_gen
    print()
    print(f"{len(probes)} probe image(s): {n_probe_gen} of enrolled people, "
          f"{n_probe_imp} of people who are not enrolled")
    print(f"gallery: {len(gal)} enrolled")
    if skipped:
        print(f"skipped {len(skipped)} unusable images (no detectable face)")

    rank1 = margin_saved = None
    if args.metric == "identification":
        genuine, impostor, rank1, n_gen, margin_saved = identification_scores(
            probes, gal.names, margin)
        print(f"\nmetric: IDENTIFICATION (max over {len(gal)} enrolled)")
        if n_gen:
            print(f"rank-1 identification: {rank1}/{n_gen} "
                  f"({rank1 / n_gen * 100:.1f}%) -- top match was the right "
                  f"person, before any threshold")
        if impostor.size:
            print(f"margin rule ({margin:.2f}): would separately reject "
                  f"{margin_saved}/{impostor.size} impostor probes. Not "
                  f"credited to the threshold below -- a second safety net "
                  f"must not lower the bar for the first.")
    else:
        genuine, impostor = pairwise_scores(probes, gal.names)
        print(f"\nmetric: VERIFICATION (one score per probe x enrolled-name pair)")

    print(describe("genuine ", genuine[genuine >= -0.5] if genuine.size else genuine))
    print(describe("impostor", impostor[impostor >= -0.5] if impostor.size else impostor))

    note = resolution_note(impostor.size, args.far)
    if note:
        print(f"\nSAMPLE SIZE: {note}")

    thr, tar, far = choose_threshold(genuine, impostor, args.far)
    print(f"\nthreshold = {thr:.4f} at target FAR {args.far}")
    print(f"  measured false-accept rate: {far * 100:.3f}%  "
          f"({int(round(far * impostor.size))}/{impostor.size} probes)")
    print(f"  measured true-accept rate:  {tar * 100:.1f}%  "
          f"(how often an enrolled person is actually recognised)")

    if args.metric == "identification" and len(gal) > 1:
        print(f"\n  For reference, the per-visitor risk this buys is already "
              f"baked in: it is measured per probe against all {len(gal)} "
              f"enrolled, not per pair. Adding people to the gallery raises "
              f"it again -- recalibrate.")

    if genuine.size and impostor.size and genuine.min() < impostor.max():
        print("\nNOTE: the genuine and impostor distributions overlap. No "
              "threshold separates them perfectly; the number above trades "
              "recognition rate for safety, which is the correct direction "
              "for a robot that greets people out loud.")
    if n_probe_gen < 10 or n_probe_imp < 50:
        print("\nWARNING: very few samples. This threshold is a placeholder. "
              "Aim for >=5 images per enrolled person and >=20 non-enrolled "
              "people photographed in the actual hall, with its actual lighting.")

    if args.write:
        gal.set_threshold(thr, {
            "metric": args.metric,
            "margin": float(margin),
            "target_far": args.far,
            "measured_far": far,
            "measured_tar": tar,
            "rank1": None if rank1 is None else int(rank1),
            "margin_rejected_impostors": (None if margin_saved is None
                                          else int(margin_saved)),
            "n_probes_genuine": int(n_probe_gen),
            "n_probes_impostor": int(n_probe_imp),
            "n_genuine": int(genuine.size),
            "n_impostor": int(impostor.size),
            # What the threshold was calibrated against. gallery.py warns when
            # the gallery outgrows this, because identification FAR rises with
            # every person added and the stored number silently stops applying.
            "n_people_at_calibration": len(gal),
            "calibrated_at": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            "validation_dir": os.path.abspath(args.validation),
        })
        print(f"\nwritten to {cfg.gallery_path}")
    else:
        print("\n(dry run -- pass --write to store it in the gallery)")

    detector.close()
    rec.backend.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
