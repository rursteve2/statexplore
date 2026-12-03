# StatExplore Application Testing Adapter v0.4.5 (ATA-CONTRACT-1.4.3)

**v0.4.5 (2026-12-02, ALPHA3-AUD22-06).** Contract, scoring and application-version rule unchanged. The run-time check
that every bundled R / rlib file of the program under test equals the accepted alpha.2 portable
(`adapter.verify_runtime`) now lets a QA build **omit** `R/unins000.dat` and `R/unins000.exe` (`OPTIONAL_RUNTIME`): the R
installer's uninstall log and uninstaller, not runtime files; the log records the installing user and computer, so the
Alpha.3 build no longer bundles them. If present they must still be byte-identical; any other missing, extra or
different file is refused as before. Adapter **0.4.4** archives (`d14188da`, `2d949e28`, `be85cc1b`) replay with
`--legacy` (controller digest `eac9f448…`). Tests: `tests/test_x144.py` (`OptionalRuntime145`, `test_legacy_044_is_declared`).

---

# StatExplore Application Testing Adapter v0.4.4 (ATA-CONTRACT-1.4.3)

**v0.4.4 (2026-12-02, Alpha.3 W1.10 qualification).** The contract is unchanged (ATA-CONTRACT-1.4.3: same files, same
rows, same tolerances). Only the application version a case must report changed: adapters up to 0.4.3 required the
accepted baseline string `1.4.0-alpha.2` in every mode, so the Alpha.3 candidate (`1.4.0-alpha.3`) could not be run.
0.4.4 (`adapter.expected_app_version`, read from the run manifest next to the case folder): baseline source mode
(`SOURCE_REAL_R_PILOT_NOT_PORTABLE`, the pinned alpha.2 source) -> `1.4.0-alpha.2`; candidate source
(`--candidate-src`) and frozen QA (`--worker-exe`) -> `1.4.0-alpha.3`; archives of earlier adapters are judged by their
own rule (`1.4.0-alpha.2`). Identity itself stays pinned by the worker executable SHA-256 and QA build manifest (frozen)
or the candidate tree digest (source). Adapter **0.4.3** archives (`01b442ae`) replay with `--legacy` (pinned SHA-256,
controller digest `058502b5…`). The owner kit (`launcher/`) is rebuilt as `StatExplore-1.4.0-alpha.3-ATA-Pilot-Kit`: its
QA program is the Alpha.3 candidate portable itself (the `--ata-pilot` / `--ata-gui` seams are part of the application).
Tests: `tests/test_x144.py`.

---

# StatExplore Application Testing Adapter v0.4.3 (ATA-CONTRACT-1.4.3)

**v0.4.3 (2026-12-02, integrator decision on ATA-X14-F04).** The approved GLM method is native R `glm()` with the declared
control (`epsilon = 1e-11, maxit = 200`, the PF009 control; the application is not changed). **ATA-CONTRACT-1.4.3** = 1.3 +
1.4 + 1.4.1 unchanged + `reference/contracts/ATA_Contract_v1_4_3.csv` in place of the 1.4.2 GLM file (which stays
byte-identical for the replay of 0.4.2 archives): the same 147 ATA-110 / ATA-111 keys, oracle `X143:` =
`reference/x14/ATA_X143_glm_expected.csv`. Tolerance of the keys the stopping point moves (SE, z / t, p, log10 p, CI, ratio
CI, covariance) DERIVED from the declared criterion: `reference/x14/derive_x143_glm_tolerance.R` (accepted R 4.6.2, the
exact datasets; 7 plausible starts + one extra iteration, reduced models too) → `x143_glm_declared_spread.csv` /
`derive_x143_output.txt` → `build_x143.py`: class `GLM_DECL` = relative 10 x the measured spread to the score root, only
where that is wider than the 1.4.2 tolerance (30 keys); every other key keeps its 1.4.2 class. `x143_tolerance_vs_pf009.csv`
compares with the PF009 archive tolerances. Adapter **0.4.2** archives (`053776d7`) replay with `--legacy` (digest `84982571…`).

