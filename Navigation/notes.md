# Navigation — beacon-based (AprilTag/ArUco) localization and wheeled-base movement in the fixed hall.

## 2026-08-16 — Movement-control hardware DECIDED: ShrikeFi (ESP32S3 + FPGA); first Mobility & Drive parts purchased

### Decision (was UNDECIDED, now resolved — confirmed by Emo 2026-08-19)

Real-time motor control/safety hardware is **ShrikeFi (ESP32S3 + 1KLUT
FPGA)**, purchased alongside the drive motors and motor drivers (Humynex
Robotics invoice HNX26-TAX-0007, 16/08/2026). This resolves the open
question flagged in `Architecture/ARCHITECTURE.md` §3/§8 — ESP32 was one of
the candidates being weighed after the external expert consult; it's the
one that was bought. See `Budget/ledger.md` for the real spend.

Consequence: AXON (perception/UI) and the ShrikeFi board (movement control)
are now a decided two-board split for compute + control. Whether either
Raspberry Pi 5 (held in reserve) ends up used at all is still open — see
`Architecture/ARCHITECTURE.md` §8 — this decision doesn't force an answer
either way, though it does remove one of the reasons a Pi 5 might have been
needed (real-time motor control), so a Pi 5 role is now less likely if
AXON+ShrikeFi cover everything.

### Hardware purchased (Mobility & Drive)

| Item | Qty | Notes |
|---|---|---|
| Pro-Range Planetary Gear DC Motor 12V 262RPM 45 Ncm PG36M555-19.2K, encoder ME-37 (7 PPR) | 2 | Matches the hardware list's "drive motors with encoder" requirement exactly — encoders needed for wheel odometry between marker sightings. |
| BTS7960 43A H-bridge motor driver | 2 | The hardware list originally called for one dual-channel driver board; what was actually bought is two single-motor BTS7960 modules (one H-bridge each) — functionally equivalent for a 2-motor differential drive, just implemented as two boards instead of one. Not a problem, just a spec note in case anyone goes looking for a single dual-channel board and doesn't find one. |
| 1.0mm² flexible copper wire, red, 4m | 1 (4m) | Motor power wiring. |
| 1.0mm² flexible copper wire, black, 4m | 1 (4m) | Motor power wiring (return/ground). |
| ShrikeFi (ESP32S3 + 1KLUT FPGA) | 1 | Movement-control board — see decision above. |

### Still needed for Mobility & Drive (not in this purchase)

From the original hardware component list, not yet bought:
- Driven wheels (×2, matched to the drive motors)
- Caster wheels, free-swiveling (×2)
- Battery pack (Li-ion/LiPo, sized for ~2–3 hour runtime)
- Battery charging/management module

### Open items this doesn't resolve

- **ShrikeFi ↔ motor driver ↔ AXON interface**: how the ESP32S3 board talks
  to AXON (serial/USB/network) and receives movement commands isn't
  designed yet — `Architecture/ARCHITECTURE.md` §4's data-flow diagram
  still shows this as a TBD path, now with a concrete board name instead of
  a placeholder.
- **AprilTag/ArUco detection compute**: still runs on AXON per the existing
  design (dual MIPI-CSI, shared with face detection) — ShrikeFi is for
  motor control, not vision. Beacon position estimates would need to reach
  ShrikeFi as movement commands; that hand-off isn't designed yet either.
- **FPGA usage**: ShrikeFi's onboard FPGA (1K LUT) isn't accounted for in
  any current design — small enough it's likely just along for the ride on
  this board choice rather than load-bearing, but flagging so it doesn't
  get silently assumed into scope later.

## 2026-09-03 — Design + implementation: ArUco beacon localization, go-to-goal controller, serial dead-man's switch

This entry is the code-side follow-through on the hardware decision and
open items logged above. Full rationale in `README.md`; summary here.

**What it does.** `beacon_service.py` detects ArUco markers with a known
surveyed position (`data/beacon_map.json`) and publishes the robot's pose
in the hall's fixed frame over ZMQ (port 5557, topic `position`), mirroring
`Emotion/publisher.py`'s pattern. `navigator_service.py` subscribes to
that, runs a pure two-phase go-to-goal controller (`navigator.py`), and
drives ShrikeFi over a newline-delimited-JSON serial link
(`motion_protocol.py`, `motion_link.py`) built around a dead-man's-switch
heartbeat: AXON must keep sending `cmd_vel` continuously to keep the robot
moving at all, and ShrikeFi is expected to independently zero the motors
if that heartbeat stops, regardless of the last commanded velocity. This
answers this file's own "ShrikeFi ↔ motor driver ↔ AXON interface" open
item above with a concrete protocol — see `motion_protocol.py`'s
docstring — though `firmware/shrikefi_firmware.ino`'s motor-driver side of
it is still a stub (no board to build it against; see below).

**FPGA usage: still unaccounted for.** This session's build doesn't
resolve the "FPGA usage" open item above either — `firmware/shrikefi_firmware.ino`
says nothing about it, same as before. Flagging again rather than letting
it quietly drop off.

**Biggest open item: nothing decides *when* the robot should move.**
Spelled out at length in `navigator_service.py`'s own docstring and
`README.md`'s "Where do goals come from?" section rather than buried here
— worth a careful read before wiring this into anything, since it's a
product decision this session deliberately did not make on its own.

**Testing approach worth calling out:** `marker_pose.py`'s sign
conventions (which axis is "forward", which is "left", the `theta`
extraction formula) were derived by hand-reasoning about rotation-matrix
columns, not copied from a known-good source — so before trusting or
shipping it, it got the same treatment `Animation/layout.py`'s mouth-curve
bug got: work out the expected answer independently, feed in a case, check
what comes out. Two cases were hand-derived directly from the module's own
documented axis convention (camera head-on; camera 90 degrees to the
marker's side, turned to face it) — see `tests/test_marker_pose.py`'s
docstring — plus a broader round-trip test for coverage. Both hand-derived
cases passed against the first version of the code, no sign flip needed
this time (unlike the mouth-curve bug, which did need a fix once actually
checked) — but the check happened before it went in the README as
trustworthy, not after.

**Hardware status: still none of this has touched real hardware.** No
camera dedicated to this folder, no printed/surveyed markers, no camera
calibration, no ShrikeFi board in hand for firmware testing (purchased per
the entry above, but not yet available to this work), no motor driver
wiring, no drivetrain assembled. See `README.md`'s "What could not be
verified here" for the itemized list — it's longer than any other
module's in this repo, since Navigation/ is further from having hardware
to test code against than Emotion/, Speech/, Kiosk/, or Animation/ were
when their own equivalent sections were written.

Both services (`beacon_service.py --mock`, `navigator_service.py --mock`)
were run by hand for a few seconds and confirmed not to crash or spin a
CPU core; 57 automated tests cover every pure-logic and hand-derivable
piece (`python3 tests/run_all.py`).
