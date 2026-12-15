# StatExplore v1.6.0 — per-family statistical contracts (pre-implementation binding)

Status: BINDING for implementation workstreams (ws `bind`, 2026-12-14). Requirements come from handoff contracts 02–07;
this file fixes every choice they leave open. A choice marked **NEEDS-OWNER** waits for `OWNER_DECISION_REQUEST.md`;
everything else is decided here. Implementation workstreams follow this file. If you must deviate, record the reason
and an independent comparison in your WS notes **before** comparing against app outputs.

Route IDs, configurations, dispositions and refusal ids: `ROUTE_ROSTER.csv` (626 rows at binding; 703 after the appended rows of infra2 (+6) and the integration (+22, +16 in round 2, +33 in round 3), 2026-12-15). Packages: `PACKAGE_REGISTER.csv`.
Fixtures: `PF_ALLOCATION.md`.

## 0. Conventions that apply to every family

**Sample rule.** The default is listwise complete cases on every variable the route uses, computed after the analysis
view's filters. The excluded n is always reported, by reason (missing, structural, invalid). Pairwise deletion exists only
where the roster names it (F03 pairwise), and it carries a positive-definiteness check. Nothing is imputed or recoded
silently. The alternative offered is the MI route of the family, if one exists.

**Category identity.** Use typed category IDs, never display labels (lessons: `factor_label()`, numeric-looking
strings). Ordinal order comes from `VariableMeta.category_order`. Direction is never inferred from correlations.

**Randomness.** Every stochastic route records a seed and RNG kind. Bootstrap, permutation and MC routes generate and
**store** their index or draw matrices (or the seed plus `RNGkind("L'Ecuyer-CMRG")` stream ids). This lets an oracle
recompute on identical resamples. Replicate streams are independent of scheduling (`parallel::nextRNGStream` per
replicate block).

**Invalid replicate rule** (bootstrap/MC):
- A replicate that fails to converge, is Heywood/inadmissible, or is degenerate is counted, never redrawn, and excluded
  from the interval.
- If more than 5 % of replicates are invalid, the interval is withheld with the family's `*.unstable_bootstrap` refusal.
- Counts are always shown.

**Bootstrap interval.** The default is BCa (Efron 1987), with acceleration from the jackknife on the same sample.
Percentile is offered as an option. B = 2000 unless the family says otherwise.

**Optimisation.**
- Use the package-default optimiser (lessons: "Prefer the package-default optimizer").
- Deterministic multistart where the family says so. The solution is selected by **objective value only**, and every
  attempt is retained in the result.
- Convergence warnings, gradient and Hessian status, and singular/boundary flags are recorded in the typed result.
- An R warning downgrades the status to WARNING. There is no silent fallback optimiser. A fallback that is used is
  explicit and recorded.

**Inference labels.** Every p, CI and df names its method (Wald z, t with Satterthwaite or KR df, exact F, bootstrap BCa,
profile, MC). There is no blanket Wald.

**Numbers.**
- Values reach every surface only through `core/numfmt.py`. Unrounded values are stored.
- p values are shown via `fmt_p` and never as p = 0.
- New report profiles follow X01: a versioned profile, with historical bytes unchanged (INT-151-07/08 conditions).

**Typed results.**
- New kinds get typed schema `sx-typed-result/0.12`. Readers of 0.4–0.11 are unchanged, and older apps refuse 0.12.
- Project, lineage and scale definitions get a new project payload version with backups. Historical records are
  immutable.

**Refusals.** Each refusal has a stable id (roster `refusal_or_flag_id`), a visible reason and a supported alternative.
A flag id with disposition IMPLEMENT is a warning attached to a result, not a refusal.

**Educational code status** (07) per route:
- `EXACT_EQUIVALENT` only after a fresh-Rscript comparison at the tolerance tier of the route.
- Stochastic routes are `EXACT_EQUIVALENT` only with identical seeds/streams and identical draws. Otherwise they are
  `EQUIVALENT_ESTIMAND_DIFFERENT_METHOD`.
- The planned status per family is given below. Concise code may use only packages the user can install from CRAN. When
  a package is not bundled (e.g. `irr`), the code says so.

### 0.1 Predeclared tolerance tiers

Each comparison names its tier and key. These tiers are fixed now, before any app output exists. A tier is never widened
after results are seen. A failure is investigated and dispositioned, never retried until it passes.

| Tier | Use | Criterion |
|---|---|---|
| EXACT | counts, n, integer df, ids, category ids, row ids, flags, refusal ids | equality |
| CF | closed-form statistic from identical input (sums, matrix algebra, eigen) | \|a−o\| ≤ 1e-10·max(1,\|o\|); p values compared as \|log p_a − log p_o\| ≤ 1e-8 (both below 1e-300: equal floor flag) |
| SF | special functions / quantiles (noncentral t/F, qf, pmvnorm bivariate) | rel 1e-7; multivariate pmvnorm (Genz, abseps 1e-10) abs 1e-7 |
| REPLAY | same package call replayed in a fresh native Rscript (education code, reproduction) | equality of JSON at 17 significant digits (`digits = I(17)`) |
| OBJ | oracle evaluates the route's own objective (likelihood / fit function) at the app's estimates | rel 1e-9 of the reported objective; and app objective within 1e-6 (abs, log-lik units) of the oracle's independent optimum |
| PAR | parameters from independent optimisation of the same objective | fixed effects / loadings / thresholds abs ≤ 1e-4·max(1,\|o\|); variance parameters on SD scale abs ≤ 1e-3·max(1,\|o\|); SE rel 1e-3; Satterthwaite/KR df rel 1e-3; p as \|log10 p_a − log10 p_o\| ≤ 1e-3 (or both < 1e-12) |
| ROT | rotation / alignment comparisons after sign and permutation alignment | loadings and Φ abs 1e-4; criterion value rel 1e-6; congruence abs 1e-6 |
| QUAD | integrated likelihood vs independent quadrature (≥ 2× nodes, node-convergence verified) | log-lik abs 1e-5; Laplace vs independent Laplace abs 1e-6; marginal predictions abs 1e-6 |
| BOOTFIX | bootstrap/PA/MC recomputed on the identical stored index/draw matrix | CF for direct statistics, PAR for refit statistics; interval endpoints use the same quantile type (R type 7 / BCa formula) |
| MC | calibration against known truth | bias \|mean − θ\| ≤ 3·MCSE **and** ≤ δ (family δ below); coverage \|ĉ − 1+α\| ≤ 3·√(c(1−c)/R); Type I ĥ ≤ α + 3·√(α(1−α)/R); app vs native refit on identical datasets: identical decisions except optimiser ties ≤ 0.5 % of replicates, each listed |

