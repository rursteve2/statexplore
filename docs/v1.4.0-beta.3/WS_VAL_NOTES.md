# Beta.3 workstream VAL — B2-VAL-O01 (fit budget inside a bootstrap draw), OD-B2-01 (scope confirmation)

Request: `Developer_Correction_Request.md` decisions 4 and 1. Branch `b3/val`, base c87f3f9. Synthetic data only.
Raw outputs: `E:\sx_b3_work\val\` (paths below are relative to it).

## B2-VAL-O01 — fit-budget exhaustion inside a bootstrap draw is PARTIAL, not FAILED

**Status: fixed pending verification.** Red on beta.2 (18 of 23 new tests fail; the 5 that pass are the controls that
must not change: true selection error still FAILED (mock + real R), cancel mid-draw still CANCELLED, refit refused
after a completed selection already PARTIAL at beta.2, R parse). Green on this branch.

Root cause (as observed in beta.2): `sx_val_boot` set the roster's `selection_ok` only after `sx_val_select` returned.
When the hard cap refused a fit during the selection (`sx_budget` condition), the draw became a `budget` draw but its
roster said `selection_ok = FALSE`; `verify_boot_roster` turned that into `[roster.selection] bootN: the selection did
not run on exactly the drawn rows`, `_call` refused to commit the chunk (counters → lower bound), and the run was
FAILED. Split parts never had the defect: their roster carries `selected` (selection completed) and `_split_check`
ignores `selection_ok` for a part whose selection never completed.

What changed:
- `src/statexplore/discovery/validate.py`
  - R `sx_val_boot`: roster gains `selected` (TRUE once `sx_val_select` returned — same meaning as for split parts).
    Draw results, rows, counters, statuses are unchanged; the budget draw keeps `status = budget`, empty selection,
    `estimate = NA`, `coef_status = not_fitted` (no fitted / selected / estimated claim).
  - `_boot_check`: passes each draw's returned status and the chunk's refused-fit count (`denied`) to the verifier.
  - `_call`: the committed attempt records `denied` (per-chunk refused fits; additive key in `execution.attempts`).
  - `replay_spec` / `reproduce_script`: the generated replay embeds the recorded counters of every committed chunk
    (`sx_rec_budget`: chunk, remaining allowance, used, denied), captures `sx_val_budget()` after each replayed chunk,
    and adds two named checks to `R_REPRO_CHECKS`:
    `fit budget: the replayed chunks stopped by the hard cap are exactly the recorded ones` and
    `fit budget: replayed fits within each chunk's recorded allowance (all of it where the cap stopped the chunk)`.
    (Exact `used` equality is required only for cap-stopped chunks, where it is structural — used = allowance — so
    optimizer-retry differences across machines in unstopped mixed-model chunks cannot create false failures.)
    Historical records keep their stored scripts (no `sx_rec_budget` → the block is skipped; scripts never rewritten).
- `src/statexplore/discovery/partition.py`
  - `verify_boot_roster(draws, roster, bs, statuses=None, denied=None)`: a roster with `selected` FALSE makes no
    selection claim only if the draw's status is `budget` AND the chunk's cap refused ≥ 1 fit. Fail-closed otherwise:
    budget draw with no refused fit → `roster.selection` "…the hard cap refused no fit"; fitted draw whose selection
    did not complete → `roster.selection`; any other interrupted selection (genuine error: status `failed`) keeps the
    beta.2 finding and FAILED outcome. Draw identity (rows / units / multiplicities, `roster.draw_mismatch`) is still
    verified for the interrupted draw. Without `statuses` / `selected` the beta.2 semantics are unchanged.
  - `verify_accounting` (+ `_verify_ledger_and_budget`, `_count`): for records with an execution ledger — a committed
    part's ledger status must equal its reported status (`accounting.status`), a run with a budget-stopped part is
    never COMPLETE (`accounting.status`), counters must be exact non-negative integers, `used ≤ cap`, refused fits
    exactly when a committed part was budget-stopped, `used` / `denied` = sum over committed chunks
    (`accounting.totals`, part `fit_budget`). Reuses existing check ids (no new `CHECKS` entry, so the stored
    `partition.checks` list is unchanged). Ledger rows without a `status` key are not compared (pre-existing synthetic
    test inputs; real ledgers always carry it).

