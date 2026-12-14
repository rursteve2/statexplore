# PF v0.18.0 campaign allocation (binding, not executed)

## 1. PF105–PF130 are free

I checked on 2026-12-14 that no PF105–PF130 id is in use.

**Where I searched:**
- Worktree `v16/bind` (= dev/v160): `grep -rnoE 'PF1(0[5-9]|[12][0-9]|30)'` over the whole tree, excluding `.git` and
  `r/library`.
- Names and text members of `StatExplore_Permanent_Fixtures_v0.17.0.public-1.zip` (994 members, 86 distinct PF ids).
- `StatExplore-1.5.1-Acceptance-Kit.zip`.
- `StatExplore-1.5.1-ATA-Pilot-Kit.zip`.

**What I found:**
- The only hits in the tree are planning text in `tasks/todo.md` L1293 and L1310. Nothing uses an id from the range.
- The highest id used is **PF104**. It comes from:
  - the folder family `PF086_104`;
  - `tools/pf017/cases.json`, schema `sx-pf017-cases/1`, library 0.17.0, where `A07` maps to PF104;
  - `tests/fixtures/v150`.
- PF900/PF901 are dummy ids inside `tools/pf017/runner/test_runner_v0170.py`. `PF468G` is a base64 false positive.
- The public-1 ZIP contains no PF105–PF130 string.

**Integrator precondition:** check the **private** v0.17.0 original (pinned `6ab3de15…`, V150-PF-03) the same way
before freezing v0.18.0. Only the public derivative was available to this workstream.

## 2. Campaign rules for every new campaign

These apply to every PF105–PF130 campaign; they come from handoff 10.

**Layout.** Each campaign is appended under `PF105_130/PF1xx/` with:
- README
- `contract.json`: route ids, tiers and tolerances from CONTRACTS §0.1, native package versions, warning policy
- a generator `.py` or `.R` with its seed
- CSV data plus data dictionary
- `expected.csv` produced by the oracle **before** any app run
- reference scripts
- a verifier
- native raw results and warnings
- an acceptance addendum
- a manifest

**Rules:**
- Accepted ids are never renumbered. Variants get suffixes (`PF113B`).
- Application comparison evidence stays outside the immutable library.
- Every campaign includes positive, boundary, refusal (expected refusal id), row-identity, numerical and replay checks.
- MC campaigns store every replicate, attempt and failure.
- Oracle and reference scripts are written independently of the production R generators. They must not import
  `statexplore` code.

