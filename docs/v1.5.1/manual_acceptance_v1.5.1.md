# StatExplore 1.5.1: real-display, offline and residual manual acceptance plan for the portable application

This plan belongs to the **v1.5.1 corrective candidate** (metadata `1.5.1`, no candidate label). It is shipped with the
acceptance kit (`tools/make_acceptance_kit.py` copies `docs/v1.5.1/manual_acceptance_v1.5.1.md`) and carries over §6 of
the v1.5.0 Final Qualification and Publication Protocol (handoff file 11): the real-display and offline checks are run by the
developer-side **operator agent** on the exact frozen candidate, with faithful automation where it exists; there is **no
routine owner-operated testing** (owner decision register, handoff file 02). The predecessor plan
`docs/v1.5.0/manual_acceptance_v1.5.0.md` is kept unchanged as history.

Evidence kinds are kept apart, as in v1.4.0 and v1.5.0:

- **Automated (offscreen):** the acceptance kit inside the frozen program with offscreen Qt (real widgets, real R, fresh
  `Rscript`) and the source test suite. Never counted as a real-display or physical PASS.
- **Automated real display:** the same program on the real Windows display, driven by the kit; native file dialogs are
  operated from a separate UI Automation process (`acceptance/native_dialogs.py`). Reported as automated real-display
  evidence, **not** as a person's physical session.
- **Operator steps:** steps the operator agent performs on the real display (mouse / keyboard automation or by hand) and
  records with redacted screenshots and logs.

## 0. Identify the candidate

| Where | Expected |
|---|---|
| Window title (no project open) | `StatExplore 1.5.1` (no candidate label) |
| `StatExplore\_internal\statexplore\_build.json` | `"version": "1.5.1"`, `"candidate": null`, `"clean": true`, `"commit"` = the build commit bound in the qualification runner |
| Status bar after start | `R ready: R version 4.6.2` |
| `StatExplore.exe` SHA-256 | = `exe_sha256` of the kit's `expected_build.json` = the bound value |
| Portable ZIP / kit ZIP | `StatExplore-1.5.1-portable.zip`, `StatExplore-1.5.1-Acceptance-Kit.zip`: SHA-256 = the private `SHA256SUMS.txt` |
| Teaching library | the program loads it from its own folder (`_internal\statexplore\teaching_library\data`; kit check `T15.library_loads`, manifest pinned) |

If any of these differ, stop: this is not the candidate under qualification.

## 1. Automated parts (run first)

### 1.1 Acceptance kit `SX-ACC-1.5.1-1` on the real display

`Run_Acceptance.cmd "<portable folder>\StatExplore\StatExplore.exe" -RealDisplay`. Contract `SX-ACC-1.5.1-1`: **408
mandatory checks and 12 measurements** = the 396 checks and 12 measurements of `SX-ACC-1.5.0-1` unchanged (every id,
threshold and semantic; only the pin of the shipped teaching library follows the corrected v1.5.1 library) + the 12
checks of the v1.5.1 corrective case X151. `SX-ACC-1.5.0-1` = the 345 checks and 12 measurements of `SX-ACC-1.4.0-1`
unchanged + the 51 checks of the v1.5.0 cases:

| Case | Checks | Covers |
|---|---:|---|
| C15 | 7 | A07 coefficient wording on a real fit and the read-time notice on genuine v1.4.0 records; A08 visible refusal ids (Survey Studio route, Discovery validation targets, Studio snapshot), every id declared |
| P15 | 5 | A11 display precision: pinned defaults, honest rendering, p never 0, exact view / copy, outputs identical under every policy |
| R15 | 4 | educational R code: every key routed, default tab "Your analysis in R", no execution control, fresh-`Rscript` agreement |
| T15 | 4 | Teaching Studio 2.0: library loads (pinned manifest), zero uncovered routes, simulation seed replay, sandbox never mutates the user project |
| M15 | 11 | MCAR vs V15-PF02, plan, mice replay (V15-PF03), set save / reopen / tamper, Rubin pooling (V15-PF06), MI-R01..R05 (V15-PF07), refusals R18 / R19 / R22, sealed record |
| G15 | 11 | the Missing Data & Imputation workspace through real widgets (MIGUI-K01..K10) |
| N1 | 9 | native file dialogs: import / save as / open / export folder, each also cancelled (real display only) |
| X151 | 12 | v1.5.1 corrections (no R): MCAR origin / unit invariance and constant-column refusal, category identity of text levels, one-sided pooled t, imputed-group refusal, pooled TOST display, Tukey refusal, imputation sets with user columns row_id / .imp / .id and damaged archives, SIM11 interval level, research-design recruitment counts, p text without '= <' |

Pass condition: exit code 0, **408 / 408 PASS**, and the summary line `File dialogs: ...` shows **0 Qt widget dialog
interaction(s)** (a full run with any in-process widget dialog is a FAIL of the contract, F140-QUAL-04). Offscreen
(without `-RealDisplay`) the nine N1 checks are BLOCKED and the run cannot pass: an offscreen run is never a substitute.
Also run `Run_Acceptance.cmd "<exe>" -NativeDialogs` once (the standalone N1 suite, 9 / 9) and keep both result sets.

