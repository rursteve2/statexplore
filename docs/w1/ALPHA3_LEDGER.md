# Alpha.3 (Milestones A+B) — development ledger

**Authority:** owner "Formal W0 Acceptance and W1 Authorization" (2026-11-30, copy:
[W0_ACCEPTANCE_AND_W1_AUTHORIZATION.md](W0_ACCEPTANCE_AND_W1_AUTHORIZATION.md)): W0 and adapter 0.3.3 accepted within
the verified scope; W1 fully authorized; W0-D12..D14 transferred as mandatory P2 corrections that block Alpha.3
acceptance; no C+D (W2) before Alpha.3 external verification and owner acceptance.

**Branch:** `dev/alpha3` = `main` at `336489d` (W0 qa.ata.5 records, adapter 0.3.3) + merge of the provisional
`dev/w1-ab-provisional` (`14baf94`; clean merge, no conflicts). Evidence folder: `E:\sx_a3_work` (logs, pinned
worktrees). Standing policies DP-01..DP-04 (docs/w0/ledger/STANDING_POLICIES.md) apply: model-agnostic; implementation
and independent internal audit are separate roles; every correction is independently re-audited.

**Status vocabulary:** IMPLEMENTED (code + red/green tests), AUDIT_PENDING, AUDITED (independent audit closed),
QUALIFIED (W1.10). Nothing in this ledger is QUALIFIED.

## 1. Integration

| Step | Result | Evidence |
|---|---|---|
| Merge `dev/w1-ab-provisional` into the accepted W0 line | clean; 15 files, +1859 / −13 | `git log dev/alpha3` |
| Provisional W1 tests after the merge, before any change | 78 passed, 6 skipped (declared design skips) | console run (t.bat w1) |

## 2. Mandatory corrections W0-D12..D14

