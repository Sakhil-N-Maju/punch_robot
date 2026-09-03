"""chunks.py, embedder.py, index.py and retriever.py, on a small hand-built
corpus.

The corpus here is deliberately written by hand rather than ingested, so these
tests describe retrieval behaviour precisely and do not fail every time
someone edits asietContent.js. test_ingest.py covers the real content.
"""

import os
import tempfile

import chunks as chunks_mod
from chunks import Chunk
from config import Config
from embedder import HashingEmbedder
from index import VectorIndex, IndexError_
from retriever import Retriever

CORPUS = [
    Chunk(text="The Central Library at ASIET offers reference and digital "
               "sections with e-journals and e-resources.",
          kind=chunks_mod.KIND_FACILITY, section="facilities",
          source="asietContent.js", title="Facility — Central Library"),
    Chunk(text="ASIET has separate Boys and Girls Hostels on campus.",
          kind=chunks_mod.KIND_FACILITY, section="facilities",
          source="asietContent.js", title="Facility — Hostels"),
    Chunk(text="Dr. Ramani Bai V is the Head of the Computer Science & "
               "Engineering department (CSE) at ASIET.",
          kind=chunks_mod.KIND_DEPARTMENT, section="facultyDirectory[CSE].hod",
          source="asietContent.js", title="CSE — Head of Department"),
    Chunk(text="ASIET general contact numbers: 0484-2463825, 0484-2466066.",
          kind=chunks_mod.KIND_CONTACT, section="contact",
          source="asietContent.js", title="Contact numbers"),
    Chunk(text="ASIET offers B.Tech undergraduate degrees in Civil "
               "Engineering, Computer Science & Engineering and Mechanical "
               "Engineering.",
          kind=chunks_mod.KIND_PROGRAM, section="programs.ug",
          source="asietContent.js", title="B.Tech programmes"),
]


def _setup(min_score=0.15, top_k=3):
    # Deliberately uses the DEFAULT hashing_dim. An earlier version of this
    # helper pinned it to 512 and every test here still passed, while
    # "what is the capital of France" scored 0.237 against the CSE chunk on
    # pure hash collisions -- above the refusal threshold, on a five-chunk
    # corpus. A narrow width is not a harmless test-speed shortcut; it changes
    # the behaviour the refusal gate depends on.
    cfg = Config(embedder="hashing", min_score=min_score,
                 top_k=top_k, max_context_chars=2000)
    emb = HashingEmbedder(cfg.hashing_dim)
    idx = VectorIndex.build(CORPUS, emb)
    return cfg, emb, idx, Retriever(idx, emb, cfg)


# --- chunks ---------------------------------------------------------------

def test_chunk_id_is_stable_and_content_derived():
    a = Chunk(text="same text", kind="contact", section="s", source="f.js")
    b = Chunk(text="same  text", kind="contact", section="s", source="f.js")
    c = Chunk(text="other text", kind="contact", section="s", source="f.js")
    assert a.id == b.id, "whitespace should be normalised before hashing"
    assert a.id != c.id


def test_split_long_breaks_on_sentences_not_mid_word():
    text = "One sentence here. Two sentences here. Three sentences here."
    pieces = chunks_mod.split_long(text, 30)
    assert len(pieces) > 1
    for p in pieces:
        assert not p.endswith(("sen", "senten"))


def test_split_long_hard_wraps_an_oversized_single_sentence():
    pieces = chunks_mod.split_long("word " * 100, 60)
    assert pieces and all(len(p) <= 60 for p in pieces)


def test_validate_flags_unknown_kind_and_empty_text():
    bad = [Chunk(text="x", kind="nonsense", section="s", source="f"),
           Chunk(text="", kind=chunks_mod.KIND_CONTACT, section="s2", source="f")]
    problems = chunks_mod.validate(bad)
    assert len(problems) == 2


# --- embedder -------------------------------------------------------------

def test_embeddings_are_unit_length():
    # index.py treats a dot product AS cosine similarity and never
    # re-normalises. If this ever fails, min_score stops meaning anything.
    vecs = HashingEmbedder(256).encode(["hello world", "a much longer piece "
                                        "of text about the library"])
    for v in vecs:
        assert abs(sum(x * x for x in v) ** 0.5 - 1.0) < 1e-6


def test_embedder_is_deterministic():
    a = HashingEmbedder(256).encode(["where is the library"])[0]
    b = HashingEmbedder(256).encode(["where is the library"])[0]
    assert a == b


def test_hashing_embedder_tolerates_a_typo():
    # Character n-grams exist for exactly this: on-screen-keyboard typos.
    emb = HashingEmbedder(512)
    correct, typo, unrelated = emb.encode(
        ["admissions office", "admisions office", "mechanical engineering"])
    sim_typo = sum(a * b for a, b in zip(correct, typo))
    sim_other = sum(a * b for a, b in zip(correct, unrelated))
    assert sim_typo > sim_other


def test_empty_text_does_not_crash_the_embedder():
    assert HashingEmbedder(64).encode([""])[0] == [0.0] * 64


def test_fitted_embedder_drops_words_the_corpus_never_uses():
    # The fix that made lexical retrieval usable: an unknown word must
    # contribute nothing rather than landing on some occupied hash slot and
    # scoring by accident. See embedder.fit()'s docstring for the measured
    # failure this prevents.
    emb = HashingEmbedder(2048).fit([c.text for c in CORPUS])
    vec = emb.encode(["quantum chromodynamics"])[0]
    assert all(v == 0.0 for v in vec)


