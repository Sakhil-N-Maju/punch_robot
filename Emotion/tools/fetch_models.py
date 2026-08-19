#!/usr/bin/env python3
"""Fetch and unpack the InsightFace model packs we build .rknn files from.

    python3 tools/fetch_models.py --out ./models

Runs on the x86 HOST, not on AXON. AXON only ever sees the compiled .rknn.

Which packs and why
-------------------
InsightFace ships bundles, not individual files, so the two models we want
come from two different bundles:

  buffalo_s  ->  det_500m.onnx    (detector -- the repo's existing choice)
  buffalo_l  ->  w600k_r50.onnx   (recogniser -- accuracy matters most for
                                   one-shot, so we keep R50, not MBF)
  buffalo_m  ->  det_2.5g.onnx    (optional, only to benchmark against 500m)

Filenames inside the archives are discovered by glob rather than hardcoded,
because pack contents have shifted between releases.
"""

import argparse
import glob
import hashlib
import os
import shutil
import sys
import urllib.request
import zipfile

BASE = "https://github.com/deepinsight/insightface/releases/download/v0.7"
PACKS = {
    "buffalo_s": f"{BASE}/buffalo_s.zip",
    "buffalo_l": f"{BASE}/buffalo_l.zip",
    "buffalo_m": f"{BASE}/buffalo_m.zip",
}
# What we actually want out of the packs, as glob patterns.
WANTED = ("det_*.onnx", "w600k_r50.onnx")


def sha256(path, chunk=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def fetch(url, dest):
    if os.path.exists(dest):
        print(f"  cached  {os.path.basename(dest)}")
        return dest
    print(f"  fetch   {url}")
    with urllib.request.urlopen(url) as r, open(dest + ".part", "wb") as f:
        shutil.copyfileobj(r, f)
    os.replace(dest + ".part", dest)
    return dest


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="./models")
    ap.add_argument("--packs", nargs="*", default=["buffalo_s", "buffalo_l"],
                    choices=sorted(PACKS), help="default: the two we ship")
    args = ap.parse_args()

    out = os.path.abspath(args.out)
    cache = os.path.join(out, "_downloads")
    os.makedirs(cache, exist_ok=True)

    for pack in args.packs:
        print(f"{pack}:")
        try:
            zip_path = fetch(PACKS[pack], os.path.join(cache, f"{pack}.zip"))
        except Exception as exc:  # noqa: BLE001
            print(f"  FAILED: {exc}\n  If this 404s, check the current release "
                  f"tag at https://github.com/deepinsight/insightface/releases "
                  f"-- the pack URLs have moved between versions before.",
                  file=sys.stderr)
            continue
        with zipfile.ZipFile(zip_path) as z:
            z.extractall(os.path.join(cache, pack))

    print(f"\ncollecting into {out}:")
    found = []
    for pattern in WANTED:
        for src in glob.glob(os.path.join(cache, "**", pattern), recursive=True):
            dst = os.path.join(out, os.path.basename(src))
            shutil.copyfile(src, dst)
            found.append(dst)
            print(f"  {os.path.basename(dst):20} sha256 {sha256(dst)[:16]}...")

    if not found:
        print("  nothing matched -- inspect the extracted packs under "
              f"{cache} and adjust WANTED", file=sys.stderr)
        return 1

    print("\nRecord these sha256 values in Emotion/README.md. A model file that "
          "silently changes underneath a calibrated threshold invalidates the "
          "whole gallery.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
