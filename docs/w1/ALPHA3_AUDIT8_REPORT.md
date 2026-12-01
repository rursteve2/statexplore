# ALPHA3-AUD8: independent corrective re-audit of 7b28de4

Target: `dev/alpha3` @ `7b28de4` (pinned read-only at `E:\sx_a3_aud8`). Scope: the corrections for AUD7-01..04 and the
AUD6-08 / AUD5-08 partials (ledger section 4p). Comparison pin: `767b77e` (`E:\sx_a3_aud7`). Auditor: independent; no code under
review was written or changed by the auditor. Probes, outputs and the mutant runner are in `E:\sx_a3_work\audit8\`. Scratch files are in
`E:\sx_tmp\aud8\`. Python: the project venv, run via `py.bat` / `pt.bat` / `e2e.bat` (PYTHONPATH = the pin's `src` + `tests`,
`TEMP` on E:, `QT_QPA_PLATFORM=offscreen`, `PYTHONIOENCODING=utf-8`). R: the installed R 4.6.2 used by the earlier audits.

The diff 767b77e..7b28de4 touches `analysis/glm.py` (−18 lines: the cache), `core/persistence.py` (+10),
`gui/main_window.py` (+6), `gui/pages/analysis_builder.py` (+3), `tests/conftest.py` (new `close_main_window`), the AUD7 tests, and docs.

## 1. Closure table

| Item | Verdict | Evidence |
|---|---|---|
| AUD7-01 (P1) stale `_cached_infinite` verdict | **CLOSED** | `_INF_CACHE` / `_cached_infinite` are gone. `_preflight` calls `infinite_estimates` directly (`glm.py:348-357`). No other memo or cache exists on the count-model path: a grep of `src/` for cache / memo / lru finds only `core.identity`, the discovery engine's `cache_from` and the R session's CSV cache, none of which is used by `_preflight`. `run_analysis` still calls `spec.preflight` on the treated view after `validate` (`framework.py:285-286`), and no count-model path bypasses `run_analysis`. **Real-R end to end** (`test_aud8_e2e.py`): Poisson, quasi-Poisson and NB2 × 5 edit sequences (the AUD7 measure swap in both directions, a filter swap at equal `len(filters)` / `len(changes)` in both directions, and four-fold measure alternation on one object). Every run's outcome was compared with two oracles: a direct count of all-zero levels and a fresh LP on the final state. **7b28de4: 15/15 pass, 0 mismatches** (`e2e_7b28de4.out`). **767b77e: 15/15 fail, 21 mismatches** (`e2e_767b77e.out`). The mismatches include the filter-swap path that AUD7 had shown only without R: Poisson / quasi-Poisson run with Status OK on an infinite-MLE model, and a finite model is refused. Mutants M01 (the old cache) and M02 (an id-only key) are killed by `test_aud7_01`. A cache keyed on metadata but not on filter content (M03) is **not** killed, see AUD8-04. |
| AUD7-02 (P3) pid reuse hides a copy; malformed pid raises | **CLOSED (the correction introduced AUD8-01)** | `p3_pid.out` re-runs the AUD7 oracle on the pin. Every case is now offered: missing, str, float, True, 0, −1, 4, exited, own pid, 2**31, **2**32+8 and 2**40 (previously `ArgumentError`), and the **unrelated live process** (previously hidden). The unrelated live process alone has `possibly_live = True`. In the dialog, "No" no longer deletes a possibly-live copy (`main_window.py:385-388`; M08 killed). Residual (not a finding): `_pid_alive` treats access denied as "not alive" (pid 4 System → `possibly_live = False`). That only makes a copy deletable, the pre-AUD7 behaviour. A copy whose pid has been reused by a long-lived process can now be removed only by opening it and then saving or autosaving. |
| AUD7-03 (P3) η queries return 0 | **CLOSED for the stated case; residuals in AUD8-03** | `search_7b28de4.out` vs `search_767b77e.out`: "η² anova" goes from 0 to 6, and "η²", "η", "eta", "ω²" and "ω² anova" each give the 6 ANOVA-family analyses. The fix uses synonyms (`analysis_builder.py:177`) and does not unify the tokenizers as AUD7 suggested: the query alphabet has ω (`:185`), the haystack's does not (`:193`). No spec text contains η or ω, so this has no effect today. |
| AUD7-04 / AUD6-08 (P3) test strength | **PARTIAL** | The three AUD7 tests are red on 767b77e source, each failing for its own reason (`red_767b77e.out`: "DID NOT RAISE AnalysisInputError"; `ctypes.ArgumentError`; `assert 0 > 0`), and green on the pin. Mutants (section 3): 7 of 21 non-equivalent killed. The new cache, live and dialog mutants are mostly killed. **All 9 AUD7 carry-over survivors still survive** (N05–N08, N11, N12, N14, N18, N19). The "R-level message test for the theta limit at small θ" that AUD7-04 asked for was not added (N12). |
| AUD5-08 remainder (P3) live windows' copies | **PARTIAL** | "No" on another live window's copy no longer deletes it (`live_7b28de4.out`, test `test_no_keeps_live_copy…`: copy present). **But opening it ("Yes") and then autosaving or saving deletes the live window's only recovery copy** (AUD8-01). The start-up notice still calls a running window's copy "unsaved work from an earlier session" (AUD8-02). |

**Counts (5 items):** CLOSED 3 (AUD7-01, AUD7-02, AUD7-03); PARTIAL 2 (AUD7-04 / AUD6-08, AUD5-08 remainder); NOT CLOSED 0.

**Regression check (infinite-MLE accepted / finite refused):** none found. The only change on the count-model path is the removal of
the cache. `infinite_estimates` is byte-identical to 767b77e, which AUD7 validated as 400 / 400 against the full-row LP. The 15 real-R sequences agree
with both oracles on the pin, and `test_w1_05_glm` and `test_alpha3_audit2_3` pass (section 4).

## 2. New findings

### AUD8-01 (P3): opening a "possibly live" copy and then saving or autosaving deletes the other window's recovery copy
`src/statexplore/gui/main_window.py:406` sets `self._recovered_entry = e` for every opened entry, including `possibly_live` ones.
`_drop_recovered_entry` (`:339-348`), called from `_autosave` (`:336`) and `_save_to` (`:422`), then runs `persistence.discard(e)`.
The dialog text added by this correction (`:378`) says the copy "can be opened but not deleted here", and the ledger (4p) says it
"can be opened or kept but never deleted from the dialog".

Reproduction (`test_aud8_live.py`, output `live_7b28de4.out`). A **real second Python process** autosaves a copy with its own pid
and stays alive. In this window, Recover → Yes. Then:
- `w._autosave()` → "other live window's copy present = False; other process alive = True";
- `w._save_to(mine.sxp)` → the same.

Impact: until the other window's next timed autosave (and only if that window is still dirty), it has no recovery copy. A crash in that
interval loses its unsaved work, which is the harm AUD5-08 described, now reached through "Yes" instead of "No". P3: a narrow sequence with a
bounded window, and the user was warned that the copy may be in use. **Fix:** do not adopt a `possibly_live` entry (leave
`_recovered_entry` unset), or re-check `_pid_alive` in `_drop_recovered_entry` before discarding. Add a test with a live child process.

### AUD8-02 (P3, cosmetic): the start-up notice reports another running window's copy as work "from an earlier session"
`main_window.py:361-363` checks `persistence.recoverable(exclude_session=…)`, which now includes `possibly_live` copies. Every newly opened
window shows "Unsaved work from an earlier session can be recovered" for as long as any other window has unsaved, autosaved work
(`live_7b28de4.out`: notice shown with only a live window's copy present). **Fix:** show the notice only for copies that are not `possibly_live`, or
change its wording.

### AUD8-03 (P3, cosmetic): search residuals after the η synonyms
`analysis_builder.py:177, 185, 193`; `search_7b28de4.out`. "ω" alone gives **0** (it gave all 49 at 767b77e because the query was then empty), as do "omega",
"omega squared", "eta squared", "eta²", "partial η²", "η2", "χ²" and "effect size". The query and haystack tokenizers still differ (ω).
"χ²" (also 0 at 767b77e) was named in AUD7-03 and is not addressed. **Fix:** one tokenizer for both, synonyms for "ω", "omega", "χ²" → "chi", "effect size"
→ the ANOVA family, and a test that loops over these queries.

### AUD8-04 (P3): test strength: 14 of 21 non-equivalent mutants survive, including a P1-class cache regression
`tests/test_alpha3_audit2_3.py:675-737`; `mutants8.out`, `mutants8_m03.out`, `e2e_m03.out`.
- **M03** brings back a cache keyed on `(id, len(filters), measures of the used variables, vars, interactions)`, which is the "obvious" safer key. It
  passes all the shipped GLM tests. With real R (`e2e_m03.out`), Poisson and quasi-Poisson then run an **infinite-MLE model with Status OK** after
  filter undo → a different filter, and refuse a finite one in the reverse order (6 of 15 sequences fail). `test_aud7_01` covers only the
  measure path. Add the filter-swap sequence, or a test that `_preflight` evaluates on every call (e.g. by counting `infinite_estimates` calls).
- **M13 / M14**: `test_aud7_03` queries "η² anova", which passes on "anova" alone. Without η in the query alphabet (M13), or without the "η" / "eta"
  synonyms (M14), the test stays green although "η²" alone and "eta" then give 0. Add "η²", "η" and "eta" as single queries.
- **N18** (autosave stops writing `pid`) survives because `test_aud7_02` overwrites the pid itself. Add an assertion that a fresh sidecar has
  `pid == os.getpid()`.
- M09 (the live label removed from the dialog text) survives. M07 (no `pid > 0` check) is equivalent on Windows (`OpenProcess(0 / -1)` fails).
- AUD7 carry-overs, still surviving: N05 exposure guard, N06 non-integer guard, N07 no time limit, N08 time-limited LP refuses, N11 count in
  the message, N12 "Poisson limit" always, N14 no `.partial` unlink, N19 one-letter words dropped.

## 3. Mutants (`mutants8.py`; the AUD5–AUD7 tests plus a filtered module suite, as in AUD7)

KILLED (7): M01 old cache reinstated, M02 cache keyed on id only, M04 `possibly_live` always False, M05 always True, M06 no exception guard
in `_pid_alive`, M08 "No" deletes live copies, M10 η synonyms removed.
SURVIVED (16): M03 cache keyed on measures but not filters (**P1-class with real R**, `e2e_m03.out`), M07 no `pid > 0` check
(equivalent on Windows), M09 live label removed, M11 haystack without η (equivalent today: no spec text contains η), M12 query without ω,
M13 query without η, M14 only the "η²" synonym, N05, N06, N07, N08, N11, N12, N14, N18, N19.

23 mutants in total (22 in `mutants8.out` plus M03 in `mutants8_m03.out`). Without the 2 equivalent ones: **7 of 21 killed, 14 survive.**
The 7 kills are all from the new AUD7 tests; 0 of the 9 AUD7 carry-overs are killed.

## 4. Tests on the pin (`suites.log`, `suite_*.out`)

| File | Result |
|---|---|
| tests/test_alpha3_audit2_3.py | 52 passed (1 statsmodels FutureWarning) |
| tests/test_w1_05_glm.py | 22 passed |
| tests/test_w1_09_persistence.py | 17 passed |
| tests/test_w1_07_design.py | 38 passed |
| tests/test_w1_08_missing.py | 10 passed |
| tests/test_alpha3_audit1.py | 28 passed |
| tests/test_w1_01_contracts.py | 53 passed, 6 skipped |
| tests/test_v132_gui.py | 6 passed, 1 skipped |
| tests/test_v132.py | 45 passed |
| tests/test_v133.py | 63 passed |
| tests/test_v136.py | 64 passed, 2 warnings (1 230 s) |
| tests/test_console_packages.py | 8 passed |
| tests/test_mixed_families.py | 12 passed |
| tests/test_discovery.py | 27 passed |
| **Total (14 files)** | **445 passed, 7 skipped, 0 failed** |

Red / green: the 3 AUD7 tests fail on 767b77e source (with the pin's tests) and pass on 7b28de4, which confirms the ledger's claim.
Auditor probes: `test_aud8_e2e.py` 15/15 on 7b28de4 and 0/15 on 767b77e; `test_aud8_live.py` 1 passed, 2 failed on 7b28de4 (AUD8-01).
pyflakes on the changed files reports only unused imports on lines outside the diff.
`close_main_window` (`tests/conftest.py:100-106`) waits for the R label to leave "Starting R…". The label also changes when R is missing
("R not available"), so the helper cannot hang on a machine without R.

## 5. Verdict

| Area | Verdict |
|---|---|
| GLM count models (AUD7-01) | **GO.** The P1 is closed and verified with real R across three families and five edit sequences, red on 767b77e. No path that accepts an infinite MLE or refuses a finite one was found. The guarding test is narrower than the bug class (AUD8-04 / M03). |
| Persistence / recovery (AUD7-02, AUD5-08) | **GO-with-fixes.** The listing never fails and pid reuse no longer hides copies. Fix AUD8-01 (P3: adopting a live copy deletes it) and AUD8-02. |
| Search (AUD7-03) | **GO-with-fixes** (AUD8-03, cosmetic). |
| Tests (AUD7-04 / AUD6-08) | **GO-with-fixes** (AUD8-04). Add at least the filter-swap test against M03. |

**Overall: GO-with-fixes.** No P0–P2 is open. AUD7-01 is closed. New findings: AUD8-01 (P3), AUD8-02 (P3 cosmetic),
AUD8-03 (P3 cosmetic) and AUD8-04 (P3, test strength).
