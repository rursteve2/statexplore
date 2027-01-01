# v1.8.1 qualification supplement + v1.9.0 planning (docs/v1.9.0/PLAN_v1.9.0.md)
- [x] Evidence crosswalk and mapping of the 69 checks; gate count corrected
- [x] Crash points, cancellation and recovery: 5 focused repeats each
- [ ] Owner: idle computer, 13 GB free commit: full stages suite_g4, g5, g8, v150_migui, v160_integ2, three times
- [x] NUM-3 measured on d0d2b185; 1.8.1 project through 1.8.0 and back
- [x] 41 reference values compared in base R; weak fixtures reported
- [x] Owner: OWN-190-01 to -06 accepted; supplied R script run (39 of 41, cause found)
- [x] Owner: OWN-190-07 (publish when green), NUM-3, MA-045 accepted on 1 January 2027
- [x] Survival engine: Kaplan-Meier, log-rank, cumulative incidence, Cox; independent references agree
- [x] Survival: lessons, Assistant, five R views, typed plots, exports, page check; independent review (5 P1, 6 P2, 5 P3; corrected, tests in test_v190_survival_review.py)
- [x] D3 engine: Fine-Gray, start-stop and late entry, accelerated failure time; independent references agree
- [x] D3: lessons, Assistant, R views, Studio
- [x] References for counts and diagnostic accuracy (separate agent, before the code)
- [x] Counts: ZIP, ZINB, hurdle, truncated, with lessons, R views, Studio, Assistant
- [x] Diagnostic accuracy, with lessons, R views, Studio, Assistant
- [x] Independent review of D3, counts and accuracy (2 P0, 6 P1, 9 P2); corrected, one test per finding
- [x] Survival: corrections confirmed, no open P0 to P2
- [x] Counts and accuracy: corrections confirmed, no open P0 to P2
- [x] Version 1.9.0; acceptance kit SX-ACC-1.9.0-1 with case X190 (599 checks)
- [x] Results out of date when their data change (SX19-I07, gap found while mapping the 67 checks); tracker, capability register
- [x] Full suite on this version (24 parts; one test updated, the others pass on their own); ATA adapter 0.14.0, runner F190, release notes, registers, trial build
- [x] Owner accepted: two P3 limits of time ratios (about 1 in 1,000 Weibull fits with very few events is withheld although a solution exists; standard errors of three-way products of uncentred dates up to 2 % off)
- [x] Project format 7, fields for later Bayesian results, scale script (agreed limits met in a development run)
- [x] First final build 1d402ab3 withdrawn on 1 January 2027: Q1 stopped (a test process aborted at its exit because tests left 31,000 widgets open), and review round 5 found a P0
- [x] Corrected: test windows deleted before exit; R session reset restores overwritten objects (P0, since 1.6.0); out-of-date rules (reference category, change during a run, copy and export)
- [ ] Confirmation of the round 5 corrections
- [ ] Second final build: suite, kit, Q1 / Q2, final review

# v1.7.1 owner checks + v1.8.0 planning (docs/v1.8.0/PLAN_v1.8.0.md)
- [x] Owner bundle SX171OB verified, packaged with a delivery note
- [x] Q1 / Q2 maps, completion review attestation, reconciliation page
- [x] AUD171-001 reproduced on Windows and on the published program
- [x] Draft specification, estimates, reference values; independent review applied
- [ ] Owner: real Excel C1-C6, timing B0-B5 (offline G4 deferred)
- [x] Approved handoff D1-D8 taken over; engine, licenses and reference gaps checked; estimates A-H; validation plan (69 checks)
- [x] Owner: technical choices T1-T5 decided as recommended (OWN-180-06 to -10)
- [x] Owner: authorization to implement (OWN-180-11)
- [x] References and inspection rules for the 23 open checks (separate agent, before the code they test)
- [x] A study table, ids, provenance, duplicate checks
- [x] B effects, sparse data, generic input, intervals
- [x] C packages, common/random effects, Mantel-Haenszel, failure rules
- [x] D subgroups, meta-regression, leave-one-out, Egger
- [x] E page, plots, teaching, exports, project format 6, R views
- [x] F AUD171-001, CR-1, PRE items, test corrections
- [x] G scaling, accessibility, installer/upgrade, rollback (attended Windows checks still open)
- [ ] H build, qualification, completion review, records

# v1.7.0 CFA/SEM + v1.6.4 corrections (plan: docs/v1.7.0/PLAN.md)
- [ ] CP1 v164/fix AUD163-001/002 + time matrix
- [ ] CP1 v164/run FREEZE163-02/03
- [ ] CP1 v164/rec archive mapping + register scaffold
- [ ] CP2 v170/infra packages + model definition + engine
- [ ] v170/oracle independent references
- [ ] Independent + Fable verification of corrections; merge
- [ ] Groups B, C, D, A/E GUI; independent review each
- [ ] Integration, kit, owner bundle
- [ ] Freeze, qualification, Fable final, private RC

# StatExplore — Build Plan

Source spec: `StatExplore_Final_Master_Prompt.pdf` (v1.0, Nov 2026).
Test dataset: `E:\Downloads\hrs_least_missing_1000.sav` (HRS, long format, 1000 persons × 16 waves = 16,000 rows, 168 vars, ~29% cells missing).

## Decisions (agreed 2026-11-20)

| # | Decision | Why |
|---|----------|-----|
| D1 | **R is the single model-fitting engine.** Python = GUI, import, data management, orchestration, project storage. Python stats only for cheap overview numbers (counts, missingness, IQR outliers) and validated cross-checks in tests. | Satisfies "one default implementation per analysis", no silent engine drift, exported code is always R. |
| D2 | **Persistent R worker pool** (long-lived `Rscript` processes, JSON-lines over stdin/stdout). Dataset loaded into each worker once; requests carry only commands/specs. | Launching Rscript per model costs ~0.3–1s; unusable for discovery. |
| D3 | **Generated script = executed script.** Every analysis is rendered to an R script string; the worker `eval`s exactly that string; "View Code" shows that same string. | Guarantees §18 by construction. |
| D4 | **Internal safe aliases** (`v001`, `v002`, …) for all variables in R; display names/labels mapped in Python. Exported code includes the alias→name map and renames back. | Removes formula/shell injection risk (§23) and R-hostile names. |
| D5 | Python→R data transfer: CSV of codes + JSON schema (type, levels, value labels, reference level, missing codes). R rebuilds factors from schema. | Preserves types/labels/missing; zero extra R deps. Can swap to Arrow later if speed requires. |
| D6 | Project file = **single SQLite file** (`.sxp`) holding metadata, transformation log, analysis history, results, and a project-local Parquet copy of the data + source path + SHA-256. | One file to save/move; original file never touched. |
| D7 | **Discovery default unit = focal interaction + fixed/required covariate set**, default max predictors = 3 (user may raise to 6 with warning about search size). Full "all covariate subsets" enumeration is an explicit opt-in. | 39C6 × 15 pairs ≈ 49M models; the covariate-subset family makes adjusted p-values meaningless. |
| D8 | **Shared analysis sample** in discovery by default: rows complete on all selected variables (rows dropped shown up front). Per-model complete-case available as an option, flagged. | Comparable models; valid AIC/LRT; coherent multiple-testing family. |
| D9 | **Focal interaction test = nested model comparison** (with vs without the focal term): F-test (lm), LRT (glm, ML mixed). Effect size = ΔR² / partial η² (lm), ΔDeviance + OR where 1-df (glm). | Defined for multi-df categorical interactions; Type II/III agree for highest-order term in hierarchical models. |
| D10 | Outcomes in v1: continuous + binary. Count/ordinal deferred (post-Phase 7). | Scope. |
| D11 | Develop with Windows Python 3.11 venv (`.venv`, Windows-native), R 4.6.x for Windows. Project-local R library `r/library` for Phase 1–6; renv lockfile + bundled portable R in Phase 7. | Target is native Windows. |
| D12 | `flexplot` is GitHub-only → vendor a pinned source tarball. Add `detectseparation` for logistic separation checks. | Offline packaging. |

---

## Phase 1 — Desktop Foundation  ✅ **complete (2026-11-21)**

- [x] Project scaffold, `pyproject.toml`, git init
- [x] `docs/architecture.md`
- [x] Standardized result schema (`core/schema.py`)
- [x] Variable metadata model (name, alias, label, value labels, user-missing, measure, role, reference)
- [x] Importers: CSV (sniffing + encoding fallback/manual), SAV (labels, value labels, user-missing, measures), XLSX (sheet selection)
- [x] Python↔R bridge: R locator, persistent worker, JSON-lines protocol, timeout→kill→auto-restart, structured errors, version capture
- [x] R side: `worker.R`, generated data-load script, `psych::describe` / `describeBy`, ggplot2 + pairs.panels plots
- [x] GUI: main window, 10-section sidebar (unbuilt sections disabled with "Planned for Phase N"), drag-and-drop, CSV options dialog, sheet chooser
- [x] Dataset Explorer: overview, spreadsheet preview (value-label toggle, user-missing in red), variable inspector/editor
- [x] Variable management subset: display name, measure, role, reference level — logged + undo
- [x] EDA: 8 plot types, type-based suggestions, View Code (exact executed script)
- [x] Background execution (R pool = 1 thread, IO pool)
- [x] Project save/open (`.sxp` SQLite, atomic save, read-only open)
- [x] Acceptance tests: **55/55 pass** (import, labels, missing, project round-trip, source unchanged, codegen/injection, GUI smoke, R engine: describe vs independent reference to 1e-10, all 8 plots, factor coding, script reproducibility, timeout/restart) — stable over 3 consecutive runs, no orphan R processes
- [x] R 4.6.2 installed; jsonlite 2.0.0, psych 2.6.9, ggplot2 4.0.4 in `r/library`
- [x] End-to-end GUI drive on HRS (describeBy, violin, correlation heatmap) — results OK, renders checked
- Moved to Phase 2: derived variables, row filters (§6.4)

## Phase 2 — Core Statistical Engine  ✅ **complete (2026-11-21)**

### Design (defaults are recorded in every result)
- **Analyses are declarative specs** (`analysis/specs.py`): role slots (dependent, factors, covariates, predictors, id, within…) + options. The Analysis Builder form is generated from the spec; each spec has a pure `build(ds, params) -> R body` + `parse(raw) -> tables`. GUI-independent and unit-testable.
- **Shared R helpers** (`sx_table`, `sx_shapiro`, …) are defined in the data-load script header, so View Code stays self-contained.
- **Missing data:** complete cases on the analysis variables (shown: n used / n excluded). RM/mixed ANOVA: participants missing any within-cell are dropped by afex (reported).
- **Derived variables & filters** are specs, not free text: computed in Python (preview/overview) AND rendered to R in the load script (so View Code reproduces from the source file). A test asserts R == Python for every operation.
  - Ops: row mean/sum of items (with min-valid count), recode/collapse codes, log/sqrt/z-score/center/square, binarize at cutoff.
  - Filters: `var op value` rows, AND-combined; NA comparisons drop the row (as dplyr::filter).
- **Engine defaults (one per analysis):**
  | Analysis | R implementation | Effect size | Assumption checks |
  |---|---|---|---|
  | t-tests | `stats::t.test` (Student / Welch / paired / one-sample) | `effectsize::cohens_d`, `hedges_g` (+CI) | Shapiro-Wilk (n≤5000), `car::leveneTest` (median) |
  | Correlation | `stats::cor.test` (Pearson CI = Fisher z; Spearman no CI), `ppcor::pcor.test`, `psych::corr.test` matrix (raw + Holm) | r | — |
  | ANOVA/ANCOVA | `afex::aov_car` Type III, sum contrasts; ANCOVA covariates mean-centred; Welch = `stats::oneway.test` | partial η² + generalized η² | Levene; Mauchly + GG correction (RM) |
  | Post hoc / EMMs | `emmeans` pairwise, Holm (default) or Tukey | — | — |
  | Linear regression | `stats::lm`, treatment contrasts (reference level shown); hierarchical = nested `anova()` ΔR²/F-change; interactions also tested by nested model comparison (D9) | standardized β (`effectsize::standardize_parameters`, refit), R²/adj R², f² for blocks | residual plots, QQ, BP (`lmtest::bptest`), VIF (`car::vif`), Cook's D > 4/n |
  | Logistic | `stats::glm(binomial)`, profile-likelihood CIs | OR (+CI), Tjur R² | `detectseparation`, convergence, events/parameter |

### Tasks
- [x] R helpers in load script; generic result parser (tables/plots/values)
- [x] Derived variables + row filters (dataset model, Python compute, R codegen, project save, UI dialogs, undo)
- [x] Specs + R builders: t-tests ×4, correlations (pair, partial, matrix), ANOVA ×6 (one-way, Welch, factorial ≤3 factors, RM, mixed, ANCOVA), linear (simple/multiple/interaction/polynomial/spline), hierarchical, logistic
- [x] Diagnostics plots (lm: residual vs fitted, QQ; logistic: predicted probability curve)
- [x] Analysis Builder page: analysis picker, generated form, results viewer (tables, plots, messages, View Code)
- [x] EDA: `psych::corr.test` matrix (raw + adjusted p)
- [x] Tests vs independent references (scipy/statsmodels): A (t-test, d), B (2×2 interaction, Type III F), D (continuous interaction + conditional slopes), E (logistic OR, predicted p), J (missing → n), plus Welch, paired, one-way, Welch ANOVA, RM ANOVA, ANCOVA, correlations, partial r, hierarchical ΔR², separation detection, derived/filter parity
- [x] HRS end-to-end check in the GUI

## Phase 3 — Automated Model Discovery  ✅ **complete (2026-11-21)**

### Design
- **Candidate grammar** (`docs/formula-grammar.md`): a candidate = (focal interaction, covariate set).
  Full model = focal variables' complete hierarchy (all lower-order terms) + covariates as main effects + required covariates.
  Reduced model = full model minus the focal term only. Focal test = nested comparison (F for linear, LR chi² for logistic) — D9.
  - *Focal mode* (default, D7): covariates = required covariates only. Count = C(p,2) [+ C(p,3)].
  - *Subset mode* (opt-in): for every subset S of candidates with |S| ≤ max predictors, every focal pair/triple inside S, other S members as covariates. Count = Σ_s C(p,s)·[C(s,2) + C(s,3)]. Each (focal, covariate set) is a distinct candidate analysis (§10.3).
  - Required covariates count toward the max-predictor limit. Unique by construction; canonical key = sorted term set (tested).
- **Deterministic order**: lexicographic over candidate-predictor index (subset, then focal). Recorded with the run.
- **Sample**: shared complete-case sample on outcome + all candidates + required (D8, default; n shown before run) or per-model complete cases (flagged).
- **Screening (R, per candidate)**: parameter count vs limit, residual df, design rank, empty focal cells (invalid); sparse cells < 5, |r| > .9 between continuous predictors, logistic separation / non-convergence / fitted 0-1 warnings (flags).
- **Execution**: pool of persistent R workers (each loads data once), batches of candidates; R function `sx_discover_one()` lives in the load-script helpers, so a candidate's View Code is exactly what ran.
- **Modes**: A first significant, B target count, C exhaustive, D budget (models / minutes / Cancel). A/B stop deterministically at the first qualifying index in enumeration order; results computed speculatively past it are kept but marked and excluded from the testing family.
- **Profiles**: Fast (1 worker, 2,000 models, 2 min), Balanced (default; up to 4 workers, 50,000 models, 30 min), Thorough (cores-1 workers, no model cap, no time cap).
- **Multiplicity**: family = all candidates actually tested (valid) in the run. BH (FDR) and Holm reported; provisional when the run is incomplete.
- **Rankings**: Discovery = by raw or adjusted p (never labelled "best"). Support = transparent tiers within the run's model family: A clean + adjusted-significant, B clean + raw-significant only, C flagged, D not significant; within tier by effect size (ΔR² or |log OR|), then fewer parameters.
- **Storage/resume**: results kept as a DataFrame per run, saved in the project; a stopped run can be resumed (same settings + data signature) and continues from the indices not yet done.

### Tasks
- [x] `discovery/space.py`: settings, enumeration, exact counts, keys, formulas, shared-sample size
- [x] R `sx_discover_one` + batch runner; worker pool (threads, one persistent R process each)
- [x] `discovery/engine.py`: modes, budgets, cancel, progress, resume, adjustments, rankings
- [x] Detail view: re-run candidate as full Phase 2 analysis on the same sample (p and n match exactly)
- [x] Discovery workspace UI (config, search-size estimate, progress/ETA, summary + 3 tables, drill-down, candidate code)
- [x] Project persistence of search runs (`searches` table; older projects still open)
- [x] Tests (24): M enumeration/count/uniqueness/hierarchy/resume-tail, spec §10.3 example, 39C6 count, BH/Holm vs statsmodels, planted interaction (linear + logistic, subset mode), K null data, invalid models recorded with reasons, partial budget + resume == full, mode A deterministic with 2 workers, 1 vs 2 workers identical, cancel, detail p/n == search, project round-trip, dependence warning, GUI end-to-end
- [x] HRS end-to-end
- [x] Added: dependence (repeated-ID) warning for searches

### Review (Phase 3)
- 101/101 tests pass; no orphan R processes.
- HRS wave 10 (one row per person), CES-D 8 ~ 14 candidates, focal two-way: 91 candidates in 6.8 s (4 workers); 41 invalid (8-level marital status → empty cells; years of education stored as a 16-level nominal → > 40 parameters); 50 tested; 3 raw p < .05 vs ≈ 2.5 expected by chance; 0 after FDR. An honest null.
- Deferred: "teaching interpretation" column and interaction graphs → Phase 4; validation status → Phase 6; mixed-model discovery → Phase 5; "all two-way terms in one model" variant not included (documented in grammar).
- Teaching note for the user: set `RAEDYRS` to continuous before searching; declared nominal it adds 15 dummy parameters.

## Phase 4 — Interaction Visualization & Teaching Studio  ✅ **complete (2026-11-21)**
- [x] `ModelSpec` (hierarchically closed terms, focal interaction, shared-sample variables, provenance)
- [x] Interaction plots from model predictions on an explicit grid (x varies; group/panel at displayed values; others held at mean / reference level and printed); 2-way, 3-way (panels), categorical × categorical (points + error bars), logistic probability curves
- [x] Conditional slopes (emtrends) / simple effects (emmeans), exact Johnson-Neyman interval
- [x] Graph controls: x, lines, panels, moderator values (±1 SD / percentiles), CI, raw data, labels, title, format (PNG/SVG/PDF; PNG preview always)
- [x] Backends: ggplot2 (default), base R; flexplot optional → disabled with explanation when not installed (GitHub-only; install blocked here — user action)
- [x] Template interpretations (3–6 sentences: what, whether, direction with CIs, J-N, limitation; selection-from-search caveat)
- [x] Model Comparison workspace: model set (from discovery, Teaching Studio, or new), edit-a-copy (original preserved), common-sample option, AIC/BIC/R², nested F/LR tests only for nested pairs on the same rows, different-n warning
- [x] Persisted model set in projects
- [x] Tests (13): predictions & CI bands == statsmodels get_prediction (1e-9), held values, moderator values, interaction p, slopes, J-N bounds hit t-crit exactly, reference levels for held/x factors, logistic curves, SVG/PDF/PNG for both backends, flexplot graceful failure, code reproduces predictions; comparison AIC/R²/nested F vs statsmodels, non-nested not tested, different-n warning, mixed outcomes rejected; GUI teaching + comparison + save/reopen; editor interaction-order bug

### Review (Phase 4)
- 115/115 tests pass; no orphan R processes.
- Bugs found and fixed: (1) a model's interaction was dropped when loaded into the editor if its variable order differed from the list order → matched as sets (+ test); (2) new models in the comparison set came in unchecked → default checked (found by GUI test); (3) display: plots buried under 240-row prediction tables → teaching graphs first, long tables truncated in view; internal columns hidden; "held at: none" subtitle removed.
- Convention noted: linear-model AIC/BIC count the residual variance (R convention; statsmodels differs by 2).
- HRS demo (wave 10): CES-D 8 ~ neuroticism × gender, F(1, 666) = 5.97, p = .015; slopes 0.73 (men) vs 1.27 (women). Interpretation flags it was selected from 91 candidates.

## Phase 5 — Advanced Mixed and Longitudinal Models  ✅ **complete (2026-11-21)** (mixed models in discovery deferred → see Remaining)
- [x] Assisted ID / time / cluster detection (suggestions + one-click role); wide → long restructuring into a new project
- [x] lme4/lmerTest: random intercept, correlated / uncorrelated random slopes, nested clusters; REML/ML; Satterthwaite df; Type III F
- [x] nlme: AR(1) (occasion order) and continuous-time AR(1); nlminb with optim fallback (recorded)
- [x] mmrm: unstructured marginal model (no random effects; clearly labelled)
- [x] Continuous / quadratic / categorical time; time × predictor interactions; labelled time codes handled
- [x] Variance components, R² marginal/conditional (Nakagawa), singular-fit and convergence checks, lag-1..3 residual autocorrelation
- [x] Plots: population-level trajectory with CI over sampled observed trajectories (seeded), conditional participant-specific predictions, residuals vs fitted
- [x] Specification comparisons: time (ML), random effects (REML, boundary-corrected p), residual structure (REML, all in nlme)
- [x] Workspace UI
- [x] Tests (13): F vs statsmodels MixedLM, G random slope variances/cov vs statsmodels, H time×group trajectory = fixed effects (with missing occasions), I AR(1) log-likelihood == independent numpy MVN computation, unstructured log-likelihood == numpy, singular fit, spec validation, duplicate occasions rejected, HRS structure detection, wide→long, comparisons vs statsmodels ML LRT + boundary formula, labelled time == numeric time; GUI test

