"""The vector store: a flat cosine index over the chunk corpus.

**Why not FAISS or Chroma**, both of which ARCHITECTURE.md section 5 names as
candidates. The corpus this kiosk indexes is a few hundred chunks -- the whole
of asietContent.js is 560 lines. A brute-force dot product over 300x384 floats
is well under a millisecond in numpy and a few milliseconds in pure Python;
an approximate-nearest-neighbour library buys nothing measurable at this size
and costs a compiled aarch64 dependency, an on-disk format this project does
not control, and a second thing to get right when the index is rebuilt on a
timer. That is the same trade the rest of this repo already makes
(Emotion/README.md "Design decisions" on SCRFD-500M; Speech/ on writing the
sd_notify datagram by hand rather than taking python-systemd). If the corpus
ever grows past a few thousand chunks, revisit -- the `search` interface here
is deliberately the only thing retriever.py depends on, so swapping the
implementation is a contained change.

numpy is used when present and a pure-Python path runs when it is not, so the
test suite and a laptop checkout need nothing installed. Both paths are the
same arithmetic; the pure-Python one is slower, not different.

**The fingerprint check is the important part of this file.** Vectors from two
different embedders live in the same space arithmetically and produce
perfectly ordinary-looking similarity scores that mean nothing. That would
silently defeat retriever.py's min_score gate -- the one mechanism standing
between a visitor and a confidently wrong answer. So an index records which
embedder built it and refuses to load against a different one, loudly.
"""

import json
import os

try:  # optional, see module docstring
    import numpy as _np
except ImportError:  # pragma: no cover - exercised by whichever env lacks it
    _np = None

from chunks import Chunk

INDEX_VERSION = 1
_META = "index.json"
_VECS_NPY = "vectors.npy"
_VECS_JSON = "vectors.json"


class IndexError_(RuntimeError):
    """Raised for a corrupt or mismatched index. Named with a trailing
    underscore so it cannot shadow the builtin IndexError, which means
    something entirely different and would be a nasty thing to confuse in a
    traceback."""


