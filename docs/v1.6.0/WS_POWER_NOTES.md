# Workstream H (power) — research design and model-refitting power (P01–P06, T01–T04 for P)

Branch `v16/power` (from dev/v160 29ec016). Binding: CONTRACTS.md §0 / §7, ROUTE_ROSTER.csv rows P01–P06,
OWNER_DECISIONS_CHAT D17 / OWN-160-09. Status table at the end.

## 1. Pinned conventions (written BEFORE any app output existed; commit order is the evidence)

### 1.1 Data-generating process (DGP) — `design/simulate.py::DGP`

Structures (one row per observation; row order is part of the contract):

| structure | units | row order |
|---|---|---|
| `two_level` | level-2 units j = 1..J (clusters or participants); arms by position: units 1..J0 control (trt = 0), J0+1..J treatment | j, then occasion t (or within-cluster index) |
| `three_level` | sites k = 1..K (`sites`), C clusters per site (`clusters_per_site`), observations per cluster; treatment assigned at level 3 (sites, by position) or level 2 (clusters, by position over the global cluster index) | k, j, i |
| `crossed` | subjects s = 1..S (treatment at subject level by position) fully crossed with items b = 1..B, R replicates per cell | s, b, r |

Cluster sizes: a declared list cycled over the level-2 units (deterministic; identical in every replicate). Time: a
declared schedule (possibly irregular); with a schedule each level-2 unit has len(times) occasions and the cluster
sizes are not used. Fixed part: intercept, trt, time, trt:time, optional observation-level covariate x ~ N(0, 1).
Families: gaussian (identity), binomial (logit), poisson (log, optional exposure ~ U(lo, hi) as offset), nb2 (log,
theta), ordinal (cumulative logit, thresholds tau_1 < ... < tau_{K-1}).

**Draw order per replicate (pinned; the native reference generators reproduce it independently):**

1. stream: `RNGkind("L'Ecuyer-CMRG"); set.seed(seed)`; replicate i uses the stream obtained by applying
   `parallel::nextRNGStream` i times to that seed's `.Random.seed` (i = 1, 2, ...). Independent of batching,
   scheduling and the number of worker processes.
2. level-3 effects (three_level): `rnorm(K) * sd3`.
3. level-2 effects: `Zu <- matrix(rnorm(J * q), J, q)` (column-major), `U <- Zu %*% chol(G)` (q = 1 or 2:
   intercept, time slope); G must be positive definite (q = 2) or a positive scalar.
4. crossed item effects: `rnorm(B) * sd_item` (crossed only, after step 3 with J = S subjects).
5. covariate (if declared): `x <- rnorm(N)`.
6. exposure (poisson/nb2 with offset): `e <- runif(N, lo, hi)`.
7. outcome: gaussian `z <- rnorm(N)`; residual e_1 = sigma z_1 and, within a unit, e_t = rho e_{t-1} +
   sigma sqrt(1 - rho^2) z_t (rho = 0: iid); binomial `rbinom(N, 1, plogis(eta))`; poisson `rpois(N, exp(eta +
   log e))`; nb2 `rnbinom(N, size = theta, mu = exp(eta + log e))`; ordinal `ystar <- eta + qlogis(runif(N))`,
   y = 1 + #{k: ystar > tau_k}.
8. attrition (always drawn, even with zero probabilities): `ud <- runif(N)` (dropout), `ui <- runif(N)`
   (intermittent). Monotone dropout: at occasion t >= 2 of a unit not yet dropped, the unit drops if ud < h_t where
   h_t = h (MCAR) or plogis(a + b * y_{t-1}) (MAR on the previous outcome, gaussian/binomial/count); every row from the
   dropout occasion on is missing. Intermittent MCAR: a row (occasion >= 2) is missing if ui < p_int. Occasion 1 is
   always observed. Missing outcomes are NA; the planned analysis' listwise rule removes them (no imputation).

Dataset identity per replicate: `h1 = sum(y, na.rm)`, `h2 = sum(y * seq_along(y), na.rm)`, `n_obs`, written with
`sprintf("%.17g")`; the native reference must reproduce them exactly (EXACT).

### 1.2 Planned analysis — fitted EXACTLY as the app fits a dataset

- `engine = "structured"`: the StructuredModel of workstream E (`analysis/model_builder.py`), fitted by the
  unchanged R body of `analysis/mixed_struct.build_script` (StructOptions(diagnostics = False, plots = False,
  influence = False)) on each replicate's data prepared by the unchanged `rbridge.codegen.data_load_parts` prepare
  part (codes -> labelled factors as for any imported dataset). Engines: lmerTest::lmer (REML default,
  Satterthwaite default; Kenward-Roger and Wald z options), glmer Laplace/AGHQ, glmer.nb, clmm — exactly E's rules.
