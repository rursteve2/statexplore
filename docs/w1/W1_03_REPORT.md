# W1.03 — Categorical, rank, equivalence and noninferiority tests (C19–C39): implementation report

Branch `dev/alpha3-w103` (base `b522866` of `dev/alpha3`). Status of every new record: **IMPLEMENTED_UNVERIFIED**
(the formal W1.10 gate, independent audit and external review have not happened). Owner decision A-02 applied
throughout: exact only when eligible and independently verified, otherwise labelled asymptotic; no continuity
correction by default for new asymptotic procedures; Holm default for pairwise families, BH optional; margin tests in
raw units for one-sample, paired and Welch designs. Nothing here is claimed beyond the tests listed.

## 1. What was added

| Capability | Production key | Module |
|---|---|---|
| C19 one proportion (score) | `prop_one` | `analysis/categorical.py` |
| C20 two independent proportions | `prop_two` | `analysis/categorical.py` |
| C21 exact binomial | `binom_exact` | `analysis/categorical.py` |
| C22 chi-square goodness of fit | `gof_chisq` | `analysis/categorical.py` |
| C25 McNemar | `mcnemar` | `analysis/categorical.py` |
| C26 Cochran's Q | `cochran_q` | `analysis/categorical.py` |
| C28 one-sample sign test | `sign_one_sample` | `analysis/rank.py` |
| C29 paired sign test | `sign_paired` | `analysis/rank.py` |
| C30 one-sample Wilcoxon signed rank | `wilcoxon_one_sample` | `analysis/rank.py` |
| C31 paired Wilcoxon signed rank | `wilcoxon_paired` | `analysis/rank.py` |
| C32 Mann–Whitney U | `mann_whitney` | `analysis/rank.py` |
| C33 Kruskal–Wallis | `kruskal_wallis` | `analysis/rank.py` |
| C34 Friedman | `friedman` | `analysis/rank.py` |
| C35 two-sample Kolmogorov–Smirnov | `ks_two_sample` | `analysis/rank.py` |
| C36 Dunn post hoc | `dunn` | `analysis/rank.py` |
| C37 pairwise Wilcoxon (independent / paired) | `pairwise_wilcoxon` | `analysis/rank.py` |
| C38 TOST equivalence (one-sample / paired / Welch) | `equivalence_tost` | `analysis/margin.py` |
| C39 noninferiority (one-sample / paired / Welch) | `noninferiority` | `analysis/margin.py` |

One production key per capability ID (the registry parity test requires unique capability IDs); where a capability has
several designs (C37, C38, C39) the design is an explicit `design` option and the spec `check` refuses slots that do not
belong to the chosen design (the design is never inferred from the variables).

Shared R helpers: `analysis/inference_r.py` (`INFERENCE_R`): direct log tails, log-scale multiplicity adjustment
`sx_ladj` (equals `p.adjust` for holm / BH / bonferroni / none; untested members are not counted), exact permutation
distributions by dynamic programming over **doubled** average ranks (`sx_dp_signed`, `sx_dp_subset`, so tied ranks are
exact integers), `sx_signed_rank` and `sx_rank_sum`.

Registry: 18 `Capability` records (C19–C22, C25–C26, C28–C39) with engine, inference, interval, estimand,
orientation, limitations and reference candidates; all 18 keys added to `NEW_KEYS` (feature status
IMPLEMENTED_UNVERIFIED). Effect intervals that are not established are typed `PROPOSED`/"unavailable".

## 2. Shared framework changes (additive; inherited behaviour unchanged)

1. `AnalysisSpec.constant_ok: tuple[str, ...] = ()` and `models.variable_problem(..., allow_constant=False)`: a spec may
   declare slots whose variable may be constant in the analysed rows (a constant paired column such as PF002 `Pre`, an
   all-success binary outcome, PF005 `zero_variance`). The builder then reports the degenerate case itself with an
   explicit status. Default `()` keeps the inherited refusal for every existing analysis.
2. Option kind `"text"` (validator: must be a string, `None` → `""`; Analysis Builder: `QLineEdit`). Used for the
   prespecified goodness-of-fit probabilities and the margin rationale. Existing kinds unchanged.