### Review (Phase 5)
- 128/128 tests pass; no orphan R processes.
- Bugs found and fixed: (1) nlme `optim` failed on unbalanced data ("coefficient matrix not invertible") → nlminb default + fallback; (2) labelled time (SPSS "Wave 3") became NA as continuous time → explicit label→code map (+ regression test); (3) multi-string check message split again (lessons.md rule applied); (4) spurious ggplot/model.frame warnings; (5) internal names sx_time/sx_id shown in tables.
- HRS (waves 2–16, 1,000 people, 9,786 rows): CES-D rises 0.053/wave; women +0.58; no time × gender (p = .36) or time × vigorous activity (p = .28); random intercept SD 1.98; AR(1) improves fit (ΔAIC 34). lme4 convergence gradient 0.028 flagged.

## Phase 6 — Validation & Uncertainty  ✅ **complete (2026-11-21)**
- [x] Holdout reserved before exploring (rows or whole participants/clusters; seeded, deterministic, undoable, saved); every analysis, search and EDA uses training rows only; R load script splits explicitly
- [x] Holdout evaluation (fit on training, score on holdout) + interaction replication test in the holdout; reuse counter with warning
- [x] Cross-validation: k-fold, grouped (participants), temporal (expanding window); per-fold + summary + in-sample optimism; participant-overlap (leakage) table and warning; unseen factor levels handled
- [x] Discovery stability by resampling (participants when an ID exists): selection frequency, top-rank frequency
- [x] Full-procedure CV: whole search inside each training fold; selected model scored and re-tested on the test fold
- [x] Prediction uncertainty: CI vs prediction interval bands (linear), calibration plot (logistic), predicted vs observed
- [x] Missing Data panel (Dataset Explorer tab): by variable, patterns, usable n per model / search
- [x] Validation & Uncertainty workspace (11th sidebar section)
- [x] Tests (10): holdout split deterministic/grouped/undo/round-trip, holdout rows never reach analyses or discovery, holdout RMSE/R² vs numpy, reuse warning, Test N grouped CV zero overlap vs naive leakage, temporal splits, logistic CV metrics, stability + procedure CV recover planted effect, prediction intervals vs statsmodels, missing summaries; GUI test

### Review (Phase 6)
- 138/138 tests pass; no orphan R processes.
- Bugs found and fixed: helper names failed alias validation (good: the guard works) → explicit split column; complete-case helper dropped the ID/time columns CV needs.
- HRS wave-10 lead (light activity × education, p = .005, q = .31): significant in 80% of subsamples but ranked first in 40%; full-procedure CV picks different interactions across folds and out-of-sample R² ≈ 0 — a clear "significant but unstable" teaching example.

