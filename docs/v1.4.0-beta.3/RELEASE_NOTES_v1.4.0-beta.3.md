# StatExplore 1.4.0 (candidate beta.3): release notes (pre-release candidate)

> Links are relative to `docs/v1.4.0-beta.3/`.

**This is a candidate for independent qualification. It is NOT a stable release, it is NOT accepted, and the version
label does not authorize publication.**

- **Inputs:** the owner's *final consolidated correction request (Beta.2 → next candidate)*, which keeps every binding
  requirement of the *Beta.2 consolidated correction directive FINAL Rev1* (45C.2) and the 45A Rev3 record. Beta.2
  (8f8621a) remains on **HOLD** and unaccepted; beta.1 (c311f9b) remains on HOLD.
- **One consolidated candidate.** Every correction of this cycle is in this one candidate. There are no separate public
  releases per issue.
- **Version label.** The executable reports **`1.4.0`**: window title `StatExplore 1.4.0`, `__version__ = "1.4.0"`.
  The candidate label exists only in the build metadata: `_build.json` `"candidate": "beta.3"`. The exact bytes can
  therefore be promoted unchanged after two successful independent qualification rounds **and** separate explicit owner
  GO. No rebuild is planned to remove a label.
- **Latest stable.** 1.3.6 remains the latest stable download.

Build commit: `0eaad5b1750abb05a8233f26363a86e6b41b451b`. Tag: `v1.4.0-beta.3` (on the build commit). Change inventory against
8f8621a: `final_evidence/change_inventory_8f8621a_0eaad5b.csv`, 164 paths: 22 application source, 34 tests, 4 QA
adapter, 12 tools / packaging, 91 documentation, 1 other (`.gitattributes`).

Status of the corrections. Every correction below is **fixed pending verification**. Nothing is closed by developer
pass counts. Red results on beta.2 come from running the identical new tests against the beta.2 build tree (8f8621a,
read-only); the raw outputs are named in the workstream notes in this folder (`WS_*_NOTES.md`).

## 1. Summary of the request items

| Request item | ID | Status | Change in one line | Evidence |
|---|---|---|---|---|
| Decision 1 | **OD-B2-01** | owner-confirmed scope, no change | Multinomial category-specific bootstrap coefficient summaries stay explicitly UNAVAILABLE (`amd.validation.estimand.multinomial_coefficients`); no new estimand; G21 outside v1.4. | `tests/test_b2_val.py` (27, unchanged); multinomial budget variant in `tests/test_b3_val.py`; kit `B3.val.multinomial_partial` |
| Decision 2 | **B2-STAT-D03** | fixed pending verification | Multinomial fitting rule 2: every multinomial fit is at the maximum likelihood to within 1e-6 SE, or it is flagged `multinom.fit.not_at_mle` and never shown as converged; when no maximum exists (complete / quasi-complete separation) a linear-programming check whose certificate is re-verified flags it `multinom.fit.separation`, never converged (BETA3-AUD-02; solver noise and failed solves no longer flag fits that have a maximum: BETA3-RA-01 / RA-02); fits with two observed categories are polished like any other (BETA3-AUD-01) (§2). | `tests/test_b3_d03.py` (22 nodes) + the former strict xfail, now a genuine pass; 22 red on beta.2; kit `B3.d03.*` (8) |
| Decision 3 | **C23-SR** | fixed pending verification | New table "Adjusted standardized residuals (Pearson)", explicitly distinguished from ordinary Pearson residuals; typed record schema 0.11 (§3). | `tests/test_b3_c23.py` (30 nodes; 30 red on beta.2); kit `B3.c23.*` (7) |
| Decision 4 | **B2-VAL-O01** | fixed pending verification | A fit-budget stop inside a bootstrap draw is PARTIAL with exact counters, not FAILED (§4). | `tests/test_b3_val.py` (27 nodes; 18 of 23 new red on beta.2, the 5 others are preservation controls); kit `B3.val.*` (5) |
| Decision 5 | **BETA2-AUD-05** | fixed pending verification | Historical non-verbose subtest counts recorded UNVERIFIABLE (P4); current runs reconcile every subtest per parent or are rejected (§6). | `tests/test_b3_evid.py` (18 AUD-05 nodes red on beta.2) |
| Decision 6 | **S-08 / S-11 / S-12 / S-13** | fixed pending verification (controls added) | The four beta.2 context fixes that were code-review only now have deterministic GUI regression tests; no code change (§5). | `tests/test_b3_iso.py` (red on beta.1, green on beta.2 and beta.3) |
| Decision 6 (re-scan) | **B3-ISO-01** (new) | fixed pending verification | The View Code window no longer saves the previous project's script or data after another project was opened (§5). | `tests/test_b3_iso.py::test_b3_iso_01_*` (3; red on beta.2 and beta.1); kit `B3.iso01.*` (2) |
| Found by the D03 tests | **B3-D03-RRR** (new) | fixed pending verification | A multinomial result was lost when its relative risk ratio overflowed (tiny-scale predictor); now "exp(B) (not representable)". | ratio 1e6 rows of `tests/test_b3_d03.py` (crash on beta.2) |
| Evidence | Beta.2 raw JUnit, AUD23-03, placeholders | done / integrator | Sanitized beta.2 per-group JUnit and logs published; the reviewer's original AUD23-03 probe kept unmodified (beta.2 source 11/11 PASS; final-source rerun: integrator); stale placeholders reviewed with errata (§6). | `tests/test_b3_evid.py`; `evidence_inputs/` |
| Evidence | Idle-machine A4 / cancellation benchmark | **open** (developer run LOADED; no flag) | Matched runs of the pinned baseline and the final candidate (§7); the idle-machine run is the owner's (§9.6). | `final_evidence/perf/` |

