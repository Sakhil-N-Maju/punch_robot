# Navigation — beacon localization + go-to-goal driving over the AXON<->ShrikeFi link

Two independently deployable services, plus the pure-logic pieces they're
built from:

- **`beacon_service.py`** — camera -> ArUco marker detection -> beacon map
  lookup -> robot pose in the hall's fixed frame -> published over ZMQ.
- **`navigator_service.py`** — subscribes to that pose, runs a go-to-goal
  controller, and drives ShrikeFi over a serial dead-man's-switch protocol.

Same separation of concerns as the rest of the repo (Emotion/'s
capture+detect+publish vs. its consumers): `beacon_service.py` only ever
*localizes*, `navigator_service.py` only ever *drives toward a goal it's
given* -- neither one decides *why* or *when* the robot should go anywhere.
That decision doesn't exist yet anywhere in the repo; see "Where do goals
come from?" below.

**Hardware status: none of this has run against real hardware.** No
camera dedicated to Navigation/, no printed/surveyed beacon markers, no
camera calibration, no ShrikeFi board, no motor driver, no drivetrain.
Every module here is built the same way `Animation/`'s was: pure logic
kept separate from the one or two files that actually need a camera/serial
port, so the pure logic could be exhaustively tested now and the
hardware-touching seams are each a small, clearly-marked, swappable piece.
See "What could not be verified here" for the full list.

## Quick start

```
pip install -r requirements.txt

# Beacon localization (needs a camera + a real beacon_map.json; --mock
# needs neither):
python3 beacon_service.py --mock

# Go-to-goal driving (needs ShrikeFi on NAV_SERIAL_PORT; --mock uses an
# in-process fake serial port and never touches a real one):
python3 navigator_service.py --mock --goal 1.0 0.5 90

# Print markers for the wall survey:
python3 tools/generate_markers.py --ids 0 1 2 --out-dir markers/
```

## What it publishes (`beacon_service.py`, ZMQ PUB `tcp://0.0.0.0:5557`, topic `position`)

