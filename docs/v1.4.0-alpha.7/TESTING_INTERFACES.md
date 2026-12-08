# StatExplore 1.4.0-alpha.7 — testing interfaces (ATA adapter 0.7.0, acceptance kit SX-ACC-1.4.0a7-1)

Supersedes `docs/v1.4.0-alpha.6/TESTING_INTERFACES.md` for the adapter and the kit. Details and runs:
`docs/v1.4.0-alpha.7/WS_K_NOTES.md`, `qa/ata_adapter/README.md` (0.7.0 section).

## 1. ATA adapter 0.7.0 (qa/ata_adapter, ATA-CONTRACT-1.7.0, candidate lock 1.4.0-alpha.7)

- **Runtime rules.** `ACCEPTED_ALPHA2_PORTABLE` (default, unchanged), `CANDIDATE_INVENTORY_1.4.0-alpha.6` (kept for
  0.6.0 replays) and `CANDIDATE_INVENTORY_1.4.0-alpha.7` (`--candidate-runtime`): no R package was added in alpha.7; the
  alpha.7 inventory is the alpha.6 content under the alpha.7 candidate identity (pin in `controller/runtime.py`).
- **Cases** (37): ATA-CONTRACT-1.6.0 unchanged (33 cases) + ATA-210 Studio save / favourites / reopen without refit and
  the metadata-only prompt (EXT-A6-01, decision 8; A1 8 checks, A3 19 page checks through real clicks / keys), ATA-211
  genuine ATA-108 band withheld and edited bounds refused (EXT-A3-03; 12), ATA-212 the 8 partition adverse controls +
  independent manifest check (EXT-A4-21; 14), ATA-213 fresh robust HC3 band vs exact rational arithmetic (7).
- **Expected application version:** `1.4.0-alpha.7` (candidate source and frozen runs); 0.6.0 archives keep
  `1.4.0-alpha.6` and replay with `--legacy`.

```
rem candidate-source pilot (from qa\ata_adapter; <in> = the three Alpha.2 archives, <cand> = an extracted candidate portable)
python -X utf8 controller\adapter.py --source <in>\statexplore-1.4.0-alpha.2-source.zip --portable <in>\StatExplore-1.4.0-alpha.2-portable.zip ^
  --fixtures <in>\StatExplore_Permanent_Fixtures_v0.16.0.zip --rscript <cand>\R\bin\x64\Rscript.exe --rlib <cand>\rlib ^
  --out <out> --candidate-src <tree>\src --candidate-runtime --gui --gui-offscreen
rem frozen QA pilot: the same with --worker-exe <cand>\StatExplore.exe --worker-sha <SHA-256> --worker-tree QA_BUILD_SHA256SUMS.txt
rem (no --candidate-src, no --gui-offscreen); or the owner kit: python launcher\build_kit.py --qa-dir <cand> --out <kitout>
python -X utf8 controller\review.py <ATA_Pilot_*.zip> <in>\StatExplore_Permanent_Fixtures_v0.16.0.zip [--worker-sha S --worker-tree-sha T] [--legacy]
```

Adapter suite: `python -X utf8 -m unittest discover -s tests` from `qa\ata_adapter` (new `tests/test_x17.py`; environment
variables as in `test_x16.py` plus `ATA_X17_GUI=1` for the A3 route).

## 2. Acceptance kit (src/statexplore/acceptance, contract SX-ACC-1.4.0a7-1)

`StatExplore.exe --acceptance` (or the kit launcher `Run_Acceptance.ps1 <StatExplore.exe>`): 255 mandatory checks + 10
measurements = the 232 checks and 10 measurements of `SX-ACC-1.4.0a6-1` unchanged + case A7 (23 checks). Case A7 covers,
each with a positive and a negative side: EXT-A6-01 on a real main window (click, Ctrl+Shift+S, cancel / blank / Boolean
name, favourite button and Ctrl+D, save and reopen in a new window with every fit / grid entry point blocked to prove no
refit), decision 8 prompt, EXT-A3-03 (historical band withheld; the 1048 bound and four other edits refused; fresh
robust band verifies), EXT-A3-07 (DesignError only; reference values bit-identical), EXT-A4-21 (8 adverse controls with
their check ids; valid plans pass), decision 1 (ordinal / multinomial metrics vs independent recomputation and refits),
decision 2 (Gamma / longitudinal / no-family exposure refused with ids; offset once), decision 3 (spline lm CI / PI and
clm class probabilities vs independent refits; PI refused for non-lm), RM ANOVA cell table vs independent values.
Manual guide: `docs/v1.4.0-alpha.7/manual_acceptance_v1.4.0-alpha.7.md`. Red controls: `tests/test_a7_acceptance.py`.

## 3. Python test entry points of the alpha.7 corrections

`tests/test_a7_studio.py` (EXT-A6-01, decision 8, EXT-A3-03, REQ-06..09, decisions 4/5), `tests/test_a7_pred.py`
(REQ-10 / decision 3), `tests/test_a7_valid.py` (EXT-A4-21, decisions 1/2), `tests/test_a7_teach.py` (EXT-A3-07, RM /
mixed ANOVA cells), `tests/test_a7_acceptance.py` (kit case A7). Every test name starts with its ID or decision.