| ID | Root cause | Correction | Red (faulty code) | Green |
|---|---|---|---|---|
| W0-D12 | A one-column CSV cannot tell an empty field from an empty line. pandas wrote a missing value as a quoted `""` line: R `read.csv` failed for numbers and silently dropped the row for text. The provisional W1 fix (bare empty lines + `blank.lines.skip = FALSE`) corrupted multi-line text containing a `"`-only line (W1-AUD-04) and made the user-facing bundle data file lose rows in pandas, R default `read.csv` and StatExplore's own importer (W1-AUD-05). | `session.csv_frame`: a one-column frame **with an empty field** also carries the row number `sx_row` (1..n). No line is ever empty, every standard reader keeps every row, and the R load script reads `sx_row` as integer and drops it immediately (`codegen.data_load_parts`; pruned bundle scripts via `exporters._row_column`, decided by `session.row_column_needed`). The blank-line rewrite and `ONE_COLUMN_READ` are removed. Files with 2+ columns and one-column files without an empty field are byte-identical to alpha.2, so historical input hashes still verify (narrows W1-AUD-08 to the previously broken files). | main `336489d`: 7 D12 tests failed (4 worker-input cases, standard readers, 2 bundle replays); byte-identity control passed | all pass |
| W0-D13 | `framework.validate` converted float options with `float()`: NaN / ±inf (`mu = inf` gave t = −Inf, p = 0), `10**400` (OverflowError), booleans and text were accepted or crashed. | `framework._finite_number`: a numeric option must be a finite real number (bool, str, non-finite, overflow refused with the option's name; int options must be whole). `run_analysis` is the only path to a builder. | main: 11 of 12 cases reached R or crashed (conf = inf was already refused by its range) | all refused, no R call |
| W0-D14 | effectsize 1.0.3 finds the noncentrality bounds of d / g with `optim()` on `qt(ncp = )`, which R approximates above ncp ≈ 37.6 (same class as W0-Q01). Errors of 1e-3 relative at t ≈ 67 and ~3e-8 at moderate t. | `builders._NCT_R` (the exact CDF / inversion accepted for d_z in W0-Q01, now shared) + `_d_g_lines`: one-sample, Student and Welch d / g computed in the builder with effectsize's own estimator, standardizer, noncentrality df, `sqrt(hn)` scaling and exact Hedges J; the Effect size table gains `ci_method = "noncentral t"`. effectsize is no longer loaded by these analyses. Paired d_z code text unchanged. | main: all 8 one-/two-sample cases failed at rel 1e-8 (t ≈ 13 … 67, positive and negative); d_z control passed | all pass; oracle = SciPy noncentral-t CDF (Boost) inverted by Brent, each bound cross-checked by an independent quadrature CDF to 1e-9 |

Typed records: results computed before D14 (no `ci_method` column) are read as configuration 1 with the interval method
`LEGACY_D_G_CI`, typed **unsupported** — never relabelled as exact (`typed_result._configuration`). New results are
configuration 2 for C01–C03.

Tests: `tests/test_alpha3_d12_d14.py` (30). Red log: `E:\sx_a3_work\logs\red_d12_d14_on_main_336489d.txt`
(26 failed, 4 passed = the declared controls).

## 3. Independent W1 audit 1 findings (docs/w1/W1_AUDIT1_REPORT.md)

| Finding | Sev. | Disposition |
|---|---|---|
| W1-AUD-01 | P2 | = W0-D14, corrected above. |
| W1-AUD-02 | P2 | C01 hypothesis is now labelled "population mean (tested against the test value mu)", estimate and CI = raw mean; `difference_from_null` carries mean − mu and its CI (one-sided bounds keep their unbounded side). |
| W1-AUD-03 | P2 | `verify_stored` compares the record's FACTS (numbers, counts, labels from the result, identities, configuration, status); registry-sourced descriptions (wording, feature / interval status, method text) are metadata and may change. A different `config_id` is refused with its own message. |
| W1-AUD-04 / -05 | P2 | = W0-D12, corrected above. |
| W1-AUD-06 | P2 | `registry.refusal(kind, op)` is the one eligibility check, consulted by: ordinary runs (`run_analysis`, before R), plots (not attached, message), code (multi-result export, `write_portable(kind=)`, Code dialog save button disabled with the reason), AMD (`models.from_candidate` and `detail.full_analysis` via `amd_destination`). Unregistered kinds keep their behaviour. One test per surface. |
| W1-AUD-07 | P3 | A corrupt `typed_results` cell no longer blocks opening: it is kept as `UnreadableRecord`, refused on use and written back unchanged. |
| W1-AUD-08 | P3 | Narrowed by the D12 design: only one-column files WITH an empty field change bytes (those analyses failed or dropped rows before). Disclosed here. |
| W1-AUD-09 | P3 | Documented: `origin` is a claim recorded by the program, not tamper-proof evidence (a project file can be edited); verification proves the record matches its result, not when it was made. |
| W1-AUD-10 | P3 | `source.verified` is true only for a current identity schema with view and content IDs. |
| W1-AUD-11 | P3 | The vacuous "no typed adapter" assertion now uses `anova_oneway`; d / g interval oracles added (D14 tests). |
| W1-AUD-12 | P3 | = W0-D13 hardening (bool / str / overflow). |
| W1-AUD-13 | P3 | Execution status uses the contract vocabulary (`invalid`, `failed`); the R worker runs with `LANGUAGE=en`. Typed schema → `sx-typed-result/0.4-provisional` (0.1–0.3 existed only in provisional test runs). |
| W1-AUD-14 | P3 | Per-group Shapiro–Wilk of C02 / C03 typed as screening diagnostics. |
| W1-AUD-15 | P3 | `typed_results.json` only in result / code exports (R, py, xlsx), not report-only (docx / pdf). |

Tests: `tests/test_alpha3_audit1.py` (17) + updated provisional W1 tests. Red on the provisional W1 head `14baf94`:
16 failed, 1 passed (d_z control) — `E:\sx_a3_work\logs\red_audit1_on_w1_14baf94.txt`.

## 4. W1.05 ordinary GLMs (C43–C46)

`analysis/glm.py` (keys `glm_poisson`, `glm_nb2`, `glm_quasipoisson`, `glm_gamma`; Analysis Builder → Regression),
registry records C43–C46 IMPLEMENTED_UNVERIFIED (`registry.NEW_KEYS`), ordinary only (no AMD). Conventions = PF009
(`calculate_R.R`): log link; optional count exposure as `offset(log(exposure))` (Gamma refuses one); Poisson / NB2 Wald
z (NB2 covariance conditional on theta), quasi-Poisson / Gamma Wald t on the residual df with the Pearson scale; direct
log-tail p (`log10_p`); full coefficient covariance table; nested term tests with marginality on the same rows (LRT for
Poisson / NB2 with NB2 refitting theta; deviance F for quasi / Gamma); likelihood criteria only for Poisson / NB2
(quasi: not applicable; Gamma: not in scope — typed "Unavailable fit criteria" table, never 0); predicted means with
the pointwise log-scale normal interval. Invalid input refused before fitting (counts must be finite whole numbers ≥ 0,
Gamma outcome > 0, exposure finite > 0, missing exposure on an otherwise complete row refused).

Declared IRLS control `epsilon = 1e-14, maxit = 100`: Gamma / log converges only linearly; R's default 1e-8 left a score
residual of 2e-4 (coefficients ~1e-6 relative off the score root found independently by SciPy root-finding and
statsmodels); 1e-14 reaches it to ~3e-9 in 8 iterations (`E:\sx_a3_work\eps.R`).

Tests `tests/test_w1_05_glm.py` (21): all 5 PF009 fitted cases, EVERY archived key (n, rank, df, deviance, Pearson,
dispersions, sum of fitted, theta / alpha / reduced theta, logLik / AIC / BIC, nested LRT / F with p and log10 p,
coefficients, SE, statistic, Wald CI, ratios, p / log10 p, all 16 covariance elements, the 5-point prediction grid
recomputed from the application's coefficients and covariance) at the archive's own per-key tolerance, with the
fixture files pinned by SHA-256 (`tests/fixtures/a3/PF009`, `.gitattributes -text`); the application's own prediction
table vs x'b / sqrt(x'Vx); the 15 archived statuses (5 converged fits, 7 refused inputs, valid zero count, quasi
likelihood not applicable, Gamma not in scope); no-offset + factor predictor + missing rows vs an independent
statsmodels oracle for Poisson, quasi-Poisson and Gamma; marginality of term tests and LRT vs statsmodels.

**NB2 boundary (found by the extended self-test):** with equidispersed counts theta diverges (alpha → 0). With epsilon 1e-14 `glm.nb`'s alternation loop errored on NaN ("missing value where TRUE/FALSE needed"); at looser settings it returned theta ≈ 1.2e10 with no finite SE (`E:\sx_a3_work\nb2.R`). NB2 now uses its own declared control `epsilon = 1e-12, maxit = 100` and refuses a diverging theta (no finite SE or theta > 1e8), also in the reduced models of the term tests, with the reason and a pointer to Poisson; no Poisson-vs-NB2 boundary test is offered. Regression test `test_nb2_at_the_poisson_boundary_is_refused_with_a_reason`; PF009 nb2 keys unchanged.

Self-test (`StatExplore.exe --selftest --full`) extended with Poisson, NB2, robust HC3, bootstrap, Mann–Whitney, TOST and the Research Design engine (SciPy in the frozen build); source run: all OK (`E:\sx_a3_work\logs\selftest_src.txt`).

## 4b. W1.04 robust SE (C13) and bootstrap CIs (C14)

`analysis/robust.py`. **C13 `lm_robust`** (Regression): the same `stats::lm` fit with HC covariance written in base R
using the sandwich::vcovHC conventions (sandwich is not in the bundled library; adding a network-installed package was
avoided): HC3 default, HC0 / HC1 / HC2 / HC4 / HC4m / HC5 selectable; t on the residual df; Wald t CIs; robust
pairwise level contrasts a'b, sqrt(a'Va) for main-effects models; classical SE shown alongside; refusals: aliased
design, HC2–HC5 at leverage 1; no robust joint F. The inherited `lm` analysis is unchanged (separate inference identity).
**C14** `boot_mean`, `boot_paired`, `boot_two_group` (Bootstrap): B = 5000 / seed 1 defaults, Mersenne-Twister /
Inversion / Rejection, `sample.int`; resampling unit rows / participants (pairs kept together) / within groups (sizes
preserved); percentile and basic (type-7); BCa for one-sample and paired means (strict-less-than z0, leave-one-out
jackknife acceleration), refused with a reason when z0 or the acceleration is undefined, and not offered for the
two-group difference; constant data refused; every draw is recorded with the result (`values.bootstrap_draws`) and the
BCa parameters are a table. A frozen draw manifest can replace the RNG only through the internal (non-UI) option
`index_file`, used for verification.

Tests `tests/test_w1_04_robust_boot.py` (32): PF010 full / missing / high-leverage × HC0–HC5 — every archived key
(n, rank, df, max leverage, RSS, betas, all 25 covariance elements, estimate / SE / t / p / natural-log p / CI for the 5
coefficients and the Simulation − Education contrast) at the archive's tolerance (the archive's normal-reference keys
are not an application option); classical SE column vs PF010 classical; rank-deficient and unit-leverage refusal
policies; PF017 (SX002 Post − Pre, 600 frozen draws): all 611 keys (every draw, percentile / basic / BCa limits, z0,
acceleration, adjusted levels); random-seed runs: intervals recomputed by an independent numpy implementation from the
recorded draws, seed reproducibility, within-pair and within-group resampling bounds, degenerate data refused.

## 4c. W1.07 Research Design (B-02, P01–P12)

Engine `statexplore/design/power.py` (pure Python + SciPy, no dataset, no R session): designs one-sample / paired /
two-group t (pooled planning, allocation ratio), one and two proportions (normal approximation), Pearson correlation
(Fisher-z approximation), balanced one-way ANOVA (noncentral F, λ = n f²), overall and incremental regression
(noncentral F (u, n − k − 1), λ = n f²), chi-square (λ = n w²); power at n, exhaustive minimal integer n with the
preceding feasible n shown below target (internal check), recruitment ceil per arm for attrition, equal-cluster design
effect 1 + (m − 1) ICC with whole clusters (labelled approximation), MDE by a growing bracket + Brent root, power curve,
and a base-R script reproducing the calculation and rounding. SciPy's noncentral t returns NaN at large noncentrality:
the engine falls back to exact quadrature of P(T ≤ x) = E[Φ(x√(V/df) − ncp)] (found by the MDE invariant tests).
Workspace page **Research Design** (sidebar, after Analysis Builder): form adapts to the design, results table,
QPainter power curve with target and minimal-n marks, "R code…" (Code dialog with Find / Copy) and "Copy summary";
invalid designs show the reason and clear stale output.

