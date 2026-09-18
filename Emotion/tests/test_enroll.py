"""Unit tests for enroll.py's pieces that don't need real photos or a
detector -- the pose gate's delegation to align.py's shared geometry, and
that it still actually rejects a profile.

Full multi-photo enrolment (assess() -> average -> gallery.add()) is
exercised end-to-end against the mock backend in manual testing (see
notes.md, 2026-08-25 entry) rather than here: it needs real decodable JPEG
bytes for cv2.imread to do anything meaningful, which is the kind of fixture
this hardware-free suite deliberately avoids building.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np      # noqa: E402

import align            # noqa: E402
import scrfd            # noqa: E402
from enroll import (check_pose, select_subject, QualityError,  # noqa: E402
                    MAX_POSE_RATIO, MAX_OTHER_FACE_RATIO)


def _face(width, kps=True, x=0.0):
    """A Detection of a given width, with or without landmarks."""
    return scrfd.Detection(x, 0.0, x + width, width, 0.9,
                           align.ARCFACE_DST_112.copy() if kps else None)


def test_check_pose_delegates_to_shared_align_geometry():
    """enroll.py's gate and emotion_service.py's live gate must measure pose
    the same way -- this pins check_pose to align.pose_asymmetry_ratio
    rather than a second, driftable copy of the same three lines."""
    frontal = align.ARCFACE_DST_112
    ratio = check_pose(frontal)
    assert abs(ratio - align.pose_asymmetry_ratio(frontal)) < 1e-9


def test_check_pose_accepts_a_frontal_face():
    check_pose(align.ARCFACE_DST_112)  # must not raise


def test_check_pose_rejects_a_near_profile():
    kps = align.ARCFACE_DST_112.copy()
    left_eye_x = kps[0, 0]
    kps[2, 0] = left_eye_x + 1.0  # nose dragged almost onto the left eye
    assert align.pose_asymmetry_ratio(kps) > MAX_POSE_RATIO
    try:
        check_pose(kps)
        raise AssertionError("expected QualityError for a near-profile face")
    except QualityError:
        pass


def test_select_subject_takes_the_largest_face():
    big, small = _face(600), _face(120, x=800)
    subject, n, other = select_subject([small, big])
    assert subject is big
    assert n == 2 and other == 120


def test_background_portrait_is_reported_not_rejected():
    """The Principal's clip: subject ~626 px, a framed photo on the wall
    ~285 px. Ratio 0.46, comfortably under the limit -- it must enrol, and
    the extra face must still be recorded in the report."""
    subject, n, other = select_subject([_face(626), _face(285, x=900)])
    assert subject.width == 626
    assert n == 2 and other == 285
    assert other < MAX_OTHER_FACE_RATIO * 626


def test_two_similar_faces_are_rejected():
    """A real group photo: 'largest wins' is a coin toss, so refuse."""
    try:
        select_subject([_face(400), _face(380, x=500)])
        raise AssertionError("expected QualityError for two similar faces")
    except QualityError as exc:
        assert "similar size" in str(exc)


def test_single_face_reports_no_other():
    subject, n, other = select_subject([_face(300)])
    assert subject.width == 300 and n == 1 and other == 0.0


def test_no_faces_rejected():
    try:
        select_subject([])
        raise AssertionError("expected QualityError when nothing was found")
    except QualityError as exc:
        assert "no face found" in str(exc)


def test_subject_without_landmarks_rejected():
    """Alignment needs 5 points; a *_bnkps-less model must fail loudly
    rather than silently enrol an unaligned crop."""
    try:
        select_subject([_face(400, kps=False)])
        raise AssertionError("expected QualityError for missing landmarks")
    except QualityError as exc:
        assert "landmarks" in str(exc)


def test_landmark_check_applies_to_the_subject_not_a_bystander():
    """The bystander having no landmarks is irrelevant -- only the face
    actually being enrolled needs them."""
    subject, _n, _other = select_subject([_face(600), _face(100, kps=False, x=800)])
    assert subject.width == 600


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"ok  {name}")
    print("all enroll tests passed")