## 2. B2-STAT-D03: multinomial fitting rule 2

**The defect (beta.2, provisional P2).** `nnet::multinom` stops on a relative-improvement rule (reltol 1e-8). When
predictors had very different scales, or one predictor sat far from zero (a year, a blood pressure), the program
reported a converged fit that was not the maximum-likelihood estimate: up to several standard errors away. This
contradicted CON-C42 ("non-convergence never presented as converged").

**The correction** (`analysis/multinom_rule.py`, the single source of the R text):

1. nnet's estimate is only the starting point.
2. Newton-Raphson runs on the exact baseline-category-logit log-likelihood. Each step is solved on the equilibrated
   information matrix; step halving never accepts a downhill step; at most 50 steps.
3. The fit counts as converged only when the Newton decrement λ = √(gᵀI⁻¹g) ≤ 1e-6. This bounds every reported
   coefficient, contrast and linear predictor to within 1e-6 standard errors of the maximum. Otherwise nnet's estimate
   is kept, `convergence` is 1, and a check message carries `[multinom.fit.not_at_mle]` with the reason (status
   warning, converged FALSE in the table, the stored diagnostics and the typed record).
4. The returned object is a genuine `nnet::multinom` fit of the original formula at the final coefficients, so
   predictions, deviance, AIC and the probability table are nnet's own.
5. Covariance = inverse of the equilibrated Hessian; a genuinely singular Hessian is still refused.
5a. **Separation (BETA3-AUD-02, internal audit).** Under complete or quasi-complete separation there is no maximum:
   the log-likelihood rises to a supremum and the Newton decrement also tends to 0 while coefficients diverge, so
   step 3 alone reported such fits as converged. A linear program (Konis 2007, the program `detectseparation`
   solves for binary outcomes, applied to the multinomial's augmented rows) now decides whenever the fit is not
   stationary, the information has collapsed in some direction (relative to equal category probabilities, ≤ 1e-8)
   or the last Newton step dropped a direction. A separated fit keeps nnet's estimate (what beta.2 showed), is
   flagged `[multinom.fit.separation]` with the reason, converged FALSE, status warning; the inherited "possible
   separation" warning stays. Evidence: `WS_FXA_NOTES.md` (agreement with an independent LP on 120 + 300 data sets,
   zero false flags on the 200-fit D03 sweep and PF024).
   **Re-audit (BETA3-RA-01 / RA-02).** The solver's answer is no longer taken at face value: "separated" only for a
   returned point on the box whose certificate holds when re-checked in double precision; "not separated" only for
   an optimum at the origin; solver noise or a failed solve (lpSolve "infeasible") is re-solved with other solver
   settings. If the check still cannot be completed, a stationary full-rank fit stays converged only when the
   information bound (flatness > 2K·λ², which no separated design can satisfy) proves the maximum exists; otherwise
   it is flagged `[multinom.fit.not_at_mle]` with the reason. The re-auditor's 2,578 sets: every verdict agrees
   with their independent LP oracle (previously 2 false separation flags and 4 fits shown not converged; one
   separated set not named). The versions of `nnet` and `lpSolveAPI` (shipped; no new dependency) are recorded with
   new multinomial results instead of `car`, which rule 2 does not call (BETA3-RA-07). Evidence: `WS_FXC_NOTES.md`.
   **Second re-audit (BETA3-RB-01 / RB-06).** An "origin" answer is accepted as "not separated" only while no other
   solver attempt returned a point on the box; after one did, the answers contradict each other and the check is
   inconclusive (previously a quasi-separated fit with a nearly aliased predictor pair was shown converged in Model
   Comparison, coefficients ~1e14). A fit whose information has collapsed to the rounding level (flatness ≤ 1e-15)
   is never shown as converged. Portable Discovery bundles of the multinomial family now declare and check
   `lpSolveAPI` as well as `nnet`. Evidence: `WS_FXE_NOTES.md`.
