#!/usr/bin/env python3
"""Convert an SCRFD detector ONNX to INT8 .rknn for AXON's NPU.

Runs on an x86 Linux HOST with rknn-toolkit2 installed. Not on the board.

    python3 tools/convert_detector.py \
        --onnx models/det_500m.onnx \
        --dataset calib/dataset.txt \
        --out models/scrfd_500m.rknn

Why INT8 here (and FP16 for the recogniser -- see convert_recogniser.py)
-----------------------------------------------------------------------
The detector's job is to emit bounding boxes and 5 landmarks. Quantisation
error moves a box edge by a pixel or two. That is invisible after the
tracker smooths across frames, and alignment is robust to a couple of pixels
of landmark jitter. Meanwhile the detector runs EVERY frame, so it dominates
the latency budget -- exactly where INT8's speedup is worth having.

The recogniser is the opposite case on both counts, which is why the two
scripts differ.

The uint8 contract
------------------
`mean_values` / `std_values` below compile the normalisation INTO the model:
it executes on the NPU before the first convolution. Therefore at inference
time the model is fed RAW uint8, NHWC, RGB, [0,255], and application code
must not normalise. Doing it in both places is the documented RK3588 bug
that produces confident garbage -- see Emotion/backends.py for the full
story. These numbers must match backends.DET_MEAN / DET_STD exactly.
"""

import argparse
import os
import sys


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--onnx", required=True)
    ap.add_argument("--dataset", required=True,
                    help="text file, one calibration image path per line "
                         "(tools/capture_calib.py writes one)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--target", default="rk3588")
    ap.add_argument("--size", type=int, default=640)
    ap.add_argument("--fp16", action="store_true",
                    help="build FP16 instead of INT8 -- for measuring what "
                         "quantisation actually costs, not for shipping")
    args = ap.parse_args()

    sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
    from backends import DET_MEAN, DET_STD

    from rknn.api import RKNN

    # Read the ONNX input name from the graph instead of hardcoding it.
    # SCRFD exports use "input.1", "images" or "data" depending on the export
    # tool; a hardcoded name fails months later on a re-download.
    import onnx
    model = onnx.load(args.onnx)
    initialisers = {i.name for i in model.graph.initializer}
    inputs = [i.name for i in model.graph.input if i.name not in initialisers]
    if len(inputs) != 1:
        raise SystemExit(f"expected exactly one graph input, found {inputs}")
    input_name = inputs[0]
    print(f"ONNX input tensor: {input_name!r}")

    rknn = RKNN(verbose=True)
    rknn.config(
        mean_values=[[DET_MEAN, DET_MEAN, DET_MEAN]],
        std_values=[[DET_STD, DET_STD, DET_STD]],
        target_platform=args.target,
        quant_img_RGB2BGR=False,   # our pipeline is RGB end to end
    )

    if rknn.load_onnx(model=args.onnx,
                      inputs=[input_name],
                      input_size_list=[[1, 3, args.size, args.size]]) != 0:
        raise SystemExit("load_onnx failed")

    do_quant = not args.fp16
    if do_quant and not os.path.exists(args.dataset):
        raise SystemExit(f"calibration list not found: {args.dataset}")
    if rknn.build(do_quantization=do_quant,
                  dataset=args.dataset if do_quant else None) != 0:
        raise SystemExit("build failed")

    if rknn.export_rknn(args.out) != 0:
        raise SystemExit("export failed")

    print(f"\nwrote {args.out} ({'INT8' if do_quant else 'FP16'})")
    print("Next: tools/verify_conversion.py --detector, then copy to the board.")
    print("NOTE: hybrid quantisation (hybrid_quantization_step1/step2) is "
          "deliberately NOT used here. It only pays off when a model is both "
          "too slow in FP16 AND too inaccurate in INT8; neither is true for "
          "SCRFD. Its config file also needs post-optimisation internal layer "
          "names that do not match the ONNX graph, which is days of "
          "layer-name archaeology for nothing.")
    rknn.release()
    return 0


if __name__ == "__main__":
    sys.exit(main())
