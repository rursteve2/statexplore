# v1.8.0 meta-analysis: interface for the page, plots, teaching and exports

Package `src/statexplore/analysis/meta/`. Methods and rules: [SPEC_v1.8.0.md](SPEC_v1.8.0.md). Do not recalculate statistics
outside this package: read the contract.

## Flow

`Synthesis` (model.py, immutable, hashed) → `check.run(ds, syn)` → `Check` (rows, findings, eligibility; no R, fast; use it for the
live preview) → `engine.fit(session, ds, syn)` → `(AnalysisResult(kind="meta_analysis"), {})` with the contract in
`result.values["meta"]`. For a background run pass `analysis.sem.engine.snapshot(ds)`, as the CFA / SEM page does.
Saved syntheses: `project.meta` (`state.MetaStore` of `MetaSlot`): `set`, `undo`, `copy`, `status(ds)`, `record_fit(result, ds)`;
`state.result_status(result, store, ds)`; `state.export_guard(project, results)`.

## Synthesis

- `kind` binary | continuous | generic; `measure` RR OR RD | MD SMD | GEN; `columns`: role → dataset variable name. Roles:
  `study` (required); `event_t total_t event_c total_c`; `mean_t sd_t n_t mean_c sd_c n_c`; `yi` with `se`, `vi` or `ci_low ci_high`;
  optional `cohort report arm_t arm_c outcome time design adjustment moderator note risk_of_bias`. `required_roles()` lists the needed ones.
- `totals_are_nonevents`, `swap_arms`, `direction_confirmed` (must be True to run), `rows_are_studies`.
- Published effects: `scale` difference | log_ratio | ratio; `uncertainty` se | variance | ci (a SE or variance of a ratio is on the log
  scale); `ci_level`, `ci_normal_confirmed`, `ci_decimals`; `generic_mean_difference` (declared; needed for Egger).
- **Arm names:** `question["intervention"]` and `question["comparator"]` name the analysed arms, T and C **after** `swap_arms`, like `cells` in the
  contract. `swap_arms` only says that the `_t` columns of the file hold the comparator; no part of the program exchanges the names.
- Decisions: `decisions` (`Decision(row, "exclude", reason, post_hoc, label)`; always pass the study label, also as `labels` of an
  `ExclusionSet`, so that a changed table is noticed), `design_classes` (text → independent | adjusted | cluster_unadjusted
  | paired), `reports_independent`, `time_reason`, `adjustment_reason` (texts; empty = not confirmed), `sparse` pause | add_half,
  `zero_variance_excluded`.
- Analysis: `model` random | common | mh; `test` adhoc | knha | z; `level`; `moderator_type` none | subgroup | continuous,
  `moderator_reference`, `moderator_center`; `sensitivities` ⊂ DL knha z common; `exclusion_sets` (`ExclusionSet(name, rows, reason, post_hoc)`);
  `leave_one_out`, `leave_one_out_confirmed` (above 100 studies); `egger`.
- `question` (population, intervention, comparator, outcome, design, time_window, unit, better = lower | higher): part of the hash, so a changed question makes a result
  out of date. `notes`: saved, not hashed.
- Change with `syn.with_(...)` (validates). `MetaRefused` has `rid`, `reason`, `alternative`, `detail`, `text()`.

## Check

`rows`: `row` (1-based imported row), `label`, `ids`, `raw`, `cells` (after direction), `state` included | excluded | held | not contributing,
`reason`, `yi`, `vi`, `se` (analysis scale; log for ratios), `corrected`, `off_center`, `se_range`, `moderator`. `issues`: `rid`, `level` block | note, `rows`,
`detail`, `text()`. `blocked`, `k`, `counts`, `moderator` (`groups`, `group_k`, `needed`, `test`, `withheld`), `egger_withheld`.

## Contract `sx-meta-result/1`

- `state`: fitted | single (one study, not pooled) | refused (R not started) | withheld (R ran, no usable result). Estimates exist only for
  fitted and single. `refusal` for the last two.
- `studies`: all rows with `yi vi se low high` (analysis scale), `shown low_shown high_shown` (reported scale), `weight` (0–1), `weight_raw`, `state`,
  `reason`, `cells`, `corrected`. `ratio`, `null` (1 or 0), `level`, `counts`, `issues`, `input_digest`, `model_hash`, `data_identity`.
- `main`: `estimate se_used low high` (analysis scale), `*_shown`, `stat p log10p` (lists), `df`, `tau2 tau se_tau2 Q Q_df Q_p I2 H factor floor_used`
  (None for Mantel-Haenszel), `study_notes`. `prediction`: `low high df *_shown` or `withheld`.
- Every random-effects fit without moderators from 5 studies has its own `prediction` (or None).
- `compare`: list of `{id, name, reason, rows, extra, fit}`; ids DL knha z common uncorrected mh mh_double_all set1...
- `leave_one_out`: `{fits: [{row, label, fit}]}`, `withheld`, or None. `groups`: `{group, k, rows, fit}` where `fit` may be `{single: row}`.
- `regression`: coefficient lists `b se lb ub stat p`, `df`, `tau2`, `omnibus {stat df1 df2 p}`, `vcov` (matrix as rows, already with the interval factor); first coefficient = intercept, then the groups
  in the order of `moderator.groups[1:]`, or the slope. `egger`: lists for intercept and slope.
- **Every fit is either numbers or `{withheld: {id, reason, detail, alternative}}`.** A `*_shown` value of None with a finite estimate means the ratio
  cannot be written as a number: say "too large / too small to show", never 0 or infinity.
- `report.tables(c)` and `report.warnings_of(c)` give the standard tables and warnings.
