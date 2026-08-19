#!/usr/bin/env python3
"""Prove the .rknn still computes what the .onnx computed. Fail loudly if not.

    # on AXON (needs rknn-toolkit-lite2 AND onnxruntime for the baseline)
    python3 tools/verify_conversion.py --recogniser --images ./faces
    python3 tools/verify_conversion.py --detector   --images ./frames

This is the single most important script in the module, because the bug it
catches does not announce itself. A mis-converted recogniser does not crash,
does not warn, and does not return obviously wrong numbers. It returns 512
plausible floats that happen to be nearly the same for everybody -- a
documented RK3588 ArcFace deployment reported 99-100% similarity between
unrelated people. The pipeline around it looks perfectly healthy while the
robot greets strangers by the wrong name.

So we check two independent things:

  1. FIDELITY -- for the same input, does RKNN agree with ONNX?
     Threshold: cosine >= 0.99 for embeddings. Below that, the conversion
     changed the function.

  2. DISCRIMINATION -- for *different* inputs, does RKNN still produce
     *different* outputs?
     A model can pass (1) on a single image and still be collapsed. This is
     the check that catches double normalisation: it makes every embedding
     converge, so cross-image similarity shoots toward 1.0.

Both must pass. Exit code is non-zero if either fails, so this can gate a
deployment script.
"""

import argparse
import glob
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import align          # noqa: E402
import scrfd          # noqa: E402
from backends import (DET_MEAN, DET_STD, REC_MEAN, REC_STD,  # noqa: E402
                      OnnxBackend, RKNNBackend)
from guards import cosine, l2_normalise  # noqa: E402

EMBED_FIDELITY_MIN = 0.99      # RKNN vs ONNX, same input
CROSS_IDENTITY_MAX = 0.90      # different people, same backend -- above this
                               # on a varied image set, suspect collapse
IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".bmp")


