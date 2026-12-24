# v1.7.0 CFA/SEM foundation — API and extension points

Package `src/statexplore/analysis/sem/` (workstream infra). Workstreams B (CFA estimation/fit), C (paths, mediation,
bootstrap), D (reliability, invariance) and GUI (builder, diagram, syntax, results) extend it. Read this before adding
anything; every extension point below is a registry or list — no workstream needs to edit another's lines.

## 1. Data flow

```
syntax text ──parse()──► SemModel ──bind(ds)──► Binding ──preflight.run()──► Preflight
builder / diagram ──────►  (validated,           (names resolved,           (analysis N, groups,
                            hashed)              R name table,               patterns, blockers,
                                                 data identity)              case rows)
                                    engine.fit(session, ds, model)
                                        │ build_body(): lavaan R code (OUTPUT_BLOCKS)
                                        ▼ RSession.run(): data-load script + body, isolated worker request
                         AnalysisResult(kind="sem") with values["sem"] = result contract (sx-sem-result/1)
                                        │
                         SemSlot.record_fit() ──► fitted-state binding (model hash + data identity)
                         Project.sem (SemStore) ──► project format 5, meta "v170"
```

`engine.prepare(ds, model)` = bind + preflight without R (the builder's live preview).

## 2. Model definition (`model.py`)

* `Param(op, lhs, rhs="", value=None, label=None, start=None)` — op `=~`, `~`, `~~`, `~1` (rhs ""). `value`, `label`,
  `start` are tuples, one entry for all groups or one per group (`c(...)`). In `value`, `None` = NA (explicitly free);
  `value=None` = lavaan's default (free, or fixed by the scaling rule).
* `Defined(name, expr)` (`:=`), `Constraint(lhs, op, rhs)` (`==`, `<`, `>`): expressions over labels / defined names,
  numbers, `+ - * / ^ ( )` only (`parse_expr`; function calls refused).
* `SemOptions`: estimator (`ML`/`MLR`/`WLSMV`), missing (`listwise`/`fiml`), scaling (`marker`/`unit_variance`;
  `std_lv` property), group, group_levels (explicit order), group_equal, group_partial (`"A =~ a2"`, `"a1 ~ 1"`),
  ordered, treat_continuous (explicit continuous analysis of ordinal / binary / numeric-nominal variables; this listing
  is the user's acknowledgement), conf, seed, and cluster / weights / imputation (exist only to be refused).
* Names are USER names: observed = dataset variable `name` (immutable column name; a unique display name is resolved
  to it by `binding.resolve_names`); latent = the factor name typed. `meta` keeps `source_syntax` (the text exactly as
  typed), title, factor descriptions; it is not hashed.
* **Identity (single owner: `SemModel.model_hash()`)** = SHA-256 of `canonical_json()` (`fit_dict()`: schema
  `sx-sem-model/1`, params in order, defined, constraints, options). Parameter order is identity (marker = first
  indicator). `from_dict` refuses another schema, unknown fields and a stored `model_hash` that does not match.
* **Adding an option**: add a field with a default that reproduces the earlier behaviour. Do NOT add it to
  `BASE_OPTION_FIELDS` (a frozen literal): a non-base field is omitted from the canonical JSON while it equals its
  default, so every model saved before keeps its hash (and its fit stays current). Validate it in a structure check.

## 3. Syntax (`syntax.py`)

Allowlist documented in the module docstring (operators `=~ ~ ~~ ~1 := == < >`, modifiers number / NA / label /
`start()` / `c()`, chained with `*`, e.g. `NA*start(0.7)*l2*a2`). Back-quoted names for unusual dataset variables.
`parse(text, options, meta)` returns a validated model; `emit(model, name=, label=)` the canonical text
(`parse(emit(m)) == m`, `emit(parse(t))` is a fixed point); `syntax.edit(model, text)` keeps options/meta.
Refused with typed ids: thresholds `|`, `<~`, `~*~`, `<=`/`>=`, `label()`/`equal()`/any function, quoted strings,
R code (`<-`, `=`, `$`, braces, control characters), duplicates, latent interactions (`A:B`, `XWITH`, `A*B` with a
factor as "label") and observed products. Latent interactions raise `sem.model.latent_interaction` whose reason says
moderation is deferred and nothing (no reduced model) was fitted; `SemSlot.edit_syntax` keeps the previous model.

## 4. Binding (`binding.py`)

`bind(model, ds)` → `Binding(model, names, kinds, levels, level_labels, groups, group_labels, data_identity,
categorical)`; runs `DATASET_CHECKS`. `NameTable`: user name → R id (observed: dataset alias `v003`; factors
`sx_f<i>`; labels `sx_l<i>`; defined `sx_d<i>`), `from_r` reverses it, `kind` / `display` per name. R code and lavaan
never see user names; every R output is mapped back (`engine._params_parse`, `_rename_msg`).
**Data identity (single owner: `binding.data_identity(ds)`)** = `{identity_schema, content_id, view_id}` from
`core.identity` (values + metadata, derived variables, filters, holdout). Use it; do not invent another fingerprint.

## 5. Preflight (`preflight.py`)

`Preflight`: imported_n, after_filters_n, view_n, missing_group_n, analysis_n, rule, reasons (the step-by-step
"why N differs"), per_group (rows / analysis_n / complete), variables, patterns (top 25) + n_patterns, duplicates,
empty_categories, reverse_scored (derived `reverse` / `scale_score`, coding_direction), covariance (eigenvalues per
group), issues (`block` / `warn`), case_rows (1-based row numbers of the imported data — the privacy-safe case
identifier; never ID values) and case_groups. **Case-row digest (single owner: `preflight.rows_sha256`)**.
FIML rule: rows with at least one endogenous value, complete on exogenous observed predictors (fixed.x).
The engine refuses a fit if lavaan's analysed rows (`lavInspect(fit, "case.idx")`) differ from `case_rows`.

## 6. Engine and result contract (`engine.py`)

`fit(session, ds, model, title=None) -> (AnalysisResult, artifacts)`:
* model / dataset / preflight refusal → `Status.INVALID`, no R; `values["refusal"]`, `values["sem"]["state"] ==
  "refused"` (with the preflight when it ran);
* R error → `FAILED` (state `failed`); lavaan error → `FAILED` with `sem.engine.failed` (lavaan text, names mapped);
* otherwise `OK` / `WARNING` (R warnings, not converged, post-check failed) with state `fitted`.

`values["sem"]` (`SEM_RESULT_SCHEMA = "sx-sem-result/1"`): `state`, `model` (to_dict incl. meta + hash),
`model_hash`, `data_identity`, `binding`, `options`, `seed`, `preflight` (without row lists), `sample`
(`analysis_n`, `per_group`, `case_id_kind`, `case_rows`, `case_rows_sha256`, `engine_rows_sha256`, `nobs`), `engine`
(R, packages incl. lavaan from the worker, `lavaan`, `r_version`), `warnings`, `convergence` (`converged`,
`iterations`, `post_check`), `lavaan_options` (estimator, se, test, missing, std.lv, meanstructure, fixed.x,
parameterization, information, optim.method), `blocks` (per output block payload or `{"error": ...}`), `parameters`
(= `blocks.parameters`: lhs, op, rhs, group, group_label, label, free, user, exo, est, se, z, pvalue, ci_lower,
ci_upper, std_lv, std_all; system labels such as `.p2.` from group.equal are kept verbatim), `fit`
(= `blocks.fit_basic`), `lavaan_syntax_r`, `syntax`, optional `refusal`. `result.script` = data-load script + body:
exact replay in a fresh `Rscript --vanilla` with the app's R_LIBS (test_ENG_recorded_script_replays_exactly...).
New contract fields are additive; bump the schema to `/2` only when a field changes meaning.

## 7. Extension points — how to add …

**An estimator** (`estimators.py`): `register_estimator(Estimator(name, title, lavaan_estimator, continuous=,
ordered=, missing={"listwise": "listwise", ...}, extra_args=lambda m: {"se": '"robust.huber.white"'}))`. `check()`
refuses unsupported missing / ordered combinations; add stricter rules in `check` (subclass) or a structure check.
lavaan arguments are R literal text; `lavaan_args()` adds std.lv, ordered, group, group.label, group.equal,
group.partial. Bootstrap (C): add the option field, an estimator/extra arg or a block, and record seed, attempted /
failed / retained fits in the block payload.

**An output block** (`engine.register_block(OutputBlock(name, r_lines, parse, applies))`): `r_lines(ctx)` returns R
code run after a successful fit that assigns `sx_blocks[["<name>"]]` (wrap vectors in `I()`; numbers travel with 17
digits). It runs inside a tryCatch: a failure becomes `blocks[name] = {"error": ...}` and a result message, never a
silent omission. `parse(raw, ctx)` maps R ids back via `ctx.binding.names.from_r`. `ctx.model`, `ctx.binding`,
`ctx.preflight` are available. Examples for B: `fit_full` (fitMeasures robust/scaled variants), `modindices`
(exploratory only), `residuals`, `rsquare`, `std_solution`; C: `bootstrap`; D: `reliability` (semTools —
`OutputBlock(..., packages=("semTools",))`: loaded only when the block applies).

**A refusal** (`refusals.declare("sem.<area>.<what>", reason, alternative)` at import of the module that raises it),
then `raise SemRefused(rid, detail, **facts)`. Ids start with `sem.`; an undeclared id raises KeyError. Do NOT use
the v1.6.0 `extensions/ws_*.py REFUSALS` hook (it feeds the frozen v1.6.0 roster / capability register).

**A model check** — append `callable(model)` to `model.STRUCTURE_CHECKS` (no data) or `callable(model, ds)` to
`binding.DATASET_CHECKS`; raise `SemRefused`. **A preflight check** — add to `preflight.run` an `Issue(rid, "block" |
"warn", detail, facts)`; blockers stop the fit with the first blocker's id.

**A result view** — read `result.values["sem"]` (the contract), never re-derive from tables. For a table in the
standard results pane append `callable(contract) -> list[Table]` to `engine.TABLE_BUILDERS` (defaults: "Parameter
estimates", "Model fit", "Analysis sample"). Before showing estimates as current, ask the slot:
`state.result_current(result, project.sem, project.dataset)` / `SemSlot.status(ds)`; show stale results labelled
"previous result" with `SlotStatus.reasons`. Diagram/builder: build `Param`s directly or via `parse`, apply through
`SemSlot.set_model()` (validated first; a refusal leaves the old model), `SemSlot.undo()`, `SemSlot.copy()` for
compare copies.

**An R view** — the five existing R views take `result.script` (exact replay) and `export.edu_code_routes` for the
concise educational script (`EDU_CODE_ROUTES` hook). An educational SEM route must declare lavaan / semTools in
`export/edu_code_routes/writer.py TESTED`; `tests/test_v150_rcode_static.py::test_R05...` then needs the successor
edit that also reads `r/packages_v170_additions.lock.json` (as v1.6.0 did for GLMMadaptive). Generated R uses
`sx_` names only, from `NameTable`, and never includes user text except via `r_str` / `json.dumps` comments.

## 8. State and persistence (`state.py`, `core/project.py`)

`SemSlot(model, name)`: `set_model`, `edit_syntax`, `undo`, `copy`, `status(ds)` → `SlotStatus(state, reasons)`
(`unfitted` / `current` / `stale`), `record_fit(result, ds)` (only an OK/WARNING `fitted` result of exactly the current
model on the current data; failures return False and change nothing; another model's result raises
`sem.state.binding_mismatch`), `result_status(result, ds)`. `SemStore` (`Project.sem`): `add`, `get`,
`slot_of_result`, payload `sx-project-v170/1`. `export_guard(project, results)` is called by `exporters.export`: a
fitted SEM result that is not the current fit of an unchanged slot is refused (`sem.state.stale`).
Project format 5 (`PROJECT_VERSION_V170`) is written only when SEM slots exist (else 2/3/4 unchanged); older files
open; overwriting keeps `.v<old>-backup`; an unreadable v170 payload refuses the project (never stripped).

## 9. R library

`r/library_v170` (lavaan 0.7-4, pbivnorm 0.6.0, quadprog 1.5-8, semTools 0.5-10; lock
`r/packages_v170_additions.lock.json`). `locate.ADDITION_LIBRARIES` is the single list (worker R_LIBS, package-manager
inventory = core, build merge into `rlib/`). `STATEXPLORE_R_LIB_EXTRA` (os.pathsep list) replaces the whole list: a
suite-of-record runner for v1.7.0 must pass BOTH additions libraries.

## 10. Admissibility verdict (v170/cfa; read this before presenting estimates)

Every fitted contract has `values["sem"]["admissibility"]` (cfa.admissibility, POST_FIT hook):
* `interpretable` - the single boolean every presentation layer (narrative, explanations, exports, diagram, GUI
  header) must read: False when the fit did not converge, is not identified (df < 0 or singular information / no
  vcov), or is inadmissible (negative residual or latent variance, |factor correlation| >= 1, non-PD theta / psi,
  lavaan post-check failed), and also when the checks themselves could not be computed (fail closed).
* `reasons` - list of plain-language explanations (same as `explanations`); show them before any estimate.
* `checks` - [{check, ok, detail}] for the Admissibility table; `converged`, `identified`, `admissible` - the parts.
When `interpretable` is False: the status is WARNING, `result.messages[0]` starts with "NOT INTERPRETABLE", the
parameter table title carries "NOT INTERPRETABLE", and `fit_report.judgment` is None with a "Not interpretable"
`judgment_note`. Do not derive the verdict from `convergence.post_check` alone.
