#!/usr/bin/env python3
"""Is search by meaning better than search by matching words? Needs Ollama with
all-minilm. Writes matching_result.txt.

The mix weight and the refusal threshold are picked on the dev rows only; the
held-out and site rows are for reporting.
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

EVAL = os.path.join(HERE, "..", "..", "eval")


def rows(name):
    with open(os.path.join(EVAL, name), encoding="utf-8") as fh:
        return [line.rstrip("\r\n").split("\t") for line in fh
                if line.strip() and not line.startswith("#")]


def measure(kind, weight=0.5):
    config = Config(embedder=kind, mix_weight=weight, min_score=-1.0)
    corpus = build_corpus(config)
    corpus = corpus[0] if isinstance(corpus, tuple) else corpus
    embedder = get_embedder(config)
    retriever = Retriever(VectorIndex.build(corpus, embedder), embedder, config)

    asked = {"dev": [], "heldout": [], "site": []}  # (best score, right fact found)
    for split, question, expected in rows("retrieval.tsv"):
        found = retriever.retrieve(question)
        hit = any(e in found.context_text() for e in expected.split("|"))
        asked[split].append((found.best_score, hit))
    # Questions that have nothing to do with the college: the gate should refuse.
    off = {split: [retriever.retrieve(q).best_score
                   for label, q in rows(split + ".tsv") if label == "general"]
           for split in ("dev", "heldout")}
    return asked, off


def best_gate(asked, off):
    def score(gate):
        return (sum(hit and best >= gate for best, hit in asked["dev"])
                + sum(best < gate for best in off["dev"]) * 0.5)
    return max((g / 100 for g in range(5, 71)), key=score)


def report(label, asked, off, gate):
    def hits(split):
        return "%d/%d" % (sum(h and b >= gate for b, h in asked[split]), len(asked[split]))

    def refused(split):
        return "%d/%d" % (sum(b < gate for b in off[split]), len(off[split]))

    return "%-18s gate %.2f | right fact: dev %s, held-out %s, site %s | off-topic refused: dev %s, held-out %s" % (
        label, gate, hits("dev"), hits("heldout"), hits("site"), refused("dev"), refused("heldout"))


def main():
    lines = []
    asked, off = measure("hashing")
    lines.append(report("words (now)", asked, off, Config(embedder="hashing").min_score))
    lines.append(report("words, new gate", asked, off, best_gate(asked, off)))
    asked, off = measure("ollama")
    lines.append(report("meaning", asked, off, best_gate(asked, off)))
    mixes = []
    for weight in (0.3, 0.5, 0.7):
        asked, off = measure("mixed", weight)
        gate = best_gate(asked, off)
        dev = sum(h and b >= gate for b, h in asked["dev"]) + sum(b < gate for b in off["dev"]) * 0.5
        mixes.append((dev, weight, asked, off, gate))
    _, weight, asked, off, gate = max(mixes, key=lambda m: m[0])
    lines.append(report("both, words %.1f" % weight, asked, off, gate))

    text = "\n".join(lines) + "\n"
    print(text)
    with open(os.path.join(HERE, "..", "matching_result.txt"), "w", encoding="utf-8") as fh:
        fh.write(text)


if __name__ == "__main__":
    main()