## Phase 7 — Export & Packaging  ✅ **complete (2026-11-21)** — clean-VM install test is a user step
- [x] Excel (index, per-result summary/tables/code sheets, discovery attempts + settings), Word (python-docx: interpretation, plots, tables, code), PDF (Qt, same HTML as screen)
- [x] R script export: self-contained (reads exported data.csv, relative plot paths, writes result JSON); Python launcher scripts (re-run R, load result — all statistics are R by design, D1)
- [x] Search settings JSON, analysis history CSV, variable change log CSV
- [x] Reports page (all 11 sidebar sections now implemented)
- [x] Packaging: PyInstaller spec + `packaging/build.py` (bundles R + r/library, writes r/packages.lock.json), Inno Setup script, frozen-mode R lookup, `--selftest`
- [x] Tests: Test O (exported R scripts reproduce lm / Teaching Studio / mixed results to 1e-9 in a fresh Rscript), xlsx values, docx/pdf content, full project round-trip
- [ ] User: compile `packaging/statexplore.iss` with Inno Setup; install on a clean Windows 10 and 11 machine with networking off; run the app and `StatExplore.exe --selftest`
### Review (Phase 7)
- 143/143 tests pass (+1 mixed-discovery test). Test O: exported R scripts reproduce lm / Teaching Studio / mixed results to 1e-9 in a fresh Rscript. One Test O failure occurred once while a PyInstaller build saturated the machine; not reproduced in 3 reruns (likely subprocess timing).
- Frozen build verified: `dist\StatExplore\StatExplore.exe --selftest` passes using ONLY the bundled `R\` and `rlib\`; the GUI launches (window "StatExplore"). Bundle 637 MB.
- Packaging bugs found by running the build: relative imports in the frozen entry point (→ launcher.py); `r/library` merged into R's own `R/library` on case-insensitive Windows (→ `rlib/`); a crashed windowed exe held the file and blocked the rebuild (→ self-test timeout).
- Deviation: R package versions are pinned by `r/packages.lock.json` (exact versions from the bundled library) instead of renv — the bundled library itself is the reproducible environment.

## Spec compliance pass (2026-11-21, after user report)
User hit: `Interaction plot: HHIDPN ~ HHID * PN + HHID * ADVTR_MATCHED * …` → raw R error (constant factor; ID variables used as predictors).
- [x] A. Pre-fit model checks everywhere (constant variables, one-category factors, >50-category "identifier-like" factors, ID-role variables as outcome/predictor, too few rows) + friendly translation of R errors; hide constant variables from predictor lists
- [x] B. §9.8 Mediation workflow (single mediator, bootstrap CI of indirect effect, non-causal note)
- [x] C. §8/§17 Missing-data visualization (EDA plot)
- [x] D. §10.8 Discovery table: teaching interpretation + validation status columns (validation status filled by stability runs)
- [x] E. §16.3 Teaching Studio: user-set values for held predictors
- [x] F. §15.5/§16.1 Random-effect (caterpillar) plot, residual autocorrelation plot, model-comparison plot
- [x] G. §10.3 "all eligible two-way terms" candidate model; §21 caching of already-fitted candidates
- [x] H. §25 Test C: planted three-way interaction found by discovery
- [x] I. `docs/spec-compliance.md`: every PDF section → status / evidence / deviation
- [x] Also: Cronbach's alpha (§5 optional psychometrics); README corrected (no installer exists yet; how to build/publish it)
- Result: 152/152 tests pass. Remaining open items are listed at the end of docs/spec-compliance.md.

## Release 1.0.0 (2026-11-21)
- [x] §28 20-step acceptance workflow executed on HRS: all PASS (docs/release-audit-v1.0.0.md)
- [x] Packaged full self-test OK; installer silent-install → self-test → uninstall OK
- [x] MIT license + third-party notices; repo scanned for secrets; made public; GitHub release v1.0.0

## Remaining from earlier phases
- [x] Mixed models inside the discovery engine: random intercept per participant, ML likelihood-ratio focal test, Δ marginal R², singular/convergence flags; LR statistic verified against statsmodels MixedLM (2026-11-21)
- [ ] Binary (logistic) mixed models (glmer) — not started
- [ ] Drill-down / Teaching Studio / stability for mixed-model discovery candidates (currently: View candidate code + refit in the Mixed workspace)

## Later
- Synthetic teaching dataset generator; mice; mediation workflow (lavaan); count/ordinal outcomes; psychometrics module (alpha/omega/fa).

---

## Review (Phase 1)
- Real HRS file: 16,000 × 168 imported; 82 value-labelled vars and missing-cell count match a direct pyreadstat read; project round-trip is lossless.
- GUI checked via offscreen renders with HRS loaded; fixed EDA layout stretch, default sort order, sidebar scrollbar.
- R verification found and fixed 3 real bugs:
  1. jsonlite `digits = NA` = 15 significant digits → numbers lost precision. Now `I(17)` (exact round trip).
  2. `R/bin/Rscript.exe` is a launcher (cmd.exe → bin/x64/Rscript.exe); killing it orphaned R. Locator now uses bin/x64 directly; kill uses `taskkill /T`.
  3. Old stdout reader thread pushed its EOF into the restarted worker's queue → false "worker exited". Each process now has its own queue.
- UI fixes: plot scales to panel; correlation subtitle no longer implies a single n for pairwise rs.
- Data note (HRS): `R_CESDM` = number of *missing* CES-D items, not a depression score; no CES-D total in file (needs derived variable, Phase 2). Activity frequency vars are declared nominal in the .sav but are ordinal; `R_COMP` code 7 "Don't do" isn't declared user-missing.

---

# v1.1 Upgrade (spec: `E:\Downloads\StatExplore_v1.1_Upgrade_Prompt.pdf`, started 2026-11-21)

Baseline: local repo at tag-equivalent commit `eb80db6` (= GitHub v1.0.0; no source zip supplied, so the repo is the baseline).
The supplied `hrs_least_missing_1000 (1).sav` is byte-identical to the v1.0 fixture.

## Design decisions (v1.1)
| # | Decision | Why |
|---|----------|-----|
| E1 | **Analysis treatments = a dataset *view*.** `measurement.apply_treatments(ds, treatments)` returns a shallow Dataset copy whose `VariableMeta` objects carry the *effective* measure for that analysis. Raw data, source metadata and project metadata are untouched. | Every existing validator, builder and the R load script already key off `measure`; the view makes them honour the treatment with no per-module special cases. |
| E2 | The R session signature already hashes variable metadata → a treatment change rebuilds R preparation state automatically. Split into two cached steps: CSV read (data signature) and coding (metadata signature). | §6.3 cache invalidation, without re-reading the CSV on every treatment switch. |
| E3 | Continuous treatment uses the stored numeric codes (no `factor()` line is emitted), never factor indexes. Load script lists every override as a comment block. | §5.1, §6.3, Test D. |
| E4 | Ordinal predictors keep treatment (dummy) contrasts as in v1.0; ordered factors are built only for ordinal *outcomes* (clm/clmm). | v1.0 results must not silently change (Test P). |
| E5 | Project measurement level stays in `VariableMeta.measure` (user-approved); `source_measure` is the file's level; new fields: `suggested_measure`, `suggestion_reasons`, `measure_status`, `category_order`, `coding_direction`. New `Measure.BINARY`. Old projects load with defaults. | §3.2, §18. |
| E6 | Continuous treatment of a project-*nominal* variable needs a second explicit confirmation ("codes are meaningful numbers"); strings can never be continuous. | §6 nominal rule, Test A. |
| E7 | R Console runs in its own Rscript process(es) (`console_worker.R`), never the analysis workers. Clean mode = fresh process per run. | §14.3/14.4 isolation. |
| E8 | User R packages go to `%LOCALAPPDATA%\StatExplore\R\user-library`; console libPaths = core library first, then user library; installing a package that shadows a core package is refused. Install from local .zip only (`repos = NULL`). | §15.2 core preservation, offline. |
| E9 | Multinomial mixed models: `mclogit::mblogit` (PQL), labelled approximate. GEE: `geepack::geeglm`. KR df: `lmerTest` + `pbkrtest`. | §11. |
| E10 | Packages added: ordinal, nnet, mclogit, geepack, survey, vcd, pbkrtest. Not added (base R suffices / not implemented): janitor, srvyr, gtsummary, marginaleffects, interactions, sandwich, clubSandwich. | §16: only ship what is implemented and tested. |

## Phases
- [x] P1 Measurement architecture: metadata fields + suggestions, approval, treatments view, codegen, R cache, project serialization; Measurement Review panel
- [x] P2 Variable selector widget (Analysis Builder, EDA; Discovery/Mixed/Survey in their phases) + categorical EDA (frequencies, crosstabs, 8 categorical plots, Spearman/Pearson rules)
- [x] P3 Categorical Association analyses (χ², Fisher, OR/RR/RD, phi, Cramér's V, reference controls)
- [x] P4 Discovery: explicit outcome family (gaussian/binomial/ordinal/multinomial), treatments, LR focal tests
- [x] P5 Mixed: glmer, clmm, mblogit, GEE, lmerTest inference setting
- [x] P6 Longitudinal preflight + Survey Analysis page
- [x] P7 R Console
- [x] P8 R Package Manager
- [x] P9 Research extras (Likert sensitivity, teaching finder), migrations, docs, packaging, release audit
- [x] Published: pushed main + GitHub release v1.1.0 (2026-11-22)
- [ ] User: install on a clean Windows 10/11 machine (networking off)

### Baseline (2026-11-21): 152/152 v1.0 tests pass.

### Review (P1 + P2)
- 187/187 tests pass (152 baseline + 35 new: test_measurement 12, test_eda_categorical 20, test_gui_v11 3).
- New: `analysis/measurement.py` (suggestion rules, approval, `VariableTreatment`, `apply_treatments` view), `gui/widgets/{treatment_panel,variable_selector}.py`, `gui/pages/measurement_review.py`.
- Changed: `core/variables.py` (fields, Measure.BINARY), `core/dataset.py` (category order, measure guards), `core/importers.py` (annotate), `rbridge/codegen.py` (read/prepare split + treatment comments), `analysis/session.py` (two-level cache), framework/models/mixed/teaching/validation/comparison (treatments), builders (rankable slots, Pearson rule), eda (frequencies, crosstab, categorical plots), EDA + Analysis Builder + Dataset Explorer pages.
- Numerical checks: R_LTACTX/R_SHLT continuous-treatment regressions == numpy OLS on raw codes (1e-8); frequencies == pandas; crosstab chi²/expected/Cramér's V == scipy (1e-10); Spearman on ordinal == scipy; reversed category order flips rho; recorded script re-run == result (1e-12).
- HRS suggestion audit: 25 activity/health/satisfaction/agreement/difficulty/education scales flagged ordinal (with direction); special codes called out (R_COMP 7 "Don't do", R_DRINKN 99 "All day"); identifiers kept nominal; RAEDYRS/RAMEDUC/RAFEDUC flagged continuous.
- Deviation: ordinal predictors keep dummy coding (E4) so v1.0 results do not change.

### Review (P3 + P4)
- 205/205 tests pass (+8 test_association, +8 test_discovery_families, +2 GUI).
- P3: `assoc_table` (r×c χ² / Yates on request / Fisher / Fisher Monte Carlo; Cramér's V, phi) and `assoc_2x2` (event/reference/exposed/comparison chosen explicitly; live 2×2 preview in the form; sample OR + Woolf CI, conditional MLE OR + exact CI, RR + Katz CI, RD + Newcombe hybrid-score CI, phi; zero cells reported, Haldane only on request). Verified vs statsmodels Table2x2 / confint_proportions_2indep, scipy fisher_exact / odds_ratio / association. Conditional MLE OR agrees with scipy to ~1e-5 (both root-finders; R uniroot tol 1.2e-4).
- P4: SearchSettings.family/event/reference/treatments; family suggested but must be confirmed (GUI); ordinal = ordinal::clm, multinomial = nnet::multinom, focal = LR test of nested models (joint over contrasts for multinomial); parameter limit counts thresholds / (K-1)×p. Run records `coding` (family, focal test, event/reference, outcome order, treatments). New Analysis Builder regressions `ordinal_reg` (with nominal_test PO check) and `multinom_reg` (car::Anova LR); logistic gets an optional event category. Drill-down maps every family. LR statistics == statsmodels OrderedModel / MNLogit (1e-5 / 1e-4).
- Bugs found: `self.event` attribute shadowed QWidget.event() → access-violation crash (lessons.md); AppState and discovery never deleted their temp folders (hundreds of `statexplore_*` dirs filled %TEMP%) → cleaned on close / after runs.
- Limitation: resampling stability / procedure CV not offered for ordinal/multinomial searches yet (clear message).
- Environment: drive C: is full (≈0.6 GB free). Old v1.0 `dist/` (1.2 GB) is regenerated by the v1.1 build.

### Review (P5–P8)
- 237/237 tests pass (+12 test_mixed_families, +3 test_longitudinal_preflight, +6 test_survey, +9 test_console_packages, +4 GUI).
- P5: MixedSpec.family/estimator/inference/event/reference/nagq/gee_corstr. glmer (OR, Wald + LR term tests, conditional vs population-average predicted probabilities, singular/convergence), clmm (cumulative logit, direction, joint Wald terms), mblogit (PQL, disclosed as approximate, joint Wald), GEE (robust SE, working correlation, QIC, estimand warning), lmerTest inference = Satterthwaite / Kenward-Roger / LRT (ML refits). Unsupported combinations rejected with reasons. glmer and clmm match independent numpy Gauss-Hermite ML fits (R nAGQ = 25) to 2e-4; KR == pbkrtest::KRmodcomp; balanced-design df exact; LRT == statsmodels MixedLM ML; GEE == statsmodels GEE.
- P6: `analysis/longitudinal_preflight.py` (records, participants, availability by time, 1 vs 2+ observations, duplicates, unobserved waves → analysis range; slope/spacing notes) shown live on the Mixed page; availability table also computed in R inside every longitudinal script (reproducible). HRS: R_LTACTX unobserved in waves 1–6, range Wave 7–16. `analysis/survey.py` + Survey page: svydesign / svrepdesign, explicit lonely-PSU policy, domain analysis by subset(), means, proportions, crosstab + Rao-Scott, svyglm linear/logistic with design F tests; weights checked; longitudinal pooling refused without explicit confirmation; design variables only suggested from labels (HRS: none — R_WEIGHT is body weight). Means, proportions, regression SEs == closed-form stratified Taylor linearization (1e-10).
- P7: `r/console_worker.R` + `rbridge/console.py` + R Console page: highlighted editor, run/stop, clean vs persistent sessions, output/messages/warnings/errors, PNG plots, open/save .R, objects, loaded packages, clear/restart, explicit Import Resulting Dataset (diff → confirm → snapshot .sxp → new project with history). Each run recorded in the project.
- P8: `rbridge/package_manager.py` + dialog (R Console and Settings): inventory core/user/R-base, local .zip/.tar.gz only (repos = NULL), DESCRIPTION checks (platform, R version, dependencies with versions, core shadowing, compiler for source), manifest with SHA-256, removal guarded by reverse dependencies.
- Bugs found and fixed: preflight info changed v1.0 models' status (now notes); Python-computed tables broke script reproducibility (moved to R); single plot JSON-unboxed to a string; console error call showed the console's own eval(); no zip tool on Windows for test packages (zip in Python).

### Review (P9 / release 1.1.0)
- 247/247 tests (adds test_research_tools 4, test_backward_compat 5, test_acceptance_workflow 1).
- §17: `likert_sensitivity` (== statsmodels OLS / OrderedModel), `analysis/interpret.py` (brief interpretation on every Analysis Builder / mixed result; Copy tables), `analysis/teaching_finder.py` (+ Teaching Studio button).
- §18: PROJECT_VERSION 2; first save over a v1 file keeps `<name>.v1-backup.sxp`; genuine v1.0.0 fixture generated from a worktree of eb80db6; old results reproduce to 1e-9; status-bar notices.
- Exports show per-analysis treatments (Excel, Word; PDF via shared HTML).
- §23 workflow automated (24 steps, real GUI, HRS) — all PASS; docs/release-audit-v1.1.0.md.
- Packaging: console_worker.R was missing from the PyInstaller spec (caught before building); self-test extended to every new engine + R Console; frozen build and silent-installed copy both pass `--selftest --full`; clean uninstall.
- Docs: README (new sections, 4A measurement levels, limitations), spec-compliance-v1.1.md, RELEASE_NOTES_v1.1.0.md, DEVELOPER.md v1.1 notes, release audit.
- Not published: GitHub release/push is outward-facing → awaiting the user's decision.

---

# v1.2.0 Upgrade (specs: `StatExplore_v1.2.0_Upgrade_Master_Prompt.md` = **M**, `StatExplore_Exhaustive_Interaction_Combination_Enhancement.md` = **X**; started 2026-11-22)

Baseline: local main `1673df9` (= GitHub v1.1.0 release commit 99aeb93 + a docs commit; no local v1.1.0 tag).

## Design decisions (v1.2)
| # | Decision | Why |
|---|----------|-----|
| F1 | **One model row, many hypothesis rows.** Each fitted candidate keeps its v1.1 model row (status, n, params, AIC…) and gains `tests`: a list of typed hypotheses (`focal_interaction`, `interaction_term`, `joint_interaction`, `main_term`, `overall`, `structure`). Ranking tables list hypotheses; "All attempts"/"Model comparison" list models. Old rows get one synthesized focal test. | M §4.3/§7.2/§11, X §8/§10: never one unexplained p per multi-interaction model; never mix hypothesis types. |
| F2 | **Multiplicity family = test type within the run** (BH/Holm per family; provisional when partial). | M §7.2 "define multiplicity families by hypothesis type"; X §12. |
| F3 | **Canonical model spec** (`discovery/modelspec.py`): terms = frozensets, hierarchically closed, + required; key = sorted terms; parse/display formulas; counts: distinct predictors, main / 2-way / 3-way terms, total terms; fixed coefficients from R's design matrix; random-effect parameters separately. | X §2/§14; M §7.1 dedup `X1*X2 + X1 + X3` → `X1*X2 + X3`. |
| F4 | **Strategies** (single choice): `combinations` = every hierarchical set of interaction terms (order ≤ max order) on every predictor subset (default, X §3/§16); `focal` = v1.1 grammar (Focal / Subsets covariate modes kept); `factorial` = full hierarchical factorial per subset; `main` = main effects only. `include_main` adds main-effects-only models (all subsets) to focal/factorial and can drop them from combinations. Max interaction order 2 or 3 (4-way deferred). Default max predictors 6 (both specs). | Both specs; X Test C/E. |
| F5 | **Strict CI criterion uses typed CI metadata** per test: `ci_applicable` (same_estimand / joint / unavailable), `ci_scale` (coefficient / odds ratio), `ci_null` (0/1), `ci_method`, `ci_level`, `ci_effect_id` = `p_test_id`. Logistic/ordinal CIs stored on the OR scale. Only 1-df single-coefficient tests can qualify. | M §4.2, §9. |
| F6 | **Fit identity hash** replaces `CACHE_FIELDS`: view data signature (metadata, treatments, filters, derived, holdout) + family + resolved event/reference + participant/time/time type/structure + sample strategy + variable pool + max_params + conf + kind; cached rows also require identical R/package versions. Highlight/sort/alpha/correction never refit. | M §5 (v1.1 ignored event/reference). |
| F7 | `df2` for mixed fits → `n_groups`; LRT rows carry `lrt_df`; legacy lmm rows renamed on load. | M §9. |
| F8 | Longitudinal discovery = explicit **Study structure** (independent / repeated) + ID + Time + one locked structure per search (Workflow A) or a structure comparison with a locked fixed formula (Workflow B). Engines: lme4 RI / RS / uncorrelated RS, nlme RI / RS / AR(1) / CAR(1), mmrm (marginal, labelled), glmer RI/RS, clmm RI/RS, GEE (gaussian/binomial; robust Wald). Fixed-effect tests: ML LRT (Gaussian, GLMM, CLMM), Wald (GEE, robust). Multinomial repeated outcomes: refused with reason (deferred). | M §8. |
| F9 | Treatment panel shows **every** model variable with a status (eligible checkbox / already continuous / unavailable + reason), outcome always first; view toggle for all eligible dataset variables (preconfigured, applied only when in the model); acknowledgements invalidated when the variable's coding fingerprint changes. Built on `VariableSelector`. | M §6. |
| F10 | Milestone 1 (sorting, highlight, cache, labels, treatment visibility) gets a local `v1.1.1` tag; one installer build at v1.2.0. Publishing (push/release) waits for the user. | M §14; outward-facing. |

## Phases (gates = tests pass before moving on)
- [x] 0 Baseline: 247/247 on a clean worktree of 1673df9 (E:\sx_baseline); v1.1 sort bug reproduced (numpy scalars + NaN unsortable by Qt)
- [x] 1 Numeric sort proxy (missing last both directions), sort/filter/selection preserved; highlight toolbar (adj p default, raw, strict, off; α presets/custom; highlighted-only; counters; warnings separate); project persistence of highlight prefs
- [x] 2 Fit identity + provenance (run_id, candidate_id, model_id, signatures, cache reason); typed CI/test metadata; n_groups vs df; tests: event/reference/treatment/structure changes never reuse
- [x] 3 Variable Treatment Manager (outcome section, all predictors with status, all-eligible view, ack fingerprint) in Discovery + Mixed (+ any other users); HRS R_LTACTX/R_SHLT tests
- [x] 4 Canonical spec + counts; strategies (combinations/focal/factorial/main); R multi-test evaluation; families by type; result views (hypothesis-type filter, model comparison tab, columns Predictors "3 / 6", Model terms, Estimated parameters); X Tests A–L; M Test D
- [x] 5 Longitudinal setup UI (study structure, ID/time validation + preflight) and Gaussian structures (lme4 RI/RS, nlme AR1/CAR1, mmrm); Workflow B structure comparison
- [x] 6 glmer / clmm / GEE discovery; R reference checks
- [x] 7 Discovery → Teaching Studio / Mixed handoff (exact terms, refit labelled); "Compare with main-effects model"; adjustable manual-model limits; exports carry new schema
- [x] 8 Regression suite, docs (README, DEVELOPER, release notes, spec-compliance-v1.2, feature matrix), version 1.2.0, build + frozen self-test

### Review (v1.2.0)
- Tests: 247 baseline → **315** (new: test_v12_results_table 16, test_v12_discovery 28, test_v12_longitudinal 14,
  test_v12_gui 5, test_v12_manual_limits 5). Four v1.1 assertions updated for deliberate changes (df2 → n_groups,
  hypothesis-table column, default strategy, ordinal repeated outcomes now supported) + version-agnostic title.
- Reference checks: X Tests I/J vs statsmodels (joint F, 1-df F = t², CI, whole-model F, per-type BH); every
  longitudinal engine vs a direct R fit (lme4 RI/RS, nlme AR1/CAR1, mmrm US, glmer, clmm, geepack Wald);
  workflow B REML logLik vs lme4.
- Bugs found and fixed: v1.1 sort (numpy/NaN), v1.1 cache ignoring event/reference, v1.1 df2 = participants,
  v1.1 panel dropping outcome; during v1.2: R reduced-fit cache reused across resampled rows, fit identity missing
  the GLMM/GEE event, mmrm AIC convention, workflow B validated against strategy rules, interpretation crash on
  unlabelled terms, empty-cell check pre-empting the R-side failure message.
- Performance: 311k hypotheses — sort 0.09 s (was 100 s), search 1.3 s (was 239 s), frames ≈ 5 s (was 48 s).
- Deferred (documented in docs/spec-compliance-v1.2.md): discovery Satterthwaite/KR option; stability / procedure
  CV for longitudinal searches; M §13 extras beyond the study-structure selector and chance counts; four-way
  interactions; separate v1.1.1 build (milestone-1 content = commit 3ef839a).
- User steps: clean-machine install; publish decision (push + GitHub release).

---

# v1.3.0 (spec: `E:\Downloads\StatExplore_v1.3.0_Development_Prompt.md`, started 2026-11-23)

Baseline: main `a72ddeb` (= GitHub v1.2.0). Fixtures: `hrs_least_missing_1000 (2).sav` (byte-identical to the v1.0–1.2
fixture) and `hrs_least_missing_1000.csv` (same 16,000 × 168 data; blanks are single spaces).

## Root causes found before editing (P0)
| Defect | Root cause |
|---|---|
| P0-01 A ordinal → binary | `analysis/comparison.build` only knows lm/glm: any non-Gaussian ModelSpec is refitted as `glm(y == level[2])`. Ordinal/multinomial candidates reach it via Add to Comparison / Compare with main-effects. |
| P0-01 B CAR(1) → lme4 RI ML | `discovery/detail.candidate_from_row` drops the row's `structure`; `spec_from_discovery` then falls back to `s.structure` ("ri") and forces `method="ML"`. |
| P0-01 C GEE → lme4 | same as B (workflow-B GEE rows lose their working correlation). |
| P0-02 `struct = ""` | same dropped field; `candidate_tests()` has no structure tests (they are computed in Python after the run), so the export has `tests = list()`. |
| P0-03 "N interactions" | headline counts `sig_raw/sig_adj` over each model's *primary* test, whatever its type, and always calls them interactions. |
| P0-05 CSV blanks | `pd.read_csv` keeps `" "` as a string → whole column object → STRING/NOMINAL. 144 HRS columns differ from the .sav. |
| P1-01 nlme blocked | `spec_from_discovery` sets `inference="lrt"` for every Gaussian model; validation rejects lrt for nlme/mmrm. |

## Design decisions (v1.3)
| # | Decision | Why |
|---|----------|-----|
| G1 | **`ModelDescriptor`** (`analysis/descriptor.py`): one serializable record built from a discovery row + run (family, engine, link, outcome levels/order/event/reference, terms, required, ID, time, time type, structure + time-index semantics, estimator ML/REML, sample vars, n, n_groups, logLik/AIC/BIC, parameter counts, warnings, tests). Every handoff (Full Analysis, Add to Comparison, Compare with main-effects, Mixed, View code, reports) is built from it, and the refit is checked against it (n, logLik, AIC within tolerance) with a visible "identity verified / differs" note. | P0-01 one authoritative descriptor; refits disclosed and verified. |
| G2 | Model Comparison fits each family with its own engine (lm / glm with the descriptor's event / ordinal::clm / nnet::multinom); refuses mixed families, different event/reference/order; LR tests only for nested models on identical rows. Longitudinal candidates are not sent to the single-level comparison: a specific message points to Discovery's model-comparison tab (same rows) or Mixed. | P0-01 A, P0-04. |
| G3 | Workflow-B candidate export = setup + fits of every structure the reported comparisons need + explicit LR/mixture test code; struct always the candidate's own id. Exported data reference = relative `data/<name>.csv` written next to the script with only the analysis columns (+ instructions); no AppData paths, no level vectors of ID columns. | P0-02. |
| G4 | Headline counts are per hypothesis family; "interactions" = individual + joint + focal interaction families only; covariance-structure wording; Holm count shown too. | P0-03. |
| G5 | CSV/XLSX: whitespace-only cells → NA, numbers trimmed; count of normalised cells recorded per column in the source options and shown. Measurement inference: numeric with ≤ 2 values → nominal (as before); integer-valued with 3–9 distinct values and no labels → nominal + flagged for review (rule 6: numeric coding alone is not continuous); else continuous. Stored project levels are never re-inferred. | P0-05. |
| G6 | Mixed handoff: inference default per engine (lme4 Gaussian → LRT on ML; nlme/mmrm → model's own df with ML/REML kept from the origin); validation messages explain KR is implementation-specific. | P1-01. |
| G7 | UI-28: discovery results area becomes a vertical splitter (tables / collapsible selected-model details pane); configuration and preflight in a horizontal splitter; sizes, collapsed states and column widths saved with QSettings; Ctrl+F find bar in code and report views; double-click opens details; copy table as CSV. | P2-02, UI-28. |

## Phases (v1.3)
- [x] 1 Baseline (315/315 on clean worktree E:\sx_v120_base) + pre-fix reproductions on HRS (Fixtures A, D, E; P0-01 A/B, P0-02, P0-03, P0-05) — E:\StatExplore_v1.3.0_Testing\reproduction_steps
- [x] 2 P0: descriptor + identity checks (G1), per-family Model Comparison (G2), structure-preserving exports with comparisons + portable script/data (G3), family headline (G4), CSV typing (G5)
- [x] 3 P1: nlme inference default (G6), time-index labels + observed waves + gap compression, usable/intermittent counts, MAR wording, model-based predictions, parameter columns + Estimation, interpretation wording, timeouts, nominal_test reason, GEE QIC, multinomial categories
- [x] 4 P2/UI-28: searchable dropdowns, pins, excluded-outcome reasons, find bar, Copy CSV, column menu/persistence, details pane + splitters, Mixed preflight pane, filter scope, strict note, budget history (G7)
- [x] 5 Tests (tests/test_v13.py), docs (README 5A, RELEASE_NOTES_v1.3.0, spec-compliance-v1.3), version 1.3.0
- [x] 6 Build installer + frozen self-test (pass); published v1.3.0 (push + GitHub release) on the user's go-ahead

### Review (v1.3.0)
- Tests: 315 baseline → **345/345** (tests/test_v13.py: 30; HRS fixtures A, D, E included). Two v1.2 GUI assertions updated for deliberate wording/column changes.
- Pre-fix reproductions confirmed every P0 root cause on HRS (repro_p0*.txt); the engines' numbers were already right (Fixture D AR(1) 20512.788 / CAR(1) 20540.106 / indep 20640.342; Fixture E p .7863; Fixture A 16/0, 5/0, 9/3, 18/14) — the defects were in transfer, export, reporting and import.
- Post-fix: every transfer verified against its origin (n, logLik, AIC); CAR(1) export sourced independently reproduces n 3901 / AIC 20540.106 / logLik −10264.053 / k 6 + the covariance LR test from .sav and .csv; HRS CSV now = SAV for all 168 columns.
- Found along the way: GEE QIC always NA in discovery (scope bug), holdout column broke the one-per-line load script (caught by tests), import heuristic needed time-name / negative / decimal exceptions.
- Limitations and open items: docs/spec-compliance-v1.3.md §4.

---

# v1.3.1 maintenance (spec: `E:\Downloads\StatExplore_v1.3.1_Developer_Prompt_Complete.md` = **S**, inventory
`StatExplore_v1.2.0_to_v1.3.0_Test_Inventory.md`; started 2026-11-23)

Baseline: main `a7bae5e` (= v1.3.0 + build-dir commit). Clean worktree `E:\sx_v130_base`. Fixtures: HRS `.sav`/`.csv`
byte-identical to v1.3.0's; `StatExplore_v1.3.0_Whitespace_Regression_Fixture.csv` (12×5, CRLF, tab cell).
Work/evidence folder: `E:\sx_v131_work` (kept out of the repo: health data).

## Root causes found before editing
| Defect | Root cause |
|---|---|
| STAT-15 dashes | `ordinal::nominal_test()` refits each term by `try(update(object, nominal = ...), silent = TRUE)`; `update()` re-evaluates the stored call (`data = sx_d`) outside our scope → "object not found", swallowed → NA rows. Same bug class as GEE QIC (lessons.md). Main-effects models fail too. Plain top-level R works (HRS W16 n917: RAGENDER p .4235, R_DEPRES p .8084). |
| STAT-16 BIC .004 | Discovery `_row()` recomputes BIC as −2ℓ + log(**n**)·k for every mixed engine; `BIC()` for REML `nlme` uses `attr(logLik, "nobs")` = n − p. 6·(log 3901 − log 3898) = 0.0046. |

## Phases
- [x] 1 Baseline suite on clean worktree (345 expected) + pre-fix reproductions (STAT-15/16)
- [x] 2 STAT-15 explicit per-term PO tests with reasons + global test; STAT-16 native nobs; P1-MODEL/TIME/EXPORT/SEARCH audits + fixes
- [x] 3 UI-28/29/30/31/32/33/34
- [x] 4 Provenance panel, p-value display, other §6 items as time allows (staged separately)
- [x] 5 Tests 26–35 (tests/test_v131.py), historical regression (HRS), traceability matrix, screenshots, docs, version, build on E:, frozen self-test

### Review (v1.3.1)
- Baseline 345/345 (clean worktree `E:\sx_v130_base`). New `tests/test_v131.py`: 28 tests (Tests 26-35), all pass incl. HRS.
- Root causes confirmed before editing (logs in `E:\StatExplore_v1.3.1_Testing\logs\*_before_v1.3.0.txt`): STAT-15 7/7 PO rows NA; STAT-16 BIC 20550.401 / 20577.720 vs native .397 / .716.
- Found during audits: per-model AR(1) index built before row filtering; Measurement-Review-independent selector bar forcing ~390 px (settings overflow at 1366 px, also in 1.3.0); auto layout overriding user divider drags; header min width lost on restoreState from older saved layouts.
- HRS evidence: cross-module 7/7 identity verified; exports from .sav and .csv 5/5 each self-verify in clean R (RI, AR1, CAR1 + LR, ordinal, multinomial).
- Not verified (configs not recorded): stage 6B, glmer n≈9874, clmm reduced panel AIC 8427.137, "cap 5 screens 16 of 20". Real-monitor DPI check: user.
- Docs: RELEASE_NOTES_v1.3.1, spec-compliance-v1.3.1 (traceability, §5.1/5.2 tables, limitations, run/install/rollback), README §10.
- Not committed / not published: awaiting the user.

---

# v1.3.2 (package `E:\Downloads\StatExplore_v1.3.2_Developer_Package`, master = 01; started 2026-11-25)

Baseline: tag v1.3.1 = 9153b96dc50f6678083753de43e207e091ab5dce (= archive commit marker; source archive not supplied,
so its SHA-256 cannot be checked). Clean worktree `E:\sx_v131_base` (r/library junction). Work/evidence: `E:\sx_v132_work`
(package copy in `pkg\`, SHA256SUMS verified OK). Independent references: `pkg\reference_run_001` (R 4.6.2; 353/353
selected historical targets PASS, 101 documentary; 1 reference fit fails in both optimizers: CD_Irregular 2L RS AR1).

## Design decisions (v1.3.2)
| # | Decision | Why |
|---|----------|-----|
| H1 | **One covariance-structure builder** (R helpers in the load-script header: `sx_re_lme4`, `sx_re_nlme`, `sx_cor_nlme`, fresh pd/cor objects per call) used by standalone Mixed, its comparisons, Discovery A/B and every export. Random type RI/DIAG/RS × residual Independent/AR1/CAR1 × optional cluster; clustered nlme = `list(sx_cluster = pdDiag(~1), sx_id = pd*(...))`, correlation grouping `~ t | sx_cluster/sx_id`. | STAT-21 root cause: three generators, slopes dropped the cluster. |
| H2 | Discovery structure keys stay (`ri`, `rs`, `rs_uncorr`, `ar1`, `car1`, `nlme_*`, …) + new `diag_ar1`, `diag_car1`, `rs_ar1`, `rs_car1`, `nlme_diag`; a candidate also carries `clustered` (bool). Settings gain `cluster`, `id_policy` (global / local), `cluster_compare` (B only, exploratory, off). Old keys/IDs unchanged → old projects and candidate IDs stay valid. | Deterministic IDs; 18 required combinations. |
| H3 | Participant key: clustered → composite `sx_id` = length-prefixed `(cluster, ID)` factor in (cluster, ID) order; global policy refuses an ID in 2+ clusters (crossing/migration) with the offending IDs; local policy declares nested labels. Missing cluster = excluded row (counted). Cluster-off exploratory fits keep the same composite IDs and rows. | 04 participant identity. |
| H4 | **Model identity v2** (`sx_identity()` in R, SHA-256 via `tools::sha256sum`, schema version recorded): ordered row IDs (source row numbers), row set, response values+levels, fixed design matrix (canonical column names, %.17g), grouping codes, factor coding; plus a canonical spec record. Verification = semantic first (any fingerprint difference → `mismatch`, listing which), then numeric (logLik/AIC/BIC) separately; missing fingerprints → `unverifiable`; refit error → `refit failed`. n / IC equality is never enough. | STAT-22 P0. |
| H5 | Historical runs snapshot the dataset view (variable metadata, derived, filters, holdout, treatments). A transfer whose current view differs is blocked with the differences named; the user may (a) rebuild the original view from the snapshot (same source bytes only) and refit, or (b) run an explicitly *new* analysis under current settings (labelled, never "verified"). | STAT-39 / CD-09. |
| H6 | **One LR-test service** (Python `analysis/lrtest.py` + R twin `sx_lr_test` in helpers, cross-checked by tests): reference distribution chosen by the hypothesis (RI→DIAG 0:1 mixture; RI→RS 1:2 mixture; DIAG→RS χ²1 only with interior variances; indep→AR1 χ²1; indep→CAR1 0:1 mixture; cluster off→on 0:1; AR1 vs CAR1 and simultaneous changes: no LR, IC only); |LR| ≤ 1e-6 negative → 0 with raw kept; material negative / non-finite / df ≤ 0 → no p, reason; either fit flagged → provisional. | STAT-17/23/41. |
| H7 | **One diagnostics extractor** `sx_diag(fit)`: optimizer + attempts, opt code, lme4 check code/messages, warnings (dedup identical text only), lme4 isSingular, nlme per-block relative covariance (min eigenvalue of G/σ² < 1e-6 or eigen ratio < 1e-6 or |r| > 0.999 → near-boundary; non-PD → singular), apVar status, Hessian messages. Status set: clean / warned / singular / near_boundary / failed / unknown. Retry nlme with optim only on optimizer errors; structural errors are not retried. | STAT-18/32. |
| H8 | R² = direct Gaussian decomposition (var(Xβ), Σ levels mean diag(ZGZ'), σ²) or NA with reason; never the package fallback that drops random variance. | STAT-45. |
| H9 | Family-aware comparison capability matrix (Gaussian ML/REML rules; GLMM/CLMM ML Laplace LR; GEE robust Wald (geepack anova) + QIC/QICu/CIC, never LR/AIC; mblogit none). Unsupported → disabled with reason. All-failed / single-success comparisons are explicit. | STAT-19/25/33/34. |
| H10 | Clustered Discovery validation (CD-11): holdout by organization (default when ≥ 10 clusters), participant, or forward time; whole search on training rows; holdout untouched; too few groups → unavailable, no row split. | CD-11. |
| H11 | Generated code: export bundle = script + consented analysis-columns CSV + manifest (SHA-256, package versions, spec, provenance) with relative paths and data/row assertions; refuses to claim reproducibility when the data file is absent. | STAT-36. |
| H12 | Developer runner `tools/sx_regress.py` (no user mode): runs references + app adapters, writes machine-readable results with PASS/FAIL/BLOCKED/SKIPPED/NOT RUN/NOT APPLICABLE, nonzero exit on any mandatory non-pass. | 05 runner. |

## Phases (v1.3.2)
- [x] 0 Baseline: suite on clean worktree, references (done), reproduce STAT-21/22/44/45/17/18 on v1.3.1 with fixtures
- [x] 1 Identity: STAT-22/39/40 (H4, H5), migration of old rows → unverifiable
- [x] 2 Construction: STAT-21 (H1–H3), STAT-17/19/20/33 (H6, H9)
- [x] 3 Diagnostics: STAT-18/32/34/41/44/45, STAT-23 (H6–H8), plot isolation
- [x] 4 Clustered Discovery A/B (04, matrix 12), UI-54/56, CD-01..12
- [x] 5 Reporting/UI: remaining STAT-24..30/35/36/38/42/43/46, UI-28..57
- [x] 6 Regression runner, full suite, references vs app, build on E:, frozen self-test, docs, ledger, release

### Review (v1.3.2)
- Baseline 373/373 (clean worktree). Final: 424 pass + 1 screenshot-only skip; runner 68/68 mandatory gates PASS
  (5 wording items N/A → manual checklist; clean VM and physical 150 % DPI = owner steps). Frozen self-test OK.
- Independent references regenerated on identical bytes; 353/353 historical targets reproduced.
- Root causes: STAT-21 three divergent random-part generators; STAT-22 identity = n/IC; STAT-44 postVar list;
  STAT-45 package R² fallback; STAT-46 RI count overwritten by an unmapped tests frame; UI-42 status text not in the
  frame; UI-31 grouping only on 2 of 8 lists.
- Performance: identity fingerprints first cost +268 % on cross-sectional searches (R's sha256 is slow); fixed by
  per-variable caching → +19 %.
- Evidence: docs/v1.3.2/, E:\sx_v132_work, E:\sx_v132_runs.

---

# v1.3.3 (package `E:\Downloads\StatExplore_v1.3.3` = MASTER_PROMPT + 01..07; started 2026-11-25)

Baseline: tag v1.3.2 = ff7b4f3c9b38a63e5c67f033eb4454872f99e6e7 (HEAD 93bc432 = + README only). Clean worktree
`E:\sx_v132_base` (r/library junction). Work/evidence: `E:\sx_v133_work` (package copy `pkg\`, SHA256SUMS OK).
Independent references (`pkg\reference\*.R`, R 4.6.2, all four scripts exit 0; 8 flagged fits = apVar / singular,
expected): 43B ML logLik −1647.9521623673, LR 63.5209122009, p 1.5867e−15; REML AIC 3324.0788 — match 07 anchors.

## Gate 0 reproductions on v1.3.2 (real Qt + R, `repro\repro_p0.py`, `repro\repro_48c.py`)
| Item | Result on v1.3.2 | Root cause |
|---|---|---|
| STAT-47 / V133-STATE-01 | after transfer the Interactions combo shows **None** | `fit_spec` puts the candidate's exact terms in `MixedSpec.terms` with `interactions="none"`; the form has no term editor |
| V133-STATE-02 | Fit unchanged / trajectories 40→20 + Fit → AIC 3377.425 = **reduced** model, identity none | `_fit` rebuilds the spec from widgets (`_spec()`): `terms`, `descriptor`, `source`, `sample_vars` dropped |
| V133-STATE-03 | ML→REML + Fit → REML reduced model | same |
| V133-STATE-04 | provenance/identity gone after any refit | same |
| V133-STAT-01 | time comparison after a transfer drops TIME×GROUP (k 7 vs 8); AR(1) kept in both tested routes (manual form, A and B transfers on 46A). The reported "independent lme4" substitution did **not** reproduce on ff7b4f3 (logged with inputs); variants are now verified from the fitted objects anyway | `_compare` also uses `_spec()`; with explicit terms, time-form variants would not remap time terms |
| V133-STAT-02 | 45A local IDs: preflight 8 participants / 48 duplicates | `preflight()` groups on the raw ID column |

## Design decisions (v1.3.3)
| # | Decision | Why |
|---|---|---|
| J1 | **ModelDraft in the Mixed workspace**: the page owns `origin` (immutable MixedSpec + descriptor from a transfer), `draft` (MixedSpec) and `fitted` (last FittedSnapshot spec). Widgets are a projection of the draft (populated under a binding guard, no handler mutates it). `_spec()` = draft + widget edits; terms always explicit. | 01 §1–2, STAT-47 |
| J2 | **Fixed-terms editor**: checkable list of every main effect and every eligible 2-/3-way term; presets (None / Time × each / All two-way) materialize term sets with a preview of additions/removals; an imported set shows "Custom". Hierarchy enforced (warn + block a missing lower-order term). | V133-STATE-05 |
| J3 | **Spec diff + lineage**: Fit compares the requested spec with the origin's canonical spec (plot settings excluded). Equal → origin kept, verified against the descriptor. Different → status "modified from origin" with the field-level diff, lineage kept, never "verified". "Return to origin" restores the origin draft. | 01 §1 identity |
| J4 | **Fitted-vs-requested check**: R returns the fitted object's actual fixed term labels, engine/class, random/grouping, correlation class, estimation method; Python compares with the requested canonical spec; mismatch → result FAILED with both shown. | 01 §1 "inspect actual fitted object" |
| J5 | **Comparisons keep the model**: every variant keeps terms (time terms remapped to the time form), random part, residual correlation, cluster, ID policy; the method change (REML→ML) is stated before and in the result; each variant row shows the fitted engine/random/residual/cluster read back from R and fails closed if it differs from the request. | V133-STAT-01 |
| J6 | **Composite participant key in preflight**: with a cluster, participant = (cluster, ID) in both policies; counts, duplicates, gaps and sizes on that key after complete-row restriction; label "composite (cluster, ID)". | V133-STAT-02, UI-04 |
| J7 | **AMD validation engine** (`discovery/validate.py`): Python builds a deterministic split manifest (numpy PCG64(seed), stable row IDs + composite group keys) for holdout / grouped K-fold (repeats) / bootstrap; targets independent rows, new participant, new cluster, new participant within existing cluster; fixed-candidate or full-pipeline (train-only search + prespecified selection rule); R fits with the search's own model helpers, predicts per target (population / cluster-conditional), returns per-row predictions and per-fold metrics; Python aggregates (observation- and group-weighted), selection/sign stability with both denominators. Stored with the run (project), exported as CSVs + R script. | V133-VAL-01, 02 §2 |
| J8 | **Portable Full Analysis bundle**: script with relative paths + consented data CSV + manifest (versions, provenance, identity, effective spec) + README; the script asserts data hash, rows, design columns and results; AMD manifest gets the same fields. | V133-EXP-01..04 |

## Phases (v1.3.3)
- [x] G0 baseline worktree, references run, P0 reproductions
- [x] G0 baseline suite result recorded (424 + 1 skip after rerunning 4 memory-exhaustion failures)
- [x] G1 J1–J4 model draft / term editor / diff / fitted-vs-requested (STAT-47 family) + tests
- [x] G2 J5 comparisons, J6 preflight, 18×2 matrix vs references, GLMM/CLMM/GEE vs references, diagnostics injection
- [x] G3 J7 validation engine + AMD UI, Test 51 grammar/adjustment/cancel-resume tests
- [x] G4 J8 bundles, UI items (V133-UI-01..09), persistence, benchmarks (+ J9 prompt cancellation)
- [x] G5 runner + gates, full suite, build on E:, frozen self-test, docs, disposition report, release

| J9 | Cancel kills the R workers of running discovery batches; interrupted candidates are not recorded; n_done = contiguous prefix; resume skips existing rows. | Benchmark found 369 s cancel latency (also in 1.3.2). |

### Review (v1.3.3)
- Tests 425 → 493: final runner 492 pass + 1 screenshot skip, 0 fail; 97 gates PASS (3 owner-only NOT RUN, 5 N/A
  wording). New: tests/test_v133.py (matrix 36 obligations + 18 standalone vs independent R; STAT-47 GUI; 48C; 45A;
  validation oracle/leakage/bootstrap/GEE/rows; bundles; history; diagnostics; Test 51), tests/test_v133_gui.py.
- Root causes: Full Analysis refit from widget defaults (STAT-47 + time comparison); raw-ID preflight; AMD dialog
  without result (null manifest); sx_diag declared ordinal for every model; cancel waited for batches.
- Found during the work: nlme corAR1 → corARMA(1,0) with index gaps; lme4::nobars deprecation warning downgraded
  clean fits; 'All two-way' + quadratic listed time × time²; TIME could be required and enter through Time × each.
- Not reproduced: 48C "AR(1) → independent lme4" (all tested routes kept AR(1) on ff7b4f3); hardened anyway.
- Evidence: docs/v1.3.3/, E:\sx_v133_work, E:\sx_v133_runs, E:\sx_v133_bench. Owner steps: clean offline VM,
  physical 150 % DPI (docs/v1.3.3/manual_acceptance_v1.3.3.md).

---

# v1.3.4 (handoff `E:\Downloads\StatExplore_v1.3.4_Developer_Handoff`; started 2026-11-27)

Baseline: tag v1.3.3 = 90305ec (spec names df24932: the code is identical, 90305ec only adds evidence text to
docs/v1.3.3/evidence_report_v1.3.3.md). Branch `release/v1.3.4`. Clean worktree `E:\sx_v133_base` (r/library
junction). Work/evidence: `E:\sx_v134_work` (handoff copy `pkg\`, `handoff_SHA256.txt`). Fixture hashes: 43B MD5
15b557b5… = owner record; Null_13 sha256 2975c585… = 52D project source. Owner decisions (2026-11-27): clean-VM install
and physical DPI deferred as owner steps (simulated DPI + same-machine frozen/offline evidence, labelled); 47A–D draws
regenerated with the deterministic v1.3.3 splitter and checked against the owner's per-draw evidence (labelled
reconstructed). 2026-11-27 amendment to V134-017: no VM required; physical DPI and clean-machine install are
separate owner-approved deferrals if unavailable; never reported as PASS; they do not block other gates.

## Gate 0 runtime reproductions on v1.3.3 (E:\sx_v134_work\repro, logs)
- 51H3: regenerated draw manifest == owner export (32,000 rows); baseline selections == owner app [17,13,13,...]
- 47B3: config = participants-in-clusters, rs_ar1, local IDs, seed 133 (draw-1 logLik -1671.83698173322 vs owner
  -1671.83698173324); baseline selections and 7 failed draws == owner app

## Root causes found in Gate 0 (source; runtime reproductions in docs/v1.3.4/evidence)
| ID | Root cause |
|---|---|
| V134-001 | `sx_cache_for` keys the reduced/null cache by rownames only; `sx_val_boot` renames every draw b1..bn, so a 10-draw chunk reuses draw 1's reduced fits |
| V134-002 | `sx_lr_test` computes log p but `sx_compare` keeps only `p`; F / Wald tests never compute it; BH/Holm/ranking/selection on ordinary p |
| V134-003 | `stability_table` groups by display label; labels are not unique |
| V134-004 | validation pool = `run.rows` non-invalid (outcome- and stop-dependent); early stop not replayed |
| V134-005 | `sx_fit_model` GEE uses global `sx_disc_corstr` (first structure) for every structure |
| V134-010 | reduced-model flags appended to the row; batch-level warning handler attributes any fit's warning to the row; a cache hit emits no warning |
| V134-011 | `sx_val_coef` returns `cols[1]` |

## Plan
- [x] G0 baseline suite + red reproductions (001/002/003/004/005/009 + 007 counts)
- [x] G1 fit context + content-keyed, per-sample caches; log-domain inference/adjustment/ranking; GEE corstr + readback + QIC/QICu/CIC; comparability; FIT_RULES 4; legacy-identity no-reuse
- [x] G2 candidate identity in stability; training-only pipeline with replayed stopping; time-eligible grammar (opt-in); validation manifest identity/realized sizes/portable script; per-fit diagnostic attribution; multi-coefficient estimands; workload caps
- [x] G3 resume after reopen (reason states); Educational vs Complete R code; audit JSON + report; migration
- [x] G4 candidate reordering; teaching wording; code Ctrl+F; DPI simulation
- [x] G5 full suite + references + benchmarks + build + frozen self-test
- [x] G6 docs (register, evidence report, release notes), release

### Review (v1.3.4)
- Tests 493 -> 538 (537 pass + 1 screenshot skip); 44 new tests, 37 red on v1.3.3. Register 111 rows: 103 PASS,
  5 N/A, 3 NOT RUN (owner-approved deferrals). Frozen self-test OK. Benchmarks within 20 % (54B +5.7 %); 51H3
  bootstrap 48 -> 79 s because wrong cross-draw reuse is gone.
- Not reproduced: V134-009 greyed Resume (saved project reopens resumable on v1.3.3 too). Partial: 47C exact counts
  (settings not supplied). Evidence: docs/v1.3.4/, E:\sx_v134_work.

---

# v1.3.5 corrective patch (prompt `E:\Downloads\StatExplore_v1.3.5_CORRECTIVE_PATCH_MASTER_PROMPT.md`; started 2026-11-27)

Baseline: tag v1.3.4 = dd7313aebfaf8991e4b921feb42a3a37cf355fe6 (verified); source zip SHA-256 860b62cf… matches the
prompt. Branch `release/v1.3.5`. Clean worktree `E:\sx_v134_base` (r/library junction). Work/evidence `E:\sx_v135_work`.
Handoff reused: `E:\Downloads\StatExplore_v1.3.4_Developer_Handoff` (50 files hashed in logs/G0_handoff_SHA256.txt).
Owner decision 2026-11-27: clean-machine install deferral APPROVED for v1.3.5 (explicitly, in this session); physical
DPI recorded NOT RUN (no VM required).

## Design decisions (v1.3.5)
| # | Decision | Issue |
|---|---|---|
| K1 | One R primary-score helper `sx_primary_logp(r)` (log tail of tests[[1]], NA when withheld / not ok) used by the legacy stability + procedure CV and the AMD selector; legacy thresholds/argmin on log p; p kept for display + log10 column | 01 |
| K2 | `discovery_ranking` maps every p column to its log twin (p, p_adj, p_bh, p_holm); adjusted rankings are within test-type family; ties: raw log p, idx, test id; -inf (unknown magnitude) labelled; GUI log10 column sorts -inf first | 02 |
| K3 | `DiscoveryRun.compatibility()` = one resume gate: fit rules, engine provenance, fit identity, grammar, data signature, row keys/indices/progress; worker versions of ALL workers checked in `execute` before any mutation; refusal leaves the run untouched; `restart_from(run)` = new search (new ID, parent link) refitting everything | 03 |
| K4 | Minimum CANDIDATE predictors applies to the focal strategy (pairs/triples/subsets); GRAMMAR 4; grammar_problem covers it; label says "candidate (required not counted)"; disabled for workflow B | 04 |
| K5 | Fixed-candidate validation resolves the saved row (focal/covariates/kind/inter/structure) and verifies its key; no enumeration; R verifies the fitted terms; pipeline validation refuses on grammar change or pool-key mismatch | 05, 08 |
| K6 | Validation pool scopes: original / cumulative (default for mode D) / space / prefix; from declared execution budgets; adaptive + truncated-continuation disclosure; legacy `declared` = original | 06 |
| K7 | Audit: `historical` block from the run's snapshot (never current file); optional labelled `current_context`; validation/portable export refuses runnable bundles unless the current view reproduces the search signature (or rebuilt original) — else metadata-only | 07 |
| K8 | Dispatch checks cancel/deadline before every batch (cached or not) and before committing cached rows; injectable monotonic clock; precedence cancel > deadline > budget > exhaustion | 09 |
| K9 | Validation workload = conservative uncached bound (exact per-candidate plan for a materialized pool, analytic bound otherwise) + retry/aux factors; hard R-side fit-invocation cap with a budget condition; counts used/retries/aux/cache hits | 10 |
| K10 | Reproduction script binds and checks predictions, folds (sizes), selections+keys, bootstrap coefs, trace; per-check CSV + nonzero exit; required-file presence by mode; NA-safe failed-draw comparison | 11 |

## Plan
- [x] G0 baseline suite on dd7313a + red reproducers for 01–11 (E:\sx_v135_work\repro)
- [x] G1 K1 K2 K3 K4 K5 + tests
- [x] G2 K6 K7 K8 K9 K10 + tests, GUI messages
- [x] G3 full suite, independent R refs, benchmarks, build, frozen self-test
- [x] G4 docs/v1.3.5 (register, traceability, evidence, methods, acceptance 55–61), release

### Review (v1.3.5)
- Baseline 537 + 1 skip; red: tests/test_v135.py 71 fail on dd7313a. Final 747 pass + 1 screenshot skip, 0 fail.
  Register: 11 AUD + 3 discovered PASS; 17 V134 groups + 92 inherited PASS. Benchmarks within ±3 %. Frozen self-test OK.
- 52D is now refused (fit rules 3) with 'New search from this one'; v1.3.4 tests expecting its resume were updated.
- 55L fixture (n 6000) for legacy underflow: 51C/54B are longitudinal (legacy workspace is single-level).
- Open: physical DPI NOT RUN; clean install = owner-approved deferral; in-place upgrade = owner step.

---

# v1.3.6 corrective patch (handoff `E:\Downloads\StatExplore_v1.3.6_Developer_Handoff.zip` + supplement; started 2026-11-28)

Baseline: tag v1.3.5 = b7610a0 (source zip 20376a44… = tag tree, 339 files byte-identical; 21f698a→b7610a0 docs only).
Branch `release/v1.3.6`. Clean worktree `E:\sx_v135_base`. Work/evidence `E:\sx_v136_work` (pkg\ = extracted handoff).
Owner decisions 2026-11-28: clean-machine install = owner-approved deferral (standing, never ask again); release as a
normal "Latest" GitHub release. Physical DPI stays NOT RUN (no new approval).

## Design decisions (v1.3.6)
| # | Decision | Finding |
|---|---|---|
| M1 | `core/identity.py`: content identity schema 3 = SHA-256 over canonical typed columns (kind, little-endian float64 bits / int64 datetimes / length-prefixed UTF-8 text, null mask), column names+order, row count/index, source format + parse options (sheet, delimiter, encoding, reshape) + source file SHA (conservative). Cached per Dataset ONLY for the same raw object (`is`) + shape/dtype guard; raw is immutable by contract (all writers make new Datasets) | 06 |
| M2 | View identity = content id + variable metadata + derived specs + filters + holdout spec + REALIZED filter/holdout masks + derived values; `data_signature` = view identity (schema 3); `fit_identity` identity_schema 3; runs record `identity_schema` 3; legacy (<3) runs are UNVERIFIED: no cache, resume, rebuild or runnable reproduction; history viewable; "New search from this one" | 06 |
| M3 | Snapshot schema 3 adds `content_id`; `rebuild` only after the current content id equals it; `context` compares content ids, never only the source file hash | 06 |
| M4 | RSession: no `id(ds.raw)`; worker data keyed by content id + CSV SHA-256 of the bytes written; every result gets `analysis_provenance` (schema 1: content id, view id, input CSV SHA-256, rows, script SHA-256, snapshot) | 06/07 |
| M5 | Historical export resolver: regenerate the full worker-input CSV from the current view, else from the snapshot rebuild (content id must match), and compare its SHA-256 with the provenance; else refuse (results/report only + reason). One sub-bundle per result (own script/data), never one shared data.csv | 07 |
| M6 | `export/bundle.py` transaction: every export goes to a NEW child folder (never reused), staged in a hidden sibling and renamed on success; cleanup on failure; a central registry is the only writer API; analysis data only via `tx.write_data` and only with explicit consent; inventory check: no unregistered or undeclared data file; hash scratch outside the bundle; manifest `bundle_kind` = results-only / code-only / runnable | 03 |
| M7 | Reports: explicit per-export data consent (default No); R/Py scripts per result in their own sub-bundle via the portable writer | 03/07 |
| M8 | Validation ledger: immutable plan (parts), attempts log, committed chunks only after a validated response; uncertain chunks after errors; counters lower-bound/unknown; R budget `denied` flag (any denial in a part → that part `budget`); status from evidence: complete iff every planned part committed and succeeded and no denial (used == cap is complete); stop before dispatch when remaining = 0 and work remains | 04/05 |
| M9 | Reproduction: replay committed chunks only; split/draw manifests verified per scope: committed vs replay, pending vs embedded plan; `execution_ledger.csv` verified exactly; coverage reported (never "complete" for partial) | 04 |
| M10 | Typed evidence: Python writes every evidence CSV from a declared schema (fixed columns, round-trip floats, Inf/-Inf, '' = missing), header-only when empty; generated R reads all as character, parses per declared type (int/num/text/bool), signed infinities, malformed → FAIL, missing only where the schema/reproduced status allows; length-prefixed composite keys; `sx_add_chk` NA → FAIL, NOT APPLICABLE only when declared | 01 |
| M11 | Independent recomputation in R: stability + estimands from reproduced draws/coefs + declared pool (index/key/label from setup) + embedded alias map for coefficient labels; realized sizes from manifest + R grouping; ID partitions (app participant/cluster keys ↔ R groups) bijective; trace df/ref loglik/flags/rows; folds/boot reasons, flags | 02 |

## Plan
- [x] G0 baseline suite on b7610a0 (747 + 1 skip) + red reproductions 01–07 (auditor scripts 9/7, 6/2, 13/4; real R 04/05/06/07, script-R 01/02)
- [x] G1 M1–M7 (identity, provenance, export transactions, consent) + tests incl. real R, GUI, migration
- [x] G2 M8–M11 (ledger, budget, typed verifier, independent recomputation) + tests incl. real-R tamper suite
- [x] G3 full suite (818 + 1 skip), build 090d120, frozen + installed upgrade checks, acceptance kit 131/131, benchmarks
- [x] G4 docs/v1.3.6 (register, traceability, evidence, methods, acceptance 55–61), release

### Review (v1.3.6)
- First full run 812 pass / 6 fail (schema required train_score for fixed candidates; reason order; 3 test mistakes);
  final 818 pass + 1 screenshot skip. Register 138 rows all PASS, 607 exact test-node links (12 unlinked + 5 ambiguous
  inherited requirements resolved). Real-R red on v1.3.5 for 04/05/06/07 and 10/10 tampers accepted (01/02).
- Found: V136-D1..D6 (portable consent default, swallowed budget denial, id(raw) keys, holdout realized split, legacy
  validation records, a DPI regression caught in development). Runner bug (vacuous pass) caught by reading results.
- Legacy policy: identity schema 2 searches / results unverified (no cache, resume, rebuild, runnable bundle).

---

# v1.4.0-alpha.1 = Milestone 0 corrective baseline (handoff `E:\Downloads\StatExplore_v1.4.0_Master_Developer_Handoff.zip`; started 2026-11-28)

Owner direction: v1.3.7 corrective + v1.4.0 + v1.4.1 consolidated into one public v1.4.0; Milestone 0 only (AUD136-01..04 +
acceptance-runner improvements); deliver internal build `v1.4.0-alpha.1`. No new statistical features. v1.3.6 artifacts
untouched. Deferrals (open, never PASS): clean-machine install, installer upgrade provenance, physical DPI.
Baseline: tag v1.3.6 = 9dc11b3 (source zip 3dc3d119... = tag tree, 409 files identical; build 090d120 -> 9dc11b3 changes
docs / kit text / tools only, src identical). Branch `release/v1.4.0-alpha.1`. Clean worktree `E:\sx_v140_base`.
Work/evidence `E:\sx_v140_work` (handoff\ = extracted master package, all 12 + 90 hashes OK).

## Design decisions (v1.4.0-alpha.1)
| # | Decision | Finding |
|---|---|---|
| N1 | Realized view state computed from the ACTUAL objects every time (no cross-object `_REALIZED` memo): ordered row ids, filter mask, holdout mask, derived values, effective coding (levels); identity schema 4 | 136-01 |
| N2 | Raw frame immutability enforced: Dataset.raw is a property; installing a frame freezes its numpy buffers; the value-digest cache is guarded by the identity of every column array + read-only flag (pandas setitem replaces the array -> recompute; numpy writes raise) | 136-01 |
| N3 | RSession worker reuse = fresh generation AND data signature AND prepare signature (prepare includes verified view id); signatures cleared before any reload, set only after success; provenance bound to the state captured at ensure_data (refuse if the live view differs) | 136-01 |
| N4 | Reproduction script embeds the fit-time unit map (row -> exact participant / cluster key) from the verified view; split + draw manifests compared EXACTLY (text) against it, plus partition checks against R grouping and map-vs-data consistency | 136-02 |
| N5 | Acceptance: versioned predeclared inventory of stable (case, check_id) per mode; coverage verification (missing / duplicate / unexpected / unknown case / empty / non-PASS -> exit nonzero); dynamic ids only in evidence | 136-03 |
| N6 | Fixture integrity: release-pinned manifest compiled into the package (not read from the fixture folder); preflight all hashes before R; copy-with-hash into private staging; reverify; zero fits on mismatch | 136-04 |
| N7 | Launcher: explicit exe path never falls back; exact exe hash/build recorded; refuses wrong build | 136-03 |

## Plan
- [x] G0 provenance (tag/zip/build), red probe on v1.3.6 (logs\G0_red_probe_v136.txt), baseline full suite
- [x] G1 AUD136-01 identity / session / provenance + reachability investigation + tests (controlled, real R t-test)
- [x] G2 AUD136-02 exact manifest identity + fresh-export real-R negative controls
- [x] G2 AUD136-03 coverage contract, stable ids, strengthened 55/59/61/D assertions, launcher
- [x] G2 AUD136-04 pinned fixture preflight
- [x] G3 full suite on final code, build, portable self-test, acceptance kit full run, benchmarks
- [ ] G4 docs/v1.4.0-alpha.1 (register, traceability, red/green, release notes), README, release (pre-release)

### Review (v1.4.0-alpha.1)
- Baseline v1.3.6 820 + 1 skip; new module red on v1.3.6 50 fail / 6 pass. Final build commit 0eafea7: 880 pass + 1
  screenshot skip; portable self-test OK; kit (portable exe, full) 170 / 170; register 147 PASS + 3 NOT RUN deferrals.
- Fable second-opinion review: found the R `1e+05` row-id defect (pre-existing since v1.3.3: bootstrap dropped row
  100,000, folds left it unassigned) and the identifier privacy gap; while checking, found numeric-id replay failure
  (pre-existing). All fixed (7ce53f4). First kit run found an empty peak-memory measurement (0eafea7).
- Benchmarks: no workload > 20 %; fingerprint +11 % warm (direct realized identity). First benchmark attempt invalid
  (PYTHONPATH leak), rerun.
- Open: owner acceptance; adapter pilot; PDS-24–28 / gates reconciliation; deferrals (clean install, installer upgrade,
  physical DPI).

---

# v1.4.0-alpha.2 = Milestone 0 corrective checkpoint (AUD140A1-01 + provenance; started 2026-11-29)

Input: owner follow-up 2026-11-29 (`E:\Downloads\StatExplore_alpha1_Developer_Followup_Instructions.md`, consolidated
acceptance report, independent identity compatibility probe). alpha.1 independently accepted for 170/170 + 7/7 manual
groups; HOLD on AUD140A1-01 + provenance reconciliation. Scope: no feature work, no expansion. Baseline: tag
v1.4.0-alpha.1 = 5954deb (source zip ab566940… = auditor candidate); clean worktree `E:\sx_v140a1_base`. Work dir
`E:\sx_v140a2_work` (venv_pd22 = pandas 2.2.3 / numpy 2.3.5, venv_pd23 = pandas 2.3.3; probe.bat, tp.bat, tpn.bat).

## Design decisions (v1.4.0-alpha.2)
| # | Decision | Finding |
|---|---|---|
| P1 | Root-cause correction, NOT a narrower pandas range: `freeze` installs a private deep copy with read-only owned buffers (no alias predating the freeze: pandas-2 item-cache Series, writeable base under a block view); digest cache requires the whole `.base` chain read-only | AUD140A1-01 |
| P2 | Regression matrix (tests/test_v140a2.py): 17 access paths × CSV + typed storage × CoW off/on; run on pandas 2.2.3, 2.3.3, 3.1.1; oracle = separately built dataset (never `d.raw.copy()`: clears pandas-2 item cache) | AUD140A1-01 |
| P3 | Kit contract SX-ACC-1.4.0a2-1: +3 case-I checks (alias refused, buffers read-only along base chain, alias before install) = 173 | AUD140A1-01 on bundled runtime |
| P4 | `_build.json` (full commit, clean incl. untracked build inputs, src tree digest, runtime versions) + `tools/sx_provenance.py`; release tag = build commit (no source/build gap); alpha.1 chain reconciled by the tool | provenance |
| P5 | Manual guide alpha.2: Help ▸ About corrected (title bar / status bar / _build.json); retest P + 57, reuse H/55/59/60/61 with reasons | nonblocking 1 |
| P7 | Correctly rounded decimal import (`importers.exact_numeric`): pandas 2.x `to_numeric` is 1 ulp off; found by the pandas-2.2.3 full suite (51H3 lme4 loglik 0.0145 off, pre-existing on alpha.1); 23/69 fixture CSVs imported differently on pandas 2 than 3; after: 69/69 identical on 2.2.3 / 2.3.3 / 3.1.1, bundled-runtime identities unchanged | runtime compatibility |
| P6 | Nonblocking 2 (CSV log-domain p for underflow) and 3 (consent wording) deferred to the feature release proposal (no scope expansion) | nonblocking 2/3 |

## Plan
- [x] G0 red: auditor probe verbatim on alpha.1 src (pandas 2.2.3 red, 3.1.1 green); root cause diagnosed
- [x] G1 fix + test_v140a2 (red alpha.1: 38 fail pd2.2.3 / 38 pd2.3.3 / 3 pd3.1.1; green 325/325, 163+162 skip on 3.1.1)
- [x] G1 provenance tool + build manifest; alpha.1 reconciled (logs\provenance_alpha1.txt)
- [x] G2 Fable independent review of the diff (F1-F6 fixed, re-review closed); full suite pd 3.1.1 on fa7bda3: 978 pass
  + 235 skip; pd 2.2.3: 1 fail (51H3, pre-existing decimal parsing) -> P7
- [x] G3 final code 1e6b388: full pd 3.1.1 980 pass / 0 fail; full pd 2.2.3 1116 / 0; non-R pd 2.3.3 722 / 0
- [x] G4 clean build from 1e6b388 (= tag), frozen self-test OK, kit 173/173, provenance alpha.1 + alpha.2 PASS, kit 61
- [x] G5 docs/v1.4.0-alpha.2 (evidence report, register 164 rows all PASS / NOT RUN deferrals, traceability), README,
  pre-release

### Review (v1.4.0-alpha.2)
- AUD140A1-01 root cause: freeze-in-place left pandas-2 item-cache / base-array aliases writeable. Fixed with a private
  frozen copy; red alpha.1 44 / 44 / 6 (pd 2.2.3 / 2.3.3 / 3.1.1), green 0.
- Fable review: F1 (axes) and F2 (unknown storage), both unreachable but the same defect class; F3-F6 tool / test
  hardening. Re-review clean; exact_numeric audit clean (performance change taken).
- Running the FULL suite under pandas 2.2.3 found V140A2-D5 (pre-existing 1-ulp decimal parsing, 23/69 fixtures):
  "supported runtime" claims need the whole suite on that runtime, not only the targeted module.
- Tag = build commit; evidence committed after the tag. Release-note red counts in the tag are stale (erratum in the
  evidence report).

---

# Application Testing Adapter v0.2.1 pilot + QA build (started 2026-11-29)

Input: owner message 2026-11-29 (M0 accepted and closed) + `E:\Downloads\StatExplore_Application_Testing_Adapter_v0.2.0`
(`developer/DEVELOPER_HANDOFF.md`). Scope: execute source pilots, review mappings, reconcile GEE reference, separately
labelled QA portable with the `--ata-pilot` seam, frozen pilot, self-contained owner launcher; no Milestone A-D work.
Work dir `E:\sx_ata_work` (in/, portable/, qa/, results/run*, frozen*, owner*/, kitbuild/, kitqa/, release/, logs/;
src*.bat / frz*.bat / ncr.bat / revr.bat / build.bat / kitbuild.bat / kitqa*.bat).

## Plan
- [x] G1 adapter unit tests + first source run on v0.2.0 as received (run1: ATA-005 FAIL = controller mapping) - kept
- [x] G2 mapping review (executed R), GEE reconciliation (PF034C-R1 proposal), adapter fixes ATA-ADP-01..03
- [x] G3 negative controls NC01-NC22 against real evidence; Fable review 1 (16 findings) fixed
- [x] G4 QA build (12258e5) -> tree diff vs accepted (R/rlib identical), frozen pilot, selftest, kit 173/173
- [x] G5 owner kit (frozen controller) + dry runs; Fable review 2 (16 findings) fixed; preflight found ATA-ADP-09 ->
  QA rebuilt from 8adcecc, frozen2, selftest, dry run 5
- [x] G6 kit 173/173 on 8adcecc, full suite 990/0, evidence ZIP, report, tag v1.4.0-alpha.2-qa.ata.1 = 8adcecc, pre-release

### Review (ATA v0.2.1)
- Source and frozen A1: ATA-001..007 ANCHORS_PASS (25/25 anchors, all draft supplemental checks pass), ATA-008 BLOCKED
  (PF034C fixed scale vs app estimated scale; PF034C-R1 34/34, not adopted). Report docs/ata-pilot-v0.2.1.
- Every failed run kept: run1 (v0.2.0 mapping), run3 (my lock-version normalisation), owner dry runs 1 and 4.
- Two Fable reviews: no HIGH; the biggest real issues were the exe-only trust anchor and the circular kit trust root.

---

# W0 — Application Testing Adapter completion (Rev4 handoff, started 2026-11-29)

Input: `E:\Downloads\StatExplore_v1.4.0_Gated_Master_Developer_Handoff_rev4.zip` (unpacked `E:\sx_rev4_handoff`).
Authorized: W0 only; STOP for external review + owner acceptance before W1. Branch `w0-adapter`. Work dir
`E:\sx_w0_work` (src.bat / cand.bat pilots, all.bat adapter tests, tp.bat pytest, rev.bat review, vs.bat SUP-1 legs).
Docs + ledgers: `docs/w0/`. Audits: `E:\sx_w0_work\audits\FABLE-*.md`.

## Plan
- [x] W0.01 intake, owner pilot re-review, launcher wrong-archive retry (Fable: fixed, re-verified)
- [x] W0.02 contracts ATA-CONTRACT-1.2 (634 checks), SUP-1 dual-leg reference (Fable HOLD fixed; re-audit running)
- [x] W0.03 PF034C-R1 rev 2 (rationale corrected: W0-Q04; re-audit running)
- [x] W0.04 NC01-22 (107 adapter tests, refusal case ATA-R01)
- [x] W0.05 A3 GUI seam + display contract, workflow trace (Fable audit running)
- [x] App defects W0-D02..D06 fixed with red/green tests (D02 verified; D03-D06 audit running)
- [x] R7 full suite on the frozen candidate 1f3a3c7: 1009 passed / 0 failed / 235 baseline skips
- [x] qa.ata.2 build 3b9d7b4 (exe a8855205…): frozen A1 + real-display A3 9/9 as expected, kit 173/173, selftest OK, stress SR02/SR04/SR08 PASS, owner kit dry run (after spec fix f4bbfed) PASS
- [x] W0 report, scorecard, README, push, QA pre-release (owner: publish without a stop, 2026-11-30)

### Review (W0)
- Six application defects found by the adapter contracts, the real GUI layer and Fable (W0-D02..D06), all pre-existing in alpha.2, fixed with red/green tests.
- Offscreen GUI runs hid a real-display timing issue; the fresh-extraction kit dry run caught a missing bundled data file again: both stay mandatory before any release.
- Open: owner decisions W0-Q01 / Q03 / Q04, acceptance of the fixes, external review, owner kit run, W1 authorization.

Owner decisions: W0-Q01 paired d_z CI; W0-Q03 survey design_effect convention; W0-Q04 PF034C direct vs R1 adoption;
acceptance of app fixes D02-D06 in the W0 QA build.

## W0 qa.ata.3 (owner decisions 2026-11-30)
- [x] Q01 noncentral-t d_z CI (exact inversion), Q03 deff = "replace", Q04 ATA-008 on original PF034C; Fable GO (R3)
- [x] Full suite on cd0fbfe: 1031 passed / 0 failed / 235 baseline skips
- [x] qa.ata.3 build cd0fbfe (exe 350609a0…): frozen real-display pilot 9/9 PASS, replay 55/55, kit 173/173, selftest OK
- [x] Stress: SR02 PASS; first SR04 found W0-D10 (killed worker left COMPLETED), fixed 5f77a74 (red/green); SR04 + SR08 rerun PASS
- [x] Owner kit dry run (kit 5f77a74) PASS; evidence ZIP redacted and scanned; report, notes, README, ledgers
- [x] Push, tag v1.4.0-alpha.2-qa.ata.3 = cd0fbfe, pre-release

### Review (qa.ata.3)
- The predeclared SR04 threshold caught a real evidence-labelling race that unit controls had not modelled; kept the
  threshold, fixed the controller, reran the SR04 → SR08 pair adjacently.
- Open: external review, owner acceptance of D02–D07 / D10, owner kit run, W1 authorization.

---

# W0 closure + provisional W1 (directive SX-REV4-W0W1-01, 2026-11-30)

Input: `E:\Downloads\StatExplore_v1.4.0_Rev4_Parallel_W0_W1_Developer_Directive.md`. Branches `qa/w0-closure`
(W0, main checkout) and `dev/w1-ab-provisional` (worktree `E:\sx_w1_dev`). Work dirs `E:\sx_w0c_work`, `E:\sx_w1_work`.

## Plan
- [x] Pins verified; QA3 reviewer reproduced on 3.11.1 / 3.13.9 (AUD-ATA3-01 red); root cause sum() (3.12+)
- [x] ATA-ARITH-1 + review modes (b625857); W0-D11 found on real SR04 replay and fixed
- [x] Fable design challenge FABLE-W0C-01 (GO-with-fixes) -> fixes 18656d4; XVER-00..07 permanent tests
- [x] Evidence on 18656d4: GUI source pilot, kit 63638e5e, fresh owner dry run, SR04/SR02/SR08 on frozen controller, suite 155/155, app 51/51
- [x] Fable final FABLE-W0C-02 (GO-with-fixes) -> 6023e47 (tests, sampler, texts); kit fb7f9022, dry run, SR04 f2, suite 156/156
- [x] Records: report, closure/, ledgers, skip reconciliation (136 executed on pd 2.2.3), redacted evidence
- [x] Release qa.ata.4 (tag = 6023e47), push
- [x] W1 provisional: intake + W1.01 registry / typed t-test records (98f4ab9, 71 tests pass in the W1 tree)

### Review (W0 closure)
- Exact replay across interpreters needs an arithmetic specification, not a tolerance: CPython changed sum().
- Replaying real failure evidence (SR04) found a review defect (W0-D11) that fake-worker unit tests never modelled.
- Open: external review R10, owner offline run of the QA4 kit, owner acceptance R11, W1 continuation authorization.

## W0 closure qa.ata.5 (directive SX-REV4-W0W1-02 rev 1.1) — 2026-11-30
- [x] Reproduce AUD-ATA4-01 on the untouched QA-ATA.4 archive (red on the 0.3.2 reviewer)
- [x] Adapter 0.3.3: fail-closed process records, EVIDENCE_INVALID, historical replay rules
- [x] W0-PROC-01..14 tests (source + frozen), red/green for every correction
- [x] Independent audits aud1..aud4 (C1..C4); AUD-W0D-01..12 fixed; final GO, nothing open
- [x] Fresh evidence on C4: source pilot, kit build, owner-path dry run, SR04/SR02/SR08 (quiet machine), suite 211/211
- [x] Records: report, ledgers, scorecard, gates, stop report, traceability, test inventory, standing policies
- [x] Evidence ZIP (originals where clean, redacted text with index), privacy scan 0 hits
- [x] W1 snapshot (W1.01 + W1.02 slice 1, independent audit GO-with-fixes)
### Review
- Candidate 1907845 internally qualified; W0 not accepted. Open: external review, owner offline run, owner decision on
  inherited application defects W0-D12..D14, W1 continuation authorization, W1-AUD1 corrections.

# Alpha.3 (W1, Milestones A+B) — owner authorization 2026-11-30 (branch dev/alpha3; ledger docs/w1/ALPHA3_LEDGER.md)

- [x] Integrate provisional W1 branch onto the accepted W0 line (adapter 0.3.3)
- [x] W0-D12 / D13 / D14 root-cause corrections, red on alpha.2, permanent regressions
- [x] W1 audit-1 P2/P3 findings corrected; independent audit ALPHA3-AUD1 → AUD-A3-01..10 corrected (red/green)
- [x] Independent audits ALPHA3-AUD2..AUD8 with corrections (AUD8: AUD7-01 P1 closed; 4 P3 corrected in 7d4353e)
- [x] W1.05 GLMs C43–C46 vs PF009 + statsmodels
- [x] W1.04 C13 HC (PF010) and C14 bootstrap (PF017)
- [x] W1.07 B-02 Research Design workspace (PF007, PF015, R power functions)
- [x] W1.09 B-08 validated saves, backups, autosave recovery
- [x] W1.02 C05/C06/C09/C10/C12/C17 enhancements (oracles, PF018)
- [x] Accepted adapter revalidated on the alpha.3 source (8/8 A1 + A3, R01)
- [x] W1.08 B-04 sample flow (stored + shown); B-06 highlighting / .R export
- [x] W1.03 C18–C22, C25–C26, C28–C39 integrated, audited (AUD3) and corrected
- [x] (agent, branch a3/stats) W1.02 rest: typed records for C05–C12, C07 Type I/II, C08, C11 PI/CI, C15/C16, C40–C42 checks
- [x] (agent, a3/stats) W1.06 effect-size library (typed, all effects); then W1.07 B-01 assumption assessment
- [x] (agent, a3/ui) W1.08 B-03 comparisons, B-05 teaching levels, B-06 five views, B-07 integrated plots
- [x] (agent, a3/ui) W1.09 B-09 interface (search, favorites, recents, drafts)
- [x] a3/stats + a3/ui audited (AUD9–AUD20), merged into dev/alpha3 (full suite 1896/241/0)
- [x] ATA expansion to the new methods (contract 1.4.3, adapter 0.4.3, AUD21 GO-with-fixes corrected; full suite 1948/241/0)
- [x] W1.10 combined qualification: build 8a31a62, AUD22 + AUD23 GO-with-fixes, pre-release v1.4.0-alpha.3
- [ ] AUD23-01..05 (P3) before the acceptance build; owner decisions per W1 stop report

# Alpha.4 (W2, Milestones C + D) — owner authorization 2026-12-03 (branch dev/alpha4)
Owner (2026-12-03): C+D authorized without formal Alpha.3 acceptance; independent reviewer owns comprehensive
statistical/regression/GUI/performance verification and source audit; developer keeps unit, build and smoke tests.
Priority: Visualization Studio, integrated visualizations, teaching explanations, advanced workflows. The eight
Alpha.3 recommendations are approved. Zero P0–P2 still required before stable. Attached directive file was a byte copy
of SX-REV4-W0W1-01 (no new content).

## Design decisions (alpha.4)
- AD-01 Studio payload = `viz` package; fitted mode consumes the stored `plot_data` of a result (immutable, bound to
  result id + rows sha). Engines (ggplot2 / base R / flexplot) render the SAME payload table via a generated R script;
  no `geom_smooth`/`stat_summary` for fitted values; the renderer never refits. Raw-mode smoothers are labelled new
  descriptive fits. flexplot only for raw exploratory plots (its own fit, labelled).
- AD-02 flexplot 0.27.0 pinned to GitHub commit 15aae1b8 (GPL-2), installed from the source tarball; deps from CRAN
  binaries (forcats, patchwork, ggsci, party + coin/libcoin/modeltools/strucchange/sandwich/multcomp/TH.data/matrixStats).
  No ggeffects / marginaleffects (no new dependency review); predictions stay on predict()/emmeans payloads.
- AD-03 Payload id = SHA-256 of canonical statistical content (source identity, plot type, mappings, grid/estimand,
  data rows); presentation id = SHA-256 of style. Style/engine change → same payload id, no R statistics.
- AD-04 Display cap 10,000 points: deterministic seeded sample (seed recorded), full n and plotted n shown; summaries
  and lines always use full data.
- AD-05 Preferences: built-in < global (QSettings `viz/…`) < project (`project.settings["viz"]`) < plot override.
- AD-06 AUD10-06 disposition: the C05 η² interval is shown in the result's effect-size note (outside the frozen ATA-003
  tables); the 13 unavailable intervals stay typed unavailable with reasons.
- AD-07 Text time levels: keep the R level order, warn when a text time variable is used in its default alphabetical order.
- AD-08 Screening = separate workspace; per-test complete cases by default (common-sample alternative); BH default,
  BY / Holm / Bonferroni / none in the log domain; transfer of selected predictors as a candidate list only.
- AD-09 Guided Assistant = deterministic offline rule table (versioned) over the registry; never fits; opens the
  chosen analysis after confirmation.
- AD-10 Deferred (alpha.4 limitations): new GLM families in AMD (C-01), survey screening, validation changes (C-08
  retained as is), interactive zoom/pan, simultaneous intervals.

## Plan
- [x] P0 Alpha.3 dispositions (AD-06, AD-07), records of the eight approved decisions
- [x] D1 viz core: payload, raw builders, fitted adapter, engines + auto/override, R script generator, layer extraction
- [x] D2 Studio page (raw / fitted / compare), style controls, presets, prefs, async render + stale rejection
- [x] D3 Exports (PNG/TIFF 300/600 dpi, SVG, PDF), consented plot data, code, manifest + SHA-256
- [x] D4 Teaching explanations per plot; integrations: result "Open in Studio", AMD "Visualize Model"
- [x] D5 flexplot bundled (lock, install script, build manifest, licences)
- [x] C1 Screening workspace + BY/Bonferroni log-domain multiplicity (agent, branch a4/screening)
- [x] C2 Guided Assistant + AMD predictor ordering (agent, branch a4/assistant)
- [ ] Q Merge, unit + smoke tests, frozen build + self-test, registers, release notes, SHA256SUMS, pre-release

## Review (alpha.4)
- Implemented: viz package (payload / engines / render / style / teach / export), Studio page, Plots → Studio, AMD
  Visualize Model, Screening + multiplicity (agent branch a4/screening), Guided Assistant + predictor order enforcement
  (agent branch a4/assistant), η² interval display, text time order warning. Registers in docs/v1.4.0-alpha.4.
- The D-14 layer verifier found a real defect during development (A4-D01, numpy float CSV text) — keep the
  drawn-vs-payload check in every renderer test.
- Deferred (capability register): C-01 AMD GLM families, BY/Bonferroni in AMD, survey screening, multi-model overlay,
  mouse zoom/tooltips, D-10 grid editor, ATA candidate version (A4-L01).

# Alpha.5 — consolidated correction of Alpha.4 (directive rev 1, 2026-12-03)
Input: `E:\Downloads\StatExplore_Alpha4_Consolidated_Correction_Directive_rev1.md` (external review of build 38c1dfe:
HOLD; corrective development authorized; W3 / stable NOT authorized). Deliver v1.4.0-alpha.5 as a GitHub pre-release.
Work dir `E:\sx_a5_work` (t_<ws>.bat / py_<ws>.bat per worktree). Four parallel workstreams on branches off dev/alpha4:

- [x] WS-A `a5/integrity` (E:\sx_a5_int): EXT-A3-02, OWNER-DQ-01 (clipboard / presentation CSV), EXT-A4-14 (bundle
  staging), EXT-A4-15 (worker protocol), EXT-A3-06 (AIC/BIC deltas), EXT-A3-08 (two-group rows), EXT-A4-07 (binding
  before transfer/export, shared verifier), AUD21-02, AUD22-06 / AUD23-01..04 privacy and evidence hygiene
- [x] WS-B `a5/viz` (E:\sx_a5_viz): EXT-A4-03/-04/-16/-01/-18/-02/-19/-17/-13, EXT-A3-01/AUD22-01, EXT-A3-03,
  EXT-A3-04, Studio side of EXT-A4-07/-14, REQ-06..REQ-11
- [x] WS-C `a5/screen` (E:\sx_a5_scr): EXT-A4-05/-06/-11/-10, REQ-01..REQ-05
- [x] WS-D `a5/teach` (E:\sx_a5_tch): EXT-A3-05/-07, EXT-A4-08/-09/-12/-20, REQ-12, TOST power assessment,
  AUD10-06, AUD10-07, OWNER-DQ-02, AUD19-04, F-04 / QUAL-04 preservation checks
- [x] Integrate (dev/alpha5), full suite on a pinned tree, ATA adapter for alpha.5 + kit C+D cases, registers (28 EXT
  IDs + 12 REQ + 8 decisions, all historical records kept), release notes, EVIDENCE, dependency inventory, build,
  frozen self-test, offline Studio smoke, privacy scan, SHA256SUMS, README, push, tag = build commit, pre-release

### Review (alpha.5)
- Five agent workstreams (A integrity, B Studio, C screening/AMD, D teaching/design, E adapter/kit) merged into
  dev/alpha5 without conflicts; Studio local helpers switched to the shared writer / binding verifier.
- Integration found two pre-existing P2 defects: A5-D01 (validation fit cap persisted in the shared R session — surfaced
  only as an order-dependent audit14 failure in a workstream batch) and A5-D02 (Cronbach's alpha on ordinal items).
- Pinned full suite 17e5b08: 2343 passed / 241 skipped / 0 failed. Build 8d0a0c6 clean; frozen self-test OK; kit
  SX-ACC-1.4.0a5-1 209/209 on the extracted portable; provenance PASS.
- The plain git-archive source zip carried the owner's name (AUD23-04 files): the public source zip is sanitized
  (PUBLIC_SOURCE_NOTE.md), the repository keeps the originals (owner decision).
- Open owner decisions: TOST power reference, AUD23-04, C56 teaching card (library revision), centred-time default,
  proportion-MDE domain threshold.

# Alpha.6 — consolidated correction of Alpha.5 (directive rev 1, 2026-12-05)
Input: `E:\Downloads\StatExplore_Alpha5_Consolidated_Correction_Directive_rev1.md` (review of 8d0a0c6: HOLD; corrective
development authorized; beta/stable/W3 NOT authorized). Deliver v1.4.0-alpha.6 as a GitHub pre-release.
Work dir `E:\sx_a6_work` (t_<ws>.bat / py_<ws>.bat / g_<ws>.sh per worktree). Six workstreams off dev/alpha6 (3b22bb3):

- [x] WS-A `a6/integrity` (E:\sx_a6_int): EXT-A4-07 (core/binding, all non-Studio callers, table helper sample
  metadata), EXT-A5-03 (typed schema version + migration), EXT-A5-06 (long export paths), decision 2 (AUD23-04
  sanitized fixtures), cross-platform typed-record investigation
- [x] WS-B `a6/viz` (E:\sx_a6_viz): EXT-A3-03, EXT-A4-01, EXT-A5-01, EXT-A5-02, Studio side of EXT-A4-07,
  REQ-07..REQ-11 (Studio parts)
- [x] WS-C `a6/valid` (E:\sx_a6_val): EXT-A4-21, REQ-01..REQ-05, REQ-11 (partition/metric side)
- [x] WS-D `a6/teach` (E:\sx_a6_tch): EXT-A3-07, EXT-A5-04, reporting improvements, decisions 1 (mean TOST/NI power
  with external TOSTER/PowerTOST reference campaign), 3 (C56 rev), 4 (centred time default), 5 (REQ-12)
- [x] WS-E `a6/gui` (E:\sx_a6_gui): EXT-A5-05 responsive layout, REQ-06
- [x] WS-F `a6/ata` (E:\sx_a6_ata): EXT-A5-07 (candidate package inventory), adapter for alpha.6, GUI routes for
  ATA-201..206, flexplot coverage, kit SX-ACC-1.4.0a6-1
- [x] Integrate (dev/alpha6), pinned full suite, registers (231 records + 36 EXT IDs, statuses per §6), release notes,
  capability matrix, EVIDENCE, DEPENDENCIES, upgrade/rollback guide, build, frozen self-test, kit, privacy scan,
  SHA256SUMS, README, push, tag = build commit, pre-release

### Review (alpha.6)
- Six agent workstreams (A integrity, B Studio, C validation/AMD, D teaching/design, E GUI, F adapter/kit) merged into
  dev/alpha6 without textual conflicts; F's phase 2 added kit case A6 (23 checks, 232 total) on the merged tree.
- Integration found A6-I01 (fitted flexplot KeyError in the API), A6-I02 (alias in a panel title) and A6-I03 (Studio
  tables ignored the verified fold roster: A and B had each invented their own partition identity before C existed).
  Workstream C found pre-existing A6-D01 / A6-D02 (NA-fold rows in every training part).
- Pinned full suite 0a4371a: 2666 passed / 242 skipped / 1 failed (settings-isolation test, fixed on tip); post-pin
  changed tests on the tip: 166 passed / 1 skipped. Candidate-source ATA pilot db03617: 31 CONTRACT_PASS, 2 REFUSAL_PASS,
  30 GUI_PASS, anchors 55/55, strict replay CONSISTENT.
- Setup now clears _internal / R / rlib on upgrade (stale files would fail the candidate runtime inventory).
- Open owner decisions: listed in docs/RELEASE_NOTES_v1.4.0-alpha.6.md.

# Alpha.7 — consolidated pre-beta correction of Alpha.6 (directive Final Rev3, 2026-12-07)
Input: `E:\Downloads\StatExplore_Alpha6_PreBeta_Correction_Directive_FINAL_rev3.md` (Alpha.6 HOLD; 4 defects, Rev4
completion, 8 approved scope decisions). Deliver ONE consolidated candidate v1.4.0-alpha.7 (GitHub pre-release; beta /
stable NOT authorized). Work dir `E:\sx_a7_work` (t_/py_/g_<ws> helpers). Workstreams off dev/alpha7 (04b6968):

- [x] WS-S `a7/studio` (E:\sx_a7_studio): EXT-A6-01 (real-click save), decision 8 (transparent metadata dirty flag),
  EXT-A3-03 (historical bounds), REQ-06/08/09 checks, decisions 4/5 verification
- [x] WS-P `a7/predict` (E:\sx_a7_pred): decision 3 / REQ-10 (mixed/GEE, survey, splines, ordinal/multinomial
  probabilities, opt-in PI) — implement verified routes, refuse the rest with PRED ids
- [x] WS-V `a7/valid` (E:\sx_a7_valid): EXT-A4-21, decision 1 (ordinal RPS, multinomial metrics), decision 2
  (exposure), REQ-01..05/11 preserve
- [x] WS-T `a7/teach` (E:\sx_a7_teach): EXT-A3-07, repeated/mixed ANOVA cell descriptives, REQ-12 preserve
- [x] Decision 7: mapping verified (tools/verify_public_derivatives.py, 13/13; docs/v1.4.0-alpha.7/PRIVACY_DECISION7_VERIFICATION.md)
- [x] Integrate; pinned full suite (look for the owner's 12 consolidated failures; list not supplied)
- [x] WS-K kit/adapter: SX-ACC-1.4.0a7-1 case A7, adapter 0.7.0 candidate lock, real-click GUI routes
- [x] Registers (defect incl. 37 external ids, capability, requirements traceability), release notes, evidence,
  build, frozen self-test, kit on portable, privacy scan, SHA256SUMS, README, push, tag = build commit, pre-release

### Review (alpha.7)
- Five workstreams (S Studio, P predictions, V validation, T teaching/design, K kit/adapter) merged into dev/alpha7
  without textual conflicts. Kit work found the real-window Ctrl+Shift+S ambiguity (Save Project As) — the standalone
  page tests could not see it; fixed in MainWindow.
- Pinned full suite 7a960cc: 3,154 passed / 242 skips / 1 load timeout (100k replay; passes alone 1553 s). Diagnosed as
  pre-existing Rscript file-mode slowness (A7-P01; source() replays in 8 s).
- Build 5d36ac7: frozen self-test OK, provenance PASS, runtime inventory = pin, kit 255/255 on the portable, frozen ATA
  pilot 35 CONTRACT_PASS / 2 REFUSAL_PASS / 31 GUI_PASS, anchors 55/55, strict replay CONSISTENT, privacy clean.
- Open owner decisions: release notes "Open owner decisions".

# Pre-beta candidate (v1.4.0-beta.1 for independent beta-readiness qualification) — directive Final Rev2, 2026-12-08
Input: `E:\Downloads\StatExplore_Alpha7_PreBeta_Correction_Directive_FINAL_rev2.md` + the owner's 12 Alpha.6 failed
observations CSV (copies in `E:\sx_a8_in`). Alpha.7 HOLD; 3 new findings (EXT-A7-01/02/03), six approved 42A decisions,
D-10 completion, A7-P01 investigation, isolation audit of all pages. Owner chose tag v1.4.0-beta.1 (GitHub pre-release,
"candidate for independent beta-readiness qualification", 1.3.6 stays Latest); alpha.8 if mandatory work is incomplete.
Work dir `E:\sx_pb_work`; integration branch dev/prebeta (E:\sx_pb_integ), base b30350d = alpha.7 + `AppState.context()`.

- [x] WS-TEACH `pb/teach`: EXT-A7-03 Teaching Studio stale state (P1), EXT-A7-01 input validation, EXT-A7-02 finder
- [x] WS-ISO `pb/iso`: equivalent isolation defects across all other pages (matrix + fixes)
- [x] WS-D10 `pb/d10`: 42A-03 standardized/conditional targets, contrasts/slopes, class contrasts; 42A-01 labels
- [x] WS-VAL `pb/val`: 42A-02 GLMM/CLMM/MMRM/survey AMD validation deferral parity; affected-config table
- [x] WS-PERF `pb/perf`: A7-P01 matched benchmark, root cause, fix
- [x] Integrate; pinned full suite (regenerated file list)
- [x] Kit (SX-ACC-1.4.0b1-1, new case for the new findings) + ATA adapter/lock bump; real-GUI routes
- [x] Registers (40 external ids), traceability, release notes, evidence, upgrade guide, README
- [x] Build, frozen self-test, kit on portable, frozen pilot, privacy scan, SHA256SUMS, push, tag = build commit, pre-release

### Review (beta.1)
- Five correction workstreams (TEACH, ISO, D10, VAL, PERF) + KIT merged into dev/prebeta without textual conflicts.
  The EXT-A7-03 audit found the same defect on eight other pages, worse than the Teaching Studio: a late worker result
  was SAVED into the newly opened project (PB-D01). TEACH found PB-D03 (model editor dropped the event category).
- A7-P01 root cause was not R parsing or srcrefs but Rscript's file-mode REPL re-parsing an unfinished expression per
  line (quadratic); a 10-line launcher keeps the direct-run contract: 1,869-2,118 s -> 7.8 s, identical checks.
- Final-commit suite c311f9b: 3,318 passed / 242 declared skips / 0 failed. Build c311f9b: self-test OK, provenance
  PASS, runtime = pin 622b2490, kit 276/276, frozen ATA 37 + 2 + 32 GUI, anchors 55/55, strict replay CONSISTENT.
- Open owner decisions: release notes "Open owner decisions" (survey margin variance, > 20k rows, PB-D02, running work
  after a switch, same-project data change policy).

# Beta.1 final evidence reconciliation (Developer Evidence Request, 2026-12-09; no build, no publication)
Input: `E:\Downloads\Developer_Evidence_Request.md` + the reviewer's Q1/Q2 summary (both rounds favorable; 44C-F
deferred to v1.8; stable distribution portable-only). Owner choices: evidence-only commit + push on dev/prebeta, no
GitHub release; run a fresh independent internal audit of c311f9b now (none existed after AUD23 / alpha.3).
Output folder: `docs/v1.4.0-beta.1/final_evidence/`. Candidate bytes, tag and release assets unchanged.

- [x] Final-commit JUnit XML + group logs + runner published (hostname / profile redaction, XML-valid, semantic check)
- [x] Node inventory, collection (123/123 files), skip and warning tables with rationale
- [x] Register crosswalk (defect / requirements / capability) resolved against executed nodes
- [x] Adapter suite JUnit at c311f9b (NC01-22 nodes) and adapter references in the crosswalk
- [x] Historical register rows without named tests: exact references recovered
- [x] Rev4 crosswalk (82 C/P/X, 40 acceptance groups, 40 decision rows, 27 inherited gaps, NC01-22, ATA-W01-07)
- [x] Inventory alpha.7 label, AUD23-03 record + docstring correction, AUD23-05 relabel + pinned performance map
- [x] Multinomial bootstrap estimand disclosure; long-path refusal coverage; remaining physical portable checks
- [x] Independent final audit BETA1-AUD (fresh agent, own archive of c311f9b); disposition of its findings
- [x] Reconciliation document, register addendum, README; commit + push (no tag, no release)

### Review (final evidence)
- Final-commit suite 3,560 / 3,318 / 242 / 0 published as JUnit; adapter configured run 366 / 6 failed / 6 skipped,
  NC01-22 62 / 62 passed. Rev4: 76 / 82 C/P/X covered, no row wholly uncovered; Fisher MC and FPC survey never executed.
- Independent audit BETA1-AUD: HOLD (P2: -01, -02, -04 mid-dialog project switch; -05 multinomial estimands undisclosed).
  Adapter: BETA1-ATA-01 (x18 float sum(), 3.13 replay INCONSISTENT), -02 (stale 0.8.0 tests). None fixed: the request
  excludes rebuilds and code changes; reported for the owner's disposition.

---

## v1.4.0 Beta.2 — consolidated corrective candidate (directive Priority 45C.2 FINAL Rev1, 2026-12-09)

Input: `E:\Downloads\StatExplore_Beta2_Consolidated_Correction_Directive_FINAL_rev1.md` + developer message (copies in
`E:\sx_b2_work\in`). Base `dev/beta2` = e0e96b7 (beta.1 evidence) + dee7c24 (version 1.4.0, candidate label beta.2 —
owner decision 2026-12-09: the exe reports the version it will be promoted as). Beta.1 artifacts archived read-only in
`E:\sx_b2_work\beta1_archive` (SHA256SUMS verified). Workstreams `E:\sx_b2_<ws>` (branches `b2/<ws>`), helpers
`E:\sx_b2_work` (t_/py_/g_<ws>, mkwt.bat, BRIEF_COMMON.md).

- [x] iso: AUD-01/02/03/04/06 + systemic modal/async identity audit inventory (§3)
- [x] val: AUD-05 multinomial bootstrap coefficient summaries explicitly unavailable + disclosure + honest replay (§4)
- [x] ata: ATA-01 (x18 sum), ATA-02 (4 stale tests), adapter for candidate 1.4.0, genuine killed archives (both
      contracts), JUnit 393/378 reconciliation + validator, configured suite py3.11/3.13 (§5)
- [x] stat: §6 coverage rows (C01, C24, C42, C47, C55, G19, A-02/C23/C27), statsmodels warnings, STAT_COVERAGE.csv
- [x] hist: §7 historical controls, 16 untested rows, REQ-01..12 trace, historical_dispositions.csv
- [x] perf: frozen A4 harness; matched beta.1 vs beta.2 measurements on an idle machine (§8)
- [x] scope: Rev4 governing extracts (C-08/ATA-W02, C23/C27, G21, G0–G6, ATA-G0–G6) + owner decisions
- [x] integrate: merge workstreams, kit B2 checks (frozen replays of the identity fixes), contract SX-ACC-1.4.0b2-1
- [x] full pinned final-commit suite + configured ATA suite + kit on portable + frozen pilot
- [x] fresh-context final-commit internal audit; fix; re-run affected
- [x] build (portable, private installer, kits, evidence, source, SHA256SUMS), privacy scan, provenance
- [x] matched A4 benchmark beta.1 vs beta.2 frozen; offline/long-path/runtime inventory
- [x] registers (321-row), crosswalks, release notes, README, handoff; pre-release v1.4.0-beta.2 (installer NOT public)

### Review (2026-12-09)
- Build commit 8f8621a (tag v1.4.0-beta.2), exe dd8f909e…, `_build.json` 1.4.0 / candidate beta.2, clean; provenance PASS.
- Final-commit suite 3,889 nodes: 3,646 passed, 242 skipped, 1 xfail (B2-STAT-D03 pin), 0 failed (group 6 re-run at
  8f8621a after B2-INT-02). Kit SX-ACC-1.4.0b2-1 on the portable 307/307 (B2 31/31). ATA 0.9.0 frozen pilot 37+2,
  configured QUALIFICATION suite 395/395, 0 skipped, ACCOUNTED. Runtime = pin 622b2490.
- Internal audit GO-with-fixes (4 P2) -> fixed; re-audit GO-with-fixes (RA-01 P2 regression) -> fixed.
- Benchmark: all runs LOADED (shared machine); results identical; cancel-latency flag investigated (same two modes).
- Open owner decisions: OD-B2-01, B2-STAT-D03, C23-SR, B2-VAL-O01, AUD-05 P4, idle-machine A4, missing 45A/44C-F
  primary records, AUD23-03 reviewer controls. Installer retained privately.

## v1.4.0 Beta.3 — final consolidated correction (owner request 2026-12-09, Beta.2 8f8621a HOLD)

Input: `E:\Downloads\StatExplore_Beta2_Final_Correction_Handoff.zip` (copies `E:\sx_b3_work\in`: Developer_Correction_Request.md,
45A Rev3 record, original + Beta.2 AUD23-03 probes). All Beta.2 FINAL Rev1 requirements stay binding. Base `dev/beta3` =
eae26db. Workstreams `E:\sx_b3_<ws>` (branches `b3/<ws>`), helpers `E:\sx_b3_work` (t_/py_/g_<ws>).
Candidate label beta.3; exe still reports 1.4.0 (promotion without rebuild).

- [x] d03: B2-STAT-D03 multinomial convergence — evidence-based control (reltol/maxit + stationarity diagnostic or
      refusal), all paths (fit, comparison, Discovery, validation, generated code incl. rcode.py:872), versioned fit rule,
      independent tight MLE reference, strict xfail -> genuine pass, PF024 tolerances unchanged
- [x] c23: adjusted standardized Pearson residuals (chisq.test()$stdres + formula), distinct from Pearson residuals,
      typed record/export/replay, historical records unchanged
- [x] val: B2-VAL-O01 budget exhaustion inside a bootstrap draw -> PARTIAL; boundaries, cancel, tamper, true failure;
      OD-B2-01 confirmed scope (no new estimand) re-verified
- [x] iso: deterministic regression controls S-08/S-11/S-12/S-13 (+ further material findings scan)
- [x] evid: AUD-05 parent/subtest reconciliation (historical P4 = unverifiable, current inconsistent -> reject); sanitized
      Beta.2 raw JUnit; AUD23-03 controls retained + rerun on final source; stale placeholders
- [x] integrate: merge, version/candidate beta.3, kit B3 checks (SX-ACC-1.4.0b3-1)
- [x] full pinned suite + per-node JUnit (0eaad5b: 3842 passed / 241 declared skips / 0 failed); configured ATA under
      py3.11 + py3.13 + frozen controller (395/395, 15 subtests RECONCILED)
- [x] build portable (+private installer), frozen selftest, kit run (330/330), provenance, privacy scan, AUD23-03 11/11
- [~] matched A4 + cancellation benchmarks beta.2 vs beta.3: developer run LOADED (background apps), owner chose to
      publish as is; AUD23-05 / G25 stay OPEN; owner one-run script in release notes §9.6
- [x] Fable internal audit (owner request for this release): audit ad0010f + re-audit f5d1337 + closure fef4274; RB-01..09 fixes verified by me with the auditor repros (Fable audits only on owner request)
- [x] registers/crosswalks/release notes/README/evidence; pre-release v1.4.0-beta.3 (installer private; no stable)

### Review (beta.3)
- All six request decisions implemented; three internal audit rounds (AUD/RA/RB) found no P0-P2; all fixed.
- Gate B3-REQ-G1 honestly OPEN: idle-machine A4 run (AUD23-05, G25), Q1/Q2 + manual steps (G27), RB-05 P4 needs
  owner acknowledgement. Stable promotion needs owner GO.

## v1.4.0 FINAL — stable-release correction and qualification (owner directive 2026-12-10, Beta.3 0eaad5b HOLD)

Input: `E:\Downloads\StatExplore_v1.4.0_Final_Developer_Handoff.zip` (copies `E:\sx_v140f_work\in`: directive, developer
message, Beta.2 directive, three original replay bundles, historical SXP + provenance). Base `dev/final140` = b2ddb94.
Workstreams `E:\sx_f_<ws>` (branches `f/<ws>`), helpers `E:\sx_v140f_work` (t_/py_/g_<ws>, BRIEF_COMMON.md).
Stable metadata before freeze: `__version__ = "1.4.0"`, no candidate label. No public beta; private candidate only
(GitHub DRAFT release = private; publication only after independent Q1/Q2 GO + explicit owner authorization).

- [x] iso: B3-MAN-01 stale JN — per-request R isolation (Python-side; worker.R pinned), explicit optional outputs, class audit
- [x] interp: B3-MAN-02 additive spline narrative (term semantics, not ':' substring); §3 RRR prose format; C23 largest
      residual Results line; Cramér V wording vs contract
- [x] studio: B3-MAN-03 visible PRED-NO-ROWS (result-level reason, stale clearing, no refit); §3 false endpoint
      extrapolation warning
- [x] val: B3-MAN-04 canonical coefficient identity in draw summary + version-aware replay; §3 internal v00xx labels
- [x] integrate: merge, metadata 1.4.0 (no candidate), kit SX-ACC-1.4.0-1 (b3-1 + case F1), historical SXP in kit (D03(2))
- [x] final manual + physical checklist (docs/v1.4.0), fixtures, direct Rscript/source() commands, preflight
- [x] full pinned cumulative suite + per-node JUnit reconciliation; ATA configured suite; frozen kit; privacy scan
- [x] build portable (+private installer), provenance, SHA256SUMS, evidence ZIP, registers + Rev4 crosswalk
- [x] independent fresh-context internal audit of the final candidate; fix + re-verify
- [ ] matched A4 benchmark (corrected protocol) if machine idle; else honest OPEN
- [x] release notes, README, GO/HOLD recommendation, owner decisions; push branch; private draft release

**Review (2026-12-11).** All four findings and the §3 observations are corrected, with red on the exact beta.3 tree and
green on the candidate.
- The first build (f3630c0) failed the configured ATA run: request isolation hid state from the pinned capture probe.
  The redesign resets to the data-load baseline at request start (71d73aa); the candidate was rebuilt at fe5f5a8.
- Final evidence at fe5f5a8: suite 4171 nodes / 0 failed; ATA 395/395 RECONCILED; frozen kit 345/345; provenance PASS;
  internal audits found no P0–P2.
- Delivered as a private GitHub draft release. The gate stays OPEN for the owner decisions (F140-OD-01, F140-AUD-T01,
  AUD23-05), the physical session, independent Q1/Q2 and publication authorization. The A4 benchmark was not run
  (machine not idle): honest OPEN.

## v1.4.0 FINAL — owner dispositions of the reviewer's dev/final140 review (2026-12-11)

Reviewer: GO for private qualification, HOLD for publication. Owner dispositions: F140-OD-01 accept residual P3 (v1.5);
**F140-OD-02 implement** display-time correction notice for historical incorrect interpretations + alias legend (stored
records preserved); F140-AUD-T01 accept residual P3 (v1.5); manual items: mapped automated substitutes accepted subject to
independent verification; P4 residuals (5) accepted; AUD23-05 stays OPEN until matched A4 of the final candidate. Docs
correction: the "test tree unchanged after fe5f5a8" statement (tests/test_f140_docs.py changed in 71c122c).

- [x] OD-02a: `interpret.stored_interpretation_notes()` — false interaction sentence / per-unit wording on basis rows in a
      stored interpretation that its own term structure contradicts; shown on screen/PDF/xlsx/docx next to the
      interpretation (with the B3-MAN-01 JN disclosure); record unchanged; new records never flagged
- [x] OD-02b: `validate.historical_label_notes()` — notice + alias legend (recorded `sx_alias` map) for historical
      validation records showing internal v00xx names; Validation panel + export README; record unchanged
- [ ] tests red on fe5f5a8 / green; kit case F1 checks (frozen); regression of affected test files
- [ ] docs: release notes (dispositions, OD-02 section, test-tree statement), registers + make_registers.py, README
- [ ] build commit; full pinned suite; frozen kit; ATA configured + pilots; portable/source/kit/pilot kit/evidence;
      provenance; SHA256SUMS; import evidence; draft release v1.4.0 replaced (no publication)

### Final qualification and publication authorization (owner, 2026-12-11; `E:\Downloads\StatExplore_v1.4.0_Final_Qualification_and_Publication_Authorization.md`)

Kit: `E:\Downloads\StatExplore_Final_Qualification_Kit_v1.0.0.zip` (extracted `E:\sx_v140f_work\fqk\kit`, baseline runners
`E:\fq\base`). Conditional publication authorization: publish the exact qualified portable only when every mandatory
condition is satisfied and documented; any failure -> correct privately, repeat the applicable qualification.

- [x] build commit 5c08d39 (OD-02); push
- [ ] frozen build, selftest, kit, ATA pilot kit, source zip, provenance, inventory
- [ ] developer evidence: full pinned suite, configured ATA run + pilots, imports, registers
- [ ] bind the kit's Q1/Q2 runner (v0.9.0 + v0.9.1 + v0.9.2) to the candidate: pins, rosters diff + justification
- [ ] Q1 (fresh workspace), review; Q2 (fresh extraction, distinct run id), review
- [ ] matched performance qualification (v0.9.3 corrected protocol, Beta.2 baseline, idle classification)
- [ ] offline verification (network monitoring of the frozen app + R) and targeted physical/real-display checks
- [ ] fresh-context independent audit agent: implementation, evidence, numerics, dispositions
- [ ] Final Acceptance Record, Checklist, Gate_Register, Test_Register; registers; release notes; evidence archive
- [ ] publish only if all gates pass: exact portable, verify public SHA-256

---

# v1.5.0 — consolidated feature release (handoff 2026-12-11)

Input: `E:\Downloads\StatExplore_v1.5.0_Consolidated_Developer_Handoff.zip` + `..._Developer_and_AI_Agent_Message.md`
(copies, hashes verified: `E:\sx_v150_work\in`). Owner answers 2026-12-11: offline check = temporary Windows Firewall
outbound block for the portable exe + bundled R only; matched performance = ask the owner for an idle window.
Work dir `E:\sx_v150_work` (BRIEF_COMMON.md, mkwt/mkpin/mkhelpers, t_/py_/g_<ws>), integration `E:\sx_v15_integ`
(branch dev/v150), v1.4.0 build tree `E:\sx_v15_base` (fa919a9, read-only), v1.4.0 portable `E:\sx_v150_work\v140_portable`.

## Phase 0 — baseline (done)
- [x] v1.4.0 tag -> fa919a9; published manifest + all 5 assets match handoff §2 hashes; exe 0c9fb66a… (`base/`)
- [x] Permanent Fixtures v0.16.0 SHA 959c42cc… unpacked `E:\sx_v150_work\pf`
- [x] mice 3.20.0 (GPL >= 2) is the only new R package (all Imports already shipped); repo lock unchanged (ATA pin)
- [x] API stubs: core/numfmt.py (precision), export/edu_code.py (educational R code)

## Phase 1 — workstreams (parallel worktrees E:\sx_v15_<ws>, branches v15/<ws>)
- [x] mi: M01-M07 (merged d79018e as 9f0f681; privacy fix uncommitted, needs test run) M01-M07, MNAR imputation side of M11; V15-PF01-05, PF13, PF16 (storage), PF17
- [x] pool (merged ca46182): M08-M10, M12, M13, M11 comparisons; MI-R01..R22; V15-PF06-12
- [x] teach (merged 4f151ef): T01-T09, SIM01-11, V15-PF14, 06 matrix lesson coverage
- [x] rcode: R01-R06, V15-PF15 (merged 718052a; open: MI binding, owner-review list)
- [x] prec (merged 090c8f2): A11 adaptive precision (policy doc + pinned tests first)
- [x] carry (merged cfd8f73; A09 cause not established -> owner disposition; A10 real-display B2/B3 rerun pending): A07 OD-01, A08 AUD-T01, A09 QUAL-01, A10 QUAL-04
## Phase 2 — second wave
- [ ] migui (running, v15/migui): Missing Data & Imputation workspace on the mi/pool API (Overview, Patterns, MCAR, Plan, Run, Sets,
      Pooled, Sensitivity, Code & Audit), MI teaching links + MI educational code binding
- [ ] kit/ATA/PF v0.17/runner prep + packaging (running, v15/kit): new kit checks (MI, teaching, edu code, precision, native dialogs), ATA adapter/contract version for
      v1.5 (worker.R unchanged), Permanent Fixtures v0.17.0 (append-only), bound qualification runner (from 0.9.2-F140.3)
## Phase 3 — integration and freeze
- [ ] merge, full cumulative suite, registers (requirements 07, methods 06, MI routes 08, defects, gates, tests)
- [ ] version 1.5.0 metadata frozen (candidate null), README, release notes
- [ ] build private candidate; frozen self-test; kit; ATA configured + pilot
## Phase 4 — qualification
- [ ] Q1, Q2 on the exact frozen candidate; F140-QUAL-01 stress; native dialogs real display
- [ ] offline run (firewall block) ; matched performance vs v1.4 (owner idle window)
- [ ] fresh-context AI review (G5); final acceptance record, delegated authorization (no owner signature)
## Phase 5 — publication
- [ ] tag build commit v1.5.0, publish exact portable + source + kits + runner + fixtures + evidence + SHA256SUMS
- [ ] verify public digests/download, Latest; README; memory

## Integration log
- 47176ec: combined v1.5 files 1,616 passed / 1 opt-in skip after two cross-workstream test fixes
- 9f0f681: mi merged; MI + registry + project compat 155 passed
- Pending owner: mi test-run permission; MI-R12/13/14/20 refuse vs packages; F140-QUAL-01 disposition; real-display runs
- Integrator defaults (to record in decision register): Welch df_com = min; prop_one logit Wald labelled; glm default
  convergence disclosed; D3 not implemented; numfmt 3-decimal floor kept; exports v1.4 format unless opted in;
  project format 3 only with imputation sets; short MI code labelled not exact for draws
- 2026-12-12 owner took every recommendation: mi test run OK (100 passed; privacy fix e96978c merged 1ec148b);
  MI-R12/13/14/20 refused with reason; F140-QUAL-01 -> P4 monitoring; real-display runs when prompted; offline block
  also covers Rterm.exe + R.exe; PF055_085 e-mail files published as sanitized derivative verified against originals
- 4da4a0a: version 1.5.0 (pyproject, iss), `--ata-pilot-x19` frozen seam (byte copy of the adapter worker), inherited
  identity tests successor-aware (v1.4 kit history built with __version__ pinned to 1.4.0)
- running: full suite on 1ec148b (pin2, full2.bat); agents fix (PF102 text, sanitized PF archive, A08 tooltips,
  a7 test order, explorer 0.0%), FQ150 (offline Rterm, MI/teaching perf drivers, binding), docs (registers, notes, README)
- next: PF17 500-replicate run after the full suite (idle-ish machine), merge agents, build candidate
- Candidate FROZEN: build d379a4d (clean; src_digest dc791229…; exe 57defaf6…; portable 195a9e30…); frozen selftest OK;
  ATA inventory bound (real build = pin 51e78a39…); acceptance kit 1ed459ca…; ATA pilot kit 70f239fb… (controller
  0e5d134c…); source zip = git archive d379a4d, provenance OVERALL PASS; assets in E:\sx_v150_work\release\assets
- running: suite of record on pin3 (d379a4d, full3.bat); FQ150 binding steps 1-6
- next: kit 396 real display + N1, ATA configured + pilot, PF17 500 reps, owner idle window (perf calibration -> seal ->
  PERF timing), Q1, Q2, offline (elevation), fresh AI review, registers fill, publish

# v1.5.1 — consolidated corrective (post-release audit of v1.5.0, build 241076d)

Input: `E:\Downloads\StatExplore_v1.5.1_Developer_and_AI_Agent_Message.md` + `..._Consolidated_Independent_Audit_and_Correction_Handoff.zip`
(unpacked, SHA256SUMS OK, in E:\sx_v151_work\in). 23 source findings SX150-AUD-001..023 + SX150-EVD-001.
Owner answers 2026-12-13: GitHub DRAFT release only (v1.5.0 stays Latest; owner decides publication); offline firewall
test DEFERRED (owner-approved); matched performance DEFERRED (owner-approved).
Owner answer 2026-12-14 (OWN-151-03): D1 Reiter small-sample df refused whenever c2 <= 0 (G5 part A N1).

Integration branch dev/v151 (E:\sx_v151_integ) from main 6cb4473; baseline pin E:\sx_v151_base (241076d, read-only).
Helpers E:\sx_v151_work (t_/py_/g_<ws>, BRIEF_COMMON.md).

## Phase 1 — workstreams (branches v151/<ws>, worktrees E:\sx_v151_<ws>)
- [x] mcar: AUD-001, 002, 003, 004, 005, 006, 010 (+ adjacent pooling numerics)
- [x] routes: AUD-007, 008, 009, 011, 012, 013, 014 (+ sensitivity lock binding, PMM guidance V150-PF17-01)
- [x] teach: AUD-015, 016, 017, 018, 019 (+ V150-REV-05/06/09 dispositions, SIM11 scope label)
- [x] store: AUD-020, 021, 022, 023 (+ native MI storage lifecycle, old projects, Parquet/Qt tests)
- [x] evid: EVD-001 (format-aware sanitizer, public-2 derivative of v1.5.0 evidence, ledger, placeholders)
## Phase 2 — integration
- [x] merge branches, resolve conflicts, version 1.5.1, kit contract SX-ACC-1.5.1-1 (+ corrective checks), ATA additions
- [x] full suite of record on pinned clean extract (ATA env set): full1 on 4a095b2 = 6691 tests, 0 failed, 251 declared skips
- [x] V150-MIGUI-02 / V150-TEACH-OBS-01 / F140-QUAL-01 dispositions (open P4 disclosed; F140-QUAL-01 monitored)
## Phase 3 — freeze + qualification
- [x] frozen build, self-test, provenance; kit real display; ATA configured + pilots; FQ runner rebind; Q1, Q2 (on 2d8f5fd)
- [x] performance + offline: owner-approved deferrals (record, not pass)
- [x] fresh-context AI review (corrections + evidence) → dispositions (G5 part A, six reviews 2026-12-14, G5 part B)
## Phase 4 — records + delivery
- [x] docs/v1.5.1: defect register, traceability, red/green, release notes, gate/decision/test/run registers, acceptance record
- [x] consolidated correction/evidence ZIP + SHA256SUMS; README
- [ ] push dev/v151; GitHub DRAFT release v1.5.1 (tag on 2d8f5fd, qualified bytes)
- [ ] owner: review of the DRAFT release; ratify INT-151-01 .. 11, SX151-EVID-A02, known limitations; publication decision

## Integration log (v1.5.1)
- 8b78206: five workstreams merged (store, routes, evid, mcar, teach)
- 3322ed8 version 1.5.1; df633fc kit SX-ACC-1.5.1-1 = 396 inherited + X151 (12) = 408, teaching pin 3a05b2a6 (X151 12/12
  red on 241076d, 12/12 green); 63e7f9c historical binding of the v1.5.0 register tests (src_digest ac6b466d; 20 passed
  on records tree 6cb4473); dc1ee94 V150-REV-06 for_plan unbound not EXACT (docs/v1.5.1/SUPERSEDED_TESTS.md);
  36b2d42 README; 4a095b2 ATA adapter 0.10.1 (candidate 1.5.1, contract 1.9.0 unchanged, 0.10.0 legacy + 3 v1.5.0 pilots)
- open: fresh 0.10.1 ATA pilots + rebuilt ATA pilot kit and env file before the configured qualification run;
  README "(candidate, not published)" wording vs FAUD-08 state-neutral README rule - decide before freeze
- c26acd8 superseded by G5 part A (N1 - N7, fixed in 86f4f34); 86f4f34 qualified up to the ATA pilots (full2 7003 / 0
  failed, kit 408 / 408) and superseded by the six independent reviews of 2026-12-14 (pooling deep tail / df overflow,
  MI display levels / margin p / v1.5.0 one-sided notice, sanitizer hardening); refreeze 2d8f5fd (src cb880f61…)
- 2d8f5fd qualified: build OK; full2 7515 / 7264 / 251 declared skips / 0 failed; kit rd 408 / 408, N1 9 / 9; ATA
  configured 429 + 15, pilots 41 + 2 / 32 GUI / 55 anchors; F151 bound + sealed; Q1 0a369053 (42 stages, 0 FAIL /
  BLOCKED); Q2 69eafbd7 (28 stages, 0 FAIL / BLOCKED); G5 part B GO-with-conditions
- packaging: sanitizer 1.0.1 (66eb2c7 historical manifest entries, fb886bf matmul '@'), synthetic samples private-only
  (SX151-EVID-A02); evidence mirror extended to every workstream red / green folder cited by the records

### Review (v1.5.1)
- Result: one corrective candidate 2d8f5fd for the 24 audit findings; 37 unique new root causes (P2 9, P3 22, P4 6),
  every finding red on 241076d and green on the candidate against an independent oracle; no new package, worker.R /
  packages.lock.json / ATA contracts unchanged; v1.5.0 bytes unchanged (public-2 derivative ships with v1.5.1).
- Qualification: every stage of the exact candidate ran except PERF / OFFLINE (DEFERRED_OWNER_APPROVED, OWN-151-01 /
  -02). Gates G0 - G3, G5 REVIEW_REQUIRED (developer-side, not independent certification), G4 DEFERRED (part), G6
  owner. Release form: GitHub DRAFT (OWN-151-04); v1.5.0 stays Latest.
- Open for the owner: INT-151-01 .. INT-151-11, SX151-EVID-A02, known limitations; open P4 observations disclosed.
- Two refreezes were needed (c26acd8 -> 86f4f34 -> 2d8f5fd), both from fresh-context reviews done before qualification
  finished; the second cost one qualification chain (about 2.5 h) but closed 2 P3 source defects and several edge cases.

---

# v1.6.0 — consolidated feature release (former v1.6 + v1.7) — plan (2026-12-14)

Input: owner message + `StatExplore_v1.6.0_Consolidated_Developer_Handoff.zip` (hashes OK) in `E:\sx_v160_work\in`.
Baseline: v1.5.1 build 2d8f5fd; branch dev/v160 from main 3dab75f. Owner chat decisions OWN-160-01..04
(`E:\sx_v160_work\OWNER_DECISIONS_CHAT.md`): publish as Latest when all gates green; firewall-block offline test;
ping owner for idle perf window; 2–3 agents at a time. Workstreams A–K in worktrees `E:\sx_v16_<ws>`, helpers and
`BRIEF_COMMON.md` in `E:\sx_v160_work`.

## Phase 1 — binding (handoff order step 1)
- [ ] B1 baseline: download official v1.4.0/v1.5.0/v1.5.1 assets, verify vs Baseline_Assets.csv; ancestry 2d8f5fd
- [ ] B2 route roster: crosswalk 299 inherited registry rows (final records, not build snapshot) + split 84 matrix rows into production route IDs with CORE/VERIFY disposition
- [ ] B3 per-route contracts (estimand, defaults, df/uncertainty, refusal ids), predeclared tolerances, PF105–130 allocation
- [ ] B4 R package register (need vs existing 128; versions, licences, separate pinned library, offline install, ATA lock extension)
- [ ] B5 owner decision batch (material scope/method only) — send to owner
- [ ] A0 v1.5.1 closeout actions 1–7 (decision register, records reconciliation, INT-151-11 public derivative, closeout record)

## Phase 2 — implementation (2–3 workstreams at a time)
- [x] A infra (merged 0843a50; X01 partial -> infra2): derived-variable DAG, questionnaire scoring, longitudinal inspector + reshape, centering (D01–D04); X01 precision; schema versioning
- [ ] B reliability/scoring R01–R10 + scale assistant
- [ ] C agreement A01–A09
- [ ] D PCA/EFA F01–F09
- [ ] E advanced mixed L01–L05, L09–L12 + structured formula editor
- [ ] F longitudinal L06–L08 + covariance structures
- [ ] G multilevel mediation/moderation M01–M05
- [ ] H research design/power P01–P06
- [ ] I MI I01–I08 incl. custom contrast GUI, PMM guidance
- [ ] V AMD V01–V04
- [ ] J integration: Teaching T01–T05, viz, reporting, guided assistant
- [ ] PF v0.18.0 campaigns PF105–PF130 (independent references)

## Phase 3 — qualification
- [ ] kit (408 inherited + new), ATA 1.9.0 ext, runner FQ160, full suite of record (clean source extract, ATA env)
- [ ] freeze + build; real-display kit; Q1; Q2; offline (firewall, owner admin prompt); matched perf (owner idle window)
- [ ] fresh-context AI review (G5) — GO/HOLD
- [ ] registers, release notes, acceptance record, README; publish v1.6.0 Latest (OWN-160-01)
- [ ] (records/docs ws) OWN-151-07 into docs/v1.5.1 make_registers.py; OWN-160-14 sanitized replacement fixtures + identifier-scan gate; attach 8 INT-151-11 derivatives to v1.6.0 release (OWN-160-13)
- [ ] (records) historical binding of tests/test_v151_docs.py src_digest/register tests to v1.5.1 build (as docs/v1.5.1/HISTORICAL_TEST_BINDING.md did for v1.5.0)
- [ ] (J/integrator) v1.6.0 worked-example registry + fixture (T06 test fails for every new registry key; V15-PF14 immutable); update method.C52 / unsupported.reliability_efa texts
- [ ] SIM id allocation across workstreams (B SIM12, C SIM13)
- [ ] A06 MC-A06-FULL result (E:\sx_v160_work\agree\mc_full\full_a06.csv, ETA ~22:30) -> keep or typed refusal (OWN-160-09)
- [ ] (owner batch) P02 GEE null Type I 0.071 (3.05 MCSE, REVIEW_REQUIRED; sandwich small-sample, decisions = native geepack)
- [ ] (flake watch) GUI teaching selection crashed once under load (pw1), passed on rerun (pw2 1239 passed); infra2 saw a discovery-tooltip timeout too
- [ ] (roster) power ids p06.excess_failures/partial_result/resume_mismatch/too_many_processes, p03.capacity_exceeded, p01.known_cov_family; test_v160_power_teach glossary "last 7 terms" assumption -> lookup by term
- [x] F long merged (08cffce); extension page anchoring in passes (8804d7d); ifix merged (7361dbb): T06 v1.6 registry, A08 MOVER PASS (0.953/0.956), historical binding, factor_score, roster 654, render routes, stale lessons
- [ ] (owner batch) L08 nonlinear REML refused; L05 Gamma Laplace refused; optimizer stopping-rule tightening (glmer tolPwrss, GLMMadaptive, mmrm factr, nlmeControl) — integrator-accepted, disclose
- [ ] test_a5_teach EXT_A4_08 slot inventory = BY_KEY (needs supersession); long/power keys into PF127 registry; long/power roster ids; SIM16/17 registered; C48/advanced_multilevel lessons after F/H
- [ ] gen/xwalk.py, gen/pkgs.py absolute paths -> relative
- [x] V amd merged (423a403): V02 GLMM validation refused (OWN-160-09, bias 7.2 MCSE); CLMM/MMRM new-cluster only
- [ ] (ifix r3) amd ids v02.forecast.unsupported_engine, v02.validation.{glmm,clmm,mmrm}.uncalibrated, v03.preprocess.full_data_learned; AMD worked example + typed 0.12 records for amd_structured_*; inherited AMD_VALIDATION_DEFERRED texts -> point to new workspace; V03 switch to I training-only API if added

# v1.6.1 corrective (AUD160-001..003) — plan (2026-12-17)

Input: `E:\Downloads\StatExplore_v1.6.1_Consolidated_Correction_Handoff.zip` (copies + hash check `E:\sx_v161_work\in`).
Baseline v1.6.0 build 3b4309b. Branch dev/v161 (worktree `E:\sx_v161_integ`, helpers `E:\sx_v161_work`).
Owner answers 2026-12-17: OWN-161-01 PF practical fill; OWN-161-02 OWN-160-01..25 re-confirmed; OWN-161-03 P2 ratified;
OWN-161-04 conflicting duplicate counts once, flagged. Private frozen candidate + GitHub DRAFT only; no publication.

- [x] AUD160-001/-002/-003 code fix + permanent regression tests (4b611b8; red 23 fail on v1.6.0 src / green 41 pass)
- [ ] Fresh-context review of the fix (before the qualification chain)
- [ ] PF v0.19.0 practical fill (shared verifier, native reruns, PF121/PF128, PF130 from v1.6.1 gates) — ws pf
- [ ] Traceability reconciliation tool (703 rows / 84 families) — ws trace
- [ ] Version 1.6.1, kit SX-ACC-1.6.1-1 (+AUD160 checks), ATA bind, runner FQ161, perf/offline contracts rebound
- [ ] Freeze build, suite of record, kit, ATA pilots, Q1/Q2, traceability on the v1.6.1 SoR
- [ ] OWNER_ATTENDED_STEPS v1.6.1: offline A1/A2 + four-version perf (exact session setup + block commands)
- [ ] Registers, release notes, README, defect/decision registers (AUD160-001..003, OWN-161-01..04)
- [ ] G5 fresh-context review of the frozen candidate; push dev/v161; tag; GitHub DRAFT release; await owner

# v1.6.2 — corrective (AUD161-001, wide-to-long coding probes, G5-04) — plan (2026-12-21)

Input: `E:\Downloads\StatExplore_v1.6.2_Consolidated_Correction_Handoff.zip` (SHA256SUMS verified; work copy
`E:\sx_v162_work\in`). Baseline v1.6.1 build e23cff2 (published; main fd9c81eb). Branch dev/v162, worktree
`E:\sx_v162_dev`. Owner: private frozen candidate only; no publish / tag / v1.7 without explicit approval.

- [x] Reproduce AUD161-001 natively (Windows Python 3.11.1, pandas 3.1.1) on v1.6.1 src; auditor scripts before/after
- [x] Fix: dates / durations refused before numeric conversion (numeric, occasion index); date/time coding type-safe
      (numbers, durations, tz mismatch refused; missing mask kept; finite output); wide-to-long declared coding binding;
      inspector spacing uses the occasion-index tolerance (G5-04)
- [x] Source tests tests/test_v162_aud161.py (red 16/18 on v1.6.1, controls pass on both; green 18/18)
- [x] Kit case X162 (7 checks) green from source
- [ ] Version 1.6.2 + kit SX-ACC-1.6.2-1 (502 / 12) + successor test rules (template 7a7af2b5)
- [ ] ATA adapter 0.11.2 (template 59d0d710)
- [ ] Runner FQ162 + perf protocol PERF162-REV-1 (template 81196a2a); stage for test_v161_pf0191.py (post-freeze gap)
- [ ] Records: decisions, registers, traceability, capability register, release notes, owner steps (final), review
      register CSV (26 rows), freeze notes (template a33bb27f)
- [ ] Build, suite of record, kit real display + native dialogs, ATA pilots + configured, FQ162 bind/seal, Q1, Q2,
      trace, PF130 rebind, stress, privacy gates, assets + SHA256SUMS
- [ ] Fresh-context review (G5); re-freeze if bytes change
- [ ] Private delivery (GitHub DRAFT at most); owner-attended G4 offline + perf stay PENDING_OWNER

### v1.6.2 review (private candidate)

- [x] AUD161-001 root cause fixed (dates typed before numeric coercion; refusal with Date / time pointer); W2L-01..05 and G5-04 fixed; DEV162-01 (aware dates, naive origin) fixed.
- [x] Red/green: test_v162_aud161 16 fail on v1.6.1 → 18 pass; auditor probes 6 DIFFERENCE → 0; kit X162 5/7 fail on v1.6.1 → 7/7.
- [x] Frozen build dc386fb: SoR 9869 PASS / 0 FAIL, kit 502/502 real display, Q1 0 FAIL/BLOCKED, Q2 0 FAIL/BLOCKED, stress, privacy/host/history gates PASS.
- [ ] Owner: G4 offline + performance, attended real-Excel step §2.23, ratify INT-162-01..10 and FREEZE162-02..06, decide FREEZE162-05 (accept or re-freeze), Q2-POWER-ENV equivalence, PF v0.19.2.
- Not published, not tagged; no v1.7 work.

# v1.6.3 — corrective (AUD162-001, AUD162-002, FREEZE162-05, time-handling audit) — plan (2026-12-22)

Input: `E:\Downloads\StatExplore_v1.6.3_Consolidated_Correction_Handoff.zip` (SHA256SUMS verified; work copy
`E:\sx_v163_work\in`, nested v1.6.2 review package in `in\inner`). Baseline v1.6.2 build dc386fb (published; main
51097e84 = records only). Branch dev/v163, worktree `E:\sx_v163_dev`. Owner: all 11 review recommendations approved;
private frozen candidate only; no publish / tag / v1.7 without explicit approval; owner checks (real Excel, offline,
matched timing) stay pending until the final build.

- [x] Reproduce natively on dc386fb (labels / fixed / clock / extra): clock dependence reproduced (two encodes differ);
      the "now"-twice false eligibility did not reproduce on Windows (5/5 runs resolved one instant) -- same root cause
- [x] AUD162-001 fix: fixed, complete ISO dates / date objects only under Date / time coding (values and origin judged
      before parsing; relative, time-only, partial, locale and numeric values refused; declared offsets honoured)
- [x] AUD162-002 fix: numbers / booleans / mixtures refused typed; unorderable mixed schedule typed refusal; stored time
      column read back under the declared coding before a dataset is returned
- [x] INT-162-10: AR(1) spacing note never computed from date storage ticks; GUI selectors exclude date columns (test)
- [x] tests/test_v163_aud162.py red 35/56 on dc386fb, green 56/56; neighbouring time suites 140/140
- [x] FREEZE162-05: isolated runner assembly (tests/runner_isolation.py); forced preload red 3 ERROR -> 4 pass; 36/36
- [x] Time audit TIME-01..14 (workstream time) + route exposure of AUD162-001 / -002
- [x] Version 1.6.3, kit SX-ACC-1.6.3-1 (509 / 12, case X163), ATA 0.11.3 (workstream kit)
- [x] Runner FQ163, PERF163-REV-1 (optional baseline switch needs owner confirmation), offline F163, owner bundle (fq)
- [x] Records: decisions, registers, 27-stage dispositions + new stages, reconciliation (decision 9), W2L ids, trace,
      real-Excel checklist, owner steps
- [x] Freeze: build, suite of record, kit real display, ATA, FQ163 bind / seal, Q1 + Q2 (FREEZE162-05 in the combined
      runner), stress, privacy gates, assets + SHA256SUMS, owner Windows bundle with verified preflight
- [x] Independent fresh-context review; re-freeze if application bytes change
- [x] Private delivery; PF v0.19.2 after finalization; owner-attended G4 / Excel stay PENDING_OWNER

## Review (v1.6.3, 2026-12-23)
- Reviews: REV1 (no P0-P2; 2 P3 + P4s corrected) and the final audit (no P0-P2; FA163-P3-1..3 + P4-1 corrected in
  a1bad630, re-verified); frozen build 45b4b87 (records 40965c10).
- Suite of record 10033 pass / 0 fail; kit 509/509 real display; ATA 471 + pilots 0 fail; Q1 59 + 18 review, Q2 35 + 8
  review, 0 FAIL / BLOCKED (v162_kit and v163_kit pass); stress, trace, PF130 successor, privacy gates pass.
- Disclosed: FREEZE163-02 (runner root <= 9 characters for v163_kit, P3, next version), FREEZE163-03 (host memory;
  orphaned stage tree), FA163-P4-2 / REV1-P4-05 (text-date encoding speed).
- Owner delegated the release decision; published v1.6.3 (tag on build 45b4b87). Open: G4 (Excel, offline, timing),
  AUD162-002 disposition, PERF163-C1/C2, PF v0.19.2.

# v1.7.0 — CFA / SEM + the v1.6.4 corrections — published (2026-12-25)

## Review (v1.7.0, 2026-12-25)
- Shipped: CFA / SEM page (builder, path diagram and validated lavaan-style syntax; CFA ML / MLR / WLSMV, path and latent
  SEM with mediation, omega / AVE / HTMT, multigroup invariance, publication export) on the bundled lavaan 0.7-4 +
  semTools 0.5-10 (with pbivnorm, quadprog), checked against an independent NumPy oracle; plus the v1.6.4 corrections
  (AUD163-001 / -002, FREEZE163-02 / -03 in runner F170), never released separately.
- Results on frozen build 3d2316f9: suite of record 10702 pass / 0 fail / 271 skips declared; kit SX-ACC-1.7.0-1
  532/532 real display (S170 23/23); ATA 492 testcases / 0 fail; Q1 91 stages (70 + 21 REVIEW_REQUIRED), Q2 45 (36 + 9),
  0 FAIL / BLOCKED at stage level (check-level `Q2-POWER-ENV` environment-string diagnostic, as in v1.6.3); FREEZE163
  demonstration 14/14; stress and privacy gates (assets + history) PASS.
- Reviews: Fable code review GO after four re-reviews (0 open P0-P2); final release sign-off GO on the frozen bytes.
- Published v1.7.0 (tag on build 3d2316f9; records e085218e, README d597ea06).
- [ ] Owner: G4 offline round OWNER_DEFERRED (OWN-170-10; not a pass); real-Excel checklist and matched timing
      (PERF170-REV-1) PENDING
- [ ] Owner ratification: DEV-170-01 / -02 / -03 / -B02, OWN-FX2-01, INT-170-01..12, OWN-164-01 / -02, OQ170-01 / -02,
      PERF170-C1 / -C2, RP-16 (records path / reviewer-name rule)

# v1.8.1 — corrective (A180-01, A180-02, A180-03, LAY-181-01) — plan (2026-12-30)

Input: independent audit of 1.8.0 (docs/v1.8.1/PLAN_v1.8.1.md). Baseline: published build e94dbf2e, main 4ed252f2. Branch dev/v181, worktree `E:\sx81_dev`.
Owner: corrective only; the candidate goes back to the independent reviewer before publication; no 1.9.0 work.

- [x] Reproduce both findings on the frozen source and on the code inside the published exe
- [x] A180-01: one arm index over both sides, local labels per name with a reason, history, export, methods text
- [x] A180-02: written decimals recorded on import (CSV, Excel text cells); question only when it decides
- [x] Saved results on held input: out of date, not exported, readable
- [x] LAY-181-01: number fields keep their width; every page measured at 100 / 125 / 150 % with the Windows style
- [x] Open planned checks: MA-003, -016, -020, -028 (keyboard), -031, -032, -033, -036
- [x] Kit case X181, page tests, save ended from outside
- [x] A180-03 crosswalk, MA-038, MA-043, MA-044 records
- [x] Version 1.8.1, kit SX-ACC-1.8.1-1, adapter 0.13.1, runner F181, freeze scripts
- [x] Full older suite on the corrected source; independent review; corrections; review of the corrections
- [x] Freeze: build, kit, ATA, suite of record, Q1 / Q2, native R, portable trials, second build
- [x] Records: acceptance tracker (69 rows + audit columns), release notes, gates; final review; private candidate for the reviewer
- [x] Published as Latest on the owner's instruction (OWN-181-02), tag v1.8.1 on d0d2b185

Result (31 December 2026), build d0d2b185: suite 12,458 pass / 0 fail / 272 declared skips / 2 open deviations; kit 589 of 589; adapter 514 of 514; Q1 (attempt 2) and Q2 without a failed test;
second build identical. Attempt 1 of Q1 did not pass (4 crashes, 10 failed tests, very probably lack of memory) and is kept. Open: external independent review, owner decisions (DECISIONS_v1.8.1.md), owner checks.
