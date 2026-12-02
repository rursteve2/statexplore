# ALPHA3-AUD17: corrective re-audit of AUD14-01..06 and the AUD14 surviving mutants

Target: `a3/ui` @ `77602ab` (corrections in `b30b1be`, tests in `189187c`, `934d6b2`, `5cf0a58`), pinned read-only at
`E:\sx_a3_aud17b` (clean working tree). Predecessor: `ddf099b549c3888b58367f0a5a68848419e45174` (ALPHA3-AUD14, pinned at
`E:\sx_a3_aud14b`). Diff `ddf099b..77602ab`: 12 files, +522 / −35 (`src/`: 10 files).

Scope:
- the corrections for AUD14-01..06 (W1_08_09_REPORT.md, section "AUD14 corrections");
- the 9 AUD14 surviving mutants (Z01, Z02, Z03, Z05, Z08, Z18, Z23, Z26, Z27), plus new mutants of the corrections;
- the focus items of the brief: participant-grouping identity (merge / split / relabel), every value the plot verifier now
  claims, the glmer / GEE band decision against B-07, spreadsheet neutralisation on every export / copy path, the
  negative-bound rule, the cosmetic fixes, regressions.

Requirements: `W1_A+B.md` (W1.08 / W1.09), the B annex (`..._Milestone_B_Implementation_Draft_rev1.md`, B-03 / B-05 / B-07),
`testing\Fable_Audit_Protocol.md`.

Auditor: independent. I did not write or change any code under review. `E:\sx_a3_aud17` was not touched. Nothing was
written to C:. No process I did not start was stopped.

