"""Unit tests for Umeyama similarity alignment (no hardware needed).

The reference values these check against are InsightFace's canonical
`arcface_dst` 5-point layout for a 112x112 crop -- the same constants the
w600k_r50 model was trained with. If alignment drifts from them the
recogniser still returns embeddings, just worse ones, so this is exactly the
kind of thing that needs a test rather than an eyeball.
"""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import align  # noqa: E402


def apply(M, pts):
    """Apply a (2,3) or (3,3) matrix to (N,2) points."""
    M = np.asarray(M)[:2]
    pts = np.asarray(pts, dtype=np.float64)
    return pts @ M[:, :2].T + M[:, 2]


def test_identity_when_src_equals_dst():
    T = align.umeyama(align.ARCFACE_DST_112, align.ARCFACE_DST_112)
    assert np.allclose(T, np.eye(3), atol=1e-6), T


def test_canonical_points_map_to_reference_values():
    """estimate_norm on the reference layout must be a no-op, and applying it
    to any input must land that input on the reference layout."""
    M = align.estimate_norm(align.ARCFACE_DST_112, 112)
    assert np.allclose(M, np.array([[1, 0, 0], [0, 1, 0]], float), atol=1e-6)

    # A plausible face somewhere else in the frame: rotated 20 deg, scaled
    # 2.3x, translated. Alignment must bring it back onto the exact reference
    # coordinates -- that is the whole contract with the recogniser.
    th = np.deg2rad(20.0)
    R = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]])
    src = align.ARCFACE_DST_112 @ (2.3 * R).T + np.array([310.0, 190.0])

    M = align.estimate_norm(src, 112)
    landed = apply(M, src)
    assert np.allclose(landed, align.ARCFACE_DST_112, atol=1e-4), landed


def test_transform_is_similarity_not_affine():
    """4 DOF, not 6: the linear part must be a uniform scale times a rotation,
    so A @ A.T == s^2 * I. A full affine fit would allow shear here, which
    stretches the face and changes the geometry the recogniser measures."""
    rng = np.random.default_rng(3)
    src = align.ARCFACE_DST_112 + rng.normal(0, 4.0, (5, 2))
    M = align.estimate_norm(src, 112)
    A = np.asarray(M)[:, :2]
    AAt = A @ A.T
    s2 = AAt[0, 0]
    assert np.allclose(AAt, s2 * np.eye(2), atol=1e-6), AAt


def test_no_reflection():
    """The fit must never mirror the face, even for noisy landmarks."""
    rng = np.random.default_rng(7)
    for _ in range(20):
        src = align.ARCFACE_DST_112 + rng.normal(0, 6.0, (5, 2))
        A = np.asarray(align.estimate_norm(src, 112))[:, :2]
        assert np.linalg.det(A) > 0


def test_scaling_to_other_crop_size():
    M = align.estimate_norm(align.ARCFACE_DST_112, 224)
    landed = apply(M, align.ARCFACE_DST_112)
    assert np.allclose(landed, align.ARCFACE_DST_112 * 2.0, atol=1e-4)


def test_degenerate_landmarks_do_not_crash():
    """All five points identical: variance is zero. Must return something
    finite-or-nan rather than dividing by zero and poisoning the crop."""
    src = np.tile(np.array([50.0, 50.0]), (5, 1))
    M = align.estimate_norm(src, 112)
    assert M.shape == (2, 3)


def test_align_face_returns_uint8_crop():
    img = (np.mgrid[:480, :640][0] % 255).astype(np.uint8)
    frame = np.stack([img] * 3, axis=-1)
    kps = align.ARCFACE_DST_112 * 2.0 + np.array([200.0, 150.0])
    crop = align.align_face(frame, kps, 112)
    assert crop.shape == (112, 112, 3)
    assert crop.dtype == np.uint8


def test_pose_ratio_is_near_one_for_a_frontal_face():
    """The canonical ArcFace layout IS a frontal face by construction --
    left/right eye-to-nose distances should be close to equal."""
    ratio = align.pose_asymmetry_ratio(align.ARCFACE_DST_112)
    assert 0.8 < ratio < 1.25, ratio


def test_pose_ratio_grows_as_the_nose_moves_toward_one_eye():
    """Shared geometry behind enroll.py's MAX_POSE_RATIO gate and
    emotion_service.py's live Config.max_pose_ratio gate: as a face turns
    toward profile, the nose visually approaches the near eye and the ratio
    of far/near eye-to-nose distance grows well past 1."""
    kps = align.ARCFACE_DST_112.copy()
    left_eye_x = kps[0, 0]
    nose_idx = 2
    frontal = align.pose_asymmetry_ratio(kps)
    kps[nose_idx, 0] = left_eye_x + 2.0  # nose dragged almost onto the left eye
    profile = align.pose_asymmetry_ratio(kps)
    assert profile > frontal * 3


def test_pose_ratio_is_symmetric_left_right():
    """Turning the same amount either direction must read as the same
    asymmetry -- the gate must not have a preferred side."""
    kps = align.ARCFACE_DST_112.copy()
    left = kps.copy()
    left[2, 0] = kps[0, 0] + 3.0
    right = kps.copy()
    right[2, 0] = kps[1, 0] - 3.0
    assert abs(align.pose_asymmetry_ratio(left) - align.pose_asymmetry_ratio(right)) < 1e-6


def test_signed_yaw_tracks_left_right_symmetry():
    kps = align.ARCFACE_DST_112.copy()
    assert abs(align.signed_yaw(kps)) < 0.05
    left = kps.copy()
    left[2, 0] = kps[0, 0] + 3.0
    right = kps.copy()
    right[2, 0] = kps[1, 0] - 3.0
    assert align.signed_yaw(left) > 0.5
    assert align.signed_yaw(right) < -0.5
    assert abs(abs(align.signed_yaw(left)) - abs(align.signed_yaw(right))) < 1e-5


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"ok  {name}")
    print("all align tests passed")