3. `builders.py`: three `SPECS.extend(...)` lines after the GLM line (margin, categorical, rank), before
   `_install_limits(SPECS)`.

## 3. Per capability

Comparator: `|app − expected| ≤ atol + rtol·|expected|` with the archive's own per-key tolerances; counts and statuses
exact. Oracles are independent of the application (SciPy 1.17 / statsmodels 0.14.6 in the project venv, or enumeration).

### C38 equivalence (TOST) — `equivalence_tost`
- **Call / conventions:** d = mean − reference (one-sample), mean(first − second) (paired, complete pairs),
  mean(first group) − mean(second group) (Welch, Satterthwaite df; groups chosen explicitly unless exactly two).
  p_lower = P(T ≥ (d − L)/SE), p_upper = P(T ≤ (d − U)/SE) as direct log tails (`pt(log.p = TRUE)`); TOST p = max;
  (1 − 2α) CI d ± qt(1 − α) SE. Decision strict p < α; a p within 1e‑9·α of α is reported as `boundary` and is not a
  rejection. Each component p is cross-checked inside R against the shifted native `t.test` (mismatch > 1e‑8 relative
  → a check message). A conventional two-sided test of d = 0 is shown in a separate "context only" table with the note
  that nonsignificance is never equivalence. Statuses: `invalid_margin` (L ≥ U, refused in Python before R),
  `insufficient_n` (n < 2, or a Welch group < 2), `zero_se`. Optional free-text margin rationale echoed in the notes.
- **References:** PF005 (SX021) paired_equiv, paired_narrow, welch_equiv, boundary — every archived key (n1/n2, state,
  estimate, se, df, t_lower, t_upper, ci_lower, ci_upper, p_lower, p_upper, primary_p, reject) at 1e‑8 abs + 1e‑7 rel
  (probabilities 0 abs + 1e‑7 rel); zero (zero_se, n1 = 5), small (insufficient_n), bad_margin (invalid_margin).
  PF027 boundary.1–3 (.1–.7: margins = archived values, p_lower, p_upper, max, 90% CI) at 2e‑10 abs + 1e‑7 rel
  (p: 0 abs); decisions not_rejected / boundary / reject as built. PF037 TOSTER_paired_raw two_one_sided_p.1–2 and
  ordinary_p.1 at 0 abs + 2e‑6 rel.
- **Oracle:** SciPy shifted `ttest_1samp` / `ttest_ind(equal_var=False)`, `t.ppf`; asymmetric margins, α = 0.025 and
  0.1, one-sample with a nonzero reference; an extreme tail where SciPy's `t.logsf` underflows is checked against a
  closed-form incomplete-beta series (log10 p ≈ −372, p = 0, log finite).
- **Adverse:** reversed / equal margins, orientation swap (estimate sign flips, p_lower ↔ p_upper), Welch zero SE and a
  one-observation group, slot/design mismatch, 3-level group without choice, same group twice, NaN margin, α out of
  range — all refused before R (a counting fake session proves no R call).

### C39 noninferiority — `noninferiority`
- **Call / conventions:** same designs and SE/df. `higher_better`: H0 d ≤ M, p = P(T ≥ (d − M)/SE), lower one-sided
  (1 − α) bound must exceed M; `lower_better`: H0 d ≥ M, upper bound below M. Two-sided (1 − 2α) CI descriptive only.
  "Not demonstrated" text states it is not evidence of inferiority. Margin 0 refused (that is a superiority test).
- **References:** PF005 welch_lower (NI margin −1, higher_better) and welch_upper (margin 2, lower_better): every
  archived key; the component of the *other* bound (t_upper/p_upper for welch_lower, t_lower/p_lower for welch_upper)
  is taken from the TOST run with the case's own (lower, upper), since it is not part of an NI configuration.
  PF027 ni.greater.1–2 and ni.less.1–2 (bound, t, p) at 1e‑10 abs + 1e‑7 rel (p 0 abs).
