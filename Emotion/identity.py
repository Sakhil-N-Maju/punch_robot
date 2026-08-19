"""Per-track identity resolution: when to embed, how to vote, when to latch.

This is the layer that turns a per-frame, per-face gallery lookup into a
stable claim about who is standing in front of the robot.

Three ideas, in order of importance:

1. **Latch to the track, not the frame.** One decision per person per visit,
   not one per frame. This is what makes recognition affordable (see
   tracker.py) and what stops the greeting stuttering between names.

2. **k-of-n voting before committing.** A single frame can be blurred,
   half-turned, or backlit. Requiring k agreeing votes out of n embeddings
   costs a third of a second and removes most single-frame errors. Note that
   "unknown" votes fill the window but can never latch a name -- the
   asymmetry is deliberate.

3. **Re-verify periodically.** IoU tracking can swap two tracks when people
   cross paths. Without re-verification a swap would keep the wrong name
   latched for the rest of the visit. Re-verifying every `reverify_s`
   bounds how long a swap can go unnoticed, at a cost of one embedding per
   person per interval.
"""

import logging
import time
from collections import Counter

log = logging.getLogger("identity")


class TrackState:
    __slots__ = ("track_id", "status", "name", "score", "reason",
                 "votes", "decided_at", "embeds")

    def __init__(self, track_id):
        self.track_id = track_id
        self.status = "pending"   # "pending" | "known" | "unknown"
        self.name = None
        self.score = 0.0
        self.reason = ""
        self.votes = []           # labels collected in the current window
        self.decided_at = None    # monotonic time the current verdict landed
        self.embeds = 0           # embeddings ever computed for this track

    def as_payload(self):
        return {
            "status": self.status,
            "name": self.name if self.status == "known" else None,
            "score": round(float(self.score), 3),
        }


class IdentityResolver:
    def __init__(self, cfg, gallery, clock=time.monotonic):
        self.cfg = cfg
        self.gallery = gallery
        self.clock = clock
        self.states = {}

    # ---------------- scheduling ----------------

    def needs_embedding(self, track_id):
        """True if this track should be embedded on this frame.

        False for the overwhelming majority of frames -- that is the point.
        """
        st = self.states.get(track_id)
        if st is None:
            return True                     # brand-new track
        if st.status == "pending":
            return True                     # still filling the vote window
        if st.votes:
            return True                     # re-verification in progress
        age = self.clock() - (st.decided_at or 0.0)
        return age >= self.cfg.reverify_s   # time to re-check

    def select_for_embedding(self, tracks):
        """Pick which visible tracks to embed this frame, largest face first,
        capped by max_embeds_per_frame so a crowd cannot blow the budget."""
        wanted = [t for t in tracks if t.missed == 0 and self.needs_embedding(t.id)]
        return wanted[:max(1, self.cfg.max_embeds_per_frame)]

    # ---------------- voting ----------------

    def observe(self, track_id, match):
        """Record one gallery match for a track and update its verdict."""
        st = self.states.setdefault(track_id, TrackState(track_id))
        st.embeds += 1
        label = match.name if match.status == "known" else None
        st.votes.append(label)
        st.score = match.score   # most recent evidence, not a running best

        named = Counter(v for v in st.votes if v is not None)
        if named:
            top, count = named.most_common(1)[0]
            if count >= self.cfg.vote_k:
                self._decide(st, "known", top, match.score, "")
                return st

        if len(st.votes) >= self.cfg.vote_n:
            self._decide(st, "unknown", None, match.score,
                         match.reason or "no majority")
        return st

    def _decide(self, st, status, name, score, reason):
        previous = (st.status, st.name)
        st.status, st.name, st.score, st.reason = status, name, score, reason
        st.decided_at = self.clock()
        st.votes = []
        if previous != (status, name):
            if previous[0] != "pending":
                # A changed verdict on an existing track is either a genuine
                # correction or a track swap -- worth a log line either way.
                log.info("track %s identity %s -> %s (%s)",
                         st.track_id, previous[1] or previous[0],
                         name or status, reason or f"score={score:.3f}")
            else:
                log.info("track %s resolved: %s (score=%.3f)",
                         st.track_id, name or status, score)

    # ---------------- lifecycle ----------------

    def state(self, track_id):
        return self.states.get(track_id)

    def payload_for(self, track_id):
        if not self.cfg.recognition_enabled:
            return {"status": "disabled", "name": None, "score": 0.0}
        st = self.states.get(track_id)
        if st is None:
            return {"status": "pending", "name": None, "score": 0.0}
        return st.as_payload()

    def prune(self, live_track_ids):
        """Forget state for tracks the tracker has dropped.

        Also the privacy backstop: when someone walks away, the last thing
        the robot held about them -- a track ID and a name -- is gone. Live
        embeddings are never retained past the frame that produced them.
        """
        live = set(live_track_ids)
        for tid in [t for t in self.states if t not in live]:
            del self.states[tid]
