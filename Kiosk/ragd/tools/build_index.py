#!/usr/bin/env python3
"""Rebuild the retrieval index from verified content. The auto-update path.

    python3 tools/build_index.py                # ingest, embed, write
    python3 tools/build_index.py --dry-run      # ingest and report, write nothing
    python3 tools/build_index.py --report       # + score the kiosk's own
                                                #   suggested questions
    python3 tools/build_index.py --if-changed   # rebuild only if content moved

ARCHITECTURE.md section 5 calls for "a scheduled local re-ingestion script
rebuilding the vector index, no paid service". This is that script;
punch-ragd-reindex.timer runs it (see the unit files next to this folder's
service file). ``--if-changed`` exists so the timer can run often and cheaply:
it hashes the corpus and skips the embed step when nothing moved, which
matters once the real embedder is in use on the board.

**Rebuilds are atomic.** The new index is written to a temporary directory and
moved into place, so punch-ragd never loads an index that is half-written --
a running service holds its index in memory and only re-reads on restart, but
a timer firing during a restart would otherwise be able to hit exactly that
window.

**A rebuild is allowed to fail loudly.** If ingestion breaks (someone edits
asietContent.js into something node cannot import), this exits non-zero and
leaves the previous index in place. The kiosk then keeps answering from
yesterday's verified content, which is the right failure: stale-but-checked
beats missing, and beats half-ingested by a wide margin.
"""

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import chunks as chunks_mod   # noqa: E402
import config as config_mod   # noqa: E402
from embedder import get_embedder  # noqa: E402
from index import VectorIndex     # noqa: E402
from ingest import IngestError, build_corpus  # noqa: E402

STAMP = "corpus.sha256"


def corpus_digest(corpus):
    h = hashlib.sha256()
    for c in sorted(corpus, key=lambda c: c.id):
        h.update(f"{c.id}|{c.text}".encode("utf-8"))
    return h.hexdigest()


def read_stamp(index_dir):
    try:
        with open(os.path.join(index_dir, STAMP), encoding="utf-8") as fh:
            return fh.read().strip()
    except OSError:
        return None


def main(argv=None):
    ap = argparse.ArgumentParser(description="rebuild the punch-ragd index")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--report", action="store_true",
                    help="score the kiosk's SUGGESTED_QUESTIONS against the "
                         "new index, to sanity-check RAG_MIN_SCORE")
    ap.add_argument("--if-changed", action="store_true",
                    help="skip the rebuild when the corpus is unchanged")
    args = ap.parse_args(argv)

    cfg = config_mod.load()
    print(f"content : {cfg.content_js}")
    print(f"sources : {cfg.sources_dir}"
          f"{'' if os.path.isdir(cfg.sources_dir) else '  (absent, skipped)'}")

    try:
        corpus = build_corpus(cfg)
    except IngestError as exc:
        print(f"\nINGEST FAILED: {exc}", file=sys.stderr)
        print("Previous index (if any) left untouched.", file=sys.stderr)
        return 1

    problems = chunks_mod.validate(corpus)
    kinds = {}
    for c in corpus:
        kinds[c.kind] = kinds.get(c.kind, 0) + 1
    print(f"\ncorpus  : {len(corpus)} chunks")
    for kind, n in sorted(kinds.items()):
        print(f"   {kind:<14} {n}")
    if problems:
        print("\nPROBLEMS:", file=sys.stderr)
        for p in problems:
            print(f"   {p}", file=sys.stderr)
        return 1

    digest = corpus_digest(corpus)
    if args.if_changed and read_stamp(cfg.index_dir) == digest:
        print("\ncorpus unchanged; nothing to rebuild.")
        return 0

    if args.dry_run:
        print("\n--dry-run: nothing written.")
        return 0

    embedder = get_embedder(cfg)
    print(f"\nembedder: {embedder.fingerprint()}")
    vindex = VectorIndex.build(corpus, embedder)

    tmp = tempfile.mkdtemp(prefix="ragd-index-", dir=os.path.dirname(
        os.path.abspath(cfg.index_dir)) or ".")
    try:
        vindex.save(tmp)
        with open(os.path.join(tmp, STAMP), "w", encoding="utf-8") as fh:
            fh.write(digest)
        # Atomic-enough swap: move the old aside, move the new in, then drop
        # the old. os.replace() cannot be used on a non-empty directory.
        old = cfg.index_dir + ".old"
        if os.path.isdir(old):
            shutil.rmtree(old, ignore_errors=True)
        if os.path.isdir(cfg.index_dir):
            os.rename(cfg.index_dir, old)
        os.rename(tmp, cfg.index_dir)
        shutil.rmtree(old, ignore_errors=True)
        tmp = None
    finally:
        if tmp and os.path.isdir(tmp):
            shutil.rmtree(tmp, ignore_errors=True)

    print(f"index   : {len(vindex)} vectors, dim {vindex.dim} -> {cfg.index_dir}")

    if args.report:
        _report(cfg, vindex, embedder)
    return 0


def _report(cfg, vindex, embedder):
    """Score the questions the kiosk itself suggests, plus deliberate
    off-topic ones. The on-topic scores should sit comfortably above
    RAG_MIN_SCORE and the off-topic ones clearly below it; if they overlap,
    the gate is not separating anything and the threshold needs work before
    generation is switched on."""
    from retriever import Retriever

    on_topic = [
        "Where is the library?",
        "Who is the HOD of CSE?",
        "What's the next college event?",
        "How do I apply for admission?",
        "What is the admissions phone number?",
        "Is there a hostel on campus?",
        "What B.Tech programmes are offered?",
        "When was the AI and Data Science department established?",
    ]
    off_topic = [
        "What is the capital of France?",
        "Write me a poem about the sea",
        "What are today's share prices?",
        "How do I fix my laptop's wifi?",
    ]
    r = Retriever(vindex, embedder, cfg)
    print(f"\nretrieval report (RAG_MIN_SCORE = {cfg.min_score:.2f})")
    print("  on-topic (want: above the threshold)")
    for q in on_topic:
        res = r.retrieve(q)
        flag = " " if not res.refused else "REFUSED"
        top = res.hits[0].chunk.title if res.hits else "-"
        print(f"    {res.best_score:5.3f} {flag:<8} {q}  ->  {top}")
    print("  off-topic (want: REFUSED)")
    for q in off_topic:
        res = r.retrieve(q)
        flag = "REFUSED" if res.refused else "!! ANSWERED"
        top = res.hits[0].chunk.title if res.hits else "-"
        print(f"    {res.best_score:5.3f} {flag:<11} {q}  ->  {top}")


if __name__ == "__main__":
    sys.exit(main())
