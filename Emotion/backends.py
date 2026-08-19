"""Inference backend abstraction: RKNN (AXON NPU), ONNXRuntime (off-board
dev/CI), and mocks. One interface, so the whole vision pipeline can be
developed and unit-tested on a laptop and then run unchanged on the board.

Replaces rknn_runtime.py (moved to _to_delete/ 2026-08-19) -- same RKNNLite
wrapping, plus the ONNX path and the input contract below.

===========================================================================
THE uint8 CONTRACT -- read this before touching preprocessing
===========================================================================

Every backend in this file accepts exactly one thing:

    a uint8 array, NHWC (or HWC, batch added here), RGB, range [0, 255]

Application code NEVER normalises. Not once. Not "just to be safe".

Why this is a hard rule rather than a preference: RKNN models are built with
`mean_values` / `std_values` declared in `rknn.config()`, which compiles the
normalisation *into the model* -- it runs on the NPU, before the first
conv. If Python also normalises, the model normalises the already-normalised
tensor a second time. A documented RK3588 ArcFace deployment did exactly
this: Python scaled to [-1, 1], RKNN then applied mean=127.5/std=127.5
again, squashing the input range to [-1.008, -0.992]. That is a ~125x
dynamic-range compression. Every face came out with a near-identical
embedding, and unrelated people matched at 99-100% similarity.

It raised no error. It returned confident garbage. That is the
characteristic failure of this pipeline and it is why the contract is
enforced here, in one place, instead of trusted to call sites.

The ONNX path is the mirror image: ONNX graphs have no baked-in
normalisation, so `OnnxBackend` does the float conversion, the (x - mean) /
std, and the NHWC->NCHW transpose *internally*. Both backends therefore take
the identical uint8 NHWC tensor and no call site can ever confuse them.

The layout half of the same bug (NCHW handed to RKNN, which expects NHWC)
is caught by `guards.assert_uint8_nhwc`, called on every inference.
===========================================================================
"""

import logging

import numpy as np

import guards

log = logging.getLogger("backends")

# Preprocessing constants, per model family. These are declared to
# RKNN-Toolkit2 at build time (tools/convert_*.py) and applied by OnnxBackend
# at run time. They MUST stay in sync between the two -- that is the whole
# point of defining them once, here.
#
# SCRFD: insightface's reference preprocessing is
#   blobFromImage(img, 1.0/128, size, (127.5, 127.5, 127.5), swapRB=True)
# i.e. mean 127.5, std 128.0, RGB. Note std is 128.0, not 127.5 -- an easy
# and near-invisible typo, hence the explicit call-out.
DET_MEAN, DET_STD = 127.5, 128.0
# ArcFace: blobFromImages(imgs, 1.0/127.5, (112,112), (127.5,)*3, swapRB=True)
# i.e. mean 127.5, std 127.5, RGB.
REC_MEAN, REC_STD = 127.5, 127.5


class Backend:
    """One loaded model. `infer` takes uint8 NHWC RGB, returns a list of
    raw output arrays in the model's own output order."""

    name = "backend"

    def infer(self, img_uint8):
        raise NotImplementedError

    def close(self):
        pass

    # -- shared input validation, called by every implementation --
    def _check(self, img_uint8, min_dynamic_range):
        guards.assert_uint8_nhwc(img_uint8, self.name)
        guards.assert_dynamic_range(img_uint8, min_dynamic_range, self.name)
        return img_uint8 if img_uint8.ndim == 4 else np.expand_dims(img_uint8, 0)


# --------------------------------------------------------------------------
# RKNN (production path, on AXON)
# --------------------------------------------------------------------------

# RKNNLite exposes the RK3588's three NPU cores as maskable constants. We map
# config strings to them lazily (the constants only exist on the board).
_CORE_NAMES = {
    "auto": "NPU_CORE_AUTO",
    "0": "NPU_CORE_0",
    "1": "NPU_CORE_1",
    "2": "NPU_CORE_2",
    "01": "NPU_CORE_0_1",
    "012": "NPU_CORE_0_1_2",
}


class RKNNBackend(Backend):
    """Runs a compiled .rknn on AXON's NPU via rknn-toolkit-lite2.

    Normalisation is compiled into the model, so this backend passes the
    uint8 tensor straight through. See the uint8 contract above.
    """

    def __init__(self, rknn_path, core="auto", name="rknn"):
        from rknnlite.api import RKNNLite  # provided by rknn-toolkit-lite2 on AXON

        self.name = name
        self._rknn = RKNNLite()
        if self._rknn.load_rknn(rknn_path) != 0:
            raise RuntimeError(f"failed to load RKNN model: {rknn_path}")

        core_attr = _CORE_NAMES.get(str(core).replace("_", ""), "NPU_CORE_AUTO")
        core_mask = getattr(RKNNLite, core_attr)
        if self._rknn.init_runtime(core_mask=core_mask) != 0:
            raise RuntimeError(
                f"failed to init RKNN runtime for {rknn_path} on core {core}. "
                "Most common cause: RKNN-Toolkit2 version used to build the "
                "model does not match librknnrt.so on the board -- see README "
                "'Version pinning'.")
        log.info("%s: loaded %s on NPU core %s", name, rknn_path, core)

    def infer(self, img_uint8, min_dynamic_range=16):
        batch = self._check(img_uint8, min_dynamic_range)
        # data_format='nhwc' is stated explicitly rather than left to the
        # default: the NCHW-vs-NHWC mixup is half of the silent-garbage bug.
        return self._rknn.inference(inputs=[batch], data_format="nhwc")

    def close(self):
        self._rknn.release()


