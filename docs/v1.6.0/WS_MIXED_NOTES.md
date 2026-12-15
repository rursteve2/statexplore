# Workstream E (mixed) — advanced mixed models and structured model builder

Branch `v16/mixed` (from dev/v160 31e74e7). Status: in progress (see "Per-requirement status" at the end).

## Ready for others (public API; F = L06–L08, G = mediation build on this)

All in `src/statexplore/analysis/`:

- `model_builder.py` (L01, pure Python, no R):
  - `Tok(var, tf="" | "sq" | "log")`, `term(*toks)` (canonical sorted tuple), `term_id(t)` -> `fx:<tok>*<tok>`.
  - `RandomBlock(group: tuple[str, ...], intercept=True, slopes=(Tok, ...), correlated=True)`; `bid()` ->
    `re:<g1>/<g2>:<1+slopes>[||]`; a nested block's grouping factor is the interaction of its path.
  - `StructuredModel(outcome, fixed, random, family, link, method, inference, approximation, nagq, offset, trials,
    event, crossed, engine)`, frozen dataclass; `to_dict()` / `from_dict()` (schema `sx-structured-model/1`;
    unknown keys ignored on read, so new fields with defaults are backward compatible), `variables()`,
    `fixed_ordered()`, `r_terms()` (R's term and variable order), `selected_engine()`, `approximation_label()`.
  - `parse_formula(text, names, **fields)`: tokenized editor (registered names only, closed operator list,
    `a/b` expands to explicit blocks `(a)` and `(a:b)`; anything else -> `Refused("l01.editor.free_form")`).
  - `guided(outcome, predictors=, interactions=, squared=, logged=, groups=[{group, nested, intercept, slopes,
    correlated}], **fields)`: the guided builder (adds lower-order terms explicitly).
  - `check(ds, m) -> list[Flag]`: every pre-fit rule (typed refusals; flags such as `l02.crossed.disconnected`).
  - `design_matrix(ds, m) -> Design(columns (stable ids), r_names, labels, term_ids, X, row_index, rank,
    nonestimable)`: Python design of the analysed rows (treatment coding, reference level, R's column names for the
    round-trip check, R's sequential rank rule, tol 1e-7).
  - `formula_text(m)` (syntax preview, nesting written out), `r_formula(m, alias_fn, group_cols)`, `equation(m, fit)`.
- `mixed.py` `MixedSpec.structured: dict | None` (the StructuredModel dict). None = inherited model, unchanged
  (and omitted from `to_dict()`, so stored inherited layouts are byte-identical). `MixedSpec.from_model(m)`,
  `spec.model`, `spec.engine`; `mixed.validate` / `mixed.run` dispatch to `mixed_struct` when set; `"structured"`
  is in `FIT_FIELDS` (spec_diff shows changes).
- `mixed_struct.py`: `run(session, ds, spec_or_model, StructOptions(...))` -> `(AnalysisResult kind
  "mixed_structured", {})`; `StructOptions(conf, diagnostics, nsim, seed, influence, predict=[rows], vpc, vpc_at,
  contrasts=[{"label", "weights": {column id: w}}])`; `validate`, `build_script` (R body: `sx_fit_fun(d)` refits the
  identical model on any rows - reusable for resampling), `compare_check(res_a, res_b)`, `compare(session, ds, small,
  large, test="lrt"|"chibar"|"pboot"|"ic")`, `recommendation_action()` (always refuses auto refits).
  Result values: `fit` (beta, V, G per block, sigma2, theta, shape, logLik, k, analysed row ids, conv, ranef with
  conditional SD), `design`, `flags`, `equation`, `formula`, `model_spec`, `engine_choice`, `approximation`.

Extension guidance for F/G: add new fields to `StructuredModel` with defaults (e.g. residual covariance blocks,
within/between declarations) and branch in `check` / `mixed_struct.build_script`; do not add fields to `MixedSpec`.
Refusal ids are declared in `extensions/ws_mixed.py`; ids `l09.alias`, `l09.l2_varies_within` are declared here
(L09 assigned to E by the coordinator, the roster says F) — F must not redeclare them (ExtensionError).

## Pinned conventions (decided before the comparisons; CONTRACTS.md section 5 unless noted)

- Sample: listwise complete cases on every model variable after the view's filters; excluded n reported; analysed row
  ids stored (`values.fit.rows`, 1-based data rows) and used for the L11 same-sample rule.
- Fixed design: intercept always (thresholds for ordinal), hierarchy required (`l01.terms.hierarchy`), treatment coding
  with the variable's reference level; Python builds the design and R's `model.matrix` must reproduce the exact column
  names (fit stops otherwise). Rank: R's sequential rule, tol 1e-7; aliased columns kept with `estimable = FALSE`
  (lme4 engines) or refused under GLMMadaptive (`l01.design.rank_deficient`).
- Random part: one prepared factor `sx_g<j>` per block; nested block = interaction of its path (labels joined " / ").
  Two single-variable blocks whose IDs co-occur across each other's levels are refused unless declared crossed
  (`l01.nesting.ambiguous`); disconnected declared crossings flagged (`l02.crossed.disconnected`).
- Engines (never substituted): Gaussian `lmerTest::lmer`; binomial/Poisson Laplace `lme4::glmer`; NB2 Laplace
  `lme4::glmer.nb`; AGHQ with one scalar RI binomial/Poisson `glmer(nAGQ = Q)`; other AGHQ (NB2, Gamma, Poisson RS)
  `GLMMadaptive::mixed_model(nAGQ = Q)` (one grouping factor); ordinal `ordinal::clmm`. Q = 15 default.
- **Deviations from "package defaults" (recorded, found by the PF114 oracle; red/green
  `E:\sx_v160_work\mixed\redgreen\L04_L05_convergence_policy.md`)**: glmer / glmer.nb `glmerControl(tolPwrss =
  1e-12)` with an explicit, recorded fallback to the default tolerance when PIRLS fails (message in Checks);
  GLMMadaptive control `iter_qN_outer 200, iter_qN 50, tol1 1e-12, tol2 1e-12, tol3 1e-14, numeric_deriv "cd",
  update_GH_every 1` (optimizer unchanged); Gamma AGHQ: GLMMadaptive's own start fails (glm.fit(Gamma()) inverse link)
  -> same `Gamma.fam()` under another family name, started from a Gamma-log glm with mustart = mean(y).
- Inference: Gaussian Satterthwaite (pre-filled default) / Kenward-Roger (REML only; adjusted vcov) / Wald z; GLMM
  Wald z only. p from the statistic with lower.tail = FALSE, log10 p stored; CI on the link scale; exp() columns for
  log / logit links.
- NB2 theta > 1e4: flag `l04.nb2.poisson_boundary`, SE/p/CI and contrasts withheld; GLMMadaptive's theta > 22000 stop
  becomes the same typed id; never switched to Poisson.
- L10: see mixed_struct.py docstring (fixed-only / conditional / marginal GH Q = 30, Q = 60 node check; identity link
  marginal = conditional exactly; plug-in intervals labelled; VPC Gaussian z'Gz/(sum + sigma2), latent logit pi^2/3,
  probit 1, cloglog pi^2/6, Poisson observation scale Nakagawa 2017; NB2/Gamma observation scale refused).
- L11: fixed-effect LRT on ML refits (REML specs refitted by ML, labelled); random comparisons with identical fixed
  parts: interior (correlation set to 0) ordinary chi-square; one scalar variance component on the boundary: 50:50
  chi-bar; more: parametric bootstrap (`pbkrtest::PBmodcomp`, B = 1000 default, seed, valid / failed counts); ordinary
  chi-square at the boundary refused. IC from the fitted objects (BIC_n named; GLMMadaptive reports n = groups).
- L12: Pearson / deviance residuals by family formula, dispersion = Pearson chi2 / (n - likelihood parameters), zeros
  observed vs expected (descriptive), simulated randomized-quantile residuals (lme4 engines, nsim 250, seed; counts and
  U stored), cluster-deletion refits of block 1 (failures listed), suggestions never applied.

## Per-requirement status

| Id | Status | Evidence (tests) | Notes |
|---|---|---|---|
| L01 | DONE | test_v160_mixed_builder.py (28), test_v160_mixed_gui.py, test_v160_mixed_lmm.py::test_L01_* | guided builder + editor + preview/design/rank/equation in the new "Structured Mixed Models" workspace and as an Analysis Builder spec; extra ids `l01.family.unsupported`, `l01.transform.domain`, `l01.terms.hierarchy`, `l01.design.rank_deficient` (not in the roster: integrator to register) |
| L02 | DONE (>= 3 grouping factors: structure supported, no dedicated oracle case) | test_v160_mixed_lmm.py PF113 nested/crossed REML/ML: OBJ, PAR vs numpy oracle, native lme4; singular on exact boundary | |
| L03 | DONE | PF113 slope_corr/indep/multi/two-groups; BLUP condVar vs oracle | |
| L04 | DONE (crossed Poisson Laplace: fitted, no MC recovery run) | test_v160_mixed_glmm.py QUAD + PAR (Poisson/NB2 RI offset Laplace+AGHQ, Poisson/NB2 RS AGHQ), offset-once, refusals | |
| L05 | PARTIAL / REFUSED-with-reason | Gamma AGHQ, binary probit/cloglog/logit RS, events/trials QUAD+PAR; ordinal clmm vs native only; separation refusal | Gamma Laplace REFUSED (`l05.gamma.laplace_unverified`, OWN-160-09; lme4 logLik -490.562 vs Laplace -492.723); binary AGHQ with slopes and ordinal AGQ with slopes refused (`l05.covariance.unsupported`); no numpy oracle for cumulative links |
| L09 | DONE (contrasts / simple slopes; JN not implemented) | test_v160_mixed_pred.py::test_L09_* (Satterthwaite df vs numpy oracle) | L09 is F in the roster; ids `l09.alias`, `l09.l2_varies_within` declared here (l2 check itself not implemented: F's D04 within/between) |
| L10 | DONE (parametric-bootstrap PI and GLMMadaptive marginal_coefs not implemented: full PI refused) | test_v160_mixed_pred.py (Gaussian algebra, Poisson lognormal mean, probit closed form, VPC Gaussian/crossed/latent/Poisson obs, refusals) | |
| L11 | PARTIAL (VERIFY) | test_v160_mixed_compare.py (LRT ML refits, chi-bar + MC Type I R = 2000: rejection 0.038, MCSE 0.0049; PB counts; refusals); KR vs native pbkrtest | profile and bootMer CIs not implemented |
| L12 | DONE | test_v160_mixed_glmm.py::test_L12_*, test_v160_mixed_pred.py::test_L12_* (influence vs independent refits, plot data) | |
| T01-T04 | DONE (with integrator items) | test_v160_mixed_teach.py (37), test_v160_mixed_educode.py (13) | see Teaching section |

## Files touched outside the new modules (merge risk)

- `src/statexplore/analysis/mixed.py`: `MixedSpec.structured` field (+ `model`, `from_model`, `engine` branch),
  `to_dict()` omits the field when None (inherited stored layouts unchanged), `FIT_FIELDS` / `FIELD_TEXT` +
  "structured", dispatch lines at the top of `validate` and `run`. Inherited tests run: test_mixed.py,
  test_mixed_families.py, test_w1_08_compare_mixed.py, test_a6_tch_mixed.py (34 passed) and the second batch below.
- New: analysis/model_builder.py, analysis/mixed_struct.py, analysis/mixed_struct_r.py, gui/pages/mixed_builder.py,
  extensions/ws_mixed.py, tests/test_v160_mixed_*.py, fixtures PF113_struct_lmm, PF114_glmm, PF118_pred_vpc.
- GUI: new sidebar page "Structured Mixed Models" after "Mixed & Longitudinal Models" (GUI_PAGES); the 19-section
  inventory pin (infra2) must include it. New Analysis Builder spec `mixed_structured`; NEW_KEYS `mixed_structured`;
  typed kind `mixed_structured` (schema 0.12).

## Proposed kit / ATA / PF checks

- PF113: OBJ/PAR/native for the 11 LMM cases + exact boundary; PF114: QUAD/PAR for the 13 GLMM cases, Gamma-Laplace
  refusal evidence; PF118: closed-form prediction / VPC / contrast checks; chi-bar MC calibration (R = 2000).
- ATA: no inherited table changed; the new kind needs its own adapter case (fixed-effects table numeric cells).
- Kit: route rows for the extra refusal ids (`l01.family.unsupported`, `l01.transform.domain`, `l01.terms.hierarchy`,
  `l01.design.rank_deficient`, `l05.gamma.laplace_unverified`).

## Open issues / owner decisions

- OWN-160-09 application: Gamma Laplace (L05.glmm.gamma.log.laplace) ships as a typed refusal with evidence (list it in
  the final record).
- Convergence-policy deviations from package defaults (above) — integrator to confirm (they are stopping rules, not a
  different optimizer).
- Not implemented (stay refused / absent, visible): parametric-bootstrap prediction intervals (L10), GLMMadaptive
  `marginal_coefs` (own quadrature used instead), profile / bootMer CIs (L11), Johnson-Neyman (L09), crossed GLMM MC
  recovery study (L04 crossed / L05 binary crossed are fitted but unverified beyond smoke).

## Teaching (T01-T04)

- T02 SIM14 random intercept / slope trajectories and covariance (`teaching_library/sim_mixed.py`): closed-form
  Var(y | t) = tau00 + 2 t tau01 + t^2 tau11 + sigma^2 and VPC(t) checked against PF127 native R at 1e-10, seed replay,
  draw-order reconstruction, MC means within 4.5 MCSE, boundaries (zero slope SD, correlation +/-1, one occasion, zero
  intercept SD, centred origin), refused controls, reset and cancel.
- T01 lessons `method.L02.json` (structured LMM) and `method.L04.json` (GLMM), four levels; numbers checked in native R.
- T03 worked examples ex.L02 (workspace surface) / ex.L04 (registry surface `mixed_structured`), 11 exercises with
  independent answer keys, 8 glossary terms, 6 references. PF127_mixed_teaching fixture (generator, seed, native R
  reference). Worked-example tier PAR rel 1e-4 (an initially intended 1e-5 was replaced BEFORE the app comparison after
  the reference run; disclosed in the PF127 README).
- T04 `export/edu_code_routes/mixed_struct.py`: route `mixed_structured` EXACT_EQUIVALENT for lmer (Satterthwaite / KR
  / z), glmer (Laplace, scalar AGHQ, probit, trials), glmer.nb, GLMMadaptive (Poisson RS, NB2, Gamma start), clmm -
  verified in a fresh `--vanilla` Rscript with difference 0 at 17 digits (12 cases); includes the convergence controls
  and the app's grouping columns. `mixed_struct_compare` NOT_AVAILABLE (full reproduction code). Predictions / VPC /
  diagnostics not in the concise code (listed as omitted).
- Integrator items: (1) inherited `test_v150_teach_examples.py::test_T06_dataset_generator_is_byte_pinned[ds.falls_wards|
  ds.pain_wards_long]` and `::test_T06_shipped_expected_equals_native_R_reference` look only in V15-PF14 (same as rel)
  - superseded-test disposition needed; (2) `teaching_library/render.py routes_for_result` needs a `mixed_structured`
  mapping for "Learn about this"; (3) `unsupported.advanced_multilevel.json` still says crossed effects / count GLMMs are
  unavailable - versioned update + read-time notice; (4) `simulate.py` hook block duplicates rel's identical block (keep
  one); manifest.json to regenerate at merge; (5) `writer.TESTED` lacks a GLMMadaptive version; (6) teaching route
  prefix `mixedstruct:` reserved for E.
- Fixed after the teaching report: the caterpillar plot used ggplot2's deprecated `geom_errorbarh` (an R warning
  downgraded results to WARNING); now `geom_linerange`.