5b. **Two observed categories (BETA3-AUD-01, internal audit).** nnet stores one row of weights for a two-category
   outcome; rule 2 now polishes it (it flagged every such fit "not converged … the design could not be rebuilt").
   Reachable through Model Comparison (common sample with two categories) and AMD validation refits; the ordinary
   analysis and Discovery still refuse fewer than three categories. The fit equals the binary logistic MLE.
6. Type II term tests use car::Anova's definition, with every reduced model fitted by rule 2.

**Paths.** The ordinary fit, Model Comparison, Discovery rows and their reduced models, AMD validation training and
bootstrap refits, and the generated reproduction scripts. The displayed Discovery example (formerly `rcode.py:872`)
now states that it is didactic, relevels to the search's reference category and says that exact estimates come from
the complete script.

**Evidence** (`WS_D03_NOTES.md`). Against an independent reference (NumPy Newton-Raphson on centred and scaled
columns, decrement below 1e-13, back-transformed; not nnet, not the program), n = 300, three categories, 20 seeds per
cell, worst |ΔB| / SE:

| Rule | ratio 1 | 1e2 | 1e4 | 1e6 | 1e8 |
|---|---|---|---|---|---|
| Rule 1 (beta.2), centred | 3.2e-4 | 2.2e-3 | 0.47 | 0.49 | 5.9 (refused: "singular") |
| Rule 1, offset 50 SD | 0.42 | 0.54 | 0.34 | 4.7 | 6.2 |
| nnet reltol 1e-12, maxit 10000 (option B of the request), offset | 3.3e-3 | 3.5e-2 | 1.8e-2 | 0.69 | 3.9 |
| **Rule 2** | **6.6e-10** | **1.1e-10** | **1.5e-10** | **7.8e-11** | **1.8e-10** |

Tighter reltol (the first option the request asked to evaluate) still failed the PF024 tolerance in 17 to 20 of 20
fits from ratio 1e4 and was up to 13× slower; centring and scaling with back-transformation left about 7e-6 SE and
would need a design-level back-transform on every path. Rule 2 takes the same time as rule 1. PF024 tolerances and
expected values are unchanged. The former strict xfail
`tests/test_b2_stat_multinom.py::test_b2_stat_d03_ill_scaled_predictors_estimate_is_not_the_mle` keeps its node id and
is now a normal passing test. The only pre-existing oracle that changed is the multinomial oracle of
`tests/test_pb_d10.py`, which was itself a rule-1 fit and is now an MLE-grade fit (tolerances unchanged).

## 3. C23: adjusted standardized residuals

- `assoc_table` (Chi-square / Fisher's exact test, r × c) appends **one** table, **"Adjusted standardized residuals
  (Pearson)"**, after its four existing tables. Their names, order, columns and values are unchanged (proven against
  genuine beta.2 records, including the seeded Monte Carlo p).
- Values: `chisq.test(correct = FALSE)$stdres` on the same observed table as the test, checked at every run against the
  closed form (O − E) / sqrt(E (1 − row / n)(1 − column / n)) (relative 1e-10, otherwise the analysis stops).
- The label, the table note, the typed record (`distinct_from`) and the Results line state that these are **not** the
  ordinary Pearson residuals (O − E) / sqrt(E), which are **not shown**; that the continuity correction does not change
  them; and that cell-wise values are not adjusted for multiplicity.
- Every request (Pearson, Yates, Fisher, Fisher Monte Carlo) reports the same residuals: they describe the table.
- An undefined cell (zero expected count or a margin equal to n) is shown as missing with a counted note, never 0 and
  never a silent NaN. With the existing complete-case rule, categories without complete rows are omitted, so every
  shown residual is defined.
- Verified against fresh native R and the closed form on 2 × 2 and r × c tables, renamed and reordered categories
  (permuted matrix), swapped roles (transposed matrix), sparse and zero cells, zero margins and missing values; the
  exported bundle replays the residuals in fresh R (relative 1e-12).

## 4. B2-VAL-O01: fit budget inside a bootstrap draw

- **Before (beta.2, and beta.1):** when the hard fit budget ran out during a bootstrap draw's selection, the roster
  claimed "the selection did not run on exactly the drawn rows", the chunk was not committed, the counters became a
  lower bound and the whole validation was FAILED.
- **Now:** the interrupted draw is a committed `budget` draw (ledger `budget`, counted as attempted, never as successful,
  selected or estimated), the run is **PARTIAL**, the counters are exact (`used` = cap, `denied` ≥ 1), the partition
  identity is verified, and the candidates the interrupted selection fully evaluated stay in the audit trace.
- **Fail-closed otherwise:** an interrupted selection is accepted only for a budget draw whose chunk really refused a
  fit. A genuine error inside a draw still makes the run FAILED; a cancel during a draw is still CANCELLED.
