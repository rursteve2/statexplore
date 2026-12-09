# Workstream KIT: v1.4.0-beta.3 acceptance kit SX-ACC-1.4.0b3-1 (case B3) and the beta.3 candidate label

Branch `b3/kit`, based on `dev/beta3` 2d83bdc (all merged Beta.3 corrections). In this workstream KIT owns the candidate
label and the kit contract version (exception to the common brief).

Case B3 runs the Beta.3 corrections inside the application that runs the kit. For a kit run that is the frozen
`StatExplore.exe --acceptance --only B3`. The integrator builds the executable and runs the kit on the portable; no
PyInstaller build was made here.

## Contract

`SX-ACC-1.4.0b3-1` keeps `SX-ACC-1.4.0b2-1` unchanged and adds case B3.

| Contract | Checks | Measurements | Made of |
|---|---:|---:|---|
| SX-ACC-1.4.0b3-1 | **330** | 12 | b2-1 unchanged + B3 (23 checks, no measurement) |
| SX-ACC-1.4.0b2-1 | 307 | 12 | b1-1 + B2 (31) |
| SX-ACC-1.4.0b1-1 | 276 | 12 | a7-1 + B1 (21 checks, 2 measurements) |
| SX-ACC-1.4.0a7-1 | 255 | 10 | a6-1 + A7 (23) |
| SX-ACC-1.4.0a6-1 | 232 | 10 | a5-1 + A6 (23) |

- Every b2-1 case, check id, measurement and pin is unchanged. The digest of the contract tables without B3 equals the
  b2-1 digest of the base commit 2d83bdc (`cf00e484…`); without B2 and B3 it equals the b1-1 digest (`71e10036…`), and
  through it the a7-1 / a6-1 / a5-1 digests are unchanged.
- B3 adds 12 generated synthetic fixtures (`b3_*.csv`, pinned in `GENERATED_FIXTURES`). `CASE_FIXTURES["B3"]` is empty
  and the ten official pinned fixtures are unchanged.
- B3 also uses two GENUINE beta.2 records embedded in the application (`acceptance/b3_data.py`, zlib + base64, the same
  technique as `a6_data.py`), re-verified by SHA-256 at every use. They are byte-identical to the source-suite fixtures
  (tested):
  - `tests/fixtures/b3_d03/beta2_multinomial_ill_scaled.sxp` (SHA-256 `32987487…`; a multinomial search under fit rules
    4 and its validation record, written by unmodified beta.2 code);
  - the `assoc_table_chisq_rxc` entry of `tests/fixtures/a3/ree01adb/ee01adb_assoc_records.json` (a schema 0.10 typed
    record + result; canonical JSON SHA-256 `cc713ce9…`).
- No inherited check was changed or versioned. The only inherited-code edit is the DISPLAY NAME of `A6.typed.round_trip`
  (see below); ids, expected values and the comparison are unchanged.

### A6.typed.round_trip description (C23 note 7)

`cases_a6.py` described the check as "a new typed record has schema 0.10" while it compares with `tr.TYPED_SCHEMA`
(0.11 since C23). The text is the check's display name (the `name` argument of `ctx.check`), not a frozen contract value:
the contract freezes ids only ("Display names may change"). It now reads "has the current typed schema (0.10 at alpha.6;
0.11 since beta.3, C23)". The kit README's A6 row was reworded the same way.

## Case B3 checks (23)

Kinds: app+R = the application with real R; script-R = a script exported by the application run in a fresh Rscript;
app = application logic without R. "Fresh R" is a separate `Rscript --vanilla` of the R that ships with the build (the
packaged R library), not the application's worker.

