"""Query -> the handful of verified facts that might answer it, or nothing.

This module owns the first and most important refusal in the pipeline. If the
best chunk in the corpus scores below ``config.min_score``, retrieval returns
an empty result and answer.py stops there -- the language model is never
called at all. That ordering is deliberate: a small quantized model given no
relevant context does not say "I don't know", it says something fluent and
wrong. The cheapest way to never see that failure is to not ask.

Two behaviours beyond plain top-k, both there for reasons the corpus forces:

* **Source diversity.** A department's faculty roster is several near-identical
  chunks (ingest.py groups members six at a time). Without a cap, "who can I
  talk to about admissions in CSE" fills all four slots with faculty rows and
  pushes out the admissions contact chunk that actually answers it. So a
  single ``section`` prefix may occupy at most ``max_per_section`` of the k
  slots, with the next-best different-section chunk promoted into the rest.

* **A relative floor as well as an absolute one.** When one chunk scores far
  above the others, the trailing ones are usually noise that happens to clear
  min_score. Padding the context with them measurably hurts a 1.5B model, so
  a chunk scoring below ``rel_floor`` x the best score is dropped.

Everything here is a pure function of (query, index) -- no I/O, no model call
-- so tests exercise the real ranking logic rather than a mock of it.
"""

import re
from dataclasses import dataclass


@dataclass
class Hit:
    chunk: object     # chunks.Chunk
    score: float

    @property
    def text(self):
        return self.chunk.text


@dataclass
class Retrieval:
    hits: list
    best_score: float
    refused: bool        # True => nothing relevant; do NOT call the model
    reason: str = ""

    def __bool__(self):
        return bool(self.hits)

    def context_text(self):
        """All retrieved text as one blob. guards.py checks generated answers
        against exactly this string, so it must be built from the same hits
        that were sent to the model -- never rebuilt separately."""
        return "\n".join(h.chunk.text for h in self.hits)


# The search matches words, so a visitor's word has to be joined to the word the
# college data uses.
_SAME_AS = (
    (r"coffee|tea|snacks?|lunch|breakfast|eat|food", "canteen dining"),
    (r"gym|work ?out|exercise", "fitness gym gymnasium"),
    (r"cash|money|withdraw|atm", "bank atm"),
    (r"sick|doctor|nurse|medical|first aid", "wellness clinic hospital"),
    (r"fees?|tuition|cost", "fee fees"),
    (r"seats?|intake", "annual intake students"),
    (r"marks|qualification|cut ?off|eligib\w*", "admission eligibility"),
    (r"opened|established|founded|started", "founded established"),
    (r"office hours|office timings?|working hours", "working hours"),
    (r"travel|commute|buses", "bus transportation"),
    (r"far|distance|reach", "distance km"),
    (r"win|won|winners?|prizes?", "wins medal prize champions achievements"),
    (r"work with|tie ?ups?|partners?", "industry collaborations"),
    (r"management|runs|trust", "managed trust"),
)
# Nearly every visitor says these, and they pulled up "college news" instead.
_FILLER = re.compile(r"\b(the |our |this )?(college|institute|campus|asiet)\b")
_NEWS = re.compile(r"\b(news|events?|fests?)\b")


def expand(query):
    q = query.lower()
    extra = [add for pattern, add in _SAME_AS if re.search(rf"\b({pattern})\b", q)]
    if re.search(r"\b(department|dept)\b", q):
        # A department's own date must not be swapped for the college's.
        extra = [e for e in extra if e != "founded established"]
    if not _NEWS.search(q):
        trimmed = _FILLER.sub(" ", q)
        if re.search(r"[a-z]{3,}", trimmed):
            q = trimmed
    return " ".join([q] + extra)


class Retriever:
    # A section prefix may take at most this many of the top-k slots. 2 leaves
    # room for a second, different kind of fact in a 4-slot context.
    max_per_section = 2
    # Drop anything scoring below this fraction of the best hit.
    rel_floor = 0.55

    def __init__(self, index, embedder, config):
        self.index = index
        self.embedder = embedder
        self.config = config

    def retrieve(self, query):
        query = (query or "").strip()
        if not query:
            return Retrieval([], 0.0, refused=True, reason="empty query")
        if len(self.index) == 0:
            return Retrieval([], 0.0, refused=True, reason="empty index")

        qvec = self.embedder.encode([expand(query)])[0]
        # Over-fetch, then filter: diversity and the relative floor both remove
        # candidates, and asking for exactly k would leave the context short.
        raw = self.index.search(qvec, k=min(self.config.top_k * 4, len(self.index)))
        if not raw:
            return Retrieval([], 0.0, refused=True, reason="no candidates")

        best = raw[0][1]
        if best < self.config.min_score:
            return Retrieval(
                [], float(best), refused=True,
                reason=f"best score {best:.3f} < min_score "
                       f"{self.config.min_score:.3f}",
            )

        floor = max(self.config.min_score, best * self.rel_floor)
        per_section, hits, budget = {}, [], self.config.max_context_chars
        for position, score in raw:
            if len(hits) >= self.config.top_k:
                break
            if score < floor:
                break  # raw is sorted, so everything after is worse
            chunk = self.index.chunk(position)
            key = chunk.section.split("[")[0].split(".")[0]
            if per_section.get(key, 0) >= self.max_per_section:
                continue
            if len(chunk.text) > budget:
                # Skip rather than truncate: half a fact is worse than one
                # fewer fact, and a truncated chunk breaks guards.py's
                # verbatim check against the context.
                continue
            per_section[key] = per_section.get(key, 0) + 1
            budget -= len(chunk.text)
            hits.append(Hit(chunk=chunk, score=float(score)))

        if not hits:
            return Retrieval([], float(best), refused=True,
                             reason="all candidates filtered out")
        return Retrieval(hits, float(best), refused=False)