Evidence is in `E:\sx_a3_work\audit17\`:
- AUD14 probes re-pointed at the pin: `test_aud14_{plots,mixed,scale,sheet}.py` → `plots14_probes.out`,
  `mixed14_probes.out`, `scale_probes.out`, `sheet_probes.out` (+ `*_run.out`);
- AUD11 / AUD9 probes re-pointed at the pin: `test_aud11_*.py`, `test_aud9_probes.py` → `*_run.out`, `facts_probes.out`,
  `mixed_probes.out`, `probes11_summary.out`;
- new AUD17 probes: `test_aud17_probes.py` → `aud17_probes.out` (+ `aud17_run*.out`);
- red run of the developer's `tests/test_alpha3_audit14.py` on the ddf099b source: `red_on_ddf099b.out`;
- mutants: `mutants17.py` → `mutants17.out` / `mutants_run.log`;
- regression: `regression.out` / `regression.xml` (`regression_files.txt`);
- runners: `pt.bat`, `pta.bat`, `pta2.bat`, `py.bat`, `red.bat`, `mut.bat`.

Scratch is in `E:\sx_tmp\aud17\`.

Oracles (none is the application's own output):
- a fresh `Rscript --vanilla` (R 4.6.2, pin library) refit of glmer and geepack with the band recomputed from
  `vcov(fit)` / `fit$geese$vbeta` (`E:\sx_tmp\aud17\band_glmer`, `band_gee`);
- the fresh lmerTest KR oracle and statsmodels oracles of the AUD14 / AUD11 probes;
- refits after edits whose partition change is known by construction (merge / split / move / relabel / swap);
- synthetic tables of known scale (`test_aud14_scale.py`);
- the raw CSV / TSV text and openpyxl / sheet XML of the exports.

## 1. Closure table (AUD14)

| Item | Verdict | Evidence |
|---|---|---|
| AUD14-01 (P2) participant grouping missing from the identity | **VERIFIED_FIXED** | `compare_mixed.py:128` now carries `groups`; `:134` adds it to the member key. lme4 and GEE sources (`aud17_probes.out` I[...]): merge (2→1), split (participant 1's t ≥ 2 → new ID), and one row moved to another participant are each flagged "participant grouping", the "as fitted" row is relabelled, `same_rows_as_fits` = False. Consistent relabel (ID → 1000 − ID) and an exchange of two IDs are NOT flagged and the refit equals the source (max \|ΔFE\| 9e-15 / 1e-15 lme4, 1e-16 / 6e-17 GEE): the fingerprint is a partition, so relabelling is correctly the same model. AUD14 controls re-run (`mixed14_probes.out`): predictor / time / coding / outcome edits still flagged; KR source still equals the fresh lmerTest oracle. Red: `test_aud14_01` fails on ddf099b. |
| AUD14-02 (P2) plot verifier | **PARTIAL → AUD17-01 (P2), AUD17-02 (P3)** | What now works (`plots14_probes.out`, `aud17_probes.out`): continuous-time x (lme4 / glmer / GEE, +1 everywhere and +0.5 at one point); categorical numeric-label x for non-reference levels and any exchange involving a numeric level; grey-trajectory rows and participants (reassigning one point to another participant is detected in all 5 kinds); held-at numeric values (9.99) and held levels changed to another existing level; factorial `factor_names` order; the band "contains the fit" test; the NOT-checked lines for band, grey time values and the observed-vs-fitted panel, the last now only for Gaussian. What does not: the reference time level's x, text-labelled time levels and quadratic time (AUD17-01); participants in models with a higher-level cluster (AUD17-01); reference-level labels and some held-at edits (AUD17-02). |
| AUD14-02(b) glmer / GEE band | **Declared (false-claim defect closed) → requirement gap AUD17-03 (P2)** | See AUD17-03. |
| AUD14-03 (P3) spreadsheet neutralisation | **VERIFIED_FIXED (hardening residue AUD17-04, P3)** | `sheet_probes.out`, `aud17_probes.out` S: headers `=1+1` / `@SUM(A1)` / `=HYPERLINK(1)` / `@x` are prefixed in table CSV, Copy tables (`tables_tsv`) and Tables… Copy; Plots CSV prefixes cell-means categories and trajectory series names (`'-trt`, `'=ctl()`); `-1`, `+2`, `-1.5e3` stay unprefixed; floats are written with `repr`, ints / numpy numbers / None / bool pass through unchanged (same type); negative numbers are never prefixed; xlsx keeps no formula cell and no `<f>`; R data CSV untouched; stored tables unchanged; project round trip identical. History / changes CSV now catch pandas-3 `str` columns (venv pandas 3.1.1; Z27 / Y24 killed). The AUD14 sheet probe still lists `+2` / `-1` as "not prefixed": that is the AUD14 expectation, superseded by the agreed numeric exemption. |
| AUD14-04 (P3) surviving mutants | **VERIFIED_FIXED** | Z01, Z02, Z03, Z05, Z08, Z18 (re-anchored), Z23, Z26, Z27 (re-anchored) all KILLED by `test_alpha3_audit14.py` (`mutants17.out`). Side effect: Z16 now survives (AUD17-05). |
| AUD14-05 (P3) negative "ratio" bound | **VERIFIED_FIXED** | `reporting.py:212`. `scale_probes.out` S14: decided "unknown", not judged. Effect on the battery: S4 / S7 / S15 (coefficient intervals bracketing both) move from "unknown" to the correct "estimate"; WRONG = [] for all 15 synthetic tables and the 3 real C42 / mblogit runs. Every shipped ratio column is `exp()` of a log-scale quantity (builders / glm / mixed), so a natural-scale ratio interval with a negative bound does not exist and the rule cannot misjudge a shipped table. Y25 / Y26 killed. |
| AUD14-06 (P3) cosmetic | **VERIFIED_FIXED (one residue in AUD17-05)** | `mixed_probes.out` / `facts_probes.out`: Gaussian comparison rows no longer print "ratio = not available"; the binary row no longer says "no interval is available" beside its OR interval; mblogit rows name the reference from the note; Mixed results print the spec level. Residue: the compare-mixed result's interpretation still reads "the interval [0.180, 0.451]" with no level (the comparison has no spec / options `conf`). Y27–Y31 killed. |
| Red evidence | **CONFIRMED** | `tests/test_alpha3_audit14.py` on the ddf099b source: 12 failed, 7 passed (`red_on_ddf099b.out`), exactly as the developer reports; the 7 passing are mutant killers. 19 / 19 pass on 77602ab. |

## 2. New findings

### AUD17-01 (P2, CONFIRMED): x positions are still claimed without being checked for the reference time level and text-labelled levels, and are neither checked nor declared for quadratic time; grey participants in clustered models are neither checked nor declared
Requirement: W1.08 "Validate actual coordinates … from native fit"; B-07; the correction's own rule ("checks every drawn value, or declares it; it never claims more").

**Where.** `analysis/plots.py`
- `:609-642` `_check_x`. Categorical time: a row with no time dummy is bucketed as `"(reference)"` and never compared with a value (`:630-633`); non-numeric labels skip the value check (`:635` `except ValueError: pass`), leaving only the one-to-one test. Quadratic time: `:617-618` returns False because the design has `poly(sx_time, 2, raw = TRUE)1` and no `sx_time` column; `:581-583` then drops "x positions" from the claim but adds no NOT-checked line.
- `:694` `if ident.get("groups") and not spec.get("cluster")`: participants are skipped for clustered models; nothing is declared.

**Reproduction** (`test_aud17_probes.py`, `aud17_probes.out`; window text from a real `PlotsDialog`).
1. Categorical numeric time 0..4 (lme4) / 0..3 (glmer, binary GEE): window says "(fit, x positions, series labels, held-at values)". Moving every reference-level (t = 0) point to x + 10, or + 0.5: **NOT DETECTED** in all three kinds. (Exchanging levels 1 and 2, or 0 and 1, is detected.)
2. Text time `pre / mid / post` (lme4): x = 1, 2, 3 by level order. Exchanging the x of `post` and `pre` consistently, or of the reference `mid` and `post`: **NOT DETECTED**, "x positions" claimed. The trajectory lines are drawn in grid order (`plot_view.py:263-272`), so the drawn occasions are re-ordered.
3. `time_type="quadratic"` (lme4 and glmer): x + 1 everywhere and x[0] + 0.5 **NOT DETECTED**; the window lists "(fit, series labels, held-at values)" and has **no** "NOT checked: x positions" line, although the x axis is drawn from `traj.x`.
4. `cluster="site"` (lme4, participants nested in 6 sites): `id[0]` reassigned to another participant **NOT DETECTED**; the window says "the grey observed trajectories' rows against the fit's fingerprints" and has no NOT-checked line for participants. (In the same model without a cluster this tamper is detected.)

**Impact.** The Plots window again states (1, 2) or omits (3, 4) verification of drawn coordinates — the AUD11-04 / AUD14-02 failure class, now confined to the reference level, text levels, quadratic time and clustered grey lines. The coordinates themselves are correct (no wrong plot found; continuous-time x verified; band oracle in AUD17-03).

**Fix (narrow).** Store `levels(sx_d$sx_time)` and their `sx_tnum` values in the payload and check every row's x against its level's value, the reference included (the reference is `levels[1]`, the row with no dummy). For quadratic time use the raw poly column 1 (it equals `sx_time`). Whenever x is not checked, append "NOT checked: the x positions". For clustered models either hash the participant partition the same way R does for `groups` with the cluster column included, or declare "NOT checked: the participants of the grey trajectories". Add tamper tests for each (Y04 / Y05 currently survive).

### AUD17-02 (P3, CONFIRMED): label checks accept any label at a reference level, and some held-at edits silently drop the claim without declaring it
**Where.** `analysis/plots.py:585-591` (series), `:645-665` `_check_held`, `:504-506` / `:292` (factor order fallback).

**Reproduction** (`aud17_probes.out`).
- glmer and GEE (no trajectory table): reference series `ctl` renamed `placebo` → **NOT DETECTED**, "series labels" claimed (the reference row has all dummies 0, so any label passes). lme4 is covered by its table.
- Held factor `h` (reference `a`) renamed to a non-existent level `zz` → **NOT DETECTED**, "held-at values" still claimed (lme4, glmer, GEE).
- Held numeric `x = 2.078` → `2.079` (one unit in the last shown digit) → NOT DETECTED: tolerance `1e-3` relative (`:657`) is about twice the 4-significant-digit rounding.
- Held value set to text (`about 2`) or held name renamed (`zz`): not detected; "held-at values" disappears from the claim but no NOT-checked line is added, and the panel still draws "held at zz = 2.078".
- Factorial results without `factor_names` (results fitted before 77602ab): reversing `factors` gives the title "cell means of B × A" with A on the x axis; not detected and not declared (`factor_names` absent ⇒ no check).

**Fix.** Store the factor levels of the series / held factors and compare the reference label with `levels[1]`; compare held numerics as `float(f"{x:.4g}") == float(v)`; when a held check is skipped, declare "NOT checked: the held-at values"; declare factor order unchecked when `factor_names` is absent. Mutants Y07, Y08 and Y34 survive (no test).

### AUD17-03 (P2, COVERAGE GAP against a mandatory requirement; CONFIRMED by code and oracle): the glmer / binary-GEE / Gaussian-GEE interval band is declared unchecked instead of validated
**Requirement.** W1.08: "Validate actual coordinates, interval and legends from native fit." B-07: "coordinate/interval verification independently of renderer."

**Where.** `analysis/plots.py:598-603` (containment test + "NOT checked: the interval band beyond containing the fit (the coefficient covariance is not stored with the result)"); payload `:847` computes the band from `sx_V` and `:858-861` stores `X`, `fit`, `lo`, `hi`, but not `sx_V`.

**Facts.**
- The band values are correct. A fresh `Rscript --vanilla` refit (glmer Laplace; geeglm exchangeable, `fit$geese$vbeta`) with `X V Xᵀ` recomputed at the stored grid rows reproduces the stored band: max |Δlo| 5.0e-16, max |Δhi| 4.4e-16 over 100 grid points, for both glmer and GEE (`aud17_probes.out` B[...]).
- The declaration is honest: tamper "lo[3] narrowed to fit − 1e-6" and "whole band shifted +0.02" are not detected and the window says so; lo / hi exchanged is detected.
- The stated reason is a design choice, not a constraint: `sx_V` is in scope where the payload is built (`:847`), so storing `V = unname(sx_V)` (p × p) lets Python recompute the band exactly as it already recomputes `fit`. Even without V a stronger check is available than containment: on the link scale the stored band is symmetric about the fit (measured asymmetry 1.2e-15 / 1.3e-15).

**Judgement.** Declaring is acceptable as the close of AUD14-02(b) *as a false-claim defect* (AUD14 itself offered "otherwise declare"). It is **not** acceptable as satisfying B-07: the requirement says the interval is validated from the native fit, and for 3 of the 5 trajectory model kinds it is not. Severity **P2**: it is not a correctness defect (the oracle shows the band is right) and nothing is falsely claimed, so it is not P1; but it is an unmet mandatory requirement on a gated package, and the fix is cheap and local, so it is not cosmetic. Under the protocol a P2 cannot be excepted; if the owner prefers to re-scope B-07 interval validation to Gaussian models, that is a DESIGN QUESTION for the owner / independent reviewer to record, not something this audit can accept.

**Fix.** Add `V = unname(sx_V)` to the longitudinal payload; in `_verify_longitudinal`, recompute `se = sqrt(diag(X V Xᵀ))`, `z = qnorm((1+conf)/2)`, and compare `linkinv(eta ± z·se)` with lo / hi at 1e-8; drop the NOT-checked line when V is present (keep it for results fitted before the change). Test: narrow / shift tampers on glmer and GEE.

### AUD17-04 (P3, CONFIRMED in code; spreadsheet effect SUSPECTED, not run in Excel): the "plain number" exemption uses Python `float()`, which accepts texts a spreadsheet does not read as numbers
**Where.** `export/safe_text.py:19-24` (`_numeric`), used at `:32`.

**Reproduction** (`aud17_probes.out` S). Unprefixed: `-inf`, `+inf`, `-nan`, `-Infinity`, `-1_000`, `+1_0`, `-1e309`, `-١` (Arabic-Indic digit); the one-way EMM CSV and Plots CSV write group labels `-inf` and `-1_0` bare. A spreadsheet treats a leading `-` / `+` followed by a non-number as a formula, so these labels would display as an error (e.g. `#NAME?`) instead of the label.

