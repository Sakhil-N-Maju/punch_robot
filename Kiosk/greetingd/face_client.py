"""Pure decision logic for the Emotion/ face-signal -> kiosk greeting bridge.

Implements Emotion/README.md's four consumer rules, and does it *here*
(server-side, one GreetingDecider instance for the whole bridge) rather than
in each kiosk browser tab -- so a kiosk page reload, a second dev tab, or a
WebSocket reconnect can never re-fire a greeting for a visitor already
greeted. Where each rule lives:

  1. Staleness (~2s, Config.staleness_s): NOT this class's job to time --
     see server.py's zmq_message_source(), which yields None on a timeout.
     This class just needs to be told "no message arrived" via stale().
  2. identity.status: _greet_for_identity() below. Only "known" carries a
     name; unknown/disabled/unavailable all greet the same way, anonymously;
     "pending" produces no greet at all (yet -- see decide()'s docstring for
     what happens when a pending track later resolves).
  3. gaze: not read here, at all. gaze is Animation/'s concern (the face
     LCD's eye-tracking target), not Kiosk/'s -- see Architecture/
     ARCHITECTURE.md's data-flow diagram.
  4. Debounce on rising edge: a new track_id, or a face_detected
     False->True transition -- see decide()/stale().

No transport code here -- no zmq, no websockets, no json.dumps. Deliberately
importable and testable without either dependency installed; see
tests/test_face_client.py.
"""

_KNOWN = "known"
_PENDING = "pending"


class GreetingDecider:
    def __init__(self):
        self._last_presence = None   # (analyzing, face_detected, position) tuple, for change-only presence events
        self._greeted_track_id = None  # track_id we've already fired a greet for, or None

    def decide(self, payload):
        """One v3 payload dict from Emotion/ -> a list of 0-2 event dicts,
        in the order they should be sent:
            {"kind": "presence", "analyzing": ..., "face_detected": ..., "position": ...}
            {"kind": "greet", "status": "known"|"anonymous", "name": ...}

        Never raises on a malformed payload -- a bad frame from upstream
        should degrade to "no event this frame", not take the bridge down;
        Emotion/publisher.py's own default=float backstop means this
        should never actually see unserialisable values, but .get() with
        defaults costs nothing and keeps this side independently robust.

        A track stuck at identity.status == "pending" is retried every
        frame (track_id != self._greeted_track_id stays true until a greet
        actually fires) rather than being given up on after one look --
        that's what "still deciding, say nothing *yet*" in Emotion/
        README.md's rule 2 means: eventually decides, not never decides.
        """
        face_detected = bool(payload.get("face_detected"))
        position = payload.get("position")
        analyzing = bool(payload.get("analyzing"))
        track_id = payload.get("track_id")
        identity = payload.get("identity") or {}

        events = []
        presence = (analyzing, face_detected, position)
        if presence != self._last_presence:
            self._last_presence = presence
            events.append({"kind": "presence", "analyzing": analyzing,
                            "face_detected": face_detected, "position": position})

        if face_detected:
            # track_id is None guard mirrors Emotion/examples/consumer_example.py's
            # own "track is not None" check -- don't greet an untracked detection.
            if track_id is not None and track_id != self._greeted_track_id:
                greet = self._greet_for_identity(identity)
                if greet is not None:
                    events.append(greet)
                    self._greeted_track_id = track_id
                # else: status == "pending" (or unrecognised) -- leave
                # _greeted_track_id alone so the next frame tries again.
        else:
            # face_detected: false gap -- re-arms rule 4 for this (or any)
            # track_id if/when a face reappears.
            self._greeted_track_id = None

        return events

    def stale(self):
        """Call when Config.staleness_s has elapsed with no message from
        Emotion/ (rule 1). Returns a presence event if this is a change,
        else None. Also re-arms the greet debounce (rule 4's "or a
        face_detected: false gap" -- an upstream outage counts as a gap,
        the same way a visitor briefly turning away does).
        """
        self._greeted_track_id = None
        presence = (False, False, None)
        if presence == self._last_presence:
            return None
        self._last_presence = presence
        return {"kind": "presence", "analyzing": False, "face_detected": False, "position": None}

    @staticmethod
    def _greet_for_identity(identity):
        status = identity.get("status")
        if status == _KNOWN:
            name = identity.get("name")
            if not name:
                # Malformed upstream frame (known but no name) -- fail open
                # to an anonymous greeting rather than crash or greet "None".
                return {"kind": "greet", "status": "anonymous", "name": None}
            return {"kind": "greet", "status": "known", "name": name}
        if status == _PENDING:
            return None  # still deciding -- decide() retries next frame
        # unknown / disabled / unavailable, or anything missing/unrecognised
        # (a malformed or future-schema frame) -- fail open to a warm
        # anonymous greeting rather than silently never greeting this
        # visitor. Only an explicit "pending" means "wait".
        return {"kind": "greet", "status": "anonymous", "name": None}
