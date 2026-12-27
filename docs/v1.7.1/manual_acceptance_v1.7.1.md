# StatExplore 1.7.1: manual acceptance plan for the portable application

This plan belongs to the **v1.7.1 corrective candidate** (metadata `1.7.1`, no candidate label). It is shipped with the
acceptance kit. The plan of v1.7.0 (`docs/v1.7.0/manual_acceptance_v1.7.0.md`) and the earlier ones stay unchanged as history.
Values marked `@@BUILD` are filled from the frozen build.

Differences from v1.7.0: acceptance contract `SX-ACC-1.7.1-1` (= `SX-ACC-1.7.0-1` unchanged + case X171); ATA adapter 0.12.1
(contract and runtime rule unchanged); runner F171 `1.0.0-F171.0`; performance revision PERF171-REV-1; three new operator items
(§2.32 – §2.34). Nothing qualified on v1.7.0 (build `3d2316f9`) is transferred. The owner's offline round stays
**OWNER_DEFERRED** (OWN-170-10) and is never reported as PASS. Matched timing and the real-Excel checks are owner-run and
**PENDING_OWNER** until they have run on the final Windows portable (`docs/v1.7.1/OWNER_ATTENDED_STEPS_v1.7.1.md`).
The owner authorized the release with these owner checks open (OWN-171-20); none of them is reported as a pass.

Four kinds of evidence are kept apart: automated offscreen runs, automated runs on the real display, operator steps on the real
display, and owner-attended steps. An offscreen result never counts as a real-display result.

## 0. Identify the candidate

| Where | Expected |
|---|---|
| Window title (no project open) | `StatExplore 1.7.1` (no candidate label) |
| `StatExplore\_internal\statexplore\_build.json` | `"version": "1.7.1"`, `"candidate": null`, `"clean": true`, `"commit"` = the build commit bound in the runner (`BINDING_F171.json`, `@@BUILD`) |
| Status bar after start | `R ready: R version 4.6.2` |
| `StatExplore.exe` SHA-256 | = `exe_sha256` of the kit's `expected_build.json` = the bound value (`@@BUILD`) |
| Portable ZIP / kit ZIP | `StatExplore-1.7.1-portable.zip`, `StatExplore-1.7.1-Acceptance-Kit.zip`: SHA-256 = the `SHA256SUMS.txt` of the release |
| Bundled runtime | unchanged since v1.7.0 (163 R packages): the ATA runtime pin of CANDIDATE_INVENTORY_1.7.0 verifies |
| Teaching library | unchanged since v1.7.0 (same manifest pin in the kit) |

If any of these differ, stop: this is not the candidate under qualification.

## 1. Automated parts (run first)

### 1.1 Acceptance kit `SX-ACC-1.7.1-1` on the real display

`Run_Acceptance.cmd "<portable folder>\StatExplore\StatExplore.exe" -RealDisplay`. Contract `SX-ACC-1.7.1-1`: **551
mandatory checks and 12 measurements** = the 532 checks and 12 measurements of `SX-ACC-1.7.0-1` unchanged (every id,
threshold, pin and semantic; removing X171 reproduces the v1.7.0 digest, `tests/test_v171_kit.py`) + the 19 checks of
case X171.

| Case | Checks | Covers |
|---|---:|---|
| X171 | 19 | AUD170-001: an item without any value in one group is reported by item and group (both groups tried), one value blocks, 300 values and the pairwise-overlap control are accepted with every FIML row; AUD170-002: finite 1e200 / 1e-200 scaling without an exception or a false singularity, a genuine singularity still reported; the unchanged data give the identical fit afterwards; Stop while queued, R starting, data preparation, active fit, answer not shown yet and invariance, then the identical fit and a saved project; six factors x six items: legible diagram, zoom / fit / reset / resize, complete SVG / PDF / PNG |
| S170 | 23 | unchanged from `SX-ACC-1.7.0-1` (see `docs/v1.7.0/manual_acceptance_v1.7.0.md` §1.1) |
| X163, X162, X161, V16, G16, I16, A16, W16, N1 and every earlier case | 509 | unchanged from `SX-ACC-1.6.3-1` (see `docs/v1.6.3/manual_acceptance_v1.6.3.md` §1.1) |

