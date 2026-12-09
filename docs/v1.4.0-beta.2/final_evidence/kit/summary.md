# StatExplore 1.4.0 acceptance run 20261209_061127_156

FULL release acceptance run. Contract SX-ACC-1.4.0b2-1.

Build: 1.4.0 (commit 8f8621a4db7a) - frozen: True - executable SHA-256: dd8f909eccbc28af4232c6c709604a7ecd15e5d2e7f1881064700512744e52bd - R: R version 4.6.2 (2026-10-29 ucrt)

**Overall: PASS** - 307 PASS, 0 FAIL, 0 BLOCKED of 307 declared mandatory checks; cases requested ['D', 'I', '55', '56', '57', '58', '59', '60', '61', 'A3', 'A5', 'A6', 'A7', 'B1', 'B2'], completed ['D', 'I', '55', '56', '57', '58', '59', '60', '61', 'A3', 'A5', 'A6', 'A7', 'B1', 'B2']

| Case | declared | PASS | FAIL | BLOCKED | seconds |
|---|---:|---:|---:|---:|---:|
| D | 39 | 39 | 0 | 0 | 3.4 |
| I | 23 | 23 | 0 | 0 | 0.8 |
| 55 | 33 | 33 | 0 | 0 | 291.3 |
| 56 | 31 | 31 | 0 | 0 | 3.4 |
| 57 | 10 | 10 | 0 | 0 | 4.9 |
| 58 | 8 | 8 | 0 | 0 | 9.5 |
| 59 | 13 | 13 | 0 | 0 | 1.1 |
| 60 | 9 | 9 | 0 | 0 | 14.8 |
| 61 | 7 | 7 | 0 | 0 | 43.4 |
| A3 | 12 | 12 | 0 | 0 | 11.0 |
| A5 | 24 | 24 | 0 | 0 | 4.9 |
| A6 | 23 | 23 | 0 | 0 | 4.8 |
| A7 | 23 | 23 | 0 | 0 | 11.6 |
| B1 | 21 | 21 | 0 | 0 | 30.8 |
| B2 | 31 | 31 | 0 | 0 | 42.6 |

## Measurements (evidence, not PASS / FAIL)

- [60.cancel_latency_s] cancel acknowledgement latency: 0.75 s
- [61.load_s] 54B import: 1.51 s
- [61.identity_cold_s] 54B value digest (cold): 0.012 s
- [61.identity_warm_ms] 54B content + view identity (warm): 0.81 ms
- [61.search_wall_s] 54B search wall time (15 lmer fits on 100k rows, 4 workers): 40.1 s
- [61.peak_memory_mb] peak working set of the application process (R workers not included): 284.1 MB
- [A3.reopen_cycle_s] mean open + save cycle (2 results): 0.047 s
- [A3.large_save_s] 54B 100k-row project save (validated): 0.15 s
- [A3.large_open_s] 54B 100k-row project open: 0.02 s
- [A3.cancel_latency_s] R analysis cancellation latency: 0.39 s
- [B1.replay_direct_s] A7-P01: direct Rscript run of the 16,000-row validation bundle (wall): 2.495 s
- [B1.replay_source_s] A7-P01: the same bundle through source() (wall): 2.425 s

Kinds: app+R = application with real R; oracle-R = independent R calculation; app = application logic without R; script-R = exported script in a fresh Rscript.

Remaining manual checks: see manual_acceptance_v1.4.0.md (GUI display, responsiveness).