- **Replay:** every new validation replay embeds the recorded counters of every committed chunk and adds two checks,
  `fit budget: the replayed chunks stopped by the hard cap are exactly the recorded ones` and `fit budget: replayed fits
  within each chunk's recorded allowance …`. A tampered archive that relabels the budget draw as fitted fails the
  replay at `bootstrap draws: status` / `execution ledger: status`.
- **Where it can occur:** the Validation tab refuses a budget below the conservative bound before the run, and that
  bound is never below the fits actually used, so this path is reached only by a cap set inside the program (as the
  kit and the tests do). The correction makes the accounting right wherever it happens.

## 5. Isolation: S-controls and B3-ISO-01 (decision 6)

- **S-08** (Studio Copy rows), **S-11** (Mixed preset), **S-12** (Guided Assistant "Open in …"), **S-13** (Studio
  renderer-versions completion): each now has a deterministic GUI test on a real `MainWindow` with a real modal
  `exec()` and a real background import held and released inside the question, with a positive control. Each is red on
  beta.1 and green on beta.2 and beta.3. None needs a waiver. They are not frozen kit checks (they would add several
  minutes of unchanged code to the kit; `WS_KIT_NOTES.md`).
- **B3-ISO-01 (new finding of the re-scan, LOW-MEDIUM).** The shared modal code window (every page's View Code) was
  not closed on a project switch. After a background import opened another project while the window, its folder / file
  dialog or its include-data question was open, it still wrote the previous project's script, manifest and README, and
  after the data question also its data columns. It now binds the opening project and refuses: "Nothing was saved:
  another project was opened while this code window was open …". Copy is unchanged; a same-project data change is not
  refused (a stored result's bundle is resolved against its own data by SHA-256).
- **Re-scan inventory:** `CONTEXT_AUDIT_ADDENDUM.csv` (28 rows: the four tested sites, the new finding and every other
  modal or asynchronous boundary in `gui/` not already in the beta.2 inventory). No other material finding.
- Cumulative isolation, privacy, FPC, Fisher, mediation and historical controls are unchanged and still run.

## 6. Evidence accounting (decision 5 and the evidence items)

- **BETA2-AUD-05.** `tools/ata_junit_reconcile.py`:
  - an archive is historical only when its content digests are in the closed list `HISTORICAL_ARCHIVES` (never by a
    flag or label);
  - a historical non-verbose archive gives `subtest_status = UNVERIFIABLE` (**P4**) with its header residual (15 for
    beta.1) reported, never counted; no log is rewritten;
  - a current run must carry a per-parent subtest record (new pytest plugin
    `tools/ata_configured/sx_subtest_record.py`, `subtests.json`) and is REJECTED with a named reason on any mismatch
    (count, missing / duplicated subtest, parent not a testcase, failed subtest under a passed testcase, truncated or
    malformed record, summary-only evidence, a current run labelled historical);
  - beta.3 internal audit (BETA3-AUD-03 / -11): the configured runner derives the expected per-parent split from the
    tested tree's source (`tools/ata_configured/subtest_declaration.py`; nc18 = 11, x14 = 4) and the reconciler rejects
    a record whose split differs parent by parent (all subtests under one parent, a swapped split); parents are matched
    by full node path; a run without testcases is rejected; valid runs with an xfail, repeated subTest descriptions or
    a ')' in a failed description are accounted; a registered beta.2 verbose archive reports `UNVERIFIABLE` for its
    per-parent split (its total is verified by the console summary).
  - The adapter is unchanged: 0.9.0, `ATA-CONTRACT-1.8.0`.
- **Sanitized beta.2 raw JUnit.** `evidence_inputs/beta2_junit/`: the XML and console of the eight final groups
  (f2_g1–g5, f3_g6, f2_g7, f2_g8; 3,889 testcases), host and profile replaced, node ids and outcomes identical to
  `../v1.4.0-beta.2/evidence_inputs/suite_nodes_8f8621a.csv`, originals unchanged (`MANIFEST_beta2_junit.csv`,
  `tools/sanitize_junit.py`).
- **AUD23-03.** The reviewer's original probe and results are kept unmodified in `evidence_inputs/aud23_03/`.
  `tools/run_aud23_03.py` substitutes only the archive hash and root prefix (its self-check reproduces the reviewer's
  beta.2 probe byte for byte). Beta.2 source zip: **11 / 11 PASS**. Final beta.3 source zip:
  **11 / 11 PASS** (`statexplore-1.4.0-source.zip`, SHA-256 `0642f176…`; `final_evidence/aud23_03/`).
- **Stale placeholders.** `STALE_PLACEHOLDER_REVIEW.csv` (350 rows). Live files corrected (`qa/ata_adapter/README.md`,
  `tools/ata_configured/env_template.bat`). Historical documents are not edited; their errata are register rows
  `B3-DOC-01` … `B3-DOC-17`:
  - the beta.2 release notes left the impact of BETA1-AUD-03 / -06 "to be determined": both are **P3** in the register;
  - "pending" states that were done (WS_ATA frozen re-run, WS_PERF beta.2 inventory, WS_KIT pyproject version, WS_VAL
    C-08 crosswalk);
  - WS_FIX_NOTES cites `audit2/BETA2_REAUDIT_REPORT.md`; the published path is `audit/BETA2_REAUDIT_REPORT.md`;
  - EVIDENCE.md "No JUnit XML is published" and "AUD23-03 controls not supplied" are superseded by this cycle;
  - the BETA2-AUD-05 residual was P3 in the register and P4 elsewhere: it is **P4** (decision 5);
  - the beta.2 register text "matched run pending" (45C-D06): the matched LOADED runs were done; the idle-machine run is
    the open part.
- **Registers and crosswalks.** `make_registers.py` carries every beta.2 row and appends beta.3 columns. The Rev4 rows
  that were PARTIAL at beta.2 because of C23 and C42 (C23, C42, A-02) now name beta.3 evidence (exact test ids and kit
  check ids). Until the final-commit suite, kit and ATA results are imported every row that would be COVERED is
  `PENDING_FINAL_EVIDENCE` (beta.3 internal audit BETA3-AUD-04); it becomes COVERED only if its named evidence ran and
  passed at the final commit. Every cited test node, kit id and path of the eight CSVs exists (BETA3-AUD-08), and the
  request's gate "no material open P0–P2, no unapproved P3, no mandatory coverage gaps" is the derived row `B3-REQ-G1`
  (BETA3-AUD-05). G25 and G27:
  both **PARTIAL**, so `B3-REQ-G1` stays **OPEN**: G25 lacks the idle-machine A4 run (§7), G27 lacks Q1 / Q2 and the
  physical manual steps. Neither is claimed as passed.

## 7. Acceptance kit, performance and build evidence

- **Acceptance kit `SX-ACC-1.4.0b3-1`: 330 checks and 12 measurements** = the 307 checks and 12 measurements of
  `SX-ACC-1.4.0b2-1`, unchanged (the earlier contract digests are asserted), plus the new case **B3** (23 checks:
  C23 7, D03 8, VAL-O01 5, B3-ISO-01 2, fixtures 1). B3 uses two genuine beta.2 records embedded in the program and
  SHA-256-verified at use. From source B3 passes 23 / 23; on the beta.2 tree it fails 19 / 23 (the 4 that pass are the
  fixture pin, the history replay guard, the AUD135-05 guard and a positive control). The only inherited-code change is
  the display name of `A6.typed.round_trip` (now "the current typed schema"). Frozen portable run:
  **Overall PASS 330 / 330 (B3 23 / 23), 12 measurements** (`final_evidence/kit/`, results ZIP SHA-256 in
  `final_evidence/kit/results_zip_sha256.txt`; per-check outcomes `evidence_inputs/kit_results_0eaad5b.csv`).
- **Manual acceptance plan.** [`manual_acceptance_v1.4.0.md`](manual_acceptance_v1.4.0.md) (shipped in the kit) lists
  only the physical portable steps still needed, with new short steps for C23, D03, the fit budget and B3-ISO-01.
- **Pinned A4 performance and cancellation (42A-05, no automatic exception).** Matched idle-machine runs of the pinned
  baseline and the final candidate, including the beta.2 cancellation-median flag (+40.8 %, LOADED runs):
  matched session `matched_20261209_233415` (beta.2 8f8621a vs beta.3 0eaad5b, 100,000 rows, tiers E / B / K, 10 repeats
  + 1 warm-up each, interleaved A, B; `final_evidence/perf/`). **No flag in 264 metrics.** Cancellation: K.60 median
  **1.525 s** [1.29–1.60] vs beta.2 1.62 s [1.05–1.74] (−5.9 %): the beta.2 +40.8 % flag is not reproduced, and beta.2's
  own spread (1.05 to 1.74 s over identical runs) shows the bimodal latency that a median of few runs turns into a
  flag; K.A3 0.565 s vs 0.53 s (+0.035 s, below the 0.05 s floor). **Every run was LOADED** (background CPU 18–24 %
  from desktop applications), so this is not acceptance evidence. Loaded runs are not acceptance evidence.
  AUD23-05: **OPEN** (owner idle run, §9.6).
- **Build and runtime.** `_build.json`: version 1.4.0, candidate beta.3, clean, source digest
  `4951df24a21e16a2863f9ec0b20a3ba4a5c7edd55ee9a13ea975f78c8435bb47` (159 files). Runtime inventory equals the pin
  `622b2490f1cda22cce9602183562986c0405d0686ba298c1468ebe3fc5cf7720` (8,844 files, 157 packages); the shipped R package
  lock is identical to beta.2's. Provenance (source ZIP, `_build.json`, portable all trace to the build commit):
  `final_evidence/provenance/`.
- **Final-commit suites.** Full source suite: **4,083 unique nodes: 3,842 passed, 241 declared skips, 0 xfailed, 0 failed** (per-node outcomes
  `evidence_inputs/suite_nodes_0eaad5b.csv`; no strict xfail remains). Configured ATA qualification run
  (adapter 0.9.0, frozen controller and two distinct supported interpreters, per-parent subtests):
  **395 / 395 passed, 15 subtests (11 + 4) RECONCILED, ACCOUNTED** in qualification mode (frozen kit controller,
  CPython 3.11.1 and 3.13.9; the 3.13 direct run: 115 OK; `final_evidence/ata/`). Frozen `StatExplore.exe --selftest
  --full`: **OK** (133 export files, longest full path 191; `final_evidence/selftest_full_0eaad5b.txt`). Build-time
  privacy check: 10,555 files and their compressed contents, no builder identity.

## 8. Compatibility and history

- **Multinomial fitting rule 2 is a new fitting rule, not an edit of the old one.** Discovery fit rules are now
  **5**, scoped by family: only multinomial changed between rules 4 and 5.
  - Gaussian, binomial and the other families' rows of fit rules 4 stay continuable and reusable.
  - A multinomial search recorded under fit rules 4 is **history**: it is not continued (the reason names the
    multinomial fitting rule), its rows never enter a new search's cache, and the audit record marks it
    `historical_old_rules`. Its regenerated complete reproducible script uses rule 1 (`sx_disc_mn_rule <- 1L`,
    `fit-rules-4`) and reproduces the stored row in fresh R.
  - Ordinary and Model Comparison results store the script they ran and keep reproducing under rule 1; their typed
    records verify from the stored tables. Only registry metadata text (C42 engine, one limitation) changed.
  - Validation records store their scripts; a beta.2 record exports and replays with its stored rule-1 script, unchanged.
  - A Model Comparison refit of a historical rules-4 ill-scaled Discovery candidate can differ from the stored logLik
    by more than 0.01 and is then reported as "numerical results differ … different optimum", which is truthful.
- **Typed record schema 0.11-provisional.** Adds `descriptives.adjusted_residuals` to `assoc_table` records only
  (layout fingerprints: exactly the assoc_table cases changed). Schema 0.10 records are read by an explicit reader and
  are not rewritten; a C23 result computed before beta.3 reads as "not recorded in this historical result (computed
  before StatExplore 1.4.0-beta.3); not recomputed". A 0.10 record that claims residuals, or an older record that claims
  an association kind, is refused.
- **Historical records are unchanged.** No stored project, record, archive or log was rewritten. Validation records
  without the new budget block replay as before; new validation replays carry the two `fit budget:` checks.
- **Configured ATA runner.** The beta.3 configured run writes `subtests.json` next to the JUnit; historical archives
  are judged by their registered digests only.

## 9. Open owner decisions (each needs an explicit answer; none is assumed)

1. **Multinomial separation heuristic (D03 observation).** The inherited check `any(SE > 50)` depends on predictor
   scale: a legitimate fit whose predictor has a tiny SD (ratio ≥ 1e6) gets the "possible separation" warning. Making
   it per-SD would change inherited warnings, so it was not changed. Options: keep (documented limitation) or approve
   a scale-free rule in a later release.
2. **"Converged" under complete separation (D03 observation; BETA3-AUD-02).** Changed for the internal audit: a
   linear-programming check (certificate re-verified, BETA3-RA-01 / RA-02) now flags separated fits
   `multinom.fit.separation`, never converged (§2, 5a).
   Owner confirmation requested that this addition (inside rule 2, before freeze) is accepted rather than deferred.
3. **Split-part vs bootstrap-draw asymmetry (VAL observation).** A genuine error inside a split part's selection gives
   a failed part and a PARTIAL run; inside a bootstrap draw it still fails the whole run (kept fail-closed, as the
   request requires). Options: keep, or align in a later release.
4. **Severity of the new findings (provisional):** B3-ISO-01 P3 (LOW-MEDIUM, privacy-adjacent) and B3-D03-RRR P3
   (a lost result at extreme scales). Please confirm or reclassify.
5. **C23 presentation.** Only the adjusted standardized residuals are shown; the ordinary Pearson residuals are named
   as different and not shown (showing both was judged a discretionary addition). Please confirm.
6. **Idle-machine A4 / cancellation measurement (owner Windows run needed).** The developer machine could not be
   made idle (background CPU 18–24 % before every run), so the matched run of 0eaad5b is labelled LOADED and is not
   acceptance evidence; AUD23-05 and G25 stay OPEN. One run on an idle Windows machine, from a checkout of the tag,
   with the beta.2 and beta.3 portables and their acceptance-kit `fixtures` folders unpacked (each kit verified by its
   release SHA-256):

   ```bat
   python tools\sx_bench_frozen.py matched --a-label beta2 --a-portable <beta2 portable>\StatExplore ^
     --a-kit <beta2 kit>\fixtures --b-label beta3 --b-portable <beta3 portable>\StatExplore ^
     --b-kit <beta3 kit>\fixtures --reps 10 --size 100000 --tiers E,B,K --kit-cases 60,61,A3,B1 ^
     --warmup 1 --order ab --work-root <output folder>
   ```

   `comparison.md` in the session folder states the medians, ranges, the >20 % / ≥1 s flags and whether any run was
   LOADED. Inputs: beta.2 portable `7d5ee9c0…` (tag v1.4.0-beta.2), beta.3 portable `25056d19…` (§13).
7. **BETA3-RB-05 (P4, open).** The numerical resolution of the separation check (§10: overlaps of about 1e-9 SD flagged
   as separated, about 1e-8 to 1e-7 SD possibly `not_at_mle`). Please acknowledge the limit or ask for a change.

## 10. Known limitations

- **Multinomial separation warning is scale-dependent** (owner decision 1): predictors with a very small SD can show
  "possible separation" on a legitimate fit. Rescaling such a predictor removes the false warning; the estimates are
  the maximum likelihood either way.
- **Numerical resolution of the multinomial separation check** (BETA3-RB-05): category overlaps of about 1e-9 SD or
  less are flagged `multinom.fit.separation` ("no finite maximum likelihood estimate exists") although a finite
  maximum exists in exact arithmetic; at that scale the data are separated for practical purposes. Overlaps of about
  1e-8 to 1e-7 SD may be flagged `multinom.fit.not_at_mle` instead of converged. Larger overlaps are decided
  correctly. The limit is the certificate's rounding tolerance (1e-9 of each row's magnitude) and the design basis
  rank cut (1e-9).
