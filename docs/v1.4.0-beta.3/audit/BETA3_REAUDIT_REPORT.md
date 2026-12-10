# StatExplore v1.4.0 candidate beta.3 — independent re-audit of the audit corrections

- Tree: `E:\sx_b3_aud2`, commit f5d1337 (read-only; `git status` shows only the untracked `r/library` junction).
- Change: `ad0010f..f5d1337` (34 files). First audit: `E:\sx_b3_work\aud\BETA3_INTERNAL_AUDIT_REPORT.md`.
- Binding request: `E:\sx_b3_work\in\Developer_Correction_Request.md`. Developer claims: `WS_FXA_NOTES.md`, `WS_FXB_NOTES.md`.
- All scripts and raw outputs: `E:\sx_b3_work\aud2\` (`d03\`, `sep\`, `val\`, `iso\`, `kit\`, `runs\`, `evid\`, `docs\`).
- The EVID/tools slice (`aud2\evid\`) and the registers/docs slice (`aud2\docs\`) were audited by two delegated
  auditors. I did not re-run their reproductions; I read the generator lines behind RA-03 to RA-06 and ran the
  pytest files of both slices.

## Verdict: GO-with-fixes

No P0, P1 or P2. Every original reproduction that exists was re-run; 8 findings are closed and 5 are partially
closed. The corrections introduced five new P3 findings. One is product behaviour (RA-01: a false "no finite MLE
exists" statement). Four are in the register generator and only take effect when the integrator imports the final
evidence (RA-03 to RA-06), so they must be fixed before that import. The request allows "no unapproved P3", so each
needs a fix or an owner disposition before freeze.

## Closure of BETA3-AUD-01 to -13

| Id | Sev | Result | Evidence |
|---|---|---|---|
| AUD-01 | P3 | CLOSED | `d03\t1.out` row `K=2`: `conv=0 it=2`, 2.3e-15 SE from the first auditor's reference (was `conv=1`, 3.05e-4). `d03\app1.out`: comparison `ok`, both models converged, no check message. `sep\mk_e080.out`: logLik equals my `glm(binomial)` to 13 digits (-154.0923155725331, -153.4545084761997). |
| AUD-02 | P3 | CLOSED for the original repro; see RA-01, RA-02 | `d03\t2.out`: all 8 separated sets `conv=1`, identifier `multinom.fit.separation` (were `conv=0`). `d03\t1.out` row `separation`: flagged. |
| AUD-03 | P3 | CLOSED on the runner path | `evid\a1_adv_reconcile_runner.out` cases 02, 03, 05, 09, 30 REJECTED; `evid\a2_real_b2.out`: true split rc 0, both forged records rc 1. Declaration nc18 = 11, x14 = 4 matches the adapter source. Without the two options the forged records still pass (only the runner calls the tool). |
| AUD-04 | P3 | PARTIALLY CLOSED | 0 rows COVERED, 0 "executed and passed at PENDING"; 213 / 3 / 2 of 218 as claimed (`docs\orig_rows_out.txt`). The new import logic is wrong: RA-03, RA-04, RA-05. |
| AUD-05 | P3 | PARTIALLY CLOSED | README, E2, E5 rows and the scan commit are corrected. The gate row B3-REQ-G1 exists and reads OPEN, but ignores G25 / G27 (RA-06). |
| AUD-06 | P3 | CLOSED | `kit\run_mut_p.out`: the original mutation now gives `B3.d03.ill_scaled_mle` FAIL and `B3.d03.type2_k4` FAIL (were PASS). `tests\test_b3_d03.py` 22 passed. |
| AUD-07 | P3 | CLOSED | `iso\mut_m1.out`, `mut_m2.out`: removing the guard at `eda.py:266` or `:343` fails exactly the new route (1 failed, 12 passed). Residual: RA-15. |
| AUD-08 | P3 | CLOSED | The guard scans all 8 CSVs (1,867 nodes, 469 kit ids, 275 paths) and catches the tampered citations in `docs\probes_out.txt`. Holes: RA-13. |
| AUD-09 | P4 | CLOSED | `iso\mut_m3.out`: removing the `is_current(ctx)` half fails the new test only. |
| AUD-10 | P4 | CLOSED | `val\v1.out`: cap raised, `fit_budget` removed, `denied` NaN / -1 now give findings. The fully consistent forgery still verifies (disclosed; the replay's job). |
| AUD-11 | P4 | PARTIALLY CLOSED | 8 of 10 bullets closed. Same basename in two folders fails when a folder starts with `test_` (RA-09). The sanitizer still leaks silently in some forms (RA-10). |
| AUD-12 | P4 | CLOSED (bullets 1–3) | `kit\fam_mut.out`: gamma / quasipoisson / nb2 added to rules 5 → fact False. Forged-claim fact needs the exact error; replay facts need PASS counts (by reading). Bullet 4 is the disclosed coverage gap, unchanged. |
| AUD-13 | P4 | PARTIALLY CLOSED | Four listed statements fixed. Declared unchanged: `WS_KIT_NOTES.md`, `tasks/todo.md`, `defect_register:281`, `registry.py:688` (`car`). 32 `{{PENDING…}}` placeholders remain for the integrator. |

## New findings

| Id | Sev | Status | Area | Finding |
|---|---|---|---|---|
| BETA3-RA-01 | P3 | CONFIRMED | D03 | The separation check flags a legitimate fit "no finite MLE exists (exact check)" on LP solver noise |
| BETA3-RA-02 | P4 | CONFIRMED | D03 | lpSolve returns "infeasible" on legitimate near-separated data; the fit is shown as not converged |
| BETA3-RA-03 | P3 | CONFIRMED | Registers | After import, skipped or xfailed evidence reads "executed and passed", row COVERED |
| BETA3-RA-04 | P3 | CONFIRMED | Registers | Carried kit checks are never re-checked against the beta.3 kit run |
| BETA3-RA-05 | P3 | CONFIRMED | Registers | A fully passing import leaves the 21 ATA-only rows PARTIAL |
| BETA3-RA-06 | P3 | CONFIRMED | Registers | The gate row ignores G25 and G27 |
| BETA3-RA-07 | P4 | CONFIRMED | D03 | `lpSolveAPI` is not declared for any multinomial path; its version is not recorded |
| BETA3-RA-08 | P4 | CONFIRMED | EVID | The declaration deriver guesses instead of refusing |
| BETA3-RA-09 | P4 | CONFIRMED | EVID | `node_id()` takes the first `test_` path part as the module |
| BETA3-RA-10 | P4 | CONFIRMED | EVID | Sanitizer: silent leaks and over-replacement |
| BETA3-RA-11 | P4 | CONFIRMED | EVID | A stale `nodes.csv` survives a rejected rerun; a missing declaration file gives a traceback |
| BETA3-RA-12 | P4 | CONFIRMED | EVID | Subtest ids are not verified; some valid outcome shapes are mis-modelled |
| BETA3-RA-13 | P4 | CONFIRMED | Registers | Gate parsing, import identity, `test_b3_docs.py` and `readme_state()` weaknesses |
| BETA3-RA-14 | P4 | CONFIRMED | Docs | Stale or contradicting statements left by the corrections |
| BETA3-RA-15 | P4 | CONFIRMED | ISO | Two further guard parts can be removed without a failing test |

### BETA3-RA-01 — false separation flag on a fit that has a finite MLE (P3, CONFIRMED)
- **Where:** `src/statexplore/analysis/multinom_rule.py:139` (`max(Z %*% lpSolveAPI::get.variables(lp)) > 1e-7`);
  comment `:114-116`; registry text `core/registry.py:694-695`.
- **Repro:** `sep\e080.R` → `sep\e080.out` (R level); `sep\app_paths.py` → `sep\app_paths.out` (app level). Data:
  n = 1000, K = 4, `y ~ x1`, each pair of adjacent categories overlaps by one crossing pair of rows.
  ```
  === E080  n=1000 K=4  model y ~ x1 ===
    L1 max x1 = -0.6505016225 > L2 min x1 = -0.6526850379 : overlap 0.00218 (in SD units 0.00227)
    app: convergence=1 id=multinom.fit.separation separation=TRUE decrement=4.98e-11 flatness=1.86e-09 newton_iter=5
    own Newton (standardized x1): 23 steps, decrement 2.70e-13, logLik -6.54989116, max|B| 2282.1,
      information eigenvalues min 3.35e-07 max 2.5 (positive definite: TRUE)
    app LP replayed: lpSolve status 0; returned c = (-3.309e-08, -4.708e-08, ...); max(Zc) = 1.87e-07
  ```
  Second set E148: same, `max(Zc) = 3.25e-07`. App level: ordinary analysis, Model Comparison (`large`) and both
  Discovery rows with `x1` carry `[multinom.fit.separation]: no finite maximum likelihood estimate exists … (exact
  linear-programming check)`; `Model fit` shows `converged: False`.
- **Expected:** converged at the MLE. The app's own Newton stage reached it (decrement 5e-11); my LP
  (`sep\oracle.py`) and my Newton both say the MLE exists.
- **Actual:** the returned point is solver noise (|c| about 5e-8), not a vertex of the box. The test `> 1e-7`
  accepts it. The polished estimate is discarded, nnet's estimate is kept and the result states a fact that is false.
- **Scale:** on truly separated sets the optimum is never near the threshold: 407 sets, min `max(Zc)` 1.11,
  `max|c|` = 1 (`sep\zc_dist.out`). The false flag appeared in 2 of 75 sets of the single-crossing family (2 of the
  8 K = 4 sets whose LP ran) and in 0 of 900 "noisy cut / strong effect" sets (`sep\oracle_near.out`). The direction
  is conservative: no separated set was reported converged.
- **Fix:** accept "separated" only when the returned point is a real direction (`max|c|` ≈ 1 and `max(Zc)` above
  about 1e-3). Treat anything between 0 and that as "check not completed", or re-solve. Add a single-crossing K ≥ 4
  set to `tests/test_b3_fxa.py`. Otherwise drop "exact" from the message, registry and release notes.

### BETA3-RA-02 — LP "infeasible" on legitimate data (P4, CONFIRMED)
- **Where:** `multinom_rule.py:137-138` (`code <- solve(lp); if (code != 0L) stop(...)`).
- **Repro:** `sep\e080.out`, sets E036, E070, E078; `sep\oracle_near.out` N272.
  ```
  app: convergence=1 id=multinom.fit.not_at_mle separation=NA decrement=5.85e-10 flatness=2.82e-10
  reason: a separation check was required (...); the separation check failed: linear program status 2
  ```
- **Expected:** converged; `c = 0` is always feasible, so status 2 is a solver failure.
- **Actual:** a fit at the MLE is shown as not converged. 3 of 75 sets in the single-crossing family, 1 of about 420
  legitimate sets in the realistic family. For one separated set (N508) the same failure gives `not_at_mle` instead
  of `separation`; that is still flagged.
- **Fix:** on a non-zero status, retry with other solver settings (scaling off, presolve) before giving up.

### BETA3-RA-03 — skipped evidence reads "executed and passed" (P3, CONFIRMED by the delegated auditor; code read by me)
- **Where:** `docs/v1.4.0-beta.3/make_registers.py:131-136` (one pooled counter; `skipped` and `xfailed` accepted;
  one pass anywhere suffices) and `:126-127` (ATA `skipped` accepted, no pass required).
- **Repro:** `docs\sim2.py` → `sim2_out.txt`, `docs\sim3.py` → `sim3_out.txt`. With all 16 named C23 tests skipped:
  `C23: b3_disposition=COVERED | verification=executed and passed at aaaaaaa`. With every ATA node skipped:
  `ATA-only: {'COVERED': 21}`.
- **Expected:** PARTIAL, or a named declared-skip exception (release notes `:193-194`).
- **Fix:** require a passed node for each cited pattern; no skip unless declared; check new and carried evidence
  separately.

### BETA3-RA-04 — carried kit checks not re-checked (P3, CONFIRMED by the delegated auditor)
- **Where:** `make_registers.py:713-719`. Only the 20 ids of `B3_COVER` / `B3_EXTRA` are checked.
- **Repro:** `docs\sim2_out.txt` case `g4`: all 307 non-B3 kit checks FAIL → 192 rows COVERED, 100 of them citing
  carried kit checks.
- **Fix:** evaluate the `kit_checks` / `b2_kit_checks` cells against the imported kit results.

### BETA3-RA-05 — honest evidence cannot satisfy 21 rows (P3, CONFIRMED by the delegated auditor; code read by me)
- **Where:** `make_registers.py:130-136`. For a row that cites only `qa/` ids, `tests` is non-empty, the source
  counter is empty and `not c.get("passed")` is true.
- **Repro:** `docs\sim1_out.txt`: `[s1_all] {'PARTIAL': 21, 'COVERED': 192, …}`, `NC01: NOT VERIFIED: tests not passed: `.
- **Effect:** fail-closed, so nothing is overclaimed. The gate cannot be met, and the generator has to change after
  this audit.
- **Fix:** run the source branch only when the row cites `tests/` patterns.

### BETA3-RA-06 — gate row ignores G25 and G27 (P3, CONFIRMED; code read by me)
- **Where:** `make_registers.py:647-648` (`r["rev4_id"] not in PARAM`).
- **Actual at f5d1337:** `requirements_traceability…csv:46` says "crosswalk rows not COVERED: 0 []" while G25 and
  G27 are PENDING. The row is OPEN today for other reasons. `docs\sim4_out.txt`: with G25 at PENDING, PARTIAL, GAP or
  blank, the gate reaches CORRECTED_PENDING_VERIFICATION once the other counts are zero.
- **Expected:** a mandatory coverage gap keeps the gate OPEN, or the cell says the two rows are excluded.
- **Fix:** count the parameter rows unless COVERED or owner-approved.

### BETA3-RA-07 — `lpSolveAPI` undeclared (P4, CONFIRMED)
- **Where:** `analysis/builders.py:1920` (`["nnet", "car"]`), `analysis/comparison.py:275`,
  `discovery/engine.py:394` (`ENGINE_PACKAGES`), `core/registry.py:688`.
- **Repro:** `sep\app_paths.out`: `engine packages recorded: {'jsonlite': '2.0.0', 'nnet': '7.3.21', 'car': '3.1.5'}`
  for a result whose verdict came from the LP. `car` is recorded although the builder no longer calls it.
- **Behaviour when missing** (`sep\nolp.out`): legitimate fits converge; separated fits are flagged `not_at_mle`
  with "the separation check failed: lpSolveAPI is not available". That is safe, but the same stored script gives a
  different identifier on a machine without the package.
- **Fix:** add `lpSolveAPI` to the three package lists; drop `car`.

### BETA3-RA-08 to -12 — EVID tools (P4, CONFIRMED by the delegated auditor)
- **RA-08**, `tools/ata_configured/subtest_declaration.py:28-95`; `evid\d1_decl.out`, `evid\s3.out`. Wrong counts at
  exit 0 for `if` / `continue` / `break` in the loop, `for … else`, set literals, a helper method, inherited tests,
  mixins and `parametrize`; a BOM or syntax error gives a traceback. Every case ends REJECTED; none gives a wrong
  ACCOUNTED. The current adapter has only two literal loops. Fix: refuse those shapes.
- **RA-09**, `tools/ata_junit_reconcile.py:139`; `evid\s3.out` v07. A valid run in `tests/test_grp/test_b.py` is
  refused ("no verbose line for 1 testcase(s)"). The adapter suite is flat today. Fix: resolve the module against
  the collect list.
- **RA-10**, `tools/sanitize_junit.py:58-68, 120, 143-148`; `evid\s5_sanitize.out`. Silent leaks at rc 0: the name
  after a literal `\n` / `\t`, `<name>2`, `x<name>`, a URL-encoded path without `Users`, another 8.3 index, a
  non-ASCII upper-cased name, a name with `&`. A short or common user name rewrites ordinary words or XML attribute
  names (unhandled `ParseError` after the file is written). The published files hold no form of the real names.
  Fix: scan by case-insensitive substring; refuse very short names; parse before writing.
- **RA-11**, `tools/ata_configured/run_configured_suite.bat:78`; `evid\s4_bat_first_attempt_harness_quoting.out`.
  `nodes.csv` is not in the delete list. A missing declaration file crashes the reconciler
  (`ata_junit_reconcile.py:229/377`); the run is still rejected. Fix: add `nodes.csv`; return a reason.
- **RA-12**, `ata_junit_reconcile.py:103, 344, 464, 485`; `evid\s2_forge.out` 06, 07, 16; `evid\s3.out` v06, v11.
  Only counts per parent are compared, so invented or exchanged subtest ids pass. An `expectedFailure` parent with
  subtests and `skipTest` inside a subtest are rejected with contradictory reasons.

### BETA3-RA-13 — register guards (P4, CONFIRMED by the delegated auditor)
- `make_registers.py:634-646`: an OPEN defect with severity "HIGH/MEDIUM/LOW (…)", "p3" or blank is not counted;
  any status other than exactly "OPEN" passes (`docs\sim4_out.txt`, `sim5_out.txt`).
- `:571-574, 624`: a partial import (commit plus suite file only) gives 180 COVERED; `FINAL_COMMIT = 'TBD'` gives
  B3-REQ-E5 PRESERVED; the ATA node list is not bound to a commit.
- `tests/test_b3_docs.py:229, 251`: once `FINAL_COMMIT` is set, 213 rows hand-set to COVERED pass; the RA-03 and
  RA-04 states pass all tests; errata are read from the generator dict, not the CSV (`docs\probes_out.txt`).
- `make_registers.py:327-341`: `readme_state()` is five substrings; markers in an HTML comment read "done".

### BETA3-RA-14 — stale statements (P4, CONFIRMED by the delegated auditor)
- `make_registers.py:255-256, 583-584`: B2-STAT-D03 and B3-REQ-D2 still list "converged under complete separation"
  as open. `:512`: the rule-2 note omits the separation condition.
- `core/registry.py:690` says separation is "refused"; `:694` says "flagged".
- `WS_FXB_NOTES.md` (AUD-05) names four open P3; the register has one.
- Release notes `:193-195` ("COVERED only if its named evidence ran and passed") is false under RA-03 / RA-04.
- `packaging/acceptance_kit/README.md:90` now says `script-R`; the checks that use that oracle record `app+R`
  (`cases_b3.py:304, 323`).

### BETA3-RA-15 — two guard parts still unpinned (P4, CONFIRMED)
- **Where:** `gui/pages/eda.py:313` (bundle save, before the folder dialog); `gui/pages/studio.py:1131`
  (`gen != self.generation` half).
- **Repro:** `iso\mutate.py` m7 and m4 → `iso\mut_m7.out`, `iso\mut_m4.out`: `13 passed` with either part removed.
- **Effect:** without `:313` a folder dialog opens for a withdrawn window; the guard at `:336` still stops the write.
  The generation half may be covered by other test files; I ran only `test_b3_iso.py`.
- **Fix:** optional; assert "no folder dialog" in the bundle route, as the new Save-as-.R route does.

## Verified

### Separation detector (`aud2\sep\`)
Oracle: my own LP (capped-slack form, scipy HiGHS, raw standardized design; pivoted-QR basis as fallback) in
`sep\oracle.py`. It shares no code with the app or with the developers' test oracle.

| Family | Sets | Agree | Notes |
|---|---|---|---|
| A random small, discrete and continuous, K 2–4 | 900 | 900 | 407 separated |
| B one sparse category (1–3 rows) | 200 | 200 | 9 separated |
| C factors, empty cells, interactions | 250 | 250 | 142 separated |
| E strong effects / single crossing | 150 | 145 | RA-01 (2), RA-02 (3) |
| G ill-scaled, offset 1e6 SD, aliased, no intercept | 160 | 160 | 65 separated, incl. dropped-direction sets |
| N, M realistic near-separation, K 3–6 | 900 | 898 | RA-02 (1 legitimate, 1 separated) |
| F large n (5,000–50,000), by construction | 18 | 18 | 12 separated; worst time 37.9 s (n = 50,000, K = 5) |

- **False clears:** none in 2,578 sets. No separated set was reported converged.
- **Determinism:** 5 repeated fits give identical verdict, flatness and decrement (`sep\nolp.out`); the RA-01 sets
  repeat identically.
- **Check cannot run:** with `lpSolveAPI` masked, legitimate fits converge and separated fits are not converged
  (`sep\nolp.out`).
- **Consistency:** ordinary analysis, Model Comparison and Discovery give the same verdict on the same data
  (`sep\app_paths.out`); validation refits call the same `sx_fit_model` (by reading, `rcode.py:166-167`,
  `validate.py:986`).
- **History:** the rule-1 branch (`rcode.py:167`) is unchanged; `tests\test_b3_d03.py` (22 passed) and kit check
  `B3.d03.history_validation_replay` (PASS) cover the replay.
- **`detectseparation`** was not used: a separated pair of categories does not imply multinomial separation, so the
  binary sub-problems are only a necessary condition.

### K = 2
`d03\t1.out`: 2.3e-15 SE, relative SE 4e-16, logLik 3e-14 from the first auditor's QR Newton reference. App-level
comparison equals `glm(binomial)` to 13 digits. All other 29 rows of `t1.out` are unchanged from the first audit.

### Kit, validation, ISO
- Kit case B3 from source: 23 / 23 PASS, `verify: []` (`kit\run_full.out`).
- `partition.py`: all 5 validation records in the six `.sxp` fixtures verify identically on ad0010f and f5d1337
  (`val\diff_hist.out`). None is budget-stopped, so the new rule (`denied > 0` needs `used == cap`) was checked by
  reading: only `sx_budget_take` increments `denied`, and only when the chunk's remaining budget is used up
  (`rcode.py:46-56`, `validate.py:1451`).
- ISO: 3 unmutated runs of `test_b3_iso.py`, 13 passed each (17 s). Mutants m1, m2, m3, m5 fail one test; m6 gives
  one error.

### Pytest files run on f5d1337 (one at a time; `aud2\runs\`)
`test_b3_fxa` 7 passed, `test_b3_d03` 22, `test_b3_fxb` 17, `test_b3_val` 27, `test_b3_docs` 8, `test_b3_evid` 22,
`test_b3_kit` 10.

### Registers at f5d1337
- The generator reproduces all 8 CSVs byte for byte. No row is COVERED. BETA3-AUD-01 to -13 are all
  CORRECTED_PENDING_VERIFICATION; none is CLOSED.
- Integrator constants are all still `"PENDING"`: `FINAL_COMMIT`, `SUITE_COUNTS`, `KIT_RESULT`, `ATA_RESULT`,
  `IDLE_BENCH_OUTCOME`, `AUD23_05_STATUS`, `AUD23_03_RERUN`, `README_STATUS`, `G25_DISPOSITION`, `G27_DISPOSITION`
  (`make_registers.py:45-56`).
- Carried beta.2 fields are byte-identical apart from four intended statuses (`docs\csvdiff_out.txt`).

## Not verified
- The full suite (running elsewhere), the frozen executable and the portable kit.
- The real adapter suite through the new runner; qualification mode.
- A genuine budget-stopped historical record against the tightened `partition.py` (no such fixture exists).
- The separation check inside AMD validation and replay, end to end (by reading only).
- `tests\test_b3_iso.py` on a real display; the generation half of the S-13 guard in other test files.
- The delegated auditors' reproductions (not re-run by me).
- lpSolve behaviour on another BLAS or machine; borderline verdicts could differ there.
- Whether RA-01 occurs with more than one crossing per boundary at larger K; I tested K ≤ 6.
