#!/usr/bin/env python3
"""punch-ragd -- the kiosk chat's retrieval-augmented fallback service.

    python3 ragd.py                 # serve on ws://127.0.0.1:8767
    python3 ragd.py --mock          # same, with a mock model (no download)
    python3 ragd.py --ask "..."     # answer one question and exit
    python3 ragd.py --selftest      # build corpus + index in memory, no serve

Startup order matters and is deliberate:

  1. Load the index. If it is missing or was built by a different embedder,
     the service still starts and still serves -- answering every question
     with the fallback sentence -- rather than failing to start. A kiosk with
     a degraded chat is a working kiosk; a crash-looping unit under systemd
     takes the Ask Punch panel down with it, and the rule engine that does
     99% of the work does not need this service at all.
  2. Check the model server. A warning, never a failure, for the same reason.
  3. Only then sd_notify READY=1, once the socket is actually listening
     (matches emotion.service / punch-speechd.service / punch-greetingd).
"""

import argparse
import asyncio
import logging
import os
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config as config_mod       # noqa: E402
import index as index_mod         # noqa: E402
import sdnotify                   # noqa: E402
from answer import AnswerEngine   # noqa: E402
from embedder import get_embedder  # noqa: E402
from llm_client import get_client  # noqa: E402
from retriever import Retriever   # noqa: E402
from server import RagServer, serve  # noqa: E402

log = logging.getLogger("ragd")


def _setup_logging(level):
    logging.basicConfig(
        level=getattr(logging, str(level).upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def build_engine(cfg, mock=False, in_memory=False):
    """Assemble the pipeline. Returns (engine, ready, note)."""
    embedder = get_embedder(cfg)

    if in_memory:
        # --selftest / --ask on a machine with no built index: ingest and embed
        # on the spot. Fine for a few hundred chunks, far too slow to do at
        # every service start, which is why the daemon path loads from disk.
        from ingest import build_corpus
        corpus = build_corpus(cfg)
        vindex = index_mod.VectorIndex.build(corpus, embedder)
        note = f"built {len(corpus)} chunks in memory"
    else:
        try:
            vindex = index_mod.VectorIndex.load(cfg.index_dir, embedder)
            note = f"loaded {len(vindex)} chunks from {cfg.index_dir}"
        except index_mod.IndexError_ as exc:
            log.error("index unavailable: %s", exc)
            return None, False, str(exc)

    retriever = Retriever(vindex, embedder, cfg)
    llm = get_client(cfg, mock=mock)
    engine = AnswerEngine(retriever, llm, cfg)
    return engine, True, note


def _warn_about_model(cfg, engine, mock):
    if mock:
        log.info("mock model in use -- replies are extractive, not generated")
        return
    if not cfg.llm_enabled:
        log.warning(
            "RAG_LLM_ENABLED is off: retrieval runs, generation does not, so "
            "every question falls back. This is the safe default -- set "
            "RAG_LLM_ENABLED=1 once a model server is up and you have read "
            "README.md 'The safety argument'.")
        return
    if not engine.llm.health():
        log.warning("no model provider configured -- copy providers.example.json "
                    "to providers.json and set the API keys it names")
    else:
        log.info("model providers, in order: %s", engine.llm.model)


def cmd_ask(cfg, question, mock, in_memory):
    engine, ready, note = build_engine(cfg, mock=mock, in_memory=in_memory)
    if not ready:
        print(f"index unavailable: {note}", file=sys.stderr)
        return 2
    log.info("%s", note)
    _warn_about_model(cfg, engine, mock)
    answer = engine.answer(question)
    print()
    print(answer.reply)
    print()
    print(f"  route    : {answer.route}")
    print(f"  grounded : {answer.grounded}")
    print(f"  reason   : {answer.reason}")
    print(f"  score    : {answer.best_score:.3f}")
    print(f"  latency  : {answer.latency_ms} ms")
    if answer.unsupported:
        print(f"  DISCARDED unsupported claims: {answer.unsupported}")
    for src in answer.sources:
        print(f"  source   : {src}")
    return 0


def cmd_serve(cfg, mock):
    engine, ready, note = build_engine(cfg, mock=mock)
    if ready:
        log.info("%s", note)
        _warn_about_model(cfg, engine, mock)
    else:
        # Serve anyway with a fallback-only engine -- see the module docstring.
        # RagServer never calls .answer() when ready=False, so this object only
        # ever supplies the sentence a visitor sees.
        import answer as answer_mod

        class _Degraded:
            fallback_text = answer_mod._GENERIC_FALLBACK

        engine = _Degraded()

    server = RagServer(engine, cfg, ready=ready)
    stop = threading.Event()

    def watchdog_loop():
        # This service has no continuous frame loop to prove liveness (same
        # situation as punch-greetingd and punch-speechd), so it pets on a
        # fixed timer. It runs in a thread, not the event loop, so a wedged
        # generation still stops the pets and systemd still restarts us.
        while not stop.wait(cfg.watchdog_interval_s / 2):
            sdnotify.watchdog()

    def on_ready():
        sdnotify.status(f"ready ({note})" if ready else "degraded (no index)")
        sdnotify.ready()
        threading.Thread(target=watchdog_loop, daemon=True).start()

    try:
        asyncio.run(serve(server, cfg.ws_host, cfg.ws_port, on_ready=on_ready))
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        sdnotify.stopping()
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="punch-ragd")
    parser.add_argument("--mock", action="store_true",
                        help="use the extractive mock model (no download)")
    parser.add_argument("--ask", metavar="QUESTION",
                        help="answer one question and exit")
    parser.add_argument("--in-memory", action="store_true",
                        help="ingest and embed at startup instead of loading "
                             "a built index (for --ask/--selftest)")
    parser.add_argument("--selftest", action="store_true",
                        help="build the corpus and index, report, and exit")
    args = parser.parse_args(argv)

    cfg = config_mod.load()
    _setup_logging(cfg.log_level)

    if args.selftest:
        from ingest import build_corpus
        from chunks import validate
        corpus = build_corpus(cfg)
        problems = validate(corpus)
        print(f"corpus: {len(corpus)} chunks from {cfg.content_js}")
        kinds = {}
        for c in corpus:
            kinds[c.kind] = kinds.get(c.kind, 0) + 1
        for kind, n in sorted(kinds.items()):
            print(f"  {kind:<14} {n}")
        if problems:
            print("\nPROBLEMS:")
            for p in problems:
                print(f"  {p}")
            return 1
        embedder = get_embedder(cfg)
        vindex = index_mod.VectorIndex.build(corpus, embedder)
        print(f"index: {len(vindex)} vectors, dim {vindex.dim}, "
              f"embedder {vindex.fingerprint}")
        return 0

    if args.ask:
        return cmd_ask(cfg, args.ask, args.mock,
                       args.in_memory or not index_mod.index_exists(cfg.index_dir))

    return cmd_serve(cfg, args.mock)


if __name__ == "__main__":
    sys.exit(main())
