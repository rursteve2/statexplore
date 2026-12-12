# StatExplore 1.4.0 — consolidated acceptance kit (Milestones A–D, v1.4.0 final qualification)

One unattended run covers the automatable part of owner tests 55–61, the owner's R diagnostic (NUM/ID/SEL/SUM) on the
verifier this build generates, the realized analysis-view identity case (AUD136-01) and the Alpha.3 case A3 (new
methods against independent R, saving / backups / recovery, cancellation) and the Alpha.5 case A5 (Milestone C + D
workflows: screening, assistant, Visualization Studio drawings, binding, AMD Poisson / BY), the Alpha.6 case A6 (the
alpha.6 corrections), the Alpha.7 case A7 (the alpha.7 corrections), the Beta.1 case B1 (the pre-beta corrections), the Beta.2 case B2 (the consolidated Beta.2
corrections, including deterministic replays of the BETA1-AUD race findings inside the application) and the Beta.3 case
B3 (the Beta.3 final corrections: C23 adjusted residuals, multinomial fitting rule 2, fit budget inside a bootstrap
draw, the code window after a project switch) and the v1.4.0 final case F1 (B3-MAN-01 Johnson-Neyman ownership across
Teaching requests, B3-MAN-02 term-structure interpretation, B3-MAN-03 the visible PRED-NO-ROWS refusal, B3-MAN-04 the
16,000-row validation replay exported through the real Validation panel).
Run it once and upload one ZIP.
This kit belongs to ONE build: `expected_build.json` names its version, build commit and the SHA-256 of its
`StatExplore.exe`.

## Run

1. Extract `StatExplore-1.4.0-portable.zip` (stable 1.4.0 metadata; no candidate label) into its own folder (the portable application is the primary
   acceptance target; no installation is needed).
2. Extract this kit anywhere (paths with spaces or non-ASCII letters are fine).
3. Double-click **`Run_Acceptance.cmd`** and select `StatExplore.exe` inside the extracted portable folder, or run
   `Run_Acceptance.cmd "D:\path\StatExplore.exe"`. Add `-Quick` for 3 instead of 20 51C bootstrap draws (labelled as
   NOT a full release acceptance).