- **Only adjusted standardized residuals are shown** for C23; ordinary Pearson residuals are not reported. Results
  computed before beta.3 show no residuals ("not recorded").
- **Failure asymmetry in AMD validation** (owner decision 3): a genuine selection error inside a bootstrap draw fails the
  run; inside a split part it fails only that part.
- **A budget stop inside a bootstrap draw cannot be provoked from the Validation tab** (the tab refuses a budget below
  the conservative bound); the correction concerns the accounting when it happens.
- **ISO-41 and ISO-43 unchanged** (as in beta.2): the Studio project token is id-based (ISO-41), and the Discovery
  Cancel button in a new project cancels the previous project's running search (ISO-43, disclosed 45A-04 design).
- **Multinomial AMD validation.** Held-out class-probability metrics and bootstrap selection frequency / stability are
  reported; category-specific bootstrap coefficient summaries are **unavailable**
  (`amd.validation.estimand.multinomial_coefficients`, confirmed scope OD-B2-01).
- **Power.** Analytic only: P01–P12, clustered designs with whole clusters and 1 + (m − 1)ICC; no full
  model-refitting or simulation-based power.
- **Installer.** **Not qualified and not published**; kept privately (45A-07). Stable distribution is Windows x64
  portable-only; installed operation is not claimed.
