# Application Testing Adapter v0.2.1 — developer pilot evidence (source A1 + frozen QA A1)

**Scope.** First developer execution of the owner-supplied Application Testing Adapter v0.2.0 candidate
(`StatExplore_Application_Testing_Adapter_v0.2.0`, handoff `developer/DEVELOPER_HANDOFF.md`) against the accepted
**1.4.0-alpha.2** baseline (tag `v1.4.0-alpha.2` = `1e6b38869cb3`; Milestone 0 accepted by the owner 2026-11-29).
**Not** a release acceptance certificate, not adapter acceptance, and not GUI, export, installed (A3) or
offline/performance (A4) evidence. Milestones A–D have not started.

| Item | Value |
|---|---|
| Adapter received | v0.2.0, package `SHA256SUMS.txt` verified (all 24 files OK) |
| Adapter delivered | v0.2.1 in [`qa/ata_adapter`](../../qa/ata_adapter) (changes below; v0.2.0 kept unchanged in the evidence ZIP) |
| QA build commit | `8adcecc27140` (tag `v1.4.0-alpha.2-qa.ata.1`), `_build.json` clean = true (first QA build `12258e53b345`, exe `fb122685…`, superseded by finding ATA-ADP-09, never released) |
| QA `StatExplore.exe` SHA-256 | `6f250c1b896f4e7fa85ffb3ef1bb2012954df4d2eb8e3e772c465423b2189f6b` |
| QA build manifest (kit `QA_BUILD_SHA256SUMS.txt`, 1,710 files except `R/`, `rlib/`) | `cda2d178ce800a7e694e4880f10c324109ab5ec06f89cd70b2796ba33c00502c` |
| Release ZIPs | `StatExplore-1.4.0-alpha.2-QA-ATA-portable.zip` `4c23c6f272957bc549c0d8442ce2db27f3b7e62319209cb97b3a1e11696efc06`; `StatExplore-1.4.0-alpha.2-QA-ATA-Pilot-Kit.zip` `a42c10453a351208f1678e5e2e10655d2c621dc09e0242455c3b1f8cb9a848c9` (kit built from commit `8adcecc`) |
| Accepted pins checked every run | source zip `b9c24312…`, portable zip `b81784d2…`, Permanent Fixtures v0.16.0 `959c42cc…` |
| Runtime | Windows 10 19045, R 4.6.2 (bundled), 8,417 R / rlib files verified against the accepted portable each run; Python 3.11.1, pandas 3.1.1, NumPy 2.4.6, SciPy 1.17.1 (controller); PyInstaller 6.22.3 |
| Key R packages (accepted lock) | geepack 1.3.13, nlme 3.1-171, survey 4.5, afex 1.5-1, effectsize 1.0.3, car 3.1-5, emmeans 2.0.4, detectseparation 0.4.0 |

## 1. Results

| Case | Pilot | Frozen anchors | Draft supplemental | Source run 4 (v0.2.1) | Frozen QA run (frozen2) | Owner-kit dry run 5 |
|---|---|---:|---:|---|---|---|
| ATA-001 | Welch t, Control − Simulation | 3 / 3 | 5 / 5 | ANCHORS_PASS | ANCHORS_PASS | ANCHORS_PASS |
| ATA-002 | Paired, Post − Pre | 3 / 3 | 6 / 6 | ANCHORS_PASS | ANCHORS_PASS | ANCHORS_PASS |
| ATA-003 | One-way ANOVA | 3 / 3 | 4 / 4 | ANCHORS_PASS | ANCHORS_PASS | ANCHORS_PASS |
| ATA-004 | Pearson r, Fisher-z CI | 4 / 4 | 2 / 2 | ANCHORS_PASS | ANCHORS_PASS | ANCHORS_PASS |
| ATA-005 | Binary logistic, Event = 1 | 3 / 3 | 8 / 8 | ANCHORS_PASS | ANCHORS_PASS | ANCHORS_PASS |
| ATA-006 | nlme ML random intercept | 6 / 6 | 2 / 2 | ANCHORS_PASS | ANCHORS_PASS | ANCHORS_PASS |
| ATA-007 | Survey mean (PSU / strata / weights) | 3 / 3 | 3 / 3 | ANCHORS_PASS | ANCHORS_PASS | ANCHORS_PASS |
| ATA-008 | GEE Gaussian independence | 0 (30 dynamic, not scored) | 34 / 34 (PF034C-R1 draft) | **BLOCKED** | **BLOCKED** | **BLOCKED** |

