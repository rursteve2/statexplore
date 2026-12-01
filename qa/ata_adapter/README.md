# StatExplore Application Testing Adapter v0.2.1

**v0.2.1 status (2026-11-29, developer pilot).** First real execution done: source A1 and frozen QA A1 runs on the
accepted 1.4.0-alpha.2 baseline give ATA-001…007 `ANCHORS_PASS` (25 / 25 frozen anchors) and ATA-008 `BLOCKED`
(original PF034C fixed-scale reference not comparable; proposed default-scale revision PF034C-R1 reported separately,
not adopted). Evidence, findings and every failed run: [docs/ata-pilot-v0.2.1](../../docs/ata-pilot-v0.2.1/ATA_PILOT_REPORT.md).
Changes from v0.2.0 are listed there (§4). Frozen QA mode now also needs `--worker-tree QA_BUILD_SHA256SUMS.txt`
(trusted manifest of every QA build file except `R/`, `rlib/`), and review needs `--worker-tree-sha`. The owner kit
(`launcher/`, built by `launcher/build_kit.py`) runs frozen QA mode with a self-contained controller. Still **not**
adapter acceptance and not a release acceptance certificate. The text below is the v0.2.0 description as received
(its status table predates the first execution).

---

## v0.2.0 description (as received)

**Accepted baseline:** 1.4.0-alpha.2, commit 1e6b38869cb3. Milestone 0 closed by explicit owner acceptance on 2026-11-29. This package does not change the accepted application. **Not a release acceptance certificate.** Production feature implementation remains gated by independently verified application pilot acceptance.

## What is implemented

- Eight fixed execution-only recipes using the accepted application's import, filter/derive, Analysis Builder, mixed and survey code, actual `RSession` and persistent `RWorker`. Each worker receives a case ID, a pinned synthetic input, and output/R runtime paths; no reference values or tolerances are passed. The separation is architectural, not an operating-system security sandbox. No analysis output is fabricated when R is missing.
- Source-level controller, source and permanent-fixture archive hash gates, exact bundled R/runtime library file verification, fresh isolated worker process for each case, time limit, raw production result JSON, native R response, executed R code, prepared CSV, analysis provenance, original application messages, R capture of analysis-frame membership and available native fit row IDs, artifacts and checksums.
- Independent semantic-table extractor and archived 25 frozen anchor comparisons (seven cases); log10 p for the first three cases is derived from reported positive raw p, not a separate application-reported field. Exact sample identity is compared with the previous independent roster (4,196 rows across eight cases).
- Independent Python/SciPy draft supplemental comparisons for selected degrees of freedom, confidence intervals, point effect sizes, counts; and a separate draft default-scale Gaussian independence GEE mathematical oracle (OLS mean, cluster sandwich, naive covariance/QIC conditional on actual scale). Does not replace the 30 existing PF034C fixed-scale keys. Draft GEE mismatches require review, not silent tolerance relaxation.
- Controller replay of raw returned evidence without executing returned scripts, exact manifest and planned case inventory; semantic comparator unit tests. Fresh source and frozen QA modes distinct. Neither is a completed acceptance gate until independently reviewed.
- Proposed minimal opt-in frozen executable entry point (`developer/entrypoint.patch` plus worker module). Existing alpha.2 `--acceptance` is a fixed inventory; it cannot execute arbitrary adapter pilot cases. The original executable is not patched. A separately labeled QA build and verified provenance are required for frozen mode.

## Pilot status

| Case | Pilot | Archived anchors | Current execution status |
|---|---|---:|---|
| (v0.2.0 status, superseded: see the v0.2.1 status above) | | | |
| ATA-001 | Welch t-test, Control minus Simulation | 3 | Source setup/code generation checked; real R not run |
| ATA-002 | Paired Post minus Pre | 3 | Same |
| ATA-003 | Classical one-way ANOVA | 3 | Same |
| ATA-004 | Pearson correlation | 4 | Same |
| ATA-005 | Binary logistic, Event=1, Stress and age10 | 3 | Same |
| ATA-006 | Gaussian nlme ML random intercept | 6 | Same |
| ATA-007 | Complex survey mean, PSU/strata/weights | 3 | Same |
| ATA-008 | Gaussian GEE independence | 30 dynamic | Source setup checked; original fixed-scale reference BLOCKED; default-scale supplementary proposal pending actual fit and review |

The source inspection and compilation are not R model execution, not Windows acceptance, and not GUI testing. Actual recorded fit identity can still fail (e.g., a package exposes a different row-name representation); investigate and document the native identity mapping, do not substitute expected rosters or inferred row counts. The source path can select nlme via the existing API and uses a production finite recode for `age10=(Age-50)/10` on the canonical integer-age domain; these do not establish GUI reachability. More effect-size CI, post-hoc, warning, prediction, native covariance and full contract checks remain pending. The supplemental tolerances are provisional and explicitly separate from accepted PF keys. No prior reference bytes changed.

## How to run (developer first; owner need not install Python)

On Windows, use a preconfigured Python environment with accepted app dependencies (Python 3.11+, pandas, NumPy, SciPy, remaining dependencies as applicable). Use a fresh extraction of the accepted portable archive with its R and rlib directories unchanged. Do not install/download R packages. Run offline if practical. From this package:

```
python controller/adapter.py --source "PATH\statexplore-1.4.0-alpha.2-source.zip" --portable "PATH\StatExplore-1.4.0-alpha.2-portable.zip" --fixtures "PATH\StatExplore_Permanent_Fixtures_v0.16.0.zip" --rscript "PATH\StatExplore\R\bin\x64\Rscript.exe" --rlib "PATH\StatExplore\rlib" --out results
```

`Run_Source_Pilot.cmd` is an optional interactive source-run launcher for a machine with preinstalled Python dependencies. It does not install dependencies and is not a frozen application acceptance run. The source archive and fixture ZIP filenames can have browser-added suffixes; exact hashes are checked. The command deliberately returns nonzero (2) even if all archived anchors match because full pilot gates remain outstanding. Upload/retain the new `ATA_Pilot_*.zip` including failures; on preflight error retain console text. No fallback to older runs.

For frozen QA, follow `developer/DEVELOPER_HANDOFF.md` and add `--worker-exe PATH\StatExplore.exe --worker-sha VERIFIED_NEW_QA_EXE_SHA256 --worker-tree QA_BUILD_SHA256SUMS.txt` (v0.2.1). Keep source and original portable archive pins as baseline anchors. New QA executable identity and source-to-build provenance must be reviewed separately; a supplied executable hash alone does not prove equivalence. Worker and controller should run in separate processes. The standard source mode uses the supplied accepted R libraries; real installed/portable execution is separate.

Independent review (same trusted controller, not code from returned ZIP):

```
python controller/review.py results/ATA_Pilot_....zip PATH/StatExplore_Permanent_Fixtures_v0.16.0.zip
```

**Review modes (v0.3.3, W0 closure).** These are the modes:

- Default `STRICT_REPLAY`: for archives of this adapter. It needs the archive's controller digest and a valid process record file in every case (AUD-ATA4-01, below).
- `--legacy` (`LEGACY_STRICT_REPLAY`): historical replay under the identical contract. Exact equality is still required. Adapter 0.3.1 archives (QA-ATA.3) have no process records (only a kill is known). Adapter 0.3.2 archives (QA-ATA.4) are accepted only with the pinned 0.3.2 controller digest, and their process records are validated by the 0.3.3 rules. A legacy replay is never evidence for the current candidate. Since the labels are self-declared, `--legacy` accepts only the four historical archives it exists for, pinned by SHA-256 in `review.py` (`LEGACY_ARCHIVES`: the QA-ATA.3 dry run and SR04 run, the QA-ATA.4 final dry run and forced-termination run); any other archive needs a fresh current run (AUD-W0D-08). `--rescore` output never says "All cases pass": it reports a diagnostic recomputation only.
- `--rescore` (`DIAGNOSTIC_RESCORE`, exit 4): never a strict consistency claim.

Exit codes are 2 (claims match the recomputation), 3 (claims differ), 1 (rejected) and 64 (usage). The final `REVIEW:` line says whether all cases passed. Scoring arithmetic is ATA-ARITH-1 (explicit left-to-right double summation), so the verdict is identical under Python 3.11 and 3.13.

**Process records (AUD-ATA4-01, v0.3.3).** Each case's `process.json` must be a JSON object. It may hold only `worker` and `gui` records. The `worker` record is mandatory. A `gui` record exists only where the GUI was planned (not the refusal case, not a run without `--gui`). It is mandatory once the A1 evaluation completed, and must be absent when it did not (the controller starts the GUI only after it). Each record has exactly `exit_code`, `killed` and `reason`: a killed worker has `exit_code` null and a non-empty reason, and an exited worker has an integer `exit_code` (a boolean is not an exit code) and `reason` null. The `killed` flag must agree with the status file. A null, missing, malformed or contradictory record is `EVIDENCE_INVALID` (never a pass, and distinct from a worker that really failed). QA-ATA.4's reviewer treated a JSON-null record like an absent legacy record.

**What a replay can and cannot detect.** Numbers, verdicts, identities, inventories and the manifest are recomputed or checked against trusted references. However, the controller digest and the per-case process records (exit code, kill) are labels written by the controller, not cryptographic attestations. An archive whose labels are rewritten consistently can pass: for example, a 0.3.1 archive relabelled with the public digest and fabricated process records, or a nonzero exit rewritten to 0 together with its status file (FABLE-W0C-12). Only one-sided or inconsistent edits are detected. The trust anchors are the hashes published outside the archive and the chain of custody of the returned ZIP.

Add the independently verified `--worker-sha` and `--worker-tree-sha` (SHA-256 of the trusted `QA_BUILD_SHA256SUMS.txt`) for frozen QA mode (v0.2.1). Recomputes from raw evidence, does not execute returned R scripts. A successful source/QA pilot must not be conflated with production release acceptance or the independent permanent fixture runner.

## Actual preparation verification

See `evidence/source_setup.txt`, `evidence/reference_preflight.txt`, `evidence/unit_tests.txt` of the v0.2.0 package (kept in the v0.2.1 Evidence ZIP, not in this repository). Eight actual alpha.2 imports, parameter validations and builder code generations completed. Original 55 selected archived reference links checked against the pinned PF archive; 25 have frozen values, 30 dynamic. 15 controller unit tests passed; mocks are used for extraction and comparator negative controls only, never counted as application fits. No R executable available on this host. Windows and PyInstaller execution untested. The remaining planned 22 negative-control categories are NOT all covered; retain design Acceptance_Test_Plan and finish coverage before pilot acceptance. Source/fixture archives are not duplicated inside this small package.