def test_idf_makes_a_rare_word_outrank_a_ubiquitous_one():
    emb = HashingEmbedder(2048).fit([c.text for c in CORPUS])
    idx = VectorIndex.build(CORPUS, emb)
    # "ASIET" is in every chunk and must not decide anything; "hostels" is in
    # one and must.
    top = idx.chunk(idx.search(emb.encode(["ASIET hostels"])[0], k=1)[0][0])
    assert "Hostel" in top.title


def test_fitted_state_survives_a_save_load_round_trip():
    # If it did not, chunks would be IDF-weighted and queries would not: two
    # different spaces, and every score quietly wrong.
    _, emb, idx, _ = _setup()
    with tempfile.TemporaryDirectory() as d:
        idx.save(d)
        fresh = HashingEmbedder(Config().hashing_dim)
        loaded = VectorIndex.load(d, fresh)
    q_before = emb.encode(["where is the library"])[0]
    q_after = fresh.encode(["where is the library"])[0]
    assert q_before == q_after, "query embedder did not inherit the fitted state"
    assert idx.search(q_before, 2) == loaded.search(q_after, 2)


# --- index ----------------------------------------------------------------

def test_search_returns_best_first():
    _, emb, idx, _ = _setup()
    q = emb.encode(["where is the library"])[0]
    results = idx.search(q, k=3)
    scores = [s for _, s in results]
    assert scores == sorted(scores, reverse=True)
    assert "Library" in idx.chunk(results[0][0]).title


def test_index_round_trips_through_disk():
    _, emb, idx, _ = _setup()
    with tempfile.TemporaryDirectory() as d:
        idx.save(d)
        loaded = VectorIndex.load(d, emb)
    assert len(loaded) == len(idx)
    q = emb.encode(["hostel"])[0]
    assert idx.search(q, k=2) == loaded.search(q, k=2)


def test_index_refuses_to_load_across_embedders():
    # The silent-failure case this check exists to prevent: scores from
    # mismatched embedders look fine and mean nothing.
    _, emb, idx, _ = _setup()
    with tempfile.TemporaryDirectory() as d:
        idx.save(d)
        other = HashingEmbedder(128)   # different dim => different fingerprint
        try:
            VectorIndex.load(d, other)
        except IndexError_ as exc:
            assert "min_score" in str(exc) or "refusing" in str(exc).lower()
        else:
            raise AssertionError("expected IndexError_ on fingerprint mismatch")


def test_missing_index_raises_a_useful_message():
    with tempfile.TemporaryDirectory() as d:
        try:
            VectorIndex.load(os.path.join(d, "nope"))
        except IndexError_ as exc:
            assert "build_index" in str(exc)
        else:
            raise AssertionError("expected IndexError_")


# --- retriever ------------------------------------------------------------

def test_retrieves_the_right_chunk_for_an_on_topic_question():
    _, _, _, r = _setup()
    res = r.retrieve("where is the library")
    assert not res.refused
    assert "Library" in res.hits[0].chunk.title


def test_refuses_an_off_topic_question():
    # The first and most important refusal: the model is never called.
    _, _, _, r = _setup(min_score=0.15)
    res = r.retrieve("what is the capital of France")
    assert res.refused
    assert res.hits == []
    assert "min_score" in res.reason


def test_refuses_an_empty_query():
    _, _, _, r = _setup()
    assert r.retrieve("").refused
    assert r.retrieve("   ").refused


def test_respects_top_k():
    _, _, _, r = _setup(min_score=0.0, top_k=2)
    assert len(r.retrieve("ASIET engineering").hits) <= 2


def test_section_diversity_caps_one_section():
    # facilities has two chunks; with max_per_section=2 both may appear, but a
    # third from the same section must not crowd out everything else.
    cfg = Config(embedder="hashing", min_score=0.0, top_k=4,
                 max_context_chars=4000)
    emb = HashingEmbedder(cfg.hashing_dim)
    corpus = CORPUS + [
        Chunk(text=f"ASIET campus facility number {i}: a placeholder facility.",
              kind=chunks_mod.KIND_FACILITY, section="facilities",
              source="asietContent.js", title=f"Facility — {i}")
        for i in range(5)
    ]
    idx = VectorIndex.build(corpus, emb)
    res = Retriever(idx, emb, cfg).retrieve("campus facility")
    sections = [h.chunk.section for h in res.hits]
    assert sections.count("facilities") <= Retriever.max_per_section


def test_context_text_matches_what_was_retrieved():
    # guards.py verifies generated answers against exactly this string, so it
    # must contain every retrieved chunk and nothing else.
    _, _, _, r = _setup(min_score=0.0)
    res = r.retrieve("contact number")
    ctx = res.context_text()
    for hit in res.hits:
        assert hit.chunk.text in ctx


def test_context_budget_is_respected():
    cfg = Config(embedder="hashing", min_score=0.0, top_k=4,
                 max_context_chars=120)
    emb = HashingEmbedder(cfg.hashing_dim)
    idx = VectorIndex.build(CORPUS, emb)
    res = Retriever(idx, emb, cfg).retrieve("ASIET")
    assert len(res.context_text()) <= 120 + len(res.hits)  # + newlines
