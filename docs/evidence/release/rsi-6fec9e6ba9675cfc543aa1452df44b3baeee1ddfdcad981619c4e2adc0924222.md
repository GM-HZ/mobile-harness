# Gate scoreboard

Generated 2026-12-12 16:16 from 200 ledger runs (of 226 recorded).

| Tier | Registry entries | Runs | First-pass | Flake-pass | Fail | Last run |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| G0 | 3 | 64 | 57 | 0 | 7 | bef853f8ae16 PASS 2026-12-12T16:15:58+0800 |
| G1 | 14 | 78 | 71 | 0 | 7 | bef853f8ae16 PASS 2026-12-12T16:16:02+0800 |
| G2 | 73 | 33 | 28 | 1 | 4 | d263bb05aac9 PASS 2026-12-12T15:46:51+0800 |
| G3 | 6 | 49 | 39 | 1 | 9 | d263bb05aac9 PASS 2026-12-12T15:47:47+0800 |
| G4 | 8 | 25 | 25 | 0 | 0 | d263bb05aac9 PASS 2026-12-12T15:44:17+0800 |

## Recent failures

- `542c510bb452` G3 2026-11-25T22:06:44+0800 — Exact signed build on Mate 60. Both starts plus actual Workflow passed. Copied Node and installed jq outputs were absent in the strict exec and overlay probes.
- `58b9751cba1a` G3 2026-11-25T22:38:51+0800 — Mate 60: verify and overlay pass on the signed candidate. Copied Node exec remains unresolved.
- `3737f3af3746` G3 2026-11-25T23:10:45+0800 — Mate 60 verify, signed overlay, inert jq upgrade and controlled exit-status tests pass. Original copied Node exec requirement remains unresolved.
- `33574c7b00fd` G2 2026-11-27T09:00:57+0800 — First exact revision parity run failed the ArkWeb native-microphone UI step; nine other cases passed
- `66863ce32ad8` G2 2026-11-27T21:39:34+0800 — Nightly recovery waiting for normal Host readiness timed out
- `42fa1471ba90` G3 2026-12-12T10:21:38+0800 — failures=1
- `40ae16d628f7` G3 2026-12-12T10:45:51+0800 — Mate 60 self 80: verify passed before fix. Model selection isolated and corrected. Screen locked before full rerun, exec and overlay pending.
- `7f7dd5ebddd9` G3 2026-12-12T11:04:12+0800 — Mate 60 self 80, DeepSeek Flash: verify and native overlay passed. Exec failed on both copied commands with exit 126, including after a cold restart.
- `f547b6381015` G2 2026-12-12T11:48:43+0800 — failures=1
- `66304d029eed` G0,G1 2026-12-12T15:43:37+0800 — failures=1

## Gate registry snapshot

- G0 (static/consistency): 3 entries
- G1 (host contracts): 14 entries
- G2 (emulator capability): 73 entries
- G3 (real-device lab): 6 entries
- G4 (build/release): 8 entries
