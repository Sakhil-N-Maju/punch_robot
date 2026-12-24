#!/usr/bin/env python3
"""Try eye tracking on a laptop: webcam -> face detection -> face screen.

    python Emotion/tools/eye_demo.py [camera-number]

Detection only (no recognition, nothing stored). Ctrl+C to stop.
"""
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    model = os.path.join(ROOT, "Emotion", "models", "det_500m.onnx")
    if not os.path.isfile(model):
        sys.exit("Missing %s -- run Emotion/tools/fetch_models.py" % model)
    env = dict(os.environ,
               EMOTION_BACKEND="onnx",
               EMOTION_DETECTOR_ONNX=model,
               EMOTION_DETECTOR_INPUT="320",
               EMOTION_ZMQ_BIND="tcp://127.0.0.1:5556",
               EMOTION_CAMERA_DEVICE=sys.argv[1] if len(sys.argv) > 1 else "0",
               ANIM_FULLSCREEN="0")
    procs = [
        subprocess.Popen([sys.executable, "emotion_service.py", "--no-recognition"],
                         cwd=os.path.join(ROOT, "Emotion"), env=env),
        subprocess.Popen([sys.executable, "animation_service.py"],
                         cwd=os.path.join(ROOT, "Animation"), env=env),
    ]
    try:
        while all(p.poll() is None for p in procs):
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        for p in procs:
            if p.poll() is None:
                p.terminate()


if __name__ == "__main__":
    main()
