# StatExplore 1.7.0: real-display, CFA/SEM, real-Excel, offline, performance and residual manual acceptance plan for the portable application

This plan belongs to the **v1.7.0 CFA/SEM candidate** (metadata `1.7.0`, no candidate label), which also contains the
internal v1.6.4 corrections. It is shipped with the acceptance kit (`tools/make_acceptance_kit.py` copies
`docs/v1.7.0/manual_acceptance_v1.7.0.md`). The predecessor plans (`docs/v1.6.3/manual_acceptance_v1.6.3.md` and
earlier) are kept unchanged as history. Written before the freeze: values marked `@@BUILD` are filled from the frozen
build. Release follows OWN-170-09 only (qualified frozen candidate + Fable final review with zero open P0–P2).

Differences from v1.6.3: the acceptance contract is `SX-ACC-1.7.0-1` (= `SX-ACC-1.6.3-1` unchanged + case S170); the ATA
adapter is 0.12.0 (contract `ATA-CONTRACT-1.11.0` = 1.10.0 + ATA-228 … ATA-233); the runtime rule is
CANDIDATE_INVENTORY_1.7.0 (the v1.6.0 R library + lavaan 0.7-4, pbivnorm, quadprog, semTools 0.5-10); the qualification
runner is F170 `1.0.0-F170.0` with performance revision PERF170-REV-1; new real-display operator items for the
"CFA / SEM" page (§2.24 – §2.31); the real-Excel checks are §2.23 C1 – C6 (C6 = AUD163-001). The owner-run offline round
is **OWNER_DEFERRED** by the owner (OWN-170-10, 2026-12-24): it is not run now and is never reported as PASS. Matched
timing and the real-Excel checks stay owner-run and **PENDING_OWNER** until run on the final Windows portable
(`docs/v1.7.0/OWNER_ATTENDED_STEPS_v1.7.0.md`). Nothing qualified on v1.6.3 (build `45b4b87`) is transferred.

Evidence kinds are kept apart, as in v1.4.0 – v1.6.3:

- **Automated (offscreen):** the acceptance kit inside the frozen program with offscreen Qt and the source test suite.
  Never counted as a real-display or physical PASS.
- **Automated real display:** the same program on the real Windows display, driven by the kit; native file dialogs are
  operated from a separate UI Automation process. Reported as automated real-display evidence, **not** as a person's
  physical session.
- **Operator steps:** steps the operator performs on the real display and records with redacted screenshots and logs.
- **Owner-attended steps:** the real-Excel checks and the idle performance blocks (and, when the owner lifts the
  deferral, the offline round), run by the owner.

## 0. Identify the candidate

| Where | Expected |
|---|---|
| Window title (no project open) | `StatExplore 1.7.0` (no candidate label) |
| `StatExplore\_internal\statexplore\_build.json` | `"version": "1.7.0"`, `"candidate": null`, `"clean": true`, `"commit"` = the build commit bound in the runner (`BINDING_F170.json`, `@@BUILD`) |
| Status bar after start | `R ready: R version 4.6.2` |
| `StatExplore.exe` SHA-256 | = `exe_sha256` of the kit's `expected_build.json` = the bound value (`@@BUILD`) |
| Portable ZIP / kit ZIP | `StatExplore-1.7.0-portable.zip`, `StatExplore-1.7.0-Acceptance-Kit.zip`: SHA-256 = the private `SHA256SUMS.txt` |
| Bundled runtime | the v1.6.0 runtime unchanged + the v1.7.0 additions library (163 packages): the ATA runtime pin of CANDIDATE_INVENTORY_1.7.0 verifies (`INVENTORY_PIN_170`, bound at the freeze) |
| Teaching library | re-derived manifest pin of the kit (`TEACHING_LIBRARY_MANIFEST`, the SEM lessons SEM01 / SEM02 included) |

If any of these differ, stop: this is not the candidate under qualification.

## 1. Automated parts (run first)

### 1.1 Acceptance kit `SX-ACC-1.7.0-1` on the real display

`Run_Acceptance.cmd "<portable folder>\StatExplore\StatExplore.exe" -RealDisplay`. Contract `SX-ACC-1.7.0-1`: **532
mandatory checks and 12 measurements** = the 509 checks and 12 measurements of `SX-ACC-1.6.3-1` unchanged (every id,
threshold, pin and semantic; removing S170 reproduces the v1.6.3 digest, `tests/test_v170_kit.py`) + the 23 checks of
case S170.