- **Oracle:** SciPy for all 3 designs × 2 directions (p, t, decision bound, decision ↔ bound consistency).
- **Adverse:** wrong-side margin (p > .5, not noninferior), margin 0, NaN margin, α = 0.5.

### C19 one proportion — `prop_one`
- `stats::prop.test(k, n, p0, alternative, conf.level, correct)`; correct default **FALSE**; one-sided p via the signed
  root as prop.test; log p direct (`pchisq` / `pnorm` log.p). Wilson score interval (continuity-corrected Wilson when
  the correction is on, labelled). Small n·p0 or n(1 − p0) < 5 → warning that offers C21 (never substituted). Event
  category explicit; other categories pooled and the note says so.
- **References:** PF022 binom.{0.20, 7.20, 20.20, 35.80}.5–6 (Wilson limits = prop.test(correct = FALSE)) at
  2e‑9 abs + 2e‑6 rel.
- **Oracle:** own score formula (with and without correction, all alternatives), statsmodels `proportion_confint(wilson)`.
- **Not verified:** the continuity-corrected Wilson interval is only checked to be wider than the plain one (no
  independent formula oracle); one-sided Wilson bounds are native prop.test output without an independent oracle.

### C21 exact binomial — `binom_exact`
- `stats::binom.test` (two-sided: probabilities ≤ P(observed)·(1 + 1e‑7)); Clopper–Pearson. 0/n and n/n valid.
  log10_p = log10 of the exact p (NA if p underflows; there is no closed-form log tail).
- **References:** PF022 binom.*.1–4 (proportion, p vs p0 = .4, CP limits) for 0/20, 7/20, 20/20, 35/80; PF002
  binomial_boundary (0/8 vs .5, p 0.0078125, 1e‑7 rel).
- **Oracle:** SciPy `binomtest` + `proportion_ci(exact)`, all alternatives, conf .9.
- **Limitation:** an unobserved event category can be chosen only when it is a labelled category (SAV value labels);
  CSV data with a single observed category cannot select the other one.

### C20 two proportions — `prop_two`
- `prop.test(c(e1, e2), c(n1, n2))` pooled-null score test (correct default FALSE). Effects (two-sided at conf):
  RD Wald unpooled (= prop.test interval without correction) and RD Newcombe hybrid score (method 10) in two separately
  labelled rows; RR Katz log; OR Woolf log; zero cells → ratio rows typed unavailable with the reason (no automatic
  0.5); no outcome variation → `no_outcome_variation` refusal. Groups chosen explicitly (required when > 2 levels).
- **References:** PF022 two.prop.1–2, rd.1–4, rr.1–3 (T = [[18, 42], [9, 51]]).
- **Oracle:** statsmodels `proportions_ztest` (pooled z, z² = X²), `confint_proportions_2indep` (newcomb, wald, log,
  logit) for 3 tables × 3 alternatives.
- **Not verified:** RD/RR/OR intervals when the continuity correction is on (they never use it; noted).

### C22 goodness of fit — `gof_chisq`
- `chisq.test(counts, p = prespecified)` over **every** category of the variable in category order (labelled but
  unobserved categories count 0); probabilities typed as decimals or fractions, one per category, > 0, sum to 1
  within 1e‑9 (never rescaled); empty = equal. Expected counts, Pearson residuals, df = k − 1, Cohen's w = sqrt(X²/n);
  sparse-expected warning.
- **References:** PF022 gof.1–2 (18/30/12 vs .25/.5/.25).
- **Oracle:** SciPy `chisquare` (equal and fractional probabilities), residual formula, labelled unobserved category.
- **Adverse:** wrong count, sum ≠ 1, zero probability, unparsable text — refused before R.

### C25 McNemar — `mcnemar`
- b = event in first only, c = event in second only, complete pairs. Exact (default): `binom.test(b, b + c, .5)`;
  asymptotic: (|b − c| − corr)²/(b + c), correction explicit (off by default), exact + correction refused. Paired RD =
  (b − c)/n, matched OR = b/c (typed unavailable when c = 0). b + c = 0 → descriptive table, test row status
  `no_informative_pairs`, warning that it is not evidence of agreement. Both variables must share the same two
  categories (refused otherwise).
