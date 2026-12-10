# StatExplore 1.4.0 acceptance run 20261209_213351_915

FULL release acceptance run. Contract SX-ACC-1.4.0b3-1.

Build: 1.4.0 (commit 0eaad5b1750a) - frozen: True - executable SHA-256: 12fee3f9be443d9626aeb60e3f579a37302408ce3b9ec1a565f6d67de8929953 - R: R version 4.6.2 (2026-10-29 ucrt)

**Overall: PASS** - 330 PASS, 0 FAIL, 0 BLOCKED of 330 declared mandatory checks; cases requested ['D', 'I', '55', '56', '57', '58', '59', '60', '61', 'A3', 'A5', 'A6', 'A7', 'B1', 'B2', 'B3'], completed ['D', 'I', '55', '56', '57', '58', '59', '60', '61', 'A3', 'A5', 'A6', 'A7', 'B1', 'B2', 'B3']

| Case | declared | PASS | FAIL | BLOCKED | seconds |
|---|---:|---:|---:|---:|---:|
| D | 39 | 39 | 0 | 0 | 3.7 |
| I | 23 | 23 | 0 | 0 | 0.9 |
| 55 | 33 | 33 | 0 | 0 | 318.4 |
| 56 | 31 | 31 | 0 | 0 | 3.7 |
| 57 | 10 | 10 | 0 | 0 | 5.3 |
| 58 | 8 | 8 | 0 | 0 | 10.3 |
| 59 | 13 | 13 | 0 | 0 | 1.3 |
| 60 | 9 | 9 | 0 | 0 | 16.3 |
| 61 | 7 | 7 | 0 | 0 | 46.9 |
| A3 | 12 | 12 | 0 | 0 | 11.5 |
| A5 | 24 | 24 | 0 | 0 | 5.2 |
| A6 | 23 | 23 | 0 | 0 | 5.2 |
| A7 | 23 | 23 | 0 | 0 | 12.4 |
| B1 | 21 | 21 | 0 | 0 | 33.4 |
| B2 | 31 | 31 | 0 | 0 | 46.6 |
| B3 | 23 | 23 | 0 | 0 | 25.0 |

## Measurements (evidence, not PASS / FAIL)

- [60.cancel_latency_s] cancel acknowledgement latency: 1.29 s
- [61.load_s] 54B import: 1.62 s
- [61.identity_cold_s] 54B value digest (cold): 0.006 s
- [61.identity_warm_ms] 54B content + view identity (warm): 1.02 ms
- [61.search_wall_s] 54B search wall time (15 lmer fits on 100k rows, 4 workers): 43.5 s
- [61.peak_memory_mb] peak working set of the application process (R workers not included): 283.9 MB
- [A3.reopen_cycle_s] mean open + save cycle (2 results): 0.05 s
- [A3.large_save_s] 54B 100k-row project save (validated): 0.15 s
- [A3.large_open_s] 54B 100k-row project open: 0.02 s
- [A3.cancel_latency_s] R analysis cancellation latency: 0.42 s
- [B1.replay_direct_s] A7-P01: direct Rscript run of the 16,000-row validation bundle (wall): 2.59 s
- [B1.replay_source_s] A7-P01: the same bundle through source() (wall): 2.682 s

Kinds: app+R = application with real R; oracle-R = independent R calculation; app = application logic without R; script-R = exported script in a fresh Rscript.

Remaining manual checks: see manual_acceptance_v1.4.0.md (GUI display, responsiveness).
