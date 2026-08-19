#!/usr/bin/env python3
"""Convert the ArcFace recogniser ONNX (w600k_r50) to FP16 .rknn.

Runs on an x86 Linux HOST with rknn-toolkit2 installed.

    python3 tools/convert_recogniser.py \
        --onnx models/w600k_r50.onnx \
        --out models/w600k_r50_fp16.rknn

WHY FP16, NOT INT8 -- the most important decision in this module
---------------------------------------------------------------
ArcFace embeddings are compared by cosine similarity on a 512-dimensional
unit hypersphere. In that space the gap between "same person" and "different
person" is frequently only 0.1-0.2. It is not a large margin with room to
spare; it is the entire signal.

INT8 quantisation introduces a small error at every layer, and w600k_r50 has
roughly 50 of them. Those errors compound along the depth of the network and
land as an angular perturbation on the output vector. A perturbation of a
few hundredths of a radian is nothing for a classifier that only needs an
argmax, and everything for a metric that needs 0.1 of separation. The
failure is also silent: the model still returns 512 plausible numbers.

FP16 costs roughly 15-25 ms for R50 at 112x112 on an RK3588-class NPU
(MEASURE IT -- tools/benchmark.py; do not trust that range as a fact about
this board). That is affordable precisely because recognition does NOT run
every frame: it runs once per new track, plus a re-verification every 30 s.
At ~1 embedding per visitor instead of ~900, the FP16 premium is free.

FP16 also needs no calibration dataset at all, which removes an entire class
of "we calibrated on the wrong images" bug.

--int8 exists so the claim above can be MEASURED on this hardware
(build both, run tools/verify_conversion.py on each, compare cosine
similarity to the ONNX baseline). It is not there to be switched on because
FP16 looked slow once.
"""

import argparse
import os
import sys


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--onnx", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--target", default="rk3588")
    ap.add_argument("--size", type=int, default=112)
    ap.add_argument("--int8", action="store_true",
                    help="build INT8 for comparison. Needs --dataset. Read the "
                         "docstring before shipping one.")
    ap.add_argument("--dataset", help="calibration list, only used with --int8")
    args = ap.parse_args()

    sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
    from backends import REC_MEAN, REC_STD

    from rknn.api import RKNN
    import onnx

    model = onnx.load(args.onnx)
    initialisers = {i.name for i in model.graph.initializer}
    inputs = [i.name for i in model.graph.input if i.name not in initialisers]
    if len(inputs) != 1:
        raise SystemExit(f"expected exactly one graph input, found {inputs}")
    input_name = inputs[0]
    print(f"ONNX input tensor: {input_name!r}")

    rknn = RKNN(verbose=True)
    # Same uint8 contract as the detector: normalisation is compiled in, so
    # the runtime is fed raw uint8 NHWC RGB and nothing normalises in Python.
    # Must match backends.REC_MEAN / REC_STD.
    rknn.config(
        mean_values=[[REC_MEAN, REC_MEAN, REC_MEAN]],
        std_values=[[REC_STD, REC_STD, REC_STD]],
        target_platform=args.target,
        quant_img_RGB2BGR=False,
    )

    if rknn.load_onnx(model=args.onnx,
                      inputs=[input_name],
                      input_size_list=[[1, 3, args.size, args.size]]) != 0:
        raise SystemExit("load_onnx failed")

    if args.int8:
        if not args.dataset or not os.path.exists(args.dataset):
            raise SystemExit("--int8 needs --dataset (aligned 112x112 face "
                             "crops from the robot's own camera)")
        ok = rknn.build(do_quantization=True, dataset=args.dataset)
    else:
        # do_quantization=False is the whole FP16 path. No dataset, no
        # calibration, no quantisation error to reason about.
        ok = rknn.build(do_quantization=False)
    if ok != 0:
        raise SystemExit("build failed")

    if rknn.export_rknn(args.out) != 0:
        raise SystemExit("export failed")

    print(f"\nwrote {args.out} ({'INT8' if args.int8 else 'FP16'})")
    print("Next, and NOT optional: tools/verify_conversion.py --recogniser")
    print("It compares this file's embeddings against the ONNX baseline. If "
          "cosine similarity to baseline is below ~0.99, something in "
          "preprocessing or quantisation is wrong and every identity decision "
          "downstream is untrustworthy.")
    rknn.release()
    return 0


if __name__ == "__main__":
    sys.exit(main())