- **Developer GUI evidence** is offscreen Qt with real widgets, signals and modal loops. Physical-display evidence comes
  from the manual plan and the independent rounds. There is no independent network monitor; offline use is the owner's
  attestation.
- **Still in force from beta.2 and beta.1:** the "Import finished" prompts; a Discovery search or validation started in
  the previous project runs to its end for that project's in-memory record (45A-04); the prediction refusals
  (`PRED-NO-ROWS` above 20,000 analysed rows, `PRED-BUDGET`, `PRED-MIXED-MARGINAL` and the others); results fitted
  before 1.4.0-alpha.7 have no stored basis; the 42A-02 AMD validation deferral (GLMM, CLMM, mmrm, survey designs);
  bundles exported by alpha.7 or earlier are slow when run directly with `Rscript`; typed records of schema 0.9 and
  older verify only on Windows x64; Save Project As has no keyboard shortcut while the Studio is shown.
- **Removed from the list:** "multinomial fits with predictors on very different scales can be reported as converged
  while not at the MLE" (beta.2) — corrected by B2-STAT-D03.

## 11. Deferred (owner approved, never reported as PASS)

| Item | Status |
|---|---|
| 44C display scaling 100 / 125 / 150 % and 1536 × 864 | DEFERRED — OWNER APPROVED (to v1.8) |
| 44D accessibility / screen reader | DEFERRED — OWNER APPROVED (to v1.8) |
| 44E offline installer / upgrade | DEFERRED — OWNER APPROVED (to v1.8) |
| 44F rollback / uninstall | DEFERRED — OWNER APPROVED (to v1.8) |
| Clean-machine / VM qualification | DEFERRED — OWNER APPROVED |
| Installer | kept privately, not qualified, not published (45A-07: portable-only Windows x64) |