| Case | Checks | Covers |
|---|---:|---|
| S170 | 23 | one check per tracker row A01–A03, B01–B08, C05–C08, D01–D04, E01–E03 + `S170.inputs.regenerated`: the six handoff synthetic controls and nine oracle inputs regenerated and hash-checked; estimates / SE / fit against the frozen independent references at the predeclared tolerances (algebra 1e-10; ML / MLR 1e-6; fit 1e-6 rel; WLSMV 1e-5; MLR scaled test vs `lavaan_yb_mplus`); refusals (latent interaction, ordinal FIML, nonrecursive, design settings); stale results never exported as current; E03 at 200,000 rows with cancellation and no orphan R process (Windows) |
| X163, X162, X161, V16, G16, I16, A16, W16, N1 and every earlier case | 509 | unchanged from `SX-ACC-1.6.3-1` (see `docs/v1.6.3/manual_acceptance_v1.6.3.md` §1.1) |

Pass condition: exit code 0, **532 / 532 PASS**, and the summary line `File dialogs: ...` shows **0 Qt widget dialog
interaction(s)** (F140-QUAL-04). Offscreen the nine N1 checks are BLOCKED and the run cannot pass. Also run
`Run_Acceptance.cmd "<exe>" -NativeDialogs` once (standalone N1, 9 / 9) and keep both result sets. WLSMV robust SE /
test statistics and bootstrap intervals are not compared by S170 (its evidence says so; DEV-170-B02 / DEV-170-02).

### 1.2 ATA adapter

ATA adapter **0.12.0**, `ATA-CONTRACT-1.11.0`: ATA-228 CFA ML, ATA-229 CFA MLR, ATA-230 ordinal WLSMV, ATA-231 latent
mediation, ATA-232 configural → metric invariance step, ATA-233 latent interaction refused (no estimates, 0 R requests);
the 1.10.0 cases unchanged; the 0.11.3 archives of v1.6.3 replay with `--legacy` and are refused as current. Run the
runtime pin bound to the frozen bytes, the frozen pilot and a killed pilot through the kit controller, and the
configured suite (`tools/ata_configured/run_configured_suite.bat`, `ATA_REQUIRE_FROZEN=1`, `ATA_X21_LIVE=1`; at least
492 testcases). Reconciliation must read `ACCOUNTED (QUALIFICATION RUN)`.

### 1.3 Qualification runner, suite of record, numerical and stress checks

Runner F170 `1.0.0-F170.0` is bound to the frozen candidate. Q1 (91 stages) runs from a runner root of **at most 6
characters** (FREEZE163-02 successor rule: v170_kit is the deepest nested stage); Q2 (45 stages) and the owner rounds
allow 20. The suite of record is run from a clean source extract with **both** R addition libraries
(`--extra-lib <v1.6.0 additions> --extra-lib <v1.7.0 additions>`); it includes the v1.6.4 correction tests, the
independent oracle comparisons, native R replays, the million-row / repeated-fit / cancellation stress tests and the
FREEZE163-03 interruption demonstration on a real stage (stop file `STOP_F170`, cleanup, resume, sealed attempts). Then
Q2 on the same frozen bytes and the register rows F001 – F011 of `docs/v1.7.0/register_v1.7.0.csv` are answered.
FREEZE163-02 / -03 are re-recorded as corrected only from that Q1 evidence (INT-170-09). These are operated by the
runner, not by this plan.

## 2. Real-display operator steps (G2) and the owner's real-Excel checks (G4)

Items 2.1 – 2.22 are the v1.6.1 items, unchanged (`docs/v1.6.1/manual_acceptance_v1.6.1.md` §2). Item 2.23 is the
owner-run real-Excel checklist (below). Items 2.24 – 2.31 are new in v1.7.0 (page "CFA / SEM", after "Factor
Analysis"); use the handoff synthetic controls shipped with the kit inputs (`continuous.csv`, `missing.csv`,
`ordinal.csv`, `paths.csv`, …) and record a redacted screenshot per item.

