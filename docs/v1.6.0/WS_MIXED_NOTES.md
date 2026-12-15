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