**MC multiplicity rule (predeclared).** With 3·MCSE bounds, about 0.3 % of true-null checks fail by chance.
- An isolated MC check between 3 and 4 MCSE is recorded as REVIEW_REQUIRED with an investigation. There is no rerun with a
  new seed.
- Any check beyond 4 MCSE, or two or more failing checks in one route, is FAIL.
- Replicate counts: R = 2000 for coverage/Type I unless stated. That gives MCSE ≈ 0.0049 at α = 0.05 and ≈ 0.0049 at
  coverage 0.95.

Scale-aware rule: "abs ≤ k·max(1,|o|)" means a relative tolerance for large values and an absolute one near 0.

## 1. D — shared derived data (workstream A; PF105, PF106, PF049)

**Extension points**
- `core/derive.py`: `DERIVE_OPS` L16, `DerivedSpec` L42, `validate_derived` L93, `compute` L130.
- `rbridge/codegen.py:_derived_r` L303. The pandas and R twins must both change.
- `core/dataset.py`: `add_derived` L303, `_dependents` L329, `remove_derived` L334.
- `core/project.py` L282/L339: versioned payload. `DerivedSpec.from_dict` uses `cls(**d)`, so add a tolerant, versioned
  reader.
- `core/structure.py`: `ReshapeSpec` L83, `wide_to_long` L91 (long→wide is new).
- `analysis/longitudinal_preflight.py`: `PreflightReport` L20, `preflight` L113.
- GUI: `gui/derive_dialogs.py`, `gui/pages/dataset_explorer.py` L215, `gui/pages/mixed.py:ReshapeDialog` L38.
- New modules: `core/lineage.py`, `core/scoring.py`, `analysis/structure_checks.py`, `gui/pages/scale.py`.

**D01 lineage.**
- Each DAG node holds `{id, op, params, source_ids, source_digest (SHA-256 of the source columns over the row-id
  vector), output_digest, row_map (row-id vector digest), sample_digest, created, deps, confirmed_by_user}`.
- A source digest change marks the node STALE. It is never refreshed silently. Fits keep their bound inputs.
- Cycle check: topological sort; refuse `d01.derive.cycle`.
- The op list is closed. There is no free formula (`d01.derive.free_formula`).
- Reserved names are compared case-insensitively after NFC normalisation:
  - `.imp`, `.id`, `.sx_imp`, `.sx_id`, `row_id`;
  - existing variable names;
  - export metadata names.

**D02 scoring.**
- Reverse a numeric item as x' = min + max − x, using the declared item range (not the observed range). Ordinal items use
  an explicit mapping by category ID.
- Rules:
  - `complete`: all items answered.
  - `min_answered`: a_i ≥ a_min (a count or ⌈p·k⌉, declared).
  - Prorated sum = (k/a_i)·Σ answered.
- Out-of-range values are excluded from the respondent's score and flagged, never clipped.
- Structural items leave the denominator only by a declared rule.
- The audit row per respondent reports k, a_i, the excluded items by reason, and the score or NA plus reason.
- Weights are used only when they are declared explicitly.

**D03 reshape.**
- Long→wide requires a declared person key, time key and value set. Duplicate cells are refused unless an explicit
  aggregation policy (mean, first or last) is recorded.
- Round trip is an identity on keys, times and values. Missing visits (row present, value NA) stay distinct from
  structurally absent visits (no row).
- Time coding records type, units and origin. Datetimes are converted with the declared unit. The schedule is never
  inferred from row order.
- Inspector: classify keys as globally unique vs nested (reused local IDs). Connected components of crossed groupings
  come from union-find.

