#!/usr/bin/env python3
"""Enrol several people in one pass from a folder of photos.

Two folder layouts are supported and auto-detected -- use whichever is
easier to produce:

    photos/
      Alice/
        front.jpg
        left.jpg
      Bob/
        photo.jpg

    photos/
      Alice_1.jpg
      Alice_2.jpg
      Bob.jpg

One subfolder per person (multiple photos each), OR flat files directly in
the folder named after the person, with an optional trailing counter
(`_1`/`-1`/` (1)`) when there is more than one photo of the same person. The
subfolder layout is the same one `calibrate_threshold.py --validation`
already expects, so the same photo set can often serve both scripts.

    python3 tools/bulk_enroll.py --folder ./photos --dry-run
    python3 tools/bulk_enroll.py --folder ./photos \
        --consent-by "Emo" --consent-note "batch import, lab, 2026-08-25"

Always run `--dry-run` first. It prints exactly who was discovered and how
many photos each person has, and runs every quality gate, without writing
anything -- the only way to catch "oops, two people's photos got grouped
together" or a bad photo before it is baked into the gallery.

WHAT THIS DOES NOT CHANGE: every photo still has to individually pass every
gate in enroll.py (face found, ≥112px, not a profile, sharp, not
over/under-exposed) -- averaging combines good views, it does not launder a
bad one through several good ones. A person whose photos fail is skipped and
reported; it does not abort the rest of the batch.

CONSENT, READ THIS: `--consent-by` here applies to the WHOLE batch, recorded
once. `enroll.py`'s single/multi-photo path asks for consent per person on
purpose (see README "Consent policy") because the production robot gallery
must never contain someone who did not personally agree to be recognised.
This bulk tool exists for standing up a LOCAL TEST gallery quickly (a
laptop, `EMOTION_BACKEND=onnx`, no board) where the person running it
already has each photo's subject's agreement in hand -- it is not a way to
skip that agreement for the gallery the robot actually runs against. If in
doubt, enrol the real robot's gallery one person at a time with enroll.py.
"""

import argparse
import datetime as _dt
import os
import re
import sys

IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".bmp", ".webp")

# Matches a trailing "_1", "-1", " (1)", "_02", etc. so multiple photos of
# the same person can be flat files in one folder rather than needing a
# subfolder each. Deliberately simple: a real name that happens to end in a
# bare number ("Room 2") will be mis-split -- discover_people() is meant to
# be checked with --dry-run before anything is written, precisely so a
# mis-grouping like that is caught by a human, not guessed around here.
_COUNTER_RE = re.compile(r"^(.*?)[ _-]\(?(\d+)\)?$")


def _strip_counter_suffix(stem):
    m = _COUNTER_RE.match(stem)
    return m.group(1).strip() if m else stem


def discover_people(folder):
    """Group image files under `folder` into {person_name: [sorted paths]}.

    Pure and filesystem-only (no cv2, no models) so it can be unit tested
    without images -- see tests/test_bulk_enroll.py.
    """
    people = {}

    for entry in sorted(os.listdir(folder)):
        sub = os.path.join(folder, entry)
        if os.path.isdir(sub):
            photos = sorted(
                os.path.join(sub, f) for f in os.listdir(sub)
                if f.lower().endswith(IMAGE_EXTS))
            if photos:
                people[entry] = photos

    flat_files = sorted(
        f for f in os.listdir(folder)
        if os.path.isfile(os.path.join(folder, f)) and f.lower().endswith(IMAGE_EXTS))
    for fname in flat_files:
        stem = os.path.splitext(fname)[0]
        name = _strip_counter_suffix(stem)
        people.setdefault(name, []).append(os.path.join(folder, fname))

    return {name: sorted(photos) for name, photos in people.items()}


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--folder", required=True, help="folder of photos, see layouts above")
    ap.add_argument("--consent-by", help="who granted consent for EVERY person in this "
                                        "batch -- read the CONSENT section above first")
    ap.add_argument("--consent-note", default="")
    ap.add_argument("--replace", action="store_true", help="overwrite existing entries")
    ap.add_argument("--dry-run", action="store_true",
                    help="show who would be enrolled and run quality gates only")
    args = ap.parse_args()

    people = discover_people(args.folder)
    if not people:
        print(f"no photos found under {args.folder} (looked for {', '.join(IMAGE_EXTS)})")
        return 1

    print(f"discovered {len(people)} people under {args.folder}:")
    for name, photos in sorted(people.items()):
        print(f"  {name!r}: {len(photos)} photo(s)")
    print()

    if not args.dry_run and not args.consent_by:
        ap.error("--consent-by is required to enrol (use --dry-run to preview first)")

    sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
    import backends  # noqa: E402
    from config import Config  # noqa: E402
    from enroll import assess, enrol_person, QualityError  # noqa: E402
    from gallery import Gallery  # noqa: E402
    from recogniser import Recogniser  # noqa: E402

    cfg = Config()
    detector = backends.make_detector(cfg)

    if args.dry_run:
        print("DRY RUN -- checking quality gates only, nothing will be written.\n")
        ok, failed = [], []
        for name, photos in sorted(people.items()):
            for photo in photos:
                label = f"{name!r} ({os.path.basename(photo)})"
                try:
                    assess(photo, detector, cfg)
                    print(f"  ACCEPT  {label}")
                    ok.append(label)
                except QualityError as exc:
                    print(f"  REJECT  {label}: {exc}")
                    failed.append(label)
        detector.close()
        print(f"\n{len(ok)} photo(s) would pass, {len(failed)} would not.")
        return 1 if failed else 0

    rec = Recogniser(backends.make_recogniser(cfg), cfg.embedding_dim,
                     cfg.min_dynamic_range)
    from emotion_service import model_fingerprint
    gal = Gallery(cfg.gallery_path, model_fingerprint(cfg),
                  threshold=cfg.match_threshold, margin=cfg.match_margin)

    consent = {
        "granted_by": args.consent_by,
        "recorded_at": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "note": args.consent_note or "",
    }

    enrolled, skipped = [], []
    for name, photos in sorted(people.items()):
        print(f"--- {name} ({len(photos)} photo(s)) ---")
        try:
            enrol_person(cfg, detector, rec, gal, name, photos, consent,
                        replace=args.replace)
            enrolled.append(name)
        except QualityError as exc:
            print(f"SKIPPED {name!r}: {exc}", file=sys.stderr)
            skipped.append(name)
        print()

    detector.close()
    rec.backend.close()

    print(f"enrolled {len(enrolled)}/{len(people)} people into {cfg.gallery_path}: "
          f"{', '.join(enrolled) or '(none)'}")
    if skipped:
        print(f"skipped {len(skipped)}: {', '.join(skipped)} -- see REJECT reasons above",
              file=sys.stderr)
    if gal.threshold is None and enrolled:
        print("NOTE: no calibrated threshold yet -- run calibrate_threshold.py "
              "or nobody will ever match.")
    return 1 if skipped else 0


if __name__ == "__main__":
    sys.exit(main())
