#!/usr/bin/env python3
"""Download the 2026 fee sheets and scholarship list the crawl left out.

Saved to data/site_raw/fees/ (gitignored) for a person to review.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from crawl_site import MAX_PDF, fetch  # noqa: E402

BASE = "https://www.adishankara.ac.in/images/files/"
SHEETS = (
    "1174/FeeStructure2026BtechAdmission.pdf",
    "1161/M.TechFeeStructure_2026-27.pdf",
    "1170/MCA_FeesStructure2026.pdf",
    "750/ScholarshipList.pdf",
)


def main():
    out = os.path.join(os.path.dirname(HERE), "data", "site_raw", "fees")
    os.makedirs(out, exist_ok=True)
    failed = 0
    for path in SHEETS:
        name = path.split("/")[-1]
        try:
            _, _, body = fetch(BASE + path, MAX_PDF)
            if body[:5] != b"%PDF-":
                raise ValueError("not a PDF")
        except Exception as e:
            print("FAILED  %s  %s" % (name, e))
            failed += 1
            continue
        with open(os.path.join(out, name), "wb") as fh:
            fh.write(body)
        print("saved   %s (%d KB)" % (name, len(body) // 1024))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