- **References:** PF002 mcnemar_exact (n01 = c = 3, n10 = b = 1, p .625), mcnemar_no_discordance
  (NO_INFORMATIVE_PAIRS).
- **Oracle:** statsmodels `mcnemar` (exact, asymptotic ± correction) with 2 incomplete pairs excluded.
- **Not implemented:** intervals for paired RD and matched OR (typed "unavailable" in the effect table).

### C26 Cochran's Q — `cochran_q`
- Direct Q = (k − 1)(k ΣC² − N²)/(k ΣR − ΣR²), df k − 1, complete blocks; zero denominator → status
  `no_informative_blocks` (descriptive only). Optional pairwise exact McNemar family (Holm default; BH / Bonferroni /
  none); pairs without discordance untested and not counted.
- **References:** PF022 cochran.1–3 (SX002 Event_Pre/Post/Followup).
- **Oracle:** statsmodels `cochrans_q` with missing blocks; SciPy `binomtest` + statsmodels `multipletests` for the
  pairwise family (Holm and BH).

### C28 / C29 sign tests — `sign_one_sample`, `sign_paired`
- `binom.test(#positive, #nonzero, .5)` on x − reference / first − second; zeros excluded and counted; CP interval for
  P(positive | nonzero); all-zero → `no_nonzero_differences` refusal.
- **References:** PF002 sign_test (statistic 4, nonzero 6, p .6875; PostTied − Pre); signed_all_zero status.
- **Oracle:** SciPy `binomtest` (one-sided and CI) for the one-sample version with three zeros.

### C30 / C31 Wilcoxon signed rank — `wilcoxon_one_sample`, `wilcoxon_paired`
- V = sum of positive average ranks of |d| after dropping zeros. `auto`: exact permutation when untied and n < 50,
  else asymptotic (tie-corrected variance Σr²/4, no continuity correction, direct log tail); `exact` with ties =
  exact **conditional** distribution given the tied ranks (≤ 200 nonzero differences, refused beyond); method label in
  the table. Matched rank-biserial (W+ − W−)/(W+ + W−); no interval, no Hodges–Lehmann.
- **References:** PF002 signed_exact_untied (V 14, p .5625, nonzero 6, 2⁶ permutations; auto), signed_exact_tied
  (V 17.5, p .1875; forced exact), signed_tied_asymptotic (p .140017); PF011_matched_rank estimate .7931 and nonzero 57
  (Rank_Post − Rank_Pre).
- **Oracle:** SciPy `wilcoxon` (exact and approx, all alternatives); full enumeration of 2¹² sign patterns for a tied
  sample (all alternatives) for the conditional exact.
- **Policy added:** ordinal variables are refused for signed-rank tests (magnitudes of differences need interval
  values; use the sign test or treat as continuous).

### C32 Mann–Whitney — `mann_whitney`
- U for the first group (ties ½), pooled ranks of the two groups; same auto / exact / conditional-exact (≤ 100
  observations) / asymptotic rules; probability of superiority U/(n1n2) and rank-biserial = Cliff's δ = 2U/(n1n2) − 1.
- **References:** PF002 u_exact_untied (U 8, p .7302; auto), u_exact_tied (U 4, p .2222; forced exact),
  u_tied_asymptotic (p .12819; asymptotic and auto); PF011_cliff estimate .3778 (Simulation vs Control).
- **Oracle:** SciPy `mannwhitneyu` (exact / asymptotic, all alternatives, plus direct log10 tail); enumeration of all
  C(15, 7) splits for a tied sample (conditional exact, all alternatives); ordinal variable ranked by an explicit
  category order (3 < 1 < 2) vs SciPy on positions.

### C33 Kruskal–Wallis — `kruskal_wallis`
- `kruskal.test` H (global tie correction), df k − 1, direct log p; ε² = (H − k + 1)/(n − k) untruncated; group mean
  ranks and medians.
- **References:** PF011_kw epsilon2 (OrdinalRating ~ Group).
- **Oracle:** SciPy `kruskal` with unbalanced groups and missing values; a negative ε² stays negative.