**Impact.** Not exploitable for code execution — `float()` admits no references or function calls — but it contradicts the NOTE ("+ / - when it is not a plain number") and can corrupt the displayed label. Hardening only.

**Fix.** Use an ASCII number pattern, e.g. `^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$`, instead of `float()`.

### AUD17-05 (P3, test strength and cosmetic residue)
- **Mutants that survive** (`mutants17.out`; the 14 W1.08 / W1.09 / audit test files, baseline 144 passed):
  - Z16 (fit-from-coefficients check off) **now survives**. It was killed in AUD14; the new band-containment test now catches the `+0.2` fit tamper of `test_alpha3_audit11.py:242` first, so the recompute check has no test of its own. A fit change that stays inside the band (e.g. +0.01) is caught only by that check.
  - Y04 (categorical one-to-one off), Y05 (x claimed when unchecked), Y07 (held level check off), Y08 (held claimed always), Y34 (cells panel ignores `factor_names`) — the gaps of AUD17-01 / -02.
  - Y11 (grey rows fingerprint off): the row-change test is caught first by the observed-values fingerprint.
  - Y21 (Plots CSV series name raw) and Y23 (Plots CSV forest / scatter labels raw): the Plots CSV test uses a one-way panel, whose series is "all". My probe shows both paths prefix correctly; there is no test.
  - Y02 (member key ignores grouping): members are refits of one dataset, so different member grouping is practically unreachable; equivalent mutant, no action.
