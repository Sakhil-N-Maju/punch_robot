"""The Chunk type -- one retrievable, individually-citable fact.

Why a dataclass and not just a string: every answer this service produces
has to be traceable back to a specific verified fact (Architecture/
ARCHITECTURE.md section 5). A bare string in a vector store cannot tell the
kiosk *where* an answer came from, and cannot be shown to a visitor or to
Dr. Sarika as provenance. So a chunk carries its origin with it, and
protocol.py forwards that origin to the browser alongside the reply.

Chunk ids are a hash of (source, section, text) rather than a counter, so:

  * rebuilding the index after an unrelated edit to asietContent.js does not
    renumber every chunk, which keeps `tools/build_index.py --report` diffs
    readable; and
  * an id in a log line still identifies the same fact after a rebuild.

Nothing here imports numpy or any model library -- ingest.py, the tests and
`build_index.py --dry-run` all work on a machine with nothing installed.
"""

import hashlib
import json
import re
from dataclasses import dataclass, asdict, field

# Chunk kinds. These are not decorative: retriever.py uses them for source
# diversity (don't return four faculty rows and crowd out the one contact
# chunk that actually answers the question), and prompt.py labels context
# blocks with them so the model can tell a phone number from a programme
# name.
KIND_INSTITUTION = "institution"
KIND_CONTACT = "contact"
KIND_PROGRAM = "program"
KIND_DEPARTMENT = "department"
KIND_FACULTY = "faculty"
KIND_FACILITY = "facility"
KIND_ADMISSION = "admission"
KIND_EVENT = "event"
KIND_ACCREDITATION = "accreditation"
KIND_CLUB = "club"
KIND_DOCUMENT = "document"  # from sources_dir, i.e. human-checked text files

ALL_KINDS = (
    KIND_INSTITUTION, KIND_CONTACT, KIND_PROGRAM, KIND_DEPARTMENT,
    KIND_FACULTY, KIND_FACILITY, KIND_ADMISSION, KIND_EVENT,
    KIND_ACCREDITATION, KIND_CLUB, KIND_DOCUMENT,
)


@dataclass
class Chunk:
    text: str            # the fact, as a self-contained sentence or two
    kind: str            # one of ALL_KINDS
    section: str         # human-readable origin, e.g. "programs.ug"
    source: str          # "asietContent.js" or a filename under data/sources/
    title: str = ""      # short label for citation, e.g. "Contact numbers"
    id: str = ""         # filled by __post_init__ if not given

    def __post_init__(self):
        self.text = _normalise_ws(self.text)
        if not self.title:
            self.title = self.section
        if not self.id:
            self.id = make_id(self.source, self.section, self.text)

    def to_dict(self):
        return asdict(self)

    @staticmethod
    def from_dict(d):
        return Chunk(
            text=d["text"], kind=d["kind"], section=d["section"],
            source=d["source"], title=d.get("title", ""), id=d.get("id", ""),
        )

    def citation(self):
        """What the kiosk shows under an answer, and what a reviewer checks
        the answer against. Deliberately names the file, not a URL: the
        content module is the thing that was verified (see its own header),
        the website is where it came from."""
        return f"{self.title} ({self.source})"


def _normalise_ws(text):
    return re.sub(r"\s+", " ", (text or "")).strip()


def make_id(source, section, text):
    h = hashlib.sha1(f"{source}|{section}|{_normalise_ws(text)}".encode("utf-8"))
    return h.hexdigest()[:12]


def split_long(text, max_chars):
    """Split an over-long chunk on sentence boundaries.

    Chunks here are built one-fact-at-a-time from structured data, so this
    almost never fires -- it exists for the free-text documents in
    data/sources/, and as a guard so one runaway field cannot swallow the
    whole context budget. Splitting on sentences rather than a fixed window
    keeps each piece independently true, which matters because any piece can
    be retrieved on its own without the others.
    """
    text = _normalise_ws(text)
    if len(text) <= max_chars:
        return [text] if text else []
    sentences = re.split(r"(?<=[.!?])\s+", text)
    out, cur = [], ""
    for s in sentences:
        if not cur:
            cur = s
        elif len(cur) + 1 + len(s) <= max_chars:
            cur = f"{cur} {s}"
        else:
            out.append(cur)
            cur = s
        # A single sentence longer than the budget: hard-wrap it on words
        # rather than dropping it.
        while len(cur) > max_chars:
            cut = cur.rfind(" ", 0, max_chars)
            if cut <= 0:
                cut = max_chars
            out.append(cur[:cut].strip())
            cur = cur[cut:].strip()
    if cur:
        out.append(cur)
    return [c for c in out if c]


def save(chunks, path):
    payload = {"version": 1, "chunks": [c.to_dict() for c in chunks]}
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=1, sort_keys=True)


def load(path):
    with open(path, encoding="utf-8") as fh:
        payload = json.load(fh)
    return [Chunk.from_dict(d) for d in payload["chunks"]]


def validate(chunks):
    """Return a list of human-readable problems. Called by build_index.py
    before anything is embedded -- a bad corpus should fail at build time on
    a laptop, not at 10am in front of a visitor."""
    problems = []
    seen = {}
    for c in chunks:
        if not c.text:
            problems.append(f"{c.id}: empty text ({c.section})")
        if c.kind not in ALL_KINDS:
            problems.append(f"{c.id}: unknown kind {c.kind!r} ({c.section})")
        if c.id in seen and seen[c.id] != c.text:
            problems.append(f"{c.id}: id collision between two different texts")
        seen[c.id] = c.text
    return problems