| Check id | What | Oracle | Tolerance | Covers |
|---|---|---|---|---|
| `B3.fixtures` | the 12 generated synthetic files equal their pins | `GENERATED_FIXTURES` | exact SHA-256 | — |
| `B3.c23.stdres_rxc` | 3 x 4 `[[12,5,9,4],[7,11,6,10],[3,8,14,6]]`: table "Adjusted standardized residuals (Pearson)" appended after the four existing tables; values; note names the quantity, the R call and "NOT the ordinary Pearson residuals" | fresh R `chisq.test(m, correct = FALSE)$stdres`; closed form (O-E)/sqrt(E(1-r/n)(1-c/n)) in Python; fresh R `$residuals` = own (O-E)/sqrt(E) and differ by > 1e-3 | R rel 1e-12 (abs 1e-14); closed form rel 1e-10 (abs 1e-12) | C23 |
| `B3.c23.stdres_2x2_tests` | 2 x 2 `[[30,70],[15,85]]` under chisq / chisq_yates / fisher / fisher_mc: identical residuals; R's own `$stdres` equal with and without the continuity correction; zero-cell 2 x 2 `[[0,20],[6,14]]` | fresh R, closed form | as above; identical across requests | C23 (Yates / fisher_mc invariance) |
| `B3.c23.orientation` | renamed categories (sort order differs) give the permuted matrix in the shown order; swapped roles give the transposed matrix; typed record rows / columns / values = the table | the base 3 x 4 result | rel 1e-13 | C23 orientation |
| `B3.c23.zero_margin` | a row category occurring only with a missing partner is omitted (n = 12), every shown residual finite; positive control: fresh R on the unreduced table gives NaN for the empty row | fresh R on the complete-case table | rel 1e-12 | C23 zero margin |
| `B3.c23.typed` | new record: schema 0.11-provisional, `adjusted_residuals.status = recorded`, values / rows / columns = the table; real save / reopen reads back "stored" and equal; an edited value ("differs") and a 0.10 label ("no reader for them") refused; Results text states the residuals and the largest one | the result's own table | exact | C23 typed record 0.11 |
| `B3.c23.historical_not_recorded` | the genuine beta.2 0.10 record reads as stored: no residual table, block absent from the stored record, read as `not_recorded` / values None / the stated reason, every other fact equal, report says "not recorded"; a forged 0.10 residual claim refused | the embedded beta.2 bytes | exact | C23 historical not_recorded |
| `B3.c23.replay` | R export bundle of the 3 x 4 result (with data) run in a fresh Rscript: exit 0, the replayed residual table = stored; the exported typed record carries the same values | the stored result | rel 1e-12 | C23 export replay |
| `B3.d03.ill_scaled_mle` | multinom_reg on cost (mean 5000, SD 100) + rate (SD 0.01), n = 300: every coefficient, SE, deviance; converged (table), rule 2, decrement ≤ 1e-6; no flag | independent Newton-Raphson in NumPy written in the case (centred / scaled columns, decrement < 1e-12, back-transformed; not nnet, not the app) | PF024 atol 2e-6 + rtol 2e-4 AND ≤ 1e-6 SE; SE rel 1e-6; deviance abs 1e-7 | D03 ill-scaled MLE |
| `B3.d03.ratio_1e8` | u (SD 1e4) + w (SD 1e-4): not refused (status ok or warning; at this ratio the inherited `SE > 50` separation heuristic warns, see D03 open observations), same comparisons | same oracle | same | D03 ratio 1e8 not refused |
| `B3.d03.type2_k4` | K = 4, reference = last (d), x (mean 5e4, SD 1e3) × 3-level g: every (category vs d, term) coefficient; Type II LR of x, g, x:g; df 3 / 6 / 6 | same oracle; reduced models fitted by the oracle (relatives excluded, car::Anova definition) | ≤ 1e-6 SE and PF024; SE rel 1e-6; LR abs 1e-6 | D03 Type II |
| `B3.d03.not_at_mle_flagged` | identifier `multinom.fit.not_at_mle` and `sx_mn_tol <- 1e-6` in the build's R text; the C42 registry limitation names the identifier; a fault-injected fit (Newton stage disabled in-process, restored in `finally`) is flagged ("did not converge to the maximum likelihood … Newton decrement"), status warning, converged FALSE in the table, stored diagnostics and typed record, decrement > 1e-6 | the rule's own decrement | exact | D03 flag identifier (frozen-feasible version of the source flag control) |
| `B3.d03.history_search` | the genuine beta.2 search (multinomial, fit rules 4, 7 rows): compatibility names "fit rules 4" and "multinomial fitting rule", `cache_from` reuses nothing, the audit record states fit rules 4 / historical old rules, rows unchanged (cost + rate + z below its nested cost + rate, as recorded) | embedded beta.2 project | exact | D03 history |
| `B3.d03.history_candidate_replay` | regenerated candidate script of row cost + rate: under its original rule (rule 1, `fit-rules-4`) fresh R prints "Reproduced within tolerance"; under rule 2 it fails with "logLik differs from the app" (control) | the stored row | the script's own tolerances | D03 history replay |
| `B3.d03.history_validation_replay` | the beta.2 validation record exported and replayed by its STORED script (rule-1 refits, no `sx_multinom`): exit 0, zero FAIL; record unchanged | the stored record | the script's own checks | D03 history replay |
| `B3.d03.family_scope` | FIT_RULES = R text = 5; only multinomial changes between rules 4 and 5; engine identity equal for gaussian, different for multinomial; a REAL Gaussian search recorded under rules 4 has no compatibility note and its rows are reused by a new rules-5 search | — | exact | D03 family scope |
| `B3.val.mid_draw_partial` | Gaussian main-effects search (3 candidates), bootstrap B = 4, one draw per chunk; cap = draw 1's measured cost + half of draw 2's: status partial; used = cap, denied 1, counters known, exhausted; draws [fitted, budget], ledger [fitted, budget, not_run, not_run]; the budget draw claims nothing; roster verified, partition identity set; `verify_record` no finding; stability attempted 2 / successful 1; draw 2 stopped inside its selection | an uncapped run (measured costs) | exact counters | VAL-O01 budget mid-draw |
| `B3.val.mid_draw_replay` | export + fresh Rscript replay: exit 0, zero FAIL, "only its 2 committed part(s) of 4 planned were reproduced", both `fit budget:` checks, replay scope and `bootstrap draws: status` PASS | the replay's own checks | — | VAL-O01 Rscript replay PASS |
| `B3.val.tamper_fails` | `bootstrap_results.csv` / `execution_ledger.csv` with the budget draw relabelled fitted: exit 1 with `bootstrap draws: status` / `execution ledger: status` FAIL | — | exit code + named check | VAL-O01 tamper |
| `B3.val.multinomial_partial` | multinomial search, B = 3, cap = draw 1's cost + 1: the same partial facts; fitted draw `coef_status` unavailable, estimand availability unavailable; replay exit 0, zero FAIL | an uncapped run | exact | VAL-O01 multinomial variant (with OD-B2-01) |
| `B3.val.cap_total_complete` | cap = the whole measured cost: complete, at_cap, denied 0, used = cap, the uncapped selections | the uncapped run | exact | VAL-O01 / AUD135-05 guard |
| `B3.iso01.positive_saves` | real main window, real Welch result in A, View Code (real modal exec): Save reproducibility bundle (folder dialog, data consent Yes) writes `analysis.R` and `analysis_data.csv`; Save as .R writes `analysis.R` | — | exact | B3-ISO-01 positive control |
| `B3.iso01.switch_refused` | a real background import of B (held by the barrier, released at the named step): released while the code window is open / inside its folder dialog / inside its .R save dialog: B is open, nothing written, "Nothing was saved: another project was opened" | — | exact | B3-ISO-01 |

