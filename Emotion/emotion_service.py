#!/usr/bin/env python3
"""Face service -- capture -> detect -> track -> (occasionally) recognise ->
debounced signal -> publish.

Runs on AXON (the project's primary board -- see
Architecture/ARCHITECTURE.md). AXON's NPU uses the RKNN toolchain
(RKNNLite), not Hailo.

SCOPE
  Detection + tracking + gaze, every frame. One-shot face recognition, only
  when a new track appears or a latched track is due for re-verification.
  No emotion classification (dropped 2026-08-17).

OUTPUT (v3 payload -- see publisher.py)
  face_detected: true/false
  position:      "left" | "center" | "right" | null
  gaze:          {"x": -1..1, "y": -1..1} | null   -- eye-tracking target
  track_id:      int | null
  identity:      {"status": "known"|"unknown"|"pending"|"disabled"|"unavailable",
                  "name": str|null, "score": float}

Consumers must only ever use a name when status == "known". Every ambiguity
upstream resolves to "unknown" on purpose (see gallery.py).

PRIVACY POSTURE (changed 2026-08-19 -- see README "Consent policy")
  1. Recognition is consent-gated enrolment only. Nobody is enrolled by
     walking past; enrolment is a deliberate offline act with a recorded
     consent entry. Visitors who are not enrolled are "unknown" forever and
     nothing about them is retained past the frame.
  2. No persistent imagery. Frames and crops are process-memory numpy arrays.
     The only things written are a JSON label snapshot on tmpfs and, for
     enrolled people only, a 512-float embedding in the gallery file.
  3. Fully on-device. RKNNLite on AXON's local NPU; no network calls out.
  4. Transparency. `analyzing` is in every payload so the UI can show a
     camera-active indicator.

Usage:
  python3 emotion_service.py                     # real hardware (RKNN)
  EMOTION_BACKEND=onnx python3 emotion_service.py  # off-board, ONNX on CPU
  python3 emotion_service.py --mock              # mock camera+models, real ZMQ
  python3 emotion_service.py --no-recognition    # detection only
"""

import argparse
import logging
import os
import signal
import sys
import time

import align
import backends
import guards
import scrfd
import sdnotify
from config import Config
from gallery import Gallery, Match
from identity import IdentityResolver
from publisher import EmotionPublisher
from recogniser import Recogniser
from smoothing import FaceTrigger
from tracker import IoUTracker

log = logging.getLogger("face_service")

UNAVAILABLE = {"status": "unavailable", "name": None, "score": 0.0}
NO_FACE = {"status": "pending", "name": None, "score": 0.0}


def model_fingerprint(cfg):
    """Identifies which recogniser produced an embedding. Embeddings from
    different models are not comparable, so the gallery records this and
    complains on mismatch."""
    return {"recogniser": os.path.basename(
                cfg.recogniser_rknn if cfg.backend == "rknn" else cfg.recogniser_onnx),
            "quant": cfg.recog_quant if cfg.backend == "rknn" else "fp32-onnx",
            "dim": cfg.embedding_dim,
            "backend": cfg.backend}


def build_camera(cfg):
    if cfg.backend == "mock":
        from capture import MockCamera
        return MockCamera(cfg.frame_width, cfg.frame_height)
    from capture import USBCamera
    return USBCamera(cfg.frame_width, cfg.frame_height, cfg.camera_device)


def build_recognition(cfg):
    """Returns (recogniser, gallery) or (None, None).

    A missing/broken recogniser is logged as an ERROR and the service
    continues detection-only with identity.status == "unavailable". That is
    a loud failure, not a silent degradation: consumers can see the
    difference between "we looked and it is a stranger" (unknown) and "we
    could not look" (unavailable), which matters because only one of those
    should suppress a name-based greeting quietly.
    """
    if not cfg.recognition_enabled:
        return None, None
    try:
        rec = Recogniser(backends.make_recogniser(cfg), cfg.embedding_dim,
                         cfg.min_dynamic_range)
        gal = Gallery(cfg.gallery_path, model_fingerprint(cfg),
                      threshold=cfg.match_threshold, margin=cfg.match_margin)
        if len(gal) == 0:
            log.warning("recognition is on but the gallery is empty (%s) -- "
                        "everyone will be 'unknown'. Enrol with enroll.py.",
                        cfg.gallery_path)
        else:
            log.info("gallery: %d enrolled, threshold=%s", len(gal), gal.threshold)
        return rec, gal
    except Exception as exc:  # noqa: BLE001 -- deliberately broad, then loud
        log.error("recognition unavailable: %s. Continuing with detection only; "
                  "identity.status will be 'unavailable'.", exc)
        return None, None


