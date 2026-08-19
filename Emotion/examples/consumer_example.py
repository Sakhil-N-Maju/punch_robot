#!/usr/bin/env python3
"""Minimal consumer for the Animation/ and Kiosk/ teams (payload v3).

Animation (same board):  connect to tcp://127.0.0.1:5556
Kiosk (other board):     connect to tcp://<axon-hostname>:5556

    python3 examples/consumer_example.py [endpoint]

THE FOUR RULES
--------------
1. **Staleness.** No message for ~2 s => treat the state as
   face_detected=False. Never latch a face, a gaze target, or a name.

2. **Only greet by name when identity.status == "known".** The other
   statuses are NOT "probably someone":
       pending      -- still deciding, say nothing yet
       unknown      -- looked, and it is not anyone we know: greet warmly,
                       anonymously ("Hello! How can I help?")
       disabled     -- recognition is switched off in config
       unavailable  -- the recogniser failed to load; there is no identity
                       information at all this run
   Treating "unknown" as "closest match" is the failure this whole module is
   built to prevent.

3. **Gaze is a raw target, not a position.** `gaze.x/y` is the newest
   measurement in [-1, 1] with (0, 0) at the frame centre. Lerp your eyes
   toward it in your own 60 fps render loop -- do not snap to it, and do not
   smooth it a second time on top of the Lerp.

4. **Debounce your own greeting.** Fire on your own rising edge (a
   face_detected=False gap, or a new track_id), not on every message.
"""

import json
import sys

import zmq

ENDPOINT = sys.argv[1] if len(sys.argv) > 1 else "tcp://127.0.0.1:5556"

ctx = zmq.Context()
sub = ctx.socket(zmq.SUB)
sub.connect(ENDPOINT)
sub.setsockopt_string(zmq.SUBSCRIBE, "face")
sub.setsockopt(zmq.RCVTIMEO, 2000)  # 2 s staleness rule

# Example of rule 4: greet once per track, not once per message.
greeted = set()
eye_x, eye_y = 0.0, 0.0
LERP = 0.25   # stand-in for the animation loop's easing

print(f"listening on {ENDPOINT} ...")
while True:
    try:
        _topic, payload = sub.recv_multipart()
        msg = json.loads(payload)

        ident = msg.get("identity") or {}
        gaze = msg.get("gaze")
        if gaze:
            eye_x += (gaze["x"] - eye_x) * LERP
            eye_y += (gaze["y"] - eye_y) * LERP

        line = (f"face={msg['face_detected']} pos={msg['position']} "
                f"track={msg.get('track_id')} "
                f"id={ident.get('status')}:{ident.get('name')} "
                f"eyes=({eye_x:+.2f},{eye_y:+.2f})")

        track = msg.get("track_id")
        if msg["face_detected"] and track is not None and track not in greeted:
            if ident.get("status") == "known":
                line += f"   >>> GREET: 'Hello, {ident['name']}!'"
                greeted.add(track)
            elif ident.get("status") in ("unknown", "disabled", "unavailable"):
                line += "   >>> GREET: 'Hello! How can I help?'"
                greeted.add(track)
            # status == "pending": say nothing yet, it is still deciding
        print(line)
    except zmq.Again:
        print("stale (>2 s, treat as face_detected=False)")
