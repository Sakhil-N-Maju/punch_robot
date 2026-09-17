#!/usr/bin/env python3
"""Cut Emo's flat base-face render into the separate parts the renderer
needs, and write them as straight-alpha PNGs plus an anchors.json.

Why this exists: the base face arrived as ONE flattened 1774x887 RGB image
on opaque black -- eyes, brows and mouth all baked together. The face
can't be drawn that way, because gaze, blink and breathing move the parts
independently every frame (see Animation/README and state.py). This tool
is the stopgap: it finds each part by connected components and cuts it out.

It works at all only because the art is emissive-on-pure-black, which is
exactly premultiplied alpha against black. So:

    alpha  = max(r, g, b)          -- the glow's own falloff IS the alpha
    colour = pixel * 255 / alpha   -- un-premultiply back to the pure hue

...and blitting the result over a dark background reproduces the original
pixel for pixel, glow tail included. Nothing is guessed or redrawn.

It also writes per-expression TINTED copies of every part, so the runtime
never has to tint anything (see renderer_sprites.py). Tinting preserves
"whiteness": a fully saturated pixel takes the target colour, a white one
(the highlight dot) stays white, and everything between blends. That is
why the highlight survives the gold greeting tint instead of turning gold.

    python3 tools/slice_base_face.py Animation/art/base_face.png

Re-run it whenever Emo sends new art. Needs Pillow, numpy and scipy --
all dev-machine only, none of them at robot runtime.
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
from scipy import ndimage  # noqa: E402

from layout import EXPRESSION_EYE_COLOR  # noqa: E402

# Keep the faint glow tail the component threshold cuts off. The threshold
# only has to separate the parts from each other, not find their true edge.
_COMPONENT_THRESHOLD = 28
_MIN_AREA = 300
# Alpha under this is the glow's dead tail -- included in the sprite, but
# not allowed to decide the crop box.
_GLOW_FLOOR = 2

# The base render has one brow pose, one eye and one mouth (a small smile).
# The face needs three mouths. Until Emo draws the other two, they are
# derived from hers by scaling -- clearly marked as placeholders in
# assets/README.md so nobody mistakes them for her design.
_MOUTH_PLACEHOLDERS = {
    "mouth_neutral": (0.86, 0.30),     # (x scale, y scale) -- flattens the cup to a bar
    "mouth_big_smile": (1.50, 1.70),
}


def _straight_alpha(rgb_array):
    """Emissive-on-black -> straight RGBA. See module docstring."""
    alpha = rgb_array.max(axis=2)
    safe = np.maximum(alpha, 1)[..., None]
    rgb = np.clip(rgb_array * 255.0 / safe, 0, 255)
    return np.dstack([rgb, alpha]).astype(np.uint8)


def _find_parts(lum):
    """Locate each part and claim the glow around it.

    Two passes, because a box crop is not enough. The threshold finds the
    solid strokes, but each one is surrounded by a wide glow that reaches
    into its neighbours' boxes -- the first version of this tool cut the
    brow with the top of the eye's halo baked into it, which showed up as
    a bright smear hanging under every brow once it moved.

    So: threshold for seeds, then assign EVERY pixel to its nearest seed
    via a distance transform. Each part then gets only the light that
    belongs to it, and overlapping haloes are split down the middle
    instead of being double-counted."""
    seeds, _ = ndimage.label(lum > _COMPONENT_THRESHOLD, structure=np.ones((3, 3)))
    keep = [i for i, sl in enumerate(ndimage.find_objects(seeds), start=1)
            if sl is not None and (seeds[sl] == i).sum() >= _MIN_AREA]
    for i in range(1, seeds.max() + 1):       # drop specks before the transform
        if i not in keep:
            seeds[seeds == i] = 0

    _, (iy, ix) = ndimage.distance_transform_edt(seeds == 0, return_indices=True)
    nearest = seeds[iy, ix]

    parts = []
    for i in keep:
        shape_ys, shape_xs = np.where(seeds == i)
        centre = ((shape_xs.min() + shape_xs.max()) / 2.0, (shape_ys.min() + shape_ys.max()) / 2.0)
        parts.append({"label": i, "centre": centre, "mask": nearest == i,
                       "sort": (int(shape_ys.min()) // 200, int(shape_xs.min()))})
    # Row band first, then left-to-right: brows, eyes, mouth.
    return sorted(parts, key=lambda p: p["sort"])


def _tint(rgba, target):
    """Recolour to `target` while keeping white pixels white.

    Saturation decides: a pure hue (the cyan stroke) takes the target
    colour outright, a neutral pixel (the highlight dot) keeps its own,
    and partial saturation blends. Alpha is untouched, so the glow shape
    is identical across every tint."""
    rgb = rgba[..., :3].astype(np.float32)
    hi = rgb.max(axis=2)
    lo = rgb.min(axis=2)
    sat = np.where(hi > 0, (hi - lo) / np.maximum(hi, 1), 0.0)[..., None]
    tinted = np.array(target, dtype=np.float32) * sat + rgb * (1.0 - sat)
    return np.dstack([np.clip(tinted, 0, 255), rgba[..., 3]]).astype(np.uint8)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", help="the flat base-face render (PNG/JPG)")
    parser.add_argument("--out", default=None, help="asset directory (default: <source dir>/../assets)")
    args = parser.parse_args(argv)

    out_dir = args.out or os.path.join(os.path.dirname(os.path.abspath(args.source)), "..", "assets")
    out_dir = os.path.abspath(out_dir)
    os.makedirs(out_dir, exist_ok=True)

    src = Image.open(args.source).convert("RGB")
    width, height = src.size
    array = np.array(src).astype(np.float32)
    rgba = _straight_alpha(array)
    lum = array.max(axis=2)

    parts = _find_parts(lum)
    names = ["brow_left", "brow_right", "eye_left", "eye_right", "mouth_smile"]
    if len(parts) != len(names):
        raise SystemExit(f"expected {len(names)} parts, found {len(parts)} -- "
                          "the art's layout changed, update `names` in this tool")

    tints = dict(EXPRESSION_EYE_COLOR)
    anchors = {}
    for name, part in zip(names, parts):
        owned = rgba.copy()
        owned[..., 3] = np.where(part["mask"], owned[..., 3], 0)

        # Crop symmetrically around the SHAPE's centre, not around whatever
        # box the glow happens to occupy -- that keeps the anchor meaning
        # "where this part sits" even though the halo is lopsided where a
        # neighbour's glow was split away.
        ys, xs = np.where(owned[..., 3] > _GLOW_FLOOR)
        ccx, ccy = part["centre"]
        half_w = int(max(ccx - xs.min(), xs.max() - ccx)) + 1
        half_h = int(max(ccy - ys.min(), ys.max() - ccy)) + 1
        x0, x1 = int(ccx - half_w), int(ccx + half_w)
        y0, y1 = int(ccy - half_h), int(ccy + half_h)
        pad_x0, pad_y0 = max(0, -x0), max(0, -y0)
        crop = owned[max(0, y0):min(height, y1), max(0, x0):min(width, x1)]
        if pad_x0 or pad_y0 or crop.shape[0] != y1 - y0 or crop.shape[1] != x1 - x0:
            padded = np.zeros((y1 - y0, x1 - x0, 4), dtype=np.uint8)
            padded[pad_y0:pad_y0 + crop.shape[0], pad_x0:pad_x0 + crop.shape[1]] = crop
            crop = padded

        Image.fromarray(crop, "RGBA").save(os.path.join(out_dir, f"{name}.png"))
        for expression, colour in tints.items():
            Image.fromarray(_tint(crop, colour), "RGBA").save(
                os.path.join(out_dir, f"{name}__{expression}.png"))
        anchors[name] = {
            "anchor_x": ccx / width,
            "anchor_y": ccy / height,
            "width_px": crop.shape[1],
            "height_px": crop.shape[0],
        }
        print(f"{name:12s} {crop.shape[1]:4d}x{crop.shape[0]:4d}px "
              f"anchor=({anchors[name]['anchor_x']:.4f}W, {anchors[name]['anchor_y']:.4f}H)")

    # Placeholder mouths, derived from hers.
    smile = Image.open(os.path.join(out_dir, "mouth_smile.png"))
    for key, (sx, sy) in _MOUTH_PLACEHOLDERS.items():
        scaled = smile.resize((max(1, int(smile.width * sx)), max(1, int(smile.height * sy))),
                               Image.LANCZOS)
        scaled.save(os.path.join(out_dir, f"{key}.png"))
        arr = np.array(scaled)
        for expression, colour in tints.items():
            Image.fromarray(_tint(arr, colour), "RGBA").save(
                os.path.join(out_dir, f"{key}__{expression}.png"))
        anchors[key] = dict(anchors["mouth_smile"], width_px=scaled.width, height_px=scaled.height)
        print(f"{key:12s} {scaled.width:4d}x{scaled.height:4d}px  (PLACEHOLDER, scaled from mouth_smile)")

    content = np.argwhere(lum > _COMPONENT_THRESHOLD)
    meta = {
        "source": os.path.basename(args.source),
        "source_size": [width, height],
        # The face's own bounding box, which is what gets fitted to the
        # panel -- NOT the canvas, which has large empty margins and a
        # different aspect ratio (2.00 vs the panel's 1.67).
        "content_box": [int(content[:, 1].min()), int(content[:, 0].min()),
                         int(content[:, 1].max()), int(content[:, 0].max())],
        "parts": anchors,
        "placeholders": sorted(_MOUTH_PLACEHOLDERS),
    }
    with open(os.path.join(out_dir, "anchors.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)
    print(f"\nwrote {len(os.listdir(out_dir))} files to {out_dir}")


if __name__ == "__main__":
    main()
