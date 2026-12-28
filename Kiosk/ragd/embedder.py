"""Turning text into vectors, with a real embedder and a dependency-free one.

Two implementations, and the difference between them matters enough to spell
out rather than hide behind a factory function:

``SentenceTransformerEmbedder`` -- the real one. all-MiniLM-L6-v2 (Apache-2.0,
384 dims, ~90MB) understands that "who runs the CS department" and "Head of
the Computer Science & Engineering department" are the same question. This is
what should run on the board.

``HashingEmbedder`` -- pure Python, no dependencies, no model download,
deterministic. Hashed TF-IDF: it hashes words, word bigrams and character
n-grams into a fixed-width vector and weights each by inverse document
frequency fitted on the corpus. It captures *lexical* overlap only, so it
matches "library hours" to the library chunk and does NOT match "where can I
borrow books" to it. It is the default because it makes a fresh checkout and
the whole test suite work with nothing installed, and because it is an honest
floor -- retrieval quality with it is a lower bound on the real model's, never
an over-estimate. Deploying with ``RAG_EMBEDDER=hashing`` means Punch refuses
more questions than it needs to; it does not mean Punch answers them wrongly,
which is the failure mode this whole service is built to avoid.

**Why IDF and not plain term frequency.** Without it, a question's rare,
discriminating word ("CSE") counts for no more than its common ones, and a
long chunk full of "ASIET ... department ... at ASIET" out-ranks the short
chunk that actually answers the question. That is not a hypothetical: the
first version of this file used plain TF and ranked an events chunk above the
CSE head-of-department chunk for "Who is the HOD of CSE?" -- one of the four
questions the kiosk itself prints on its home screen. IDF has to be fitted on
the corpus, which means an index and the queries run against it must share the
same fitted state; ``state()``/``load_state()`` exist for that, and index.py
persists it.

All embedders expose ``dim``, ``encode(texts) -> list of lists of floats``
L2-normalised so a dot product IS cosine similarity (index.py relies on this
and does not re-normalise), ``fingerprint()``, and the ``state`` pair above.

``fingerprint()`` is what index.py stores alongside the vectors and refuses to
load across. Mixing an index built by one embedder with queries embedded by
another produces plausible-looking similarity scores that are meaningless,
which would defeat the min_score gate silently -- the one failure this design
cannot tolerate quietly.
"""

import hashlib
import json
import math
import re
import urllib.request

_WORD_RE = re.compile(r"[a-z0-9]+")

# Words that carry no retrieval signal but are common in spoken kiosk
# questions ("where is the ...", "who is the ..."). Dropped by the hashing
# embedder only; the real model handles them fine on its own.
_STOP = frozenset("""
a an and are as at be by can could do does for from get give had has have how
i if in into is it its me my of on or please should so tell that the their
them there these they this to us was we what when where which who whom whose
why will with would you your about
""".split())


def _tokens(text):
    # Single characters are dropped: they are almost all fragments of
    # something else ("what's" -> what, s; "Dr. Ramani Bai V" -> ..., v) and
    # they are common enough to add noise while discriminating nothing.
    return [t for t in _WORD_RE.findall((text or "").lower()) if len(t) > 1]