- `engine = "gee"`: the inherited GEE route (`analysis/mixed.build`, estimator gee, binomial or gaussian,
  exchangeable working correlation, robust Wald chi-square(1)).
- `engine = "known_cov"` (route `P01.control.known_cov`, separate label "known-covariance GLS z test (control; not
  a refitted analysis)"): GLS with the TRUE V of the complete design, z test. Allowed only as this labelled control.
- Test: two-sided, alpha default 0.05, p of the target fixed-effect column (e.g. `trt`, `trt*time`) from the route's
  own table; reject iff p < alpha.
- Refusals: true variances requested inside a refitted route -> `p01.true_variance_in_analysis`; a design-effect
  substitute for the refitted model -> `p01.design_effect_substitution`.

### 1.3 Replicate classification (never redrawn)

- `valid`: fit returned, converged (E's `sx_conv`), target p finite. Singular (boundary) fits are valid and counted
  separately (`singular`), because the planned analysis reports them unchanged.
- `failed:<reason>`: R error (`error`), not converged (`nonconvergence`), typed refusal of the route (e.g.
  `l05.binary.separation`, `l04.nb2.poisson_boundary`) (`refused:<id>`), target not estimable / p not finite
  (`nonestimable`), too few observed rows (`insufficient_data`).
- Unconditional power = rejections / attempts (failures count as non-rejections); conditional power = rejections /
  valid. Both labelled. Type I error is the same quantity under a null DGP (target effect 0), labelled as such.
- Decision rule (predeclared): failures > 10 % of attempts -> "no validated recommendation" flag
  `p06.excess_failures` (counts shown, estimate kept but marked).
- Pre-run eligibility (binomial / count): expected events per cluster under the fixed part (both arms, first
  occasion) below 1.0 -> refusal `p02.rare_outcome`.

### 1.4 Monte Carlo engine (P06, D17)

- Fixed mode: R replicates (default 1000), batches of 200.
- Adaptive mode (default): batch 200, minimum 400, maximum 5000, stop after a completed batch when the 95 % Wilson
  half-width of the unconditional power <= 0.02 (user overrides recorded). The rule uses only the precision; a request
  to stop when power reaches a value is refused (`p06.stop_on_power`). Batches are evaluated in index order on the
  contiguous completed prefix, so the result is identical with 1 or 2 workers.
- Interval: Wilson score at the stated confidence; Clopper–Pearson when 0 or all replicates reject. Under adaptive
  stopping the interval is labelled "fixed-n interval, descriptive under adaptive stopping". Calibration (PF120):
  true power in {0.05, 0.5, 0.8, 0.95}, 1000 adaptive runs each, coverage >= 0.93 required (Bernoulli streams through
  the app's own stopping function; known truth).
- MCSE = sqrt(p(1 - p)/R) reported alongside.
- Cancellation: kills the worker processes (process tree) at once; completed batches kept; result status PARTIAL,
  "not final" label; no stray R processes. Resume: journal CSV appended per batch plus a header (design hash, seed,
  RNG kind, R and package versions, analysis-script SHA-256); resume only when the header matches AND the last stored
  replicate recomputes to the identical dataset identity and decision.
- Resource estimate: seconds per replicate from the first batch x remaining maximum, shown before continuing.
- Curves / sample-size search: a user grid of level-2 units per arm (or sites / subjects); each point an independent
  run with the same seed (common random numbers, stated). Decision rule: the smallest grid value whose lower 95 %
  bound >= target; no monotonicity assumed and no interpolation; "no grid value qualifies" otherwise.

### 1.5 P03 recruitment

Per arm: analysable target n_arm, attrition a (entered decimal, exact rational arithmetic), recruited =
`design.power.inflate(n_arm, a)` (inherited V151-C-08 / INT-151-04, unchanged); clusters per arm = ceil(recruited /
cluster capacity) (exact integer); planned capacity = clusters x capacity; the four numbers are reported separately.
Simulation designs report planned rows, recruited units and the mean analysable rows / units over replicates.
Capacity shortfall (declared maximum clusters per arm too small) -> refusal `p03.capacity_exceeded`.

### 1.6 P04 closed forms (SF tier against an independent implementation; MC check with MCSE)

- ICC(1) and ICC(C,1) precision: Bonett (2002) n = 8 z^2 (1 - rho)^2 (1 + (k - 1) rho)^2 / (k (k - 1) w^2) + 1
  (approximation, labelled) plus the expected exact-F CI width at that n by simulation.
- ICC power for H0 rho = rho0 vs rho1 (Walter, Eliasziw & Donner 1998, exact under the normal one-way / two-way
  consistency model): power = P(F(df1, df2) > (1 + k theta0)/(1 + k theta1) F_{1-alpha}(df1, df2)), theta = rho/(1 -
  rho), df1 = n - 1, df2 = n (k - 1) [ICC(1)] or (n - 1)(k - 1) [ICC(C,1)]; smallest n by scan.
- ICC(A,1) or a planning type different from the analysis type -> `p04.icc_type_incompatible`.
- Cronbach alpha precision: Bonett (2002) n = 8 k/(k - 1) (1 - alpha)^2 z^2 / w^2 + 2 (approximation, labelled) plus
  the Feldt interval's expected width by simulation (the R08 default interval).
- Cohen's kappa (two raters, binary, prevalence pi, true kappa): expected width of the FCE (1969) Wald CI (the A01
  default) by simulation; samples with an undefined kappa counted and reported.
- Bland–Altman limits: exact CI for mu ± z_p sigma via the noncentral t (df n - 1, ncp z_p sqrt(n)); expected width
  = sigma c4(n) (t_hi - t_lo)/sqrt(n) (closed form); smallest n by scan.

### 1.7 P05 factor-analysis planning (simulation)

DGP: loadings Lambda (p x m), factor correlations Phi, uniquenesses 1 - communalities, optional categorization by
thresholds. Each replicate fits psych::fa(nfactors = m, fm, rotate) as the F02/F07 route conventions (ML default,
oblimin for m > 1). Criteria per replicate: converged, Heywood (uniqueness <= 0.005 + 1e-6 or communality >= 1),
Tucker congruence after sign/permutation alignment >= 0.95 for every factor (recovery), max |Phi error|, parallel
analysis (95th percentile, 100 sims) retention == m. P(recovery) with Wilson interval, failure and Heywood counts.
A respondents-per-item rule is refused (`p05.universal_ratio`).

P05 draw order per replicate (stream i as in 1.1): `Z <- matrix(rnorm(n * p), n, p) %*% chol(Sigma)`, Sigma = Lambda Phi
Lambda' + diag(1 - h^2); ordinal items: y = 1 + #{k: z > tau_k} per column; then (continuous designs with PA) B null
datasets `matrix(rnorm(n * p), n, p)` in order b = 1..B. Matrix: Pearson (continuous) or psych::polychoric (ordinal);
non-PD / non-finite -> `failed:non_pd`; fit psych::fa(R, nfactors = m, n.obs = n, fm, rotate); error ->
`failed:error`; Heywood -> `failed:heywood`; a convergence warning -> `failed:nonconvergence`. Alignment: the
permutation maximising the summed |Tucker congruence|, signs from the congruences. Dataset identity h1 = sum(X *
seq_along(X)) (17 digits). PA here: B = 100 default, multivariate-normal null, PCA eigenvalues (planning
simplification of F05, labelled); ordinal designs report no retention.

## 2. Implementation

- `src/statexplore/design/simulate.py` (new): DGP / Analysis / MCSettings / SimSpec, `validate` (input domain +
  roster refusals), `prepare` (template dataset of the design imported like any file; planned analysis = unchanged
  `mixed_struct.build_script` body or inherited `mixed.build` GEE body, each wrapped as `function(dat)`; data prepared
  by the unchanged `codegen.data_load_parts` prepare part), `generator_r` (pinned draw order, constants as exact hex
  doubles), `batch_script`, generic batch engine `execute(Job, ...)` (<= 2 dedicated RWorker processes, contiguous-prefix
  stopping, journal CSV + JSON header, verified resume, cancel = kill process trees), `run`, `summarize`,
  `interval` / `wilson` / `clopper_pearson`, `adaptive_stop`, `curve` / `search` / `with_units` (exact ratio rounding via
  inherited `design.power.n2_exact`), `known_cov_power` (PF054 closed form, numpy).
- `src/statexplore/design/planning.py` (new): P03 `recruitment_plan` (inherited `design.power.inflate` / `entered`), P04
  ICC / alpha / kappa / LoA functions, P05 `FactorDesign`, `factor_script`, `factor_run` (through `execute`).
- GUI: new sidebar workspace **"Simulation Power"** after "Research Design" (`gui/pages/sim_power.py`, GUI_PAGES hook)
  with tabs Refitted power / Planning / Recruitment, background runs via `AppState.run_io` with progress, Cancel,
  power curve widget with MC interval bars, typed refusal line (id + reason + alternative), "Your analysis in R" and
  "Curve plot code" (Visualization Studio renderer replay of the `power_curve` payload, `viz/power_viz.py`, VIZ_ADAPTERS).
  DEVIATION: the roster names a "Simulation power" TAB on the Research Design page; a separate registered workspace was
  used to avoid editing the inherited page (zero merge risk on research_design.py). The inherited Research Design page
  and `design/power.py` are unchanged.
- Registration: `extensions/ws_power.py` (REFUSALS, GUI_PAGES, SIM_IDS SIM17, VIZ_ADAPTERS, TEACHING_ROUTES,
  EDU_CODE_ROUTES). Additional ids beyond the roster: `p06.excess_failures` (flag), `p06.partial_result` (flag),
  `p06.resume_mismatch`, `p06.too_many_processes`, `p03.capacity_exceeded`, `p01.known_cov_family` (integrator to add to
  the roster / kit).

## 3. Evidence (tests, oracles, results)

All runs on R 4.6.2 with the app's pinned library; evidence JSON in `E:\sx_v160_work\power\evidence\`.

| Req | Tests | Oracle | Result |
|---|---|---|---|
| P01 | `tests/test_v160_power_pf119.py::test_P01_refit_power_identical_to_native[*]` (9 scenarios: RI, RI+KR, RS with MCAR attrition, irregular times + unequal arms + AR(1) + MAR dropout, tiny design with failures, crossed, 3-level), `::test_P01_failed_fits_counted_never_redrawn`, `::test_P01_control_known_cov_closed_form_vs_PF054[12]`, `::test_P01_control_known_cov_mc_replay_matches_closed_form`, refusal tests | PF119 `native_reference.R` (independent generator + direct lmerTest fits, same seeds); PF054 v0.17.0 `actual_R.csv` | full run (`SX_PF119_FULL=1`, 16 min, 2 R processes): every dataset identity EXACT, 0 decision differences in all 17 scenarios (0 optimiser ties); Type I ri_null 0.0495 (R 2000, PASS), rs_null 0.0525 (PASS); known-cov SE / power CF (|diff| ~1e-15); MC replay within 3 MCSE |
| P02 (VERIFY) | `::test_P02_glmm_gee_power_identical_to_native[*]` (binary logit, Poisson offset null/alt, NB2, ordinal clmm, GEE null/alt), `::test_P02_refuse_rare_outcome` | same native reference | identity EXACT, 0 decision differences; Type I bin_null 0.055 (PASS), pois_offset_null 0.064 (z 2.03, PASS), **gee_bin_null 0.071 (z 3.05: REVIEW_REQUIRED)**; ordinal: 23/200 failed fits (18 vcov errors "Hessian not PD", 5 non-convergence, identical to native) -> `p06.excess_failures` flag shown |
| P03 | `test_v160_power_planning.py::test_P03_*` (exact rational oracle, 21/0.7 boundary, capacity refusal), `test_v160_power_pf119.py::test_P03_*` (planned vs analysable rows, unequal allocation exact ratio), GUI recruitment test | fractions; native n_obs | pass |
| P04 (VERIFY) | `test_v160_power_planning.py::test_P04_*` (ICC Bonett + exact width scan, quadrature width, MC width check, Walter power + n, ICC type refusal, alpha Bonett + exact Feldt width + MC check, LoA exact width + n, kappa simulation vs full enumeration) | PF120 `p04_reference.R` (integrate, pf, qt(ncp), enumeration) | all SF / EXACT / MC checks pass |
| P05 (VERIFY) | `::test_P05_efa_recovery_replay_vs_native[strong2/weak2/ordinal1]`, `::test_P05_universal_ratio_refused` | PF120 `factor_reference.R` (independent replay, psych::fa) | identity EXACT, status / Heywood / recovery / retention identical (0 differences); strong2 recovery lower bound >= 0.95; weak2 shows 95/200 Heywood |
| P06 | `tests/test_v160_power_engine.py` (22): Wilson / CP vs statsmodels, CP at 0 / all, stopping rule, PF120 adaptive calibration, refusals (`p06.stop_on_power`, `p06.too_many_processes`), streams identical for batch 4 / 6 / 3 and 1 vs 2 workers, cancel -> PARTIAL + no stray Rscript (tasklist), verified resume identical to uninterrupted run, resume mismatch (seed, tampered row), adaptive labels / overrides / resource estimate, curve CRN | statsmodels; known truth; schedule identity | pass. Adaptive calibration coverage: 0.972 (p .05), 0.954 (.5), 0.940 (.8), 0.956 (.95), all >= 0.93 |
| GUI | `tests/test_v160_power_gui.py` (11) | - | pass (refusals with id/reason/alternative, background run, cancel -> PARTIAL, curve + renderer data identical to stored bounds) |

Commands: `cmd.exe /c 'E:\sx_v160_work\t_power.bat <lbl> tests\test_v160_power_engine.py'` (22 passed),
`... tests\test_v160_power_planning.py` (33 passed), `... tests\test_v160_power_pf119.py` (37 passed default; 37 passed
with SX_PF119_FULL=1 via `E:\sx_v160_work\power\full119.bat`), `... tests\test_v160_power_gui.py` (11 passed).
Inherited tests run: test_v160_infra_hooks.py, test_w1_07_design.py, test_v151_teach_design.py (89 passed).

## 4. Residual limitations / open issues

- `gee_bin_null` Type I 0.071 (R = 1000, 3.05 MCSE above 0.05) = REVIEW_REQUIRED (isolated, < 4 MCSE). Investigation:
  the app's decisions equal the native geepack refits replicate by replicate, so the engine is exact; the excess is the
  known small-sample anti-conservativeness of the robust sandwich SE with 50 clusters (Mancl & DeRouen 2001) - the
  simulation reports the planned analysis' real Type I error, which is its purpose. No rerun, no widening.
- LRT inference option for the refitted LMM (roster "KR/LRT options") is NOT implemented (Satterthwaite, KR, z are).
- P05 rotation uses psych::fa's single GPArotation start, PA with a normal null and B = 100 (labelled planning
  simplifications of F05/F07); ordinal designs report no retention accuracy.
