"""Central config for the face-detection + one-shot-recognition service.

Everything overridable via environment variables (EMOTION_*) so nothing
secret/machine-specific needs to be committed. (Env prefix kept as EMOTION_
for continuity with the existing deployment/config habits in this repo;
the service does not do emotion classification -- see notes.md, 2026-08-17
scope change and the 2026-08-19 recognition entry.)

Values that are `_env(...)` are meant to be tuned per-deployment. Values
that are plain literals are model/maths constants -- changing them means
changing the model, not the deployment.
"""

import os
from dataclasses import dataclass, field


def _env(name, default, cast=str):
    v = os.environ.get(f"EMOTION_{name}")
    return cast(v) if v is not None else default


def _env_bool(name, default):
    v = os.environ.get(f"EMOTION_{name}")
    if v is None:
        return default
    return v.strip().lower() in ("1", "true", "yes", "on")


# Detector variants we can build .rknn files for. input_size is the model's
# native square input; SCRFD is fully convolutional so these are the sizes
# the upstream ONNX exports actually ship with.
#
# 500m is this repo's existing default and stays the default: the build
# prompt's own argument ("a companion robot sees 1-3 faces at 0.5-2 m, not a
# crowd at distance, so det_10g is oversized") applies even more strongly to
# 500m, which is cheaper still than 2.5g. 2.5g/10g are here so the tradeoff
# can be *measured* on AXON (tools/benchmark.py) rather than argued about.
# ONNX filenames are the ones inside InsightFace's model packs (buffalo_s ->
# det_500m, buffalo_m -> det_2.5g, buffalo_l -> det_10g); tools/fetch_models.py
# unpacks them. All three emit 5-point landmarks, which alignment needs.
DETECTOR_VARIANTS = {
    "500m": {"input_size": 640, "onnx": "det_500m.onnx", "pack": "buffalo_s"},
    "2.5g": {"input_size": 640, "onnx": "det_2.5g.onnx", "pack": "buffalo_m"},
    "10g": {"input_size": 640, "onnx": "det_10g.onnx", "pack": "buffalo_l"},
}


