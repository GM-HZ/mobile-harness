# RSI loop

The gate suite exists so the repo can improve itself without a human memory of
"what used to work": record acceptance runs and turn escaped defects into regression cases.

## Signals

- **Gate run** → `docs/evidence/rsi/ledger.jsonl` (one line per run: commit,
  tiers, ok, evidence path, note). `gates/run.py --record` appends it.
- **CI run** → uploaded evidence artifact; CI artifact upload alone does not append to the local ledger.
- **Escape** (bug found after merge, or a nightly/device failure that does not
  reproduce on the same commit) → the run is recorded with `ok=false` and a
  `note`, and a new gate case is added before fixing.

## Rules

1. Every escaped defect adds at least one durable gate case (G2/G3, or a G1
   contract if it is an upstream-anchor issue).
2. Flaky tests are retried at most twice (`gates/run.py --retries`) and quarantined
   after two consecutive non-repro results; quarantined tests must be fixed or
   removed within a week. The ledger separates **first-pass**, **flake-pass** and
   **fail** counts per tier, so a rising flake-pass count is visible in the weekly
   scoreboard.
3. A release is blocked unless G0/G1/G4 pass on the release commit and the last
   G2 run is green; G3 real-device evidence is required for device-facing changes.
4. The scoreboard is reviewed weekly:
   `python3 scripts/adaptation/gate_report.py` writes
   `docs/evidence/rsi/scoreboard.md` (per-tier first/flake/fail + recent failures
   + registry snapshot).

## Current coverage

- G0/G1: automatic on pull requests. Use the [local acceptance command](../../AGENTS.md) for ledger entries.
- G2: `gate-nightly.yml` runs the consolidated capability gate; ad-hoc smoke
  suites are listed in `gates/registry.json` and run by hand until the matrix is
  wired.
- G3: `device_lab.py` protocol + `gate-device.yml` (manual dispatch while the
  device is not always attached).
- G4: [release rehearsal and tag workflow](release-runbook.md) with variant checks.