25 / 25 frozen anchors pass in every v0.2.1 run; the independent review (`controller/review.py`, recomputing from raw
evidence, executing no returned script) reproduced every summary exactly. Exact sample identity: 4,196 / 4,196
roster rows (8 cases) by 1-based CSV data-row number and raw identity values, plus native fit/domain row names for
ATA-005…008. No analysis messages or warnings in any case; R stderr contains only informational lines (ATA-003:
`Registered S3 method overwritten by 'lme4'`, `Contrasts set to contr.sum for … v002` — afex's documented Type III
coding). The controller deliberately exits 2: **ANCHORS_PASS is not full A1** (warning policy, further effect-size CI,
post-hoc, prediction and native covariance checks remain, see §5).

### All runs, including failed ones (raw archives in the Evidence ZIP)

| Run | Adapter | Mode | Outcome | Cause |
|---|---|---|---|---|
| run1 | v0.2.0 as received | source | 6 ANCHORS_PASS, **ATA-005 FAIL**, ATA-008 BLOCKED | controller mapping defect ATA-ADP-01 (not an application defect) |
| run2 | v0.2.1 (pre-review) | source | 7 ANCHORS_PASS, ATA-008 BLOCKED | — |
| run3 | v0.2.1 after review fixes | source | **ATA-001/003/006 FAIL** | my new R-package pin compared lock `3.1-5` with `packageVersion` `3.1.5` (ATA-ADP-07); fixed |
| run4 | v0.2.1 final | source | 7 ANCHORS_PASS, ATA-008 BLOCKED | — |
| frozen1 | v0.2.1 | frozen, first QA exe `fb122685…` | 7 ANCHORS_PASS, ATA-008 BLOCKED | — |
| owner dry run 1 | kit build 1 | frozen, via `Run_ATA_Pilot.cmd` | **BLOCKED** (controller crash) | lock file not bundled in the frozen controller (ATA-ADP-08); fixed |
| owner dry run 2 | kit build 2 | same | 7 ANCHORS_PASS, ATA-008 BLOCKED | review file written as UTF-16 by `Tee-Object`; fixed (UTF-8 `.review.txt`) |
| owner dry run 3 | kit build 3 | same, fresh extraction | 7 ANCHORS_PASS, ATA-008 BLOCKED, review 25 / 25 | — |
| negative path | kit build 3 | wrong expected exe hash | BLOCKED before any execution, exit 1 | expected |
| owner dry run 4 | kit build 4 (after second review) | same | **BLOCKED** by the new preflight: QA exe hung on `--ata-pilot` without arguments | ATA-ADP-09 (seam); fixed, QA app rebuilt |
| frozen2 | v0.2.1 final | frozen, released QA exe `6f250c1b…` | 7 ANCHORS_PASS, ATA-008 BLOCKED | — |
| owner dry run 5 | released kit + released QA portable, fresh extraction | frozen, via `Run_ATA_Pilot.cmd` | 7 ANCHORS_PASS, ATA-008 BLOCKED, review 25 / 25, consistent | — |

## 2. Statistical mapping review (handoff step 2)

Verified against the executed R (`cases/*/raw/executed.R`) and the native capture:

