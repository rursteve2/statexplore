# Benchmark: v1.4.0-alpha.1 vs v1.3.6 (matched)

**Method.** Same machine, same session, one version after the other on an otherwise idle machine; the v1.3.6 run first.

- Tools (unchanged since v1.3.6): `tools/sx_bench134.py` (52A, 53A, 53C, 54B), `tools/sx_bench135.py` (51H3, 60F),
  `tools/sx_bench136.py` (FP identity fingerprints, VAL 55L validation + export). 3 repeats; medians shown.
- v1.3.6 = clean worktree of tag `v1.3.6` (`9dc11b3`, `PYTHONPATH` = its `src`); v1.4.0-alpha.1 = build commit `0eafea7`.
- Fixtures: the acceptance kit's ten pinned files. 4 R workers for searches, 1 for validation.
- Each JSON records the version it ran (`evidence/bench/bench_<version>_<tool>.json`): 1.3.6 and 1.4.0-alpha.1
  respectively. A first attempt was discarded because a helper script leaked the baseline `PYTHONPATH` into the second
  run (it benchmarked v1.3.6 twice; caught by that version field).
- Peak memory is the working set of Python plus every Rscript.exe, sampled with `tasklist` (approximate).

| Workload | v1.3.6 median s | v1.4.0-alpha.1 | Δ | Peak MB 1.3.6 / alpha.1 |
|---|---:|---:|---:|---|
| 52A: 15 pairwise, fresh | 3.191 | 3.052 | −4.4 % | — |
| 52A: same 15, reused | 0.842 | 0.801 | −4.9 % | — |
| 53A: 435 candidates | 12.577 | 12.311 | −2.1 % | 1121 / 1120 |
| 53C: budget 100 | 5.548 | 5.535 | −0.2 % | — |
| 53C: cancel latency | 1.618 | 1.591 | −1.7 % | — |
| 54B: 100k rows, 15 candidates | 45.144 | 44.964 | −0.4 % | 955 / 953 |
| 51H3: bootstrap B = 20, pipeline | 63.310 | 62.120 | −1.9 % | — |
| 60F: fixed-candidate setup on 147,713,444 | 0.710 | 0.715 | +0.8 % | — |
| FP: cold first signature (100k rows) | 0.011 | 0.013 | +18 % (+2 ms) | — |
| FP: 1,000 signature + fit-identity calls | 1.356 | 1.506 | +11 % | — |
| FP: save + reopen + signature | 0.181 | 0.175 | −3.3 % | — |
| FP: whole workload | 1.561 | 1.710 | +9.5 % | 175 / 174 |
| VAL: 55L validation (holdout + CV2 + B3) | 2.229 | 2.219 | −0.4 % | 288 / 294 |
| VAL: export | 0.507 | 0.492 | −3.0 % | — |

**No workload regressed by more than 20 %.** The only measurable increase is the identity fingerprint: the realized
view (masks, derived values, levels) is now computed from the dataset's own objects at every call instead of being
taken from a memo keyed by the nominal specification (AUD136-01). That costs about 0.15 ms per signature + fit-identity
pair and 2 ms on the first signature of a 100k-row file, against 45 s for the 54B search. The value digest itself is
still computed once per frozen revision (no blanket cache disable). Results (attempted, reused, BH-significant counts,
51H3 selections #17 in 20 / 20) are identical between the versions.

Acceptance-kit measurements on the final portable build (single run, `evidence/acceptance/`): cancel latency 0.57 s,
54B import 1.43 s, 54B value digest cold 0.006 s, content + view identity warm 0.82 ms, 54B search 45.6 s, peak working
set of the application process 268.5 MB (R workers excluded).
