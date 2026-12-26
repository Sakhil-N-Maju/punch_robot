#!/usr/bin/env python3
"""Does the search return the fact that answers each question? No model needed.

    python3 tools/retrieval_eval.py              # scores; lists dev misses
    RAG_EMBEDDER=... python3 tools/retrieval_eval.py   # compare another search

Tune on the dev rows only. Held-out misses are not listed, on purpose.
"site" rows ask about facts added from the college website.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from config import Config  # noqa: E402
from embedder import get_embedder  # noqa: E402
from index import VectorIndex  # noqa: E402
from ingest import build_corpus  # noqa: E402
from retriever import Retriever  # noqa: E402


def main():
    config = Config()
    corpus = build_corpus(config)
    corpus = corpus[0] if isinstance(corpus, tuple) else corpus
    embedder = get_embedder(config)
    retriever = Retriever(VectorIndex.build(corpus, embedder), embedder, config)
    path = os.path.join(HERE, "..", "..", "eval", "retrieval.tsv")
    with open(path, encoding="utf-8") as fh:
        rows = [line.rstrip("\r\n").split("\t") for line in fh if line.strip()]
    for name in ("dev", "heldout", "site"):
        misses, total = [], 0
        for split, question, expected in rows:
            if split != name:
                continue
            total += 1
            found = retriever.retrieve(question)
            text = found.context_text()
            if found.refused or not any(e in text for e in expected.split("|")):
                misses.append(question)
        print(f"{name}: {total - len(misses)}/{total} questions got the right fact")
        if name == "dev":
            for question in misses:
                print("   missed:", question)


if __name__ == "__main__":
    main()
