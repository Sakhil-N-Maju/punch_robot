#!/usr/bin/env python3
"""Ask punch-ragd questions from a terminal, one per line.

    python3 tools/ask.py                 # interactive
    python3 tools/ask.py --mock          # no model needed
    echo "where is the library" | python3 tools/ask.py --mock

Talks to the pipeline directly, not over the WebSocket -- so it works with the
service stopped, and it prints the whole trace (why a question was refused,
what score it got, which claims were discarded) rather than the visitor-facing
reply alone. That trace is the point: when tuning RAG_MIN_SCORE or comparing
two models, the reply is the least informative part of the output.

For a single question, `python3 ragd.py --ask "..."` does the same thing
without the loop.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config as config_mod   # noqa: E402
import index as index_mod     # noqa: E402
from answer import AnswerEngine   # noqa: E402
from embedder import get_embedder  # noqa: E402
from llm_client import get_client  # noqa: E402
from retriever import Retriever    # noqa: E402


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    mock = "--mock" in argv

    cfg = config_mod.load()
    embedder = get_embedder(cfg)
    try:
        vindex = index_mod.VectorIndex.load(cfg.index_dir, embedder)
    except index_mod.IndexError_ as exc:
        print(f"{exc}", file=sys.stderr)
        return 2
    engine = AnswerEngine(Retriever(vindex, embedder, cfg),
                          get_client(cfg, mock=mock), cfg)

    print(f"{len(vindex)} chunks | embedder {cfg.embedder} | "
          f"llm {'mock' if mock else (cfg.llm_model if cfg.llm_enabled else 'OFF')} "
          f"| min_score {cfg.min_score}")
    print("Ask a question (Ctrl-D to quit).\n")

    for line in sys.stdin:
        query = line.strip()
        if not query:
            continue
        retrieval = engine.retriever.retrieve(query)
        answer = engine.answer(query)
        print(f"  {answer.reply}")
        print(f"    reason={answer.reason} grounded={answer.grounded} "
              f"score={answer.best_score:.3f} {answer.latency_ms}ms")
        for hit in retrieval.hits:
            print(f"    retrieved {hit.score:.3f}  {hit.chunk.title}")
        if answer.unsupported:
            print(f"    DISCARDED: {answer.unsupported}")
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