class HashingEmbedder:
    """Deterministic lexical embedding: hashed unigrams, bigrams and character
    4-grams, sublinear term frequency, IDF weighting, L2-normalised.

    Character n-grams are in there so that a misspelling a visitor types on
    the on-screen keyboard ("admisions") still overlaps the right chunk --
    with word hashing alone a single typo drops the term's contribution to
    zero. Sublinear tf (1 + log count) stops a chunk that repeats "ASIET"
    eight times from dominating on that word alone, and IDF (see the module
    docstring) stops "ASIET" from counting at all in a corpus where every
    chunk says it.

    Unfitted, it behaves exactly as plain TF -- every IDF is 1.0. That keeps
    it usable in a unit test with a three-chunk corpus, where document
    frequencies are meaningless anyway.
    """

    name = "hashing"

    def __init__(self, dim=2048):
        if dim < 32:
            raise ValueError("hashing dim too small to be useful")
        self.dim = int(dim)
        self._idf = None    # list of floats, one per slot, or None if unfitted
        self._known = None  # feature keys the corpus actually contains

    def fingerprint(self):
        # The fitted IDF is NOT part of the fingerprint: it is persisted with
        # the index and restored into the query-side embedder (see
        # index.py/load_state), so the two are the same object's state rather
        # than two configurations that need to be told apart.
        return f"hashing:{self.dim}"

    # -- fitted state -----------------------------------------------------
    def fit(self, texts):
        """Learn, from the corpus: which features exist in it, and how rare
        each hash slot is.

        The vocabulary half is the important one, and it is what makes this
        embedder usable rather than merely cheap. Without it, a query word
        that appears **nowhere** in the corpus -- "wifi", "poem", "France" --
        still hashes into some slot, and that slot is very likely occupied by
        an unrelated chunk feature, because a few thousand features do not fit
        collision-free into a few thousand slots. The query then scores
        against a chunk purely by accident. Measured on the real corpus before
        this was added: "How do I fix my wifi?" scored 0.160 against the
        hostels chunk, higher than "Who is the HOD of CSE?" scored against the
        correct answer. That is not a weak-recall problem, it is a broken
        refusal gate -- min_score cannot separate signal from noise if the
        noise is louder.

        With the vocabulary, an unknown feature is dropped, an entirely
        unknown question produces the zero vector, and its score is exactly
        0.0 -- which is the honest answer and the one min_score is designed
        for. Collisions between two features that both genuinely occur remain;
        those at least mean something in both places.

        IDF is fitted per hash *slot* rather than per term, because hashing has
        already thrown the terms away.
        """
        n = 0
        df = [0] * self.dim
        known = set()
        for text in texts:
            n += 1
            keys = self._features(text).keys()
            known.update(keys)
            for slot in {self._slot(key) for key in keys}:
                df[slot] += 1
        if n == 0:
            self._idf = self._known = None
            return self
        # Smoothed IDF, always >= 1.0, so a slot present in every chunk is
        # damped to near-nothing but never becomes zero or negative.
        self._idf = [math.log((n + 1.0) / (d + 1.0)) + 1.0 for d in df]
        self._known = known
        return self

    def state(self):
        if not self._idf:
            return {}
        # The vocabulary is stored as sorted keys so the index file is
        # diffable and reproducible. It is the bulk of the state (a few
        # thousand short strings); that is a fair price for the ranking it
        # buys, and it is written once per rebuild, not per query.
        return {"idf": self._idf, "vocab": sorted(self._known or ())}

    def load_state(self, state):
        state = state or {}
        idf = state.get("idf")
        if idf and len(idf) == self.dim:
            self._idf = [float(x) for x in idf]
            vocab = state.get("vocab")
            self._known = set(vocab) if vocab else None
        else:
            self._idf = self._known = None
        return self

    def _slot(self, key):
        return int.from_bytes(hashlib.md5(key.encode("utf-8")).digest()[:4],
                              "big") % self.dim

    def _features(self, text):
        toks = _tokens(text)
        content = [t for t in toks if t not in _STOP]
        feats = {}

        def bump(key, weight=1.0):
            feats[key] = feats.get(key, 0.0) + weight

        for t in content:
            bump(f"w:{t}")
        for a, b in zip(content, content[1:]):
            # Bigrams are worth more than single words: "computer science"
            # should beat a chunk that merely says "science".
            bump(f"b:{a}_{b}", 1.5)
        for t in content:
            if len(t) >= 5:
                for i in range(len(t) - 3):
                    bump(f"c:{t[i:i + 4]}", 0.35)
        return feats

    def _vector(self, text):
        vec = [0.0] * self.dim
        for key, count in self._features(text).items():
            if self._known is not None and key not in self._known:
                continue  # a word the corpus does not contain; see fit()
            h = hashlib.md5(key.encode("utf-8")).digest()
            idx = int.from_bytes(h[:4], "big") % self.dim
            # Signed hashing: half the features get a negative slot, which
            # keeps unrelated collisions from all pushing similarity upward.
            sign = 1.0 if h[4] & 1 else -1.0
            weight = 1.0 + math.log(count) if count > 1.0 else count
            if self._idf is not None:
                weight *= self._idf[idx]
            vec[idx] += sign * weight
        norm = math.sqrt(sum(v * v for v in vec))
        if norm == 0.0:
            return vec
        return [v / norm for v in vec]

    def encode(self, texts):
        return [self._vector(t) for t in texts]


