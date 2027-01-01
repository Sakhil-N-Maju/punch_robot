"""Central config for punch-ragd (the kiosk chat's retrieval-augmented
fallback layer).

Same pattern as Emotion/config.py, Speech/config.py and
Kiosk/greetingd/config.py: everything overridable via environment variables
(RAG_*) so nothing machine-specific needs to be committed, and no import of
any sibling service's config -- punch-ragd is a fourth independently
deployable systemd service (see Kiosk/notes.md "Design decisions" for why
these don't share code).

The defaults here deliberately describe the SAFE configuration, not the
capable one:

  * ``min_score`` is set high enough that an off-topic question retrieves
    nothing and is refused before the model is ever called.
  * ``require_grounded_numbers`` is on, so a generated answer containing a
    phone number, email, URL, year or percentage that does not appear
    verbatim in the retrieved context is discarded (guards.py).
  * ``llm_enabled`` defaults to **False**. A fresh checkout retrieves and
    refuses; it does not generate. Turning generation on is a deliberate
    per-deployment act, because that is the moment this service stops being
    provably traceable to verified content -- see README.md "The safety
    argument".

Architecture/ARCHITECTURE.md section 5 records why the chat engine was
rule-based to begin with: on a public college kiosk every answer must be
traceable to a verified fact. This module is the knob-set that keeps that
true once a language model is in the loop.
"""

import os
from dataclasses import dataclass, field


def _env(name, default, cast=str):
    v = os.environ.get(f"RAG_{name}")
    if v is None:
        return default
    if cast is bool:
        return v.strip().lower() in ("1", "true", "yes", "on")
    return cast(v)


# Repo-relative paths. WorkingDirectory in punch-ragd.service is this folder,
# so these resolve the same under systemd and when run by hand.
_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.abspath(os.path.join(_HERE, "..", ".."))


