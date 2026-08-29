"""Tests for face_client.GreetingDecider -- the four consumer rules from
Emotion/README.md, exercised as pure payload-in/events-out logic. No zmq,
no websockets, no asyncio: decide()/stale() are plain method calls."""

from face_client import GreetingDecider


def _payload(face_detected, position=None, analyzing=True, track_id=None,
             identity_status="disabled", name=None, score=0.0):
    return {
        "face_detected": face_detected,
        "position": position,
        "analyzing": analyzing,
        "track_id": track_id,
        "identity": {"status": identity_status, "name": name, "score": score},
    }


# ---- presence events (change-only) ----------------------------------

def test_first_payload_always_emits_presence():
    d = GreetingDecider()
    events = d.decide(_payload(False))
    assert events == [{"kind": "presence", "analyzing": True, "face_detected": False, "position": None}]


def test_repeated_identical_payload_emits_no_presence():
    d = GreetingDecider()
    d.decide(_payload(True, "center", track_id=1, identity_status="known", name="Dr. Sarika S"))
    events = d.decide(_payload(True, "center", track_id=1, identity_status="known", name="Dr. Sarika S"))
    assert events == []


def test_position_change_emits_new_presence():
    d = GreetingDecider()
    d.decide(_payload(True, "left", track_id=1))
    events = d.decide(_payload(True, "center", track_id=1))
    assert events == [{"kind": "presence", "analyzing": True, "face_detected": True, "position": "center"}]


# ---- rule 2: identity.status -----------------------------------------

def test_known_identity_greets_with_name():
    d = GreetingDecider()
    events = d.decide(_payload(True, "center", track_id=1, identity_status="known", name="Dr. Sarika S"))
    greets = [e for e in events if e["kind"] == "greet"]
    assert greets == [{"kind": "greet", "status": "known", "name": "Dr. Sarika S"}]


def test_known_without_name_fails_open_to_anonymous():
    d = GreetingDecider()
    events = d.decide(_payload(True, "center", track_id=1, identity_status="known", name=None))
    greets = [e for e in events if e["kind"] == "greet"]
    assert greets == [{"kind": "greet", "status": "anonymous", "name": None}]


def test_unknown_disabled_unavailable_all_greet_anonymously():
    for status in ("unknown", "disabled", "unavailable"):
        d = GreetingDecider()
        events = d.decide(_payload(True, "center", track_id=1, identity_status=status))
        greets = [e for e in events if e["kind"] == "greet"]
        assert greets == [{"kind": "greet", "status": "anonymous", "name": None}], status


def test_pending_produces_no_greet_yet():
    d = GreetingDecider()
    events = d.decide(_payload(True, "center", track_id=1, identity_status="pending"))
    greets = [e for e in events if e["kind"] == "greet"]
    assert greets == []


def test_pending_then_resolves_to_known_still_greets_same_track():
    d = GreetingDecider()
    d.decide(_payload(True, "center", track_id=1, identity_status="pending"))
    events = d.decide(_payload(True, "center", track_id=1, identity_status="known", name="Dr. Sarika S"))
    greets = [e for e in events if e["kind"] == "greet"]
    assert greets == [{"kind": "greet", "status": "known", "name": "Dr. Sarika S"}]


# ---- rule 4: debounce on rising edge -----------------------------------

def test_same_track_id_greeted_once():
    d = GreetingDecider()
    d.decide(_payload(True, "center", track_id=1, identity_status="unknown"))
    events = d.decide(_payload(True, "center", track_id=1, identity_status="unknown"))
    greets = [e for e in events if e["kind"] == "greet"]
    assert greets == []


def test_new_track_id_greets_again():
    d = GreetingDecider()
    d.decide(_payload(True, "center", track_id=1, identity_status="unknown"))
    events = d.decide(_payload(True, "center", track_id=2, identity_status="unknown"))
    greets = [e for e in events if e["kind"] == "greet"]
    assert greets == [{"kind": "greet", "status": "anonymous", "name": None}]


def test_face_detected_false_gap_rearms_same_track_id():
    # Same visitor's track_id somehow reused after a gap (or a mock test
    # sequence) -- rule 4 says a face_detected:false gap re-arms the
    # debounce regardless of track_id.
    d = GreetingDecider()
    d.decide(_payload(True, "center", track_id=1, identity_status="unknown"))
    d.decide(_payload(False))
    events = d.decide(_payload(True, "center", track_id=1, identity_status="unknown"))
    greets = [e for e in events if e["kind"] == "greet"]
    assert greets == [{"kind": "greet", "status": "anonymous", "name": None}]


def test_track_id_none_never_greets():
    d = GreetingDecider()
    events = d.decide(_payload(True, "center", track_id=None, identity_status="unknown"))
    greets = [e for e in events if e["kind"] == "greet"]
    assert greets == []


# ---- rule 1: staleness --------------------------------------------------

def test_stale_after_face_present_emits_no_face_presence():
    d = GreetingDecider()
    d.decide(_payload(True, "center", track_id=1, identity_status="unknown"))
    event = d.stale()
    assert event == {"kind": "presence", "analyzing": False, "face_detected": False, "position": None}


def test_stale_when_already_no_face_emits_nothing():
    d = GreetingDecider()
    d.decide(_payload(False, analyzing=False))  # matches stale()'s own (False, False, None)
    assert d.stale() is None


def test_stale_rearms_debounce_for_same_track_id():
    d = GreetingDecider()
    d.decide(_payload(True, "center", track_id=1, identity_status="unknown"))
    d.stale()
    events = d.decide(_payload(True, "center", track_id=1, identity_status="unknown"))
    greets = [e for e in events if e["kind"] == "greet"]
    assert greets == [{"kind": "greet", "status": "anonymous", "name": None}]


# ---- robustness -----------------------------------------------------------

def test_missing_identity_key_treated_as_disabled_shape():
    d = GreetingDecider()
    payload = {"face_detected": True, "position": "center", "analyzing": True, "track_id": 1}
    events = d.decide(payload)  # no "identity" key at all
    greets = [e for e in events if e["kind"] == "greet"]
    assert greets == [{"kind": "greet", "status": "anonymous", "name": None}]
