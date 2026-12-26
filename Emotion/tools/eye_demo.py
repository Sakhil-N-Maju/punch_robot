#!/usr/bin/env python3
"""Try eye tracking on a laptop: webcam -> face detection -> face screen.

    python Emotion/tools/eye_demo.py [camera-number] [--talk]

--talk also acts out the voice (no sound) so the mouth movement can be seen.

Detection only (no recognition, nothing stored). Ctrl+C to stop.
"""
import itertools
import os
import random
import subprocess
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def act_out_voice():
    """Cycle through listening and a few spoken sentences."""
    sys.path.insert(0, os.path.join(ROOT, "Speech"))
    from speaking_pub import SpeakingPublisher  # noqa: PLC0415
    voice = SpeakingPublisher()
    voice.start()

    def run():
        rng = random.Random(0)
        for mood in itertools.cycle(("happy", "neutral", "sorry")):
            time.sleep(4)
            voice.set_listening(True)
            print("-- listening")
            time.sleep(2)
            voice.set_listening(False)
            # Loud and quiet slices standing in for syllables.
            pcm = b"".join(rng.choice((b"\x00\x00", b"\x00\x10", b"\x00\x30", b"\x00\x40")) * 800
                           for _ in range(60))
            voice.sentence(pcm, 16000, mood)
            voice.set(True)
            print("-- speaking (%s)" % mood)
            time.sleep(3)
            voice.set(False)

    threading.Thread(target=run, daemon=True).start()


def main():
    args = [a for a in sys.argv[1:] if a != "--talk"]
    model = os.path.join(ROOT, "Emotion", "models", "det_500m.onnx")
    if not os.path.isfile(model):
        sys.exit("Missing %s -- run Emotion/tools/fetch_models.py" % model)
    env = dict(os.environ,
               EMOTION_BACKEND="onnx",
               EMOTION_DETECTOR_ONNX=model,
               EMOTION_DETECTOR_INPUT="320",
               EMOTION_ZMQ_BIND="tcp://127.0.0.1:5556",
               EMOTION_CAMERA_DEVICE=args[0] if args else "0",
               ANIM_FULLSCREEN="0")
    procs = [
        subprocess.Popen([sys.executable, "emotion_service.py", "--no-recognition"],
                         cwd=os.path.join(ROOT, "Emotion"), env=env),
        subprocess.Popen([sys.executable, "animation_service.py"],
                         cwd=os.path.join(ROOT, "Animation"), env=env),
    ]
    if "--talk" in sys.argv:
        act_out_voice()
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