| Case | Finding |
|---|---|
| ATA-001 | `t.test(Score ~ Group, var.equal = FALSE)` after filter `Group in {Control, Simulation}` and `droplevels`; factor levels Control, Education, Simulation ⇒ difference = Control − Simulation (sign agrees with the anchor t = −6.77). Cohen's d = `effectsize::cohens_d(pooled_sd = FALSE)` = difference / √((s₁² + s₂²)/2), confirmed by the independent value (groups 80 / 120, so agreement is not accidental). |
| ATA-002 | `t.test(Post, Pre, paired = TRUE)` ⇒ Post − Pre; d_z without small-sample correction; complete pairs n = 120. |
| ATA-003 | `afex::aov_car(..., type = 3)` with sum-to-zero contrasts; for one factor Type I = II = III, so this is the classical one-way F (df 2 / 297, MSE and partial η² match the independent computation). |
| ATA-004 | `cor.test(method = "pearson")`, Fisher-z CI; df = n − 2 = 298. |
| ATA-005 | Production finite recode age10 = (Age − 50)/10 on the integer domain 0…120 (each value checked to 1e-14), Event coded `as.integer(Event == "1")`, `glm(binomial)` logit, converged. **Tolerance (ATA-ADP-03):** the application uses R's glm defaults (epsilon 1e-8, maxit 25; 4 iterations here), the archived PF024 reference epsilon 1e-12 / maxit 300. Coefficients agree with an independent Newton–Raphson ML fit to ≤ 3.3e-13; standard errors differ by ≤ 3.3e-8 (≤ 2.5e-7 relative) because glm's SE uses the working weights of its last iteration. Within the archived PF024 tolerance; no change proposed (no new capability). |
| ATA-006 | `nlme::lme(random = ~1 | ParticipantID, method = "ML")`, independent residuals, `force_nlme` reaches nlme through the existing API; groups = participant only (`sx_id`). Covariance units: variance (`variance_or_cov`), matching the PF025 anchors. Rows ordered `sx_id, sx_tnum`. |
| ATA-007 | `svydesign(ids = ~psu, strata = ~stratum, weights = ~weight, nest = TRUE, fpc = NULL)`, `subset(design, sx_keep)` with all 96 rows kept (full domain), `degf` = 9; mean SE and normal (Wald) CI match an independent Taylor linearisation. |
| ATA-008 | See §3. |
| Native identity | `sx_raw` row names are the 1-based CSV data-row numbers; `match(rownames(analysis frame), rownames(sx_raw))` gives the exact membership. For ATA-005/008 `rownames(model.frame(fit))`, ATA-006 `rownames(fit$groups)`, ATA-007 `rownames(design$variables)` equal the same set and `nobs` = n. |

`log10_p` for ATA-001…003 is derived by the controller from the reported p (not an application field), so those 3
of 25 anchors carry no information beyond the p anchors (disclosed in the package README).

## 3. GEE reference reconciliation (handoff step 3)

The application fits `geepack::geeglm(..., corstr = "independence", waves = sx_tidx)` with geepack's default
**estimated** scale (`scale.fix = FALSE`, epsilon 1e-4, maxit 25); PF034C used a **fixed** scale (φ = 1, epsilon 1e-9,
maxit 100). The 30 PF034C keys are therefore not scored (ATA-008 stays `BLOCKED`), and PF034C is preserved unchanged.
Waves are equivalent (Time ∈ {0,…,4} ⇒ `sx_tidx` = Time + 1). For the identity link with independence working
correlation the estimate is exactly OLS, so the tolerance difference is immaterial.

