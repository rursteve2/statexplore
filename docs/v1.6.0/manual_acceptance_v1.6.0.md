# StatExplore 1.6.0: real-display, offline, performance and residual manual acceptance plan for the portable application

This plan belongs to the **v1.6.0 feature-release candidate** (metadata `1.6.0`, no candidate label). It is shipped with
the acceptance kit (`tools/make_acceptance_kit.py` copies `docs/v1.6.0/manual_acceptance_v1.6.0.md`) and implements the
real-display, offline and performance parts of the v1.6.0 Final Qualification and Publication Protocol (handoff file 11,
gates G2 and G4). The predecessor plans `docs/v1.5.1/manual_acceptance_v1.5.1.md` and
`docs/v1.5.0/manual_acceptance_v1.5.0.md` are kept unchanged as history.

Differences from v1.5.1: the acceptance contract is `SX-ACC-1.6.0-1`; the offline test and the matched performance
comparison are **mandatory** for v1.6.0 (the v1.5.1 owner-approved deferrals OWN-151-01 / -02 do not carry); both are
owner-attended (OWN-160-02, OWN-160-03, OWN-160-12, OWN-160-20). Everything else is run by the developer-side operator on
the exact frozen candidate.

Evidence kinds are kept apart, as in v1.4.0 – v1.5.1:

- **Automated (offscreen):** the acceptance kit inside the frozen program with offscreen Qt (real widgets, real R, fresh
  `Rscript`) and the source test suite. Never counted as a real-display or physical PASS.
- **Automated real display:** the same program on the real Windows display, driven by the kit; native file dialogs are
  operated from a separate UI Automation process (`acceptance/native_dialogs.py`). Reported as automated real-display
  evidence, **not** as a person's physical session.
- **Operator steps:** steps the operator performs on the real display (mouse / keyboard automation or by hand) and
  records with redacted screenshots and logs.
- **Owner-attended steps:** the offline round (one UAC prompt, a 20 s GUI smoke) and the idle performance blocks.

## 0. Identify the candidate

| Where | Expected |
|---|---|
| Window title (no project open) | `StatExplore 1.6.0` (no candidate label) |
| `StatExplore\_internal\statexplore\_build.json` | `"version": "1.6.0"`, `"candidate": null`, `"clean": true`, `"commit"` = the build commit bound in the qualification runner (`BINDING_F160.json`) |
| Status bar after start | `R ready: R version 4.6.2` |
| `StatExplore.exe` SHA-256 | = `exe_sha256` of the kit's `expected_build.json` = the bound value |
| Portable ZIP / kit ZIP | `StatExplore-1.6.0-portable.zip`, `StatExplore-1.6.0-Acceptance-Kit.zip`: SHA-256 = the private `SHA256SUMS.txt` |
| Bundled runtime | the ATA runtime pin `INVENTORY_BOUND_160` verifies; GLMMadaptive 0.9-9 is the only added R package (OWN-160-05; kit check `V16.runtime.glmmadaptive`) |
| Teaching library | the program loads it from its own folder (`_internal\statexplore\teaching_library\data`; kit check `T15.library_loads`, manifest pinned for v1.6.0) |

If any of these differ, stop: this is not the candidate under qualification.

## 1. Automated parts (run first)

### 1.1 Acceptance kit `SX-ACC-1.6.0-1` on the real display

`Run_Acceptance.cmd "<portable folder>\StatExplore\StatExplore.exe" -RealDisplay`. Contract `SX-ACC-1.6.0-1`: **483
mandatory checks and 12 measurements** = the 408 checks and 12 measurements of `SX-ACC-1.5.1-1` unchanged (every id,
threshold and semantic; the fixture set follows OWN-160-14: the sanitized projects 50S / 52S replace 50 / 52D under the
same check ids; the teaching-library pin follows the v1.6.0 library) + the 75 checks of the v1.6.0 cases (no
measurement). `SX-ACC-1.5.1-1` = the 396 checks of `SX-ACC-1.5.0-1` + the 12 checks of X151 (see the v1.5.1 plan).

