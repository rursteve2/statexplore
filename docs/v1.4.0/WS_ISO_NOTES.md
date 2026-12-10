# v1.4.0 final — workstream ISO notes (B3-MAN-01)

Branch `f/iso` (base b2ddb94). Status at the integrator's time box: **fixed pending verification** — core fix and new
tests green on the candidate, RED on exact Beta.3 recorded; the existing-suite regression runs are NOT yet done (see
"Next steps").

## B3-MAN-01 — stale Johnson–Neyman interpretation across Teaching analyses

**Severity:** P2 (kept). A false inferential sentence (another model's JN interval, possibly from another project) in
the interpretation of a binary / categorical-moderator Teaching result, shown on screen and in docx/xlsx/PDF reports.

**Root cause (reproduced).** `worker.R` evaluates every `run` request in one persistent env `.sx_env` (only `sx_result`
is removed). `teaching.build()` ended with `jn = if (exists("sx_jn")) sx_jn else NULL`; `sx_jn` is created only by the
JN block (Gaussian, continuous x × continuous moderator). Any later Teaching request without that block found the
earlier `sx_jn` and its text went into the interpretation. The JN *table* did not leak (`sx_tabs <- list()` each run);
the raw R payload `values.jn` and the interpretation text did. Reproduction on Beta.3 code
(`E:\sx_v140f_work\iso\repro.py`, run with `iso\py_b3.bat`): b1_teach_a `y ~ x1*x2 + c + h` (JN −5.382..4.316) then
b2_iso_a and b2_iso_c `resp ~ g*x` — both binary reports contain "The slope is significant when the moderator is between
-5.382 and 4.316 (observed range -3.465 to 7.698)". After Beta.3's Gaussian request `.sx_env` held 60 request objects
(sx_jn, sx_fit, sx_d, sx_tabs, sx_slopes, sx_lv, …).

**Correction (files):**
- `src/statexplore/rbridge/worker.py`: `isolated_script()` + `RWorker.run(..., *, isolate=False)`. With `isolate=True`
  the script runs as `sx_result <- local({ tryCatch({ <script> }, finally = <close devices this request opened>);
  sx_result })` — a fresh child env of `.sx_env` (sees `dat`/helpers, no copy of `dat`), everything else discarded,
  also on error; graphics devices left open by the request are closed. RScriptError keeps the plain script. worker.R
  unchanged.
- `analysis/session.py`: analysis bodies run `isolate=True`; ensure_data read/prepare explicitly `isolate=False`.
  Recorded/exported script unchanged (plain load + body) = fresh-session semantics.
- `discovery/engine.py`: setup and batch scripts explicitly `isolate=False` (decision: pool workers are dedicated to
  one search execution and stopped in `finally`; batches intentionally use/update the setup's per-search state; nothing
  reaches the main session).
- `gui/pages/teaching.py`: flexplot probe `isolate=True`.
- `viz/render.py`, `viz/predict.py`: unchanged call (scripts are already a single `sx_result <- local({...})`
  expression; adding the kwarg would break the kit's `_Spy` worker in `acceptance/cases_a6.py`). Comment only.
- `analysis/teaching.py`: `sx_jn <- NULL` initialised in every script, result uses `jn = sx_jn`; eligibility factored
  into `slopes_applicable()` / `jn_applicable()` (identical conditions); `jn_ownership_problem()` fails the result
  closed (`[teaching.jn.not_applicable]` / `[teaching.jn.inconsistent]`) if a JN payload/table does not belong to the
  model; `stale_jn_disclosure()` read-time disclosure for stored records.
- `gui/result_view.py` (screen + PDF), `export/exporters.py` (`_summary_rows` xlsx, `write_docx`): show the disclosure
  next to the interpretation of a contaminated stored record. Records are never modified.

**Optional-output / leak-class inventory**

| Item | Where | Before | Now |
|---|---|---|---|
| `exists("sx_jn")` JN payload | analysis/teaching.py | leaked (defect) | `sx_jn <- NULL` init + isolation + Python ownership check |
| `sx_slopes`, `sx_focal`, `sx_held_txt` | teaching.py | set on every path | unchanged; isolated |
| `sx_lv` (default event label) | teaching.py | fixed in beta.2 (AUD-06) | isolated |
| JN / other tables | teaching.py `sx_tabs <- list()` | not leaked | unchanged |
| `exists("sx_budget_take", mode="function")` | analysis/covstruct.py (MIXED_R_HELPERS) | could find a hook left in `.sx_env` by an AMD validation chunk (cap reset to Inf by A5-D01 `finally`, so benign) | hook can only resolve within the same request; script text unchanged (would change mixed / discovery scripts) |
| `if (!exists("sx_disc_gee_family"))` | discovery/validate.py setup | always defined just before by setup_script | unchanged (val workstream file); isolated |
| `exists("sep_err", inherits = FALSE)` | analysis/multinom_rule.py | function-local | safe |
| `exists("sx_fit")` results check | export/exporters.py (exported script) | fresh process; only when fit expectations exist | unchanged (exported contract) |
| `get0("sx_skip_checksum")`, `.sx_direct_run` | export/exporters.py | deliberate user switch / launcher | unchanged |
| `exists("sx_rec_budget"/"sx_PR"/"sx_ES"/"sx_val_budget"/"sx_val_coef_unavailable")` | discovery/validate.py replay script | exported replay, fresh process | unchanged (MAN-04/val area) — reported |
| `sx_holdout_dat` | rbridge/codegen.py prepare | persists from a holdout project; only read by `holdout_evaluate`, which refuses when no holdout | unchanged (would change all load scripts) |
| `sx_ident_cache` | IDENTITY_R_HELPERS | intentionally persistent memo keyed by exact rows/values (`identical`) | unchanged |
| Free variables of persistent helpers | codetools audit (`iso\audit_helpers.py`) | only `sx_ident_cache` | — |
| Warnings | worker.R per request | not leaked | — |
| Plot files | uuid paths per request; render unlinks old file | not leaked | — |
| Open graphics devices after an error | any png()/svg() before a failure | left open | closed by the isolation wrapper |
| RNG state | every RNG-consuming script calls set.seed first (builders, robust, mixed, validation) | audited | — |
| `options(survey.lonely.psu)` | survey design lines | set explicitly on every survey request | — |
| Typed record / values | teaching_plot has no typed adapter; `values` holds only interpretation/held | text leaked | fixed |

**Tests** (`tests/test_f140_iso.py`, `tests/test_f140_iso_gui.py`):
- `test_b3_man_01_gaussian_then_binary_switch_reverse_and_cycles` — A→B→C switches, reverse order, repeats, cycles; JN vs
  NumPy/SciPy oracle (rel 1e-9, exact text); ineligible: no value/text/table/typed record/generated JN code.
- `test_b3_man_01_same_project_sequence_changed_values_and_coding` — same project, six ineligible kinds (binary,
  explicit event, Gaussian categorical moderator, categorical x, no moderator, binary continuous moderator) after an
  eligible JN; same-schema changed values get their own JN.
- `test_b3_man_01_r_error_mid_request_leaves_no_state` — injected error after JN + device open: no objects, no open
  device, next binary has no JN.
- `test_b3_man_01_cancel_mid_request_then_binary_has_no_jn` — real `AppState.cancel_r` mid-request (positive control;
  also passes on Beta.3 since the process is killed).
- `test_b3_man_01_no_request_state_survives_in_the_session` — Teaching, lm, EDA describe, k-fold validation leave
  exactly the ensure_data state.
- `test_b3_man_01_every_worker_call_site_declares_isolation` (AST guard), `test_b3_man_01_self_isolated_viz_scripts`.
- `test_b3_man_01_fresh_script_equals_session_and_save_open_export` — exported script run by Rscript in a fresh
  process equals session tables/values (JN only for A); save/open; docx/xlsx text.
- `test_b3_man_01_historical_beta3_contamination_is_disclosed_never_rewritten` — genuine Beta.3 projects
  `tests/fixtures/f140_iso/beta3_stale_jn.sxp` (sha256 929f525f…) and `beta3_teach_a.sxp` (377158c8…), made by
  `E:\sx_v140f_work\iso\make_hist.py` with PYTHONPATH=E:\sx_b3_fin\src; no private paths (scanned).
- `test_b3_man_01_ownership_check_refuses_a_foreign_jn_payload`.
- `test_b3_man_01_real_gui_teaching_gaussian_then_binary` — real MainWindow/AppState, real widgets, `draw_btn.click()`,
  real R thread pool; 2 cycles A→B→C.

**Evidence:** candidate GREEN: `t_iso.bat f1 tests\test_f140_iso.py` → 10 passed (34.6 s); `t_iso.bat g1 tests\test_f140_iso_gui.py` → 1 passed (8.9 s).
RED on exact Beta.3 code (PYTHONPATH=E:\sx_b3_fin\src, `iso\t_b3.bat`), raw output
`E:\sx_v140f_work\iso\red\red_beta3_raw.txt`: 9 failed / 2 passed. Failures are the defect itself: stale JN payload
(−5.382..4.316) on b2_iso_a; stale JN of the same-project Gaussian on the binary draw; failed request's objects survive;
request objects survive in the session; call sites not isolated; fresh script (`jn: None`) ≠ session (stale JN);
`stale_jn_disclosure` / `jn_applicable` absent (new API); real GUI shows the stale sentence. The 2 passes are expected:
the cancel test (positive control: killing the process clears state on Beta.3 too) and the self-isolated viz structure
check (those scripts were already `local({...})`). Independent numerical check: `jn_oracle` in the
test (NumPy OLS, SciPy t).

**Historical records.** Any Teaching result saved by Beta.3 or earlier after an eligible Gaussian JN draw in the same
R session (any project) can carry the stale sentence. Detection: interpretation contains a JN sentence but the result
has no "Johnson-Neyman interval" table (or its notes differ). Handling: record immutable; read-time disclosure on
screen/PDF/docx/xlsx; a valid historical JN (own table) is never flagged.

**Functions touched outside the obvious area (merge risk):** `RWorker.run` signature (keyword-only addition),
`RSession.run`/`ensure_data` (one kwarg each), `discovery/engine._PooledSession` (kwarg + comments),
`gui/result_view.build_html` (+5 lines), `export/exporters._summary_rows` and `write_docx` (+4 lines each),
`gui/pages/teaching._backend_changed` (kwarg).

**Proposed kit (frozen) checks:** B4.iso.jn_owner — Gaussian b1_teach_a JN then b2_iso_a/b2_iso_c binary in one worker:
`values.jn` null and no JN sentence; B4.iso.env_clean — `.sx_env` object list after a Teaching request equals the
ensure_data list; B4.iso.fresh_equal — exported teaching script (fresh Rscript) equals session payload.

## Next steps to resume
1. (done) RED on Beta.3 — see Evidence.
2. Existing suites one file at a time: test_teaching.py, test_pb_teach.py, test_a5_teach.py, test_b2_iso_coding.py,
   test_b2_iso_validation.py, test_a6_viz.py, test_a5_viz.py, test_v136.py, test_v140a1.py, test_pb_val.py,
   discovery engine tests (grep `_PooledSession`/`engine.run`), export tests.
3. Run the kit/ATA candidate pilot for teaching (ATA-215) after merge.