class VectorIndex:
    def __init__(self, chunks, vectors, fingerprint, embedder_state=None):
        if len(chunks) != len(vectors):
            raise IndexError_(
                f"corpus/vector length mismatch: {len(chunks)} chunks, "
                f"{len(vectors)} vectors"
            )
        self.chunks = list(chunks)
        self.fingerprint = fingerprint
        # Whatever the embedder had to learn from the corpus (the hashing
        # embedder's fitted IDF). Persisted with the index and pushed back
        # into the query-side embedder on load, so a query is embedded in
        # exactly the space the chunks were.
        self.embedder_state = embedder_state or {}
        self.dim = len(vectors[0]) if vectors else 0
        if _np is not None:
            self._matrix = _np.asarray(vectors, dtype="float32") if vectors else None
            self._vectors = None
        else:
            self._matrix = None
            self._vectors = [list(map(float, v)) for v in vectors]

    def __len__(self):
        return len(self.chunks)

    # -- build ------------------------------------------------------------
    @classmethod
    def build(cls, chunks, embedder, batch=64):
        """Embed every chunk and return an index.

        Chunks are embedded as ``"<title>. <text>"``: the title repeats the
        department or facility name that the chunk body may only imply, and at
        retrieval time a visitor's question usually contains exactly that
        name. It is a cheap, honest recall win, not a trick -- the title is
        drawn from the same verified content as the text.

        The embedder is fitted on the corpus first when it supports fitting.
        Doing it here rather than in the caller means an index can never be
        built against an unfitted embedder by accident -- and the fitted state
        travels with the index from this point on.
        """
        texts = [f"{c.title}. {c.text}" for c in chunks]
        if hasattr(embedder, "fit"):
            embedder.fit(texts)
        vectors = []
        for i in range(0, len(texts), batch):
            vectors.extend(embedder.encode(texts[i:i + batch]))
        state = embedder.state() if hasattr(embedder, "state") else {}
        return cls(chunks, vectors, embedder.fingerprint(), state)

    # -- search -----------------------------------------------------------
    def search(self, query_vector, k=4):
        """Return [(position, score)] for the k best chunks, best first.

        Scores are cosine similarities because every vector on both sides is
        L2-normalised by the embedder (see embedder.py). Nothing here
        re-normalises; if a future embedder stops normalising, this returns
        dot products that no longer live in [-1, 1] and min_score becomes
        meaningless -- hence the assertion in the tests.
        """
        if not self.chunks:
            return []
        k = max(1, min(int(k), len(self.chunks)))
        if _np is not None and self._matrix is not None:
            q = _np.asarray(query_vector, dtype="float32")
            scores = self._matrix @ q
            # argpartition then sort just the top-k: O(n) instead of O(n log n).
            # At this corpus size it is indistinguishable; it is written this
            # way so growth does not quietly become the slow path.
            top = _np.argpartition(-scores, k - 1)[:k]
            top = top[_np.argsort(-scores[top])]
            return [(int(i), float(scores[i])) for i in top]
        scored = [
            (i, sum(a * b for a, b in zip(vec, query_vector)))
            for i, vec in enumerate(self._vectors)
        ]
        scored.sort(key=lambda pair: -pair[1])
        return [(i, float(s)) for i, s in scored[:k]]

    def chunk(self, position):
        return self.chunks[position]

    # -- persistence ------------------------------------------------------
    def save(self, index_dir):
        os.makedirs(index_dir, exist_ok=True)
        meta = {
            "version": INDEX_VERSION,
            "fingerprint": self.fingerprint,
            "dim": self.dim,
            "count": len(self.chunks),
            "vectors_file": _VECS_NPY if _np is not None else _VECS_JSON,
            "embedder_state": self.embedder_state,
            "chunks": [c.to_dict() for c in self.chunks],
        }
        # Write vectors first, metadata second. A crash between the two leaves
        # metadata pointing at nothing and load() fails loudly; the reverse
        # order could leave metadata that looks valid over stale vectors.
        if _np is not None:
            _np.save(os.path.join(index_dir, _VECS_NPY), self._matrix)
        else:
            with open(os.path.join(index_dir, _VECS_JSON), "w") as fh:
                json.dump(self._vectors, fh)
        with open(os.path.join(index_dir, _META), "w", encoding="utf-8") as fh:
            json.dump(meta, fh, ensure_ascii=False, indent=1, sort_keys=True)

    @classmethod
    def load(cls, index_dir, embedder=None):
        meta_path = os.path.join(index_dir, _META)
        if not os.path.exists(meta_path):
            raise IndexError_(
                f"no index at {index_dir}. Build one with "
                f"`python3 tools/build_index.py`."
            )
        with open(meta_path, encoding="utf-8") as fh:
            meta = json.load(fh)
        if meta.get("version") != INDEX_VERSION:
            raise IndexError_(
                f"index format v{meta.get('version')} but this code expects "
                f"v{INDEX_VERSION}; rebuild with tools/build_index.py"
            )
        if embedder is not None and meta.get("fingerprint") != embedder.fingerprint():
            raise IndexError_(
                f"index was built by {meta.get('fingerprint')!r} but the "
                f"running service embeds queries with "
                f"{embedder.fingerprint()!r}. Similarity scores across two "
                f"embedders are meaningless, which would defeat the "
                f"min_score refusal gate -- refusing to load. Rebuild with "
                f"tools/build_index.py."
            )
        vf = meta.get("vectors_file", _VECS_NPY)
        vpath = os.path.join(index_dir, vf)
        if not os.path.exists(vpath):
            # Tolerate an index written on a machine with numpy and read on one
            # without, or vice versa -- both files hold the same numbers.
            alt = _VECS_JSON if vf == _VECS_NPY else _VECS_NPY
            if os.path.exists(os.path.join(index_dir, alt)):
                vpath, vf = os.path.join(index_dir, alt), alt
            else:
                raise IndexError_(f"index metadata points at missing {vf}")
        if vf == _VECS_NPY:
            if _np is None:
                raise IndexError_(
                    "index vectors are in .npy but numpy is not installed; "
                    "rebuild with tools/build_index.py on this machine"
                )
            vectors = _np.load(vpath).tolist()
        else:
            with open(vpath) as fh:
                vectors = json.load(fh)
        chunks = [Chunk.from_dict(d) for d in meta["chunks"]]
        state = meta.get("embedder_state") or {}
        # Push the corpus-fitted state back into the embedder that will encode
        # queries. Without this a query is embedded unweighted while the chunks
        # are IDF-weighted -- the two live in different spaces and every score
        # is quietly wrong, which is the same class of failure the fingerprint
        # check above exists to prevent.
        if embedder is not None and hasattr(embedder, "load_state"):
            embedder.load_state(state)
        return cls(chunks, vectors, meta.get("fingerprint", ""), state)


def index_exists(index_dir):
    return os.path.exists(os.path.join(index_dir, _META))
