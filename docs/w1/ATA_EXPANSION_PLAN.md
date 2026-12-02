# ATA expansion for Alpha.3 (W1.10 adapter coverage) — predeclared case plan

**Status:** predeclared before any oracle value was computed and before any application value was scored (Continuous
Qualification R0). Branch `a3/ata` from `dev/alpha3` `88af0d5`. Report of the execution:
[ATA_EXPANSION_REPORT.md](ATA_EXPANSION_REPORT.md).

## 1. Ground rules

- **The accepted contract is not touched.** ATA-001…008 and ATA-R01, `ATA_Contract_v1.csv` (634 checks, ATA-CONTRACT-1.3),
  SUP-1, PF034C(-R1), the 25 anchors, the rosters and every scoring rule stay byte-identical. Their records keep the
  label `ATA-CONTRACT-1.3`.
- **New coverage = a new, additive revision ATA-CONTRACT-1.4**: the 1.3 file unchanged plus a separate
  `ATA_Contract_v1_4.csv` holding only the new cases, its own expected-value file (`ATA_X14_expected.csv`) and
  rosters, each with its own SHA-256 in every run manifest.
- **Adapter 0.4.0.** The controller digest changes with any controller / reference change, so archives written by
  adapter 0.3.3 can no longer be replayed in STRICT mode by the new reviewer (same mechanism as 0.3.2 → 0.3.3). They
  move to `--legacy` (pinned archive SHA-256 + pinned 0.3.3 controller digest), with the identical per-case outcome
  as under the 0.3.3 reviewer (demonstrated by running both reviewers on the same archives). `--rescore` unchanged.
- **Oracles are independent of the application**: leg 1 a fresh R script (`reference/x14/generate_x14.R`, own code,
  base R / stats only, run with the accepted portable Rscript and library), leg 2 NumPy / SciPy / statsmodels
  (`reference/x14/verify_x14.py`). Every key must agree between the legs within its tolerance class before it is
  frozen. Where an archived Permanent Fixture (v0.16.0) key describes exactly the same configuration it is bound
  directly (oracle `PFX:<member>:<case>,<metric>`, archive tolerance, read from the pinned archive at run time). Never
  the application's output; never a value derived from it.
