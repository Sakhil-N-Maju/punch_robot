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
from prompt import ASK_CAMPUS, DONT_KNOW, build_general_messages, build_messages
from router import CAMPUS, GENERAL, Router, is_lookup

log = logging.getLogger("ragd.answer")

# Reasons, as stable strings so logs and tests can assert on them.
R_OK = "ok"
R_NO_CONTEXT = "no_relevant_context"
R_MODEL_DISABLED = "llm_disabled"
R_MODEL_ERROR = "llm_error"
R_MODEL_REFUSED = "model_refused"
R_UNGROUNDED = "ungrounded_claim"
R_EMPTY = "empty_answer"
R_LOOKUP = "lookup_not_checked"

# Used only if the corpus somehow has no contact chunk to build the real
# sentence from. Deliberately carries no phone number rather than a
# placeholder one -- this file does not invent contact details either.
_GENERIC_FALLBACK = ("I don't have an exact answer for that yet. "
                     "Please ask at our reception desk for more.")
# A general question nobody could answer (every model down or switched off).
GENERAL_FALLBACK = ("Sorry, I can't answer that one right now. You can still "
                    "ask me about admissions, departments or events here.")

# A fact about the world that nothing here can check.
LOOKUP_REPLY = ("I don't have that fact, and I don't want to guess. Our reception "
                "desk may be able to help, or ask me something else about our college.")


@dataclass
class Answer:
    reply: str
    grounded: bool                 # True only if a model answer passed guards
    reason: str
    sources: list = field(default_factory=list)   # citation strings
    best_score: float = 0.0
    latency_ms: int = 0
    unsupported: list = field(default_factory=list)
    route: str = CAMPUS

    def to_public_dict(self):
        """What the kiosk is allowed to see. No scores, no reasons, no model
        output that failed a check."""
        return {"reply": self.reply, "grounded": self.grounded,
                "sources": list(self.sources)}


_WHO_WORKS_ON = re.compile(
    r"\b(?:who|which|any|is there (?:a|any)|are there any)\b.*?\b(?:professors?|faculty|teachers?|staff|guide|expert|someone|works?|research\w*)\b"
    r".*?\b(?:on|in|about|for|teaches|knows|does|do)\s+(.+)$", re.IGNORECASE)
_NOT_TOPIC = re.compile(r"\b(the|here|college|campus|asiet|department|please|field|area|of|a|an|this|your|our)\b")
_PROFILE = re.compile(r"^(.+?) \(.*? at ASIET\): (.*)$", re.DOTALL)


def faculty_interested_in(query, chunks):
    """"Which professor works on machine learning?", from the faculty profiles.

    A lookup, not the model: it paired names with the wrong topics, and its
    answers were then thrown away by the name checks in guards.py.
    """
    m = _WHO_WORKS_ON.search(query.strip().rstrip("?.! "))
    if not m:
        return None
    topic = " ".join(_NOT_TOPIC.sub(" ", m.group(1).lower()).split())
    if len(topic) < 2:
        return None
    wanted = re.compile(rf"\b{re.escape(topic.rstrip('s'))}s?\b", re.IGNORECASE)
    names = []
    for c in chunks:
        if "faculty_profiles" not in c.section:
            continue
        p = _PROFILE.match(c.text)
        if p and wanted.search(p.group(2)) and p.group(1) not in names:
            names.append(p.group(1))
    if not names:
        return None
    shown = names[:4]
    who = shown[0] if len(shown) == 1 else ", ".join(shown[:-1]) + " and " + shown[-1]
    more = f", among {len(names)} teachers" if len(names) > 4 else ""
    return f"Our faculty profiles mention {topic} for {who}{more}."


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
        return (f"I don't have an exact answer for that yet. Please ask at our "
                f"reception desk, call us on {phone}, or visit {website} for more.")
    if phone:
        return (f"I don't have an exact answer for that yet. Please ask at our "
                f"reception desk or call us on {phone} for more.")
    return _GENERIC_FALLBACK


