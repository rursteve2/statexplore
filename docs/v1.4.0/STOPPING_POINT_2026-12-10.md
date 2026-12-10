# v1.4.0 final delivery — stopping point 2026-12-10 (owner time box)

No build, no kit run, no full suite, no release at this point. Private work in progress only.

| Item | Branch / commit | State |
|---|---|---|
| B3-MAN-01 stale JN (R isolation) | f/iso c8e305f, merged into dev/final140 | Fixed; new tests 11/11 green, red 9/11 on exact Beta.3 (2 = positive controls). Existing test files NOT yet run. Notes WS_ISO_NOTES.md |
| B3-MAN-02 + §3 RRR prose, C23 Results line, Cramér V | f/interp 90be7d2 (WIP) | Partly done, NOT merged, untested |
| B3-MAN-03 PRED-NO-ROWS visible + §3 endpoint warning | f/studio 21523ea, merged into dev/final140 | Fixed; new tests 5/5 green, 5/5 red on Beta.3; regression partially run (4 files green, test_a5_viz/a4_viz/a6_viz/a7_pred/pb_d10 pending). Notes WS_STUDIO_NOTES.md |
| B3-MAN-04 replay identity + §3 v00xx labels | f/val 1bfd0e7 (WIP) | Root cause confirmed (validation_panel._done relabels draw coefficients; kit bypasses that route); fix written, UNTESTED, NOT merged. Notes WS_VAL_NOTES.md |

## Independent time-boxed read-only audit (fresh context, exact Beta.3 source) — findings to carry
- NEW real (class 4): discovery/validate.py coef_display (~2026-2030) and R twin sx_coef_display (~2906): greedy
  `^(v\d{3,})(.*)$` mislabels factor levels starting with a digit (v0051) -> raw alias in user-facing labels (same
  cause as the §3 v0031/v0041 observation; f/val WIP addresses it — verify).
- Class 2: the same functions split design names on ':' -> garbled labels for levels containing ':' (high);
  mixed.py:528 split does not protect `::` (latent); viz/predict.py:177 _canon ':' split (low-medium, check vs R
  sx_canon_names); builders.py:1393 "per unit" wording for ns/poly rows in Gaussian-vs-ordinal comparison (verify).
- Class 1: covstruct.py:203 exists("sx_budget_take") latent (now deterministic under f/iso isolation);
  validation_reproduce.R exists(sx_rec_budget/sx_PR/sx_ES/...) leak only if source()d into a dirty session ->
  explicit NULL init / rm at top (cheap); export/exporters.py:315 exists("sx_fit") in exported self-checks (low).
- Class 3: studio res_note false claim when no panel (fixed by f/studio); hidden-tooltip refusals in eda, mixed,
  survey, validation, screening, validation_panel, discovery (also reported by the studio workstream) -> P3 candidates
  or fixes, owner decision.

## Next steps to resume
1. Finish + test f/val (tests/test_f140_val.py: exact Beta.3 bundle red via Rscript and source(), GUI 16k B=1/B=5,
   families, adverse names, tamper, multinomial control, kit case through the real Validation panel); run validation
   test files (100k test alone).
2. Finish + test f/interp; merge.
3. Run existing test files for iso and studio changes; then integrator: __candidate__ -> none (stable metadata),
   kit SX-ACC-1.4.0-1 (+F1 checks, historical SXP in kit fixtures), docs/v1.4.0 manual + physical checklist.
4. Full pinned suite, ATA configured suite, build, frozen kit, provenance, privacy scan, independent audit, registers,
   release notes, private draft GitHub release. No public stable without Q1/Q2 GO + owner authorization.

## Regression on dev/final140 after the iso + studio merges (logs E:\sx_v140f_work\logs\reg_*.txt)
test_teaching 15 passed; test_pb_teach 64 passed; test_a7_pred 10 passed; test_pb_d10 9 passed; test_a6_viz 18 passed
(116/116, 0 failed). Still to run for these merges: test_a5_viz, test_a4_viz, test_a5_teach, test_b2_iso_coding,
test_b2_iso_validation, test_v136, test_v140a1, test_pb_val, discovery engine and export tests.

## Second short run (2026-12-10 ~16:52 ET)
- dev/final140: test_b2_iso_coding 13 passed; test_a5_teach 82 passed; test_a5_viz 28 passed (test_v140a1 cut by time box).
- f/interp WIP R tests (test_f140_interp.py -m r): 5 passed, 2 failed — both TEST-SETUP errors, not app defects:
  namespace/poly test uses poly() on a variable with too few unique points ("'degree' must be less than number of
  unique points"); mixed/GEE test gives GEE a random-effects structure (correctly refused, W0-D05). Fix the tests.
- f/val WIP on tests/test_b3_val.py: 21 passed, 6 FAILED — REAL regression of the WIP: the new fail-closed coefficient
  identity check rejects budget-capped / cancelled draws with no coefficients ("draw 1: n_coef None but 0 coefficient
  record(s)") so PARTIAL becomes failed (B2-VAL-O01 boundaries + cancel). The check must accept draws that never
  produced a fit (n_coef None, 0 records) and still reject mismatches. Logs E:\sx_v140f_work\logs\val_b3val.txt.