- **Cosmetic:** the compare-mixed interpretation prints "the interval [..]" without its level (`facts_probes.out` line 219, `mixed_probes.out` M1); the binary side-by-side Results style still reads "the estimated estimate = −0.547 (CI not available)" next to the OR interval (M3).

### Observation (outside the corrections, not a finding)
Text time levels take R's level order (`mixed.py:678` "string categories: occasion order"); after import, `pre / mid / post` is ordered `mid, post, pre`, so the trajectory is drawn mid → post → pre unless the user re-orders the levels. This predates AUD14; I record it for the owner (DESIGN QUESTION: warn when a text time variable is used with its default alphabetical order).

## 3. Mutants (`mutants17.py`, `mutants17.out`)
Test set: the 12 AUD14 files plus `test_alpha3_audit11.py` and `test_alpha3_audit14.py` (14 files, baseline 144 passed). Runner applies one textual change to a copy of the pinned `src`, 4 in parallel, each with its own temp folder.

- **AUD11 survivors re-run** (N03, N04, N11, N15, N17, N19, N21): all KILLED.
- **AUD14 set** (Z01–Z28 + control Z29): 27 KILLED, including all 9 AUD14 survivors (Z01, Z02, Z03, Z05, Z08, Z18, Z23, Z26, Z27); **Z16 SURVIVED** (AUD17-05); Z29 control survived as expected.
- **New AUD17 set** (Y01–Y35, mutants of the AUD14 corrections): 26 KILLED; 9 SURVIVED (Y02 equivalent; Y04, Y05, Y07, Y08, Y11, Y21, Y23, Y34).
- Totals: 71 mutants, 60 KILLED, 11 SURVIVED (1 control, 1 equivalent).

