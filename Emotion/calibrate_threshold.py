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

Validation images are read, embedded, and dropped. Nothing is written except
the single threshold number (and its provenance) into the gallery file.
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
    genuine, impostor, skipped = [], [], []
    enrolled = {n: i for i, n in enumerate(gallery.names)}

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
            sims = gallery.matrix @ emb
            for name, s in zip(gallery.names, sims):
                (genuine if name == label else impostor).append(float(s))
    return np.array(genuine), np.array(impostor), skipped


def choose_threshold(genuine, impostor, target_far):
    """Lowest threshold whose false-accept rate is <= target_far.

    Computed directly from the empirical impostor distribution -- no
    Gaussian fit. Impostor tails are not Gaussian, and it is exactly the tail
    that decides whether a stranger gets greeted by name.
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
    ap.add_argument("--write", action="store_true",
                    help="write the chosen threshold into the gallery file")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    cfg = Config()
    from emotion_service import model_fingerprint
    gal = Gallery(cfg.gallery_path, model_fingerprint(cfg))
    if len(gal) == 0:
        raise SystemExit(f"gallery {cfg.gallery_path} is empty -- enrol first.")

    detector = backends.make_detector(cfg)
    rec = Recogniser(backends.make_recogniser(cfg), cfg.embedding_dim,
                     cfg.min_dynamic_range)

    genuine, impostor, skipped = collect(args.validation, gal, detector, rec, cfg)
    print()
    print(describe("genuine ", genuine))
    print(describe("impostor", impostor))
    if skipped:
        print(f"skipped {len(skipped)} unusable images (no detectable face)")

    thr, tar, far = choose_threshold(genuine, impostor, args.far)
    print(f"\nthreshold = {thr:.4f} at target FAR {args.far}")
    print(f"  measured false-accept rate: {far * 100:.3f}%")
    print(f"  measured true-accept rate:  {tar * 100:.1f}%  "
          f"(how often an enrolled person is actually recognised)")

    if genuine.size and impostor.size and genuine.min() < impostor.max():
        print("\nNOTE: the genuine and impostor distributions overlap. No "
              "threshold separates them perfectly; the number above trades "
              "recognition rate for safety, which is the correct direction "
              "for a robot that greets people out loud.")
    if genuine.size < 10 or impostor.size < 50:
        print("\nWARNING: very few samples. This threshold is a placeholder. "
              "Aim for >=5 images per enrolled person and >=20 non-enrolled "
              "people photographed in the actual hall, with its actual lighting.")

    if args.write:
        gal.set_threshold(thr, {
            "target_far": args.far,
            "measured_far": far,
            "measured_tar": tar,
            "n_genuine": int(genuine.size),
            "n_impostor": int(impostor.size),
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