---

# StatExplore Application Testing Adapter v0.4.2 (ATA-CONTRACT-1.4.2)

**v0.4.2 (2026-12-02, ALPHA3-AUD21 corrections).**
- **ATA-CONTRACT-1.4.2** = 1.4.1 unchanged + `reference/contracts/ATA_Contract_v1_4_2.csv` (`build_contract_x142.py`, 147
  additive checks): every dual-leg reference key of ATA-110 (Poisson with exposure) and ATA-111 (Gamma) — coefficients,
  ratios, covariance, fit, the nested interaction test — in addition to the PF009 archive keys, oracle `X142:` =
  `reference/x14/ATA_X142_glm_expected.csv` (`build_x142.py`: values verbatim from the frozen 1.4 reference). GLM p-values
  get class `GLM14_P` (`classes_x14.klass_142`): relative 1e-7 x max(1, 2 |ln p_ref|), **no absolute floor** (the 1.4
  class GLM14 gave them 1e-9; the 1.4 file and `klass` are unchanged). Manifest: `contract_x142_sha256`, `x142_expected_sha256`.
- **Reviewer** (AUD21-03): every per-case claimed check file (`contract_checks.json`, `gui_checks.json`,
  `gui_path_checks.json`) must equal the recomputation (removed from the extraction before it, so an absent recomputation
  cannot pass); a difference makes the replay INCONSISTENT. Applied to `--legacy` replays as well.
- Adapter **0.4.1** archives (`2778eeeb`, the auditor's `238cf614`) are replayed with `--legacy` (pinned SHA-256, digest
  `a8c3f4fb…`, the 0.4.1 manifest fields, scored by the 1.4 + 1.4.1 rows via `x14.revision`).

---

# StatExplore Application Testing Adapter v0.4.1 (ATA-CONTRACT-1.4.1)

**v0.4.1 (2026-12-02, after the ATA-X14 application corrections).** Two changes, both versioned:
- **ATA-CONTRACT-1.4.1** = 1.4 unchanged (all 1.3 and 1.4 files byte-identical) + `reference/contracts/ATA_Contract_v1_4_1.csv`
  (`build_contract_x141.py`, 53 additive checks, own digest `contract_x141_sha256` in every run manifest): the typed
  records of ATA-108 (lm_robust HC3: coefficients, SE, t, df, p, log10 p, CI, covariance, fit) and ATA-109 (bootstrap:
  estimate, percentile / basic / BCa intervals, BCa parameters, protocol) against the frozen dual-leg 1.4 reference
  values, and the ATA-102 emmeans note ("NOTE: Results may be misleading due to involvement in interactions") stored
  with and displayed under each main-effect marginal-means table (new surfaces `typed` with a dotted table path,
  `table_notes`; policy `contains_text`).
- **Windows error mode at controller start** (`adapter.suppress_error_dialogs`, `SetErrorMode(0x8003)` with a declared
  ctypes signature, inherited by every worker): a worker that cannot start fails at once (`OSError`, WinError 216)
  instead of blocking `CreateProcess` in the modal "Unsupported 16-Bit Application" box (test_w0d03 hung under 0.4.0).

Review modes: STRICT replay is for adapter 0.4.1 archives. Adapter **0.4.0** archives (ATA-CONTRACT-1.4: `840d64bd`,
`6d59570a`) are replayed with `--legacy` (pinned archive SHA-256, pinned 0.4.0 controller digest `6aadfc7b…`, the 0.4.0
run-manifest fields, scored by the 1.4 rows only via `x14.revision`); 0.3.3 archives as before.

---

# StatExplore Application Testing Adapter v0.4.0 (ATA-CONTRACT-1.4)

**v0.4.0 (2026-12-02, Alpha.3 W1 expansion, branch `a3/ata`).** Additive contract revision **ATA-CONTRACT-1.4** =
ATA-CONTRACT-1.3 unchanged (ATA-001…008, ATA-R01, `reference/contracts/ATA_Contract_v1.csv`, SUP-1, PF034C, anchors,
rosters: byte-identical, scored by the unchanged `controller/contract.py`, records still labelled 1.3) + 14 new cases
and one refusal for the W1 methods (`controller/x14.py`, `reference/contracts/ATA_Contract_v1_4.csv`, `reference/x14/`):

