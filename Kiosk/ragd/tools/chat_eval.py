#!/usr/bin/env python3
"""Ask the real configured models the evaluation questions and time them.

    export GEMINI_API_KEY=...  GROQ_API_KEY=...
    cp providers.example.json providers.json
    python3 tools/chat_eval.py                      # the whole chain
    python3 tools/chat_eval.py --only onboard       # one provider by itself

Reports time to the first checked sentence (what the visitor waits for) and
total time, and writes every answer to a file for a person to mark. It cannot
judge whether a general answer is correct; you do that.
"""

import argparse
import csv
import os
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

from config import Config  # noqa: E402
from providers import ProviderChain  # noqa: E402
from ragd import build_engine  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--questions",
                        default=os.path.join(HERE, "..", "..", "eval", "dev.tsv"))
    parser.add_argument("--only", help="use just the provider with this name")
    parser.add_argument("--limit", type=int, default=40,
                        help="free tiers cap requests per day")
    parser.add_argument("--pause", type=float, default=6.5,
                        help="seconds between questions (free per-minute caps)")
    parser.add_argument("--out", default="chat_eval_results.tsv")
    args = parser.parse_args()

    engine, ready, note = build_engine(Config(llm_enabled=True), in_memory=True)
    if not ready:
        print(f"index unavailable: {note}", file=sys.stderr)
        return 2
    providers = engine.llm.providers
    if args.only:
        providers = [p for p in providers if p.name == args.only]
        engine.llm = ProviderChain(providers)
    if not providers:
        print("no provider configured (providers.json, API key variables)",
              file=sys.stderr)
        return 2

    with open(args.questions, encoding="utf-8") as fh:
        rows = [line.rstrip("\n").split("\t", 1) for line in fh if "\t" in line]
    # Only questions that reach this service: the kiosk rules answer the rest.
    rows = [r for r in rows if r[0] in ("campus", "general")][:args.limit]

    first_ms, total_ms, failed = [], [], 0
    with open(args.out, "w", encoding="utf-8", newline="") as fh:
        out = csv.writer(fh, delimiter="\t")
        out.writerow(["label", "question", "route", "provider", "reason",
                      "first_ms", "total_ms", "answer", "correct?"])
        for label, question in rows:
            start, first = time.monotonic(), []

            def heard(_text):
                if not first:
                    first.append((time.monotonic() - start) * 1000)

            engine.llm.last_used = None
            ans = engine.answer(question, on_sentence=heard)
            total_ms.append(ans.latency_ms)
            if first:
                first_ms.append(first[0])
            if ans.reason == "model_error":
                failed += 1
            out.writerow([label, question, ans.route, engine.llm.last_used or "",
                          ans.reason, int(first[0]) if first else "",
                          ans.latency_ms, ans.reply, ""])
            print(f"{ans.reason:<16} {ans.latency_ms:>6} ms  {question}")
            time.sleep(args.pause)

    def summary(name, values):
        if values:
            values = sorted(values)
            p95 = values[min(len(values) - 1, int(len(values) * 0.95))]
            print(f"{name}: median {statistics.median(values):.0f} ms, p95 {p95:.0f} ms")

    print(f"\n{len(rows)} questions, {failed} with no model answer")
    summary("first sentence", first_ms)
    summary("whole answer  ", total_ms)
    print(f"answers written to {args.out} -- mark the last column by hand")
    return 0


if __name__ == "__main__":
    sys.exit(main())
