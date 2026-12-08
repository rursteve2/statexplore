# StatExplore 1.4.0-beta.1 — testing interfaces (ATA adapter 0.8.0, acceptance kit SX-ACC-1.4.0b1-1)

Supersedes `docs/v1.4.0-alpha.7/TESTING_INTERFACES.md` for the adapter and the kit. Details and runs:
`WS_KIT_NOTES.md` (this folder), `qa/ata_adapter/README.md` (0.8.0 section).

## 1. ATA adapter 0.8.0 (qa/ata_adapter, ATA-CONTRACT-1.8.0, candidate lock 1.4.0-beta.1)

- **Preserved, not relabelled:** the 37 alpha.7 cases (35 contract + ATA-R01 / R02 refusal; `IDS_17`), the 31 A3 GUI
  routes, the 55 anchors and the historical 188 roster. No 1.3 – 1.7.0 contract file, row or scorer changed; their
  SHA-256 pins are asserted in `test_x17` / `test_x18`.
- **New cases** (39 in total):
  - ATA-214 (A1, decision 42A-03): clm `o ~ x + g` standardized class probabilities, class contrast and its SE,
    standardized class slopes on the stored-basis route; the controller verifies the stored coefficients are the
    maximum-likelihood fit of the input and recomputes every value; PI still refused. 10 checks.
  - ATA-215 (A1 + A3; EXT-A7-03 / -01 / -02): project B derived from the input (y + 100); A and B drawings equal exact
    rational OLS, B − A = 100, B's code names only B; 17 adverse settings refused with TeachingInputError, 5 valid
    accepted; finder classification of 13 messages. A3: real `set_project` A → B on the Teaching Studio page, output
    cleared and actions guarded, a held A completion dropped, B equals exact OLS = A1. 10 + 9 checks.
- **Runtime:** `r/packages.lock.json` and the library are unchanged since alpha.7, so the candidate rule stays
  `CANDIDATE_INVENTORY_1.4.0-alpha.7` (pin `622b2490…`), verified on the frozen beta.1 portable (8,844 files).
- **Expected application version:** `1.4.0-beta.1`. Alpha.7 archives replay with `--legacy` (`LEGACY['0.7.0']`,
  controller digest `e9413b2c…`) and are refused as current evidence.

```
rem candidate-source pilot (from qa\ata_adapter; <in> = the three Alpha.2 archives, <cand> = an extracted candidate portable)
python -X utf8 controller\adapter.py --source <in>\statexplore-1.4.0-alpha.2-source.zip --portable <in>\StatExplore-1.4.0-alpha.2-portable.zip ^
  --fixtures <in>\StatExplore_Permanent_Fixtures_v0.16.0.zip --rscript <cand>\R\bin\x64\Rscript.exe --rlib <cand>\rlib ^
  --out <out> --candidate-src <tree>\src --candidate-runtime --gui --gui-offscreen
rem frozen QA pilot: the same with --worker-exe <cand>\StatExplore.exe --worker-sha <SHA-256> --worker-tree QA_BUILD_SHA256SUMS.txt
rem (no --candidate-src, no --gui-offscreen); or the owner kit: python launcher\build_kit.py --qa-dir <cand> --out <kitout>
python -X utf8 controller\review.py <ATA_Pilot_*.zip> <in>\StatExplore_Permanent_Fixtures_v0.16.0.zip [--worker-sha S --worker-tree-sha T] [--legacy]
```

Expected on the release executable: 39 cases = 37 CONTRACT_PASS + 2 REFUSAL_PASS, A3 32 GUI_PASS, anchors 55/55,
exit code 2 (the adapter's deliberate "pilot gates outstanding" code); strict review CONSISTENT.

Adapter suite: `python -X utf8 -m unittest discover -s tests` from `qa\ata_adapter` (new `tests/test_x18.py`; environment
variables as in `test_x17.py` plus `ATA_X18_GUI=1` for the A3 route and `ATA_LEGACY70_ZIPS` for the 0.7.0 replays).

## 2. Acceptance kit (src/statexplore/acceptance, contract SX-ACC-1.4.0b1-1)

`StatExplore.exe --acceptance` (or the kit launcher `Run_Acceptance.ps1 <StatExplore.exe>`): **276 mandatory checks +
12 measurements** = the 255 checks and 10 measurements of `SX-ACC-1.4.0a7-1` unchanged (a7-1, a6-1 and a5-1 digests
asserted; no inherited check versioned) + case **B1** (21 checks, 2 measurements), each with a positive and a negative
side:

- EXT-A7-03 on a real MainWindow with real clicks and `set_project`: same-project control; A → B clears and guards
  (even with buttons forced on or A's output restored); comparison-add in B carries none of A's origin; delayed A
  completion / error dropped; explicit B draw recorded in B only and equal to an independent OLS of B's file
  (intercept + 100), no data mutation;
- isolation audit: late A completions on the EDA and Model Comparison pages not shown or recorded; B mean = A + 100;
- EXT-A7-01: 18 adverse settings refused before any worker (also typed into the real held-value widget); valid
  controls equal an independent OLS including the CI;
- EXT-A7-02: neutral / negated not flagged, positives flagged (API and the real Finder button);
- 42A-02: GLMM, CLMM, mmrm workflow A, workflow B with mmrm, survey-declared refused with ids, nothing sent to R; an
  eligible Gaussian search still validates;
- 42A-03: spline lm standardized means, contrast and slopes vs an independent R refit (base R + numDeriv); clm
  standardized class contrast vs an independent refit; a real 20,001-row fit refused `PRED-NO-ROWS` before R;
- A7-P01: a 16,000-row validation bundle run directly with Rscript and through `source()`: byte-identical check file and
  stdout, direct run within 3 × source + 10 s, launcher inert under `source()`.

Manual guide (real display): `manual_acceptance_v1.4.0-beta.1.md`. Red controls: `tests/test_pb_acceptance.py` (each
alpha.7 behaviour put back fails exactly its own checks).

## 3. Python test entry points of the beta.1 corrections

`tests/test_pb_teach.py` (EXT-A7-03 / -01 / -02), `tests/test_pb_iso.py` (EXT-A7-03 audit of all other pages, PB-D01),
`tests/test_pb_context.py` (identity token), `tests/test_pb_d10.py` (42A-03 / 42A-01), `tests/test_pb_val.py` (42A-02),
`tests/test_pb_perf.py` (A7-P01), `tests/test_pb_integ.py` (PB-D03), `tests/test_pb_acceptance.py` (kit case B1).
Every test name starts with its ID or decision. Benchmark tool for A7-P01: `tools/bench_a7_p01.py` (`gen` / `run` /
`parse`).
