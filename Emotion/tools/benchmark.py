#!/usr/bin/env python3
"""Measure per-stage latency on the board. Fills in the numbers this repo
deliberately does not guess at.

    # on AXON
    python3 tools/benchmark.py --stages all --iters 200
    python3 tools/benchmark.py --compare-detectors \
        --rknn 500m=/opt/punch/models/scrfd_500m.rknn \
        --rknn 2.5g=/opt/punch/models/scrfd_2.5g.rknn

Every latency figure in Emotion/README.md is a blank waiting for this
script's output. Nothing in this repo quotes a measured millisecond count
that was not produced here, on this hardware -- a plausible-looking number
copied from a blog post is worse than no number, because it stops anyone
from measuring.

What to look at
---------------
* detect_ms dominates: it runs every frame. This is the number that decides
  target_fps.
* embed_ms does NOT dominate: it runs roughly once per visitor. If it looks
  expensive, check how often it actually fires (embeds/s in the summary)
  before reaching for INT8.
* If total_ms is much larger than the sum of the stages, the cost is capture
  or the letterbox resize on CPU, not the NPU.
"""

import argparse
import os
import statistics
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import align      # noqa: E402
import backends   # noqa: E402
import scrfd      # noqa: E402
from config import Config          # noqa: E402
from recogniser import Recogniser  # noqa: E402


def stats(name, samples):
    if not samples:
        print(f"  {name:18} -")
        return
    s = sorted(samples)
    print(f"  {name:18} mean {statistics.mean(s) * 1e3:7.2f} ms   "
          f"p50 {s[len(s) // 2] * 1e3:7.2f}   "
          f"p95 {s[int(len(s) * 0.95)] * 1e3:7.2f}   "
          f"max {s[-1] * 1e3:7.2f}")


def bench_pipeline(cfg, iters):
    cam = (__import__("capture").MockCamera(cfg.frame_width, cfg.frame_height)
           if cfg.backend == "mock"
           else __import__("capture").USBCamera(cfg.frame_width, cfg.frame_height,
                                                cfg.camera_device))
    detector = backends.make_detector(cfg)
    rec = None
    if cfg.recognition_enabled:
        rec = Recogniser(backends.make_recogniser(cfg), cfg.embedding_dim,
                         cfg.min_dynamic_range)

    t = {k: [] for k in ("capture", "letterbox", "detect", "decode",
                         "align", "embed", "total")}
    n_faces = 0

    print(f"warming up (first inference includes weight upload to the NPU)...")
    for _ in range(5):
        f = cam.frame()
        d, _ = scrfd.letterbox(f, cfg.detector_input)
        detector.infer(d, min_dynamic_range=cfg.min_dynamic_range)

    for _ in range(iters):
        t0 = time.perf_counter()
        frame = cam.frame()
        t1 = time.perf_counter()
        det_in, scale = scrfd.letterbox(frame, cfg.detector_input)
        t2 = time.perf_counter()
        out = detector.infer(det_in, min_dynamic_range=cfg.min_dynamic_range)
        t3 = time.perf_counter()
        dets = scrfd.decode(out, input_size=cfg.detector_input,
                            score_thr=cfg.det_score_thr, nms_thr=cfg.det_nms_thr)
        dets = [scrfd.to_frame_coords(d, scale) for d in dets]
        t4 = time.perf_counter()

        t["capture"].append(t1 - t0)
        t["letterbox"].append(t2 - t1)
        t["detect"].append(t3 - t2)
        t["decode"].append(t4 - t3)

        if rec is not None and dets and dets[0].kps is not None:
            n_faces += 1
            a0 = time.perf_counter()
            crop = align.align_face(frame, dets[0].kps, cfg.recog_input)
            a1 = time.perf_counter()
            if crop is not None:
                rec.embed(crop)
            a2 = time.perf_counter()
            t["align"].append(a1 - a0)
            t["embed"].append(a2 - a1)
        t["total"].append(time.perf_counter() - t0)

    print(f"\n{iters} iterations, backend={cfg.backend}, "
          f"detector={cfg.detector_variant}, recog_quant={cfg.recog_quant}")
    for k in ("capture", "letterbox", "detect", "decode", "align", "embed", "total"):
        stats(k, t[k])
    every = statistics.mean(t["total"])
    print(f"\n  sustainable rate for detect+track only: "
          f"{1.0 / (every - statistics.mean(t['embed'] or [0])):.1f} fps")
    print(f"  faces seen in {iters} frames: {n_faces}")
    print("\n  NOTE: this benchmark embeds on EVERY frame with a face, which "
          "the service does not do. In production an embedding fires once per "
          "new track plus one every reverify_s -- divide accordingly.")

    cam.close()
    detector.close()
    if rec is not None:
        rec.backend.close()


def bench_detectors(pairs, cfg, iters):
    frame = np.random.default_rng(0).integers(0, 255,
                                              (cfg.frame_height, cfg.frame_width, 3),
                                              dtype=np.uint8)
    det_in, _ = scrfd.letterbox(frame, cfg.detector_input)
    print(f"\ncomparing detectors ({iters} iters each):")
    for spec in pairs:
        label, path = spec.split("=", 1)
        be = backends.RKNNBackend(path, cfg.detector_core, name=label)
        for _ in range(5):
            be.infer(det_in, min_dynamic_range=0)
        samples = []
        for _ in range(iters):
            t0 = time.perf_counter()
            be.infer(det_in, min_dynamic_range=0)
            samples.append(time.perf_counter() - t0)
        stats(label, samples)
        be.close()
    print("\n  Latency is only half the comparison -- a cheaper detector that "
          "misses faces at 2 m is not cheaper. Pair this with a recall check "
          "on real frames from the hall.")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--iters", type=int, default=200)
    ap.add_argument("--stages", default="all")
    ap.add_argument("--compare-detectors", action="store_true")
    ap.add_argument("--rknn", action="append", default=[],
                    metavar="LABEL=PATH", help="repeatable, for --compare-detectors")
    args = ap.parse_args()

    cfg = Config()
    if args.compare_detectors:
        if not args.rknn:
            raise SystemExit("--compare-detectors needs at least one --rknn LABEL=PATH")
        bench_detectors(args.rknn, cfg, args.iters)
    else:
        bench_pipeline(cfg, args.iters)
    return 0


if __name__ == "__main__":
    sys.exit(main())
