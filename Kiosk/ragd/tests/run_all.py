#!/usr/bin/env python3
"""Run every unit test in this folder. No pytest needed (same reasoning as
Emotion/tests/run_all.py, Speech/tests/run_all.py and
Kiosk/greetingd/tests/run_all.py).

    python3 tests/run_all.py

Everything here runs with the standard library alone: the default hashing
embedder needs nothing, index.py has a pure-Python path when numpy is absent,
and generation is exercised through MockLLMClient. No model download, no
model server, no board.

One suite (test_ingest.py) additionally needs `node` on PATH, because
ingestion deliberately imports the kiosk's ES module rather than re-parsing it
(see tools/export_content.mjs). It skips itself with a clear message rather
than failing when node is missing -- same convention Speech/'s suite uses for
its hardware-only dependencies.
"""

import glob
import os
import runpy
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))


def main():
    failures = total = 0
    for path in sorted(glob.glob(os.path.join(HERE, "test_*.py"))):
        name = os.path.basename(path)
        mod = runpy.run_path(path)
        tests = {k: v for k, v in mod.items()
                 if k.startswith("test_") and callable(v)}
        for tname, fn in sorted(tests.items()):
            total += 1
            try:
                fn()
            except Exception:  # noqa: BLE001
                failures += 1
                print(f"FAIL {name}::{tname}")
                traceback.print_exc()
        print(f"  {name}: {len(tests)} tests")
    print(f"\n{total - failures}/{total} passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
