#!/usr/bin/env python3
"""Measure this pipeline on the board it will actually run on.

    python3 tools/benchmark.py --retrieval-only     # no model needed
    python3 tools/benchmark.py                      # full, needs a served model

This is the harness for ARCHITECTURE.md section 8 item 11, which is still open:
*"can AXON run continuous face detection alongside one short burst of
small-LLM inference per question?"* -- and its fallback, one of the two spare
Raspberry Pi 5 units. Nothing in this repo can answer that, because no board
has been benchmarked and no camera has been bought. This script is what
answers it, on the day the hardware is in the room.

**How to run it so the number means something.** Run it twice on AXON:

    1. Idle:  emotion.service stopped.
    2. Loaded: `sudo systemctl start emotion.service` and confirm it is
       actually processing frames first (Emotion/README.md's own verification
       steps), then run this again.

The gap between those two numbers is the answer. The idle number on its own
tells you almost nothing about the deployed system, because the whole question
is contention -- and specifically contention for the NPU/CPU that face
detection is holding continuously.

**This script does not print a verdict**, on purpose. What counts as
acceptable is a judgement about a visitor standing at a kiosk, not a
threshold this file gets to invent -- and Emotion/README.md's "What could not
be verified here" discipline applies: measured numbers go in the notes, guesses
do not. It reports p50/p90/p95 and the slowest run; the team decides.
"""

import argparse
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config as config_mod   # noqa: E402
import index as index_mod     # noqa: E402
from embedder import get_embedder  # noqa: E402
from llm_client import LLMError, get_client  # noqa: E402
from retriever import Retriever    # noqa: E402
from answer import AnswerEngine    # noqa: E402

QUESTIONS = [
    "Where is the library?",
    "Who is the HOD of computer science?",
    "How do I apply for admission?",
    "What is the admissions phone number?",
    "Is there a hostel on campus?",
    "What events are coming up?",
    "What B.Tech programmes does the college offer?",
    "Tell me about the AI and Data Science department",
    "Where is the college located?",
    "What clubs can students join?",
]


def _stats(label, samples):
    if not samples:
        print(f"{label}: no samples")
        return
    s = sorted(samples)
    def pct(p):
        return s[min(len(s) - 1, int(round((p / 100.0) * (len(s) - 1))))]
    print(f"{label}:")
    print(f"    n     {len(s)}")
    print(f"    mean  {statistics.mean(s):8.1f} ms")
    print(f"    p50   {pct(50):8.1f} ms")
    print(f"    p90   {pct(90):8.1f} ms")
    print(f"    p95   {pct(95):8.1f} ms")
    print(f"    max   {s[-1]:8.1f} ms")


def main(argv=None):
    ap = argparse.ArgumentParser(description="benchmark punch-ragd")
    ap.add_argument("--retrieval-only", action="store_true",
                    help="skip generation (no model server needed)")
    ap.add_argument("--repeat", type=int, default=3,
                    help="passes over the question set (default 3)")
    ap.add_argument("--warmup", type=int, default=1,
                    help="untimed passes first (default 1) -- the first "
                         "embed and the first generation are both far slower "
                         "than steady state and would skew p50")
    args = ap.parse_args(argv)

    cfg = config_mod.load()
    print(f"embedder    : {cfg.embedder}")
    if cfg.embedder == "hashing":
        print("  NOTE: the hashing embedder is pure Python and much cheaper "
              "than\n        sentence-transformers. Embedding timings below "
              "are NOT\n        representative of the deployed configuration.")
    embedder = get_embedder(cfg)
    vindex = index_mod.VectorIndex.load(cfg.index_dir, embedder)
    print(f"index       : {len(vindex)} chunks, dim {vindex.dim}")
    retriever = Retriever(vindex, embedder, cfg)

    engine = None
    if not args.retrieval_only:
        if not cfg.llm_enabled:
            print("\nRAG_LLM_ENABLED is off -- run with RAG_LLM_ENABLED=1 to "
                  "benchmark generation, or pass --retrieval-only.",
                  file=sys.stderr)
            return 2
        llm = get_client(cfg)
        print(f"model       : {cfg.llm_model} at {cfg.llm_base_url}")
        if not llm.health():
            print("\nNo model server answering. Start llama-server or ollama "
                  "first, or pass --retrieval-only.", file=sys.stderr)
            return 2
        engine = AnswerEngine(retriever, llm, cfg)

    for _ in range(max(0, args.warmup)):
        for q in QUESTIONS:
            (engine.answer(q) if engine else retriever.retrieve(q))

    retrieval_ms, total_ms, refusals, ungrounded = [], [], 0, 0
    for _ in range(args.repeat):
        for q in QUESTIONS:
            t0 = time.monotonic()
            res = retriever.retrieve(q)
            retrieval_ms.append((time.monotonic() - t0) * 1000)
            if engine is None:
                if res.refused:
                    refusals += 1
                continue
            t0 = time.monotonic()
            try:
                ans = engine.answer(q)
            except LLMError as exc:
                print(f"  model error on {q!r}: {exc}", file=sys.stderr)
                continue
            total_ms.append((time.monotonic() - t0) * 1000)
            if not ans.grounded:
                refusals += 1
            if ans.unsupported:
                ungrounded += 1

    print()
    _stats("retrieval (embed + search)", retrieval_ms)
    if engine is not None:
        _stats("end-to-end (retrieve + generate + verify)", total_ms)
    n = len(QUESTIONS) * args.repeat
    print(f"\nrefused/fell back : {refusals}/{n}")
    if engine is not None:
        print(f"discarded as ungrounded : {ungrounded}/{n}")
        print("\nA high ungrounded count is a model/quantization problem, not "
              "a bug:\nthe guard is working. Try a larger model or a less "
              "aggressive quant\nbefore weakening RAG_REQUIRE_GROUNDED_NUMBERS.")
    print("\nRecord these numbers in Kiosk/notes.md with the board, the quant, "
          "and\nwhether emotion.service was running. An unlabelled latency "
          "number is\nnot evidence of anything.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