v0.2.1 makes the draft default-scale reference fully independent of the application: the scale is computed as
Σe²/N (geepack's Gaussian moment estimator, no df correction) instead of being read from the fit, and asserted
against the native and displayed scale. All 34 checks pass (coefficients, robust and naive covariance, QIC / QICu /
quasi-likelihood / CIC in geepack's convention, displayed coefficients / robust SE / QIC / scale; largest relative
difference 5.1e-14). The proposed revision and the decision requested are in
[PF034C-R1_proposal.md](PF034C-R1_proposal.md).

## 4. Adapter changes v0.2.0 → v0.2.1 (findings)

| ID | Finding | Change |
|---|---|---|
| ATA-ADP-01 | First real run: ATA-005 "analysis configuration mismatch": the controller's expected options omitted `max_predictors: 6`, the guard default added by production `validate()` (does not affect the fit) | expected options include it |
| ATA-ADP-02 | GEE draft reference took the scale from the application fit (conditional oracle) | independent scale Σe²/N + scale checks; effective control asserted (`scale_fix = FALSE`, independence, `error = 0`) |
| ATA-ADP-03 | glm convergence convention undocumented | independent Newton ML check of B and SE; native epsilon / maxit / iterations captured |
| ATA-ADP-04 | Independent review (Fable, model `claude-fable-5-1`), 16 findings: string/bool values accepted by the supplemental comparator; frozen mode pinned only the exe (not `_internal`, worker.R); NC15 vacuous; no positive control for the review; windowed-exe stall on unhandled exceptions; Windows reserved names / control characters in returned archives; 2 GB extraction cap; duplicate JSON keys; host `R_LIBS` etc. reaching Rscript; source-module provenance; Newton stop criterion; case-sensitive SHA | all fixed: typed comparisons; `--worker-tree` manifest of the whole QA build (review `--worker-tree-sha`); worker.R pin; R version + package versions pinned to the accepted lock (checked against the portable zip each run); minimal worker environment; module-root check; strict JSON; reserved names / control chars / 256 MB / 5,000 entries; worker returns exit codes instead of raising; relative Newton stop; lowercase SHA |
| ATA-ADP-05 | 22 planned negative controls not covered | `tests/test_negative_controls.py`: NC01–NC11, NC13, NC15–NC19, NC22 executed against a **real** returned archive (plus end-to-end crash / timeout with fake worker executables); NC12, NC14, NC20, NC21 not applicable to the eight A1 cases (no refusal case, no bootstrap/validation, release-coverage and GUI gates belong to later stages) |
| ATA-ADP-06 | Controller timeout fixed at 600 s | `--timeout` (default 600, recorded in `run_manifest.json`) |
| ATA-ADP-07 | (introduced and caught in run3) lock `3.1-5` vs `packageVersion` `3.1.5` | `-`/`.` normalised |
| ATA-ADP-08 | (caught by owner dry run 1) lock file missing from the frozen controller | added to the PyInstaller spec |
| ATA-ADP-09 | (caught by owner dry run 4) Python 3.11.1's argparse writes usage errors to `sys.stderr` unguarded; in the windowed exe it is `None` ⇒ `AttributeError` ⇒ PyInstaller error dialog ⇒ hang until the time limit (the first review had assumed newer argparse behaviour) | worker routes stderr to `os.devnull` when absent and returns 2; test `test_usage_error_without_console_returns_2` (red on the old code); QA app rebuilt from `8adcecc` |
| ATA-ADP-10 | Second independent review (Fable) of launcher / kit, 16 findings, no HIGH: circular trust root (expected hashes inside the kit), controller output missing from the transcript, kit built from uncommitted files, report placeholders, exit-code 2 aliasing, wildcard paths, Explorer "Extract All" nesting, duplicate Downloads scan, console encoding, transcript failure, PowerShell 7 native-error preference, review consistency exit code, Rscript consistency, preflight | release-note hashes + kit README step 0 (`certutil` before extracting) + `RELEASE_HASHES.txt` written outside the kit; controller output echoed into the transcript; evidence ZIP path parsed from the controller; usage errors → 64; `-LiteralPath`; nested-folder probe; de-duplicated search folders; UTF-8 console; transcript optional; `$PSNativeCommandUseErrorActionPreference = $false`; review exit 3 when a recomputed summary differs; Rscript SHA consistency in review; preflight (`--ata-pilot` must exit 2 within 60 s) |

Tests: adapter `python -m unittest discover -s tests` 58 / 58 (0 skipped, with real evidence + end-to-end controls);
`tests/test_ata_pilot.py` 11 / 11 (seam dispatch only on first argument, existing modes unchanged, fixed options and
cases, usage errors exit 2 without a console, non-canonical input refused before any R, existing output refused without
exception, pins = case map).

## 5. QA portable build (handoff step 4) and regression (step 5)

Source diff against the accepted alpha.2 (`git diff 1e6b388 8adcecc -- src packaging`, 3 files; `source_diff.patch` in the Evidence ZIP):
`src/statexplore/ata_pilot.py` (new, byte copy of `qa/ata_adapter/worker/pilot_worker.py`),
`src/statexplore/__main__.py` (+4: dispatch when `sys.argv[1] == "--ata-pilot"`), `packaging/statexplore.spec`
(+`statexplore.ata_pilot` in hiddenimports). Built with the existing `packaging/build.py` from a clean checkout of
`8adcecc` (`_build.json`: clean, 88 src files).

QA tree versus the accepted portable (10,126 files each, none added or missing): `R/` and `rlib/` byte-identical;
differences only in `StatExplore.exe` (bootloader + embedded PYZ with the seam), `_internal/statexplore/_build.json`
/ `_build.txt` (new commit), `_internal/base_library.zip` (identical members, ZIP timestamps only) and the
repository `README.md`, which was replaced by the accepted README; `QA_BUILD_NOTICE.txt` added. The application still
reports version 1.4.0-alpha.2 (controller contract) and is labelled QA everywhere else.

Regression on the QA build (normal paths must be unchanged):

- `StatExplore.exe --selftest --full`: OK (30 checks, none BAD) on both QA builds — `logs/qa_selftest_full*.txt`.
- Acceptance kit SX-ACC-1.4.0a2-1 (173 checks) on the QA exe, run from a QA copy of the alpha.2 kit whose
  `expected_build.json` names the QA build (the accepted kit is unchanged and still refuses this exe by design):
  **173 / 173 PASS** on both QA builds (first `fb122685…` from `12258e5`, released `6f250c1b…` from `8adcecc`; the kit
  verified the build id and SHA-256 of each).
- Full pytest suite on the bundled runtime (pandas 3.1.1) with the source of `12258e5` (src identical to `8adcecc`
  except `ata_pilot.py`, whose tests were rerun on `8adcecc`: 11 / 11): **990 passed, 0 failed, 235 skipped**
  (alpha.2 baseline 980 passed + the 10 seam tests of that commit; skips = pandas-2-only and screenshot tests, as in
  alpha.2), 1 h 27 min.

## 6. Owner launcher (handoff step 5)

`StatExplore-1.4.0-alpha.2-QA-ATA-Pilot-Kit.zip`: `Run_ATA_Pilot.cmd` → PowerShell → `ATA_Controller.exe`, the
reviewed controller frozen with its **own** Python runtime (NumPy, SciPy; no StatExplore code), then the independent
review. It finds the three pinned archives by size + SHA-256 in the kit folder, its parent or Downloads, uses the QA
portable extracted next to the kit, checks the QA exe and every QA build file, verifies all bundled R files, and
writes `results\ATA_Pilot_*.zip`, `*.review.txt` and a transcript. No Python, R packages or downloads needed.
Expected-value data and reference code are only in the controller, never in the application worker.

## 7. Not done / open

- Adapter acceptance (ATA-G1…G6) is the independent reviewer's and owner's decision; this is developer evidence only.
- ATA-008: decision on PF034C-R1 requested; until then `BLOCKED`.
- Remaining A1 contract items per case (effect-size CIs, post-hoc, predictions, warning policy, native covariance
  for ATA-005/006) are not yet in the controller.
- A3 installed-path GUI workflows, A4 offline / performance, clean-machine install (owner-approved deferral) — NOT RUN.
- Only one Windows machine (the development PC) was used.