4. Wait (about 17 minutes on the developer's 4-core machine; quick about 10; case B2 alone about 1 minute, case B3 about 1 minute, case F1 about 2 minutes). Progress:
   `results\acceptance_live_*.log`.
5. Upload `results\StatExplore_v1.4.0_Acceptance_Results_<timestamp>.zip` — also when it reports FAIL.

The launcher runs exactly the executable you give it: an invalid path is an error (exit 2), never a fallback to an
installed or other copy; an executable whose SHA-256 is not the one in `expected_build.json` is refused (exit 3); a
missing bundled R is refused (exit 4). The application then checks the build id, the executable SHA-256 and that the R
and R library it uses are the ones bundled with that executable.

The run uses the R that ships with StatExplore. It installs nothing, needs no network, uploads nothing.

## Fail-closed contract (AUD136-03 / AUD136-04)

- **Fixtures are verified before R starts.** The trusted SHA-256 values are compiled into the application (the
  release pin); `fixtures_SHA256SUMS.txt` here is only an informative copy and is compared with the pin. A changed,
  missing, substituted or extra-named fixture stops the run before anything is fitted (zero fits) with the expected
  and observed SHA-256 in `fixture_preflight.json`. The run works on hashed copies in a private folder; the files in
  `fixtures\` are never changed.
- **Coverage is predeclared.** Every check has a stable id (`case`, `check_id`) in a versioned inventory
  (`SX-ACC-1.4.0-1`, 345 mandatory checks + 12 measurements: the 330 mandatory checks and 12 measurements of
  `SX-ACC-1.4.0b3-1` (beta.3) unchanged + the 15 checks of case F1; `SX-ACC-1.4.0b3-1` = 330 mandatory checks + 12
  measurements: the 307 mandatory checks and 12 measurements of `SX-ACC-1.4.0b2-1` unchanged + the 23 checks of case B3; `SX-ACC-1.4.0b2-1` = the 276 mandatory checks and 12
  measurements of `SX-ACC-1.4.0b1-1` unchanged + the 31 checks of case B2; `SX-ACC-1.4.0b1-1` = the 255 checks and 10 measurements of
  `SX-ACC-1.4.0a7-1` unchanged + the 21 checks and 2 measurements of case B1; `SX-ACC-1.4.0a7-1` = the 232 checks and 10 measurements of
  `SX-ACC-1.4.0a6-1` unchanged + the 23 checks of case A7; `SX-ACC-1.4.0a6-1` = `SX-ACC-1.4.0a5-1` (209 checks) + the 23 checks of case A6;
  `SX-ACC-1.4.0a5-1` = `SX-ACC-1.4.0a3-1` + the 24 checks of case A5). Exit 0 only when every requested case ran to completion
  and every mandatory check id was recorded exactly once and passed, with no unexpected or duplicate check. A silent
  case, a missing / duplicate / unexpected check, an unknown or empty `--only`, a crash, FAIL or BLOCKED all give exit 1.
- **Negative controls name their reason.** A tamper counts as rejected only when the generated script exits nonzero AND
  its check table names the expected failing check; a deliberate syntax error is recorded as a crash, not a rejection.
- **Timings are measurements** (`measurements.csv`), never a PASS.

## What the ZIP contains

| File | Content |
|---|---|
| `summary.md` | overall verdict and why, PASS / FAIL / BLOCKED per case against its declared count, measurements |
| `results.csv`, `results.json` | one row per check: case, check_id, check, expected, actual, tolerance, kind, status, evidence |
| `coverage.json` | contract version, requested / attempted / completed cases, inventory, coverage errors |
| `measurements.csv` | timings and memory (evidence only) |
| `fixture_preflight.json` | per fixture: pinned and observed SHA-256, source and staged paths, status |
| `environment.json` | version, build, executable and Rscript SHA-256, R and package versions, R library, OS, CPU |
| `run.log`, `logs\` | the run's log and the raw output of every Rscript run |
| `artifacts\` | every export, reproduction script and `validation_check_results.csv` produced |
| `SHA256SUMS.txt` | SHA-256 of exactly the files in the ZIP (`OMITTED_FILES.txt` lists any file left out, with its hash) |

Execution kinds (column `kind`): **app+R** the application ran real R fits (same code as the GUI, no window);
**oracle-R** an independent R calculation written in the kit (lm/anova/pf, geepack, t.test); **app** application
logic without R; **script-R** a script exported by the application, run in a fresh Rscript.

## Cases

| Case | Objective | Automated here |
|---|---|---|
| D | Owner R diagnostic | NUM-01..09, ID-01, SEL-01..03, 17 extra controls, SUM-01..07 (each tamper must fail its named check), syntax-error control |
| I | Realized analysis-view identity (AUD136-01) | same nominal holdout / different realized mask in both orders, worker reuse / reload / generation, failed read / prepare, provenance binding, reimport, filter / derived / coding / row-order changes, enforced raw immutability incl. no writeable alias of the installed values (AUD140A1-01: the import-cached column array, an array of the frame handed in, read-only base chain), save / reopen, schema-3 records unverified; real-R t on views a, b, a vs t.test on the exact worker CSV (10.2 / 10.8 / 10.2, sample ids) |
| 55 | Extreme tails, bootstrap, reproduction, exact identity (AUD136-02) | 55L log10 p vs lm+pf oracle, ranking, AMD validation export → fresh Rscript, 3 field tampers, consistent leading-zero relabel / merge / one-field / missing / duplicate / extra manifest rows (named exact-identity failures), syntax-error control, partial replay; 51C tails, separate whole-model / joint families with their own denominators vs an independent log-domain adjustment, bootstrap #17 in 20/20, reproduction, cluster and within-cluster relabels |
| 56 | 48D GEE and QIC | geepack oracle vs owner QIC, fitted working correlation per structure (both orders), QIC/QICu/CIC, no AIC, transfer, same-view cache reuse |
| 57 | 52D refusal, linked new search, save / restart / resume | fit-rules-3 refusal, unverified legacy identity, restart 5/15 → save → reopen → resume → 15/15, original unchanged; workbook sheet A vs B |
| 58 | Null13 minimum and cumulative scope | min-3 focal refused, subsets = 3, 5 + 10 = 15 cumulative, pools, ADAPTIVE label, trace, ledger, reproduction |
| 59 | 50 / 50E historical audit and export | historical block, legacy context, 50E differs; reused folder + consent; holdout seed 1 → 2 with real t-tests: app results and each bundle vs the t.test oracle and the documented split (exact training rows) |
| 60 | 53A space, cancellation, budgets | 147,713,444 without materializing, budget 100, fixed #50, cancellation (latency measured), pre-cancelled cached run, exact cap / cap−1 + reproduction |
| A3 | Alpha.3 additions (new in SX-ACC-1.4.0a3-1) | Poisson GLM and HC3 robust SE vs independent R (glm; sandwich formula written in base R), Research Design two-sample t vs `power.t.test(strict = TRUE)`; validated save under an injected read-back failure and a truncated write (previous file byte-identical, no temporary file), 3 rolling backups, autosave recovery copy (offered, reopened, cleared), 25 open / save cycles with identical identities, a 100k-row project; a 2000-draw bootstrap of 100k rows cancelled while running (worker killed, no orphan Rscript, next analysis correct); save / open / cycle times and cancellation latency measured |
| A5 | Alpha.5 C + D workflows (new in SX-ACC-1.4.0a5-1) | Synthetic data generated in the case (bytes pinned: A5.fixtures). Screening family (Pearson / Welch, per-test missing values, a refused constant) under BH / BY / Holm / Bonferroni vs independent R (p, n, p.adjust) and exact arithmetic, hypothesis / family ids by the documented rule, duplicated row / record / transfer refused; Guided Assistant c07-2 paths and whole tree; Visualization Studio: codes sharing a label, histogram values on bin edges, the ACTUAL ggplot2 and base R drawings compared tuple-wise with independent R values, export manifest SHA-256 / verification / PNG size, consent refusal, fitted lm line and band vs R predict; binding verdicts (verified / mismatch / unverifiable) and the Studio's refusal; AMD Poisson search with Benjamini-Yekutieli families (ids, sizes, exact BY, 9 LR statistics vs R glm) |
| A6 | Alpha.6 corrections (new in SX-ACC-1.4.0a6-1) | Synthetic data generated in the case (bytes pinned: A6.fixtures), real R fits, pinned reference data embedded in the application (a genuine alpha.5 typed record; rows of the external A6-MEQ-1 PowerTOST / TOSTER campaign) and the project of fixture 50. Binding: valid verified, missing / empty / absent script fingerprint unverifiable, changed script mismatch, historical layout reloads unverifiable (EXT-A4-07); typed schema round trip (0.10 at alpha.6; the current schema, 0.11 since beta.3) and the genuine 0.9 record still reads (EXT-A5-03); tenfold exposure and non-PSD covariance refused (EXT-A3-03); extra incomplete drawn record refused (EXT-A4-01); same row ids with different data not compared (EXT-A5-01); overflowing grid refused before R, edited native grid output refused (EXT-A5-02); fold roster verified, duplicate / leakage refused (EXT-A4-21); ANOVA group n / mean / SD from complete cases (EXT-A5-04); 10**400 and Boolean design inputs refused (EXT-A3-07); proportion MDE below 5 expected events refused (REQ-12); mean TOST / noninferiority power and minimal n vs PowerTOST / TOSTER (decision 1); C56 supplement of a two-group svyranktest (decision 3); centred quadratic default on the Mixed page, raw API (decision 4); over-long export destination refused before writing (EXT-A5-06, Windows path rule enforced for the check); AMD Poisson exposure carried into the full analysis (REQ-01); flexplot refused for fitted payloads by the API (A6-I01) |
| A7 | Alpha.7 corrections (new in SX-ACC-1.4.0a7-1) | Synthetic data generated in the case (bytes pinned: A7.fixtures), real R fits, independent values computed in the kit (Python / SciPy, and base R / ordinal / nnet refits: kind oracle-R) and pinned reference data embedded in the application (the genuine alpha.3 ATA-108 result; the alpha.6 Research Design values). Visualization Studio on a real main window in the application's own Qt (offscreen during the run; only the modal dialogs are answered by the kit): the Save button CLICKED and Ctrl+Shift+S open the naming dialog and save, cancel / blank name save nothing, a Boolean name is refused, favourite by button and Ctrl+D, project save then a NEW window restores the names, the favourite and the exact plots with nothing refitted (EXT-A6-01); a drawing alone is a plot-metadata-only change with its own prompt, an analytical change gets the generic prompt (decision 8); the historical ATA-108 band without covariance stays readable with its band withheld, the edited bound 1048.38621272 and other impossible bounds are refused, a fresh robust band is verified and drawn (EXT-A3-03); invalid Research Design inputs are DesignError refusals and the reference values are unchanged (EXT-A3-07); the 8 adverse partition controls are refused with their check ids and valid plans pass (EXT-A4-21); ordinal / multinomial AMD validation probabilities and metrics vs independent refits and recomputation (decision 1); Gamma / longitudinal exposure refused, the offset exactly once (decision 2); spline lm prediction / PI and clm class probabilities vs independent refits, PI refused for non-lm classes (decision 3); RM ANOVA cell descriptives vs independent values |
| B1 | Pre-beta corrections (new in SX-ACC-1.4.0b1-1) | Synthetic data generated in the case (bytes pinned: B1.fixtures; project B = project A with the outcome + 100 exactly), real R fits, independent values computed in the kit (NumPy / SciPy OLS, and base R / ordinal / numDeriv refits: kind oracle-R). Teaching Studio on a real main window (offscreen; only the modal dialogs, file dialog and code window are answered by the kit): same-project positive control (draw, View Code, Save graph, Add to comparison set); a real project switch A to B clears the graph / report / code / save and every action is guarded even with forced buttons or an old output put back, nothing is fitted; Add to comparison set in B carries none of A's model origin; a delayed A completion and its late error after the switch are dropped; an explicit Draw in B is recorded in B with B's exact numbers (independent OLS, intercept + 100, same interaction, different image, no data mutation) (EXT-A7-03); the isolation audit on Exploratory Data Analysis and Model Comparison: a real A computation completed after the switch is not shown or recorded, an explicit B request is (EXT-A7-03); NaN / infinite / Boolean / text held values, invalid confidence levels, unknown mode / backend / format / axes refused with TeachingInputError before any worker, also typed in the real widget; valid controls draw the exact predictions and CI (EXT-A7-01); Example Finder: neutral / negated / missing messages not flagged, positive messages and a real unequal-variance ANOVA flagged, also through the Finder button (EXT-A7-02); GLMM / CLMM / mmrm (workflow A and B) / survey AMD validation refused with stable ids and the deferral text, nothing sent to R, an eligible Gaussian search still validates (42A-02); spline lm standardized means / contrast / slopes and a clm standardized class contrast vs independent R refits, a 20,001-row fit refused PRED-NO-ROWS before R (42A-03); a 16,000-row validation bundle replayed directly with Rscript and through source(): identical check results and stdout, direct run within 3 x source + 10 s (both times measured), the launcher inert under source() (A7-P01) |
| B2 | Beta.2 corrections (new in SX-ACC-1.4.0b2-1) | Synthetic data generated in the case (bytes pinned: B2.fixtures), real R fits, independent values computed in the kit (NumPy ML / least squares, exact Fisher enumeration, own Taylor FPC variance, and fresh-R index / survey references: kind oracle-R). Race defects are replayed DETERMINISTICALLY in a real main window (offscreen): a barrier holds the real background import (File > Import on the real thread pool) and a timer step inside the real modal dialog releases it, waits until the project really is B and only then answers; worker submissions and search launches are recorded. Compare approaches answered after the switch (B other values; A's own file again): nothing fitted or added, a same-project data change refused, positive control = one real comparison in A, a late completion not recorded (BETA1-AUD-01); Large search (a real 1,149,016-model space) and New search from this one answered Yes / No after the switch: nothing launched or added, the parent unchanged; positive controls launch once (BETA1-AUD-02); validation export with a switch inside the folder dialog or the consent question writes nothing, a same-project record completing inside the dialog is not a retarget, positive exports with and without data (BETA1-AUD-03); edits made while an import runs get a renewed prompt (Cancel keeps them, Save writes A.sxp then opens), a clean import opens without a prompt, only the newest of two imports opens (BETA1-AUD-04); an explicit event / reference of A is not carried into B even after an invalid editor, the fit in B models B's default event (independent ML fit), explicit 'No' kept in A (BETA1-AUD-06); R Console import and Discovery candidate actions after a switch refused, positive controls (systemic audit); multinomial bootstrap coefficient estimands stated UNAVAILABLE in the record, manifest and status file, the fresh-R replay reports NOT APPLICABLE with every supported check PASS, an altered status fails its named check, a binary contrast keeps per-coefficient rows (BETA1-AUD-05); Fisher Monte Carlo on 2 x 2 labelled exact (B2-STAT-D01); failed mediation draws counted vs matched draws (B2-STAT-D02); categorical-coded / count / fraction FPC designs vs own and fresh-R references, invalid FPC refused before R, categorical-coded weight (B2-STAT-D04); stale temp cleanup past a folder and a read-only temp (B2-HIST-D01) |
| B3 | Beta.3 corrections (new in SX-ACC-1.4.0b3-1) | Synthetic data generated in the case (bytes pinned: B3.fixtures) and two genuine beta.2 records embedded in the application (an assoc_table typed record, schema 0.10; a multinomial search under fit rules 4 with its validation record; SHA-256 verified at use), real R fits, independent values computed in the kit (closed-form residuals, a Newton-Raphson multinomial maximum likelihood on centred / scaled columns) and a fresh Rscript (chisq.test()$stdres: kind script-R). Adjusted standardized Pearson residuals = fresh R (rel 1e-12) and the closed form (rel 1e-10) on 3 x 4 and 2 x 2 tables, identical under chisq / Yates / Fisher / Fisher Monte Carlo, zero cell, renamed categories permuted, swapped roles transposed, a zero-margin category omitted, typed record 0.11 recorded and read back after save / reopen, the beta.2 record read as not_recorded (never recomputed), the export replayed in fresh R (C23); multinomial fits on ill-scaled predictors and at a scale ratio of 1e8 within the PF024 tolerance and 1e-6 SE of the reference, K = 4 Type II LR = reference deviance differences, a fault-injected fit not at the maximum flagged multinom.fit.not_at_mle, the beta.2 search kept as history, its candidate script reproduced under its original rule only and its validation record replayed by its stored script, fit rules family scoped (B2-STAT-D03); fit budget exhausted inside a bootstrap draw: PARTIAL with exact counters, fresh-R replay with the fit-budget checks, the budget draw relabelled fitted fails its named check, multinomial variant with the estimand unavailable, cap = total cost COMPLETE (B2-VAL-O01); the View Code window of a result in A writes nothing after a real background import opened B (window open, inside its folder dialog, inside its .R dialog), positive controls save (B3-ISO-01) |
| F1 | v1.4.0 final corrections (new in SX-ACC-1.4.0-1) | Synthetic data generated in the case (bytes pinned: F1.fixtures; the B1 / B2 / B3 files it reuses keep their pins, plus `f1_labels.csv`; F1.fixtures also verifies the embedded genuine beta.2 project shipped in `fixtures\` for the manual D03(2) step), real R fits, independent values computed in the kit (NumPy OLS + SciPy t Johnson-Neyman interval, a native lm() in R) and fresh Rscript runs (kind script-R). Teaching Gaussian continuous moderator then binary categorical-moderator draws on b2_iso_a / b2_iso_c in ONE worker: the Gaussian result has its own JN (= the independent interval), the binary results carry no JN value, table, sentence or typed payload, also in reverse order; the persistent R session keeps no request objects; the exported teaching script in a fresh Rscript equals the session (B3-MAN-01); the additive b1_d10 spline lm has no interaction claim and no per-unit reading of its basis coefficients (coefficients = native lm), the ill-scaled multinomial RRR reads 3.570e+45, the C23 interpretation names the largest residual 2.644 (r1 / c1) with no "small association" (B3-MAN-02, §3); Visualization Studio on a real main window (offscreen): the 20,001-row refusal visible at result level with [PRED-NO-ROWS] and no worker request, cleared on selection / project switch, the 20,000-row boundary eligible with a 180,000-prediction grid from the stored basis and 240,000 refused PRED-BUDGET before R, default grid ends = observed min / max without a false extrapolation note (B3-MAN-03, §3); the owner's 16,000-row Gaussian main\|x1 bootstrap B = 1 validated and exported with data through the real Validation panel, replayed directly and through source() with zero FAIL and identical results, draw identity = its last coefficient record, the beta.3 identity put back fails `bootstrap draws: coefficient`, multinomial coefficient estimands NOT APPLICABLE, alias-free labels for numeric-looking and ':' levels (B3-MAN-04, §3) |
| 61 | 54B 100k and sorting | identity budget, 15 fits on 100,000 rows, 2 BH-significant, planted pair = independent lm oracle, ordered by the adjusted log-tail field, adjusted log p = independent BH, family-specific raw vs adjusted order, no literal 0; wall time and memory measured |

## Fixture for a manual step only

`fixtures\beta2_multinomial_ill_scaled.sxp` (SHA-256 `32987487fc74f6ba3fd6d04954f51a9842101242c2c3f26aab39da63ca028a35`,
pinned in the application as `contract.MANUAL_FIXTURES`) is the genuine beta.2 project the manual's D03(2) step opens by
hand. No case reads it. The kit builder writes it from the application's own SHA-256-verified copy; the run's preflight
hashes it and records it in `fixture_preflight.json` ("manual"), and a changed copy stops the run like a changed fixture.

## Real display and native file dialogs (v1.5, F140-QUAL-04)

`Run_Acceptance.cmd "<path>\StatExplore.exe" -RealDisplay` runs the cases on the real Windows display. Qt then shows the
NATIVE Windows file dialogs; the kit never accepts them from inside the application (that crashed in COMDLG32 in
v1.4.0): a separate PowerShell process finds the dialog window of the application with Windows UI Automation, writes the
path into the dialog's own name / folder box and presses its own Open / Save / Select Folder / Cancel button (no
keystroke goes to the desktop). `dialog_routes.json` and the summary line "File dialogs: ..." state how every dialog
step was operated; an offscreen run says "Qt widget dialog ... NOT a native-dialog test".

`Run_Acceptance.cmd "<path>\StatExplore.exe" -NativeDialogs` runs the native file-dialog checks (Import dataset, Save
project as, Open project, Reports > Export to folder, each also cancelled; 9 checks N1.native.*) on the real display
and writes `native_dialogs_summary_*.md` / `native_dialogs_results_*.json` into `results\`. Offscreen every N1 check is
BLOCKED. These are automated real-display checks, not a person's physical session. Leave the PC alone while they run
(about a minute; the windows close by themselves).

## Still manual

See `manual_acceptance_v1.4.0.md`: the GUI look of the same results (sorting clicks, dialogs, consent prompt,
new export folder message, responsiveness during the 100k search). Owner-approved deferrals stay open (not PASS):
clean-machine offline installation, installer upgrade provenance, physical display scaling.