Every group is guarded (`_guarded`): a step that raises records its undeclared checks as FAIL with the reason; each D03
check is its own guarded step. The ISO window uses the B2 harness (`_with_window`): an unexpected dialog or an
unhandled slot exception fails every check of that window.

## Not in the kit (source-suite coverage), with reasons

| Item | Why not frozen | Covered by |
|---|---|---|
| ISO S-08, S-11, S-12, S-13 | They are beta.2 fixes that were code-review only and now have deterministic GUI tests; replaying them frozen would need the Studio drawing (S-08, R scatter), the Mixed preset form (S-11), the R Console and a captured `run_r` completion (S-13), adding several minutes for unchanged code. B3 replays the new finding B3-ISO-01 with the same harness. | `tests/test_b3_iso.py` (red on beta.1, green on beta.2 and beta.3) |
| EVID: reconciler rejects a summary-only subtest run; AUD23-03 original probe | Both are developer tools (`tools/ata_junit_reconcile.py`, `tools/run_aud23_03.py`) that are not part of the application, so the frozen executable cannot run them. The AUD23-03 probe is about the source ZIP, not the executable. | `tests/test_b3_evid.py`; the integrator reruns `tools/run_aud23_03.py` on the final source ZIP |
| D03: Model Comparison / Discovery rows / new validation refits under rule 2; probability table | Same rule as the ordinary fit (B3 covers the fit, Type II and the history); kept short. | `tests/test_b3_d03.py`, `tests/test_b2_stat_multinom.py` |
| VAL: genuine selection error inside a draw still FAILED; cancel mid-draw CANCELLED | Needs R fault injection into the validation setup / a killed worker. | `tests/test_b3_val.py` |