**Oracle environments:**
- `python -I` with numpy, scipy and mpmath (the venv's numpy/scipy, versions recorded).
- A separate pinned **oracle R library**, `E:\sx_v160_work\rlib_oracle`. It holds irr, irrCAC, polycor, lavaan, statmod,
  glmmTMB plus TMB 1.9.27, and their dependencies; versions and SHA-256 are in PACKAGE_REGISTER. It is placed first in
  `.libPaths()`, ahead of the baseline library. It is never bundled.

## 3. Campaign map

| PF | Campaign | Routes (roster prefixes) | Datasets / generators (seeded, synthetic) | Independent oracles |
|---|---|---|---|---|
| PF105 | Scale scoring and lineage | D01.*, D02.*, R09.*, R10.* | Questionnaire generator: 12 Likert items with 2 subscales; declared reverse items; structural items; out-of-range, zero-answered and duplicate-item adversarials; numeric-looking and Unicode category labels; reserved-name collisions | Hand scoring in numpy (independent code); SHA-256 lineage digests; cycle/stale adversarials |
| PF106 | Longitudinal reshape and inspector | D03.*, D04.* | Long panel of 300 persons with irregular schedules; missing visits vs structurally absent visits; duplicate (person,time) cells; reused local IDs nested in sites; disconnected crossed design | pandas melt/pivot written independently; union-find components; groupby means for centring |
| PF107 | Alpha, KR, split-half, item analysis, intervals | R01, R04, R05, R07, R08 | Multivariate normal with known Σ (tau-equivalent and congeneric), n ∈ {50, 300}; 0/1 items (Rasch-like); negative-covariance adversarial; constant item; unequal-difficulty items | numpy/mpmath formulas; psych::alpha native script; fixed bootstrap index matrices; MC coverage of BCa/Feldt (R = 2000) |
| PF108 | Omega and ordinal reliability | R02, R03, R06, R08.ci.omega | Known one-factor and bifactor Σ (3–4 group factors); Heywood DGP; ordinal thresholds DGP (4 and 5 categories) incl. sparse-cell adversarial | scipy ML/ULS one-factor fit; independent Schmid–Leiman in numpy; bivariate-normal Green–Yang computation; large-n observed-score simulation; polycor; lavaan (oracle only) |
| PF109 | Rater agreement | A01–A04 | 2-rater and m-rater nominal/ordinal tables incl. degenerate marginals, prevalence skew, missing raters, ties, all-tied rankings; Krippendorff (2011) worked example | numpy contingency/coincidence formulas; irr, irrCAC (oracle library) |
| PF110 | ICC, Bland–Altman, CCC, SEM/MDC | A05–A09 | Balanced subjects × raters with known variance components (incl. rater offset and scale effect to separate agreement from consistency); unbalanced/crossed incomplete; paired methods with known bias/limits, proportional bias, positive-only data; replicate designs | numpy ANOVA mean squares; McGraw–Wong CI closed forms (mpmath); numpy REML; Carkeet exact limits (mpmath noncentral t); MC coverage |
| PF111 | Matrices, PCA, extraction, KMO/Bartlett | F01–F04 | Known Λ/Φ/Ψ structures (p = 12, 24); rank-deficient and constant-column adversarials; ordinal discretisation; non-PD pairwise example | numpy eigh; scipy objective minimisation for ML/ULS/PAF; independent polychoric ML; polycor |
| PF112 | Rotation, retention, scores, stability, comparison | F05–F09 | Same Λ structures; stored null draws for PA; bootstrap indices; matrix-only input; missing-item rows | numpy rotation criteria and GPA; Hungarian alignment; Tucker congruence; MC retention/recovery |
| PF113 | Structured builder, crossed and multi-slope LMM, comparisons | L01–L03, L11, A06 (VC) | Nested (reused local IDs) and crossed DGPs with known G and σ²; multiple slopes; singular-boundary DGP; rank-deficient design | numpy profiled (RE)ML likelihood (objective at app θ plus independent optimisation); native lme4 in a separate script; model.matrix token round-trip |
| PF114 | GLMM expansion and diagnostics | L04, L05, L12 | Poisson/NB2/Gamma/binary/ordinal DGPs with RI and RS, exposure offsets; separation; θ → ∞ boundary; noninteger/negative/nonpositive adversarials | numpy adaptive GH integration (1-D/2-D) at app estimates; independent Laplace; glmmTMB (oracle library); GLMMadaptive vs lme4 kept approximation-specific; simulated-residual recomputation |
| PF115 | Within–between, growth, cross-level | L06, L07, L09 | Opposite-sign within/between DGP; unbalanced clusters; quadratic and piecewise growth with irregular times; level-2 predictor varying adversarial | Known-V GLS decomposition (numpy); finite-difference derivatives; contrast covariance L V L' |
| PF116 | Residual covariance and comparisons | L08, L11 | CS/AR1/CAR1/ARH1/Toeplitz/US DGPs with irregular times and sparse visits; nested RE comparison pairs | numpy multivariate-normal likelihood with V(θ); nlme vs mmrm cross-engine on identical structures; MC Type I for χ̄² and PB LRT (R = 2000) |
| PF117 | Mediation / moderation | M01–M05, L09 | Hierarchical 1-1-1, 2-1-1 and 2-2-1 DGPs (null, nonzero, opposite-sign within/between, correlated random a/b), n_clusters ∈ {30, 100}; invalid time-order adversarial | Stacked GLS in numpy; known truths; MC bias/coverage; stored cluster bootstrap indices |
| PF118 | Prediction, VPC, influence | L10, L12, L11 | Gaussian and GLMM DGPs with known G; known vs new groups; crossed known × new; random-slope VPC grid | Closed-form Gaussian algebra; numerical quadrature (scipy) of marginal means; Nakagawa formula; cluster-deletion refit recomputation |
| PF119 | Model-refit power | P01–P03, P06 | Frozen DGP specs (RI, RS, crossed, 3-level, cluster RCT, treatment × time with attrition); replicate datasets written to disk | Native refit script on identical datasets (decisions identical); PF054 known-covariance closed form; binomial/Wilson checks; adaptive-stopping calibration (true power ∈ {0.05, 0.5, 0.8, 0.95}, R = 1000) |
| PF120 | Reliability/agreement/EFA/GLMM planning | P02, P04, P05, P06 | GLMM power DGPs; ICC/kappa/alpha/BA precision designs; factor-recovery DGPs | Closed forms (Bonett 2002; Walter et al. 1998; Shieh/Carkeet); MC with MCSE |
| PF121 | Questionnaire and multilevel MI plans | I01–I03 | Item-level MAR/MCAR on PF105 items; two-level clusters (n_j ∈ {5, 20}, ICC ∈ {0.1, 0.3}) with level-2 variables; predictor-tail and interaction risk designs | Native mice replay (same streams, exact draws); observed-cell identity; level-2 broadcast consistency |
| PF122 | Design-aware MI calibration | I03, I04, I08 | Complete-data truths with MAR/MCAR, grouped predictors, random slopes, informative survey design (strata/PSU/weights) | Complete-data estimate vs pooled; bias/coverage with MCSE (m = 20, R = 1000) |
| PF123 | Psychometric / advanced pooling | I04–I06 | Bounded statistics (α, ICC, σ²) and factor structures under MI | Transformed-scale Rubin in numpy; aligned loadings; MC calibration gates (CONTRACTS §8) |
| PF124 | Custom MI contrasts and sensitivity | I07 | v1.5.1 MI sets plus new contrasts/joint tests; locked delta grids | numpy L Q̄, L T L', D1/D2; one-sided/margin decisions |
| PF125 | Group/time AMD | V01, V02, V04 | Clustered and longitudinal candidate spaces; crossed new-level scenarios | Independent partition reconstruction; held-out predictions recomputed; native ranking script |
| PF126 | MI/AMD leakage adverse | V03 | Held-out perturbation datasets; categorical `ignore=` leak demo | Training-artefact identity (EXACT) under perturbation |
| PF127 | Teaching | T01–T03 | Lesson examples, SIM12–SIM17 seeds and boundary slider settings | Independent recomputation of every number and answer key |
| PF128 | R education | T04, T05 | Every shipped route's concise code on its PF dataset | Fresh native Rscript run (REPLAY tier or the route's tier) |
| PF129 | Inherited corrections / reporting / privacy / storage | X01–X03 | 24 audit probes, 37 root causes, golden historical records, sanitizer inputs | Golden bytes; red/green pairs; identity scan |
| PF130 | Integrated candidate qualification | X04, G01–G08 | Portable hash, ATA, timing, offline | Gate evidence (PERF_OFFLINE_PROTOCOL.md) |

## 4. Inherited campaigns used as positive controls (not re-accepted)

These remain separate historical references and are never counted as v1.6 method validation:
- PF045–PF048: one-factor ω, selected agreement definitions, ML/orthogonal EFA, fixed-permutation PA.
- PF049–PF054: contextual association; PF052 integrated vs Laplace; PF053 plug-in predictions; PF054 known-covariance z.
- PF086–PF104: MI foundations.

New routes cite these only as additional positive controls under their original (narrower) estimands.