def run(cfg):
    cam = build_camera(cfg)
    detector = backends.make_detector(cfg)
    recogniser, gallery = build_recognition(cfg)

    tracker = IoUTracker(cfg.track_iou_thr, cfg.track_max_missed)
    resolver = IdentityResolver(cfg, gallery) if gallery is not None else None
    collapse = guards.EmbeddingCollapseDetector(cfg.collapse_cos_thr)
    trigger = FaceTrigger(cfg)
    pub = EmotionPublisher(cfg)
    thermal = guards.ThermalGuard(cfg.thermal_zone, cfg.thermal_warn_c, cfg.thermal_max_c)

    period = 1.0 / cfg.target_fps
    stop = {"flag": False}

    def _sig(*_):
        stop["flag"] = True
    signal.signal(signal.SIGTERM, _sig)
    signal.signal(signal.SIGINT, _sig)

    log.info("face service up: backend=%s detector=%s recognition=%s "
             "publishing on %s", cfg.backend, cfg.detector_variant,
             "on" if resolver else "off", cfg.zmq_bind)

    # Tell systemd startup is done (Type=notify) and start petting the
    # watchdog. Both are no-ops off-board / outside systemd -- see
    # sdnotify.py.
    sdnotify.ready()
    sdnotify.status("running")
    last_watchdog = 0.0

    slow_frames = 0
    try:
        while not stop["flag"]:
            t0 = time.monotonic()
            frame = cam.frame()

            # --- detect (every frame) ---
            det_in, scale = scrfd.letterbox(frame, cfg.detector_input)
            try:
                outputs = detector.infer(det_in, min_dynamic_range=cfg.min_dynamic_range)
            except guards.GuardError as exc:
                log.warning("detector frame rejected by guard: %s", exc)
                pub.publish(
                    {"face_detected": False, "position": None, "gaze": None},
                    analyzing=True,
                    identity=NO_FACE if resolver else UNAVAILABLE,
                )
                time.sleep(max(0.0, period * thermal.period_multiplier()))
                continue
            dets = scrfd.decode(outputs,
                                input_size=cfg.detector_input,
                                score_thr=cfg.det_score_thr,
                                nms_thr=cfg.det_nms_thr)
            # Map back to full-frame coords before anything else uses them, so
            # tracking, gaze and alignment all live in one coordinate space.
            dets = [scrfd.to_frame_coords(d, scale) for d in dets]
            dets = [d for d in dets if d.width >= cfg.min_face_px]

            # --- track (every frame) ---
            tracks, _new = tracker.update(dets)
            primary = tracker.primary(cfg.min_face_px)

            # --- recognise (rarely) ---
            if resolver is not None:
                gallery.maybe_reload()
                for t in resolver.select_for_embedding(tracks):
                    match = embed_and_match(frame, t, recogniser, gallery,
                                            collapse, cfg)
                    if match is not None:
                        resolver.observe(t.id, match)
                resolver.prune([t.id for t in tracker.tracks])

            # --- publish ---
            face = primary.det if primary else None
            state = trigger.update(face, cfg.frame_width, cfg.frame_height)
            if not state["face_detected"]:
                identity, track_id = (NO_FACE if resolver else UNAVAILABLE), None
            elif resolver is None:
                identity, track_id = UNAVAILABLE, (primary.id if primary else None)
            else:
                track_id = primary.id if primary else None
                identity = resolver.payload_for(track_id) if track_id else NO_FACE
            pub.publish(state, analyzing=True, identity=identity, track_id=track_id)

            elapsed = time.monotonic() - t0
            if elapsed > period * 1.5:
                slow_frames += 1
                if slow_frames % 50 == 1:
                    log.warning("frame took %.0f ms (budget %.0f ms) -- "
                                "run tools/benchmark.py to find the stage",
                                elapsed * 1e3, period * 1e3)

            # A live frame was captured, processed and published -- that is
            # what "alive" means here, so pet the watchdog now rather than
            # on a fixed timer that would keep ticking even if cam.frame()
            # were hung. No-op unless running under systemd (sdnotify.py).
            if t0 - last_watchdog >= cfg.watchdog_interval_s:
                sdnotify.watchdog()
                last_watchdog = t0

            target_period = period * thermal.period_multiplier()
            time.sleep(max(0.0, target_period - elapsed))
    finally:
        # tell consumers we're gone rather than leaving a stale "detected"
        pub.publish({"face_detected": False, "position": None, "gaze": None},
                    analyzing=False, identity=UNAVAILABLE, force=True)
        sdnotify.stopping()
        pub.close()
        cam.close()
        detector.close()
        if recogniser is not None:
            recogniser.backend.close()
        log.info("face service stopped")


def embed_and_match(frame, track, recogniser, gallery, collapse, cfg):
    """Align, embed and match one tracked face. Returns a Match or None.

    Returning None means "no usable evidence this frame" (no landmarks, bad
    warp, face turned away) -- the vote window is not advanced, so a face
    that is briefly un-alignable or off-axis does not get voted 'unknown'
    for it; the next frame gets another chance for free.
    """
    if track.det.kps is None:
        return None
    if align.pose_asymmetry_ratio(track.det.kps) > cfg.max_pose_ratio:
        # Visitor is looking away from the camera right now. Spending an
        # embedding on a near-profile view wastes the one-shot reference's
        # accuracy for no reason when the vote window can simply wait for a
        # more frontal frame -- see Config.max_pose_ratio.
        return None
    crop = align.align_face(frame, track.det.kps, cfg.recog_input)
    if crop is None:
        return None
    try:
        emb = recogniser.embed_with_flip(crop)
    except guards.GuardError as exc:
        log.error("recogniser input guard tripped for track %s: %s", track.id, exc)
        return None
    if not collapse.observe(track.id, emb):
        # The recogniser has collapsed; every match from here is noise.
        return Match("unknown", None, 0.0, 0.0, "recogniser collapse detected")
    return gallery.match(emb)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mock", action="store_true", help="mock camera + models")
    ap.add_argument("--no-recognition", action="store_true",
                    help="detection/tracking/gaze only, no identity")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()
    if args.mock:
        os.environ["EMOTION_MOCK"] = "1"
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s %(message)s")
    try:
        cfg = Config()
        # Set on the object: Config read the environment when it was imported,
        # so setting a variable here would be too late to have any effect.
        if args.no_recognition:
            cfg.recognition_enabled = False
        run(cfg)
    except Exception:
        # A clean, logged exit (with traceback, through logging so it carries
        # a timestamp like everything else) rather than a bare interpreter
        # traceback on stderr. Exit code 1 still triggers
        # Restart=on-failure in emotion.service either way; this just makes
        # `journalctl -u emotion` readable when it happens.
        log.exception("face service exiting after an unhandled error")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
