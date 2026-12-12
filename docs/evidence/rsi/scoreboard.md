# Gate scoreboard

Generated 2026-12-12 20:20 from 200 ledger runs (of 264 recorded).

| Tier | Registry entries | Runs | First-pass | Flake-pass | Fail | Last run |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| G0 | 3 | 65 | 58 | 0 | 7 | e76662995af8 PASS 2026-12-12T20:20:15+0800 |
| G1 | 14 | 85 | 78 | 0 | 7 | e76662995af8 PASS 2026-12-12T20:20:15+0800 |
| G2 | 79 | 35 | 29 | 1 | 5 | e76662995af8 PASS 2026-12-12T20:18:00+0800 |
| G3 | 7 | 51 | 40 | 2 | 9 | b0bc0f73df11 PASS 2026-12-12T20:09:25+0800 |
| G4 | 8 | 25 | 25 | 0 | 0 | e76662995af8 PASS 2026-12-12T20:10:01+0800 |

## Recent failures

- `3737f3af3746` G3 2026-11-25T23:10:45+0800 — Mate 60 verify, signed overlay, inert jq upgrade and controlled exit-status tests pass. Original copied Node exec requirement remains unresolved.
- `33574c7b00fd` G2 2026-11-27T09:00:57+0800 — First exact revision parity run failed the ArkWeb native-microphone UI step; nine other cases passed
- `66863ce32ad8` G2 2026-11-27T21:39:34+0800 — Nightly recovery waiting for normal Host readiness timed out
- `42fa1471ba90` G3 2026-12-12T10:21:38+0800 — failures=1
- `40ae16d628f7` G3 2026-12-12T10:45:51+0800 — Mate 60 self 80: verify passed before fix. Model selection isolated and corrected. Screen locked before full rerun, exec and overlay pending.
- `7f7dd5ebddd9` G3 2026-12-12T11:04:12+0800 — Mate 60 self 80, DeepSeek Flash: verify and native overlay passed. Exec failed on both copied commands with exit 126, including after a cold restart.
- `f547b6381015` G2 2026-12-12T11:48:43+0800 — failures=1
- `66304d029eed` G0,G1 2026-12-12T15:43:37+0800 — failures=1
- `bef853f8ae16` G3 2026-12-12T16:20:51+0800 — failures=1
- `18e6f9a87d4c` G2 2026-12-12T19:09:35+0800 — failures=1

## Gate registry snapshot

- G0 (static/consistency): 3 entries
- G1 (host contracts): 14 entries
- G2 (emulator capability): 79 entries
- G3 (real-device lab): 7 entries
- G4 (build/release): 8 entries
