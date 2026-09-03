#!/usr/bin/env python3
"""Generates printable ArUco marker PNGs for the beacon wall survey --
DICT_4X4_50 ids 0-49 by default (matches config.py's NAV_ARUCO_DICT
default). Not part of any running service; a one-time (or occasional, if
more beacons get added) human-facing tool.

    python3 tools/generate_markers.py --ids 0 1 2 --out-dir markers/

Print each PNG at the exact physical size recorded as that marker's
`size_m` in beacon_map.json (a marker printed smaller/larger than the map
says will produce a systematically wrong distance estimate -- solvePnP has
no way to know the print didn't match the stated size) and mount it flat
and level (see marker_pose.py's docstring for why "level" matters).
"""

import argparse
import os

import cv2


def generate(dictionary_name, marker_id, pixels):
    dictionary = cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco, dictionary_name))
    return cv2.aruco.generateImageMarker(dictionary, marker_id, pixels)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dict", default="DICT_4X4_50", help="cv2.aruco dictionary name")
    parser.add_argument("--ids", type=int, nargs="+", default=list(range(50)))
    parser.add_argument("--pixels", type=int, default=600, help="output image side length in pixels")
    parser.add_argument("--out-dir", default="markers")
    args = parser.parse_args(argv)

    os.makedirs(args.out_dir, exist_ok=True)
    for marker_id in args.ids:
        img = generate(args.dict, marker_id, args.pixels)
        path = os.path.join(args.out_dir, f"marker_{marker_id:03d}.png")
        cv2.imwrite(path, img)
        print(path)


if __name__ == "__main__":
    main()
