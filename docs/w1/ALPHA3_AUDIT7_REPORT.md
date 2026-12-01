# ALPHA3-AUD7: independent corrective re-audit of 767b77e

Target: `dev/alpha3` @ `767b77e` (pinned read-only at `E:\sx_a3_aud7`). Scope: the corrections for AUD6-01..08 and the
AUD5-08 remainder (ledger section 4o). Auditor: independent; no code under review was written or changed by the auditor.
Probes, outputs and the mutant runner are in `E:\sx_a3_work\audit7\`. Scratch files are in `E:\sx_tmp\aud7\`.

## 1. Closure table

| Item | Verdict | Evidence |
|---|---|---|
| AUD6-01 (P2) non-atomic migration backup | **CLOSED** | `p4_backup.out`. In each case the original's sha256 was unchanged and no `old.v1-backup.sxp` was left half-written: (1) copy2 writes 10 bytes and then raises; (2) `os.replace` of the `.partial` raises; (3) a stale `.partial` from an earlier crash is present. Saving again after (2) produced a backup byte-identical to the original, together with the AUD5-04 rolling copy in `old.backups`. Mutant N13 (direct copy) is killed. Residuals: the backup is not fsynced before the original is replaced (the same as `copy_backup`), and a leading dot does not hide a file on Windows. A `.partial` left by a hard crash is visible next to the user's file until the next migration-save overwrites it. Neither residual is a finding. |
| AUD6-02 (P3) LP on the GUI thread | **CLOSED for threading; the correction introduced AUD7-01 (P1)** | `infinite_estimates` is now reached only from `run_analysis` → `spec.preflight` (`framework.py:285`). The GUI paths only call `validate`: Analysis Builder `analysis_builder.py:406` and EDA `eda.py:561`. The run itself always goes through `state.run_r`, which uses a one-thread R pool: Builder `:411`, EDA `:566` and AMD transfer / detail `discovery.py:1982` → `detail.full_analysis`. The acceptance cases and the ATA pilot call `run_analysis` off the GUI. Round(12) plus `np.unique` matched the pre-change full-row LP on **400 of 400** random designs (169 infinite, 0 disagreements), including near-duplicate (±1e-13) and 1e9-offset covariates (`p2_lp.out`). The HiGHS `time_limit` option is accepted without warnings. A limited LP returns status 1, which leads to `return 0`, so R's fit decides (verified with `time_limit=0.01`). **However, the cache added with this correction gives stale verdicts (AUD7-01).** The 20 s limit bounds only the LP. Building the design for 100k rows × A*B*C took 6 s at a peak of about 1 GB, and 200k rows took 11.5 s (`p2_lp.out`, `p6_mem.out`). The worker cannot be cancelled during that time. The step is mostly pre-existing, but round + unique add copies; noted under AUD7-04. |
| AUD6-03 (P3) theta-limit message | **CLOSED** | Evaluated in R 4.6.2 (`m3.R`): one check element. θ = 5 gives no "Poisson limit" phrase and θ = 500 gives it. Residual: the companion `sx_weak_theta` message (SE > θ) still says "close to the Poisson limit" for any θ. |
| AUD6-04 (P3) count in the refusal | **CLOSED** | The message has no number, and the function returns 1 (`glm.py:342`). There is no test for it (mutant N11 survives). |
| AUD6-05 (P3) refusal precedence for invalid input | **CLOSED** | The guard is at `glm.py:305-309`. A negative count reaches R's "Invalid outcome" (covered by the test). The non-integer and exposure branches are correct by reading the code but are untested (N05 and N06 survive). |
| AUD6-06 (P3) version for old sidecars | **CLOSED** | `persistence.file_version` plus the `main_window.py:396` fallback. N15 and N16 are killed by `test_aud6_06`. |
| AUD6-07 (P3) one-letter search | **CLOSED for the stated case; new cosmetic AUD7-03** | "F" gives 24 of 49 and "t" gives 33 of 49 (prefix match on the letter), "F test" gives 22 and "η²" gives 0 (`search.out`). |
| AUD6-08 (P3) test strength | **PARTIAL** | 7 of 20 new mutants killed (section 3). |
| AUD5-08 remainder (P3) live windows' copies | **PARTIAL** | A live StatExplore window's copy is now hidden. But any live process that reuses the pid also hides it, and a malformed pid raises (AUD7-02). There is no test (N17 and N18 survive). |

**Counts (9 items):** CLOSED 6 (AUD6-01, -03, -04, -05, -06, -07); CLOSED-with-regression 1 (AUD6-02, which caused AUD7-01);
PARTIAL 2 (AUD6-08, AUD5-08 remainder); NOT CLOSED 0.

## 2. New findings

### AUD7-01 (P1): the stale `_cached_infinite` verdict silently accepts an infinite-MLE count model (Status OK), or refuses a finite one
`src/statexplore/analysis/glm.py:348-360`. The key is
`(id(ds), len(ds.changes), len(ds.filters), vars, interactions)`. A length is not a content version:
`Dataset.undo()` pops `changes` (`dataset.py:374-392`), so *edit → run → undo → a different edit* gives the same key.
Changing a measurement level changes the design (categorical dummies vs one numeric column).

Reproduction (`test_aud7_e2e.py` with real R; output in `e2e.out`). x ∈ {1..4} is ordinal, every row with x = 1 has y = 0, and some zeros fall elsewhere.
1. Set x to continuous and run Poisson: OK (correct; finite).
2. Undo, set x to nominal and run Poisson. **Status.OK, no check message.** Intercept −25.3 (SE 59 874), with count ratios of
   3.9e11, 4.0e11 and 2.6e11 for x = 2..4. This is exactly the result AUD5-01 was meant to refuse. Two oracles agree that the result is wrong: the uncached
   `infinite_estimates` says "infinite", and the level x = 1 has only zeros under dummy coding.
3. Reverse order: nominal is refused (correct). Undo, set continuous: **refused** ("Not estimable…") although the model is finite.
   With the cache cleared, the same model runs OK.

`p1_cache.out` reproduces both directions without R. The same key collision follows from:
- undo of a filter followed by a different filter (`len(filters)` and `len(changes)` are unchanged);
- set / undo of a holdout;
- replacing a derived variable via undo;
- replacing `raw` (acceptance `cases.py:696`).

The key also ignores analysis-specific **treatments**. Every treated view has `changes = []` and shares `filters`, so two views differ only by `id()`. CPython reuses the id of a freed object, so the collision is latent (not observed in 6 alternations, `p1_cache.out` B). The same holds across a closed and reopened project.

With the LP gone from the GUI, the docstring's rationale ("the GUI validates … the worker validates again") no longer applies. The cache saves nothing in normal use and only creates this risk.
**Fix:** remove the cache. If one is kept, key it on a true content identity (`core.identity`, metadata, filters, holdout, treatments) and not on `id()` or lengths.
No test touches the cache (mutants N09 and N10 survive).

### AUD7-02 (P3): pid liveness check: pid reuse hides a crashed session's copy; a malformed pid crashes recovery
`src/statexplore/core/persistence.py:214-236`. Oracle: `p3_pid.py` / `p3_pid.out`, with the sidecar as the only input varied.
- The pid of an **unrelated** live process (`ping.exe`) → the copy is **not offered**. Windows reuses pids freely, for example after the reboot
  that follows a crash or power loss, which is the main case for autosave. A genuinely crashed session's work is then hidden
  without notice for as long as that process lives. Fix: store the process creation time (or the image name) as well and
  compare them (`GetProcessTimes`), or use a per-session lock file held while the process lives.
- `pid` = 2**32+8 or 2**40 → **`ctypes.ArgumentError` escapes `recoverable()`**. This breaks the AUD4B-11 contract ("a damaged
  sidecar is skipped, never fatal"): the startup notice slot and the Recover dialog raise, and every other copy becomes unreachable.
  Fix: range-check (0 < pid < 2**32) and catch the exception. A missing pid, a string, a float, True, 0, −1, 4 (System), an exited pid
  and the app's own pid are all offered (correct).
- (Not Windows) `os.kill(0 | -1, 0)` reports "alive", which hides the copy. This path is not used by the Windows build.

### AUD7-03 (P3, cosmetic): η is in the query alphabet but not in the haystack's, so any query containing "η…" returns 0
`gui/pages/analysis_builder.py:184` vs `:192`. "η² anova" gave 6 results before 767b77e and gives **0** now.
"η²" and "χ²" give 0. `test_aud6_07` asserts only `shown < total`, which 0 satisfies. Fix: use one tokenizer for both, and map
"η²" / "eta" to the effect-size analyses if that is intended.

### AUD7-04 (P3): AUD6 test strength: 13 of 20 mutants survive
See section 3. The cache (N09 / N10), the pid filter (N17 / N18), the time-limit fallback (N07 / N08), the message
contents (N11 / N12), the non-integer / exposure guards (N05 / N06), the `.partial` cleanup (N14) and the one-letter branch (N19 /
N20) have no killing test. Add at least:
- an undo-then-different-measure test for AUD7-01;
- a recoverable() test with a live foreign pid and with an out-of-range pid;
- an R-level message test for the theta limit at small θ.

## 3. Mutants (`mutants7.py`, `mutants7.out`; the AUD6 / AUD5 tests plus a filtered module suite)

KILLED (7): N01 preflight never set, N02 quasi-Poisson skipped, N03 LP back in `validate`, N04 invalid guard removed,
N13 direct backup copy, N15 no `file_version` fallback, N16 `file_version` → None.
SURVIVED (13): N05 exposure guard, N06 non-integer guard, N07 no time limit, N08 time-limited LP refuses, N09 key without
`changes`, N10 key without interactions, N11 count back in the message, N12 "Poisson limit" always, N14 no `.partial` unlink,
N17 pid filter removed, N18 pid not written, N19 one-letter words dropped, N20 η removed from the query tokenizer.

## 4. Verdict

**GO-with-fixes** for persistence, messages and search, but **NO-GO for the GLM count models until AUD7-01 is fixed.**
AUD7-01 is a P1 regression introduced by this correction: an edit → undo → edit sequence in the GUI yields a silently wrong
Poisson / quasi-Poisson / NB2 result with Status OK, or a false refusal. The fix is small (delete the cache).
**Overall: NO-GO** until AUD7-01 is corrected; GO-with-fixes after that, with AUD7-02..04 as P3s.
