#!/usr/bin/env python3
"""Capture a detector calibration set from the robot's OWN camera.

    # run this ON AXON, with the real camera, standing in the real hall
    python3 tools/capture_calib.py --out ./calib --count 300 --interval 0.5

Then copy ./calib to the x86 host and point convert_detector.py at it.

Why not a stock face dataset
----------------------------
INT8 quantisation works by measuring the range of activations on a sample of
real inputs and picking scale factors from it. Those scale factors are only
right for inputs that look like the sample. WIDER FACE and FER2013 are
web-scraped photos: different lenses, different white balance, different
lighting, different framing. Calibrating on them and deploying to a fixed
USB camera in one fluorescent-lit college hall gives scale factors tuned for
a distribution the robot never sees.

So: walk around the hall with the robot's camera. Include the lighting you
actually have (including the bad corner near the window), a few different
people, some frames with nobody in them, and a range of distances from about
0.5 m to 3 m. 200-500 frames is plenty.

PRIVACY: these images are written to disk. They are a build artefact for the
x86 host only -- they must never be deployed to the robot, never committed
(the output folder is gitignored), and should be deleted once the .rknn is
built. Tell anyone who appears in them what they are for.
"""

import argparse
import os
import sys
import time


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="./calib")
    ap.add_argument("--count", type=int, default=300)
    ap.add_argument("--interval", type=float, default=0.5,
                    help="seconds between frames -- slow enough that "
                         "consecutive frames are not near-duplicates")
    ap.add_argument("--device", default="0")
    ap.add_argument("--width", type=int, default=640)
    ap.add_argument("--height", type=int, default=480)
    args = ap.parse_args()

    import cv2
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
    from capture import USBCamera

    os.makedirs(args.out, exist_ok=True)
    cam = USBCamera(args.width, args.height, args.device)
    print(f"capturing {args.count} frames every {args.interval}s into {args.out}")
    print("move around, vary distance and lighting, include empty frames")
    try:
        for i in range(args.count):
            rgb = cam.frame()
            path = os.path.join(args.out, f"calib_{i:04d}.jpg")
            cv2.imwrite(path, cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
            if i % 20 == 0:
                print(f"  {i}/{args.count}")
            time.sleep(args.interval)
    finally:
        cam.close()

    # RKNN-Toolkit2 wants a text file listing one image path per line.
    listing = os.path.join(args.out, "dataset.txt")
    with open(listing, "w", encoding="utf-8") as f:
        for name in sorted(os.listdir(args.out)):
            if name.endswith(".jpg"):
                f.write(os.path.abspath(os.path.join(args.out, name)) + "\n")
    print(f"wrote {listing} -- pass this to convert_detector.py --dataset")
    return 0


if __name__ == "__main__":
    sys.exit(main())