Pass condition: exit code 0, **551 / 551 PASS**, and the summary line `File dialogs: ...` shows **0 Qt widget dialog
interaction(s)** (F140-QUAL-04). Offscreen the nine N1 checks are BLOCKED and the run cannot pass. Also run
`Run_Acceptance.cmd "<exe>" -NativeDialogs` once (standalone N1, 9 / 9) and keep both result sets. WLSMV robust SE /
test statistics and bootstrap intervals are not compared by S170 (its evidence says so; DEV-170-B02 / DEV-170-02).

### 1.2 ATA adapter

ATA adapter **0.12.1**, `ATA-CONTRACT-1.11.0` unchanged (57 cases). Only the expected application version changed. The 0.12.0
archives of v1.7.0 replay with `--legacy` and are refused as current. Run the
runtime pin bound to the frozen bytes, the frozen pilot and a killed pilot through the kit controller, and the
configured suite (`tools/ata_configured/run_configured_suite.bat`, `ATA_REQUIRE_FROZEN=1`, `ATA_X21_LIVE=1`; at least
500 testcases). Reconciliation must read `ACCOUNTED (QUALIFICATION RUN)`.

### 1.3 Qualification runner, suite of record, numerical and stress checks

Runner F171 `1.0.0-F171.0` is bound to the frozen candidate. Q1 (97 stages) runs from a runner root of **at most 6
characters** (FREEZE163-02 successor rule: v170_kit and v171_kit are the deepest nested stages); Q2 (47 stages) and the owner rounds
allow 20. The suite of record is run from a clean source extract with **both** R addition libraries
(`--extra-lib <v1.6.0 additions> --extra-lib <v1.7.0 additions>`); it includes the v1.6.4 correction tests, the
independent oracle comparisons, native R replays, the million-row / repeated-fit / cancellation stress tests and the
FREEZE163-03 interruption demonstration on a real stage (stop file `STOP_F171`, cleanup, resume, sealed attempts). Then
Q2 on the same frozen bytes. The results go into `docs/v1.7.1/closure_tracker_v1.7.1.csv`. These are operated by the
runner, not by this plan.

## 2. Real-display operator steps (G2) and the owner's real-Excel checks (G4)

Items 2.1 – 2.22 are the v1.6.1 items, unchanged (`docs/v1.6.1/manual_acceptance_v1.6.1.md` §2). Item 2.23 is the
owner-run real-Excel checklist (below). Items 2.24 – 2.31 are the v1.7.0 items of the page "CFA / SEM" (after "Factor
Analysis"); items 2.32 – 2.34 are new in v1.7.1; use the handoff synthetic controls shipped with the kit inputs (`continuous.csv`, `missing.csv`,
`ordinal.csv`, `paths.csv`, …) and record a redacted screenshot per item.