@dataclass
class Config:
    # --- knowledge base -----------------------------------------------------
    # The kiosk's verified content module. ingest.py exports it to JSON via
    # node (tools/export_content.mjs) rather than re-parsing JS in Python, so
    # the index can never drift from what the detail panels actually show.
    content_js: str = _env(
        "CONTENT_JS",
        os.path.join(_REPO, "punch_kiosk", "src", "data", "asietContent.js"),
    )
    # Optional second source: a folder of hand-checked .md/.txt files (e.g.
    # pages saved from the official site and read by a human first). There is
    # deliberately NO live web crawler here -- see README.md "Why there is no
    # scraper".
    sources_dir: str = _env("SOURCES_DIR", os.path.join(_HERE, "data", "sources"))

    # Where the built index lands. Gitignored: it is a build artefact, and it
    # is derived data that must be rebuilt when content changes, not reviewed
    # in a diff.
    index_dir: str = _env("INDEX_DIR", os.path.join(_HERE, "data", "index"))

    # --- chunking -----------------------------------------------------------
    # Chunks here are built per-fact from structured content, not by sliding a
    # window over prose, so these are guard rails rather than the main
    # mechanism (ingest.py). A chunk longer than this is split on sentence
    # boundaries.
    max_chunk_chars: int = _env("MAX_CHUNK_CHARS", 700, int)

    # --- embeddings ---------------------------------------------------------
    # "hashing" = the dependency-free lexical embedder in embedder.py. It is
    # the default so a fresh checkout, the test suite and CI all work with
    # nothing installed. "sentence-transformers" is the real one; switch to it
    # on the board. Changing this invalidates the index on disk -- index.py
    # refuses to load an index built by a different embedder rather than
    # silently returning nonsense.
    embedder: str = _env("EMBEDDER", "hashing")
    embedding_model: str = _env(
        "EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
    )
    # "ollama" is a meaning-based model served by Ollama; "mixed" adds its score
    # to the hashing one, mix_weight being the share of matching words. Set
    # MIN_SCORE to the value tools/compare_matching.py reports for them.
    embed_url: str = _env("EMBED_URL", "http://127.0.0.1:11434")
    mix_weight: float = _env("MIX_WEIGHT", 0.5, float)
    # Only used by the hashing embedder. Generous relative to this corpus:
    # hash collisions blur two unrelated terms' weights together, and with a
    # few thousand distinct features a small width is where lexical retrieval
    # starts mis-ranking (see embedder.py).
    hashing_dim: int = _env("HASHING_DIM", 8192, int)

    # --- retrieval ----------------------------------------------------------
    top_k: int = _env("TOP_K", 4, int)
    # Cosine similarity below which we treat the corpus as having nothing to
    # say and refuse WITHOUT calling the model. Raising it makes Punch say "I
    # don't know" more often; lowering it lets the model answer from weak
    # context, which is exactly how a 1.5B model starts inventing.
    #
    # There is no single right number, because the two embedders do not
    # produce comparable scores -- so the default is resolved per embedder in
    # __post_init__ below, and RAG_MIN_SCORE overrides it. Whichever you use,
    # re-check it with `tools/build_index.py --report` after any change to the
    # corpus or the embedder: that prints on-topic and off-topic scores side
    # by side, which is the only way to see whether the gate is separating
    # anything.
    min_score: float = _env("MIN_SCORE", None, float)
    # Never send more than this much retrieved text to the model: a small
    # quantized model degrades quickly with a long context, and this is also
    # the latency lever on AXON.
    max_context_chars: int = _env("MAX_CONTEXT_CHARS", 2000, int)

    # --- generation ---------------------------------------------------------
    # OFF by default -- see module docstring.
    llm_enabled: bool = _env("LLM_ENABLED", False, bool)
    # An OpenAI-compatible /v1/chat/completions endpoint. Both llama.cpp's
    # server (`llama-server --host 127.0.0.1 --port 8080`) and Ollama
    # (`http://127.0.0.1:11434`) expose one, which is why llm_client.py speaks
    # that shape instead of either project's native API: the runtime choice
    # stays a one-line change while AXON is still unbenchmarked
    # (ARCHITECTURE.md section 8 item 11).
    llm_base_url: str = _env("LLM_BASE_URL", "http://127.0.0.1:8080")
    llm_model: str = _env("LLM_MODEL", "qwen2.5-1.5b-instruct-q4_k_m")
    # Kiosk answers are read aloud by Speech/'s Piper TTS and shown in a chat
    # bubble. Both want two or three sentences, not a paragraph.
    llm_max_tokens: int = _env("LLM_MAX_TOKENS", 160, int)
    llm_temperature: float = _env("LLM_TEMPERATURE", 0.0, float)
    # A visitor is standing at the kiosk. Past this, refusing is friendlier
    # than making them wait -- and on AXON under face-detection load this is
    # the number most likely to need raising, so it is env-tunable.
    llm_timeout_s: float = _env("LLM_TIMEOUT_S", 12.0, float)

    # JSON list of model servers to try in order (providers.example.json).
    # Without the file, only llm_base_url above is used. API keys are never in
    # the file: each entry names the environment variable that holds its key.
    providers_file: str = _env("PROVIDERS_FILE",
                               os.path.join(_HERE, "providers.json"))
    # Answer general (non-ASIET) questions from the model's own knowledge.
    # Takes effect only when llm_enabled is on.
    general_enabled: bool = _env("GENERAL_ENABLED", True, bool)
    max_reply_sentences: int = _env("MAX_REPLY_SENTENCES", 4, int)

    # --- output guards (guards.py) -----------------------------------------
    require_grounded_numbers: bool = _env("REQUIRE_GROUNDED_NUMBERS", True, bool)
    max_reply_chars: int = _env("MAX_REPLY_CHARS", 480, int)
    # Share of a college sentence's words that must come from ONE retrieved
    # fact. Set on 1 Jan 2027 from the model's own saved answers: correct ones
    # scored 0.75 and up, most wrong ones 0.64 and below. 0 turns it off.
    min_support: float = _env("MIN_SUPPORT", 0.7, float)
    max_campus_sentences: int = _env("MAX_CAMPUS_SENTENCES", 2, int)
    # Let the model answer who/when/where/how many questions about the world
    # from memory. Off: nothing here can check such an answer, and the 2B model
    # got several wrong. Explanations, advice and chat are not affected.
    general_lookups: bool = _env("GENERAL_LOOKUPS", False, bool)

    # --- WebSocket bridge to the kiosk browser -----------------------------
    ws_host: str = _env("WS_HOST", "127.0.0.1")
    # 8765 = punch-speechd, 8766 = punch-greetingd, so this service takes the
    # next one. Localhost only, same posture as both of those.
    ws_port: int = _env("WS_PORT", 8767, int)

    # --- systemd watchdog (see sdnotify.py) --------------------------------
    watchdog_interval_s: float = _env("WATCHDOG_INTERVAL_S", 5.0, float)

    # --- logging ------------------------------------------------------------
    # Question text is logged at DEBUG only. At default INFO the service logs
    # that a question was asked, its outcome and its latency, but not what a
    # visitor typed -- a public kiosk should not keep a transcript by default.
    log_level: str = _env("LOG_LEVEL", "INFO")

    # Per-embedder refusal thresholds, used only when RAG_MIN_SCORE is unset.
    #
    # hashing: measured against the current corpus (111 chunks) with
    # tools/build_index.py --report. On-topic questions scored 0.148-0.538 and
    # off-topic ones 0.000-0.107, so 0.12 sits in the gap -- but note how
    # narrow that gap is. Lexical retrieval separates these two populations by
    # a little, not by a lot, which is a further reason the hashing embedder
    # is a fallback rather than a deployment choice.
    #
    # sentence-transformers: 0.35 is a conventional starting point for
    # all-MiniLM-L6-v2 cosine scores, NOT a measured value for this corpus --
    # nobody has run --report against it yet. Treat it as a placeholder to be
    # replaced by a measurement, exactly like every other unverified number in
    # this repo (Emotion/README.md "What could not be verified here").
    _DEFAULT_MIN_SCORE = {"hashing": 0.12, "sentence-transformers": 0.35,
                          "st": 0.35}

    def __post_init__(self):
        if self.min_score is None:
            self.min_score = self._DEFAULT_MIN_SCORE.get(self.embedder, 0.25)

    def index_path(self, name):
        return os.path.join(self.index_dir, name)


def load():
    """Build a Config from the environment. Kept as a function so tests can
    construct Config() directly with explicit values instead of mutating
    os.environ."""
    return Config()
