"""Central config for punch-greetingd (Emotion/'s face-signal -> kiosk bridge).

Same pattern as Emotion/config.py and Speech/config.py: everything
overridable via environment variables (GREETING_*) so nothing
machine-specific needs to be committed. Kept dependency-free (no import of
Emotion/config.py or Speech/config.py) -- greetingd is a third independently
deployable systemd service on the same board; see Kiosk/notes.md
"Design decisions" for why these three don't share code.
"""

import os
from dataclasses import dataclass


def _env(name, default, cast=str):
    v = os.environ.get(f"GREETING_{name}")
    return cast(v) if v is not None else default


@dataclass
class Config:
    # --- upstream: Emotion/'s face-signal publisher (payload v3, see
    # Emotion/README.md "Output interface (v3)") ---
    # Default assumes greetingd runs on the same board as emotion_service.py
    # -- AXON is being tested to run face detection + Kiosk UI + Speech +
    # face LCD together (Architecture/ARCHITECTURE.md "Compute
    # Architecture"). Override for a cross-board deployment
    # (Emotion/README.md: "Kiosk (other board): connect to
    # tcp://<axon-hostname>:5556").
    zmq_endpoint: str = _env("ZMQ_ENDPOINT", "tcp://127.0.0.1:5556")
    # Matches Emotion/publisher.py's topic exactly -- this is the schema
    # contract, not a per-deployment tunable, so it is not env-overridable.
    zmq_topic: str = "face"

    # No message from Emotion/ for this long -> treat as face_detected=False
    # (Emotion/README.md consumer rule 1). Keep this at ~2s to match that
    # doc; if you change it here, change the doc too.
    staleness_s: float = _env("STALENESS_S", 2.0, float)

    # --- downstream: kiosk browser(s), localhost only (see server.py) ---
    ws_host: str = _env("WS_HOST", "127.0.0.1")
    ws_port: int = _env("WS_PORT", 8766, int)  # one above punch-speechd's 8765

    # --- systemd watchdog (see sdnotify.py) ---
    watchdog_interval_s: float = _env("WATCHDOG_INTERVAL_S", 5.0, float)