## Candidate label

`src/statexplore/__init__.py`: `__candidate__ = "beta.3"` (`__version__` stays "1.4.0"; `packaging/build.py` writes it
into `_build.json` as before). Successor-style pins:

- New `tests/test_b3_kit.py::test_candidate_version_is_1_4_0_candidate_beta_3` pins 1.4.0 / beta.3.
- `test_b2_kit.py::test_candidate_version_is_1_4_0_candidate_beta_2` keeps its build-wiring assertions and accepts
  beta.2 or its successor beta.3.
- `test_pb_acceptance.py::test_candidate_version_is_beta_1` accepts ("1.4.0", "beta.3") in its tuple.

## Files

| File | Change |
|---|---|
| `src/statexplore/acceptance/cases_b3.py` | New: case B3, fixture generators, oracles |
| `src/statexplore/acceptance/b3_data.py` | New: the two embedded genuine beta.2 records (generator: scratch `scr\mk_b3_data.py`) |
| `src/statexplore/acceptance/contract.py` | Version b3-1, B3 inventory, 12 B3 generated pins, case order, docstring |
| `src/statexplore/acceptance/cases.py` | Registers B3 |
| `src/statexplore/acceptance/cases_a6.py` | Display name of `A6.typed.round_trip` only |
| `src/statexplore/__init__.py` | `__candidate__ = "beta.3"` |
| `packaging/acceptance_kit/README.md`, `Run_Acceptance.cmd`, `Run_Acceptance.ps1` | Name the 1.4.0 / beta.3 candidate and the b3-1 contract; B3 row; A6 wording |
| `tests/test_b3_kit.py` | New (10 nodes) |
| `tests/test_b2_kit.py`, `test_pb_acceptance.py`, `test_a5_acceptance.py`, `test_a6_ata.py`, `test_a7_acceptance.py`, `test_v140a1.py` | B3 excluded from the inherited digests / counts (330 total), version / text tuples extended; every earlier assertion kept |

## Tests and evidence (scratch `E:\sx_b3_work\kit\`)

`tests/test_b3_kit.py` (10): candidate 1.4.0 / beta.3; b3-1 identity (b2-1 digest at 2d83bdc, b1-1 / a7-1 / a5-1
chain, 330 / 23 / 12, B3 ids new, empty run fails); inventory = case source, generated fixtures = pins with their
designed properties (table counts, missing partners, scales, ratio 1e8, K = 4, B = A + 100); embedded records = the
source-suite fixtures and a changed embedding is refused; the case's oracles equal the source suite's references
(`test_b3_c23.adjusted`, `b3_d03_ref.mle`: B / SE rel 1e-9); kit texts; red pin; the case passes on this tree; two
monkeypatch red controls that fail exactly their check (B3-ISO-01 guard removed → `B3.iso01.switch_refused`; Newton
stage removed → `B3.d03.ill_scaled_mle`).