class SentenceTransformerEmbedder:
    """sentence-transformers, imported lazily.

    The import is inside __init__ on purpose: config.py, ingest.py and the
    tests all import this module, and none of them should require torch to be
    installed to do so.
    """

    name = "sentence-transformers"

    def __init__(self, model_name="sentence-transformers/all-MiniLM-L6-v2"):
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise ImportError(
                "sentence-transformers is not installed. Either "
                "`pip install -r requirements.txt` on the board, or run with "
                "RAG_EMBEDDER=hashing (see embedder.py -- lexical only, "
                "weaker recall, no download)."
            ) from exc
        self.model_name = model_name
        self._model = SentenceTransformer(model_name)
        self.dim = int(self._model.get_sentence_embedding_dimension())

    def fingerprint(self):
        return f"sentence-transformers:{self.model_name}:{self.dim}"

    # Stateless: the model is the state, and it is identified by the
    # fingerprint. Present so index.py can treat both embedders alike.
    def state(self):
        return {}

    def load_state(self, state):
        return self

    def encode(self, texts):
        vecs = self._model.encode(
            list(texts), normalize_embeddings=True, show_progress_bar=False,
        )
        return [list(map(float, v)) for v in vecs]


class OllamaEmbedder:
    """A meaning-based model served by the Ollama already used for answers
    (all-minilm is all-MiniLM-L6-v2, about 45 MB). No torch needed."""

    name = "ollama"

    def __init__(self, model_name="all-minilm", url="http://127.0.0.1:11434"):
        self.model_name = model_name
        self.url = url.rstrip("/") + "/api/embed"
        self.dim = len(self._embed(["dimension check"])[0])

    def _embed(self, texts):
        body = json.dumps({"model": self.model_name, "input": texts}).encode("utf-8")
        request = urllib.request.Request(
            self.url, body, {"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=120) as response:
            return json.load(response)["embeddings"]

    def fingerprint(self):
        return f"ollama:{self.model_name}:{self.dim}"

    def state(self):
        return {}

    def load_state(self, state):
        return self

    def encode(self, texts):
        out = []
        for vec in self._embed(list(texts)):
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            out.append([v / norm for v in vec])
        return out


class MixedEmbedder:
    """Matching words and matching meaning together. The two unit vectors are
    joined, so a dot product is weight * word score + (1 - weight) * meaning
    score and index.py needs no change."""

    name = "mixed"

    def __init__(self, words, meaning, weight=0.5):
        self.words, self.meaning = words, meaning
        self.weight = float(weight)
        self.dim = words.dim + meaning.dim

    def fingerprint(self):
        return (f"mixed:{self.weight}:{self.words.fingerprint()}+"
                f"{self.meaning.fingerprint()}")

    def fit(self, texts):
        self.words.fit(texts)
        return self

    def state(self):
        return self.words.state()

    def load_state(self, state):
        self.words.load_state(state)
        return self

    def encode(self, texts):
        texts = list(texts)
        a, b = math.sqrt(self.weight), math.sqrt(1.0 - self.weight)
        return [[a * v for v in w] + [b * v for v in m]
                for w, m in zip(self.words.encode(texts), self.meaning.encode(texts))]


def get_embedder(config):
    if config.embedder in ("ollama", "mixed"):
        model = config.embedding_model
        if model.startswith("sentence-transformers/"):
            model = "all-minilm"
        meaning = OllamaEmbedder(model, config.embed_url)
        if config.embedder == "ollama":
            return meaning
        return MixedEmbedder(HashingEmbedder(dim=config.hashing_dim), meaning,
                             config.mix_weight)
    if config.embedder == "hashing":
        return HashingEmbedder(dim=config.hashing_dim)
    if config.embedder in ("sentence-transformers", "st"):
        return SentenceTransformerEmbedder(config.embedding_model)
    raise ValueError(
        f"unknown RAG_EMBEDDER={config.embedder!r} "
        f"(expected 'hashing', 'ollama', 'mixed' or 'sentence-transformers')"
    )