# --------------------------------------------------------------------------
# ONNXRuntime (off-board development, CI, and the conversion-verification
# baseline -- tools/verify_conversion.py compares RKNN against this)
# --------------------------------------------------------------------------

class OnnxBackend(Backend):
    """Runs the original .onnx on CPU. Applies normalisation and the NCHW
    transpose internally, because ONNX graphs have none baked in."""

    def __init__(self, onnx_path, mean, std, name="onnx"):
        import onnxruntime as ort

        self.name = name
        self.mean, self.std = float(mean), float(std)
        self._sess = ort.InferenceSession(onnx_path, providers=["CPUExecutionProvider"])
        # Input name is read from the graph, never hardcoded: SCRFD exports
        # variously use "input.1", "images", "data" depending on the export
        # tool and version.
        self._input = self._sess.get_inputs()[0].name
        log.info("%s: loaded %s (input tensor %r)", name, onnx_path, self._input)

    def infer(self, img_uint8, min_dynamic_range=16):
        batch = self._check(img_uint8, min_dynamic_range)
        x = (batch.astype(np.float32) - self.mean) / self.std   # normalise HERE, only here
        x = np.transpose(x, (0, 3, 1, 2))                       # NHWC -> NCHW for ONNX
        return self._sess.run(None, {self._input: x})

    def close(self):
        self._sess = None


# --------------------------------------------------------------------------
# Mocks (no models, no hardware -- exercise the pipeline and the ZMQ wiring)
# --------------------------------------------------------------------------

class MockDetector(Backend):
    """Fake SCRFD: one confident face most of the time, sweeping
    left/center/right so position bucketing and gaze output can be exercised
    without hardware. Emits a landmark head too, so the alignment and
    recognition stages get real (if synthetic) 5-point input."""

    name = "mock-detector"

    def __init__(self, input_size=640):
        self.input_size = input_size
        self._t = 0

    def infer(self, img_uint8, min_dynamic_range=16):
        self._t += 1
        s = self.input_size // 8
        score = np.zeros((s, s, 2), np.float32)
        bbox = np.zeros((s, s, 8), np.float32)
        kps = np.zeros((s, s, 20), np.float32)
        if (self._t // 50) % 4 != 3:  # periodically "lose" the face
            cy = s // 2
            cx = [s // 4, s // 2, (3 * s) // 4][(self._t // 50) % 3]
            score[cy, cx, 0] = 0.92
            bbox[cy, cx, :4] = [12, 14, 12, 16]  # l,t,r,b in stride units
            # 5 landmarks as offsets in stride units, roughly face-shaped:
            # eyes, nose, mouth corners.
            kps[cy, cx, :10] = [-4, -5, 4, -5, 0, 0, -3, 5, 3, 5]
        return [score, bbox, kps]


class MockRecogniser(Backend):
    """Fake ArcFace. Returns a deterministic 512-d unit vector derived from a
    coarse hash of the aligned crop, so two different crops give different
    embeddings and the same crop gives the same one -- enough to exercise
    voting, latching and gallery matching end to end."""

    name = "mock-recogniser"

    def __init__(self, dim=512):
        self.dim = dim

    def infer(self, img_uint8, min_dynamic_range=16):
        batch = self._check(img_uint8, min_dynamic_range)
        out = []
        for img in batch:
            seed = int(img.astype(np.uint64).sum() % (2 ** 32))
            v = np.random.default_rng(seed).standard_normal(self.dim).astype(np.float32)
            out.append(v)
        return [np.stack(out)]


# --------------------------------------------------------------------------
# Factory
# --------------------------------------------------------------------------

def make_detector(cfg):
    if cfg.backend == "mock":
        return MockDetector(cfg.detector_input)
    if cfg.backend == "onnx":
        return OnnxBackend(cfg.detector_onnx, DET_MEAN, DET_STD, name="detector-onnx")
    return RKNNBackend(cfg.detector_rknn, cfg.detector_core, name="detector-rknn")


def make_recogniser(cfg):
    if cfg.backend == "mock":
        return MockRecogniser(cfg.embedding_dim)
    if cfg.backend == "onnx":
        return OnnxBackend(cfg.recogniser_onnx, REC_MEAN, REC_STD, name="recogniser-onnx")
    return RKNNBackend(cfg.recogniser_rknn, cfg.recogniser_core, name="recogniser-rknn")
