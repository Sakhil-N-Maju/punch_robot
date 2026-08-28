#!/usr/bin/env python3
"""Run every unit test in this folder. No pytest needed (same reasoning as
Emotion/tests/run_all.py -- aarch64 wheels and extra dev deps on the board
are a cost we don't need to pay for this).

    python3 tests/run_all.py

These are the tests that do NOT need a microphone, speaker, Vosk model, or
Piper binary -- everything here runs against MockRecognizer/MockTTS/MockMic
or pure logic (vad.py's segmenter, protocol.py's parsing). The one real
third-party dependency these tests need is `websockets` (for
test_ws_server.py's end-to-end run against a real socket) -- if it's not
installed, that file's tests fail loudly with an ImportError rather than
being silently skipped, so a missing dependency doesn't look like a pass.
Everything that needs real hardware is listed in README "What could not be
verified here".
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