| Case | Checks | Covers |
|---|---:|---|
| V16 | 31 | v1.6.0 route families reliability, agreement, PCA / EFA, structured mixed (incl. NB2 AGHQ on GLMMadaptive), longitudinal growth: numbers vs independent references, typed 0.12 record after save / reopen, refusal, report, educational code; the new workspaces open; Factor Analysis on-page refusal; stale derived variable (D01); simulation-power Cancel -> PARTIAL without stray R; GLMMadaptive 0.9-9 loads |
| G16 | 5 | multilevel mediation (PF117): paths, level-specific indirect effects, typed record, conflated-levels refusal, report, educational code |
| I16 | 4 | MI custom contrasts (PF124): contrasts + Holm vs native R, pooled record schema 1.1 and the older reader, display, refusal |
| A16 | 2 | structured AMD validation (PF125): grouped CV partitions, row-split leakage refusal |
| W16 | 33 | the v1.6.0 workspaces through real widgets: displayed numbers vs embedded references, on-page refusals, education code copy / export run in fresh R, project-switch discards |
| N1 | 9 | inherited native file dialogs: import / save as / open / export folder, each also cancelled (real display only) |

Pass condition: exit code 0, **483 / 483 PASS**, and the summary line `File dialogs: ...` shows **0 Qt widget dialog
interaction(s)** (F140-QUAL-04). Offscreen (without `-RealDisplay`) the nine N1 checks are BLOCKED and the run cannot
pass: an offscreen run is never a substitute. Also run `Run_Acceptance.cmd "<exe>" -NativeDialogs` once (the standalone
N1 suite, 9 / 9) and keep both result sets.

### 1.2 ATA adapter

ATA adapter **0.11.0**, `ATA-CONTRACT-1.10.0` (a versioned extension of 1.9.0: the inherited configured inventory of 429
and every accepted inherited case unchanged; the 1.6.0 runtime rule adds GLMMadaptive; see `qa/ata_adapter/README.md`):
the runtime pin `INVENTORY_BOUND_160` bound to the frozen bytes, the frozen pilot and a killed pilot through the kit
controller, and the configured suite (`tools/ata_configured/run_configured_suite.bat`, `ATA_REQUIRE_FROZEN=1`).
Reconciliation must read `ACCOUNTED (QUALIFICATION RUN)`.

### 1.3 Permanent fixtures and the qualification runner

Permanent Fixtures **v0.18.0** (the private v0.17.0 parent byte-identical + the v1.6.0 campaign folders of PF105–PF130
that exist in the tree, built reproducibly by `tools/pf018/build_pf018.py` and pinned in `f160_rules`; PF121, PF128 and
PF130 have no folder and are disclosed as ABSENT in its campaign inventory, never fabricated) and the qualification runner
`1.0.0-F160.0` (the published v1.5.1 runner body + the F160 overlay). The runner is bound to the frozen candidate
(`BINDING_F160.json`), the suite of record is run from a clean source extract of the build commit, then Q1 and Q2 on the
same frozen bytes. These are operated by the runner, not by this plan.

## 2. Real-display operator steps (handoff 11, G2)

Each item maps to its automated evidence; the operator step is the real-display confirmation of what offscreen tests
cannot show (window placement, real native dialogs, real input). Record PASS / FAIL / BLOCKED with a redacted
screenshot. Items 2.1 – 2.13 are the v1.5.1 items, unchanged; 2.14 – 2.19 are new in v1.6.0.

| # | Item | Automated evidence (not a substitute) | Operator step on the real display |
|---|---|---|---|
| 2.1 | Ordinary import and analysis | kit 55–61, A3 | import a kit data file through the native dialog, run Welch t and lm, results shown |
| 2.2 | Real result -> Teaching code copy / export | R15, W16 education checks | View Code -> "Your analysis in R" -> Copy code and Save .R; the saved bytes = the shown text |
| 2.3 | Standalone lesson / exercise | T15 | open a lesson without a project, answer an exercise, reveal / reset |
| 2.4 | Simulation slider / cancel | T15.sim_seed_replay | run SIM03, move a slider, cancel a long run: no partial result shown |
| 2.5 | Missingness -> plan -> imputation -> pooled output -> report | M15, G15, I16 | on the PF03 data: missingness view, recommended plan, run m = 5, pooled lm, report section |
| 2.6 | MI set save / reopen / delete | M15.set.save_reopen | save project, reopen, set listed with its digest; delete asks about dependents |
| 2.7 | Native file dialogs import / save / open / export / cancel | N1 (9 checks, automated real display) | none beyond §1.1 unless N1 is not 9 / 9 |
| 2.8 | Stale context after a project switch | C15, B1 / B2 / B3 isolation, W16 project-switch checks | switch project during a Teaching / MI request: no stale output |
| 2.9 | Unsupported control reason | C15.a08.*, V16 / G16 / I16 / A16 refusal checks | a refused control shows its visible reason and id |
| 2.10 | A7 plot reopen | A7 | none beyond §1.1 |
| 2.11 | Code window isolation | B3.iso01.*, R15 | none beyond §1.1 |
| 2.12 | Portable relocation | runner stage | move the portable folder (path with spaces / non-ASCII) and start it |
| 2.13 | Direct replay with consent and without | B3 / F1 replays, R15 export | export with and without data consent; replay the bundle with `Rscript` |
| 2.14 | New workspaces open and fit | V16.gui.workspaces, W16 | open Scale Development, Reliability, Agreement, Factor Analysis, Structured Mixed Models, Longitudinal Growth & Covariance, Simulation Power, Multilevel Mediation & Moderation; run one fit each on kit data; results and typed status shown |
| 2.15 | Structured model editor and data lineage | V16.lineage.stale, W16 | create a derived score, change a source item: the score is marked stale and refused until re-derived explicitly |
| 2.16 | Simulation power cancel | V16.power.cancel | cancel a running simulation: PARTIAL, not final; no `Rscript` left in Task Manager |
| 2.17 | Visualization Studio / report from a new route | W16, V16 report checks | export a Word report and a plot from a v1.6.0 result; the file opens |
| 2.18 | MI contrast editor | I16, W16 MI contrast checks | declare a contrast, pool, the table shows exactly the declared contrasts and no p as 0 |
| 2.19 | Historical project | runner historical stages | open a v1.5.1 project: results read-only with the version notice, nothing rewritten |