Earlier accepted scope is preserved, including 45A-03 and 45A-07. These deferrals do not waive any actual defect.

## 12. Evidence locations

| What | Where (`docs/v1.4.0-beta.3/`) |
|---|---|
| Workstream notes (per-ID changes, tests, red / green raw-output names) | `WS_D03_NOTES.md`, `WS_C23_NOTES.md`, `WS_VAL_NOTES.md`, `WS_ISO_NOTES.md`, `WS_EVID_NOTES.md`, `WS_KIT_NOTES.md`, `WS_FXA_NOTES.md` … `WS_FXF_NOTES.md` (audit fixes) |
| Context re-scan | `CONTEXT_AUDIT_ADDENDUM.csv` |
| Stale placeholder review | `STALE_PLACEHOLDER_REVIEW.csv` |
| Registers (generator `make_registers.py`) | `defect_register_v1.4.0-beta.3.csv`, `capability_register_v1.4.0-beta.3.csv`, `requirements_traceability_v1.4.0-beta.3.csv` |
| Rev4 crosswalks | `rev4/*.csv` (82 C/P/X, 40 groups, 40 decisions, 27 gaps, 29 NC/ATA-W) |
| Sanitized beta.2 JUnit, AUD23-03 controls | `evidence_inputs/beta2_junit/`, `evidence_inputs/aud23_03/` |
| Final-commit suite, kit and ATA outcomes | `evidence_inputs/suite_nodes_0eaad5b.csv`, `evidence_inputs/kit_results_0eaad5b.csv`, `final_evidence/` (`SHA256SUMS.txt`, builder `make_final_evidence.py`) |
| Internal audit and re-audit of this cycle | `audit/BETA3_INTERNAL_AUDIT_REPORT.md` (AUD-01…13), `audit/BETA3_REAUDIT_REPORT.md` (RA-01…15), `audit/BETA3_REAUDIT2_REPORT.md` (RB-01…09); fixes `WS_FXA_NOTES.md` … `WS_FXF_NOTES.md` |
| Manual acceptance plan | `manual_acceptance_v1.4.0.md` |
| Predecessor evidence (unchanged) | `docs/v1.4.0-beta.2/`, `docs/v1.4.0-beta.1/` |

