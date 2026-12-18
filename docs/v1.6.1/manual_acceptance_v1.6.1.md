# StatExplore 1.6.1: real-display, offline, performance and residual manual acceptance plan for the portable application

This plan belongs to the **v1.6.1 corrective candidate** (metadata `1.6.1`, no candidate label; a PRIVATE frozen
candidate until the owner decides on publication). It is shipped with the acceptance kit (`tools/make_acceptance_kit.py`
copies `docs/v1.6.1/manual_acceptance_v1.6.1.md`). The predecessor plans (`docs/v1.6.0/manual_acceptance_v1.6.0.md` and
earlier) are kept unchanged as history.

Differences from v1.6.0: the acceptance contract is `SX-ACC-1.6.1-1` (= `SX-ACC-1.6.0-1` unchanged + case X161); the ATA
adapter is 0.11.1 (contract `ATA-CONTRACT-1.10.0` unchanged); the qualification runner is `1.0.0-F161.0`; the offline test
and the four-version matched performance are **mandatory and owner-run** (the owner runs them personally from
`docs/v1.6.1/OWNER_ATTENDED_STEPS.md`; the v1.6.0 deferral OWN-160-23 applied to v1.6.0 and does not make any v1.6.1 G4
item PASS or DEFERRED: until the owner's runs exist, G4 is **PENDING_OWNER**). Nothing qualified on v1.6.0 (build 3b4309b)
is transferred to v1.6.1: every gate is completed on the v1.6.1 frozen bytes.

Evidence kinds are kept apart, as in v1.4.0 – v1.6.0:

- **Automated (offscreen):** the acceptance kit inside the frozen program with offscreen Qt and the source test suite.
  Never counted as a real-display or physical PASS.
- **Automated real display:** the same program on the real Windows display, driven by the kit; native file dialogs are
  operated from a separate UI Automation process. Reported as automated real-display evidence, **not** as a person's
  physical session.
- **Operator steps:** steps the operator performs on the real display and records with redacted screenshots and logs.
- **Owner-attended steps:** the offline round (one UAC prompt, a 20 s GUI smoke) and the idle performance blocks, run by
  the owner.

## 0. Identify the candidate

| Where | Expected |
|---|---|
| Window title (no project open) | `StatExplore 1.6.1` (no candidate label) |
| `StatExplore\_internal\statexplore\_build.json` | `"version": "1.6.1"`, `"candidate": null`, `"clean": true`, `"commit"` = the build commit bound in the qualification runner (`BINDING_F161.json`) |
| Status bar after start | `R ready: R version 4.6.2` |
| `StatExplore.exe` SHA-256 | = `exe_sha256` of the kit's `expected_build.json` = the bound value |
| Portable ZIP / kit ZIP | `StatExplore-1.6.1-portable.zip`, `StatExplore-1.6.1-Acceptance-Kit.zip`: SHA-256 = the private `SHA256SUMS.txt` |
| Bundled runtime | unchanged since v1.6.0 (worker.R and r/packages.lock.json byte-identical): the ATA runtime pin of CANDIDATE_INVENTORY_1.6.0 verifies; GLMMadaptive 0.9-9 is the only addition over v1.5.x (kit check `V16.runtime.glmmadaptive`) |
| Teaching library | unchanged since v1.6.0 (kit check `T15.library_loads`, same manifest pin) |

If any of these differ, stop: this is not the candidate under qualification.

## 1. Automated parts (run first)

### 1.1 Acceptance kit `SX-ACC-1.6.1-1` on the real display

`Run_Acceptance.cmd "<portable folder>\StatExplore\StatExplore.exe" -RealDisplay`. Contract `SX-ACC-1.6.1-1`: **495
mandatory checks and 12 measurements** = the 483 checks and 12 measurements of `SX-ACC-1.6.0-1` unchanged (every id,
threshold, pin and semantic; identity of the tables proven against the v1.6.0 build, `tests/test_v161_kit.py`) + the 12
checks of the v1.6.1 corrective case X161 (no measurement, no fixture, no R).

| Case | Checks | Covers |
|---|---:|---|
| X161 | 12 | AUD160-001 / -002 on the audit's own examples (3 persons, 1 eligible, gap 1-1; key site + pid `nested_declared`) and a 300-dataset brute-force oracle grid; duplicates (identical / one missing / conflicting counted once and reported, OWN-161-04); per-outcome missing / distinct visits; filtered rows; ambiguous key (R1-F3); AUD160-003 refusals of +/-inf and non-numeric times (`d03.reshape.invalid_spec`) in numeric / occasion-index coding, the inspector, long -> wide and wide -> long declared times, with valid controls (R1-F2); imported text visits and pd.NA under ordered-visit coding (R1-F1); the inspector dialog on the real Mixed & Longitudinal Models page |
| V16, G16, I16, A16, W16, N1 and every earlier case | 483 | unchanged from `SX-ACC-1.6.0-1` (see `docs/v1.6.0/manual_acceptance_v1.6.0.md` §1.1) |

Pass condition: exit code 0, **495 / 495 PASS**, and the summary line `File dialogs: ...` shows **0 Qt widget dialog
interaction(s)** (F140-QUAL-04). Offscreen the nine N1 checks are BLOCKED and the run cannot pass. Also run
`Run_Acceptance.cmd "<exe>" -NativeDialogs` once (standalone N1, 9 / 9) and keep both result sets.

### 1.2 ATA adapter

ATA adapter **0.11.1**, `ATA-CONTRACT-1.10.0` unchanged (51 planned cases, 2 refusal cases, 32 A3 routes, 55 anchors; the
adapter changes only the expected candidate version to 1.6.1; 0.11.0 archives of v1.6.0 replay with `--legacy`; see
`qa/ata_adapter/README.md`): the runtime pin bound to the frozen bytes, the frozen pilot and a killed pilot through the
kit controller, and the configured suite (`tools/ata_configured/run_configured_suite.bat`, `ATA_REQUIRE_FROZEN=1`).
Reconciliation must read `ACCOUNTED (QUALIFICATION RUN)`.

### 1.3 Permanent fixtures and the qualification runner

Permanent Fixtures **v0.19.0** (workstream pf, OWN-161-01 practical fill; PF130 = this candidate's gate evidence; the pin
is bound in the runner once the pf workstream is merged) and the qualification runner `1.0.0-F161.0` (the F160 runner
with every F160 fix + the v1.6.1 rules). The runner is bound to the frozen candidate, the suite of record is run from a
clean source extract of the build commit, the traceability reconciliation (`tools/trace161`) is re-run on that suite of
record, then Q1 and Q2 on the same frozen bytes. These are operated by the runner, not by this plan.

## 2. Real-display operator steps (G2)

Items 2.1 – 2.19 are the v1.6.0 items, unchanged (`docs/v1.6.0/manual_acceptance_v1.6.0.md` §2). New in v1.6.1:

| # | Item | Automated evidence (not a substitute) | Operator step on the real display |
|---|---|---|---|
| 2.20 | Longitudinal inspector counts | X161.inspect.*, X161.gui.inspector | Mixed & Longitudinal Models > Inspect / long -> wide on a small long file with a blank person id, a blank visit and a duplicate visit: the report states persons with a complete key, the incomplete-key and missing-time rows, the conflicting duplicate, "Row count, not visits" |
| 2.21 | Time refusals | X161.time.*, X161.gui.inspector | the same dialog with a time column holding `inf` or a word: "Refused: ..." naming the column and the reason; nothing restructured |
| 2.22 | Text visits | X161.visit.text_ordered | a CSV with text visits (`base`, `fu`) and ordered-visit coding: Inspect works; Restructure long -> wide works without a blank visit and is refused with a blank visit |

## 3. Offline (G4; OWN-160-02) — owner-run, mandatory

The runner's offline round (FQ161, contract bound to the frozen v1.6.1 candidate) creates **temporary Windows Firewall
outbound-block rules for only** the executables found on disk in the portable (exact program paths, unique rule names),
with a positive network control before, during and after the block and a record of the effective firewall state; it runs
the representative workflow and **always removes exactly those rules** afterwards (verified). It needs **one** UAC prompt
and an attended 20 s real-window GUI smoke; without elevation the round is BLOCKED, never PASS. A rehearsal (A1) on an
already-released portable is run first and is never candidate evidence. Exact owner commands:
`docs/v1.6.1/OWNER_ATTENDED_STEPS.md`.

## 4. Matched performance (G4; OWN-160-20 / -21) — owner-run, mandatory

The four-version comparison of PERF-REV-1 / PERF-REV-2 with the v1.6.1 candidate in place of v1.6.0 (protocol revision
`tools/perf_protocol_v161_rev1.json`): the official v1.4.0 / v1.5.0 / v1.5.1 portables (every hash verified against the
official sums) and the frozen candidate, 2 warm-ups + 20 measured repetitions in attended idle blocks, thresholds
unchanged; the new-only workloads calibrated then timed 2 + 5 in their own blocks. An **optional** v1.6.0 baseline block
is run only if the owner wants it and is reported separately (never a substitute for a candidate result). Never run
unattended. Exact owner commands: `docs/v1.6.1/OWNER_ATTENDED_STEPS.md`.

## 5. Deferred and not claimed (never reported as PASS)

Installer publication and installed qualification, physical display scaling, accessibility audit and clean-machine
installation remain deferred (v1.8 roadmap). They are recorded as deferred, not PASS.

## 6. Recording sheet

| Item | Status (PASS / FAIL / BLOCKED / PENDING / PENDING_OWNER) | Evidence file | Notes |
|---|---|---|---|
| §0 identity | | | |
| §1.1 kit real display 495 / 495, 0 widget dialogs | | | |
| §1.1 N1 standalone 9 / 9 | | | |
| §1.2 ATA configured + frozen pilot + killed pilot | | | |
| §1.3 suite of record, traceability re-run, Q1, Q2 | | | |
| §2.1 – §2.22 | | | |
| §3 offline rehearsal A1 (not candidate evidence) | | | |
| §3 offline candidate A2 (firewall rules created / removed) | | | |
| §4 matched performance (four versions) | | | |
| §4 new workloads (calibration + timing) | | | |
| §4 optional v1.6.0 baseline block (separate) | | | |
