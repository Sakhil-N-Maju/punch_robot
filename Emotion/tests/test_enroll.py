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

import align            # noqa: E402
from enroll import check_pose, QualityError, MAX_POSE_RATIO  # noqa: E402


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


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"ok  {name}")
    print("all enroll tests passed")
