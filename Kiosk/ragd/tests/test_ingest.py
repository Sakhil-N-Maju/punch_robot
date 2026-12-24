"""ingest.py against the real punch-kiosk/src/data/asietContent.js.

Needs `node` on PATH (ingestion imports the ES module rather than re-parsing
it -- see tools/export_content.mjs). Skips itself with a clear message
otherwise, the same convention Speech/'s suite uses for dependencies that only
exist on the board.

These tests are about the *contract* between the content module and the index:
that every kind of fact makes it in, that a chunk is a self-contained sentence,
and -- the one that matters most -- that the questions the kiosk itself puts on
screen actually retrieve the right chunk. That last one is a real end-to-end
check of ingestion, chunking, embedding and ranking together, using the
weakest embedder, which makes it a floor rather than a flattering demo.
"""

import os
import shutil
import sys

import chunks as chunks_mod
from config import Config
from embedder import HashingEmbedder
from index import VectorIndex
from ingest import IngestError, build_corpus, chunks_from_sources_dir
from retriever import Retriever

_HERE = os.path.dirname(os.path.abspath(__file__))
_CONTENT = os.path.abspath(os.path.join(
    _HERE, "..", "..", "..", "punch_kiosk", "src", "data", "asietContent.js"))

_HAVE_NODE = shutil.which("node") is not None
_HAVE_CONTENT = os.path.exists(_CONTENT)
_SKIP = not (_HAVE_NODE and _HAVE_CONTENT)
if _SKIP:
    why = "node not on PATH" if not _HAVE_NODE else f"missing {_CONTENT}"
    print(f"    (test_ingest: skipping ingestion tests -- {why})",
          file=sys.stderr)

_cache = {}


def _corpus():
    if "corpus" not in _cache:
        cfg = Config(content_js=_CONTENT, sources_dir="", embedder="hashing")
        _cache["corpus"] = build_corpus(cfg)
    return _cache["corpus"]


def _retriever(min_score=0.0):
    key = f"r{min_score}"
    if key not in _cache:
        cfg = Config(content_js=_CONTENT, sources_dir="", embedder="hashing",
                     min_score=min_score, top_k=4)
        emb = HashingEmbedder(cfg.hashing_dim)
        _cache[key] = Retriever(VectorIndex.build(_corpus(), emb), emb, cfg)
    return _cache[key]


def test_ingests_the_real_content_module():
    if _SKIP:
        return
    corpus = _corpus()
    assert len(corpus) > 40, f"suspiciously small corpus: {len(corpus)}"
    assert not chunks_mod.validate(corpus)


def test_every_major_content_kind_is_represented():
    if _SKIP:
        return
    kinds = {c.kind for c in _corpus()}
    for expected in (chunks_mod.KIND_INSTITUTION, chunks_mod.KIND_CONTACT,
                     chunks_mod.KIND_PROGRAM, chunks_mod.KIND_DEPARTMENT,
                     chunks_mod.KIND_FACULTY, chunks_mod.KIND_FACILITY,
                     chunks_mod.KIND_ADMISSION, chunks_mod.KIND_EVENT):
        assert expected in kinds, f"no {expected} chunks were ingested"


def test_chunks_are_self_contained_sentences():
    if _SKIP:
        return
    for c in _corpus():
        assert len(c.text) > 15, f"fragment, not a fact: {c.text!r}"
        assert c.title and c.source and c.section
        assert c.citation().endswith(")")


def test_no_chunk_exceeds_the_configured_size():
    if _SKIP:
        return
    limit = Config().max_chunk_chars
    for c in _corpus():
        assert len(c.text) <= limit, f"{c.section} is {len(c.text)} chars"


def test_ids_are_unique():
    if _SKIP:
        return
    ids = [c.id for c in _corpus()]
    assert len(ids) == len(set(ids))


def test_the_kiosks_own_suggested_questions_retrieve_the_right_thing():
    """SUGGESTED_QUESTIONS in chatEngine.js are the four questions printed on
    the home screen, so they are the ones a visitor is most likely to ask.
    Each must retrieve a chunk of the expected kind, with the weakest
    embedder."""
    if _SKIP:
        return
    r = _retriever()
    expectations = [
        ("Where is the library?", chunks_mod.KIND_FACILITY),
        ("Who is the HOD of CSE?", chunks_mod.KIND_DEPARTMENT),
        ("What's the next college event?", chunks_mod.KIND_EVENT),
        ("How do I apply for admission?", chunks_mod.KIND_ADMISSION),
    ]
    for question, expected_kind in expectations:
        res = r.retrieve(question)
        assert res.hits, f"nothing retrieved for {question!r}"
        kinds = [h.chunk.kind for h in res.hits]
        assert expected_kind in kinds, \
            f"{question!r} retrieved {kinds}, expected a {expected_kind} chunk"


def test_contact_questions_retrieve_the_contact_chunk():
    if _SKIP:
        return
    res = _retriever().retrieve("what is the phone number for admissions")
    assert any(h.chunk.kind == chunks_mod.KIND_CONTACT for h in res.hits)


def test_off_topic_questions_score_below_on_topic_ones():
    """The min_score gate only works if there is daylight between the two.
    This does not assert the default threshold is right -- run
    `tools/build_index.py --report` on the real embedder for that -- it
    asserts the ordering exists at all."""
    if _SKIP:
        return
    r = _retriever()
    on = min(r.retrieve(q).best_score for q in
             ("Where is the library?", "Who is the HOD of CSE?",
              "How do I apply for admission?"))
    off = max(r.retrieve(q).best_score for q in
              ("What is the capital of France?", "How do I fix my wifi?",
               "Write me a poem about the sea"))
    assert on > off, f"on-topic floor {on:.3f} not above off-topic ceiling {off:.3f}"


def test_missing_content_module_fails_loudly():
    cfg = Config(content_js="/nonexistent/asietContent.js", sources_dir="")
    try:
        build_corpus(cfg)
    except IngestError as exc:
        assert "not found" in str(exc)
    else:
        raise AssertionError("expected IngestError, not a partial corpus")


def test_sources_dir_is_optional_and_chunks_documents():
    import tempfile
    assert chunks_from_sources_dir("/nonexistent") == []
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "notice.md"), "w", encoding="utf-8") as fh:
            fh.write("# Hostel notice\n\nFirst paragraph here.\n\n"
                     "Second paragraph here.\n")
        out = chunks_from_sources_dir(d)
    assert len(out) == 2
    assert all(c.kind == chunks_mod.KIND_DOCUMENT for c in out)
    assert out[0].title == "Hostel notice"
    assert out[0].source == "notice.md"


def test_ingests_expanded_asiet_sections():
    if _SKIP:
        return
    sections = {c.section for c in _corpus()}
    for prefix in ("ieee.", "placement.", "grievance", "helplines",
                   "clubDetails.", "studentSupportDetails.", "campusFests.",
                   "departmentDetails.CSE.", "departmentDetails.ECE."):
        assert any(s == prefix or s.startswith(prefix) for s in sections), \
            f"missing section prefix {prefix!r}"