| Command | Result |
|---|---|
| `t_kit.bat b3kit tests\test_b3_kit.py -p no:randomly` | 10 passed, 42 s (`t_b3_kit.out`) |
| `t_kit.bat b2kit tests\test_b2_kit.py -p no:randomly` | 9 passed (`t_b2_kit.out`) |
| `t_kit.bat old tests\test_a7_acceptance.py tests\test_a6_ata.py tests\test_pb_acceptance.py tests\test_a5_acceptance.py -p no:randomly` | 46 passed, 1 skipped (portable not set) (`t_kit_old.out`) |
| `t_kit.bat v140 tests\test_v140a1.py -k aud136` | 57 passed (`t_v140a1.out`) |
| `t_kit.bat v136 tests\test_v136.py -k acceptance` | 2 passed (`t_v136.out`) |
| `acc_b3.bat --only B3` (`python -m statexplore --acceptance --fixtures E:\sx_a5_work\ata\kitfx --out …\acc`) | PASS 23 / 23, 27 s, exit 0 (`acc_b3_only.out`, `acc\StatExplore_v1.4.0_Acceptance_Results_20261209_155739_046.zip`) |
| `acc_b3.bat --only B2,B3 --quick` | PASS 54 / 54 (B2 50 s, B3 25 s), exit 0 (`acc_b2b3.out`, `…_155811_656.zip`) |

**Red on beta.2.** `redb3.bat` loads the identical `cases_b3.py` / `b3_data.py` (SHA-256 printed in the output) into the
beta.2 tree's `statexplore.acceptance` with `PYTHONPATH=E:\sx_b2_bld\src` (8f8621a; first output line
`statexplore from E:\sx_b2_bld\src\statexplore 1.4.0 beta.2`), the B3 pins added to its contract table, step timeout 12 s,
no bytecode written. Output `red\red_b3_beta2.out`: **19 FAIL, 4 PASS**.

- PASS (unchanged behaviour, as designed): `B3.fixtures`, `B3.d03.history_validation_replay` (history replays on beta.2
  too: a regression guard), `B3.val.cap_total_complete` (AUD135-05 guard), `B3.iso01.positive_saves` (control).
- C23 (7): beta.2 has no residual table (the first lookup stops the group: "StopIteration").
- D03: ill-scaled and K = 4 outside PF024 / 1e-6 SE, SE and Type II off; ratio 1e8 refused as "information matrix is
  singular"; history search has no compatibility note, its rows would be reused and the audit has no old-rules flag;
  flag / family scope / candidate replay: the API does not exist (`multinom_rule`, `family_rules`, `fit_rules=`).
- VAL: FAILED instead of PARTIAL with lower-bound counters (Gaussian and multinomial); the replay has no budget checks;
  the tampered archives replay with exit 0 / PASS.
- ISO-01: no refusal (the save dialogs open after the switch; no "Nothing was saved" note).

Helper scripts: `scr\runb3.py` (runs B3 or selected steps), `scr\redb3.py` + `redb3.bat`, `scr\fx.py` (pins),
`scr\dig.py` (contract digests vs 2d83bdc), `scr\mk_b3_data.py`, `acc_b3.bat`.

## Status

| Item | Status | Rationale |
|---|---|---|
| Case B3 / SX-ACC-1.4.0b3-1 | fixed pending verification | Green from source through the real runner; red on beta.2. The frozen run is the integrator's. |
| Candidate label beta.3 | fixed pending verification | Pinned by the successor test; earlier pins kept meaningful. |
| A6.typed.round_trip wording | fixed pending verification | Display name only; id and comparison unchanged. |
| ISO S-items, EVID checks in the kit | coverage gap (source-suite coverage) | See "Not in the kit". |

## Functions touched outside this workstream's obvious area

None in application code. `cases_a6.py` changes only a display string.

## For the integrator

- `tools/make_acceptance_kit.py` needs exactly one `docs/*/manual_acceptance_v1.4.0.md`. Today that is the beta.2 guide
  (`docs/v1.4.0-beta.2/manual_acceptance_v1.4.0.md`, "candidate beta.2", contract b2-1 / 307). A beta.3 guide is not
  written here; when one is added, the beta.2 one must be renamed or the kit builder refuses (two matches).
- Frozen run: `StatExplore.exe --acceptance --only B3` (about half a minute here) and the full kit. B3 needs no kit
  fixture; it uses the packaged R (fresh Rscript with the packaged library: `jsonlite`, `nnet`, `car`).
- PyInstaller must collect `statexplore.acceptance.cases_b3` and `b3_data` (imported statically from `cases.py` /
  inside `cases_b3`, like `a6_data`).
- README / release notes / registers still name beta.2 (not edited here, integrator-owned).