@dataclass
class Config:
    # --- capture ---
    frame_width: int = _env("FRAME_WIDTH", 640, int)
    frame_height: int = _env("FRAME_HEIGHT", 480, int)
    # Detection+tracking run every frame (they drive eye tracking), recognition
    # does not -- see identity.py. 15 Hz is a compromise: smooth enough for the
    # face LCD to Lerp against, still leaving NPU/CPU headroom for Navigation's
    # marker detection on the same board. Measure before raising it.
    target_fps: float = _env("TARGET_FPS", 15.0, float)
    camera_device: str = _env("CAMERA_DEVICE", "0")

    # --- backend selection ---
    # "rknn" = AXON NPU (production). "onnx" = onnxruntime on any x86/arm CPU,
    # for developing and testing the pipeline off-board. "mock" = no models at
    # all. The pipeline code is identical across all three; only backends.py
    # differs. See README "The uint8 contract".
    backend: str = _env("BACKEND", "rknn")

    # --- face detector ---
    detector_variant: str = _env("DETECTOR_VARIANT", "500m")
    detector_rknn: str = _env("DETECTOR_RKNN", "/opt/punch/models/scrfd_500m.rknn")
    detector_onnx: str = _env("DETECTOR_ONNX", "/opt/punch/models/det_500m.onnx")
    # Which NPU core the detector is pinned to. AXON's RK3588 NPU has 3
    # maskable cores; pinning detector and recogniser to different cores stops
    # them serialising behind each other. "auto" lets the driver decide.
    detector_core: str = _env("DETECTOR_CORE", "0")

    # --- detection thresholds ---
    det_score_thr: float = _env("DET_SCORE_THR", 0.55, float)
    det_nms_thr: float = 0.4
    min_face_px: int = _env("MIN_FACE_PX", 48, int)  # ignore tiny/far faces

    # --- face recogniser (one-shot, ArcFace) ---
    # Recognition is opt-in per person and consent-gated -- see README
    # "Consent policy". Setting this False makes the service behave exactly
    # like the pre-2026-08-19 detection-only build.
    recognition_enabled: bool = _env_bool("RECOGNITION_ENABLED", True)
    recogniser_rknn: str = _env("RECOGNISER_RKNN", "/opt/punch/models/w600k_r50_fp16.rknn")
    recogniser_onnx: str = _env("RECOGNISER_ONNX", "/opt/punch/models/w600k_r50.onnx")
    recogniser_core: str = _env("RECOGNISER_CORE", "1")
    recog_input: int = 112       # ArcFace canonical crop size, not tunable
    embedding_dim: int = 512     # w600k_r50 output width, not tunable
    # "fp16" | "int8". FP16 is the default and should stay the default:
    # ArcFace margins between "same person" and "different person" are often
    # only 0.1-0.2 cosine, and INT8 error accumulated across ~50 layers can eat
    # that whole margin. This flag exists so the claim can be *measured*
    # (tools/verify_conversion.py), not so INT8 can be picked casually.
    recog_quant: str = _env("RECOG_QUANT", "fp16")

    # --- tracking ---
    track_iou_thr: float = _env("TRACK_IOU_THR", 0.3, float)
    track_max_missed: int = _env("TRACK_MAX_MISSED", 8, int)  # frames before a track dies

    # --- identity resolution ---
    gallery_path: str = _env("GALLERY_PATH", "/opt/punch/identities/gallery.json")
    # Cosine similarity above which a gallery hit counts as a match. None =>
    # take the value calibrated into the gallery file by
    # calibrate_threshold.py. There is deliberately no hardcoded magic number
    # fallback that would silently ship: see gallery.py.
    match_threshold: float = _env("MATCH_THRESHOLD", None,
                                  lambda v: None if v in ("", "none") else float(v))
    # Best match must beat second-best by this much, else the frame votes
    # "unknown". Two enrolled people who look alike is the case this catches.
    match_margin: float = _env("MATCH_MARGIN", 0.10, float)
    vote_n: int = _env("VOTE_N", 5, int)   # embeddings collected per decision
    vote_k: int = _env("VOTE_K", 3, int)   # agreeing votes required to latch
    reverify_s: float = _env("REVERIFY_S", 30.0, float)  # re-check a latched track
    # Hard cap on embeddings per frame. Recognition is the expensive stage; this
    # keeps a room full of new faces from blowing the frame budget.
    max_embeds_per_frame: int = _env("MAX_EMBEDS_PER_FRAME", 1, int)

    # --- position bucketing (fraction of frame width, face-box center) ---
    left_frac: float = 0.4
    right_frac: float = 0.6

    # --- gaze output (for Animation/'s eye tracking) ---
    # Below this magnitude the gaze target snaps to 0 so the eyes sit still
    # instead of jittering on sub-pixel detector noise.
    gaze_deadzone: float = _env("GAZE_DEADZONE", 0.03, float)

    # --- hysteresis (avoid flicker on face_detected) ---
    switch_hold_s: float = _env("SWITCH_HOLD_S", 0.5, float)      # min consistent time before flipping
    no_face_grace_s: float = _env("NO_FACE_GRACE_S", 1.5, float)  # brief dropout tolerance

    # --- safety guards (see guards.py; these catch the silent-garbage modes) ---
    # Minimum uint8 dynamic range an input tensor must have. A tensor flatter
    # than this means a dead camera, a lens cap, or double normalisation --
    # the failure that produced 99-100% similarity between strangers on RK3588.
    min_dynamic_range: int = _env("MIN_DYNAMIC_RANGE", 16, int)
    # If embeddings from two *different* live tracks are this similar, the
    # recogniser has collapsed. Log loudly and stop trusting it.
    collapse_cos_thr: float = _env("COLLAPSE_COS_THR", 0.97, float)
    # Live pre-recognition pose gate (align.pose_asymmetry_ratio): skip
    # spending an embedding on a frame where the visitor is turned too far
    # from the camera right now. Looser than enroll.py's MAX_POSE_RATIO
    # (1.8) on purpose -- a reference photo is posed and free to retake; a
    # live visitor is not posing, and skipping a bad-angle frame costs
    # nothing because it does not count as a vote either way (identity.py).
    # This is not a quality gate on its own -- k-of-n voting is what
    # actually protects the latched identity.
    max_pose_ratio: float = _env("MAX_POSE_RATIO", 2.2, float)

    # --- optional thermal soft-throttle (see guards.ThermalGuard) ---
    # Path to a Linux thermal-zone file, e.g.
    # /sys/class/thermal/thermal_zone0/temp. Empty (the default) disables
    # this entirely: board images vary in which zone maps to the SoC/NPU, so
    # this is something a deployer points at the right zone once it is
    # known on AXON, not a guess this module makes for them.
    thermal_zone: str = _env("THERMAL_ZONE", "")
    thermal_warn_c: float = _env("THERMAL_WARN_C", 75.0, float)
    thermal_max_c: float = _env("THERMAL_MAX_C", 85.0, float)

    # --- systemd watchdog (see sdnotify.py) ---
    # How often to pet the watchdog, in seconds. Entirely inert unless
    # running under systemd with NotifyAccess (NOTIFY_SOCKET set) -- e.g.
    # `python3 emotion_service.py --mock` from a terminal never touches
    # this. Keep comfortably below WatchdogSec/2 in emotion.service.
    watchdog_interval_s: float = _env("WATCHDOG_INTERVAL_S", 5.0, float)

    # --- output interface ---
    zmq_bind: str = _env("ZMQ_BIND", "tcp://0.0.0.0:5556")
    zmq_topic: str = "face"
    # tmpfs only (RAM-backed) -- never a real disk path. Labels only, no imagery.
    state_file: str = _env("STATE_FILE", "/run/punch/face.json")
    publish_hz: float = _env("PUBLISH_HZ", 10.0, float)

    # --- modes ---
    mock: bool = field(default_factory=lambda: os.environ.get("EMOTION_MOCK") == "1")

    def __post_init__(self):
        if self.detector_variant not in DETECTOR_VARIANTS:
            raise ValueError(
                f"unknown DETECTOR_VARIANT {self.detector_variant!r}; "
                f"expected one of {sorted(DETECTOR_VARIANTS)}")
        if self.recog_quant not in ("fp16", "int8"):
            raise ValueError(f"RECOG_QUANT must be fp16 or int8, got {self.recog_quant!r}")
        if self.backend not in ("rknn", "onnx", "mock"):
            raise ValueError(f"BACKEND must be rknn|onnx|mock, got {self.backend!r}")
        if self.vote_k > self.vote_n:
            raise ValueError(f"VOTE_K ({self.vote_k}) cannot exceed VOTE_N ({self.vote_n})")
        if self.mock:
            self.backend = "mock"

    @property
    def detector_input(self):
        """SCRFD input side length for the selected variant."""
        native = DETECTOR_VARIANTS[self.detector_variant]["input_size"]
        # A smaller input makes CPU detection much faster. ONNX only: a .rknn
        # file has its input size compiled in.
        if self.backend == "onnx":
            return _env("DETECTOR_INPUT", native, int)
        return native
