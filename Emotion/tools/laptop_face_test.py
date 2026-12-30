#!/usr/bin/env python3
"""Laptop live test of face recognition. Double-click
Emotion/start_face_test.bat.

Uses the CPU (onnx) backend and the models in Emotion/models. If the laptop's
enrolled gallery (punch_local/gallery.json, beside the repo) exists, it goes
straight to the preview with that gallery and its saved threshold, and writes
nothing. Otherwise it enrols one person from the webcam into a test gallery:
frames stay in memory, and the threshold there is a TEST value, not
calibrated. Never copy that test gallery to the robot.
"""

import argparse
import datetime as _dt
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EMO = HERE.parent
ENROLLED = EMO.parent.parent / "punch_local" / "gallery.json"
TEST_GALLERY = Path.home() / "punch_models" / "face_test" / "test_gallery.json"
GALLERY = ENROLLED if ENROLLED.exists() else TEST_GALLERY

# Must be set before config is imported: Config reads them at import time.
os.environ.pop("EMOTION_MOCK", None)
os.environ["EMOTION_BACKEND"] = "onnx"
os.environ["EMOTION_DETECTOR_ONNX"] = str(EMO / "models" / "det_500m.onnx")
os.environ["EMOTION_RECOGNISER_ONNX"] = str(EMO / "models" / "w600k_mbf.onnx")
os.environ["EMOTION_GALLERY_PATH"] = str(GALLERY)
if GALLERY == TEST_GALLERY:
    os.environ.setdefault("EMOTION_MATCH_THRESHOLD", "0.40")
sys.path[:0] = [str(EMO), str(HERE)]

import numpy as np  # noqa: E402

import align        # noqa: E402
import backends     # noqa: E402
import enroll       # noqa: E402
import guards       # noqa: E402
import preview      # noqa: E402
from config import Config              # noqa: E402
from emotion_service import model_fingerprint  # noqa: E402
from gallery import Gallery            # noqa: E402
from recogniser import Recogniser      # noqa: E402

POSES = ["look straight at the camera", "turn your head slightly left",
         "turn your head slightly right", "look straight, a bit closer",
         "look straight and smile"]


def check_frame(frame, detector, cfg):
    """The same quality gates enroll.py applies, on an in-memory frame."""
    det, _, _ = enroll.detect_single_face(frame, detector, cfg)
    enroll.check_size(det)
    enroll.check_pose(det.kps)
    crop = align.align_face(frame, det.kps, cfg.recog_input)
    if crop is None:
        raise enroll.QualityError("alignment failed")
    enroll.check_blur(crop)
    enroll.check_exposure(crop)
    return crop


def enrol(cfg, camera, gal):
    import cv2
    print("\nEnrol one person: yourself, or someone beside you who agrees.")
    name = input("Name of the person at the camera: ").strip()
    if not name:
        sys.exit("no name given")
    if input(f"Does {name} agree to be recognised in this test? (yes/no): "
             ).strip().lower() not in ("y", "yes"):
        sys.exit("nothing enrolled")

    detector = backends.make_detector(cfg)
    rec = Recogniser(backends.make_recogniser(cfg), cfg.embedding_dim,
                     cfg.min_dynamic_range)
    cap, _ = preview.open_source(argparse.Namespace(video=None, camera=camera), cfg)
    title = "enrol -- SPACE to capture, q to quit"
    shots, message = [], ""
    try:
        while len(shots) < len(POSES):
            ok, bgr = cap.read()
            if not ok:
                sys.exit("camera read failed. Close other apps using the camera.")
            view = cv2.flip(bgr, 1)
            for i, (text, colour) in enumerate([
                    (f"{len(shots) + 1}/{len(POSES)}: {POSES[len(shots)]}", (255, 255, 255)),
                    (message[:70], (60, 190, 240))]):
                for c, t in (((0, 0, 0), 4), (colour, 1)):
                    cv2.putText(view, text, (10, 28 + 26 * i),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.6, c, t, cv2.LINE_AA)
            cv2.imshow(title, view)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                sys.exit("cancelled, nothing enrolled")
            if key != ord(" "):
                continue
            try:
                crop = check_frame(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), detector, cfg)
            except enroll.QualityError as exc:
                message = str(exc)
                print("  not taken:", exc)
                continue
            shots.append(rec.embed_with_flip(crop))
            message = "captured"
            print(f"  captured {len(shots)}/{len(POSES)}")
    finally:
        cap.release()
        cv2.destroyAllWindows()

    emb = guards.l2_normalise(np.mean(np.stack(shots), axis=0))
    now = _dt.datetime.now().astimezone().isoformat(timespec="seconds")
    gal.add(name, emb, {"granted_by": name, "recorded_at": now,
                        "note": "laptop live test"},
            meta={"enrolled_at": now}, replace=True)
    print(f"enrolled {name}")
    detector.close()
    rec.backend.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--camera", type=int, default=0)
    ap.add_argument("--forget-all", action="store_true", help="delete the test gallery")
    args = ap.parse_args()

    if args.forget_all:
        TEST_GALLERY.unlink(missing_ok=True)
        print("test gallery deleted")
        return

    cfg = Config()
    gal = Gallery(cfg.gallery_path, model_fingerprint(cfg),
                  threshold=cfg.match_threshold, margin=cfg.match_margin)
    print(f"\nGallery: {cfg.gallery_path}  ({len(gal.names)} enrolled)")
    if GALLERY == ENROLLED:
        print(", ".join(gal.names))
    elif not gal.names or input(
            f"\nAlready enrolled: {', '.join(gal.names)}. Add someone? (y/N): "
            ).strip().lower() in ("y", "yes"):
        enrol(cfg, args.camera, gal)

    print(f"\nLive view. Threshold {gal.threshold:.3f}. Press q to quit.")
    sys.argv = ["preview", "--camera", str(args.camera), "--mirror", "--always-embed"]
    preview.main()


if __name__ == "__main__":
    main()