## 4. Regression
The regression run is **730 passed, 6 skipped, 0 failed** (629 s; `regression.out`, `regression.xml`).
- File set: the AUD14 41-file set (`regression_files.txt`: every `test_alpha3_*` and `test_w1_*` file, plus the GUI, export,
  project, mixed, codegen and analyses suites) with `test_alpha3_audit14.py` added (42 files).
- It equals the developer's cumulative count on 5cf0a58 (730 / 6).
- A first attempt (`regression_attempt1_timeout.out`) was killed by pytest-timeout (300 s) in
  `test_acceptance_workflow` step 23 (16,000-row data CSV export) while 4 mutant workers ran in parallel; the re-run
  without parallel load passed. I attribute the timeout to load (the export path is untouched by the diff), but record it.

Re-run probes on the pin: AUD9 21 / 21; AUD11 facts 20, mixed 7, multinom 2, misc 4, plots 7, inject 2, gui 2 — all green (they log rather than assert). The mixed exact script replays in a fresh Rscript: "Model identity reproduced (rows, outcome, design, grouping). / Results reproduced (n, logLik, AIC, BIC)" (`aud11_misc_run.out` R1); a multi-result export with a comparison writes REPRODUCTION_UNAVAILABLE with the true reason and reopens with 6 results whose verification is unchanged (R2). Decimal orientation labels still read "0.5 vs 1.5" (R3). The AUD14 probes (`plots14`, `mixed14`, `scale`, `sheet`) all run; their matrices differ from AUD14 only where the corrections intended.