Payload v1, one JSON object per message (multipart `[b"position", json_bytes]`,
same PUB/SUB shape as `Emotion/publisher.py`'s `face` topic):

| field | meaning |
|---|---|
| `v` | schema version, currently `1` |
| `seq` | monotonically increasing per-message counter |
| `ts` | `time.time()` when the estimate was computed |
| `pose_known` | `true` if at least one known beacon was seen this tick |
| `pose` | `{"x", "y", "theta"}` in the hall's fixed frame (meters, radians), or `null` |
| `marker_ids` | which beacon ids contributed to `pose`, `[]` if none |

Consumer rules (mirrors `Emotion/README.md`'s "how to consume this" and
`pose_source.py`'s implementation of them):

1. **Staleness.** No message within `NAV_POSE_STALENESS_S` (default 1.0s)
   -> treat the pose as unknown, not "still there". Same reasoning as
   `Emotion/`'s face staleness rule: a frozen/crashed publisher should
   never look identical to "robot hasn't moved".
2. **`pose_known=false` is not staleness.** It means the publisher is
   alive and looked, but no surveyed beacon was in view this tick --
   different failure mode, same practical response (don't trust the last
   known position for navigation).

## Beacon map survey

`data/beacon_map.example.json` is the format; a real `beacon_map.json`
(path set by `NAV_BEACON_MAP`) has to be produced by a human physically
measuring where each printed marker ends up:

- `id` — the ArUco marker id printed on it (`tools/generate_markers.py`
  generates `DICT_4X4_50` ids 0-49 by default).
- `x`, `y` — the marker's position in whatever fixed 2D frame the hall map
  is authored against (meters). `pose2d.py` has no opinion on where the
  origin is or which way is "positive x" -- pick something and be
  consistent across every beacon.
- `theta_deg` — which way the marker's face points, in that same frame,
  in **degrees** (not radians -- this file is meant to be hand-edited from
  tape-measure-and-protractor numbers; `beacon_map.py` converts to radians
  on load).
- `size_m` — the physical printed side length. Must match the actual
  print, or every distance estimate off that marker is systematically
  wrong by the same ratio (`marker_pose.py`'s solvePnP call has no way to
  detect a mismatched print size).

## What it drives toward (`navigator_service.py`)

`navigator.py`'s `compute_command(current, goal, config)` is a pure
two-phase go-to-goal controller (see its docstring for the full reasoning):
turn in place first if the heading error to the goal exceeds
`NAV_HEADING_LOCK_RAD`, otherwise drive forward proportional to distance
while continuing to correct heading, then optionally rotate in place to
match the goal's final heading once position is within tolerance.

### Where do goals come from?

**This is an open product question, not a code gap.** Nothing in the repo
decides *when* the robot should move itself -- there's no "go greet
whoever Kiosk/greetingd just saw" or "patrol the hall" trigger defined
anywhere; `Kiosk/`, `Speech/`, and `Animation/` all react to a visitor in
place, none of them issue a movement goal. Rather than invent that product
decision, `navigator_service.py` takes a single goal from `--goal X Y
THETA_DEG` or a `NAV_GOAL_FILE` JSON file (`{"x":, "y":, "theta_deg":}`,
which some future piece could rewrite), and otherwise idles: connects to
ShrikeFi, holds a zero-velocity heartbeat forever, and does nothing else.
That's a safe, real, testable default -- not a placeholder pretending the
"what decides to move" decision has been made.

## AXON<->ShrikeFi protocol (`motion_protocol.py`, `motion_link.py`)

Newline-delimited JSON over serial, 115200 baud (`NAV_SERIAL_BAUD`). Full
message shapes are in `motion_protocol.py`'s docstring. The property that
actually matters:

**Dead-man's switch.** `motion_link.py`'s background thread sends the
current commanded velocity as a `cmd_vel` heartbeat continuously, at
`NAV_HEARTBEAT_HZ` (default 10Hz) -- holding a velocity means "keep
sending it", not "send it once". `firmware/shrikefi_firmware.ino` is
expected to independently track the time since the last valid `cmd_vel`
and zero the motors if `COMMAND_TIMEOUT_MS` passes with no new one --
regardless of what the last commanded velocity was, and regardless of
*why* AXON stopped sending (crashed, froze, USB cable fell out, someone
`kill -9`'d the process). ShrikeFi enforcing this itself, without trusting
AXON to send an explicit stop, is what makes "AXON died" fail safe instead
of fail dangerous. `estop`/`clear_estop` are sent immediately, out of band
from the heartbeat tick, and latch on ShrikeFi's side until explicitly
cleared.

`firmware/shrikefi_firmware.ino` is a **structured starting point, not
working firmware** -- see its own header comment and "What could not be
verified here" below.

## Configuration reference (`config.py`, all `NAV_*` env vars)

| var | default | meaning |
|---|---|---|
| `NAV_CAMERA_DEVICE` | `0` | `cv2.VideoCapture` device index |
| `NAV_CAMERA_WIDTH` / `HEIGHT` | `640` / `480` | requested capture resolution |
| `NAV_ARUCO_DICT` | `DICT_4X4_50` | `cv2.aruco` predefined dictionary name |
| `NAV_BEACON_MAP` | `data/beacon_map.json` | path to the surveyed map (see above) |
| `NAV_CAMERA_FX/FY/CX/CY` | `600/600/320/240` | **placeholder** pinhole intrinsics, see below |
| `NAV_DETECT_HZ` | `10.0` | beacon detection loop rate |
| `NAV_POSE_ZMQ_BIND` | `tcp://0.0.0.0:5557` | `beacon_service.py`'s PUB bind address |
| `NAV_POSE_ZMQ_TOPIC` | `position` | ZMQ topic string |
| `NAV_POSE_ZMQ_ENDPOINT` | `tcp://127.0.0.1:5557` | `navigator_service.py`'s SUB connect address |
| `NAV_POSE_STALENESS_S` | `1.0` | see "Consumer rules" above |
| `NAV_SERIAL_PORT` | `/dev/ttyUSB0` | ShrikeFi's serial device |
| `NAV_SERIAL_BAUD` | `115200` | must match the firmware |
| `NAV_HEARTBEAT_HZ` | `10.0` | `cmd_vel` heartbeat rate |
| `NAV_COMMAND_TIMEOUT_S` | `0.5` | informational on the AXON side; the real enforcement is in firmware |
| `NAV_MAX_LINEAR_MPS` / `NAV_MAX_ANGULAR_RPS` | `0.3` / `1.0` | controller output clamp, **untuned guesses** |
| `NAV_GOAL_TOLERANCE_M` / `NAV_GOAL_TOLERANCE_RAD` | `0.15` / `0.2` | "reached" thresholds |
| `NAV_HEADING_LOCK_RAD` | `0.6` | turn-in-place-first threshold |
| `NAV_KP_LINEAR` / `NAV_KP_ANGULAR` | `0.6` / `1.5` | controller gains, **untuned** |
| `NAV_WATCHDOG_INTERVAL_S` | `5.0` | systemd `WatchdogSec` petting interval |

## Testing

57 automated tests across `pose2d.py`, `marker_pose.py`, `beacon_map.py`,
`beacon_detector.py`, `publisher.py`, `pose_source.py`, `motion_protocol.py`,
`motion_link.py`, and `navigator.py`:

```
python3 tests/run_all.py
```

None of it needs a camera, a printed marker, a ShrikeFi board, or a real
serial port:

- `marker_pose.py` is checked against **hand-derived** synthetic
  `rvec`/`tvec` cases (see `tests/test_marker_pose.py`'s docstring) --
  worked out by hand from the module's own documented axis convention, the
  same way `Animation/layout.py`'s mouth-curve sign bug was ultimately
  caught by looking at actual rendered output rather than trusting the
  math alone. This is the closest equivalent available without a camera:
  there's no "render it and look" step for a coordinate transform, so the
  substitute is "work out the expected answer independently, then check".
- `beacon_detector.py` is exercised two ways: `combine_pose_estimates`
  (pure) directly, and `estimate_pose` end-to-end through a real
  `cv2.solvePnP` call using corners produced by `cv2.projectPoints` from a
  known synthetic camera pose (not hand-picked pixel coordinates) --
  `tests/test_beacon_detector.py::test_estimate_pose_with_synthetic_projected_corners`.
  `detect_markers_in_frame` is checked against a real
  `cv2.aruco.generateImageMarker` image, so the ArUco detection call
  itself (not just the pose math downstream of it) has at least one
  genuine, non-mocked exercise.
- `motion_link.py` is checked against `FakeSerial`, including that an
  `estop()` latches through subsequent heartbeat ticks even after
  `set_velocity()` was called with a nonzero command (the case that
  actually matters for safety) -- see
  `tests/test_motion_link.py::test_estop_zeroes_velocity_immediately_and_latches`.
- `beacon_service.py --mock` and `navigator_service.py --mock` were each
  run for a few seconds by hand and confirmed not to crash or spin a CPU
  core -- not part of the automated suite (they're long-running loops by
  design), see "What could not be verified here".

## What could not be verified here

No camera, printed markers, ShrikeFi board, motor driver, or drivetrain
was available while writing this. Specifically unconfirmed:

1. **Camera intrinsics.** `NAV_CAMERA_FX/FY/CX/CY` and the zero
   distortion coefficients in `beacon_service.py`/`estimate_pose` are
   placeholders, not a real calibration. A real `cv2.calibrateCamera`
   checkerboard pass against whatever camera actually ships is required
   before any distance/pose estimate from `beacon_detector.py` can be
   trusted -- right now it will run and produce numbers, but those numbers
   are only as good as a guessed pinhole model with zero lens distortion,
   which no real webcam actually has.
2. **The level/upright assumption.** `marker_pose.py`'s docstring flags
   this directly: the flattening from 3D to `Pose2D` assumes both the
   camera and every marker are level and upright (wall-mounted marker,
   forward-facing robot camera). A meaningfully tilted camera or marker
   would need real 3D pose fusion instead of this shortcut.
3. **Whether Navigation/ gets its own camera, or shares one with
   `Emotion/`.** `capture.py`'s docstring flags this: only one process can
   hold a `cv2.VideoCapture` device at a time, so as written this assumes
   a dedicated camera. If it turns out to share Emotion/'s, `capture.py`
   needs to become a consumer of Emotion/'s frames (or detections) instead
   of opening its own device.
4. **ShrikeFi's actual serial behavior.** `firmware/shrikefi_firmware.ino`
   is untested against real hardware -- no board, no compiler target
   available. Its JSON parsing is a minimal hand-rolled reader for exactly
   this protocol's three shapes (see the file's header comment for why),
   its motor interface (`applyMotorCommand`) is an empty stub pending a
   chosen drivetrain/motor driver, and it says nothing about what the FPGA
   half of ShrikeFi (per `Architecture/ARCHITECTURE.md`) is actually for.
5. **Real link timing.** `motion_link.py` is tested only against
   `FakeSerial`, which has none of a real UART link's latency or jitter.
   Whether `NAV_HEARTBEAT_HZ`/`NAV_COMMAND_TIMEOUT_S` on the AXON side and
   `COMMAND_TIMEOUT_MS` in the firmware leave enough margin under real
   scheduling jitter (both a Python thread's and an Arduino loop's) is
   unconfirmed.
6. **Controller gains and limits.** `NAV_KP_LINEAR`/`NAV_KP_ANGULAR`/
   `NAV_MAX_LINEAR_MPS`/`NAV_MAX_ANGULAR_RPS` are round-number guesses --
   there's no drivetrain to tune them against yet.
7. **Where goals come from.** See "Where do goals come from?" above --
   this is a product decision, not something left broken in the code.

## Design decisions and why

**Two services, not one.** `beacon_service.py` (camera-bound) and
`navigator_service.py` (serial-bound) fail independently and for
different reasons (a camera dropping out vs. a USB-serial disconnect
shouldn't take the other down), and `navigator_service.py`'s own pose
staleness handling already treats "no fresh pose from beacon_service" as
"hold still" rather than assuming it's always up -- same
`Wants=`/graceful-degradation pattern `Kiosk/greetingd` uses toward
`Emotion/`.

**Pure math kept separate from every hardware-touching call.**
`pose2d.py` (SE(2) composition), `marker_pose.py` (post-solvePnP math),
`combine_pose_estimates` (weighted pose averaging), and `navigator.py`
(the whole controller) never import cv2, zmq, or pyserial, and take
plain data in and out. This is the same shape as `Animation/`'s
`state.py`/`layout.py` split, for the same reason: it's what made 61
tests possible without a shred of hardware, and it's what will make the
day real hardware shows up mean "point the same functions at real inputs
and see what comes back", not "start testing from zero".

**JSON-over-serial for the AXON<->ShrikeFi protocol, not a binary
format.** Debuggability (a human can `cat` the port and read what's being
sent) mattered more than the small bandwidth/parsing cost at 115200 baud
and a 10Hz heartbeat -- there's plenty of headroom. Revisit if profiling
on real hardware says otherwise.

## Files

| file | what it is |
|---|---|
| `pose2d.py` | pure SE(2) pose math -- the foundation everything else is built on |
| `marker_pose.py` | ArUco solvePnP output -> `Pose2D` (camera pose relative to one marker) |
| `beacon_map.py` | loads/represents the surveyed marker map |
| `capture.py` | `USBCamera`/`MockCamera`, same split as `Emotion/capture.py` |
| `beacon_detector.py` | frame -> detected markers -> combined robot pose estimate |
| `publisher.py` | ZMQ PUB of the robot's pose |
| `pose_source.py` | ZMQ SUB + staleness handling, consumer side |
| `beacon_service.py` | entrypoint tying capture+detect+publish together, `--mock` |
| `motion_protocol.py` | AXON<->ShrikeFi JSON message shapes + the dead-man's-switch contract |
| `motion_link.py` | serial link implementing the AXON side of that contract, `FakeSerial` |
| `navigator.py` | pure go-to-goal controller |
| `navigator_service.py` | entrypoint tying pose-subscribe+controller+serial-link together, `--mock` |
| `firmware/shrikefi_firmware.ino` | ShrikeFi-side stub, **unverified**, see above |
| `data/beacon_map.example.json` | beacon map format + example |
| `tools/generate_markers.py` | prints ArUco marker PNGs for the wall survey |
| `sdnotify.py` | systemd notify client, byte-identical duplicate (5th) across the repo |
| `punch-beacond.service`, `punch-navigatord.service` | systemd units |
| `tests/` | 57 tests, `python3 tests/run_all.py` |