| # | Item | Automated evidence (not a substitute) | Step on the real display |
|---|---|---|---|
| 2.23 | Real Excel checks C1 – C6 (owner-run) | X163.date.*, `tests/test_v164_aud163.py`, `make_excel_checklist_v171.py` | `EXCEL_CHECKLIST_v1.7.1.md` (one text, generated; in the owner bundle as `inputs\excel\EXCEL_CHECKLIST_v1.7.1.md`). C6: a cell `2020-01-01T10:00+01:60` is refused with `[d03.reshape.invalid_spec]` and nothing is written; the `+02:00` control gives 3,600 s |
| 2.24 | Builder → diagram → syntax round trip | S170.A03, `tests/test_v170_gui_model.py` | Open `continuous.csv`; build two correlated factors in the builder; Apply. The diagram shows both ellipses, the indicators and a residual circle per indicator; the syntax view shows the same model. Edit a loading label in the syntax view and apply: the builder and diagram follow. Undo and redo restore each step |
| 2.25 | Refused edits keep the model | S170.A02 | In the syntax view type `y ~ A:B` (latent interaction), then `system("x")`, then a cycle `a ~ b; b ~ a`: each is refused with id, reason and alternative; the previous model and the typed text stay; nothing is fitted |
| 2.26 | Data checks and ID columns | S170.A02, `test_v170_gui_review1.py` (G-3) | With `missing.csv`: the pre-flight shows imported N, analysis N (listwise 1,080; FIML 1,200) with the reason and per-group counts (540 / 540). A column named like an ID or holding consecutive integers cannot become an indicator without explicit confirmation; an ordinal item starts "not declared" |
| 2.27 | Fit, results and stale marking | S170.B02 / A03 | Fit ML: results banner "Current result", fit table names the variant (standard / scaled / robust). Change one indicator and the banner says "Previous results — model changed"; exporting that result is refused (`sem.state.stale`). Edit a data cell: "data changed". Refit: current again |
| 2.28 | Estimator switch never changes missing-data handling | G-2 | With FIML selected, switch ML → WLSMV: FIML stays selected with a note and Apply is refused with the reason; nothing is silently changed to listwise |
| 2.29 | Cancel | S170.E03, `test_v170_gui_fit.py` | Start a fit on a large model and press Stop: nothing is recorded, the previous result stays, no R process remains (Task Manager), the buttons return to idle |
| 2.30 | Diagrams and exports | S170.E01 | On a fitted model: unstandardized and standardized diagrams with legend, explicit residuals and readable labels at default zoom (zoom / fit view work; keyboard: Tab / Space / arrows / Delete on nodes); export the publication bundle: SVG / PDF / PNG, table, narrative and manifest open; the worked example is labelled synthetic and not a validated measure |
| 2.31 | Save / reopen and R views | S170.E02 | Save the project, close, reopen: model, binding and current / previous state are as before; open the five R views of the result (complete, educational, visualization, sensitivity, design); a previous result is labelled PREVIOUS inside each view |
| 2.32 | Item without answers in one group (AUD170-001) | X171.coverage.* | Open `continuous.csv`, set every `a1` value of group B to missing, two correlated factors, group `group`, ML with FIML. The data check names `a1` and group B and does not show the "No … problems found" line; N stays 1,200. Restore the data: the check is clean and the model fits |
| 2.33 | Stop in every phase (R170E-P3-5) | X171.stop.*, `tests/test_v171_stop*.py` | Press Stop while the model is prepared, while R runs and while the result is delivered: no cancelled run becomes the current result, the previous result stays, the button shows the real state, the next fit works |
| 2.34 | Large diagram (R170G-7-LABELS) | X171.diagram.*, `tests/test_v171_stop*.py` | Six factors with six items each: zoom and move until the labels can be read, resize the window, reset the view; SVG, PDF and PNG exports are complete at the edges; a small model still looks right |
| 2.35 | Units of the variables (PRE-F1, PRE-F2) | `tests/test_v171_pre_fits.py` | Fit two correlated factors on `continuous.csv` with ML. Multiply `a1` by 700 in a copy of the file and fit again: chi-square, df and fit indices are the same at the shown digits, and z values too; only the numbers in the units of `a1` change |
| 2.36 | Limit on a parameter (NUM-6) | `tests/test_v171_num_constraints.py` | Label a loading `l2` and add `l2 > 1.2` with ML: the estimate respects the limit and the result says that it lies on it and is not interpretable. With `l2 > 0` the result equals the fit without the limit |
| 2.37 | Robust indices, WLSMV, two groups (NUM-1) | `tests/test_v171_num_withhold.py` | `ordinal.csv`, items ordinal, WLSMV, group `group`: robust CFI and TLI are not reported and the reason is shown; the scaled values are there |
| 2.38 | Saved 1.7.0 results | `tests/test_v171_pre_stored.py`, `test_v171_num_bound.py` | Open a 1.7.0 project with such a result: the notice is shown in the result view and in the report; after a refit it is gone |