### C34 Friedman — `friedman`
- `friedman.test` on complete blocks (tie-corrected), Kendall's W = Q/(n(k − 1)); all blocks tied → `all_blocks_tied`.
  Ordinal conditions must share one category scale (identical categories), otherwise refused.
- **References:** PF002 friedman_ties (Q, p, W; Visit1–3 used as numeric codes because the CSV does not carry a common
  category list — Visit3 has only 2 observed categories), PF011_friedman kendall_w (Rank_*).
- **Oracle:** SciPy `friedmanchisquare` with a missing block.

### C35 Kolmogorov–Smirnov — `ks_two_sample`
- `ks.test(x, y, exact = ...)`, two-sided only. `auto`: exact when untied and n1·n2 < 10000; `exact` with ties →
  **refused**; asymptotic with ties → warning (conservative). D location and the two ECDFs (≤ 1000 distinct values).
- **References:** PF023 ks.D (Control vs Education, asymptotic) and ks.small.1–2 (exact, untied) at 2e‑9 + 2e‑6 rel.
- **Oracle:** SciPy `ks_2samp` (exact), `kstwobign.sf(sqrt(en)·D)` for the asymptotic p, D with ties.
- **Not implemented:** one-sided alternatives; exact tied/discrete KS.

### C36 Dunn — `dunn`
- Pooled average ranks over all groups, variance N(N + 1)/12 − Σ(t³ − t)/(12(N − 1)), z = (R̄i − R̄j)/SE, two-sided
  normal, no continuity correction; Holm default, BH / Bonferroni / none; adjustment on the log scale. The
  Kruskal–Wallis table is reported alongside.
