"""5-point face alignment to the canonical ArcFace 112x112 layout.

ArcFace was trained on faces warped so that the eyes, nose tip and mouth
corners land on fixed pixel positions. Feeding it an unaligned crop is one of
the quieter ways to lose most of the model's accuracy: the embedding still
comes out, it just means less. So this stage is not optional.

Two deliberate choices:

1. **Similarity transform, not full affine.** A similarity transform has 4
   degrees of freedom (rotation, uniform scale, x/y translation). A full
   affine has 6 -- the extra two are shear and non-uniform scale, which
   *stretch the face*. Stretching changes the very geometry the recogniser
   measures, so 6-DOF alignment can make two photos of the same person match
   worse. 4 DOF cannot shear. That is the point.

2. **Umeyama implemented here, not imported.** scikit-image's
   `transform.SimilarityTransform` does exactly this, but pulling
   scikit-image onto an aarch64 board drags in scipy and a long build. The
   algorithm is ~25 lines. See Umeyama (1991), "Least-squares estimation of
   transformation parameters between two point patterns".
"""

import numpy as np

# Canonical 5-point destination for a 112x112 ArcFace crop, in
# (x, y) pixel coordinates: left eye, right eye, nose tip, left mouth
# corner, right mouth corner. These are the values InsightFace's
# `arcface_dst` uses; the recogniser's accuracy is defined against them, so
# they are constants, not parameters.
ARCFACE_DST_112 = np.array([
    [38.2946, 51.6963],   # left eye
    [73.5318, 51.5014],   # right eye
    [56.0252, 71.7366],   # nose tip
    [41.5493, 92.3655],   # left mouth corner
    [70.7299, 92.2041],   # right mouth corner
], dtype=np.float32)


def umeyama(src, dst, estimate_scale=True):
    """Least-squares similarity transform mapping src points onto dst.

    src, dst: (N, 2) arrays of corresponding points.
    Returns a (3, 3) homogeneous matrix T such that
        [x' y' 1]^T = T @ [x y 1]^T
    maps a src point to its estimated dst position.
    """
    src = np.asarray(src, dtype=np.float64)
    dst = np.asarray(dst, dtype=np.float64)
    num, dim = src.shape

    src_mean = src.mean(axis=0)
    dst_mean = dst.mean(axis=0)
    src_demean = src - src_mean
    dst_demean = dst - dst_mean

    # Cross-covariance of the two centred point sets.
    A = dst_demean.T @ src_demean / num

    # d flips the sign of the smallest singular direction when the optimal
    # orthogonal map would otherwise be a reflection. A reflection would
    # mirror the face, which is never the right answer here.
    d = np.ones((dim,), dtype=np.float64)
    if np.linalg.det(A) < 0:
        d[dim - 1] = -1

    T = np.eye(dim + 1, dtype=np.float64)
    U, S, Vt = np.linalg.svd(A)
    rank = np.linalg.matrix_rank(A)

    if rank == 0:
        return np.full((dim + 1, dim + 1), np.nan)
    if rank == dim - 1:
        # Degenerate case (all points collinear in one direction): the sign
        # of the rotation is ambiguous, resolve it by the determinants.
        if np.linalg.det(U) * np.linalg.det(Vt) > 0:
            T[:dim, :dim] = U @ Vt
        else:
            s = d[dim - 1]
            d[dim - 1] = -1
            T[:dim, :dim] = U @ np.diag(d) @ Vt
            d[dim - 1] = s
    else:
        T[:dim, :dim] = U @ np.diag(d) @ Vt

    if estimate_scale:
        # Uniform scale that best matches the two point spreads. Guard the
        # divide: a zero-variance src means all landmarks coincided, which
        # means the detection was junk.
        var = src_demean.var(axis=0).sum()
        scale = 1.0 if var < 1e-12 else (S @ d) / var
    else:
        scale = 1.0

    T[:dim, dim] = dst_mean - scale * (T[:dim, :dim] @ src_mean)
    T[:dim, :dim] *= scale
    return T


def pose_asymmetry_ratio(kps):
    """Horizontal eye-to-nose asymmetry from 5-point landmarks: ~1.0 for a
    frontal face, growing as the head turns toward profile (one eye-to-nose
    distance collapses toward zero while the other does not).

    Shared by two gates that both need "how far off-axis is this face"
    without a full pose model: enroll.py's one-time, strict check on a posed
    reference photo, and emotion_service.py's live, looser check that just
    skips spending an embedding on a frame where the visitor is looking away
    rather than rejecting anything. Same geometry, two thresholds for two
    different situations -- see MAX_POSE_RATIO in enroll.py and
    Config.max_pose_ratio.
    """
    left_eye, right_eye, nose = kps[0], kps[1], kps[2]
    dl = abs(nose[0] - left_eye[0])
    dr = abs(right_eye[0] - nose[0])
    lo, hi = sorted((dl, dr))
    return float(hi / max(lo, 1e-6))


def signed_yaw(kps):
    """Signed horizontal pose in [-1, 1]; 0 is frontal, sign indicates side.

    Shares exact eye/nose geometry with pose_asymmetry_ratio() so bucket
    selection and hard gating can never disagree.
    """
    left_eye, right_eye, nose = kps[0], kps[1], kps[2]
    dl = abs(nose[0] - left_eye[0])
    dr = abs(right_eye[0] - nose[0])
    return float((dr - dl) / max(dr + dl, 1e-6))


def estimate_norm(kps, image_size=112):
    """(2, 3) warp matrix taking a face's 5 landmarks to the canonical layout."""
    if image_size != 112:
        # ArcFace variants at other sizes scale the same canonical layout.
        dst = ARCFACE_DST_112 * (image_size / 112.0)
    else:
        dst = ARCFACE_DST_112
    return umeyama(np.asarray(kps, dtype=np.float32), dst)[:2, :]


def align_face(frame_rgb, kps, image_size=112):
    """Warp a face out of the full-resolution frame into a canonical crop.

    Returns uint8 HWC RGB, ready to hand straight to a backend -- see the
    uint8 contract in backends.py. Nothing here normalises.

    Note the crop is taken from the ORIGINAL frame, not from the letterboxed
    640x640 detector input: the detector input is downscaled, and resampling
    an already-downscaled image throws away detail the recogniser wants. The
    landmarks are mapped back to frame coordinates first (see scrfd.py).
    """
    import cv2

    M = estimate_norm(kps, image_size)
    if not np.isfinite(M).all():
        return None
    crop = cv2.warpAffine(frame_rgb, M, (image_size, image_size),
                          borderValue=0.0, flags=cv2.INTER_LINEAR)
    return np.ascontiguousarray(crop, dtype=np.uint8)