| Case | W1 group | Configuration | Oracle |
|---|---|---|---|
| ATA-101 | W1.02 C06 | Welch one-way ANOVA + pairwise Welch (Holm) | R `oneway.test` / `t.test`; SciPy |
| ATA-102 | W1.02 C07 + B-01 | factorial Type II, unbalanced; residual normality | R nested `lm`; statsmodels `anova_lm(typ=2)` |
| ATA-103 | W1.02 C12 | hierarchical regression | R `lm` / `anova`; statsmodels |
| ATA-104 | W1.03 C21 | exact binomial | R `binom.test`; SciPy `binomtest` |
| ATA-105 | W1.03 C32 + W1.06 | Mann–Whitney exact; rank effects, intervals declared unavailable | PF002 (archived); R; SciPy |
| ATA-106 | W1.03 C33 | Kruskal–Wallis, ε² = (H − k + 1)/(n − k) | R `kruskal.test`; SciPy |
| ATA-107 | W1.03 C38 | TOST Welch (PF005 `welch_equiv`) | PF005 (archived); R; SciPy |
| ATA-108 | W1.04 C13 + W1.08 B-07 | OLS HC3 + stored fitted-line band | R own HC3; statsmodels HC3 |
| ATA-109 | W1.04 C14 | paired bootstrap, B = 2000, seed 20261202 | R under the declared protocol; independent Python reimplementation of R's MT19937 / rejection sampling (draws equal to 8.9e-16) |
| ATA-110 | W1.05 C43 + B-01 | Poisson with exposure offset | PF009 `poisson` (archived); R `glm`; statsmodels |
| ATA-111 | W1.05 C46 | Gamma log link | PF009 `gamma` (archived); R `glm`; statsmodels |
| ATA-112 | W1.06 C02 + W1.08 B-05 | Student t, d / g exact noncentral-t CIs; report key facts | R; SciPy `nct` |
| ATA-113 | W1.06 C05 | one-way η², ω² (ω² CI declared unavailable; η² CI not checked: AUD10-06 open) | R / SciPy sums of squares |
| ATA-114 | W1.07 B-02 | power solver, PF007 `two_t` (Research Design page) | PF007 (archived); R `power.t.test(strict = TRUE)`; SciPy `nct` |
| ATA-R02 | refusal | TOST with lower > upper margin (PF005 `bad_margin`) | refused by `framework.validate` before R, no side effects |

Rebuild the frozen 1.4 references (both legs, all keys must agree within their class before anything is written):
`python reference/x14/build_x14.py <fixtures.zip> <Rscript.exe> <rlib>`, then `python reference/contracts/build_contract_x14.py`.
The new cases need the Alpha.3 application: run source mode with `--candidate-src <alpha.3 src>` (frozen QA mode for
them needs an Alpha.3 QA build with the updated seam, not done in this step). Every run manifest records the 1.3 and
1.4 file digests (`contract_sha256`, `sup1_sha256`, `contract_x14_sha256`, `x14_expected_sha256`, `x14_rosters_sha256`,
`x14_draws_sha256`, `x14_case_map_sha256`).

Review modes: STRICT replay is for adapter 0.4.0 archives. Archives of adapter **0.3.3** (the accepted W0 evidence)
are replayed with `--legacy` (pinned archive SHA-256 + pinned 0.3.3 controller digest); their outcome is identical to
the 0.3.3 reviewer's (demonstrated in `docs/w1/ATA_EXPANSION_REPORT.md`). Plan and evidence:
[ATA_EXPANSION_PLAN.md](../../docs/w1/ATA_EXPANSION_PLAN.md), [ATA_EXPANSION_REPORT.md](../../docs/w1/ATA_EXPANSION_REPORT.md).

---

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