### 1.2 ATA adapter

ATA adapter **0.10.1**, `ATA-CONTRACT-1.9.0` unchanged (candidate version 1.5.1; 0.10.0 archives replay with `--legacy`; see `qa/ata_adapter/README.md`):
the configured suite (`tools/ata_configured/run_configured_suite.bat`) and the frozen pilot against the portable program,
with the v1.5 runtime inventory pin bound at build time. Reconciliation must read `ACCOUNTED (QUALIFICATION RUN)`.

### 1.3 Permanent fixtures and the qualification runner

Permanent Fixtures **v0.17.0** (unchanged) verified by its manifest and its unified runner; the qualification runner is
rebound to the v1.5.1 candidate before Q1 / Q2 (matched performance is an owner-approved deferral for v1.5.1). These
are operated by the runner, not by this plan.

## 2. Real-display operator steps (handoff 11 §6)

Each item maps to its automated evidence; the operator step is the real-display confirmation of what offscreen tests
cannot show (window placement, real native dialogs, real input). Record PASS / FAIL / BLOCKED with a redacted screenshot.

| # | Item | Automated evidence (not a substitute) | Operator step on the real display |
|---|---|---|---|
| 2.1 | Ordinary import and analysis | kit 55–61, A3, `tests/test_v150_*` | import a kit data file through the native dialog, run Welch t and lm, results shown |
| 2.2 | Real result -> Teaching code copy / export | R15, `tests/test_v150_rcode_gui.py` | View Code -> "Your analysis in R" -> Copy code and Save .R; the saved bytes = the shown text |
| 2.3 | Standalone lesson / exercise | T15, `tests/test_v150_teach_gui.py` | open a lesson without a project, answer an exercise, reveal / reset |
| 2.4 | Simulation slider / cancel | T15.sim_seed_replay, `test_T05_*` | run SIM03, move a slider, cancel a long run: no partial result shown |
| 2.5 | Missingness -> plan -> imputation -> pooled output -> report | M15 (API level), G15 (real widgets, offscreen) | on the PF03 data: missingness view, recommended plan, run m = 5, pooled lm, report section |
| 2.6 | MI set save / reopen / delete | M15.set.save_reopen | save project, reopen, set listed with its digest; delete asks about dependents |
| 2.7 | Native file dialogs import / save / open / export / cancel | N1 (9 checks, automated real display) | none beyond §1.1 unless N1 is not 9 / 9 |
| 2.8 | Stale context after a project switch | C15 (A08), B1 / B2 / B3 isolation cases | switch project during a Teaching / MI request: no stale output |
| 2.9 | Unsupported control reason | C15.a08.* | a refused control shows its visible reason and id |
| 2.10 | A7 plot reopen | A7 (real-display run in §1.1) | none beyond §1.1 |
| 2.11 | Code window isolation | B3.iso01.*, R15 | none beyond §1.1 |
| 2.12 | Portable relocation | runner stage | move the portable folder (path with spaces / non-ASCII) and start it |
| 2.13 | Direct replay with consent and without | B3 / F1 replays, R15 export | export with and without data consent; replay the bundle with `Rscript` |

## 3. Offline (handoff 11 §6; owner-approved method)

For v1.5.1 the offline stage is an **owner-approved deferral** (owner answer 2026-12-13): it is recorded as
DEFERRED_OWNER_APPROVED, never as PASS. The method below stays the method of record when it is run.

The runner's offline stage creates **temporary Windows Firewall outbound-block rules for only** the portable
`StatExplore.exe` and its bundled `R\bin\Rscript.exe`, `R\bin\R.exe`, `R\bin\x64\Rscript.exe` and `R\bin\x64\R.exe`
(exact program paths, unique rule names), verifies them, runs launch + representative analyses, plots, exports and
replay, records the rule list and a socket monitor as supplementary evidence, and **always removes exactly those rules**
afterwards (verified). It needs an elevated prompt; without one the stage is BLOCKED, never PASS. If it cannot be run,
request the owner's disposition with the monitor evidence; never report a disconnected PASS that was not run.

## 4. Deferred and not claimed (never reported as PASS)

Installer publication and installed qualification, physical display scaling, accessibility audit and clean-machine
installation remain deferred (owner decisions; v1.8 roadmap). They are recorded as DEFERRED_OWNER_APPROVED, not PASS.
The v1.4 timeout / real-display / monitor-only waivers were build-specific and do not carry over to v1.5.0 or v1.5.1.
For v1.5.1 the offline stage and the matched performance comparison are also owner-approved deferrals (recorded, not
passed).

## 5. Recording sheet

| Item | Status (PASS / FAIL / BLOCKED / DEFERRED_OWNER_APPROVED) | Evidence file | Notes |
|---|---|---|---|
| §0 identity | | | |
| §1.1 kit real display 408 / 408, 0 widget dialogs | | | |
| §1.1 N1 standalone 9 / 9 | | | |
| §1.2 ATA configured + frozen pilot | | | |
| §2.1 – §2.13 | | | |
| §3 offline (firewall rules created / removed) | | | |