| # | Item | Automated evidence (not a substitute) | Step on the real display |
|---|---|---|---|
| 2.23 | Real Excel checks C1 – C6 (owner-run) | X163.date.*, `tests/test_v164_aud163.py`, `make_excel_checklist_v170.py` | `EXCEL_CHECKLIST_v1.7.0.md` (one text, generated; in the owner bundle as `inputs\excel\EXCEL_CHECKLIST_v1.7.0.md`). C6: a cell `2020-01-01T10:00+01:60` is refused with `[d03.reshape.invalid_spec]` and nothing is written; the `+02:00` control gives 3,600 s |
| 2.24 | Builder → diagram → syntax round trip | S170.A03, `tests/test_v170_gui_model.py` | Open `continuous.csv`; build two correlated factors in the builder; Apply. The diagram shows both ellipses, the indicators and a residual circle per indicator; the syntax view shows the same model. Edit a loading label in the syntax view and apply: the builder and diagram follow. Undo and redo restore each step |
| 2.25 | Refused edits keep the model | S170.A02 | In the syntax view type `y ~ A:B` (latent interaction), then `system("x")`, then a cycle `a ~ b; b ~ a`: each is refused with id, reason and alternative; the previous model and the typed text stay; nothing is fitted |
| 2.26 | Data checks and ID columns | S170.A02, `test_v170_gui_review1.py` (G-3) | With `missing.csv`: the pre-flight shows imported N, analysis N (listwise 1,080; FIML 1,200) with the reason and per-group counts (540 / 540). A column named like an ID or holding consecutive integers cannot become an indicator without explicit confirmation; an ordinal item starts "not declared" |
| 2.27 | Fit, results and stale marking | S170.B02 / A03 | Fit ML: results banner "Current result", fit table names the variant (standard / scaled / robust). Change one indicator and the banner says "Previous results — model changed"; exporting that result is refused (`sem.state.stale`). Edit a data cell: "data changed". Refit: current again |
| 2.28 | Estimator switch never changes missing-data handling | G-2 | With FIML selected, switch ML → WLSMV: FIML stays selected with a note and Apply is refused with the reason; nothing is silently changed to listwise |
| 2.29 | Cancel | S170.E03, `test_v170_gui_fit.py` | Start a fit on a large model and press Stop: nothing is recorded, the previous result stays, no R process remains (Task Manager), the buttons return to idle |
| 2.30 | Diagrams and exports | S170.E01 | On a fitted model: unstandardized and standardized diagrams with legend, explicit residuals and readable labels at default zoom (zoom / fit view work; keyboard: Tab / Space / arrows / Delete on nodes); export the publication bundle: SVG / PDF / PNG, table, narrative and manifest open; the worked example is labelled synthetic and not a validated measure |
| 2.31 | Save / reopen and R views | S170.E02 | Save the project, close, reopen: model, binding and current / previous state are as before; open the five R views of the result (complete, educational, visualization, sensitivity, design); a previous result is labelled PREVIOUS inside each view |

Known limitations to note, not to fail: labels of large models (e.g. 6 × 6) are small at "fit view" (zoom); diagram node
positions are kept for the session only; p-values below 1e-16 may show as `0` with the exact value in the tooltip
(R170G-9-PVAL, open at the time of writing).

## 3. Offline (G4) — OWNER_DEFERRED (OWN-170-10)

The owner deferred the offline checks on 2026-12-24 ("skip the offline checks for now"). The runner's offline round
(F170, contract `contracts/offline_f170.json`; A1 rehearsal on the published v1.6.3 portable, A2 candidate round with
scoped temporary outbound-block rules, a positive network control, cleanup and restoration proof, the general firewall
never disabled, one UAC prompt and an attended 20 s GUI smoke) stays in the owner bundle unchanged for a later run. Until
then it is recorded as **OWNER_DEFERRED** (register F008), never as PASS, PENDING-as-run or BLOCKED, and the release notes
disclose it.

## 4. Matched performance (G4; OWN-170-08) — owner-run, mandatory

PERF170-REV-1 = PERF163-REV-1 with the final v1.7.0 portable as the target: the official v1.4.0 / v1.5.0 / v1.5.1
portables (required baselines; every hash verified against the official sums) and the frozen candidate, 2 warm-ups + 20
measured repetitions in attended idle blocks, thresholds and comparison rules unchanged; the new-only workloads
calibrated then timed in their own blocks; no CFA/SEM workload is added (INT-170-10). Before any block the owner confirms
the target (PERF170-C1) and whether the **optional** historical v1.6.3 block is run (PERF170-C2; reported separately,
never substitutes a candidate result). Never run unattended. Exact owner commands: the owner bundle.

## 5. Deferred and not claimed (never reported as PASS)

Installer publication and installed qualification, physical display scaling, accessibility audit and clean-machine
installation remain deferred (v1.8 roadmap, OWN-170-04), kept separate from G4. Latent moderation is deferred and
refused (OWN-170-01). The offline round is owner-deferred (§3). They are recorded as deferred, not PASS.

## 6. Recording sheet

| Item | Status (PASS / FAIL / BLOCKED / PENDING / PENDING_OWNER / OWNER_DEFERRED) | Evidence file | Notes |
|---|---|---|---|
| §0 identity | | | |
| §1.1 kit real display 532 / 532, 0 widget dialogs | | | |
| §1.1 N1 standalone 9 / 9 | | | |
| §1.2 ATA configured (>= 492) + frozen pilot + killed pilot | | | |
| §1.3 Q1 (root <= 6), suite of record (both R libraries), stress, FREEZE163-03 interruption, Q2, register F001 – F011 | | | |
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
| §3 offline A1 / A2 | OWNER_DEFERRED (OWN-170-10) | | |
| §4 owner confirmations PERF170-C1 / PERF170-C2 | | | |
| §4 matched performance (four versions) | | | |
| §4 new workloads (calibration + timing) | | | |
| §4 optional v1.6.3 historical block (separate) | | | |