class AnswerEngine:
    def __init__(self, retriever, llm, config, fallback_text=None):
        self.retriever = retriever
        self.llm = llm
        self.config = config
        self.fallback_text = fallback_text or build_fallback_text(retriever.index)
        self.router = Router(" ".join(
            c.text for c in retriever.index.chunks if c.kind == "faculty"))

    def _refuse(self, reason, started, best_score=0.0, unsupported=None,
                route=CAMPUS):
        return Answer(
            reply=self.fallback_text if route == CAMPUS else GENERAL_FALLBACK,
            grounded=False, reason=reason, sources=[], best_score=best_score,
            latency_ms=int((time.monotonic() - started) * 1000),
            unsupported=unsupported or [], route=route,
        )

    def answer(self, query, history=None, on_sentence=None, cancelled=None):
        """Answer one question.

        ``on_sentence`` is called with each sentence as soon as it has passed
        its checks, so the kiosk can show and speak it while the rest is still
        being written. Refusals are returned, never streamed.
        ``cancelled()`` turning true stops generation (the visitor left).
        """
        started = time.monotonic()
        history = list(history or [])
        asked = [t["text"] for t in history if t["role"] == "user"]
        route, retrieval_query = self.router.classify(query, asked)
        # Only what the visitor typed or said is redacted: the facts we add
        # ourselves must reach the model intact.
        safe = [dict(t, text=guards.redact(t["text"])) if t["role"] == "user"
                else t for t in history]

        if route == GENERAL and self.config.general_enabled:
            result = self._general(query, safe, started, on_sentence, cancelled)
            if result is not None:
                return result
            retrieval_query = query     # the model says it is about ASIET
        return self._campus(query, retrieval_query, safe, started,
                            on_sentence, cancelled)

    def _sentences(self, messages, cancelled):
        """Sentences from the model as they complete; the tail comes last."""
        if hasattr(self.llm, "stream"):
            pieces = self.llm.stream(messages)
        else:
            pieces = iter([self.llm.complete(messages)])
        # A very short opener ("Sure!") is held and checked together with what
        # follows: released alone, it would be spoken before "I don't know".
        buffer, held, released = "", "", False
        try:
            for piece in pieces:
                if cancelled and cancelled():
                    return
                buffer += piece
                done, buffer = guards.split_sentences(buffer)
                for sentence in done:
                    sentence = f"{held} {sentence}".strip()
                    if not released and len(sentence.split()) < 4:
                        held = sentence
                        continue
                    held, released = "", True
                    yield sentence
            tail = f"{held} {buffer}".strip()
            if tail:
                yield tail
        finally:
            close = getattr(pieces, "close", None)
            if close:
                close()

    def _collect(self, messages, check, on_sentence, cancelled, limit=None):
        """Run the model and keep sentences while ``check`` accepts them.

        Returns (kept_text, stop_reason, detail). Anything already kept has
        been shown to the visitor, so a later failure only ends the answer.
        """
        kept, length = [], 0
        try:
            for raw in self._sentences(messages, cancelled):
                text, reason, detail = check(raw, not kept)
                if reason:
                    return " ".join(kept), reason, detail
                if not text:
                    continue
                if kept and length + len(text) > self.config.max_reply_chars:
                    break
                kept.append(text)
                length += len(text) + 1
                if on_sentence:
                    on_sentence(text)
                if len(kept) >= (limit or self.config.max_reply_sentences):
                    break
        except LLMError as exc:
            log.warning("model call failed: %s", exc)
            return " ".join(kept), R_MODEL_ERROR, None
        return " ".join(kept), None if kept else R_EMPTY, None

    def _general(self, query, history, started, on_sentence, cancelled):
        """Returns an Answer, or None to hand the question to the campus path."""
        if not self.config.llm_enabled:
            return self._refuse(R_MODEL_DISABLED, started, route=GENERAL)
        if not self.config.general_lookups and is_lookup(query):
            return Answer(reply=LOOKUP_REPLY, grounded=False, reason=R_LOOKUP, route=GENERAL,
                          latency_ms=int((time.monotonic() - started) * 1000))

        def check(raw, first):
            # Small models write the sentinel loosely ("ask CAMPUS"), and it
            # must never be read aloud.
            if re.search(r"\bask[ _]campus\b", raw, re.IGNORECASE):
                return "", ASK_CAMPUS, None
            text = guards.clean_general(raw)
            if guards.claims_about_college(text, query):
                return "", R_UNGROUNDED, None
            if guards.names_extras(text, query):
                return "", None, None     # leave the sentence out, keep the answer
            return text, None, None

        messages = build_general_messages(guards.redact(query), history)
        reply, reason, _ = self._collect(messages, check, on_sentence, cancelled)
        # A claim about the college counts as handing the question back: only
        # the campus path, with its verified facts, may answer that.
        if reason in (ASK_CAMPUS, R_UNGROUNDED) and not reply:
            return None
        if not reply:
            return self._refuse(reason or R_EMPTY, started, route=GENERAL)
        return Answer(reply=reply, grounded=False, reason=R_OK, route=GENERAL,
                      latency_ms=int((time.monotonic() - started) * 1000))

    def _campus(self, query, retrieval_query, history, started, on_sentence,
                cancelled):
        found = faculty_interested_in(query, self.retriever.index.chunks)
        if found:
            if on_sentence:
                on_sentence(found)
            return Answer(reply=found, grounded=True, reason=R_OK,
                          sources=["Faculty profiles (www.adishankara.ac.in)"],
                          latency_ms=int((time.monotonic() - started) * 1000))
        retrieval = self.retriever.retrieve(retrieval_query)
        score = retrieval.best_score
        if retrieval.refused:
            log.info("refused: %s (%s)", R_NO_CONTEXT, retrieval.reason)
            return self._refuse(R_NO_CONTEXT, started, score)

        if not self.config.llm_enabled:
            # Retrieval worked, generation is switched off. This is the
            # documented default state of a fresh checkout (config.py), not an
            # error -- so it refuses politely and says so only in the log.
            log.info("retrieved %d chunks but RAG_LLM_ENABLED is off",
                     len(retrieval.hits))
            return self._refuse(R_MODEL_DISABLED, started, score)

        context = retrieval.context_text()
        facts = [h.chunk.text for h in retrieval.hits]

        def check(raw, first):
            if DONT_KNOW in raw or ASK_CAMPUS in raw or guards.is_refusal(raw):
                return "", R_MODEL_REFUSED, None
            text = guards.sanitize(raw, self.config.max_reply_chars)
            # sanitize() can strip a preface off something that was a refusal
            # underneath ("Sure! I don't know that one.") -- re-check after.
            if text and guards.is_refusal(text):
                return "", R_MODEL_REFUSED, None
            unit = guards.unknown_unit(text, context)
            if unit:
                log.warning("DISCARDED a sentence naming %r, not in the facts", unit)
                return "", R_UNGROUNDED, [unit]
            person = guards.unknown_person(text, context)
            if person or guards.names_a_head(text):
                log.warning("DISCARDED a sentence naming a person or a head of department")
                return "", R_UNGROUNDED, [person or "head of department"]
            if text and self.config.require_grounded_numbers:
                ok, unsupported = guards.verify_grounded(text, context)
                if not ok:
                    # The loudest line this service logs. If this fires often,
                    # the model is wrong for the job.
                    log.warning("DISCARDED ungrounded sentence; unsupported=%s",
                                unsupported)
                    return "", R_UNGROUNDED, unsupported
            if text and guards.misses_where(text, query):
                return "", R_UNGROUNDED, ["does not say where"]
            if text and guards.support(text, facts, query) < self.config.min_support:
                log.warning("DISCARDED a sentence not found in any one fact")
                return "", R_UNGROUNDED, ["not in one fact"]
            return guards.as_college(text), None, None

        messages = build_messages(guards.redact(query), retrieval.hits,
                                  history=history)
        reply, reason, detail = self._collect(messages, check, on_sentence,
                                              cancelled, self.config.max_campus_sentences)
        if not reply:
            return self._refuse(reason or R_EMPTY, started, score, detail)
        return Answer(
            reply=reply, grounded=True, reason=R_OK,
            sources=[h.chunk.citation() for h in retrieval.hits],
            best_score=score, unsupported=detail or [],
            latency_ms=int((time.monotonic() - started) * 1000),
        )