Tests `tests/test_w1_07_design.py` (33): PF007 all 86 keys (10 designs × power at n, minimal n, power at / before
minimal n, n2, total, recruited, MDE, power at MDE) at the archive tolerance; PF015 overall regression k = 3 / 6
(n, power, previous power, power at 100, MDE f²), signed lower / upper one-sided t, three cluster cases; R native
`power.t.test` (one-sample, paired, two-sample, one- and two-sided) and `power.anova.test` in a fresh Rscript; minimal-n
and MDE invariants on random specifications; 13 refusal cases; unreachable target refused; generated R script run in a
fresh Rscript reproduces minimal n and recruitment for 5 designs; NaN fallback; GUI page without a dataset.
Not yet: B-01 assumption assessment (diagnostics workspace), persistence of design settings in projects (W1.09).

## 4d. W1.09 persistence (B-08)

`core/persistence.py` + `Project.save(path, backups=, as_copy=)`: temp file in the same folder, fsync, read-back
validation (SQLite quick_check, format / version, exact counts of results, variables, typed records, searches) before
the atomic replace; failures leave the previous file byte-identical and remove the temp file. Rolling backups
(`<name>.backups/<name>.<timestamp>.sxp`, newest N kept, default 5, Settings); the one-time migration copy of an
older-format file is outside that folder and never pruned. Autosave (default every 5 minutes, Settings, 0 = off) writes
a recovery copy to the per-user recovery folder (`%LOCALAPPDATA%\StatExplore\recovery`, overridable by
`STATEXPLORE_RECOVERY_DIR`), never over the user's file and without moving the project; a save or a discard removes it;
File > Recover Unsaved Work… reopens a copy as an unsaved project (saving is the user's explicit act); the start-up
notice is non-modal (automation and the ATA seam are never blocked). Tests `tests/test_w1_09_persistence.py` (8):
write / validation / replace failures, a real truncated write caught by the validator, rotation order and the
migration copy, copy saves, the recovery cycle with a broken sidecar, and the GUI recovery path. Not yet: drafts,
recents / favorites, search and the other B-09 interface items.

## 4e. Independent audit ALPHA3-AUD1 of c195134 and corrections

Independent auditor (fresh context, separate pinned checkout `E:\sx_a3_aud1`), report
[ALPHA3_AUDIT1_REPORT.md](ALPHA3_AUDIT1_REPORT.md): D13 GO; D12, D14, audit-1 corrections GO-with-fixes; 4 P2 + 6 P3.

| Finding | Sev. | Correction | Regression test |
|---|---|---|---|
| AUD-A3-01 | P2 | Student pooled SD from within-group sums of squares (a one-observation group contributes 0; `var()` of one value is NA) | `test_aud_a3_01_*` vs SciPy nct oracle, conf 0.9 |
| AUD-A3-02 | P2 | `sx_nct_ci_safe`: if the inversion cannot resolve the CDF (|t| ≳ 1e8), the d / g / d_z interval is NA with `ci_method` "not computable …" and the t test is unaffected (also C04, exposed since W0) | `test_aud_a3_02_*` one-sample and paired at |t| ~ 1e11 |
| AUD-A3-03 | P2 | `verify_stored` returns the record re-derived now (identical facts, CURRENT registry descriptions): an edited status / method / limitation claim never reaches display or export | `test_aud_a3_03_*` (forged status + export; tampered CI bounds refused) |
| AUD-A3-04 | P2 | Console import reads R's one-column CSV with `skip_blank_lines=False` and refuses a row-count mismatch with R's own count (W0-D12 class) | `test_aud_a3_04_05_*` with a CSV written by Rscript |
| AUD-A3-05 | P3 | Console import carries the stored typed records; the pre-import snapshot uses `save(as_copy=True)` | same test |
| AUD-A3-06 | P3 | An unreadable typed cell keeps its schema column on save | `test_aud_a3_06_*` |
| AUD-A3-07 | P3 | t-test builders stop with "Not estimable: the t statistic is not finite" (typed nonestimable) | `test_aud_a3_07_*` |
| AUD-A3-08 | P3 | Bundle manifest `columns` = the data file's real header (incl. `sx_row` / `sx_split`) | `test_aud_a3_08_*` |
| AUD-A3-09 | P3 | Gaps closed: datetime one-column missing value (mutant M1), whole-number int options and numpy scalars (M2), CI-bound tampering (M3), worker-input oracle from the input list | `test_aud_a3_09_*`, `test_aud_a3_03_*tampered*`, D12 test rewritten |
| AUD-A3-10 | P3 | A registry refusal withdraws code export entirely (no `recorded_code_not_runnable.R`); the Code dialog still SHOWS / copies the recorded script (the historical record on screen), its Save bundle is disabled | `test_aud_a3_10_*` |

Red on c195134: 10 failed, 1 passed (the CI-tamper guard already held there; it pins mutant M3) —
`E:\sx_a3_work\logs\red_auda3_on_c195134.txt`. Green: 81 passed, 6 design skips (audit + contracts files).

## 4f. W1.02 ANOVA family (C05, C06, C09, C10)

C05 one-way ANOVA: columns `eta2`, `omega2`, `SS_effect`, `SS_total` added to the ANOVA table — eta² = SS_effect /
SS_total and omega² = (SS_effect − df1·MSE) / (SS_total + MSE), untruncated. (A first version added a separate table;
the accepted adapter's candidate pilot failed ATA-003 on its frozen table inventory although all 49 numbers passed —
`E:\sx_a3_work\logs\cand_2ec00c2.txt` — so the values moved into the existing table.) C17 partial correlation:
Fisher-z interval only when n − 3 − k > 0 and |r| < 1, otherwise no interval with the reason (was NaN). C06 Welch ANOVA: "Pairwise Welch t-tests"
on the original groups (no pooled variance), adjustment option Holm (default) / Bonferroni / BH / none (Tukey not
offered: it assumes a common variance), raw and adjusted p, log10 p, per-comparison CIs labelled unadjusted. C09
repeated / mixed ANOVA: "Within-subject tests: uncorrected, Greenhouse-Geisser, Huynh-Feldt" table (F, df, uncorrected
p, ε and corrected df / p; the ANOVA table keeps GG as the default; HF ε reported as estimated, car caps it at 1 for
the p). C10 pairwise emmeans tables: notes state the p adjustment and, separately, the interval adjustment emmeans
actually applied ("simultaneous, …" or "unadjusted"). Tests `tests/test_w1_02_anova.py` (10) vs statsmodels anova_lm,
SciPy Welch t + statsmodels multipletests, and an own numpy RM-ANOVA with GG / HF ε. Not yet: typed records / registry
configurations for C05–C12, ANCOVA slope-model reporting beyond the inherited table, Type I / II options.

C12 hierarchical regression: `partial_R2` = (RSS_previous − RSS_step) / RSS_previous and `log10_p_change` columns; notes label f² as INCREMENTAL f² of the added block (global only for step 1) and partial R² as distinct from ΔR². Test: step 2 of Score_MAR ~ Stress, then z = (Age − 50) / 10 on SX001 equals all PF018 nested keys (n 257, full / reduced R², ΔR², F, p, df, partial R², f²) within PF018's tolerance.

C15 / C16 pairwise correlation: `p_method` column records the p route actually used (Pearson t on n − 2 df; Spearman exact AS 89 for n ≤ 1290 without ties, Edgeworth above, asymptotic t with average ranks when tied); |r| = 1 (up to 1e-12) gives a warning and no interval. Tests vs SciPy pearsonr / spearmanr and the tie-corrected t.

C18 Kendall tau-b (the W1.03 item not done on its branch): a third method of the two-variable correlation only (`METHOD_PAIR`; partial / matrix keep Pearson / Spearman): `cor.test(method = "kendall")`, exact permutation p without ties for n < 50, otherwise asymptotic normal with tie-corrected variance and no continuity correction (A-02), labelled in `p_method`; no interval. Tests: PF023 kendall.1 / .2 (tied, asymptotic) within PF023's tolerance and vs SciPy `kendalltau(variant = 'b')`; untied exact vs SciPy exact.

## 4g. Accepted adapter on the Alpha.3 source; W1.08 B-04 sample flow

**Adapter revalidation (authorization §4):** candidate-source pilot of the accepted adapter 0.3.3 / ATA-CONTRACT-1.3
(A1 statistical + A3 real Qt pages offscreen, real R, pinned checkouts): on `2ec00c2` ATA-003 failed its frozen table
inventory (new one-way effect-size table; all 49 numbers passed) → corrected in `5d85685`; on `5d85685` all 8 cases
CONTRACT_PASS + GUI_PASS and ATA-R01 REFUSAL_PASS (`E:\sx_a3_work\logs\cand_5d85685.txt`, evidence
`E:\sx_a3_work\runs\cand_5d85685\…zip`; exit code 2 is the controller's design: a pilot never claims a gate).

**B-04:** `core.missing.sample_flow` — imported rows, then mutually exclusive SEQUENTIAL exclusions (each filter, the
holdout, each analysis variable's missing values in analysis order; user-missing codes count as missing), realized
rows, participants beside rows when an ID variable is part of the analysis, per-variable (overlapping) counts, and the
1-based row positions. Every ordinary result stores `values.sample_flow` (no new table — accepted inventories) with the
SHA-256 of the row positions instead of the positions (exact membership verifiable without storing identifiers).
Tests `tests/test_w1_08_missing.py` vs pandas masks. The result view shows the flow as a one-line "Sample:" note (only when it describes n used; participant-level and pairwise analyses are left out rather than contradicted). Not yet: comparison of sample identities across results (B-03).

**B-06 (partial):** the Code dialog (every result's code view, the Research Design script) now has R syntax highlighting and "Save as .R…" for the view shown, beside Find (Ctrl+F), Copy and the reproducibility bundle. The five named views (educational, exact, visualization, sensitivity, research design) are not all present yet: exact + educational per result, research design in its workspace. Test in `tests/test_w1_08_missing.py`.

## 4h. W1.03 categorical, rank, equivalence and noninferiority (C19–C22, C25–C26, C28–C39)

Implemented on `dev/alpha3-w103` by a separate implementation agent (own worktree), merged here; full report
[W1_03_REPORT.md](W1_03_REPORT.md). New modules `analysis/margin.py` (C38 `equivalence_tost`, C39 `noninferiority`:
raw-unit margins, one-sample / paired / Welch designs as an explicit option, strict decisions with a boundary state),
`analysis/categorical.py` (C19 `prop_one`, C20 `prop_two`, C21 `binom_exact`, C22 `gof_chisq`, C25 `mcnemar`,
C26 `cochran_q`), `analysis/rank.py` (C28–C37 sign, signed-rank, Mann–Whitney, Kruskal–Wallis, Friedman, KS, Dunn,
pairwise Wilcoxon), `analysis/inference_r.py`; framework additions `AnalysisSpec.constant_ok` and a `text` option
kind. Verified against PF005 (all 9 cases), PF027, PF037, PF022, PF002, PF011, PF012, PF023 keys at their tolerances
plus SciPy / statsmodels / brute-force enumeration; forced exact requests that cannot be honoured are refused, never
switched. Red on base `b522866`: 119 failed, 3 passed (fixture-hash tests); green 123; on the integrated branch the
combined Alpha.3 suites pass (239 + 143). Not done: C18 Kendall tau-b; rank-effect / paired RD / matched OR /
Hodges–Lehmann intervals (typed unavailable); one-sided and tied exact KS; aggregated count input; typed adapters for
the new keys. Existing-code observations reported by the agent (not yet acted on): the inherited validator refuses any
constant variable (t_paired cannot run data with a constant column), GUI slot lists hide constant variables,
`_rank_ordinal` ranks each ordinal variable on its own categories, 4-decimal spin boxes limit margin entry. Acted on: C04 paired t now accepts a constant first or second measurement (`constant_ok`; constant DIFFERENCES stay nonestimable) — `test_paired_with_a_constant_measurement_runs`.

## 4i. W1.09 B-09 interface (partial)

Analysis Builder: a search box above the analysis tree filters by label, description, family, key and a few synonyms
("nonparametric" → rank tests, "count" / "rate" → count GLMs, "robust", "power", "equivalence" …), hiding empty
families; tooltips show each analysis's description. The ATA GUI seam's tree navigation is unchanged. Test
`test_analysis_search_filters_the_tree`. Not yet: favorites, recents, drafts, keyboard help, collapsible navigation.

## 4j. Development build (not a release)

Frozen portable + Setup built from a pinned Windows-git checkout of `a3ad698` (`E:\sx_a3_build\dist`; `_build.json`
commit a3ad698…, clean = true, src_digest 1d0ea382…; version string still 1.4.0-alpha.2 because no Alpha.3 version is
claimed). SciPy is bundled (48 MB; used by the Research Design engine). `StatExplore.exe --selftest --full` on the
frozen build: OK, including the new Poisson, NB2, HC3, bootstrap, Mann–Whitney, TOST and research-design checks
(`E:\sx_a3_work\logs\selftest_frozen_a3ad698_report.txt`). Not a candidate: no kit, no performance / stress
qualification, no ATA expansion yet.

## 4k. Independent audits ALPHA3-AUD2 (17825a3) and ALPHA3-AUD3 (f7f433b) and corrections

Reports: [ALPHA3_AUDIT2_REPORT.md](ALPHA3_AUDIT2_REPORT.md) (AUD-A3 corrections GO-with-fixes; C43–C46 NO-GO on
AUD2-01; C13 GO; C14 / registry GO-with-fixes) and [ALPHA3_AUDIT3_REPORT.md](ALPHA3_AUDIT3_REPORT.md) (W1.03: margin
and rank GO-with-fixes, categorical / framework / registry GO, tests GO-with-fixes; 25 of 26 mutants caught).

| Finding | Sev. | Correction |
|---|---|---|
| AUD2-01 | P1 | GLM control = PF009's declared control (epsilon 1e-11, maxit 200); explicit QR rank check (tol 1e-7) before fitting; NB2 with MASS's default control. Quasi-Poisson / Gamma inference uses phi = Pearson X² / df on the final fit (`summary(dispersion =)`), not the last IRLS iteration's working weights. The statsmodels comparison tolerance for Gamma is derived from the declared stop (linear convergence: rel 2e-6; PF009's archived 1e-6 still met), 1e-7 for the canonical links. |
| AUD2-02 | P2 | Count models refuse a factor level / factor cell with only zero counts (infinite coefficient), naming the variable and level. |
| AUD2-03 | P2 | Quasi-Poisson / Gamma refuse zero residual df and an exact fit (Pearson dispersion 0). |
| AUD2-04 | P2 | NB2 boundary decided by the likelihood gain over the Poisson fit of the same data (and theta > 1e6 or no finite SE): refused with the reason; no likelihood numbers from the cancelling region. |
| AUD2-05 | P2 | Hedges' J undefined at df ≤ 1: g and its interval are not reported (was g = 0). |
| AUD2-06 | P3 | t-tests refuse means / test values beyond 1e150 in magnitude (squares overflow). |
| AUD2-07 | P3 | A registry-withdrawn code operation also withholds the xlsx code sheet and the docx R-code section. |
| AUD2-08 | P3 | Tests: direct GLM log10 p at underflow, prediction labels, bootstrap draws regenerated in a separate Rscript (catches pooled resampling), strict z0 and the BCa refusal via frozen manifests. |
| AUD2-09 | P3 | Registry: GLM `prediction` operation, per-family estimator wording, C43 / C44 limitations, C14 design and limitations, C13 contrast orientation. |
| AUD2-10 | P3 | Failed results show variable names, not internal aliases. |
| AUD2-11 | P3 | Robust contrasts omitted for interaction models are stated in the notes; bootstrap constants use the bootstrap's own message. |
| AUD2-12 | P3 | Bootstrap work bound B × n ≤ 2e8 refused before R; draw indices documented as exactly reproducible from the seed (not stored). |
| AUD3-01 | P2 | Ordinal one-sample sign test: the reference value is mapped to the same category-position scale as the data. |
| AUD3-02 | P2 | `Option.decimals`: 10 for raw-unit margins and reference values (was 4 for every float). |
| AUD3-03 | P3 | Text options refuse control characters (NUL broke R; others broke DOCX). |
| AUD3-04 | P3 | `Option.extra_slots`: the McNemar / Cochran event may be a category seen only at a later measurement. |
| AUD3-05 | P3 | Rank analyses with ordinal variables add an "Ordinal category positions" table (code → position). |
| AUD3-06 | P3 | The NI direction has no default (must be stated); missing spec timestamp and CI-vs-margin plot recorded as registry limitations. |
| AUD3-07 | P3 | Registry roles: signed-rank / paired pairwise families say "ordinal refused"; C28 states the ordinal mapping. |
| AUD3-08 | P3 | Tests: auto exact threshold (n 49 exact / 50 asymptotic), ordinal sign test, margin precision. |

Tests `tests/test_alpha3_audit2_3.py` (25). Red on f7f433b: 18 failed, 7 passed — the 7 are mutant guards for behaviour
that was already right (direct log p, labels, regenerated draws, strict z0, exact threshold); log
`E:\sx_a3_work\logs\red_aud23_on_f7f433b.txt` (+ the large-count case re-run red after it was made to reproduce
the audited configuration). Green: all affected suites (260 + 126 passed).

## 4l. Independent audits ALPHA3-AUD4A / AUD4B (ebf977c) and corrections

[ALPHA3_AUDIT4A_REPORT.md](ALPHA3_AUDIT4A_REPORT.md): corrective re-audit of AUD2 / AUD3 — 16 of 20 closed, GO-with-fixes.
[ALPHA3_AUDIT4B_REPORT.md](ALPHA3_AUDIT4B_REPORT.md): first audit of W1.07 (GO-with-fixes), W1.09 persistence (**NO-GO**,
4 P2), W1.02 enhancements and B-04 / B-06 / B-09 (GO-with-fixes).

| Finding | Sev. | Correction |
|---|---|---|
| AUD4A-01 | P2 | Zero-count cells are checked only for the factor terms in the model (`terms()` labels): an empty A × B cell is fine without A:B. |
| AUD4A-02 / -10 | P2 / P3 | NB2 boundary = no finite SE of theta or no likelihood gain over Poisson (> 1e-6); no theta threshold; the message prints no (impossible) gain value. |
| AUD4A-03 | P3 | Leave-one-out means in O(n) (`(sum − x_i) / (n − 1)`); the B × n bound now bounds the work. |
| AUD4A-04 | P3 | Text-coded ordinal + numeric reference → typed refusal, not a ValueError. |
| AUD4A-05 | P3 | Gamma claim corrected: coefficients are R's native IRLS solution at PF009's control (PF009 tolerance met); the statsmodels comparison tolerance (2e-6) is documented as dataset-specific, not a general accuracy claim. |
| AUD4A-06 | P2 | Rank tests rank only the analysed variables; a (labelled) ordinal grouping variable keeps its labels. |
| AUD4A-07 | P3 | NB2 with SE(theta) > theta adds a typed "weakly identified" check message. |
| AUD4A-08 | P3 | A reduced model that fails to refit gives that term-test row status "not computable: …"; the analysis is kept. |
| AUD4A-09 | P3 | Explicit QR rank check removed (R's own fit at 1e-11 detects exact aliasing); prediction SE from the fit's QR factor (no `solve()`), so ill-conditioned uncentred designs are fitted and predicted. |
| AUD2-09 / AUD3-03 residuals | P3 | Gamma sample policy without exposure; C44 boundary wording; U+FFFE / U+FFFF / surrogates refused. |
| AUD4B-01 | P2 | Cluster counts are whole clusters per arm (two groups, ANOVA groups); the R script computes the same. |
| AUD4B-02 | P3 | No "previous n" row below the smallest valid n; the label says "previous feasible n". |
| AUD4B-03 | P3 | Minimal n by galloping + bisection with the preceding-n minimality check (power is non-decreasing in n for every declared model); tests 26 s → 3 s. |
| AUD4B-04 | P3 | An MDE that cannot be found no longer discards the result; an ANOVA planned n must be a multiple of k. |
| AUD4B-05 | P3 | The R script keeps the sign of a one-sided negative MDE. |
| AUD4B-06 | P2 | SQLite read-only URIs percent-encoded (`#`, `%`, spaces, UNC) for save validation and open. |
| AUD4B-07 | P2 | The recovery sidecar records the original file's format version; a recovered old-format project still gets its one-time migration backup. |
| AUD4B-08 | P2 | Recovery copies are keyed per path AND session; another session can neither overwrite nor delete them. |
| AUD4B-09 | P2 | Backup copy before the replace, pruning only after success; a failed replace removes its own copy, so history is unchanged. |
| AUD4B-10 | P3 | Read-back validation also checks the data blob (parquet metadata row count), artifacts and change log. |
| AUD4B-11 | P3 | Damaged sidecars / recovery copies are skipped or reported, never fatal. |
| AUD4B-12 | P3 | The recovery copy is kept until the recovered work is saved or autosaved; stale own temp files (> 1 day) cleaned; an unwritable backup folder never blocks a save (concurrent saves: not changed). |
| AUD4B-13 | P2 | Spearman `p_method`: exact (AS 89 enumeration) only for n ≤ 9, Edgeworth for 10–1289, asymptotic t from 1290 (R's actual behaviour); test checks n = 7 against full enumeration. |
| AUD4B-14 | P3 | The HF note says car's ε (Lecoutre-corrected with between-subject factors). |
| AUD4B-15 | P3 | The backward-compat check also requires the same number of tables. |
| AUD4B-16 | P2 | Pairwise-deletion analyses (`cor_matrix`) store the flow with `applies = false`; no "Sample:" line. |
| AUD4B-17 / -18 | P3 | Highlighter scans strings (with escapes) before comments; "Save as .R" reports write errors; the Research Design code view is a single plain "Research design script (base R)" view. |
| AUD4B-19 | P3 | Analysis search matches word prefixes ("sign" no longer matches "design"); "power" points to the Research Design page. |

Red on ebf977c: 27 failed, 7 passed (guards for behaviour already right there) — `E:\sx_a3_work\logs\red_aud4_on_ebf977c.txt`.
Green: all affected suites (224 + 167 + 56 + 58 passed).

## 4m. Independent audit ALPHA3-AUD5 (f8ea89d) and corrections

[ALPHA3_AUDIT5_REPORT.md](ALPHA3_AUDIT5_REPORT.md): overall GO-with-fixes; persistence NO-GO → GO-with-fixes (AUD4B-06..09
closed under real fault injection incl. UNC and two-session GUI runs); 26 of 33 prior items closed, 7 partial; new 2 P2 +
6 P3.

| Finding | Sev. | Correction |
|---|---|---|
| AUD5-01 | P2 | Infinite count-model estimates are detected EXACTLY before R: a linear program (SciPy HiGHS) for a recession direction (X d = 0 on positive counts, X d ≤ 0 on zeros, strict somewhere) on a design with R's column space (`glm.infinite_estimates`); the zero-sum heuristic (necessary, not sufficient) is removed. |
| AUD5-02 | P3 | The reduced-NB2-boundary term-test row is a well-formed row (the status text was a stray column). |
| AUD5-03 | P3 | Two-proportion power is not monotone in n: its minimal n is an exhaustive vectorized scan (PF007's rule); other designs keep galloping + bisection with the preceding-n check; docstrings corrected; the R script reports an unavailable MDE instead of stopping. |
| AUD5-04 | P2 | Backup copies are written to a hidden `.partial` name and renamed only when complete; a failed copy is removed and never counted or pruned against. |
| AUD5-05 / -08 | P3 | Recovery sidecar values are validated (malformed `loaded_version` / `original` → safe defaults); the running session's own copies are never offered. |
| AUD5-06 | P3 | Spearman: Edgeworth up to and including n = 1290, t from 1291 (R's `pspearman`). |
| AUD5-07 | P3 | Non-convergence on an ill-conditioned design (QR condition number > 1e12) says so and suggests centring. |
| AUD4A-07 residual | P3 | A theta iteration limit in the main NB2 fit adds a typed "weakly identified" message. |
| AUD4B-10 residual | P3 | Read-back validation decodes the whole data table and parses every stored result / variable / change JSON row. |
| AUD4B-17 residual | P3 | Highlighter: backticked names and strings continuing over lines (block state). |
| AUD4B-19 residual | P3 | Search ignores one-letter words, maps "t test" to the t-tests, and Spearman / Kendall / Pearson find every correlation analysis. |

Red on f8ea89d: all 7 AUD5 tests fail; green: affected suites 150 + 224 + 130 passed (`E:\sx_a3_work\logs\red_aud5_on_f8ea89d.txt`).

## 4n. Verification on aec482a

Accepted adapter candidate-source pilot: 8 / 8 CONTRACT_PASS + GUI_PASS, ATA-R01 REFUSAL_PASS
(`E:\sx_a3_work\logs\cand_aec482a.txt`). Development build from a pinned clean checkout (`_build.json` commit
aec482a…, clean = true; `E:\sx_a3_build2\dist`): `StatExplore.exe --selftest --full` OK
(`E:\sx_a3_work\logs\selftest_frozen_aec482a_report.txt`). Cumulative full regression (59 files): 1 430 passed, 241 skipped, 1 failed — the failure a 1 800 s Rscript timeout of `test_v140a1::test_review_bootstrap_on_100k_rows_keeps_row_100000` under concurrent load; isolated re-run on the same checkout: passed in 1 608 s.

## 4o. Independent audit ALPHA3-AUD6 (aec482a) and corrections

[ALPHA3_AUDIT6_REPORT.md](ALPHA3_AUDIT6_REPORT.md): GO-with-fixes; 13 of 14 closed, AUD5-08 partial. The exact LP check
(AUD5-01) agreed with three independent existence oracles on 960 random designs (0 false refusals, 0 false
acceptances); two-proportion minimal n matched an exhaustive oracle on 4 020 specifications; the other designs were
monotone on 450 adversarial specifications.

| Finding | Sev. | Correction |
|---|---|---|
| AUD6-01 | P2 | The one-time migration backup is written under a hidden temporary name and renamed only when complete (pre-existing; same class as AUD5-04). |
| AUD6-02 | P3 | The LP runs only in `run_analysis` (worker) via the new `AnalysisSpec.preflight`, not in the GUI's pre-run validation; distinct design rows only; HiGHS time limit 20 s (unsolved → R's own fit decides, as before); repeated validation reuses the result. |
| AUD6-03 | P3 | The theta iteration-limit message is one line and mentions the Poisson limit only for large theta. |
| AUD6-04 | P3 | The refusal no longer states a count (an LP vertex need not show every separated row). |
| AUD6-05 | P3 | The LP is skipped for invalid counts / exposures, so R's designed "Invalid outcome / exposure" message appears. |
| AUD6-06 | P3 | A sidecar without a usable `loaded_version` takes the version from the original file, so the migration backup is still made. |
| AUD6-07 | P3 | One-letter queries ("η²", "F") keep their words when nothing longer is typed. |
| AUD5-08 remainder | P3 | Recovery copies of a still-running StatExplore process (pid in the sidecar) are not offered. |
| AUD6-08 | P3 | Tests for the surviving mutants: two-way vs full with one empty 3-way cell, quasi-Poisson check, worker-only LP, the messages above. |

Red on aec482a: 5 failed, 1 passed (the two-way mutant guard, already right there) — `E:\sx_a3_work\logs\red_aud6_on_aec482a.txt`.
Green: affected suites 98 + 224 + 165 passed.

## 4p. Independent audit ALPHA3-AUD7 (767b77e) and corrections

[ALPHA3_AUDIT7_REPORT.md](ALPHA3_AUDIT7_REPORT.md): **NO-GO** on AUD7-01 (P1, introduced by the AUD6-02 correction),
otherwise GO-with-fixes; 6 of 9 closed, 2 partial, 1 closed with that regression.

| Finding | Sev. | Correction |
|---|---|---|
| AUD7-01 | P1 | The LP verdict cache (keyed on the dataset object and change counts) is removed: after undo + another edit it reused a stale verdict and ran an infinite-MLE Poisson model with status OK, or refused a finite one. The LP now runs once per run in the worker, so the cache had no purpose. |
| AUD7-02 | P3 | Recovery copies whose pid belongs to a running process are no longer hidden (pid reuse could hide a crashed session's copy): they are offered with a "possibly in use by another window" label and can be opened or kept but never deleted from the dialog; malformed / oversized pids never raise. |
| AUD7-03 | P3 | η / ω queries: synonyms ("η²", "eta", "ω²") map to the ANOVA effect-size analyses. |
| AUD7-04 / AUD6-08 | P3 | Tests: the auditor's exact undo sequence, pid handling and the live-copy rule, η search; new GUI tests close their main window only after its R warm-up (a closed window's late warm-up callbacks were charged to the next test). |

Red on 767b77e: the 3 AUD7 tests fail; green: affected suites 79 + 224 + 165 passed. The AUD7 corrections have NOT yet
been through an independent re-audit (next checkpoint).

## 4q. Independent audit ALPHA3-AUD8 (7b28de4) and corrections

[ALPHA3_AUDIT8_REPORT.md](ALPHA3_AUDIT8_REPORT.md): **GO-with-fixes**. AUD7-01 (P1) is CLOSED: 15 / 15 edit sequences
(measure and filter swaps, Poisson / quasi-Poisson / NB2, real R, two oracles) pass on 7b28de4 and fail on 767b77e. AUD7-02
and AUD7-03 are closed; AUD7-04 and the AUD5-08 remainder are partial. No P0–P2 open; 4 new P3.

| Finding | Sev. | Correction |
|---|---|---|
| AUD8-01 | P3 | Opening another live window's recovery copy no longer adopts it: this window's later save or autosave cannot delete it. |
| AUD8-02 | P3 | The start-up notice appears only for copies of sessions that are not running, not for another open window's work. |
| AUD8-03 | P3 | One tokenizer for the query and the analysis text; "ω", "omega", "eta squared", "partial η²", "η2" / "eta2" / "eta²", "χ²" / "chi²" and "effect size" now find the expected analyses. |
| AUD8-04 | P3 | Tests: the filter-swap sequence (kills mutant M03 on 4 of 4; `test_aud7_01` alone did not), exact result sets for every η / ω / χ² spelling (fail on 7b28de4), the sidecar pid, and the live copy surviving recover + autosave + save. |

Red on 7b28de4: 11 of the 19 new tests fail (live copy, search spellings); the 8 filter-swap / pid tests pass there by
design and fail on the auditor's M03 mutant. Green: affected suites 186 passed; GUI suites 15 passed / 1 skipped.

## 4r. Agent branches a3/stats and a3/ui, audits AUD9–AUD20, integration (2026-12-01 / 02)

Two implementation branches, each with its own chain of independent audits (fresh-context auditor, separate pinned
checkout, independent oracles, mutants); reports `ALPHA3_AUDIT9..20_REPORT.md`, branch reports `W1_02_06_REPORT.md`
(a3/stats) and `W1_08_09_REPORT.md` (a3/ui).

| Branch | Scope | Audit chain | Final |
|---|---|---|---|
| a3/stats (tip c3baae1) | W1.02 rest (typed records C05–C12, C07 Type I/II, C08, C11 PI/CI, C15/C16, C40–C42), W1.06 effect-size library (`core/effects.py`), `core/typed_adapters.py`, B-01 assumption assessment (`core/assessment.py`), typed-record schema 0.8 with an explicit reader per older schema | AUD10, 12, 13, 15, 16, 18 | AUD18 HOLD (minor: AUD18-01/02 test strength) → corrected in 7f1ba06 / ddf35a5: genuine af23913 / a82cda5 fixtures, per-kind layout fingerprints, exact Mauchly labels; 6 red on af23913, all 8 target mutants killed |
| a3/ui (tip 491a70b) | B-03 comparisons, B-05 teaching levels / key facts, B-06 code views, B-07 integrated plots with drawn-coordinate verification, B-09 favourites / recents / drafts, spreadsheet-safe exports | AUD9, 11, 14, 17, 19, 20 | AUD20 GO-with-fixes (3 P3) → corrected in 77ee814 / 4a8e529 (interval-withholding threshold 1e10 measured against centred refits, stored per fit; held-at label rule; 12 surviving mutants killed); verified by the integrator (red 7 on ea74df6, mutant logs) and to be covered by the final cumulative audit |

Integration branch `a3/integ2` (dev/alpha3 7d4353e + a3/ui + a3/stats, no conflicts), fast-forwarded into dev/alpha3:
full suite, 87 files in 8 groups, **1896 passed, 241 skipped, 0 failed** (logs `E:\sx_a3_work\logs\full_integ2_g*.txt`).
The 100k-row bootstrap replay test needs ~1700 s of its 1800 s limit: run it on a quiet machine.

## 4s. ATA expansion, audit AUD21 and corrections (2026-12-02)

Branch `a3/ata` (tip 8ef1c13, 17 commits on 88af0d5), fast-forwarded into dev/alpha3. Plan `docs/w1/ATA_EXPANSION_PLAN.md`,
report `docs/w1/ATA_EXPANSION_REPORT.md`.

- Contract revisions (additive; 1.3 frozen and replayed unchanged): 1.4 (cases ATA-101..114, 517 checks), 1.4.1
  (typed-record checks ATA-108/109), 1.4.2 (147 GLM checks, superseded), 1.4.3 (GLM tolerance derived from the measured
  convergence spread of the declared control, ×10). Adapter 0.4.3. Pilot: 24 / 24 pass (CONTRACT_PASS + GUI_PASS, R01 /
  R02 REFUSAL_PASS), 717 / 717 new checks, STRICT CONSISTENT, 55 / 55 anchors; all older archives (back to 0.3.1) replay
  with their original verdicts.
- Application defects found by the expansion and corrected: F-01 count GLM with exposure crashed (KeyError
  'transformed'), plus systemic hardening — `TypedRecordDefect` fails closed and is shown as a program defect, never a
  silent missing slot; F-02 emmeans messages now shown in table notes (marginal means, Teaching Studio, slopes, plot
  cell means); F-03 double HTML escaping; typed adapters for robust SE and bootstrap (W1.01 gap); typed schema 0.9 with
  a genuine 0.8 fixture; Windows error-dialog suppression in the adapter.
- F-04 (GLM declared-control precision): accepted precision of the declared control (epsilon 1e-11, maxit 200; integrator
  decision, owner informed; alternative is an extra IRLS polishing iteration). The application uses ≤ 10 % of any bound;
  ×10 bound mutants fail.
- Independent audit ALPHA3-AUD21 of a893f9b: GO-with-fixes (four P3) → AUD21-01 / 02 corrected in 68f8cba, AUD21-03..05
  corrected in 9ea0d01 / 2aa4438 / 8aef777 (`docs/w1/ALPHA3_AUDIT21_REPORT.md`). Rounds 3–4 (contract 1.4.2 / 1.4.3) are
  integrator-verified and covered by the final cumulative audit.
- Full suite on 8ef1c13, 88 files in 8 groups: **1948 passed, 241 skipped, 0 failed** (logs
  `E:\sx_a3_work\logs\full_ata_g*.txt`; the 100k-row test passed within the run).

## 4t. W1.10 qualification, final cumulative audit AUD22, corrective re-audit AUD23 (2026-12-02)

Branch `a3/qual` (fast-forwarded into dev/alpha3). Evidence: `docs/v1.4.0-alpha.3/` (evidence report, defect register,
traceability, W1 stop report), release notes `docs/RELEASE_NOTES_v1.4.0-alpha.3.md`.

- First candidate fc01c93: full suite 1948 / 241 / 0, frozen self-test OK, adapter suite 268 (no skips), frozen ATA
  pilot STRICT CONSISTENT, kit 185 / 185, provenance 7 / 7. Test-tool defects QUAL-01..03 corrected.
- ALPHA3-AUD22 (final cumulative, 07d7365): GO-with-fixes, no P0–P2, six P3 (AUD22-01 cond_max allow-list, -02 sample-flow
  row list vectorized — cause of the A4 slowdowns, -03 test strength / ok interval needs both limits, -04 Welch η²
  one-sided note, -05 ATA kit rebuilt, -06 R uninstall log with the builder's identity excluded + build privacy check).
  Closed 15 pending rows. Report `docs/w1/ALPHA3_AUDIT22_REPORT.md`.
- Build commit **8a31a62**: full suite 89 files **1981 passed, 241 skipped, 0 failed**; frozen self-test OK; adapter
  0.4.5 (QUAL-04: a QA build may omit exactly R/unins000.dat/.exe), adapter suite 273 OK; frozen ATA pilot 24 / 24 STRICT
  CONSISTENT; kit 185 / 185; stress 0 orphans; provenance PASS.
- ALPHA3-AUD23 (corrective re-audit, 0df3c50): GO-with-fixes, no P0–P2; closed AUD21-04, AUD22-01..06, QUAL-04. Five new
  P3 (AUD23-01 redaction placeholder broke 23 historical JUnit files and 3 v1.3.4 hashes; -02 privacy_check misses
  escaped / compressed / UTF-16-BE forms and --release-only bypass; -03 test gaps; -04 user-profile paths in two pinned
  binaries; -05 A4 column not measured on a pinned tree) — none blocks the pre-release; -01 / -02 before the acceptance
  build. Report `docs/w1/ALPHA3_AUDIT23_REPORT.md`.
- Incident: the shared `r/library` was emptied when a temporary worktree was removed with its junction still inside it;
  restored from the 8a31a62 portable rlib (same lock), R tests green again. Lesson recorded.
- Published as GitHub pre-release v1.4.0-alpha.3 (tag on 8a31a62).

## 5. Group status (W1)

| Group | Status |
|---|---|
| W1.01 registry / typed records | IMPLEMENTED; typed records for all adapters, schema 0.9 with explicit older-schema readers |
| W1.02 existing methods | IMPLEMENTED (C01–C12, C15–C18, C40–C42) |
| W1.03 / W1.04 / W1.05 | IMPLEMENTED and audited |
| W1.06 effect-size library | IMPLEMENTED; 13 effect CIs typed unavailable pending owner decision AUD10-06 |
| W1.07 Research Design + B-01 | IMPLEMENTED |
| W1.08 B-03 / B-04 / B-05 / B-06 / B-07 | IMPLEMENTED |
| W1.09 persistence / interface | IMPLEMENTED (B-08, B-09) |
| ATA expansion (contract revision) | IMPLEMENTED (ATA-CONTRACT-1.4.3, adapter 0.4.3, AUD21 corrected) |
| W1.10 combined qualification | INTERNALLY QUALIFIED (build 8a31a62; AUD22 + AUD23 GO-with-fixes, P3 only); external verification and owner acceptance open |

Owner decisions open: AUD10-06 (eta² CI display, needs an ATA frozen-table revision), AUD10-07 (PI assumptions labelled
only), CSV / clipboard apostrophe prefix default-on, alphabetical order of text time levels, AUD19-04 centred /
orthogonal polynomial time (raw quadratic calendar-year fits are ~1.5 % off in the quadratic coefficient; intervals
are withheld above the measured conditioning threshold instead). To ratify: QUAL-04 (adapter may accept a QA build without the R
uninstall log). Integrator decisions reported to the owner: F-04 accepted
GLM precision (alternative: extra IRLS polishing iteration); AUD21-02 neutral refusal note in both states.

## 6. Audit log

| Date | Scope | Reviewer | Outcome |
|---|---|---|---|
| 2026-12-01 | D12–D14 + audit-1 corrections | implementation (self) | red/green as above; independent re-audit requested |
| 2026-12-01 | c195134 (D12–D14, audit-1 corrections) | independent auditor ALPHA3-AUD1 | D13 GO; D12 / D14 / audit-1 GO-with-fixes (4 P2, 6 P3) → corrected (4e) |
| 2026-12-01 | 7b28de4 (AUD7 corrections) | independent auditor ALPHA3-AUD8 | GO-with-fixes; AUD7-01 closed; 4 P3 → corrected (4q) |
| 2026-12-01 | a3/stats, a3/ui branch chains | independent auditors ALPHA3-AUD9..AUD18 | see 4r and the reports |
| 2026-12-02 | c7d2574 (a3/ui, AUD17 corrections) | independent auditor ALPHA3-AUD19 | HOLD (AUD19-01 P2, 4 P3) → corrected |
| 2026-12-02 | ea74df6 (a3/ui, AUD19 corrections) | independent auditor ALPHA3-AUD20 | GO-with-fixes (3 P3) → corrected, integrator-verified |
| 2026-12-02 | d0b266b (merge of both branches) | full suite | 1896 passed, 241 skipped, 0 failed |
| 2026-12-02 | a893f9b (a3/ata, ATA expansion) | independent auditor ALPHA3-AUD21 | GO-with-fixes (4 P3) → corrected |
| 2026-12-02 | 8ef1c13 (a3/ata merged) | full suite | 1948 passed, 241 skipped, 0 failed |
| 2026-12-02 | fc01c93 / 07d7365 (W1.10 candidate) | independent auditor ALPHA3-AUD22 (final cumulative) | GO-with-fixes (6 P3) → corrected |
| 2026-12-02 | 8a31a62 / 0df3c50 (AUD22 corrections) | independent auditor ALPHA3-AUD23 | GO-with-fixes (5 P3, none blocking the pre-release) |
