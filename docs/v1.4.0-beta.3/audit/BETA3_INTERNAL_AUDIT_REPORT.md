# StatExplore v1.4.0 candidate beta.3 — independent internal audit

- Audited tree: `E:\sx_b3_aud`, commit ad0010f (read-only; `git status` shows only the untracked `r/library` junction).
- Change: `eae26db..ad0010f` (105 files). Predecessor: beta.2 8f8621a (`E:\sx_b2_bld`).
- Binding request: `E:\sx_b3_work\in\Developer_Correction_Request.md`.
- All audit scripts and raw outputs: `E:\sx_b3_work\aud\` (`d03\`, `c23\`, `val\`, `iso\`, `evid\`, `kit\`, `runs\`).
- The EVID and kit/docs slices were audited by two delegated auditors working under this audit; their raw evidence is in
  `aud\evid\` and `aud\kit\`. I did not re-run their reproductions; I ran the pytest files they asked for.

## Verdict: GO-with-fixes

No P0, P1 or P2 was found. The three corrections that change numbers (B2-STAT-D03, C23, B2-VAL-O01) are correct against
references I wrote myself. Eight P3 findings remain. The request allows "no unapproved P3", so each needs a fix or an
explicit owner disposition before freeze. Two are product behaviour (AUD-01, AUD-02); six are evidence or register gaps.

## Findings

| Id | Sev | Status | Area | Finding |
|---|---|---|---|---|
| BETA3-AUD-01 | P3 | CONFIRMED | D03 | Model Comparison with two observed outcome categories: every multinomial fit is flagged "not converged" with a misleading reason |
| BETA3-AUD-02 | P3 | CONFIRMED | D03 | Complete / quasi separation is reported `converged = TRUE`; the module docstring says it is flagged |
| BETA3-AUD-03 | P3 | CONFIRMED | EVID | A current run's per-parent subtest split is not verified; a re-attributed record reconciles |
| BETA3-AUD-04 | P3 | CONFIRMED | Docs | 21 crosswalk rows say "executed and passed at PENDING"; all 211 rows are COVERED while verification is pending |
| BETA3-AUD-05 | P3 | CONFIRMED | Docs | Register rows stale or ahead of the evidence; one request item has no row |
| BETA3-AUD-06 | P3 | CONFIRMED | Kit/tests | Wald p, CI and the new Type II p are not checked by the kit; Type II p is not asserted by any source test |
| BETA3-AUD-07 | P3 | CONFIRMED | ISO | Two of the five B3-ISO-01 guards are never the one that fires in any test or kit route |
| BETA3-AUD-08 | P3 | CONFIRMED | Docs | `test_b3_docs.py` enforces "COVERED only with named evidence" for 4 rows only |
| BETA3-AUD-09 | P4 | CONFIRMED | ISO | The S-13 test does not distinguish the two halves of its guard |
| BETA3-AUD-10 | P4 | CONFIRMED | VAL | Record verifier accepts a fully consistent relabelling and `denied > 0` with `used < cap`; roster verifier accepts NaN / negative `denied` |
| BETA3-AUD-11 | P4 | CONFIRMED | EVID | Reconciler / sanitizer / runner gaps (whitelist scope, zero-test evidence, valid runs refused, bare user name) |
| BETA3-AUD-12 | P4 | CONFIRMED | Kit | Minor kit oracle weaknesses |
| BETA3-AUD-13 | P4 | CONFIRMED | Docs | Stale statements and unfilled placeholders |

### BETA3-AUD-01 — two-category Model Comparison is falsely flagged (P3, CONFIRMED)
- **Where:** `src/statexplore/analysis/multinom_rule.py:71-75` (`length(m$wts) != K * (ncol(X) + 1L)`);
  `src/statexplore/analysis/comparison.py:51-54, 65` (no "at least three categories" refusal, unlike
  `builders.py:1278` and `discovery/rcode.py:365`).
- **Cause:** with two observed categories nnet fits a single-output network, so `m$wts` has `p + 1` weights, not
  `K (p + 1)`. `sx_mn_polish` returns "the design could not be rebuilt", nothing is polished and `convergence` is set to 1.
- **Repro:** `aud\d03\app1.py` → `aud\d03\app1.out`. A comparison whose common sample keeps two categories returns
  `converged = false` for both models and the checks
  `small: not converged to the maximum likelihood [multinom.fit.not_at_mle]: the design could not be rebuilt for the stationarity check.`
  R level: `aud\d03\t1.out`, row `K=2`: `conv=1 it=0 dec=NA`, estimate 3.05e-4 SE from the MLE.
- **Expected:** either a controlled refusal (as the ordinary analysis and Discovery give) or a polished, converged fit.
- **Actual:** an unpolished rule-1 estimate, labelled not converged, with a reason that blames the design.
- **Not run:** the same input on beta.2. By reading, beta.2 reported `converged = TRUE` here (`f$convergence == 0`).
- **Fix:** handle `K == 2` in `sx_mn_polish` (weights are `c(0, B)`), or refuse fewer than three categories in
  `comparison._outcome_coding`. Add a test.

### BETA3-AUD-02 — separation is reported as converged (P3, CONFIRMED; needs owner disposition)
- **Where:** `multinom_rule.py:96` (`converged <- dec <= sx_mn_tol`); docstring `:16-18`; registry text
  `core/registry.py:691-693`; Model fit column `builders.py:1314`.
- **Repro:** `aud\d03\t2.R` → `aud\d03\t2.out`, section "complete / quasi separation". All 8 separated data sets give
  `conv=0`, decrement 4e-10 to 2e-9, after 34 to 50 Newton steps. The largest |B| moves from nnet's 18–441 to
  74–1.8e5; SEs are 1e9 to 7e15, or the Hessian is singular.
- **Expected (request decision 2):** "reliable numerical convergence diagnostics or controlled refusal", with
  separation tested. No MLE exists, so "converged to the maximum likelihood" is not true.
- **Actual:** `converged = TRUE` plus the inherited "possible separation" warning (SE > 50). The Newton decrement tends
  to zero along a diverging path, so it cannot detect a missing maximum.
- **Disclosure:** WS_D03_NOTES `:328-330` and the release notes `:228-230` list this as an owner decision. The module
  docstring contradicts them: it says such a fit is "flagged (never presented as converged) … e.g. complete
  separation". The release-notes summary row `:32` ("at the maximum … or flagged and never shown as converged") is
  also untrue for these fits.
- **Fix:** obtain the owner's decision. Minimum: correct the docstring and the summary row. Better: report
  `converged = FALSE` (or a distinct state) when the separation warning fires or when |B| grows across the last steps.

### BETA3-AUD-03 — current-run subtest split is not verified (P3, CONFIRMED)
- **Where:** `tools/ata_junit_reconcile.py:339-392` (the per-parent check `:378-392` runs only with `--subtests`);
  `tools/ata_configured/run_configured_suite.bat:90` passes none.
- **Repro:** `aud\evid\adv_reconcile.py` → `adv_reconcile.out` cases 02–05, 09, 30; real beta.2 run2 evidence with
  `real_forged_one_parent.json` (all 15 subtests under one parent) and `real_forged_swapped_4_11.json` →
  `ACCOUNTED … RECONCILED`, rc 0.
- **Expected (decision 5):** current runs "reconcile parent/subtest accounting and reject inconsistent evidence".
- **Actual:** only totals are enforced. The split is whatever the record says, and nothing binds the record to the
  XML and console of the same run. Parents match on file basename only (`:124-127`).
- **Fix:** ship the expected split (nc18 = 11, x14 = 4) next to `skips.csv` and pass `--subtests`; or bind the record to
  the JUnit by SHA-256 and run id. Match parents on the full node id; reject duplicate JSON keys.

### BETA3-AUD-04 — crosswalk verification text (P3, CONFIRMED)
- **Where:** `docs/v1.4.0-beta.3/rev4/nc_ata_w_crosswalk.csv:2-14, 16-23`; cause `make_registers.py:128-132`.
- **Repro:** `aud\kit\reg\rows.py` → `rows_out.txt`; simulation in `aud\kit\reg\sim\`. Rows that cite only
  `qa/ata_adapter/tests/...` nodes have nothing checkable, so they read "executed and passed at PENDING" and stay
  COVERED even with evidence files that contain no real node.
- **Also:** all 211 rows of the five crosswalks are COVERED while `FINAL_COMMIT`, `SUITE_COUNTS` and `KIT_RESULT` are
  "PENDING" (`make_registers.py:38-40`). C23, C42 and A-02 moved PARTIAL → COVERED on evidence not yet run at a final
  commit. The generator docstring discloses the rule; the disposition column read alone overstates.
- **Fix:** route adapter ids through the ATA node list; return PENDING when a row has nothing checkable; emit
  "COVERED (PENDING VERIFICATION)" until the import.

### BETA3-AUD-05 — stale or premature register rows (P3, CONFIRMED)
- `defect_register_v1.4.0-beta.3.csv:331` (B3-DOC-README, OPEN) and `requirements_traceability…csv:43` say the README
  still names beta.2. `README.md:12` says "candidate beta.3" and `:27-45` list the beta.3 items. Cause:
  `make_registers.py:45` `README_STATUS = "PENDING"`.
- `requirements_traceability…csv:44` (B3-REQ-E5) is PRESERVED although it covers the immutable candidate and
  SHA256SUMS, with "Candidate commit: PENDING".
- `:41` (B3-REQ-E2) is CORRECTED_PENDING_VERIFICATION while `final_evidence/` and `audit/` do not exist.
- No row maps "No material open P0–P2, no unapproved P3, no mandatory coverage gaps".
- `STALE_PLACEHOLDER_REVIEW.csv`: 31 of 350 rows cite a line that no longer holds the cited text (the CSV matches base
  c87f3f9 and names no scan commit).
- **Fix:** set the generator constants, regenerate, add the missing row, record the scan commit.

### BETA3-AUD-06 — p-values and intervals outside the kit comparison (P3, CONFIRMED)
- **Where:** `src/statexplore/acceptance/cases_b3.py:531-551` (B and SE only), `:634-636` (`LR_chi2` and `df` only);
  `tests/test_b3_d03.py` has no assertion on any Type II `p` (grep: the only `"p"` is a validation option, line 474).
- **Repro:** `aud\kit\run_b3.py mut_p` → `run_mut_p.out`. With a one-sided Wald p, a wrong CI and
  `pchisq(lower.tail = TRUE)` in the Type II table, `B3.d03.ill_scaled_mle` and `B3.d03.type2_k4` still PASS.
- **Why it matters:** the Type II p is new code (`multinom_rule.py:147`, replacing `car::Anova`).
- **Current values are correct:** my run compares them with `car::Anova` and with my own nested refits (below).
- **Fix:** assert `p == pchisq(LR, df, lower.tail = FALSE)`, Wald p and CI in the kit and in `test_b3_d03.py`.

### BETA3-AUD-07 — untested B3-ISO-01 guards (P3, CONFIRMED)
- **Where:** `src/statexplore/gui/pages/eda.py:266` (Save as .R, before the dialog) and `:343` (after the "Include the
  data?" question). Routes: `tests/test_b3_iso.py:388-389`, `cases_b3.py:1072-1073`.
- **Repro:** `aud\kit\run_b3.py mut_iso` → `run_mut_iso.out`: in the three switch routes the guard fires only at
  lines 270, 313 and 336. Removing 266 or 343 is undetected. The release notes `:131-133` name the include-data
  question among the fixed windows.
- **Fix:** add the routes "save .R: switch while the window is open" and "bundle: switch inside the data question".

### BETA3-AUD-08 — register guard covers four rows (P3, CONFIRMED)
- **Where:** `tests/test_b3_docs.py:135-153` skips every row whose `b2_disposition` is COVERED and asserts `seen == 4`.
- **Current state is clean:** `aud\kit\reg\check_refs2.py` found one dangling citation in 1,853 node ids, 696 paths and
  468 kit ids (`defect_register:15`, a carried alpha.3 path, P4).
- **Fix:** run the existence check over every cited id in all eight CSVs.

### BETA3-AUD-09 — S-13 test and its two-part guard (P4, CONFIRMED)
- **Where:** `gui/pages/studio.py:1131` (`gen != self.generation or not self.state.is_current(ctx)`).
- **Repro:** `aud\iso\mut_run.out`: with only the `is_current(ctx)` half removed, both S-13 switch tests pass, because a
  project switch also bumps `generation`. With the whole guard removed they fail (`mut_run_s13.out`).
- **Fix:** optional; a test that holds `generation` fixed would pin the context half.

### BETA3-AUD-10 — validation verifier gaps (P4, CONFIRMED)
- **Repro:** `aud\val\v1.py` → `v1.out`.
  - A fully consistent forgery (budget draw relabelled fitted with copied values, `denied` zeroed in the block and in
    every attempt) → `verify_record` verified. The replay is the control for this; the developers' claim is limited to
    one-place relabelling.
  - `fit_budget.cap` raised so that `denied = 1` with `used < cap` → verified (`partition.py:810-822` checks `used > cap`
    only).
  - `verify_boot_roster(..., denied = NaN)` or `-1` → no finding (`partition.py:687`, `if not denied`). Unreachable in
    the app: `validate.py:1476-1486` rejects such counters before the check.
- **Fix:** require `used == cap` when `denied > 0`; test `denied` with `_count()`.

### BETA3-AUD-11 — EVID tool gaps (P4, CONFIRMED; `aud\evid\adv_reconcile.out`, `adv_sanitize2.out`)
- `ata_junit_reconcile.py:100-109`: three of four whitelisted archives are verbose beta.2 runs, given a status the
  request does not name ("TOTAL VERIFIED, PER-PARENT UNVERIFIABLE"). Identity is by content digest, so it is not a bypass.
- `:343, 446`: an XML with zero testcases is ACCOUNTED (inherited; the batch runner is protected by pytest's exit 5).
- Valid runs refused: an xfailed testcase, repeated `subTest` descriptions, a `)` in a failed description, same
  basename in two folders. The plugin writes outcome `xfailed` (`sx_subtest_record.py:36`), which the reconciler rejects.
- `sanitize_junit.py:52, 93-102`: the user name is removed only inside profile paths. `pytest-of-<name>`,
  `/home/<name>`, a bare name and an e-mail survive with exit 0. The published files are clean (see below).
- `evidence_inputs/aud23_03/SHA256SUMS.txt` omits `beta2_source_rerun_results.json`; `run_aud23_03.py:5` documents a
  `--probe` option that does not exist; `run_configured_suite.bat:75` sets `PYTHONPATH` for the whole pytest step and
  does not delete an earlier `subtests.json`.

### BETA3-AUD-12 — kit oracle weaknesses (P4, CONFIRMED; `aud\kit\probe_static.out`)
- `cases_b3.py:695-697` names 7 families; adding `gamma` or `quasipoisson` to `FAMILY_RULE_CHANGES[5]` is undetected.
- `:404`: the forged-claim fact passes on any exception.
- `:804, :915`: "zero FAIL" would accept a replay whose checks are all not applicable (in practice 208/211, 109/119, 134/139 PASS).
- No kit check compares a current multinomial Discovery row, Model Comparison or validation refit with the MLE
  (disclosed in WS_KIT_NOTES `:86`; source tests cover it).

### BETA3-AUD-13 — stale statements (P4, CONFIRMED)
- `README.md:44` says the AUD23-03 probe was rerun on the source; the release notes `:158-159` hold
  `{{PENDING:AUD23_03_RERUN}}`.
- `qa/ata_adapter/README.md:3-4` and `qa/ata_adapter/launcher/README_KIT.txt:1,4-5` still say candidate beta.2.
- `packaging/acceptance_kit/README.md:90` names an `oracle-R` kind that case B3 never records.
- `WS_KIT_NOTES.md:166-168, 173` and `tasks/todo.md:1078` describe a pre-merge state.
- `defect_register…csv:281` shows BETA2-AUD-05 as P3; decision 5 makes it P4.
- `core/registry.py:688` still lists `car` as a C42 package; the builder no longer calls it.
- The release notes draft holds about 30 `{{PENDING…}}` placeholders. They are declared integrator items and must be
  filled before freeze.

## Verified correct

### B2-STAT-D03
Reference: my own R Newton-Raphson on a QR-orthonormalised design (`aud\d03\ref.R`), iterated to a decrement below 1e-12
and back-transformed. It shares no code with the app or with `tests/b3_d03_ref.py`.

- **Estimates, SE, covariance, logLik** (`aud\d03\t1.out`, 30 configurations: K = 3/4/5, scale ratios to 1e10, offset
  predictors, factor × numeric interactions, `poly()` / `I()` terms, reference = last, NA rows, character response,
  logical and ordered predictors, n = 60, an empty level, no intercept, scale 1e-9):

  | Quantity | Worst value |
  |---|---|
  | \|dB\| / SE | 5.7e-10 |
  | relative SE error | 1.2e-9 |
  | covariance error (correlation scale) | 2.3e-9 |
  | logLik difference | 3.5e-12 |
  | Newton steps | 5 |

- **Convergence threshold:** every fit ends with decrement ≤ 7e-10 against the 1e-6 bound; the rule-1 start of the
  K = 2 row sits at 3e-4 SE. The bound separates the two with margin.
- **Type II tests** (`aud\d03\t2.out`): equal to `car::Anova` on a tightly converged fit and to my own nested refits
  within 1.4e-12, well scaled and ill scaled. On the ill-scaled data `car::Anova` itself returns −12.4 for one term.
- **Through the app** (`aud\d03\app1.py`, `app1_ref.out`): K = 5, reference = a middle category, year-like and 2e-5-scale
  predictors, 3-level factor, all two-way interactions. 40 coefficient rows: worst |dB|/SE 2.5e-11; deviance, logLik,
  LR df = 36 and all six Type II statistics equal my reference; category and term orientation correct.
- **Call sites:** the only remaining `nnet::multinom` calls are the rule-1 replay branch (`rcode.py:167`), the
  didactic example (`rcode.py:889`, which says so) and a kit oracle (`cases_a7.py:831`).
- **History and cache:** `family_rules` scopes rules 5 to multinomial in `compatibility`, `cache_from`, `execute` and the
  audit; regenerated candidate scripts take the run's recorded rule. `tests/test_b3_d03.py`: 22 passed (`aud\runs\d03.out`).
- **Pins:** `tests/test_pb_d10.py` tightened its nnet oracle (reltol 1e-14) on well-scaled data, with tolerances
  unchanged; `test_v134.py` moved 4 → 5 with an added reuse assertion. No PF024 value or tolerance changed.

### C23
- **Values** (`aud\c23\c1.py` → `c1.out`): 10 tables (2×2, Yates, Fisher, 3×4 with zero cells, numeric labels, sparse
  5×3, a zero column, NA rows, n ≈ 2e5, perfect association). The app equals my numpy closed form within 5.7e-14 and
  differs from the ordinary Pearson residual by 0.67 to 224. Closed form equals `chisq.test()$stdres` within 8.9e-16.
- **Orientation:** rows and columns follow the contingency table; values match by label.
- **Zero margin:** the empty column is dropped; a one-category variable is refused at validation.
- **Schema refusal** (18 cases): value changed by 1e-6 or 1e-13, rows swapped, labels reversed, status changed, block
  removed, relabelled 0.10 or 0.9, invented undefined cell, forged values on a historical result → all refused. Genuine
  0.11, a historical result with a 0.10 record, and a historical result with a 0.11 "not recorded" record → accepted.
  Edited description texts are accepted by design; `verify_stored` returns the current registry text.
- **Fixtures:** `layout_fingerprints.json` is additions only; no historical fixture changed. `tests/test_b3_c23.py`:
  30 passed.

### B2-VAL-O01
- By reading: a draw is PARTIAL only when its status is `budget` and the chunk's cap refused a fit; a failed draw with an
  incomplete selection still fails the run; a run with any refused fit is never COMPLETE (`validate.py:1586-1589`).
- One-place tampers are refused (`aud\val\v1.out`); the limits are in AUD-10.
- `tests/test_b3_val.py`: 27 passed, including the real-R mid-draw, replay, tamper and genuine-error tests.

### ISO
- **Mutation run** (`aud\iso\mut_run.out`): with the five guards reverted in a copy of the source, 7 of 10 tests fail
  with the defect-specific messages (S-08 ×2, S-11, S-12, B3-ISO-01 ×3); the S-13 pair fails once the whole guard is
  removed. The positive control passes throughout.
- **Binding:** every `CodeDialog` call site has a parent chain that reaches a page with `state`. A window opened with no
  project has no data set to save, so the unbound case is safe.
- `tests/test_b3_iso.py`: 10 passed on the audited tree.

### EVID
- The historical whitelist cannot be borrowed: identity is by content digest of both files; no environment variable,
  path or name is consulted; missing, empty or UNVERIFIABLE records for a current run are rejected.
- All 21 SHA-256 entries and all 16 manifest pairs recompute correctly. The 8 sanitized XML files are well formed and
  identical to the originals per testcase; counts sum to 3,889.
- **Privacy scan** (`aud\evid\privscan.out`): no user name, e-mail, machine name, `hostname=` or real `C:\Users\<x>` path
  in `evidence_inputs/`. The `.sxp` fixture holds only scratch paths.
- AUD23-03: the retained probes are byte-identical to the inputs; rerun on the audited source gives 11/11, and four
  mutants fail.
- `tests/test_b3_evid.py`: 22 passed; `tests/test_b2_ata.py`: 23 passed.

### Kit and registers
- Case B3 run from source: 23/23 PASS; inventory equals `CHECK_IDS`; 330 checks in total.
- The inherited contract digest without B3 equals the one computed from the beta.2 tree. Test diffs version the pins;
  none is weakened.
- `make_registers.py` reproduces all 8 CSVs byte for byte.
- Kit and docs tests: 71 passed, 1 skipped (`ATA_CANDIDATE_PORTABLE_DIR` not set) (`aud\runs\kit.out`).

## Not verified
- The frozen executable, the portable kit run and the full 330-check kit.
- AUD-01 on beta.2 (comparison by reading only).
- Whether an AMD validation with the "search" pipeline of a rules-4 multinomial search discloses that its refits use
  rule 2; only the fixed-candidate pipeline carries `refit_note`.
- Real pytest 9 behaviour of the subtest plugin for failed or skipped subtests; the sanitizer under the real identity.
- The developers' red-on-beta.2 outputs for D03, C23, VAL and the kit (I ran green on the audited tree and my own
  mutants for ISO only).
- Manual GUI steps on a real display; the 323 "not stale" verdicts of `STALE_PLACEHOLDER_REVIEW.csv`.
- The idle-machine A4 and cancellation benchmarks (not in the audited change).
