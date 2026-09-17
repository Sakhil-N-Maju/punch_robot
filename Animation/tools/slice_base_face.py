#!/usr/bin/env python3
"""Cut Emo's face renders into the separate parts the renderer needs, and
write them as straight-alpha PNGs plus an anchors.json.

Why this exists: the art arrives as flat 1774x887 RGB renders on opaque
black -- eyes, brows, pupils and mouth all baked into one image. The face
can't be drawn that way, because gaze, blink and breathing move the parts
independently every frame (see state.py). This tool cuts them apart.

It works at all only because the art is emissive-on-pure-black, which is
exactly premultiplied alpha against black. So:

    alpha  = max(r, g, b)          -- the glow's own falloff IS the alpha
    colour = pixel * 255 / alpha   -- un-premultiply back to the pure hue

...and blitting the result over a dark background reproduces the original
pixel for pixel, glow tail included. Nothing is guessed, redrawn, recoloured
or re-glowed. That is deliberate: the artwork's colour and glow are Emo's,
and this tool's job is to cut, not to restyle.

    python3 tools/slice_base_face.py art/

Re-run it whenever new art arrives. Needs Pillow, numpy and scipy --
dev-machine only, none of them at robot runtime.

`--tints` additionally writes per-expression recoloured copies of every
part. OFF by default, because Emo asked for her colour to be left alone:
with no tints, all four expression states wear the cyan she drew and the
renderer never recolours anything. Turning it on is what would give the
known-visitor greeting its gold eyes (see renderer_sprites.py).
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

_COMPONENT_THRESHOLD = 28   # separates the parts from each other, not their true edge
_MIN_AREA = 300
# Alpha under this is the glow's dead tail -- kept in the sprite, but not
# allowed to decide the crop box.
_GLOW_FLOOR = 2
# Anchors for the same part cut from two different renders must agree this
# closely (pixels), or the art has shifted between exports and the parts
# would no longer line up.
_ANCHOR_TOLERANCE_PX = 6

# Which render each part comes from, and the order the parts appear in when
# sorted top-to-bottom then left-to-right. Every name must be listed even if
# it isn't kept, because the order is how parts are identified.
#
# The open eye and its pupil come from neutral.png rather than
# base_face.png: in that render the pupil is a cleanly separate blob, while
# base_face.png's pupil sits close enough to the ring for the two to merge
# into one component. Same artwork either way.
SOURCES = (
    ("neutral.png",
     ["brow_left", "brow_right", "eye_left", "pupil_left", "eye_right", "pupil_right", "mouth_neutral"],
     ["brow_left", "brow_right", "eye_left", "pupil_left", "eye_right", "pupil_right", "mouth_neutral"]),
    ("big_smile.png",
     ["brow_left", "brow_right", "eye_left", "pupil_left", "eye_right", "pupil_right", "mouth_big_smile"],
     ["mouth_big_smile"]),
    ("closed_eyes.png",
     ["brow_left", "brow_right", "eye_closed_left", "eye_closed_right", "mouth_smile"],
     ["eye_closed_left", "eye_closed_right"]),
    ("base_face.png",
     ["brow_left", "brow_right", "eye_left", "eye_right", "mouth_smile"],
     ["mouth_smile"]),
)


def _straight_alpha(rgb_array):
    """Emissive-on-black -> straight RGBA. See module docstring."""
    alpha = rgb_array.max(axis=2)
    safe = np.maximum(alpha, 1)[..., None]
    rgb = np.clip(rgb_array * 255.0 / safe, 0, 255)
    return np.dstack([rgb, alpha]).astype(np.uint8)


def _find_parts(lum):
    """Locate each part and give it the glow that belongs to it.

    Two passes, because a box crop is not enough. The threshold finds the
    solid strokes, but each is surrounded by a wide glow reaching into its
    neighbours' boxes -- the first version of this tool cut the brow with
    the top of the eye's halo baked in, invisible in a still and obvious
    the moment the brow moved: a bright smear hanging under it.

    So: threshold for seeds, then assign EVERY pixel to its nearest seed
    with a distance transform. Overlapping haloes get split down the middle
    instead of double-counted, and no part carries a neighbour's light."""
    seeds, _ = ndimage.label(lum > _COMPONENT_THRESHOLD, structure=np.ones((3, 3)))
    keep = [i for i, sl in enumerate(ndimage.find_objects(seeds), start=1)
            if sl is not None and (seeds[sl] == i).sum() >= _MIN_AREA]
    for i in range(1, seeds.max() + 1):          # drop specks before the transform
        if i not in keep:
            seeds[seeds == i] = 0

    _, (iy, ix) = ndimage.distance_transform_edt(seeds == 0, return_indices=True)
    nearest = seeds[iy, ix]

    parts = []
    for i in keep:
        ys, xs = np.where(seeds == i)
        parts.append({
            "centre": ((xs.min() + xs.max()) / 2.0, (ys.min() + ys.max()) / 2.0),
            "mask": nearest == i,
            "sort": (int(ys.min()) // 200, int(xs.min())),
        })
    return sorted(parts, key=lambda p: p["sort"])


def _tint(rgba, target):
    """Recolour to `target` while keeping white pixels white.

    Saturation decides: a pure hue (the cyan stroke) takes the target
    colour outright, a neutral pixel (the white pupil) keeps its own, and
    partial saturation blends. Alpha is untouched, so the glow's shape and
    falloff are identical across every tint -- only the hue moves."""
    rgb = rgba[..., :3].astype(np.float32)
    hi, lo = rgb.max(axis=2), rgb.min(axis=2)
    sat = np.where(hi > 0, (hi - lo) / np.maximum(hi, 1), 0.0)[..., None]
    tinted = np.array(target, dtype=np.float32) * sat + rgb * (1.0 - sat)
    return np.dstack([np.clip(tinted, 0, 255), rgba[..., 3]]).astype(np.uint8)


def _crop(rgba, part, width, height):
    """Crop symmetrically around the SHAPE's centre, not around whatever box
    the glow occupies -- so the anchor keeps meaning "where this part sits"
    even where a neighbour's halo was split away and left it lopsided."""
    owned = rgba.copy()
    owned[..., 3] = np.where(part["mask"], owned[..., 3], 0)
    ys, xs = np.where(owned[..., 3] > _GLOW_FLOOR)
    ccx, ccy = part["centre"]
    half_w = int(max(ccx - xs.min(), xs.max() - ccx)) + 1
    half_h = int(max(ccy - ys.min(), ys.max() - ccy)) + 1
    x0, y0 = int(ccx - half_w), int(ccy - half_h)
    x1, y1 = int(ccx + half_w), int(ccy + half_h)

    out = np.zeros((y1 - y0, x1 - x0, 4), dtype=np.uint8)
    sx0, sy0 = max(0, x0), max(0, y0)
    sx1, sy1 = min(width, x1), min(height, y1)
    out[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0] = owned[sy0:sy1, sx0:sx1]
    return out, (ccx, ccy)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("art_dir", help="directory holding the renders named in SOURCES")
    parser.add_argument("--out", default=None, help="asset directory (default: <art_dir>/../assets)")
    parser.add_argument("--tints", action="store_true",
                         help="also write per-expression recoloured copies (off by default: "
                              "Emo's colour is left alone)")
    args = parser.parse_args(argv)

    art_dir = os.path.abspath(args.art_dir)
    out_dir = os.path.abspath(args.out or os.path.join(art_dir, "..", "assets"))
    os.makedirs(out_dir, exist_ok=True)

    anchors, canvas = {}, None
    for filename, order, keep in SOURCES:
        path = os.path.join(art_dir, filename)
        src = Image.open(path).convert("RGB")
        width, height = src.size
        if canvas is None:
            canvas = (width, height)
        elif (width, height) != canvas:
            raise SystemExit(f"{filename} is {width}x{height}, but {canvas[0]}x{canvas[1]} "
                              "was expected -- every render must share one canvas or the "
                              "parts won't line up")

        array = np.array(src).astype(np.float32)
        rgba = _straight_alpha(array)
        found = _find_parts(array.max(axis=2))
        if len(found) != len(order):
            raise SystemExit(f"{filename}: expected {len(order)} parts {order}, found "
                              f"{len(found)} -- the art's layout changed, update SOURCES")

        for name, part in zip(order, found):
            crop, (ccx, ccy) = _crop(rgba, part, width, height)
            anchor = {"anchor_x": ccx / width, "anchor_y": ccy / height,
                       "width_px": crop.shape[1], "height_px": crop.shape[0],
                       "source": filename}
            if name not in keep:
                # Not written, but still checked: if a shared part has moved
                # between renders, the composite would be subtly wrong and
                # nothing else would catch it.
                known = anchors.get(name)
                if known is not None:
                    drift = max(abs(known["anchor_x"] - anchor["anchor_x"]) * width,
                                 abs(known["anchor_y"] - anchor["anchor_y"]) * height)
                    if drift > _ANCHOR_TOLERANCE_PX:
                        print(f"  ! {name} sits {drift:.0f}px away in {filename} than in "
                               f"{known['source']} -- the renders may have drifted apart")
                continue

            Image.fromarray(crop, "RGBA").save(os.path.join(out_dir, f"{name}.png"))
            if args.tints:
                for expression, colour in EXPRESSION_EYE_COLOR.items():
                    Image.fromarray(_tint(crop, colour), "RGBA").save(
                        os.path.join(out_dir, f"{name}__{expression}.png"))
            anchors[name] = anchor
            print(f"{name:17s} {crop.shape[1]:4d}x{crop.shape[0]:4d}px  "
                  f"anchor=({anchor['anchor_x']:.4f}W, {anchor['anchor_y']:.4f}H)  <- {filename}")

    meta = {
        "canvas": list(canvas),
        "parts": anchors,
        "tinted": bool(args.tints),
        # Nothing is a placeholder any more -- every part below is drawn art.
        "placeholders": [],
    }
    with open(os.path.join(out_dir, "anchors.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)
    print(f"\n{len(anchors)} parts -> {out_dir}  (tints: {'on' if args.tints else 'off'})")


if __name__ == "__main__":
    main()