**D04 centring.**
- Group mean over explicitly recorded eligible rows (declared filter or time window).
- Grand mean is either observation-weighted or person-weighted (each person's mean weighted 1), as declared.
- within = x − x̄_i; between = x̄_i (optionally minus the declared grand mean).
- Singleton clusters are flagged (within = 0).
- The derived variables record the sample digest. A model fitted on a different sample refuses `d04.center.stale_sample`.

**Tolerances.** EXACT for keys, ids and counts; CF for derived values (numpy recomputation).
**Education code:** EXACT_EQUIVALENT for transforms, scoring and reshape (base R / `stats::reshape`, written
independently).

## 2. R — reliability and item analysis (workstream B; PF045, PF107, PF108)

**Extension points**
- New `analysis/reliability.py`, with specs merged into `builders.SPECS` the way `glm.specs` is (L1966).
- Registry: `core/registry.py` `NEW_KEYS` L818.
- Typed adapter: `core/typed_adapters.ADAPTERS` L1477.
- GUI: new `gui/pages/reliability.py`.
- The inherited spec `alpha` (`builders._alpha` L1558, psych::alpha, C52) stays **byte-unchanged** (ATA-frozen). The new
  routes are separate keys.
- Lessons: replace `unsupported.reliability_efa` coverage when routes land.

**R01 alpha.**
- Listwise sample. Raw α uses the sample covariance; the ratio does not depend on the n−1 vs n convention.
- Standardized α uses the mean off-diagonal Pearson r.
- Negative α is retained.
- A constant item makes standardized α undefined (`r01.alpha.std.constant_item`); raw α is still reported, with a
  warning.

**R02 omega total**
- Model: one-factor ML on the item correlation matrix with `stats::factanal`. Loadings are rescaled to the covariance
  metric by item SD; ML is scale-invariant.
- Multistart: 10 deterministic starts (SMC plus 9 seeded perturbations). The start is selected by objective.
- Primary estimand: ω_t = (Σλ)² / 1'S1, the observed variance of the raw unit-weighted total. This is the
  observed-denominator convention (Bentler 2009; semTools `compRelSEM(obs.var = TRUE)` default).
  - Secondary, always shown: the model-implied ω = (Σλ)²/((Σλ)²+Σψ) (McDonald 1999).
  - Why: the observed denominator stays meaningful when the one-factor model misfits, and it equals the model-implied
    value under exact fit. Showing both prevents a hidden choice.
- Weighted variant: (w'λ)²/w'Sw.
- Admissibility: all ψ > 0. Heywood cases are refused (`r02.omega.heywood`), never clipped.
- Identification needs k ≥ 3.
- The fit chi-square, RMSEA and residual correlations are shown as dimensionality diagnostics. They are not a pass/fail
  rule.
- CI: respondent bootstrap BCa, B = 2000. Kelley & Pornprasertmanit (2016) recommend bootstrap CIs for ω.

**R03 omega hierarchical** (VERIFY, IMPLEMENT_CONDITIONAL).
- Schmid–Leiman from oblique ML EFA (oblimin) with ≥ 3 group factors (`psych::omega(fm="ml")`), and exploratory bifactor
  rotation (`bifactorQ`/`bifactorT`).
- ω_h = (Σg)² / 1'S1. ω_hs and ECV are also reported.
- Two group factors are refused (SL is not identified without an equality constraint).
- A confirmatory bifactor needs lavaan and is refused (`r03.omega_h.cfa_bifactor`) — **NEEDS-OWNER D3**.
- The label always states that ω_h is conditional on the hierarchical / bifactor solution.

**R04 item–rest and if-deleted.**
- Item–rest correlation is Pearson(x_j, X − x_j) on the same listwise sample.
- If-deleted α and ω use the identical sample. A coefficient on a different sample appears only in a separately labelled
  changed-N table.

**R05 split-half.**
- Spearman–Brown 2r/(1+r) only for equal-length halves.
- Flanagan–Rulon/Guttman 2[1 − (s1²+s2²)/s_X²] for any split.
- Split composition is always listed. There is no max-split search.
- A random split uses one seeded split, with the seed recorded.

**R06 ordinal/latent** (VERIFY).
- Matrix: two-step polychoric/tetrachoric with `psych::polychoric(correct = 0)`. There is no continuity correction, and
  empty cells are refused.
- Ordinal α (Zumbo et al. 2007) and latent ω (one-factor MINRES on the polychoric matrix) are labelled *latent-response
  reliability, not observed-score reliability*.
- Observed-score reliability uses Green & Yang (2009) categorical ω from the loadings and thresholds via bivariate-normal
  probabilities (`mvtnorm`). Estimator: MINRES/ULS on the polychoric matrix, which is not the WLSMV of lavaan. The label
  says so.
- CI: BCa bootstrap that re-estimates the polychoric matrix per replicate. A replicate with an empty cell is invalid.

**R07 KR.**
- KR-20 uses sample variances (n−1) for both items and total, which makes it identical to raw α on 0/1 items. This is the
  "consistent convention" required by 03.
- KR-21 uses population moments as originally defined, k/(k−1)[1 − M(k−M)/(kσ²_X)]. It is labelled restrictive (equal
  difficulty) and warned when item p-values differ by more than 0.05, a descriptive threshold that is configurable.

**R08 intervals.**
- Default for α: BCa bootstrap B = 2000. Feldt (1965) exact F interval is offered as an option with its assumptions
  (essential tau-equivalence, normal errors).
- ω and split-half use BCa bootstrap.
- With a declared cluster variable, the cluster bootstrap resamples clusters (IMPLEMENT_CONDITIONAL, MC-calibrated).
- Scale comparisons are paired bootstrap differences on identical respondents. Different samples are descriptive only.

**R09 / R10.** Item screening reports denominators everywhere. Thresholds are descriptive and configurable, with no
universal cutoffs. The assistant never removes an item. Each retention change creates a new scale version after explicit
confirmation.

**Tolerances.**
- R01, R04, R05, R07: CF against numpy.
- R02/R03: OBJ for the factanal objective, PAR for loadings and ω (abs 1e-4).
- R06: thresholds CF (qnorm of cumulative proportions). Polychoric r uses PAR against an independent pairwise
  bivariate-normal ML and against polycor.
- Bootstrap: BOOTFIX.
- MC coverage of BCa CIs for α and ω on known-covariance DGPs (n = 100 and 300, k = 6, R = 2000): MC tier, δ = 0.01 for
  the point bias of α.

**Education code.**
- R01/R07: EXACT_EQUIVALENT (`psych::alpha` and base R, independently).
- R02: EXACT_EQUIVALENT (`factanal`).
- R03: EXACT_EQUIVALENT for `psych::omega` with identical options.
- R06: EQUIVALENT_ESTIMAND_DIFFERENT_METHOD when the user's code uses lavaan.
- Bootstrap CIs: EXACT only with stored indices; otherwise ILLUSTRATIVE_TEMPLATE.

## 3. A — agreement (workstream C; PF046, PF109, PF110)

**Extension points**
- New `analysis/agreement.py` and the Agreement tab of `gui/pages/reliability.py`.
- Bland–Altman plot payload: new kind in `viz/payload.py` `_ADAPT` L739.
- Agreement matrix: heat map payload.

**A01 kappa.**
- Category set: the union of declared category IDs in the declared order.
- Weights are agreement weights: linear w = 1 − |i−j|/(K−1), quadratic w = 1 − (i−j)²/(K−1)².
- Variance: Fleiss, Cohen & Everitt (1969) large-sample non-null variance for the Wald CI, and the null variance for the
  z test. A subject bootstrap is an option.
- p_e = 1 is refused.
- Incomplete pairs are excluded and counted.

**A02 Fleiss / Light.**
- Fleiss requires the same number m ≥ 2 of ratings per subject.
- The SE for the z test is Fleiss, Nee & Landis (1979). The CI is a subject bootstrap: there is no established
  closed-form non-null variance for Fleiss's κ, and the bootstrap avoids inventing one.
- Light κ is the mean of the pairwise Cohen κ over fully crossed raters. Per-pair n are shown. The CI is a subject
  bootstrap.

**A03 Krippendorff / Gwet** (VERIFY).
- Krippendorff α uses the coincidence matrix over pairable values; units with fewer than 2 values drop out.
- Distances: nominal, ordinal (rank-based, Krippendorff 2011), interval and ratio.
- CI: unit (subject) bootstrap, percentile, B = 2000. Hayes & Krippendorff's (2007) bespoke algorithm is not used; the
  subject bootstrap is the standard resampling of independent units (Zapf et al. 2016).
- Gwet AC1/AC2 use Gwet (2014) multi-rater formulas with missing ratings. The variance is Gwet's (2008) analytic variance
  conditional on raters, with a t(n−1) CI, as in irrCAC.

**A04 Kendall W.** W = 12S/(m²(n³−n) − mΣT), where T = Σ(t³−t) is the tie correction. Test: χ² = m(n−1)W with df n−1.
Incomplete rankings are refused.

**A05 ICC** (balanced, complete).
- One-way and two-way ANOVA mean squares, using the McGraw & Wong (1996) definitions as printed in the roster.
- Two-way random and two-way mixed share the point formulas. Labels state the rater universe (random: generalise to
  raters; fixed: these raters only).
- One-way consistency does not exist and is refused.
- CIs:
  - One-way and consistency: exact F-based (McGraw & Wong 1996, Tables 7–8).
  - Absolute agreement: their approximate (Satterthwaite-type) interval, labelled approximate.
  - Tests: F against ICC₀ = 0.
- Negative estimates are retained.
- The rater universe must be declared (`a05.icc.ambiguous_universe`).

**A06 ICC from variance components** (VERIFY).
- REML `lme4::lmer` with (1|subject) and, when crossed, (1|rater). The estimands are named separately (ICC_vc(A,1) and so
  on), and the label states "REML variance components, unbalanced design".
- CI: parametric bootstrap, `bootMer` B = 1000, percentile, seeded.
- A singular fit reports a boundary estimate of 0, flagged.
- Average-measure ICC with varying k is refused.

**A07 Bland–Altman.**
- d = B − A (declared). LoA = d̄ ± z·s_d, with z from the declared level.
- CI for the bias: t.
- CI for the limits: **exact** (Carkeet 2015; noncentral t, two-sided) is the default. Bland & Altman (1999)
  approximate is an option. Why: the exact interval has correct coverage at small n, and it is closed form.
- Proportional bias and heteroscedasticity are regression diagnostics only. Regression-based LoA require an explicit
  user choice (IMPLEMENT_CONDITIONAL).
- Log-ratio limits require all values > 0. They are back-transformed to ratio limits.

**A08 repeated BA** (VERIFY). Bland & Altman (2007) methods for a constant or varying true value, and an LMM on the
differences (Parker et al. 2016). The CI is a cluster (subject) bootstrap. The future comparison (a single measurement)
must be declared.

**A09.**
- Lin CCC with n denominators. The CI uses the Fisher-z transform with Lin's (1989) asymptotic variance. Pearson r is
  shown separately as association.
- SEM = SD·√(1−rel) from a declared reliability, or √MSE from the test–retest model.
- MDC = z·√2·SEM at the declared level. It is never labelled MCID.

**Tolerances.**
- Counts EXACT; κ, AC, α, W, ICC, BA and CCC: CF against numpy and against irr/irrCAC native (oracle library).
- ICC CIs and BA exact limits: SF.
- A06: PAR against an independent numpy REML (variance components on SD scale abs 1e-3).
- MC coverage for BA exact limits CIs (n = 20 and 50), the ICC(A,1) approximate CI, the A06 bootstrap and the A08
  routes: MC tier, δ = 0.01.

**Education code.**
- A01–A05 and A07: EXACT_EQUIVALENT (irr / psych / base R). The code notes that `irr` is installed from CRAN.
- A03 Gwet: EXACT with irrCAC.
- A06/A08 lme4: EXACT for point estimates; bootstrap CIs EXACT only with seeds.

## 4. F — PCA and EFA (workstream D; PF047, PF048, PF111, PF112)

**Extension points**
- New `analysis/factor.py` and `gui/pages/factor.py`.
- Plots (`viz/payload.py`): loading heat map with pattern/structure toggle, scree/PA, and biplot with explicit α.
- Factor scores become derived variables through D01 lineage, which records the training sample, centring and weights.

**F01 PCA.**
- `eigen()` of R or S. Loadings are shown both as eigenvectors and as variable–component correlations, each labelled.
- Scores: Z·V, standardised option.
- Biplot: α ∈ {0, 1} (Gabriel 1971), stated.
- Sign convention: the largest-|loading| element of each component is positive. Report and comparison are
  sign-aligned.

**F02 EFA.**
- ML: `psych::fa(fm="ml")`, whose objective equals `factanal`.
- PAF: SMC start, tolerance 1e-6, 1000 iterations.
- MINRES: psych default.
- Iteration limits and convergence are recorded.
- ML fit statistics (Bartlett-corrected χ², RMSEA with CI, TLI, BIC) are shown only for ML on Pearson matrices from raw
  continuous data.
- Heywood cases are reported as improper and refused for downstream ω/scores. There is no hidden fix.
- Matrix-only input requires n.

**F03 matrices.**
- Pearson, listwise or pairwise; pairwise shows per-pair n and a PD check.
- Polychoric/tetrachoric: two-step, `correct = 0`. Polyserial (mixed) is IMPLEMENT_CONDITIONAL.
- Smoothing only with explicit consent. The original matrix is retained, and a sensitivity analysis compares the two
  matrices.

**F04.**
- KMO from the anti-image (partial correlations from R⁻¹).
- Bartlett χ² = −(n−1−(2p+5)/6) ln|R|, only for Pearson complete-data matrices with known n.

**F05 parallel analysis.**
- PCA criterion: eigenvalues of R.
- FA criterion: eigenvalues of the SMC-reduced R (Humphreys & Ilgen 1969). This is chosen over psych's fa-based
  eigenvalues because it is closed form and reproducible from the matrix alone.
- Null: column permutation by default. It preserves the marginal distributions (Buja & Eyuboglu 1992) and is valid for
  skewed/ordinal Pearson data. The multivariate normal (Horn 1965) null is an option.
- B = 1000, 95th percentile, rank-specific comparison (Glorfeld 1995). The mean is an option.
- The draw matrices are seeded and stored.
- Polychoric PA: permutation null with polychoric recomputation, capped at B = 500 for runtime and flagged. A normal null
  for polychoric matrices is refused.
- The suggested count is descriptive. It is never auto-selected.

**F06 MAP.**
- Velicer (1976): average squared partial correlation for m = 0..p−1, including m = 0.
- O'Connor's (2000) fourth-power variant, labelled.

**F07 rotations.**
- GPArotation with Kaiser normalisation on (recorded), 50 random starts plus the identity start. The minimum criterion
  is selected and all attempts are retained.
- Settings:
  - varimax, quartimax;
  - equamax = Crawford–Ferguson κ = m/(2p);
  - oblimin γ = 0;
  - promax: `stats::promax` m = 4.
- Outputs: pattern, structure = ΛΦ, Φ, reproduced R and residuals.

**F08** (VERIFY).
- geomin δ = 0.01, 100 starts.
- Scores:
  - regression (Thurstone): W = R⁻¹ΛΦ;
  - Bartlett: (Λ'Ψ⁻¹Λ)⁻¹Λ'Ψ⁻¹;
  - ten Berge.
- Scores use the training centring and scaling frozen in lineage. A row with missing items gets no score.
- Bootstrap stability: B = 500 row (or cluster) bootstrap → extract → rotate → orthogonal Procrustes to the full-sample
  solution after sign/permutation matching (Hungarian on |congruence|).
  - Reported: Tucker congruence distribution, aligned loading percentile intervals, and failed/unmatched counts (a match
    needs congruence < 0.85 to be called unmatched).
  - Unaligned averages are refused.

**F09.** Same-sample comparison table. Differences in N are flagged. Selection is explicit, and nothing is deleted
automatically.

**Tolerances.**
- Eigen, KMO, Bartlett and MAP: CF.
- Extraction: OBJ (independent scipy minimisation of the ML / ULS / PAF fixed-point objective) and PAR.
- Rotation: ROT against an independent numpy criterion evaluation and against native GPArotation in a separate script.
- PA: BOOTFIX on the identical null draws.
- Polychoric: thresholds CF, r PAR.
- Bootstrap stability: BOOTFIX on the indices.
- MC recovery check (PF112): congruence ≥ 0.95 in ≥ 95 % of replicates on a strong-loading DGP. δ is predeclared in the
  PF112 contract.

**Education code.** `psych::fa`/`principal`, `GPArotation`, `psych::fa.parallel`: EXACT_EQUIVALENT only for identical
options. PA with the app's permutation null: EQUIVALENT_ESTIMAND_DIFFERENT_METHOD versus `fa.parallel` (normal null).

## 5. L — advanced mixed models (workstreams E and F; PF050–PF053, PF113–PF118)

**Extension points**
- `analysis/mixed.py`:
  - `MixedSpec` L151: add a structured `random_blocks` list, `offset`, `family`/`link` extension, `approximation`. Update
    `FIT_FIELDS` L461 and `FIELD_TEXT` L464.
  - `_validate_family` L221, `validate` L287.
  - `_build_gaussian` L748, `_build_generalized` L988 (the random string at L999).
  - `_lme4_inference` L1242.
- `analysis/covstruct.py` `GAUSSIAN_STRUCTURES` L28 / `MIXED_R_HELPERS` L156.
- `viz/predict.py` `TARGETS` L56 / `REFUSED_KINDS` L64; `viz/predict_basis.py`.
- GUI: `gui/pages/mixed.py` `MixedPage` L117, `_spec` L570.
- New `analysis/model_builder.py` (structured editor) and `analysis/structure_checks.py`.

**Today (verified).**
- Gaussian lme4/nlme/mmrm(us). Binomial-logit glmer, CLMM logit, mblogit, GEE.
- Random slopes on time only, one optional nested cluster.
- No crossed RE, no Poisson/NB/Gamma GLMM, no mixed offsets, no VPC.
- These are preserved byte-for-byte for inherited keys, and new capabilities are additive.

**L01.**
- Formula tokens come only from registered variables and an operator whitelist.
- Nesting is explicit: `(1|site) + (1|site:person)` is generated from a declared nesting, never `(1|site/person)` on
  reused IDs without a declaration.
- The rank check uses the design matrix (QR, tol 1e-7). Nonestimable terms are retained with stable term IDs.
- ML/REML and the inference method must be chosen explicitly. The defaults pre-filled are REML + Satterthwaite, and the
  user sees them.
- The equation is rendered from the fitted structured spec.

**L02/L03 Gaussian.**
- `lme4::lmer` with the default optimiser and convergence checks. A singular fit is reported and never simplified.
- df: Satterthwaite (lmerTest) by default, KR (pbkrtest, REML only), or asymptotic z, as declared.
- `||` is allowed only with numeric slopes.

**L04 count GLMM.**
- Two approximation-specific estimators, each its own route and label:
  - **Laplace**: `lme4::glmer` (Poisson) / `lme4::glmer.nb` (NB2, alternating θ profile).
  - **AGHQ**: integrated ML.
    - Poisson with a scalar RI: `glmer(nAGQ = 15)`.
    - Poisson with a vector RE, and NB2: `GLMMadaptive::mixed_model(nAGQ = 15)` (requires D1).
- The two are never compared as one estimator (`l04.compare.unlike_approximation`).
- Offset: `offset(log(exposure))`, exposure > 0 and finite, applied once. It is recorded in the spec and replayed in
  predict/validate/export.
- NB2 θ → ∞ is a boundary. It is reported and inference is withheld. Never switch to Poisson automatically.

**L05.**
- Gamma log: Laplace glmer (IMPLEMENT_CONDITIONAL; lme4's Gamma dispersion handling must match the oracle) and AGHQ via
  GLMMadaptive `Gamma.fam()`.
- Binary probit, cloglog and random slopes; events/trials; CLMM probit and random slopes.
- Separation is checked on the fixed part (detectseparation) and refused.

**L06–L09** (workstream F).
- Within/between and contextual effects use D04 variables. Contextual = β_b − β_w with SE √(c'Vc) from the full vcov, and
  df from the model's df method (Satterthwaite for the contrast).
- A level-2 predictor must be constant within cluster (tol 0, exact).
- Growth:
  - linear;
  - centred quadratic (AUD19-04 default);
  - continuous piecewise basis (t, (t−κ)₊), with the slope after the knot = b₁ + b₂;
  - derivative d/dt with a delta-method SE.
- Splines: `splines::ns/bs`, with knots and boundary knots stored in the spec. Never recomputed at prediction.
- Residual covariance (L08): nlme `corCompSymm`, `corAR1` (integer occasions only), `corCAR1` (irregular continuous
  time), `varIdent`; mmrm `cs/ar1/ar1h/csh/toep/us`.
  - Discrete AR(1) on irregular times is refused.
  - Identifiability rule: refuse RE + residual combinations that are not identified, i.e. RI + CS, and US with
    random effects.
- Nonlinear (IMPLEMENT_CONDITIONAL): nlme `SSasymp`/`SSlogis` with a RE on the asymptote only. Other nonlinear forms are
  refused.
- Cross-level simple slopes: L b at declared moderator values, SE from L V L', same df method.
- Johnson–Neyman (Gaussian only): CONDITIONAL.

**L10 predictions/VPC.**
- conditional = x'b + z'û; fixed-only = g⁻¹(x'b).
- Marginalised (GLMM) = ∫ g⁻¹(x'b + z'u) φ(u; 0, G) du by Gauss–Hermite with Q = 30 nodes per dimension (dim ≤ 2), with
  node convergence checked at Q = 60.
- Plug-in intervals are labelled "fixed-effect uncertainty only". A full predictive interval requires the parametric
  bootstrap route.
- VPC:
  - Gaussian: z'Gz/(z'Gz + σ²) at the declared x.
  - Latent logit: σ²_u/(σ²_u + π²/3); probit uses 1.
  - Poisson observation scale: lognormal approximation (Nakagawa, Johnson & Schielzeth 2017), CONDITIONAL.
  - NB2/Gamma observation scale: refused.

**L11.**
- LRT for fixed effects on ML refits with the same sample, offsets and engine.
- Boundary (one variance component): 50:50 χ²₀:χ²₁ mixture (Self & Liang 1987). More components: parametric bootstrap,
  `pbkrtest::PBmodcomp` B = 1000.
- An ordinary χ² at the boundary is refused.
- AIC/BIC are taken from the fitted object, with n convention named (lessons: REML log(n−p)).
- **Satterthwaite vs KR (decided):** Satterthwaite is the default because it is available for both REML and ML and is
  fast. KR is offered for REML when n_clusters is small (< 30), as recommended by Luke (2017).

**L12.**
- Simulated residuals: own implementation, `simulate()` with nsim = 250, randomised-quantile scaled residuals, seeded.
  DHARMa is not added.
- Cluster-deletion influence: refits per cluster, with failures counted and shown.
- Recommendations are suggestions only.

**Tolerances.**
- Gaussian: OBJ (numpy (RE)ML profiled likelihood evaluated at the app's θ: rel 1e-9) and PAR.
- GLMM: QUAD against an independent numpy adaptive GH at the app's estimates (1-D, 2-D RE) and independent optimisation
  (PAR). Laplace is compared with an independent Laplace only.
- df and p: PAR.
- Predictions: CF for the Gaussian algebra; QUAD for marginalised predictions.
- Boundary tests: MC Type I calibration (R = 2000, α = 0.05).
- Crossed GLMM (no low-dimensional quadrature): MC recovery, δ = 0.05 on the link scale for fixed effects at n_groups ≥
  50.

**Education code.**
- lme4/nlme/mmrm/ordinal fits: EXACT_EQUIVALENT (REPLAY tier).
- GLMMadaptive fits: EXACT.
- Marginalised quadrature predictions: EXACT when the template includes the quadrature helper; otherwise
  EQUIVALENT_ESTIMAND_DIFFERENT_METHOD (e.g. `emmeans` regrid).

## 6. M — multilevel mediation and moderation (workstream G; PF117)

**Extension points.** New `analysis/mlmed.py` and `gui/pages/mlmed.py`. Reuse D04 centring, the L01 builder and the
`mixed.py` fits. The inherited `builders._mediation` (C47) is unchanged.

**Contract.**
- Level-specific indirect effects only.
- 1-1-1: a_w·b_w and a_b·b_b, with X and M decomposed in both equations. A product of conflated coefficients is refused.
- Random a and b slopes need the joint stacked model (Bauer, Preacher & Gil 2006; `nlme::lme` with `varIdent(~1|dv)`):
  E[a_j b_j] = ab + σ_ab. Separate models with random paths are refused.
- 2-1-1: X at level 2, M decomposed, effect via b_between.
- 2-2-1: a from a cluster-level regression (one row per cluster, explicit weighting), b from the LMM.
- CI:
  - **Default:** cluster bootstrap, B = 2000, percentile, with clusters relabelled. The cluster bootstrap preserves
    every dependence without distributional assumptions on a·b.
  - Joint MC from the stacked-model covariance, R = 20 000 (Preacher & Selig 2012).
  - Independent path draws only for fixed-slope separate equations, labelled with the asymptotic-independence
    justification.
- Fewer than 10 clusters is refused (`m03.too_few_clusters`). Fewer than 30 is warned.
- Every report states the causal assumptions (03/04 list) and "indirect association".

**Tolerances.**
- Point estimates: PAR against independent numpy GLS on the stacked model.
- Bootstrap: BOOTFIX.
- MC calibration on the hierarchical DGP (null, nonzero, opposite-sign within/between, correlated random slopes;
  n_clusters ∈ {30, 100}): bias δ = 0.02 on standardised paths, coverage MC tier.

**Education code.** EXACT for point estimates. Bootstrap: EXACT with stored cluster indices, otherwise ILLUSTRATIVE.

## 7. P — simulation power (workstream H; PF054, PF119, PF120)

**Extension points.**
- New `design/simulate.py`. It generates one R script per design and runs it through a dedicated worker with
  cancellation (the MI engine's job pattern).
- `design/power.py` stays analytic. PF054 stays a separate route (`P01.control.known_cov`).
- GUI: Research Design page, new "Simulation power" tab.

**Contract.**
- DGP fully declared, including attrition.
- Each replicate fits the exact planned analysis with its variance estimation.
- Results report:
  - attempts, successful fits, rejections and failures by reason;
  - unconditional power = rejections/attempts;
  - conditional power = rejections/valid fits (both labelled).
- Failures are never redrawn.
- Decision rule (predeclared): if more than 10 % of attempts fail, the result is "no validated recommendation"
  (`p02.rare_outcome` family).

**Adaptive stopping (D17).**
- Batches of 200, minimum 400, maximum 5000.
- Stop when the 95 % Wilson half-width ≤ 0.02 (user override allowed, recorded).
- The rule depends only on the precision, not on the power value, so it never stops on a favourable result.
- Intervals are fixed-n Wilson intervals labelled "descriptive under adaptive stopping". Their empirical coverage is
  calibrated in PF120: true power ∈ {0.05, 0.5, 0.8, 0.95}, R = 1000 adaptive runs each, coverage ≥ 0.93 required.
- Clopper–Pearson is used when there are 0 or all rejections.

**Sample-size search.** On a user grid, the smallest n whose lower 95 % bound ≥ the target is reported. Monotonicity is
not assumed.

**RNG.** L'Ecuyer-CMRG with one stream per replicate block. Cancellation yields a PARTIAL result labelled not final.
Resume happens only if the stream state is verified.

**Tolerances.**
- App vs native reference on identical replicate datasets: MC tier (identical decisions except optimiser ties).
- Type I under the null: MC tier.
- Known-covariance control: CF against the closed form.
- Recruitment rounding: EXACT (decimal).
- P04 closed forms: SF.

**Education code.** ILLUSTRATIVE_TEMPLATE for the simulation loop (stochastic). EXACT only for the single-dataset
analysis.

## 8. I — multiple imputation (workstream I; PF086–PF104, PF121–PF124)

**Extension points.**
- `mi/plan.py` `METHODS` L39 (add 2l.norm, 2l.lmer, 2l.bin, 2lonly.norm, 2lonly.pmm; mice built-ins, no new package).
- `recommend` around L817 (PMM tail/interaction guidance).
- `mi/routes.py` `ROUTES` L78 / `_ENABLED` L248 (new route keys).
- `mi/pooling.py` `pool_vector` L621 / `contrast` L683 / `d1` L731 / `d2` L856.
- `gui/pages/missing_data.py` `_build_pooled` L588 / `run_pooled` L1981: the contrast and joint-test editor (the
  `MIAnalysisSpec(contrasts, joint_tests)` API already exists, L371).

**Contract.**
- v1.5.1 behaviour is preserved, and replay of v1.5.1 sets is byte-identical.
- 2l methods:
  - Level-2 variables are imputed once per cluster and broadcast. A consistency check refuses inconsistent duplicates.
  - Cluster IDs are observed. Time-varying and time-invariant variables are distinguished.
- Pooling of LMM/GLMM fixed effects: Rubin vector pooling with ν_com = ∞ (Rubin 1987 df). The label says
  "large-sample". Barnard–Rubin is used only where a complete-data df is defensible: OLS, as inherited. This choice is
  decided: there is no defensible single complete-data df for mixed-model fixed effects.
- D1 keeps the inherited Reiter-domain refusal.
- Any per-imputation failure means no pooled result.
- Bounded statistics:
  - α: Rubin on ln(1−α).
  - ICC: Fisher-type z.
  - Variance components: Rubin on log σ².
  - All are IMPLEMENT_CONDITIONAL on PF123 calibration (bias δ = 0.02, coverage MC tier, m = 20, R = 1000).
- Factor analysis after MI:
  - The aligned descriptive summary is always available.
  - Pooled inference is released only if its PF123 calibration passes; otherwise it is refused with
    `i06.efa.pooled_inference` — see **NEEDS-OWNER D5**.
- Survey feasibility: **NEEDS-OWNER D4**.

**Tolerances.**
- Rubin and D1/D2 pooling: CF against independent numpy on the same per-imputation estimates.
- mice replay: REPLAY (identical draws, same streams).
- Calibration: MC tier.

**Education code.**
- Pooled fixed effects with `mice::pool`: EQUIVALENT_ESTIMAND_DIFFERENT_METHOD where its df differs (mice uses
  Barnard–Rubin with the residual df for merMod). Exact draws are not claimed.

## 9. V — AMD (workstream J; PF125, PF126)

**Extension points.**
- `discovery/space.py` `STRUCTURES` L128, `LONG_FAMILIES` L164.
- `discovery/validate.py` `TARGETS` L40 / `MODES` L61.
- `discovery/partition.py` `CHECKS` L30.
- `core/registry.py` `AMD_VALIDATION_DEFERRED` L49: replace entries only for V02 routes that pass. Survey stays deferred.
- `mi/amd_mi.py` `REFUSALS` L32.

**Contract.**
- Candidates are ranked only within one likelihood, sample and engine. ML is used for fixed-effect selection.
- Candidate order is deterministic.
- New-cluster validation holds out every row of a cluster. Forecast validation uses training history only.
- Crossed new-level scenarios are explicit.
- Training-only preprocessing is verified by perturbation controls: changing held-out outcomes or covariates leaves every
  training artefact identical (EXACT).

## 10. T, X, G (workstreams J, A, K)

**T.**
- Every IMPLEMENT / IMPLEMENT_CONDITIONAL route that ships gets a lesson mapping (T01) and a code route (T04) with its
  status as set above.
- Six simulations SIM12–SIM17 (`teaching_library/simulate.py` `CATALOG` L99; schema `SIM_IDS` L33 must be extended).
- T05: 7 previously unavailable code routes are attempted. 4 are proposed to stay NOT_AVAILABLE (**NEEDS-OWNER D6**).

**X01.**
- New versioned report profile: `numfmt.export_profile` / `reporting._fmt_p_text_v14` are untouched for historical
  bytes. The new profile follows the `fmt_p` user-alpha rule.
- Read-time notices for v1.5.0 one-sided and collapsed-level records and for `p = x.xxx` stored texts.

**X03.** INT-151-11 privacy needs a new sanitized derivative or withheld members with an exclusion ledger. It is not
ratified as-is.

**G.** Gates per protocol 11. Performance and offline: `PERF_OFFLINE_PROTOCOL.md`.

## 11. References for decided conventions

- Bentler (2009) Psychometrika 74:137.
- Bland & Altman (1999) SMMR 8:135; (2007) J Biopharm Stat 17:571.
- Bauer, Preacher & Gil (2006) Psych Methods 11:142.
- Buja & Eyuboglu (1992) MBR 27:509.
- Carkeet (2015) Optom Vis Sci 92:e71.
- Fleiss, Cohen & Everitt (1969) Psych Bull 72:323.
- Fleiss, Nee & Landis (1979) Psych Bull 86:974.
- Glorfeld (1995) EPM 55:377.
- Green & Yang (2009) Psychometrika 74:155.
- Gwet (2008) BJMSP 61:29; Gwet (2014) Handbook of IRR, 4th ed.
- Horn (1965) Psychometrika 30:179.
- Humphreys & Ilgen (1969) EPM 29:571.
- Kelley & Pornprasertmanit (2016) Psych Methods 21:69.
- Krippendorff (2011) Computing Krippendorff's alpha.
- Lin (1989) Biometrics 45:255.
- Luke (2017) Behav Res 49:1494.
- McDonald (1999) Test Theory.
- McGraw & Wong (1996) Psych Methods 1:30.
- Nakagawa, Johnson & Schielzeth (2017) J R Soc Interface 14:20170213.
- O'Connor (2000) BRMIC 32:396.
- Parker et al. (2016) PLoS ONE 11:e0168321.
- Preacher & Selig (2012) CMM 6:77.
- Rubin (1987) MI for Nonresponse.
- Self & Liang (1987) JASA 82:605.
- Shrout & Fleiss (1979) Psych Bull 86:420.
- van Ginkel & Kroonenberg (2014) MBR 49:31.
- Velicer (1976) Psychometrika 41:321.
- Zapf et al. (2016) BMC Med Res Methodol 16:93.
- Zumbo, Gadermann & Zeisser (2007) JMASM 6:21.
