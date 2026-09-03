"""The pipeline: a visitor's question in, a safe reply out.

    question
      -> retrieve (retriever.py)          -- nothing relevant? refuse here,
                                             the model is never called
      -> build grounded prompt (prompt.py)
      -> generate (llm_client.py)         -- any error? refuse
      -> sanitize + verify (guards.py)    -- invented number? refuse
      -> reply + citations

Every branch that is not "a checked answer" ends at the same place: the exact
fallback sentence ``chatEngine.js`` already uses. A visitor must not be able
to tell which engine declined, and more importantly this service must never
have a distinct "something went wrong" voice that leaks its own existence into
the lobby.

The ``Answer`` object carries the whole trace -- refusal reason, scores,
unsupported claims -- because the thing the team will actually need on the
board is not "did it answer" but "why did it refuse this one". None of that
detail is sent to the browser; server.py forwards only reply, grounded and
sources (see protocol.py).
"""

import logging
import re
import time
from dataclasses import dataclass, field

import guards
from llm_client import LLMError
from prompt import DONT_KNOW, build_messages

log = logging.getLogger("ragd.answer")

# Reasons, as stable strings so logs and tests can assert on them.
R_OK = "ok"
R_NO_CONTEXT = "no_relevant_context"
R_MODEL_DISABLED = "llm_disabled"
R_MODEL_ERROR = "llm_error"
R_MODEL_REFUSED = "model_refused"
R_UNGROUNDED = "ungrounded_claim"
R_EMPTY = "empty_answer"

# Used only if the corpus somehow has no contact chunk to build the real
# sentence from. Deliberately carries no phone number rather than a
# placeholder one -- this file does not invent contact details either.
_GENERIC_FALLBACK = ("I don't have an exact answer for that yet. "
                     "Please ask at the reception desk for more.")


@dataclass
class Answer:
    reply: str
    grounded: bool                 # True only if a model answer passed guards
    reason: str
    sources: list = field(default_factory=list)   # citation strings
    best_score: float = 0.0
    latency_ms: int = 0
    unsupported: list = field(default_factory=list)

    def to_public_dict(self):
        """What the kiosk is allowed to see. No scores, no reasons, no model
        output that failed a check."""
        return {"reply": self.reply, "grounded": self.grounded,
                "sources": list(self.sources)}


def build_fallback_text(index):
    """Reproduce chatEngine.js's FALLBACK sentence from the indexed content.

    Derived, not copy-pasted, for the reason this whole service exists: the
    phone number and website in that sentence are facts, and facts in this
    repo come from asietContent.js. If the content module's contact details
    change, the rule engine's fallback and this one change together.
    """
    phone = website = None
    for chunk in index.chunks:
        if chunk.section == "contact":
            m = re.search(r"contact numbers:\s*([^,.]+)", chunk.text, re.I)
            if m:
                phone = m.group(1).strip()
        if chunk.section.startswith("institution") and not website:
            # Domains contain dots, so the capture must allow them and then
            # drop only a sentence-ending one: "[^\s.]+" would yield "www".
            m = re.search(r"website is\s+([A-Za-z0-9.-]+?)\.?(?=\s|$)",
                          chunk.text, re.I)
            if m:
                website = m.group(1).strip()
    if phone and website:
        return (f"I don't have an exact answer for that yet. Please ask at the "
                f"reception desk, call {phone}, or visit {website} for more.")
    if phone:
        return (f"I don't have an exact answer for that yet. Please ask at the "
                f"reception desk or call {phone} for more.")
    return _GENERIC_FALLBACK


class AnswerEngine:
    def __init__(self, retriever, llm, config, fallback_text=None):
        self.retriever = retriever
        self.llm = llm
        self.config = config
        self.fallback_text = fallback_text or build_fallback_text(retriever.index)

    def _refuse(self, reason, started, best_score=0.0, unsupported=None):
        return Answer(
            reply=self.fallback_text, grounded=False, reason=reason,
            sources=[], best_score=best_score,
            latency_ms=int((time.monotonic() - started) * 1000),
            unsupported=unsupported or [],
        )

    def answer(self, query):
        started = time.monotonic()

        retrieval = self.retriever.retrieve(query)
        if retrieval.refused:
            log.info("refused: %s (%s)", R_NO_CONTEXT, retrieval.reason)
            return self._refuse(R_NO_CONTEXT, started, retrieval.best_score)

        if not self.config.llm_enabled:
            # Retrieval worked, generation is switched off. This is the
            # documented default state of a fresh checkout (config.py), not an
            # error -- so it refuses politely and says so only in the log.
            log.info("retrieved %d chunks but RAG_LLM_ENABLED is off",
                     len(retrieval.hits))
            return self._refuse(R_MODEL_DISABLED, started, retrieval.best_score)

        messages = build_messages(query, retrieval.hits)
        try:
            raw = self.llm.complete(messages)
        except LLMError as exc:
            # Never surface a model/server error to a visitor, and never fall
            # through to answering without the model's output.
            log.warning("model call failed: %s", exc)
            return self._refuse(R_MODEL_ERROR, started, retrieval.best_score)

        if DONT_KNOW in (raw or "") or guards.is_refusal(raw):
            log.info("model declined")
            return self._refuse(R_MODEL_REFUSED, started, retrieval.best_score)

        reply = guards.sanitize(raw, self.config.max_reply_chars)
        if not reply:
            return self._refuse(R_EMPTY, started, retrieval.best_score)
        # sanitize() can strip a preface off something that was a refusal
        # underneath ("Sure! I don't know that one.") -- re-check after.
        if guards.is_refusal(reply):
            return self._refuse(R_MODEL_REFUSED, started, retrieval.best_score)

        if self.config.require_grounded_numbers:
            ok, unsupported = guards.verify_grounded(
                reply, retrieval.context_text())
            if not ok:
                # The loudest line this service logs. If this fires often, the
                # model or the quantization is wrong for the job -- that is a
                # signal worth seeing, not a routine refusal.
                log.warning("DISCARDED ungrounded answer; unsupported=%s",
                            unsupported)
                return self._refuse(R_UNGROUNDED, started,
                                    retrieval.best_score, unsupported)

        return Answer(
            reply=reply, grounded=True, reason=R_OK,
            sources=[h.chunk.citation() for h in retrieval.hits],
            best_score=retrieval.best_score,
            latency_ms=int((time.monotonic() - started) * 1000),
        )