- **References:** PF012_dunn_Score and PF012_dunn_OrdinalRating: z.1–3, raw.1–3, holm.1–3, fdr_bh.1–3 and both
  `reject` sets (derived from the app's adjusted p ≤ .05); PF012_constant (all identical → `all_values_identical`).
- **Oracle:** own pooled-rank formula + statsmodels `multipletests` for 4 groups × 4 adjustment methods.

### C37 pairwise Wilcoxon — `pairwise_wilcoxon`
- Independent: every pair of groups **re-ranked** (rank-sum, U for the earlier group, per-pair method label);
  paired: signed rank of later − earlier condition on the blocks complete on **every** condition (one family sample);
  zero-only pairs untested and outside the family; Holm default.
- **References:** PF012_mw_Score, PF012_mw_OrdinalRating (U, raw, Holm, BH, rejections); PF012_paired_cont,
  PF012_paired_tied, PF012_paired_complete (blocks 120/120/108, W+, nonzero, z, raw, Holm, BH, rejections);
  PF012_all_zero status (checked through the `wilcoxon_paired` refusal; inside the pairwise family an all-zero pair
  is reported as untested instead).
- **Oracle:** statsmodels `multipletests` for a family with one untested (all-zero) pair; design/slot refusals.

### Not done
- **C18 Kendall tau-b** (optional, priority 4): not implemented. Adding it to `cor_pair` would change the shared
  `METHOD` option of `cor_pair` / `cor_partial` / `cor_matrix` (an unverified partial Kendall through ppcor would become
  selectable) and the Spearman-labelled title; left for a separate, scoped change. PF023 kendall.1–2 unused.
- Effect intervals for rank effects, paired RD / matched OR, pseudomedian / Hodges–Lehmann: typed unavailable.
- One-sided KS; exact tied KS; Pratt zero handling; Monte Carlo exact; frequency-weight (aggregated table) input;
  continuity-corrected Wilson verified independently; typed-result adapters (`core/typed_result.py` covers C01–C04 only).
- C23 / C24 / C27 (inherited `assoc_table`, `assoc_2x2`) untouched.

## 4. Tests and runs

| File | Tests | Content |
|---|---|---|
| `tests/test_w1_03_margin.py` | 37 | PF005 (all cases), PF027, PF037, SciPy designs/directions, refusals |
| `tests/test_w1_03_categorical.py` | 41 | PF022, PF002, SciPy / statsmodels, sparse, zero-cell, refusals |
| `tests/test_w1_03_rank.py` | 44 | PF002, PF011, PF012, PF023, SciPy, enumeration, ordinal policy, refusals |
| `tests/test_w1_03_gui.py` | 1 | every new spec builds its Analysis Builder form; text option read back |
| `tests/w103_util.py` | — | fixture pins (SHA-256), loaders, comparator |

Fixture byte copies under `tests/fixtures/a3/{PF002, PF005, PF010_012, PF019_031, PF032_041}`; every SHA-256 equals
`SHA256SUMS_v0160.txt` of Permanent Fixtures v0.16.0 and the committed blobs were re-hashed from git.

- **Red** (base `b522866` source + the new test files and fixtures, `E:\sx_tmp\w103_base`):
  `test_w1_03_{margin,categorical,rank}.py` **119 failed, 3 passed** (the 3 passes are the fixture-pin tests; every
  failure is `KeyError: '<new key>'`, i.e. unknown analysis); `test_w1_03_gui.py` **1 failed** (0 of 18 keys).
- **Green** (branch head): `test_w1_03_{margin,categorical,rank,gui}.py` **123 passed**.
- **Regression (branch):** `test_w1_registry.py test_w1_01_contracts.py test_association.py test_analyses.py`
  **92 passed, 6 skipped**; `test_w1_02_ttests.py test_w1_05_glm.py test_alpha3_d12_d14.py` **64 passed**;
  `test_gui.py` **8 passed**. Same seven non-GUI files on the base copy: 154 passed, 6 skipped, 2 failed — the two
  failures are `test_d12_one_column_bundle_replays_in_fresh_r` in the archived base copy only (it has no `r/library`
  link, so the fresh-R replay cannot load jsonlite); they pass on the branch.
- Logs: `E:\sx_a3_work\w103\red_run.log`, `green_run.log`, `regression_run.log`, `regression2_run.log`.

## 5. Findings in existing code (reported, not changed beyond scope)

1. `framework.validate` refuses any constant slot variable ("same value in every row"). For paired designs this
   refuses valid data (PF002's `Pre` is constant at 10): the inherited `t_paired` cannot run PF002 paired cases. W1.03
   keys opt out via `constant_ok`; inherited keys are unchanged.
2. `framework.eligible` (GUI slot lists) still hides constant variables, so in the GUI a constant paired column or an
   all-success outcome cannot be selected for the new keys either (programmatic runs work). Needs a GUI decision.
3. `builders._rank_ordinal` maps each ordinal variable to its **own** category positions. That is correct for
   correlations but would silently misalign within-case comparisons of ordinal variables with different observed
   categories; the new rank keys therefore refuse such combinations (`_ordinal_policy`).
4. Analysis Builder float options use a 4-decimal `QDoubleSpinBox`: margins or p0 with more decimals (e.g. the PF027
   margins) cannot be typed exactly in the GUI (programmatic and replay paths are exact).

## 6. Integrator notes

- Merge points: `analysis/builders.py` (three `SPECS.extend` lines after the GLM line), `core/registry.py` (three
  `_T.update` blocks before `NEW_KEYS`, 18 keys added to `NEW_KEYS`), `analysis/framework.py` (`constant_ok`, `text`
  kind), `analysis/models.py` (`allow_constant`), `gui/pages/analysis_builder.py` (QLineEdit for `text`).
- New families in the Analysis Builder tree: "Categorical and proportions", "Nonparametric",
  "Equivalence / noninferiority".
- Execution statuses are carried in R `stop()` messages with a token in parentheses (`Not estimable (zero_se)`,
  `Invalid margin (invalid_margin)`, `no_nonzero_differences`, `all_values_identical`, `all_blocks_tied`,
  `no_outcome_variation`) or, where descriptives remain meaningful, as a `status` column plus a warning
  (`no_informative_pairs`, `no_informative_blocks`). `typed_result` does not yet map them.
- Only base R `stats`/`utils` are used; no new R or Python dependency.