- Visualization Studio: the curve is a registered `power_curve` payload drawn by the Studio renderer (script + data
  verified), but simulation results are not stored project results, so they are not listed in the Studio's result
  picker.
- BASELINE DEFECT (not mine): dev/v160 29ec016 registers two GUI pages titled "Scale Development" (ws_infra and
  ws_reliability) -> `ExtensionError` on `gui.main_window` import; `tests/test_v160_infra2_gui_inventory.py` and every
  test importing the main window error. Consequently the window-size test (test_a6_gui) could not be run for the new
  page.
- Kit / ATA: no inherited table changed. Proposed checks: PF119 full comparison (17 scenarios), PF120 P04/P05 and the
  adaptive calibration; kit rows for the additional ids above.

## 4b. Teaching (T01-T04)
- T01 lessons method.P01 / P03 / P04 / P05 / P06 (20 `simpower:` routes); numbers checked in native R (test_v150_teach_library r_check) and recomputed independently in tests/test_v160_power_teach.py.
- T02 SIM17 (teaching_library/sim_power.py): balanced cluster RCT with visits, cluster-mean t test; equals the lmerTest REML Satterthwaite / KR test whenever the REML cluster variance is positive (42 native datasets, log10 p within 2.5e-7, boundary flag = isSingular in all 42); boundary replicates counted and labelled; exact t power / boundary probability vs native R (PF127_power_teaching).
- T03 examples ex.SP01 / ex.SP04, datasets ds.pilot_wards / ds.pilot_scale, 16 exercises (groupSP).
- T04 export/edu_code_routes/power.py: concise simulation loop (ILLUSTRATIVE_TEMPLATE per CONTRACTS 7) verified in a fresh Rscript for 11 designs: datasets, status and decisions identical to simulate.run; planning closed-form code matches planning.py (n exact, SF). No concise code for P05.
- Tests: test_v160_power_teach.py (42), test_v160_power_educode.py (15) pass. test_v150_teach_examples: 13 failures, all in categories also produced by other workstreams (byte-pin of new datasets outside V15-PF14, shipped-expected pin, agreement keys without example) - integrator item; test_v150_teach_gui blocked by the Scale Development collision.
- glossary.json is LF in this tree (kept LF); examples_expected.json CRLF kept; manifest regenerated (re-run at merge).

## 5. Files touched outside new modules (merge risk)
- `extensions/ws_power.py` (new), teaching registration lines appended at the end of `teaching_library/examples.py`,
  `datasets.py`, `simulate.py`; append-only `glossary.json`, `examples_expected.json`; regenerated `manifest.json`.