Known limitations to note, not to fail: diagram node positions are kept for the session only.

## 3. Offline (G4) — OWNER_DEFERRED (OWN-170-10)

The owner deferred the offline checks on 2026-12-24 ("skip the offline checks for now"). The runner's offline round
(F171, contract `contracts/offline_f171.json`; A1 rehearsal on the published v1.6.3 portable, A2 candidate round with
scoped temporary outbound-block rules, a positive network control, cleanup and restoration proof, the general firewall
never disabled, one UAC prompt and an attended 20 s GUI smoke) stays in the owner bundle unchanged for a later run. Until
then it is recorded as **OWNER_DEFERRED** (closure tracker V171-16), never as PASS, and the release notes
disclose it.

## 4. Matched performance (G4; OWN-170-08) — owner-run, mandatory

**To be confirmed by the owner before any run: the timing target and the optional block.** PERF171-REV-1 = PERF170-REV-1
with the final v1.7.1 portable as the proposed target: the official v1.4.0 / v1.5.0 / v1.5.1
portables (required baselines; every hash verified against the official sums) and the frozen candidate, 2 warm-ups + 20
measured repetitions in attended idle blocks, thresholds and comparison rules unchanged; the new-only workloads
calibrated then timed in their own blocks; no CFA/SEM workload is added. Before any block the owner confirms
the target (PERF171-C1) and whether the **optional** historical v1.6.3 block is run (PERF171-C2; reported separately,
never substitutes a candidate result). Never run unattended. Exact owner commands: the owner bundle.

## 5. Deferred and not claimed (never reported as PASS)

Installer publication and installed qualification, physical display scaling, accessibility audit and clean-machine
installation remain deferred (v1.8 roadmap, OWN-170-04), kept separate from G4. Latent moderation is deferred and
refused (OWN-170-01). The offline round is owner-deferred (§3). They are recorded as deferred, not PASS.

## 6. Recording sheet

| Item | Status (PASS / FAIL / BLOCKED / PENDING / PENDING_OWNER / OWNER_DEFERRED) | Evidence file | Notes |
|---|---|---|---|
| §0 identity | | | |
| §1.1 kit real display 551 / 551, 0 widget dialogs | | | |
| §1.1 N1 standalone 9 / 9 | | | |
| §1.2 ATA configured (>= 500) + frozen pilot + killed pilot | | | |
| §1.3 Q1 (root <= 6), suite of record (both R libraries), stress, FREEZE163-03 interruption, Q2 | | | |
| §2.1 – §2.22 | | | |
| §2.23 C1 – C5 (v1.6.3 cases) | | | |
| §2.23 C6 AUD163-001 `+01:60` refused, no write; `+02:00` control 3,600 s | | | |
| §2.24 round trip builder / diagram / syntax, undo / redo | | | |
| §2.25 refused edits keep the model | | | |
| §2.26 data checks, analysis N, ID columns, ordinal "not declared" | | | |
| §2.27 fit, variants named, stale marking, stale export refused | | | |
| §2.28 estimator switch keeps FIML, Apply refused | | | |
| §2.29 cancel, no orphan R process | | | |
| §2.30 diagrams, keyboard, publication export, synthetic label | | | |
| §2.31 save / reopen, five R views, PREVIOUS label | | | |
| §2.32 item without answers in one group | | | |
| §2.33 Stop in every phase | | | |
| §2.34 large diagram, exports | | | |
| §3 offline A1 / A2 | OWNER_DEFERRED (OWN-170-10) | | |
| §4 owner confirmations PERF171-C1 / PERF171-C2 | | | |
| §4 matched performance (four versions) | | | |
| §4 new workloads (calibration + timing) | | | |
| §4 optional v1.6.3 historical block (separate) | | | |
