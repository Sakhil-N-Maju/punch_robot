#!/usr/bin/env python3
"""Run every unit test in this folder. No pytest needed (same reasoning as
Emotion/tests/run_all.py and Speech/tests/run_all.py).

    python3 tests/run_all.py

Everything here is pure logic (protocol.py's encode/message builders,
face_client.py's GreetingDecider) -- no zmq, no websockets, no running
Emotion/ instance, no board. server.py itself has no dedicated test file:
its only non-trivial logic (GreetingBridge.run()'s dispatch) is a thin
wrapper around GreetingDecider, already covered here, plus `websockets`
library calls this suite doesn't re-test -- see server.py's own docstring.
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