- **Tolerance classes fixed from the oracle side** (as SUP-1): EXACT; CLOSED 1e-12 + 1e-9·|e|; PROB rel 1e-9;
  NCT_ES 1e-9 + 1e-7 (noncentral-t inversion); SHAPIRO 1e-9 + 1e-7; GLM14 1e-9 + 1e-7 (IRLS at epsilon 1e-14, the
  application's declared control, both legs to the score root); archived PF keys their own tolerance. Classes are
  not changed after an application value has been seen; a disagreement is a finding, not a tolerance edit.
- **Legs per case** as the accepted cases: **A1** isolated worker process (production import, filter, Analysis Builder
  `framework.validate` / `run_analysis`, actual `RSession` / `RWorker`, real R), raw result, executed script,
  provenance, R capture of the analysed row identities; **A3** the same request entered through the real Qt page's
  own widgets (Analysis Builder, Research Design), form read back = request, Run clicked, displayed cells scored with
  the display rule, GUI result = A1 result exactly, Copy-tables fidelity. **Replay:** `review.py` recomputes every
  verdict from the raw evidence (STRICT).
- **Sample identity:** each case's analysed rows (complete cases of the assigned variables after the declared filter)
  are computed by both oracle legs and frozen as a roster (`ATA_X14_rosters.csv`); the R capture of the fit rows
  must equal it exactly.
- **AUD10-06 (owner decision, OPEN):** no expectation is added for any eta² interval (C05 interval, carried only in
  `values.supplement` / the typed record, and the C06 Welch approximate interval). The η² point estimates are
  checked; the η² interval columns are recorded as out of scope with the reason "AUD10-06 open".
- A case passes only with every mandatory check PASS; a missing surface is MISSING (INCOMPLETE), never a pass.

## 2. Cases (new IDs; ATA-0xx untouched)

| Case | Group / capability | Fixture member (PF v0.16.0) | Configuration | Oracle | Checks (summary) |
|---|---|---|---|---|---|
| ATA-101 | W1.02 C06 Welch one-way ANOVA | `datasets/SX001_Independent_Groups.csv` | Score by Group (3 levels), pairwise Welch t, Holm | R `oneway.test`, `t.test`, `p.adjust`; SciPy | F, df1, df2 (fractional), p; group n / mean / SD; 3 pairs: difference, t, df, p, log10 p, CI, Holm p; η² (approximation) estimate. Not: its interval (AUD10-06) |
| ATA-102 | W1.02 C07 factorial, **Type II** + B-01 | `PF004_007/datasets/SX022_Factorial.csv` | filter scenario = unbalanced; y ~ A * B; ss_type 2 | R nested `lm` SS; statsmodels `anova_lm(typ=2)`; SciPy Shapiro | per term df1, df2, MSE, F, p, partial η²; B-01 residual normality W, p, n |
| ATA-103 | W1.02 C12 hierarchical regression | SX001 | Score; block 1 Age; block 2 Stress | R `lm` / `anova`; statsmodels OLS | per step R², adj R², ΔR², F change, df, p, f², partial R²; final coefficients (B, SE, t, p, CI) |
| ATA-104 | W1.03 C21 exact binomial (**exact test**) | SX001 | Event, event = 1, p0 = 0.5, two-sided | R `binom.test`; SciPy `binomtest` | n, events, proportion, exact p, log10 p, Clopper–Pearson CI, CI method label |
| ATA-105 | W1.03 C32 Mann–Whitney **exact** + W1.06 rank effects (declared-unavailable CI) | `SX006_PF002/datasets/SX006_Independent.csv` | Untied by Group (A, B), method exact | PF002 `u_exact_untied` (U, p, archived); R `wilcox.test(exact)`; SciPy exact | n1, n2, U, exact p, method label; probability of superiority, rank-biserial; their intervals **declared unavailable** (displayed text and typed `ci.status = unavailable` with a reason) |
| ATA-106 | W1.03 C33 Kruskal–Wallis + ε² | SX001 | Score by Group | R `kruskal.test`; SciPy `kruskal` | H, df, p, log10 p, n, ε²; mean rank and median per group |
| ATA-107 | W1.03 C38 TOST (Welch) | `PF004_007/datasets/SX021_Equivalence.csv` | y, treatment − control, margins (−2, 2), α 0.05 | PF005 `welch_equiv` (archived, every key); R / SciPy legs | estimate, SE, df, t and p of both one-sided tests, TOST p, 90 % CI, decision, group n |
| ATA-108 | W1.04 C13 HC3 + W1.08 plot band | SX001 | Score ~ Stress, HC3 | R `lm` + hat values, own HC3; statsmodels HC3 | B, robust SE, t, df, p, log10 p, CI, classical SE; 2×2 HC3 covariance; fit n, R², adj R², σ, RSS, max leverage; **plot band**: t quantile and grid points 1 / 30 / 60 (x, fit, lower, upper) of the stored fitted-line band |
| ATA-109 | W1.04 C14 bootstrap **with seed** | `datasets/SX002_Paired_Repeated.csv` | Post − Pre, B = 2000, seed 20261202, 95 % | R leg: own resampling under the declared protocol (set.seed MT / Inversion / Rejection, `sample.int(n, n, TRUE)` per draw); leg 2: independent Python implementation of R's MT19937 seeding and rejection sampling (if it reproduces R; else declared single-leg RNG) + NumPy interval code | every one of the 2000 draws; estimate, n, SD; percentile / basic / BCa limits; bootstrap mean, SE, bias; BCa z0, acceleration, adjusted levels |
| ATA-110 | W1.05 C43 Poisson **with offset** + B-01 | `PF009/datasets/SX003_Count_Regression.csv` | Count_Poisson ~ Intervention * Workload, exposure ExposureDays | PF009 `poisson` (archived, every applicable key); R `glm`; statsmodels GLM | coefficients (B, SE, z, p, log10 p, CI, rate ratio and CI), 4×4 covariance, deviance, Pearson X², dispersion, logLik, AIC, BIC, LR test of the interaction; B-01 overdispersion (X², df, p) and excess zeros (z, p) |
| ATA-111 | W1.05 C46 Gamma (log) | PF009 SX003 | Positive_Gamma ~ Intervention * Workload | PF009 `gamma` (archived); R `glm`; statsmodels GLM | coefficients (B, SE, t, p, CI, mean ratio and CI), covariance, deviance, Pearson dispersion, deviance-F test of the interaction; likelihood criteria **declared unavailable** (exact rows) |
| ATA-112 | W1.06 C02 Student d / g (exact noncentral t) + W1.08 key facts | SX001 | Score by Group, filter Control / Education | R `t.test(var.equal)` + own noncentral-t inversion; SciPy `nct` | t, df, p, difference, CI; group n / mean / SD; d and g with CIs; Levene; **report key facts** (the displayed sentences: t, df, p, difference, CI, d, g and their intervals, group sizes) |
| ATA-113 | W1.06 C05 one-way effects | SX001 | Score by Group, Holm | R `aov` SS; SciPy | F, df, p, MSE, SS effect / total, η², ω², partial / generalized η²; Holm-adjusted pairwise p and the Bonferroni-simultaneous CIs; ω² interval **declared unavailable** (typed); **η² interval not checked (AUD10-06)** |
| ATA-114 | W1.07 power solver (B-02) | `PF004_007/datasets/PF007_Power_Cases.csv` (row `two_t`) | two-group t, d 0.5, ratio 1, two-sided, α 0.05, target 0.8, attrition 0.15, planned n 60 | PF007 `two_t` (archived, every key); R `power.t.test(strict = TRUE)`; SciPy `nct` | power at n, minimal n (and its power), power at n − 1, n2, total, recruited, MDE and power at MDE. A3: Research Design page |
| ATA-R02 | refusal (unsupported configuration) | SX021 | TOST, paired, lower 1 > upper −1 (PF005 `bad_margin`) | PF005 status `invalid_margin` | refused by `framework.validate` before any R process, message starts "Invalid margin (invalid_margin)", zero side effects |

The B-01 assumption assessment is covered inside ATA-102 and ATA-110 (its rows are part of those results); W1.08
plots by the band of ATA-108 and key facts by ATA-112. Displayed (A3) coverage is the stored-table checks of every
Analysis Builder case and the Research Design page of ATA-114.

## 3. Not covered by this step (declared now, reported again in the report)

- W1.08 B-03 compare approaches (multi-analysis view), B-06 code views and the exported R bundle replay (the ATA
  replay is the controller's recomputation of the raw evidence; executing returned R is excluded by design), B-07
  plots other than the ATA-108 band, Teaching cards; W1.09 persistence (not statistical; own tests).
- Configs beyond one per group: C08–C11, C15–C20, C22–C31, C34–C37, C39–C42, C44–C45, HC0–HC5 other than HC3,
  bootstrap one-sample / two-group, other Research Design designs. Each keeps its unit-level oracle tests
  (`tests/test_w1_*`); none is claimed as ATA evidence.
- Frozen QA mode for the new cases: needs an alpha.3 QA build with the updated seam; this step runs source A1 + A3
  (`--candidate-src`). The existing owner kit stays the accepted 0.3.3 kit.
- Eta² intervals (AUD10-06, owner decision open).

## 4. Negative controls (adapter tests)

For the new cases, each must fail closed: a tampered application value (FAIL), a wrong selector / key (MISSING or
FAIL, never PASS), a missing process record (EVIDENCE_INVALID), a tampered oracle-side file (contract / expected
digest mismatch rejects the archive), a relabelled roster row (wrong analysis membership), an unrefused bad margin
(refusal case FAIL), and the 0.3.3 archives rejected in STRICT mode but replayed identically with `--legacy`.