Result on the beta.2 reproduction (`scripts\budget_mid_draw.py`, Gaussian, B = 4, chunk 1, cap 20):
beta.2 `FAILED … [roster.selection] boot2 …; counters a lower bound (15 counted)`
(`E:\sx_b2_work\val\budget_mid_draw_beta2.out`) → this branch `partial`, "fit budget reached: 20 of 20 …; 1 part(s)
stopped by the budget and 2 planned part(s) not run", draws `[(1, fitted), (2, budget)]` (`budget_mid_draw_b3_first.out`).

Semantics after the fix: committed draws kept; the interrupted draw is a committed `budget` draw (ledger `budget`,
counted in `attempted`, never in `successful` / selection counts / estimands); counters exact (`counters_known` TRUE,
`used = cap`, `denied ≥ 1`); `partition.roster_verified` TRUE and `partition_identity` set; the candidates the
interrupted selection fully evaluated stay in the audit trace (replayed and compared); the replay covers exactly the
committed chunks.

Tests (`tests/test_b3_val.py`):
- `test_b2_val_o01_verifier_budget_interrupted_selection_makes_no_claim_and_fails_closed_otherwise` (pure verifier)
- `test_b2_val_o01_budget_before_during_after_draw_boundaries[...]` (controlled session, 5 cases: boundary between
  chunks, mid-draw, first fit of a draw inside a chunk, chunk boundary with 2 draws/chunk, exact whole allowance →
  COMPLETE)
- `test_b2_val_o01_true_selection_error_inside_a_draw_still_fails` (controlled session)
- `test_b2_val_o01_cancel_mid_draw_is_cancelled_not_partial` (worker killed during the draw's chunk → CANCELLED,
  chunk uncommitted)
- `test_b2_val_o01_record_claiming_the_interrupted_draw_or_altering_counters_fails_verification[9 cases]`
  (draw / ledger relabelled fitted, both relabelled consistently, used / denied / per-chunk used altered, used > cap,
  malformed counter, claimed COMPLETE → named `accounting.status` / `accounting.totals`)
- real R (`-m r`): `test_b2_val_o01_mid_draw_selection_is_partial_with_exact_counters_and_replays` (Gaussian; cap
  lands inside draw 2's selection; Rscript replay all PASS incl. both new budget checks; archive tamper of
  `bootstrap_results.csv` / `execution_ledger.csv` relabelling the budget draw fitted → exit 1 with
  `bootstrap draws: status` / `execution ledger: status`), `test_b2_val_o01_refit_refused_after_a_completed_selection_is_partial`,
  `test_b2_val_o01_boundaries_inside_a_chunk_and_after_the_last_draw`,
  `test_b2_val_o01_genuine_selection_error_inside_a_draw_still_fails` (R fault injection: `sx_val_score` raises inside
  draw 2 only → FAILED with the beta.2 `[roster.selection]` reason, chunk uncommitted),
  `test_b2_val_o01_multinomial_mid_draw_partial_estimand_unavailable_and_replay`
- `test_b2_val_o01_generated_r_parses` (R `parse(file=)` of `R_VALIDATE` and a generated replay with the new block)
- `test_b2_val_o01_historical_records_unchanged_and_pass_the_ledger_and_budget_checks[4 fixtures]`

