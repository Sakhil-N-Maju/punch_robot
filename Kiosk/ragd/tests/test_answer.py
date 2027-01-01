"""answer.py -- every path through the pipeline, with a scripted model.

The point of these tests is that *no branch reaches a visitor except a checked
one*. Each test forces one failure mode and asserts the fallback sentence comes
out, and that `grounded` is False so the kiosk never shows a sources line for
something that was refused.
"""

import chunks as chunks_mod
from answer import (AnswerEngine, R_MODEL_DISABLED, R_MODEL_ERROR,
                    R_MODEL_REFUSED, R_NO_CONTEXT, R_OK, R_UNGROUNDED,
                    build_fallback_text)
from chunks import Chunk
from config import Config
from embedder import HashingEmbedder
from index import VectorIndex
from llm_client import LLMError, MockLLMClient
from retriever import Retriever

CORPUS = [
    Chunk(text="The Central Library at ASIET offers reference and digital "
               "sections with e-journals and e-resources.",
          kind=chunks_mod.KIND_FACILITY, section="facilities",
          source="asietContent.js", title="Facility — Central Library"),
    Chunk(text="ASIET general contact numbers: 0484-2463825, 0484-2466066.",
          kind=chunks_mod.KIND_CONTACT, section="contact",
          source="asietContent.js", title="Contact numbers"),
    Chunk(text="Adi Shankara Institute of Engineering and Technology (ASIET) "
               "is located at Kalady, Kerala. It was founded in 2001. The "
               "official website is www.adishankara.ac.in.",
          kind=chunks_mod.KIND_INSTITUTION, section="institution",
          source="asietContent.js", title="About ASIET"),
]


class ScriptedLLM:
    """Returns whatever it is told to, or raises."""

    def __init__(self, reply=None, raises=None):
        self.reply, self.raises = reply, raises
        self.called = 0

    def complete(self, messages):
        self.called += 1
        if self.raises:
            raise self.raises
        return self.reply

    def health(self):
        return True


def _engine(llm, **overrides):
    settings = dict(embedder="hashing", min_score=0.15, top_k=3,
                    llm_enabled=True, general_enabled=False, max_reply_chars=480,
                    require_grounded_numbers=True)
    settings.update(overrides)
    cfg = Config(**settings)
    emb = HashingEmbedder(cfg.hashing_dim)
    idx = VectorIndex.build(CORPUS, emb)
    return AnswerEngine(Retriever(idx, emb, cfg), llm, cfg), cfg


# --- the fallback sentence ------------------------------------------------

def test_fallback_is_derived_from_indexed_content_not_hardcoded():
    emb = HashingEmbedder(512)
    idx = VectorIndex.build(CORPUS, emb)
    text = build_fallback_text(idx)
    # Matches chatEngine.js's FALLBACK shape, with the real phone and site.
    assert "0484-2463825" in text
    assert "www.adishankara.ac.in" in text
    assert text.startswith("I don't have an exact answer for that yet.")


# --- refusal paths --------------------------------------------------------

def test_off_topic_never_reaches_the_model():
    llm = ScriptedLLM(reply="Paris is the capital of France.")
    engine, _ = _engine(llm)
    ans = engine.answer("what is the capital of France")
    assert llm.called == 0, "the model must not be called with no context"
    assert ans.reason == R_NO_CONTEXT
    assert not ans.grounded
    assert ans.reply == engine.fallback_text


def test_generation_disabled_refuses_politely():
    llm = ScriptedLLM(reply="anything")
    engine, _ = _engine(llm, llm_enabled=False)
    ans = engine.answer("where is the library")
    assert llm.called == 0
    assert ans.reason == R_MODEL_DISABLED
    assert ans.reply == engine.fallback_text


def test_model_error_falls_back_and_never_leaks():
    engine, _ = _engine(ScriptedLLM(raises=LLMError("connection refused")))
    ans = engine.answer("where is the library")
    assert ans.reason == R_MODEL_ERROR
    assert not ans.grounded
    assert "refused" not in ans.reply.lower()
    assert ans.reply == engine.fallback_text


def test_model_sentinel_refusal_becomes_the_kiosk_fallback():
    engine, _ = _engine(ScriptedLLM(reply="I_DONT_KNOW"))
    ans = engine.answer("where is the library")
    assert ans.reason == R_MODEL_REFUSED
    assert "I_DONT_KNOW" not in ans.reply


def test_model_freetext_refusal_becomes_the_kiosk_fallback():
    engine, _ = _engine(
        ScriptedLLM(reply="Sure! I don't know, that's not in the facts."))
    ans = engine.answer("where is the library")
    assert ans.reason == R_MODEL_REFUSED
    assert ans.reply == engine.fallback_text


def test_ungrounded_number_is_discarded():
    # The headline case: fluent, on-topic, right shape, wrong number.
    engine, _ = _engine(
        ScriptedLLM(reply="You can call the college on 0484-2463899."))
    ans = engine.answer("what is the contact number")
    assert ans.reason == R_UNGROUNDED
    assert not ans.grounded
    assert "2463899" not in ans.reply
    assert ans.reply == engine.fallback_text
    assert ans.unsupported, "the offending claim should be reported for logs"


def test_guard_can_be_disabled_but_defaults_on():
    assert Config().require_grounded_numbers is True
    engine, _ = _engine(
        ScriptedLLM(reply="You can call the college on 0484-2463899."),
        require_grounded_numbers=False, min_support=0)
    ans = engine.answer("what is the contact number")
    assert ans.grounded, "with the guard off the answer passes -- documented"


# --- the success path -----------------------------------------------------

def test_good_answer_passes_with_citations():
    engine, _ = _engine(ScriptedLLM(
        reply="The Central Library has reference and digital sections."))
    ans = engine.answer("tell me about the library")
    assert ans.reason == R_OK
    assert ans.grounded
    assert ans.sources, "a grounded answer must carry its provenance"
    assert all("asietContent.js" in s for s in ans.sources)


def test_answer_is_sanitized_before_it_is_verified():
    engine, _ = _engine(ScriptedLLM(
        reply="**Sure!** The Central Library has digital sections."))
    ans = engine.answer("tell me about the library")
    assert ans.grounded
    assert "*" not in ans.reply
    assert ans.reply.startswith("The Central Library")


def test_mock_client_produces_a_grounded_answer():
    # The mock is extractive, so it must pass the real guards -- that is what
    # makes `ragd.py --mock` a meaningful end-to-end demonstration.
    engine, _ = _engine(MockLLMClient())
    ans = engine.answer("when is the library open")
    assert ans.grounded, f"mock answer was refused: {ans.reason}"


def test_public_dict_hides_internals():
    engine, _ = _engine(ScriptedLLM(reply="The Central Library is on campus."))
    public = engine.answer("library").to_public_dict()
    assert set(public) == {"reply", "grounded", "sources"}
    assert "best_score" not in public and "reason" not in public


def test_who_works_on_a_topic_is_looked_up_in_the_profiles():
    from types import SimpleNamespace as Row
    from answer import faculty_interested_in
    rows = [Row(section="website_faculty_profiles.md#1",
                text="Asha R (Professor at ASIET): Her research areas include Deep Learning."),
            Row(section="website_faculty_profiles.md#2",
                text="Binu K (Professor at ASIET): His interest is antennas.")]
    assert faculty_interested_in("which professor works on deep learning?", rows) == \
        "Our faculty profiles mention deep learning for Asha R."
    assert faculty_interested_in("who works on cooking", rows) is None