## 13. Release assets (pre-release only)

| Asset | SHA-256 |
|---|---|
| `StatExplore-1.4.0-portable.zip` (the artifact under qualification) | `25056d1957c6b18e14e642ea8955ed46b4c6b19f11f223a31b7efc74447f742f` |
| `StatExplore-1.4.0-Acceptance-Kit.zip` (`SX-ACC-1.4.0b3-1`) | `6fea0d3e4877b053331ca686ddf3c673f748b14210a62b942e166b75133d71de` |
| `StatExplore-1.4.0-ATA-Pilot-Kit.zip` | `2fd67500924a378ab465ced0e0c6692003f3bd93a8a159329cfa947879546dfe` |
| `StatExplore-1.4.0-Evidence.zip` (developer evidence, sanitized) | see the release `SHA256SUMS.txt` (these notes are inside the evidence ZIP) |
| `statexplore-1.4.0-source.zip` (source of the build commit) | `0642f176e207478c63b91d1cd1443e3dc9a5317c9027b24c2e26916631829b78` |
| `SHA256SUMS.txt` | published with the release assets |

`StatExplore.exe` inside the portable: `12fee3f9be443d9626aeb60e3f579a37302408ce3b9ec1a565f6d67de8929953`. The installer is retained privately and is NOT published
(`b78c2634395a06cf1851037ca04dc6a0d76b560f86397354423837cee6bc746b`). Beta.2 and beta.1 release files and their evidence are unchanged.

## 14. Recommendation

**Ready for independent qualification (Q1 / Q2); not ready for stable promotion.** At the build commit the full
source suite, the frozen acceptance kit (330 / 330), the configured ATA qualification run (395 / 395, subtests
reconciled), the AUD23-03 probes (11 / 11), provenance and the privacy checks all pass. The internal audit, the
re-audit and the closure audit (`audit/`) found no P0–P2 issue; every finding is fixed pending verification, except
BETA3-RB-05, an open P4 numerical-resolution limit (§10) that needs the owner's acknowledgement. The request gate
`B3-REQ-G1` is honestly OPEN: the idle-machine A4 / cancellation run (§9.6) and Q1 / Q2 are outstanding.

Still required before stable publication, in any case:

- answers to the open owner decisions of §9;
- the idle-machine A4 and cancellation result (§7);
- two complementary independent Windows qualification rounds (Q1, Q2) on these exact bytes;
- the physical steps of the manual plan;
- explicit owner GO.
