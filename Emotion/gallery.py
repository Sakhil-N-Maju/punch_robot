"""Persistent identity store: one embedding per enrolled person, plus the
matching policy.

WHAT IS STORED (and what is not)
--------------------------------
Stored: a name, a 512-float embedding, an enrolment timestamp, and a consent
record. NOT stored: the reference photograph, any crop, any frame. The
embedding is a one-way-ish projection -- it is not a photo and cannot be
displayed as one -- but it is still biometric data about an identifiable
person, so:

  * the gallery file lives OUTSIDE the repo (default /opt/punch/identities/)
    and is listed in .gitignore. This repo is public. Never commit it.
  * every entry carries a `consent` record. `enroll.py` refuses to write an
    entry without one.
  * `enroll.py --forget NAME` deletes an entry outright.

See README "Consent policy" for the full posture and what to tell visitors.

THE MATCHING POLICY
-------------------
Three ways a frame can fail to produce a name, and all three must produce
"unknown" rather than a guess:

  1. Below threshold -- nobody in the gallery is close enough.
  2. Insufficient margin -- the best and second-best matches are too close
     together to tell apart.
  3. Empty gallery / collapsed recogniser -- nothing to match against.

A companion robot greeting a stranger by the wrong name is the worst
failure this module can produce: it is confidently wrong, it is memorable,
and it happens in public. Every ambiguity resolves to "unknown".
"""

import json
import logging
import os
import tempfile
from typing import NamedTuple, Optional

import numpy as np

import guards

log = logging.getLogger("gallery")

SCHEMA_VERSION = 2


class Match(NamedTuple):
    status: str                    # "known" | "unknown"
    name: Optional[str]            # None when unknown
    score: float                   # cosine similarity of the best candidate
    margin: float                  # best - second_best (0.0 if only one entry)
    reason: str                    # why it was unknown, "" when known


