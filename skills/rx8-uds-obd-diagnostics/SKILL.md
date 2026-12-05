---
name: rx8-uds-obd-diagnostics
description: >-
  Work on the RX-8 PCM's diagnostic surface: the virtual OBD-II/UDS port in the
  SH-2E emulator, CAN traffic, UDS (ISO 14229) services, and datalog replay.
  Use when analyzing diagnostic behavior, building or reviewing UDS service
  handling, decoding CAN frames, or validating against real-car logs.
  Adapted from Washabii14/agent-skills automotive-embedded-skills (MIT),
  specialized to this repo.
license: MIT
metadata:
  version: "1.0.0"
  adapted-from: https://github.com/Washabii14/agent-skills
---

# RX-8 UDS / OBD-II / CAN diagnostics

Guidelines for diagnostic and bus work on the Series 1 RX-8 PCM in this repo.

## Where things live

- The emulator exposes a virtual OBD-II/UDS port and a browser UI with datalog
  replay — see
  [`docs/architecture/emulator-re-guide.md`](../../docs/architecture/emulator-re-guide.md)
  for working commands before any simulator-based validation.
- The RX8Club user's-guide extract
  ([`docs/references/rx8club-user-guide-thread.md`](../../docs/references/rx8club-user-guide-thread.md))
  carries the ROM↔cal-ID table, BOOT-mode CN400 pinout, and UDS service notes
  verified by this project.
- Real-car golden logs (CSV/VTLOG) are the replay fixtures.

## Working rules

- **Diagnostics are external input — treat them as untrusted.** Sanitize and
  bounds-check every UDS request length, DID, and payload before acting on
  it; a diagnostic session must never corrupt RAM or flash state outside its
  service's scope.
- **UDS service handling:** implement services per ISO 14229 with correct
  NRC responses (service-not-supported, incorrect-message-length,
  conditions-not-correct, request-out-of-range); keep the boot/flash path
  (BOOT mode, CN400 pinout) strictly separated from the application's
  diagnostic handlers.
- **CAN:** decode frames against documented IDs only; when reverse-engineering
  unknown traffic, label hypotheses as candidates and confirm against
  multiple captures, not one frame.
- **Datalog replay:** validate emulator behavior against the golden logs —
  boot trace must MATCH the recorded trace, and replayed datalogs must
  reproduce the real car's responses; record the comparison artifact.
- **Never flash or mutate a vehicle** from an agent session; all dynamic
  validation happens in the emulator or on a bench with an explicit
  validation note.

## Verification

Run the emulator validation loop from the repo root per
[`docs/architecture/emulator-re-guide.md`](../../docs/architecture/emulator-re-guide.md),
plus `python -m pytest tests/` (includes `test_phase1_dynamic.py`, which
executes ROM functions via the harness).
