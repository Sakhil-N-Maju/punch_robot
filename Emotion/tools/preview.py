#!/usr/bin/env python3
"""Watch what the face service sees, with names and scores drawn on.

    python3 tools/preview.py                 # default camera
    python3 tools/preview.py --camera 1
    python3 tools/preview.py --video clip.mp4
    python3 tools/preview.py --mirror         # selfie-style flip

Press q or Esc to quit.

WHY THIS EXISTS
---------------
`emotion_service.py` publishes labels, never pixels -- deliberately, and
that stays true. But a log line saying `track 5 resolved: Sakhil N Maju
(score=0.351)` cannot tell you the one thing you need to know, which is who
was actually standing there. This runs the identical pipeline with the
frame drawn on screen, so a wrong name is visible as a wrong name.

It is a DEBUG TOOL and runs instead of the service, not alongside it: only
one process can hold a camera device. Nothing here is on the robot's path.

WHAT IT DRAWS, AND WHY THE RAW SCORE IS ALWAYS SHOWN
----------------------------------------------------
Each face gets the verdict the robot would act on -- the latched, voted
identity from identity.py, which is the only thing a consumer may use --
plus, in smaller text, the *instantaneous* best match and its cosine even
when that falls below threshold.

That second line is the point. A visitor who scores 0.29 against a 0.31
threshold and a visitor who scores -0.05 are both "unknown" in the log and
are nothing alike: the first is a near miss worth investigating, the second
is a stranger. Seeing the raw number is how you tell a threshold that is
slightly too high from a gallery entry that is simply wrong.
"""

import argparse
import os
import sys
import time
from collections import deque

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import align       # noqa: E402
import backends    # noqa: E402
import guards      # noqa: E402
import scrfd       # noqa: E402
from config import Config           # noqa: E402
from gallery import Gallery         # noqa: E402
from identity import IdentityResolver  # noqa: E402
from recogniser import Recogniser   # noqa: E402
from tracker import IoUTracker      # noqa: E402

GREEN = (80, 220, 80)
AMBER = (60, 190, 240)
GREY = (170, 170, 170)
RED = (80, 80, 240)
WHITE = (245, 245, 245)


def open_source(args, cfg):
    """Camera or video file. Returns (cv2.VideoCapture, label)."""
    import cv2
    if args.video:
        cap = cv2.VideoCapture(args.video)
        if not cap.isOpened():
            sys.exit(f"could not open video {args.video}")
        return cap, os.path.basename(args.video)

    dev = args.camera if args.camera is not None else (
        int(cfg.camera_device) if str(cfg.camera_device).isdigit()
        else cfg.camera_device)
    cap = cv2.VideoCapture(dev)
    if not cap.isOpened() and os.name == "nt":
        # OpenCV defaults to MSMF on Windows, which fails on some webcams
        # where DirectShow works. capture.py does not do this fallback; if
        # you need it here, you will need it there too.
        print("MSMF could not open the camera; retrying with DirectShow")
        cap = cv2.VideoCapture(dev, cv2.CAP_DSHOW)
    if not cap.isOpened():
        sys.exit(f"could not open camera {dev}")
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, cfg.frame_width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, cfg.frame_height)
    try:
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    except Exception:
        pass
    return cap, f"camera {dev}"


def label_for(state, threshold):
    """(text, colour) for the verdict a consumer would act on."""
    if state is None:
        return "pending", AMBER
    if state.status == "known":
        return f"{state.name}  {state.score:.3f}", GREEN
    if state.status == "pending":
        return f"pending  ({len(state.votes)} votes)", AMBER
    return "unknown", GREY