Raw outputs: red `red_beta2.out` (runner `red_b2.bat`, test copy in `red\`); green `green_py3.out` (non-R),
`green_r3.out` (R), final full file `FINAL_GREEN_b3_val.out` (27 passed, incl. all real-R tests).

## OD-B2-01 — multinomial category-specific bootstrap coefficient summaries stay unavailable

**Status: verified no change needed / owner-confirmed** (request decision 1). The documented beta.2 scope stands:
category-specific multinomial bootstrap coefficient summaries are explicitly UNAVAILABLE
(`amd.validation.estimand.multinomial_coefficients`); supported metrics, selection stability, exact historical records,
disclosures and non-vacuous replay are preserved; no new estimand; G21 outside v1.4. No code changed for it. Verified
after the B2-VAL-O01 change by the unchanged `tests/test_b2_val.py` (27 passed, `reg_b2_val_final.out`) and by the new
`test_b2_val_o01_multinomial_mid_draw_partial_estimand_unavailable_and_replay` (a budget-stopped multinomial run keeps
`coef_status = unavailable` for its fitted draw, `not_fitted` for the budget draw, estimand availability
`unavailable`, replay PASS).

## Regression runs (this branch)

All via `cmd.exe /c 'E:\sx_b3_work\t_val.bat <label> <file> [-k ...]'`, one at a time:
- `tests\test_b3_val.py` — 27 passed (`FINAL_GREEN_b3_val.out`)
- `tests\test_b2_val.py` — 27 passed (`reg_b2_val_final.out`, after the last change)
- `tests\test_a6_val.py tests\test_a7_valid.py` — 112 passed (`rerun_a6a7.out`). The first run had 1 failure in each
  (`test_ext_a4_21_failed_part_accounting`, `test_ext_a4_21_malformed_identities_refused_by_draw_roster_and_accounting_verifiers`):
  synthetic ledgers without a `status` key; fixed by comparing ledger status only when present (`reg_test_a6_val.out`,
  `reg_test_a7_valid.out`).
- `tests\test_v136.py` — full run 56 passed / 8 failed (`reg_test_v136.out`): `test_owner_summary_cases_sum01_to_sum07[7]`
  and `test_acceptance_runner_source_mode_writes_evidence_zip` replay a generated script over a stub setup without
  `sx_val_budget`; the capture is now guarded with `exists()` (the check still FAILs if counters were recorded but
  not replayed). Rerun `-k "owner_summary or acceptance_runner_source_mode"` 8 passed (`rerun_v136.out`); the other 56
  were green in the full run and the guard does not affect them.
- `tests\test_v135.py -k "budget or cancel"` — 7 passed (`reg_v135_budget.out`)
- `tests\test_pb_val.py` — 23 passed (`reg_pb_val.out`)
Not run (memory limits, one targeted file at a time): the rest of the suite, incl. other files that touch
`ValidationRunner` (test_a5_integration, test_a5_screen, test_b2_fix, test_b2_iso_validation, test_b2_stat_warnings,
test_pb_iso, test_v133, test_v134, test_v140a1) — the integrator's full run should cover them.

## Functions touched outside the obvious area (merge risk)

- `partition.verify_accounting` (now also ledger-status / fit-budget consistency) — runs inside
  `ValidationRunner.execute` for every AMD validation and in `partition.verify_record`.
- `validate.reproduce_script` / `R_REPRO_CHECKS` / `ValidationRunner.replay_spec` (new embedded block + 2 checks in
  every newly generated replay script) and `ValidationRunner._call` (`attempts[].denied`).
- R `sx_val_boot` in `R_VALIDATE` (roster `selected`).

## Suggested frozen-portable kit checks (integrator writes them)

1. Gaussian main-effects search (3 candidates), bootstrap validation B = 4, one draw per chunk; measure draw 1's and
   draw 2's fit cost on an uncapped run, then cap = cost1 + cost2 // 2 → status `partial`; draws `[fitted, budget]`;
   ledger `[fitted, budget, not_run, not_run]`; `fit_budget.used == cap`, `denied == 1`, `counters_known` TRUE;
   `partition_identity` set; no "Partition verification failed" / "lower bound" problem; export + Rscript replay exit 0
   with both `fit budget: …` checks PASS and "only its 2 committed part(s) of 4 planned were reproduced".
2. Same on a multinomial search (cap = cost1 + 1): `partial`, estimand availability `unavailable`, replay PASS.
3. Tamper the exported `bootstrap_results.csv` of (1), budget → fitted: replay exit 1 with `bootstrap draws: status`.
4. Cap = total uncapped cost → `complete`, `at_cap` TRUE, `denied` 0 (AUD135-05 regression guard).

## Open issues / notes

- Consistency (not changed, outside the item): a genuine error inside a SPLIT part's selection yields a `failed` part
  and a PARTIAL run (`_split_check` ignores `selection_ok` when `selected` is FALSE whatever the status), while inside
  a bootstrap draw it still fails the whole run (kept fail-closed as the request requires). Owner may want to align
  these in a later release.
- `partition.verify_record` (record re-verifier) is not called by the app when a project is opened; it is used by
  tests / acceptance. The new record checks therefore protect records when they are re-verified, and the export's
  replay protects archives. The exported `validation_manifest.json` `fit_budget` block is metadata not read by the
  replay (pre-existing); the replay checks the counters embedded in the script against the re-run.