## 5. Verdict

| Package | Verdict |
|---|---|
| B-03 (mixed vs GEE identity) | **GO-with-fixes.** AUD14-01 is fixed: merge, split and moved rows are flagged, relabel / exchange are correctly the same model, for lme4 and GEE sources. Open: none in B-03 except the AUD17-05 cosmetic level. |
| B-05 (reporting / key facts) | **GO-with-fixes.** AUD14-05 / -06 fixed; no wrong judgement in the battery. Open: AUD17-05 cosmetic. |
| B-07 (plots) | **HOLD.** AUD17-01 (P2): x positions still claimed without a check for the reference / text time levels, and undeclared for quadratic time and clustered grey participants. AUD17-03 (P2): glmer / GEE band not validated (B-07 requirement), though correct against a fresh-R oracle. P3: AUD17-02, AUD17-05. |
| Exports | **GO-with-fixes.** AUD14-03 fixed on every path I exercised (table CSV, Tables… Copy, Copy tables, Plots CSV, history / changes CSV, xlsx); numbers never touched. Open: AUD17-04 (P3 hardening). |

**Overall: HOLD.** Two P2 findings are open (AUD17-01, AUD17-03); under the protocol, P0–P2 cannot be excepted. AUD17-03 may alternatively be closed by a recorded owner decision re-scoping B-07 interval validation (DESIGN QUESTION), but this audit does not accept it.

Expected after correction: GO-with-fixes (P3s AUD17-02, -04, -05), provided the new tests are red on 77602ab (reference-level x +10, text-level exchange, quadratic x tamper, clustered `id` reassignment, glmer / GEE band shift inside the containment) and Y04 / Y05 / Z16 are killed.

**Limitations.**
- The full 59-file suite was not run; I ran the regression set in §4.
- No frozen / installed build; ATA not re-run on 77602ab (the developer asks the integrator to re-run it because `X_names_raw` and `factor_names` were added to plot data).
- GUI checks are offscreen (real Qt widgets, real R). Spreadsheet behaviour of AUD17-04 is reasoned, not observed in Excel / LibreOffice.
- This audit is a recommendation, not gate acceptance, and not a guarantee of zero defects.

