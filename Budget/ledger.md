# Budget ledger — real spend against the sanctioned outlay

**Reconciled 2026-09-17 against the official accounts statement (`ACCOUNTS.pdf`,
Phase 1).** The statement is the authoritative record; where this file
previously disagreed with it, the statement won. Three entries were missing
here entirely (the 21.5" body display, the first Claude subscription payment,
and the chassis base fabrication), and the AXON board was logged at its
pre-GST/discount figure. All corrected below.

## Funds position

| | Amount (₹) |
|---|---|
| Total sanctioned outlay | 1,30,000 |
| Released in Phase 1 | 75,000 |
| Utilised in Phase 1 | 75,000 |
| **Balance in hand** | **nil** |
| Balance of sanction not yet released | 55,000 |

Phase 1 is fully utilised. Phase 2 requirement is costed in
`Budget/Phase2_Funding_Proposal.docx` (₹93,100 as proposed, ₹64,600 if the two
contingency lines resolve favourably) — either figure exceeds the ₹55,000 still
unreleased; the shortfall is stated openly in that document.

## Phase 1 — itemised spend

| # | Date | Item | Subsystem | Amount (₹, incl. GST) | Running total |
|---|------|------|-----------|----------------------|---------------|
| 1 | 2026-06-11 | Claude Pro subscription | Software/Tools | 1,999.00 | 1,999.00 |
| 2 | 2026-07-31 | AXON AI-Edge Computer (Vicharak) | Compute | 20,060.00 | 22,059.00 |
| 3 | 2026-08-16 | Pro-Range Planetary Gear DC Motor 12V 262RPM w/ encoder (×2) | Mobility & Drive | 4,000.01 | 26,059.01 |
| 4 | 2026-08-16 | BTS7960 43A H-bridge Motor Driver (×2) | Mobility & Drive | 820.01 | 26,879.02 |
| 5 | 2026-08-16 | 1.0mm² Flexible Copper Wire, Red, 4m | Mobility & Drive | 100.02 | 26,979.04 |
| 6 | 2026-08-16 | 1.0mm² Flexible Copper Wire, Black, 4m | Mobility & Drive | 100.02 | 27,079.06 |
| 7 | 2026-08-16 | ShrikeFi (ESP32S3 + 1KLUT FPGA) | Navigation | 1,000.00 | 28,079.06 |
| 8 | 2026-08-17 | Claude Pro subscription | Software/Tools | 1,999.00 | 30,078.06 |
| 9 | 2026-09-05 | SLAMTEC RPLiDAR C1M1-R2 ToF Laser Scanner Kit | Navigation | 9,200.00 | 39,278.06 |
| 10 | 2026-09-05 | Heavy Duty Caster Wheels, set of 4 | Mobility & Drive | 649.00 | 39,927.06 |
| 11 | 2026-09-13 | Waveshare 21.5" Capacitive Touch Display, 1920×1080 | Kiosk | 26,780.10 | 66,707.16 |
| 12 | — | Chassis base fabrication — CNC cutting, welding, painting | Hardware | 8,292.85 | 75,000.00 |

**Phase 1 total utilised: ₹75,000.00** (invoiced items 1–11: ₹66,707.15;
fabrication item 12: ₹8,292.85).

Rows 3–7 and 9–10 are logged at their GST-inclusive per-line amounts from the
invoices and sum to the invoice grand totals (₹6,020.06 and ₹9,848.99
respectively). The running total in row 11 is one paisa higher than the
statement's ₹66,707.15 for the same reason as before — per-line GST rounding on
the invoices. The statement figure is the one to quote.

Sources: Humynex Robotics invoice HNX26-TAX-0007 (16/08/2026, ₹6,020.06 grand
total); invoice HNX26-TAX-0008 (05/09/2026, ₹9,848.99 grand total); AXON and
Waveshare display invoices; Phase 1 accounts statement (`ACCOUNTS.pdf`).

## Not purchased

- Raspberry Pi AI HAT+ — dropped; AXON's NPU covers the job (see
  `Architecture/ARCHITECTURE.md` §3). Never bought, no spend against it.
- Raspberry Pi 5 (8GB) ×2 — approved in the original Phase 1 hardware list but
  never purchased. One unit is carried as a contingency line in the Phase 2
  proposal (Part E), at a currently elevated market price of ~₹20,000 per board
  following the 2026 memory-price rise. Run `Kiosk/ragd/tools/benchmark.py` on
  AXON before committing to it.
