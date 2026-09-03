"""prompt.py -- the grounded prompt.

Asserting on prompt wording feels brittle, and mostly is. These tests check
only the parts that are load-bearing: the rules that guards.py and answer.py
depend on being *asked* for, and the shape MockLLMClient parses. Changing the
prose is fine; deleting one of these constraints is a behaviour change that
should break a test.
"""

import chunks as chunks_mod
from chunks import Chunk
from prompt import DONT_KNOW, SYSTEM_PROMPT, build_messages, format_context
from retriever import Hit

HITS = [
    Hit(chunk=Chunk(text="ASIET general contact numbers: 0484-2463825.",
                    kind=chunks_mod.KIND_CONTACT, section="contact",
                    source="asietContent.js", title="Contact numbers"),
        score=0.71),
    Hit(chunk=Chunk(text="The Central Library has digital sections.",
                    kind=chunks_mod.KIND_FACILITY, section="facilities",
                    source="asietContent.js", title="Facility — Library"),
        score=0.44),
]


def test_system_prompt_states_the_rules_the_code_enforces():
    low = SYSTEM_PROMPT.lower()
    assert "only" in low, "must restrict the model to the given facts"
    assert DONT_KNOW in SYSTEM_PROMPT, "the refusal sentinel must be asked for"
    for word in ("phone", "email", "date", "year"):
        assert word in low, f"the no-invented-{word} rule is missing"
    assert "markdown" in low, "replies are read aloud by TTS"


def test_context_is_numbered_and_labelled_by_kind():
    text = format_context(HITS)
    assert text.startswith("1. [contact]")
    assert "\n2. [facility]" in text


def test_messages_put_the_task_last():
    msgs = build_messages("where is the library", HITS)
    assert [m["role"] for m in msgs] == ["system", "user"]
    user = msgs[-1]["content"]
    # Small instruction-tuned models follow the most recent instruction most
    # reliably, so the restatement must come after the context and question.
    assert user.rindex(DONT_KNOW) > user.rindex("Visitor's question")


def test_question_and_every_fact_reach_the_model():
    user = build_messages("who is the HOD", HITS)[-1]["content"]
    assert "who is the HOD" in user
    for hit in HITS:
        assert hit.chunk.text in user


def test_mock_client_can_parse_the_context_it_is_given():
    # MockLLMClient reads fact 1 back out of the user message. If the context
    # format changes without updating it, --mock silently starts refusing.
    from llm_client import MockLLMClient
    reply = MockLLMClient().complete(build_messages("q", HITS))
    assert reply == HITS[0].chunk.text