## 3. Offline (handoff 11 G4; OWN-160-02) — owner-attended, mandatory

The runner's offline round (`tools\fq160\Run_Offline_F160.cmd`, contract `contracts/offline_f160.json` bound to the
frozen candidate) creates **temporary Windows Firewall outbound-block rules for only** the executables found on disk in
the portable (`StatExplore.exe` and every bundled R / child executable, exact program paths, unique rule names
`SX160-OFFLINE-<stamp>-<n>`), with a positive network control before, during and after the block and a record of the
effective firewall state; it runs the representative workflow (start, import, model, MI, education copy / export,
plotting, save / reopen, cancellation, replay, the v1.6.0 kit cases) and **always removes exactly those rules**
afterwards (verified). It needs **one** UAC prompt from the owner and an attended 20 s real-window GUI smoke; without
elevation the round is BLOCKED, never PASS. A zero-socket monitor alone is never a PASS. A rehearsal on the official
v1.5.1 portable is run first (its v1.6.0-only kit items fail by design; every firewall step is exercised). Exact owner
commands: `docs/v1.6.0/OWNER_ATTENDED_STEPS.md`.

## 4. Matched performance (handoff 11 G4; OWN-160-03 / -12 / -20) — owner-attended, mandatory

`tools/sx_bench_frozen.py` 1.1.0 under `docs/v1.6.0/binding/PERF_OFFLINE_PROTOCOL.md` + revision PERF-REV-1
(`tools/perf_protocol_v160_rev1.json`): official v1.4.0 / v1.5.0 / v1.5.1 portables and the frozen candidate, 2 warm-ups
+ 20 measured repetitions in 3 attended idle blocks (7 / 7 / 6), thresholds unchanged (> 20 % or >= 1 s investigate);
new-only v1.6.0 workloads calibrated then timed 2 + 5 in their own blocks. Never run unattended. Exact owner commands:
`docs/v1.6.0/OWNER_ATTENDED_STEPS.md`.

## 5. Deferred and not claimed (never reported as PASS)

Installer publication and installed qualification, physical display scaling, accessibility audit and clean-machine
installation remain deferred (owner decisions; v1.8 roadmap). They are recorded as DEFERRED_OWNER_APPROVED, not PASS.
No earlier waiver or deferral of the offline or performance stage carries over to v1.6.0.

## 6. Recording sheet

| Item | Status (PASS / FAIL / BLOCKED / PENDING / DEFERRED_OWNER_APPROVED) | Evidence file | Notes |
|---|---|---|---|
| §0 identity | | | |
| §1.1 kit real display 483 / 483, 0 widget dialogs | | | |
| §1.1 N1 standalone 9 / 9 | | | |
| §1.2 ATA configured + frozen pilot + killed pilot | | | |
| §1.3 suite of record, Q1, Q2 | | | |
| §2.1 – §2.19 | | | |
| §3 offline rehearsal (v1.5.1) | | | |
| §3 offline candidate (firewall rules created / removed) | | | |
| §4 matched performance (3 blocks) | | | |
| §4 new workloads (calibration + timing) | | | |