class Gallery:
    """Loads, matches against, and hot-reloads the identity store."""

    def __init__(self, path, model_fingerprint=None,
                 threshold=None, margin=0.10):
        self.path = path
        self.model_fingerprint = model_fingerprint
        self._threshold_override = threshold
        self.margin = margin

        self.names = []
        self.owner = np.zeros((0,), np.int32)         # template row -> person index
        self.matrix = np.zeros((0, 0), np.float32)    # (M, dim), rows unit-norm
        self.threshold = None
        self.meta = {}
        self._mtime = None
        self.load()

    # ---------------- persistence ----------------

    @staticmethod
    def empty_doc(model_fingerprint=None):
        return {
            "schema": SCHEMA_VERSION,
            "model": model_fingerprint or {},
            "threshold": None,
            "threshold_meta": {},
            "people": [],
        }

    def read_doc(self):
        if not os.path.exists(self.path):
            return self.empty_doc(self.model_fingerprint)
        with open(self.path, "r", encoding="utf-8") as f:
            return json.load(f)

    def write_doc(self, doc):
        """Atomic replace, and 0600 -- this file is biometric data."""
        d = os.path.dirname(self.path) or "."
        os.makedirs(d, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=d, prefix=".gallery.")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(doc, f, indent=2)
            os.chmod(tmp, 0o600)
            os.replace(tmp, self.path)
        except BaseException:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise
        self.load()

    def load(self):
        doc = self.read_doc()
        people = doc.get("people", [])
        self.names = [p["name"] for p in people]
        rows, owners = [], []
        for idx, person in enumerate(people):
            # Support both schema v2 (multi-template) and legacy v1 (single vector).
            templates = person.get("templates")
            if templates:
                for tmpl in templates:
                    vec = tmpl["embedding"] if isinstance(tmpl, dict) else tmpl
                    rows.append(vec)
                    owners.append(idx)
            elif "embedding" in person and person["embedding"] is not None:
                rows.append(person["embedding"])
                owners.append(idx)
        if rows:
            m = np.asarray(rows, dtype=np.float32)
            # Re-normalise on load rather than trusting the file: an entry
            # hand-edited or written by an older tool must not skew cosines.
            self.matrix = guards.l2_normalise(m)
            self.owner = np.asarray(owners, dtype=np.int32)
        else:
            self.matrix = np.zeros((0, 0), np.float32)
            self.owner = np.zeros((0,), np.int32)

        self.threshold = (self._threshold_override
                          if self._threshold_override is not None
                          else doc.get("threshold"))
        self.meta = doc.get("threshold_meta", {})
        self._mtime = os.path.getmtime(self.path) if os.path.exists(self.path) else None

        self._check_model_fingerprint(doc.get("model", {}))
        if people and self.threshold is None:
            log.warning(
                "gallery has %d entries but no calibrated threshold. Run "
                "calibrate_threshold.py -- until then every match resolves to "
                "'unknown', because shipping a guessed threshold is how a "
                "robot ends up greeting strangers by name.", len(people))
        self._check_threshold_freshness(len(people))
        return self

    def _check_threshold_freshness(self, n_people):
        """A threshold is only valid for the gallery size it was measured on.

        The robot performs identification: every visitor is compared against
        the whole gallery and the best match wins, so the chance that
        *somebody* is falsely accepted grows with each person enrolled --
        roughly 1 - (1 - FAR_pair)^N. A threshold measured at 12 enrolled is
        quietly too permissive at 25, and nothing else in the system would
        ever say so.
        """
        n_at = self.meta.get("n_people_at_calibration")
        if not n_at or self.threshold is None or n_people <= n_at:
            return
        log.warning(
            "threshold %.4f was calibrated with %d enrolled; there are now "
            "%d. Identification false-accept rate rises with gallery size, so "
            "this threshold is now more permissive than the measured one. "
            "Re-run calibrate_threshold.py.", self.threshold, n_at, n_people)

    def _check_model_fingerprint(self, stored):
        """Embeddings from two different recognisers are not comparable --
        the cosine between them is meaningless, not merely noisy. If the
        gallery was enrolled with a different model or quantisation than the
        one now loaded, say so loudly."""
        if not stored or not self.model_fingerprint:
            return
        if stored != self.model_fingerprint:
            log.error(
                "GALLERY/MODEL MISMATCH: gallery was enrolled with %s but the "
                "running recogniser is %s. Cosine similarities between them "
                "are meaningless. Re-enrol everyone, or switch back to the "
                "original model.", stored, self.model_fingerprint)

    def maybe_reload(self):
        """Hot-reload if the file changed on disk (enrol without a restart)."""
        if not os.path.exists(self.path):
            return False
        mtime = os.path.getmtime(self.path)
        if mtime != self._mtime:
            log.info("gallery changed on disk, reloading")
            self.load()
            return True
        return False

    # ---------------- mutation ----------------

    def add(self, name, embedding=None, consent=None, meta=None, replace=False,
            templates=None, display_name=None, role=None):
        doc = self.read_doc()
        doc.setdefault("people", [])
        if not replace and any(p["name"] == name for p in doc["people"]):
            raise ValueError(
                f"{name!r} is already enrolled. Use --replace to overwrite, or "
                f"--forget to remove.")

        tmpl_entries = []
        if templates:
            for t in templates:
                if isinstance(t, dict):
                    emb_list = [float(v) for v in np.asarray(t["embedding"]).ravel()]
                    tmpl_entries.append({**t, "embedding": emb_list})
                else:
                    tmpl_entries.append({
                        "embedding": [float(v) for v in np.asarray(t).ravel()],
                    })
        elif embedding is not None:
            tmpl_entries.append({
                "tag": "mean",
                "embedding": [float(v) for v in np.asarray(embedding).ravel()],
            })
        else:
            raise ValueError("add() requires either embedding or templates")

        entry = {
            "name": name,
            "templates": tmpl_entries,
            "consent": consent or {},
            **(meta or {}),
        }
        if display_name is not None:
            entry["display_name"] = display_name
        if role is not None:
            entry["role"] = role

        doc["people"] = [p for p in doc["people"] if p["name"] != name]
        doc["people"].append(entry)
        doc["model"] = self.model_fingerprint or doc.get("model", {})
        doc["schema"] = SCHEMA_VERSION
        self.write_doc(doc)

    def forget(self, name):
        doc = self.read_doc()
        before = len(doc.get("people", []))
        doc["people"] = [p for p in doc.get("people", []) if p["name"] != name]
        self.write_doc(doc)
        return before - len(doc["people"])

    def set_threshold(self, value, meta):
        doc = self.read_doc()
        doc["threshold"] = float(value)
        doc["threshold_meta"] = meta
        self.write_doc(doc)

    # ---------------- matching ----------------

    def __len__(self):
        return len(self.names)

    def person_similarities(self, embedding):
        """Return max cosine similarity per enrolled person across templates."""
        if len(self.names) == 0 or self.matrix.size == 0:
            return np.zeros((0,), np.float32)
        e = guards.l2_normalise(np.asarray(embedding, np.float32).ravel())
        if e.size != self.matrix.shape[1]:
            raise ValueError(f"dim mismatch {e.size} vs {self.matrix.shape[1]}")
        raw_sims = self.matrix @ e
        per_person = np.full(len(self.names), -np.inf, dtype=np.float32)
        np.maximum.at(per_person, self.owner, raw_sims)
        return per_person

    def match(self, embedding):
        """Compare one live embedding against the gallery (aggregated per person)."""
        if len(self.names) == 0:
            return Match("unknown", None, 0.0, 0.0, "gallery is empty")
        if self.threshold is None:
            return Match("unknown", None, 0.0, 0.0, "no calibrated threshold")

        try:
            sims = self.person_similarities(embedding)
        except ValueError as exc:
            return Match("unknown", None, 0.0, 0.0, str(exc))

        order = np.argsort(sims)[::-1]
        best = int(order[0])
        best_score = float(sims[best])
        second = float(sims[order[1]]) if len(order) > 1 else -1.0
        margin = best_score - second if len(order) > 1 else 0.0

        if best_score < self.threshold:
            return Match("unknown", None, best_score, margin,
                         f"below threshold ({best_score:.3f} < {self.threshold:.3f})")
        if len(order) > 1 and margin < self.margin:
            return Match("unknown", None, best_score, margin,
                         f"ambiguous: {self.names[best]} vs "
                         f"{self.names[int(order[1])]} within {margin:.3f}")
        return Match("known", self.names[best], best_score, margin, "")
