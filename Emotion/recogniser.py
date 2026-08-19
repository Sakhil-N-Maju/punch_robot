"""ArcFace embedding stage (w600k_r50).

One-shot learning, stated precisely: we never fine-tune anything. The model
is a fixed function that maps a face image onto the unit hypersphere such
that the same person lands close together and different people land far
apart. "Enrolling" someone is just storing one point on that sphere.
Recognising them is a dot product. That is why a single reference photo is
enough, and why there is no training step anywhere in this module.

Everything here takes and returns the uint8 contract (backends.py): aligned
112x112 RGB uint8 in, L2-normalised float32 512-vector out.
"""

import logging

import numpy as np

import guards

log = logging.getLogger("recogniser")


class Recogniser:
    def __init__(self, backend, dim=512, min_dynamic_range=16):
        self.backend = backend
        self.dim = dim
        self.min_dynamic_range = min_dynamic_range

    def embed(self, aligned_uint8):
        """Embed one aligned 112x112 crop. Returns (512,) float32, unit norm."""
        outputs = self.backend.infer(aligned_uint8,
                                     min_dynamic_range=self.min_dynamic_range)
        vec = np.asarray(outputs[0]).reshape(-1)
        if vec.size != self.dim:
            raise RuntimeError(
                f"recogniser returned {vec.size} values, expected {self.dim}. "
                f"Wrong model file, or the .rknn was built from a different "
                f"ONNX than the one this config names.")
        return guards.l2_normalise(vec)

    def embed_with_flip(self, aligned_uint8):
        """Embed the crop and its mirror, average, re-normalise.

        Standard test-time augmentation for face recognition, and it matters
        most exactly where we are weakest: a single reference photo. Averaging
        the two views cancels some of the left/right lighting and pose
        asymmetry that a one-shot reference cannot average out over multiple
        images. Costs one extra forward pass, which is fine because enrolment
        happens once, offline.

        The mirror is a horizontal flip of the *aligned* crop, so the
        canonical landmark layout is preserved (mirrored, but consistently).
        """
        a = self.embed(aligned_uint8)
        b = self.embed(np.ascontiguousarray(aligned_uint8[:, ::-1]))
        return guards.l2_normalise(a + b)