def load_images(folder, limit=20):
    import cv2
    paths = [p for p in sorted(glob.glob(os.path.join(folder, "*")))
             if p.lower().endswith(IMAGE_EXTS)][:limit]
    if not paths:
        raise SystemExit(f"no images in {folder}")
    return [(p, cv2.cvtColor(cv2.imread(p, cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB))
            for p in paths]


def verify_recogniser(args):
    """Needs already-aligned 112x112 crops, or full photos we can align."""
    import cv2

    onnx_be = OnnxBackend(args.onnx, REC_MEAN, REC_STD, name="baseline-onnx")
    rknn_be = RKNNBackend(args.rknn, args.core, name="under-test-rknn")

    det = None
    if args.detector_onnx:
        det = OnnxBackend(args.detector_onnx, DET_MEAN, DET_STD, name="aligner")

    crops, names = [], []
    for path, frame in load_images(args.images, args.limit):
        if frame.shape[:2] == (112, 112):
            crop = frame
        elif det is not None:
            det_in, scale = scrfd.letterbox(frame, 640)
            dets = scrfd.decode(det.infer(det_in), input_size=640, score_thr=0.5)
            dets = [scrfd.to_frame_coords(d, scale) for d in dets if d.kps is not None]
            if not dets:
                print(f"  skip (no face): {os.path.basename(path)}")
                continue
            crop = align.align_face(frame, max(dets, key=lambda d: d.area).kps, 112)
        else:
            crop = cv2.resize(frame, (112, 112))
        crops.append(np.ascontiguousarray(crop, np.uint8))
        names.append(os.path.basename(path))

    if len(crops) < 2:
        raise SystemExit("need at least 2 usable images to check discrimination")

    # ---- 1. fidelity ----
    print(f"\nfidelity: RKNN vs ONNX on {len(crops)} identical inputs")
    fid = []
    onnx_embs, rknn_embs = [], []
    for name, crop in zip(names, crops):
        a = l2_normalise(np.asarray(onnx_be.infer(crop)[0]).reshape(-1))
        b = l2_normalise(np.asarray(rknn_be.infer(crop)[0]).reshape(-1))
        onnx_embs.append(a)
        rknn_embs.append(b)
        c = cosine(a, b)
        fid.append(c)
        flag = "" if c >= EMBED_FIDELITY_MIN else "   <-- FAIL"
        print(f"  {name:32} cos={c:.4f}{flag}")
    worst = min(fid)
    print(f"  worst {worst:.4f} (need >= {EMBED_FIDELITY_MIN})")

    # ---- 2. discrimination ----
    def cross(embs, label):
        sims = [cosine(embs[i], embs[j])
                for i in range(len(embs)) for j in range(i + 1, len(embs))]
        print(f"  {label}: mean={np.mean(sims):.4f} max={np.max(sims):.4f} "
              f"(n={len(sims)} pairs)")
        return float(np.max(sims))

    print("\ndiscrimination: different images must give different embeddings")
    print("  (use photos of DIFFERENT people for this to mean anything)")
    onnx_max = cross(onnx_embs, "onnx")
    rknn_max = cross(rknn_embs, "rknn")

    ok = True
    if worst < EMBED_FIDELITY_MIN:
        print(f"\nFAIL: conversion changed the function (worst cosine {worst:.4f}). "
              f"Check that mean/std in convert_recogniser.py match "
              f"backends.REC_MEAN/REC_STD, and that nothing normalises in Python.")
        ok = False
    if rknn_max > CROSS_IDENTITY_MAX and rknn_max > onnx_max + 0.05:
        print(f"\nFAIL: RKNN embeddings are far more similar to each other "
              f"({rknn_max:.3f}) than the ONNX baseline's ({onnx_max:.3f}). "
              f"This is the collapse signature -- almost always double "
              f"normalisation (Python normalised AND rknn.config declared "
              f"mean/std) or an NCHW tensor passed where NHWC was expected.")
        ok = False
    if ok:
        print("\nPASS: conversion is faithful and still discriminative.")
    onnx_be.close()
    rknn_be.close()
    return 0 if ok else 1


def verify_detector(args):
    onnx_be = OnnxBackend(args.onnx, DET_MEAN, DET_STD, name="baseline-onnx")
    rknn_be = RKNNBackend(args.rknn, args.core, name="under-test-rknn")

    def iou(a, b):
        ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
        ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
        inter = max(0, ix2 - ix1) * max(0, iy2 - iy1)
        ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
        return inter / (ua + 1e-9)

    total_ref = matched = 0
    ious, kps_err = [], []
    print(f"\ndetector: ONNX baseline vs INT8 RKNN")
    for path, frame in load_images(args.images, args.limit):
        det_in, _scale = scrfd.letterbox(frame, args.size)
        ref = scrfd.decode(onnx_be.infer(det_in), input_size=args.size,
                           score_thr=args.score_thr)
        got = scrfd.decode(rknn_be.infer(det_in), input_size=args.size,
                           score_thr=args.score_thr)
        total_ref += len(ref)
        for r in ref:
            if not got:
                continue
            best = max(got, key=lambda g: iou(r[:4], g[:4]))
            v = iou(r[:4], best[:4])
            if v >= 0.5:
                matched += 1
                ious.append(v)
                if r.kps is not None and best.kps is not None:
                    kps_err.append(float(np.abs(r.kps - best.kps).mean()))
        print(f"  {os.path.basename(path):32} onnx={len(ref)} rknn={len(got)}")

    recall = matched / total_ref if total_ref else float("nan")
    print(f"\n  recall vs baseline: {recall * 100:.1f}% ({matched}/{total_ref})")
    if ious:
        print(f"  mean IoU of matched boxes: {np.mean(ious):.3f}")
    if kps_err:
        print(f"  mean landmark error: {np.mean(kps_err):.2f} px "
              f"(alignment tolerates a couple of px; >5 px will cost accuracy)")

    ok = total_ref > 0 and recall >= args.min_recall
    print("\nPASS" if ok else
          f"\nFAIL: recall {recall:.2f} below --min-recall {args.min_recall}. "
          f"Re-check the calibration set -- it must come from this camera, in "
          f"this hall (tools/capture_calib.py).")
    onnx_be.close()
    rknn_be.close()
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--recogniser", action="store_true")
    mode.add_argument("--detector", action="store_true")
    ap.add_argument("--onnx", required=True, help="baseline .onnx")
    ap.add_argument("--rknn", required=True, help=".rknn under test")
    ap.add_argument("--images", required=True,
                    help="folder of test images -- for --recogniser use "
                         "photos of DIFFERENT people")
    ap.add_argument("--detector-onnx", help="detector ONNX, to align photos "
                                            "for --recogniser")
    ap.add_argument("--core", default="auto")
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--size", type=int, default=640)
    ap.add_argument("--score-thr", type=float, default=0.5)
    ap.add_argument("--min-recall", type=float, default=0.95)
    args = ap.parse_args()
    return verify_recogniser(args) if args.recogniser else verify_detector(args)


if __name__ == "__main__":
    sys.exit(main())