def draw(frame, boxes, cfg, gal, fps, source):
    """Annotate in place.

    Everything scales with frame height: the same absolute font size that is
    readable on a 480p webcam is invisible on a 4K phone clip, and this tool
    gets pointed at both.
    """
    import cv2
    h, w = frame.shape[:2]
    s = max(1.0, h / 720.0)
    font = cv2.FONT_HERSHEY_SIMPLEX
    big, small = 0.6 * s, 0.46 * s
    thick = max(1, int(round(2 * s)))

    for b in boxes:
        x1, y1, x2, y2 = [int(v) for v in (b["x1"], b["y1"], b["x2"], b["y2"])]
        cv2.rectangle(frame, (x1, y1), (x2, y2), b["colour"], thick)

        # verdict, above the box
        (tw, th), _ = cv2.getTextSize(b["label"], font, big, thick)
        pad = int(8 * s)
        cv2.rectangle(frame, (x1, max(0, y1 - th - pad - 4)),
                      (x1 + tw + pad, y1), b["colour"], -1)
        cv2.putText(frame, b["label"], (x1 + pad // 2, max(int(th), y1 - pad // 2)),
                    font, big, (20, 20, 20), thick, cv2.LINE_AA)

        # diagnostics, below the box
        step = int(20 * s)
        for i, line in enumerate(b["detail"]):
            y = y2 + step + i * step
            if y > h - 4:
                break
            cv2.putText(frame, line, (x1, y), font, small, (20, 20, 20),
                        thick + 2, cv2.LINE_AA)      # dark halo for contrast
            cv2.putText(frame, line, (x1, y), font, small, WHITE,
                        max(1, thick - 1), cv2.LINE_AA)

    bar = (f"{source}  {w}x{h}  {fps:4.1f} fps   gallery {len(gal)}   "
           f"threshold {gal.threshold if gal.threshold is not None else 'NONE'}")
    bh = int(30 * s)
    cv2.rectangle(frame, (0, 0), (w, bh), (30, 30, 30), -1)
    cv2.putText(frame, bar, (int(8 * s), int(21 * s)), font, 0.5 * s,
                WHITE if gal.threshold is not None else RED,
                max(1, thick - 1), cv2.LINE_AA)
    return frame


def main():
    import cv2
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--camera", type=int, default=None)
    ap.add_argument("--video", help="run on a file instead of a camera")
    ap.add_argument("--mirror", action="store_true",
                    help="flip horizontally, so moving left looks like left")
    ap.add_argument("--save", help="write the annotated stream to this .mp4")
    ap.add_argument("--max-frames", type=int, default=0, help="stop after N frames")
    ap.add_argument("--console", action="store_true",
                    help="print a line per face instead of opening a window "
                         "(also the automatic fallback on a headless OpenCV "
                         "build, where cv2.imshow is not compiled in)")
    ap.add_argument("--always-embed", action="store_true",
                    help="compute a fresh embedding every frame for the "
                         "displayed score. The robot does NOT do this -- "
                         "identity.py embeds a track only while it is "
                         "undecided or due for re-verification, so without "
                         "this flag the displayed score freezes the moment a "
                         "track latches and stays frozen for reverify_s "
                         "seconds. Use it to measure how score varies with "
                         "distance; leave it off to see what the robot sees. "
                         "The verdict is unaffected either way.")
    ap.add_argument("--every", type=float, default=0.5,
                    help="seconds between console lines (default 0.5)")
    args = ap.parse_args()

    cfg = Config()
    if cfg.backend == "mock":
        sys.exit("preview needs a real backend; unset EMOTION_MOCK")

    cap, source = open_source(args, cfg)
    detector = backends.make_detector(cfg)
    rec = gal = resolver = None
    if cfg.recognition_enabled:
        from emotion_service import model_fingerprint
        rec = Recogniser(backends.make_recogniser(cfg), cfg.embedding_dim,
                         cfg.min_dynamic_range)
        gal = Gallery(cfg.gallery_path, model_fingerprint(cfg),
                      threshold=cfg.match_threshold, margin=cfg.match_margin)
        resolver = IdentityResolver(cfg, gal)
        if gal.threshold is None:
            print("NOTE: no calibrated threshold -- every face will read "
                  "'unknown' no matter who it is. Run calibrate_threshold.py.")

    tracker = IoUTracker(cfg.track_iou_thr, cfg.track_max_missed)
    collapse = guards.EmbeddingCollapseDetector(cfg.collapse_cos_thr)
    recent = deque(maxlen=20)
    writer = None
    raw_score = {}          # track id -> (name, cosine) most recently computed
    n = 0
    console = args.console
    t_start = last_print = time.monotonic()
    if console:
        print("console mode -- Ctrl+C to stop\n")

    try:
        while True:
            t0 = time.monotonic()
            ok, bgr = cap.read()
            if not ok:
                break
            if args.mirror:
                bgr = cv2.flip(bgr, 1)
            frame = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)

            det_in, scale = scrfd.letterbox(frame, cfg.detector_input)
            dets = scrfd.decode(
                detector.infer(det_in, min_dynamic_range=cfg.min_dynamic_range),
                input_size=cfg.detector_input, score_thr=cfg.det_score_thr,
                nms_thr=cfg.det_nms_thr)
            dets = [scrfd.to_frame_coords(d, scale) for d in dets]
            dets = [d for d in dets if d.width >= cfg.min_face_px]
            tracks, _new = tracker.update(dets)

            if resolver is not None:
                gal.maybe_reload()
                scheduled = {t.id for t in resolver.select_for_embedding(tracks)}
                # With --always-embed the diagnostic score is refreshed for
                # every visible track, but ONLY tracks the resolver actually
                # scheduled are fed to observe(). The verdict therefore stays
                # bit-for-bit what the service would produce; only the number
                # on screen is more current than the robot's own.
                wanted = ([t for t in tracks if t.missed == 0]
                          if args.always_embed
                          else [t for t in tracks if t.id in scheduled])
                for t in wanted:
                    if t.det.kps is None:
                        continue
                    if align.pose_asymmetry_ratio(t.det.kps) > cfg.max_pose_ratio:
                        continue
                    crop = align.align_face(frame, t.det.kps, cfg.recog_input)
                    if crop is None:
                        continue
                    try:
                        emb = rec.embed_with_flip(crop)
                    except guards.GuardError:
                        continue
                    # The raw nearest neighbour, threshold ignored -- this is
                    # the number that distinguishes a near miss from a
                    # stranger, and gallery.match() deliberately hides it.
                    if len(gal):
                        sims = gal.matrix @ emb
                        i = int(np.argmax(sims))
                        raw_score[t.id] = (gal.names[i], float(sims[i]),
                                           time.monotonic())
                    if t.id not in scheduled:
                        continue
                    if not collapse.observe(t.id, emb):
                        continue
                    resolver.observe(t.id, gal.match(emb))
                resolver.prune([t.id for t in tracker.tracks])
                for tid in [k for k in raw_score if k not in
                            {t.id for t in tracker.tracks}]:
                    del raw_score[tid]

            boxes = []
            for t in tracks:
                if t.missed:
                    continue
                st = resolver.state(t.id) if resolver else None
                text, colour = (label_for(st, gal.threshold if gal else None)
                                if resolver else ("recognition off", GREY))
                detail = [f"track {t.id}   {t.det.width:.0f} px"]
                if t.det.kps is not None:
                    detail[0] += f"   pose {align.pose_asymmetry_ratio(t.det.kps):.2f}"
                if t.id in raw_score:
                    nm, sc, when = raw_score[t.id]
                    age = time.monotonic() - when
                    # Flag a stale reading rather than letting it masquerade
                    # as live. A frozen score next to a changing face size is
                    # how you convince yourself distance does not matter.
                    stamp = "" if age < 0.4 else f"  [{age:.0f}s old]"
                    detail.append(f"nearest: {nm} {sc:+.3f}{stamp}")
                boxes.append(dict(x1=t.det.x1, y1=t.det.y1, x2=t.det.x2,
                                  y2=t.det.y2, label=text, colour=colour,
                                  detail=detail))

            recent.append(time.monotonic() - t0)
            fps = 1.0 / max(sum(recent) / len(recent), 1e-6)
            out = draw(bgr, boxes, cfg, gal if gal else [], fps, source)

            if args.save:
                if writer is None:
                    writer = cv2.VideoWriter(
                        args.save, cv2.VideoWriter_fourcc(*"mp4v"), 12,
                        (out.shape[1], out.shape[0]))
                writer.write(out)

            if not args.max_frames:
                if not console:
                    try:
                        cv2.imshow("punch preview  --  q to quit", out)
                        if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                            break
                    except cv2.error as exc:
                        # Headless OpenCV build: highgui was not compiled in.
                        # Falling back beats dying, because the numbers are
                        # the useful part and they do not need a window.
                        console = True
                        print(f"\ncv2.imshow unavailable ({str(exc).strip()[:60]}...)"
                              f"\nfalling back to console output. To get the "
                              f"window back:\n"
                              f"  pip uninstall -y opencv-python-headless\n"
                              f"  pip install --force-reinstall opencv-python\n"
                              f"Ctrl+C to stop.\n")
                if console and (time.monotonic() - last_print) >= args.every:
                    last_print = time.monotonic()
                    if not boxes:
                        print(f"t+{time.monotonic() - t_start:6.1f}s  (no face)")
                    for b in boxes:
                        print(f"t+{time.monotonic() - t_start:6.1f}s  "
                              f"{b['detail'][0]}"
                              + (f"   {b['detail'][1]}" if len(b['detail']) > 1 else "")
                              + f"   -> {b['label']}")
            n += 1
            if args.max_frames and n >= args.max_frames:
                break
    finally:
        cap.release()
        if writer is not None:
            writer.release()
        detector.close()
        if rec is not None:
            rec.backend.close()
        try:
            cv2.destroyAllWindows()
        except Exception:
            pass
    print(f"{n} frames")


if __name__ == "__main__":
    main()
