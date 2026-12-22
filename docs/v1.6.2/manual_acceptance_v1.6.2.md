# StatExplore 1.6.2: real-display, offline, performance and residual manual acceptance plan for the portable application

This plan belongs to the **v1.6.2 corrective candidate** (metadata `1.6.2`, no candidate label; a PRIVATE frozen
candidate returned for independent review; no publication without the owner's explicit approval, OWN-162-01 / -02). It
is shipped with the acceptance kit (`tools/make_acceptance_kit.py` copies `docs/v1.6.2/manual_acceptance_v1.6.2.md`).
The predecessor plans (`docs/v1.6.1/manual_acceptance_v1.6.1.md` and earlier) are kept unchanged as history.

Differences from v1.6.1: the acceptance contract is `SX-ACC-1.6.2-1` (= `SX-ACC-1.6.1-1` unchanged + case X162); the ATA
adapter is 0.11.2 (contract `ATA-CONTRACT-1.10.0` unchanged); the qualification runner is FQ162 `1.0.0-F162.0` with the
performance protocol revision PERF162-REV-1; one new attended real-display step reproduces AUD161-001 with a workbook
built in real Excel (§2.23); the mandatory stress checks of OWN-162-06 are part of G3. The offline test and the
four-version matched performance stay **mandatory and owner-run** (the owner runs them personally on the final Windows
portable from `docs/v1.6.2/OWNER_ATTENDED_STEPS.md`; until the owner's runs exist, G4 is **PENDING_OWNER**, OWN-162-07).
Nothing qualified on v1.6.1 (build e23cff2) is transferred to v1.6.2: every gate is completed on the v1.6.2 frozen bytes.

Evidence kinds are kept apart, as in v1.4.0 – v1.6.1:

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
| Window title (no project open) | `StatExplore 1.6.2` (no candidate label) |
| `StatExplore\_internal\statexplore\_build.json` | `"version": "1.6.2"`, `"candidate": null`, `"clean": true`, `"commit"` = the build commit bound in the qualification runner (`BINDING_F162.json`) |
| Status bar after start | `R ready: R version 4.6.2` |
| `StatExplore.exe` SHA-256 | = `exe_sha256` of the kit's `expected_build.json` = the bound value |
| Portable ZIP / kit ZIP | `StatExplore-1.6.2-portable.zip`, `StatExplore-1.6.2-Acceptance-Kit.zip`: SHA-256 = the private `SHA256SUMS.txt` |
| Bundled runtime | unchanged since v1.6.0 (worker.R and r/packages.lock.json byte-identical): the ATA runtime pin of CANDIDATE_INVENTORY_1.6.0 verifies; GLMMadaptive 0.9-9 is the only addition over v1.5.x (kit check `V16.runtime.glmmadaptive`) |
| Teaching library | unchanged since v1.6.0 (kit check `T15.library_loads`, same manifest pin) |

If any of these differ, stop: this is not the candidate under qualification.

## 1. Automated parts (run first)

### 1.1 Acceptance kit `SX-ACC-1.6.2-1` on the real display

`Run_Acceptance.cmd "<portable folder>\StatExplore\StatExplore.exe" -RealDisplay`. Contract `SX-ACC-1.6.2-1`: **502
mandatory checks and 12 measurements** = the 495 checks and 12 measurements of `SX-ACC-1.6.1-1` unchanged (every id,
threshold, pin and semantic; identity of the tables proven against the v1.6.1 build, `tests/test_v162_kit.py`) + the 7
checks of the v1.6.2 corrective case X162 (no measurement, no fixture, no R).

| Case | Checks | Covers |
|---|---:|---|
| X162 | 7 | AUD161-001 on the audit's two-row workbook (genuine date + blank): numeric and occasion-index coding refused with `d03.reshape.invalid_spec`, the Date / time control (1 missing time, 0 eligible, no gap); a two-date positive control (Jan 1 / Jan 3: 2 visits, 1 eligible, gap 2 days; long -> wide works); a 200-dataset date oracle grid with filtered and all-missing dates; type safety (resolutions, time zones, durations, numbers, object dates, periods); the binding wide -> long declared coding (the 5 audit probes W2L-01..05 refused with the required ids, numeric [0,2,7] and uncoded labels kept); G5-04 decimal spacing; the inspector dialog on the real Mixed & Longitudinal Models page with the imported workbook |
| X161, V16, G16, I16, A16, W16, N1 and every earlier case | 495 | unchanged from `SX-ACC-1.6.1-1` (see `docs/v1.6.1/manual_acceptance_v1.6.1.md` §1.1) |

Pass condition: exit code 0, **502 / 502 PASS**, and the summary line `File dialogs: ...` shows **0 Qt widget dialog
interaction(s)** (F140-QUAL-04). Offscreen the nine N1 checks are BLOCKED and the run cannot pass. Also run
`Run_Acceptance.cmd "<exe>" -NativeDialogs` once (standalone N1, 9 / 9) and keep both result sets.

### 1.2 ATA adapter

ATA adapter **0.11.2**, `ATA-CONTRACT-1.10.0` unchanged (51 planned cases, 2 refusal cases, 32 A3 routes, 55 anchors; the
adapter changes only the expected candidate version to 1.6.2; 0.11.1 archives of v1.6.1 replay with `--legacy`; see
`qa/ata_adapter/README.md`): the runtime pin bound to the frozen bytes, the frozen pilot and a killed pilot through the
kit controller, and the configured suite (`tools/ata_configured/run_configured_suite.bat`, `ATA_REQUIRE_FROZEN=1`).
Reconciliation must read `ACCOUNTED (QUALIFICATION RUN)`.

### 1.3 Permanent fixtures, the qualification runner and stress checks

PF130 is bound from this candidate's gate evidence (cumulative fixture history preserved, append-only) and the
qualification runner FQ162 `1.0.0-F162.0` (the F161 runner + the v1.6.2 rules) is bound to the frozen candidate. The
suite of record is run from a clean source extract of the build commit, the traceability reconciliation is re-run on that
suite of record (708 + new rows), the mandatory stress checks of OWN-162-06 (large inputs, repeated use, memory,
cancellation, recovery; raw outcomes and limitations recorded) are run, then Q1 and Q2 on the same frozen bytes and the
26-row review register of the v1.6.1 Q1 / Q2 stages is reconciled. These are operated by the runner, not by this plan.

## 2. Real-display operator steps (G2)

Items 2.1 – 2.22 are the v1.6.1 items, unchanged (`docs/v1.6.1/manual_acceptance_v1.6.1.md` §2). New in v1.6.2:

| # | Item | Automated evidence (not a substitute) | Operator step on the real display |
|---|---|---|---|
| 2.23 | AUD161-001 with a workbook built in real Excel (attended) | X162.date.excel_blank_refused, X162.gui.inspector_dates (the kit writes its own workbook) | see §2.23 below |

### 2.23 AUD161-001: the two-row workbook in real Excel (attended)

1. In **Microsoft Excel** create a new workbook with the header row `pid`, `t`, `y` in A1:C1 and the two rows below.
   Enter B2 as a **genuine date** (type `2020-01-01`; Excel must show it with a date format, right-aligned, not as text)
   and leave **B3 empty**. Save as `aud161_two_rows.xlsx` (synthetic data only).

   | pid | t | y |
   |---|---|---|
   | 1 | 2020-01-01 | 5 |
   | 1 | | 6 |

2. Start the candidate, open the workbook (native file dialog), go to **Mixed & Longitudinal Models > Inspect** and
   choose `pid` as person, `t` as time and `y` as outcome.
3. **Numeric coding (the default):** Inspect. Expected: the report pane shows **Refused** with
   `d03.reshape.invalid_spec`, naming the column `t` and its date type, and points to **Date / time** coding with units
   and an origin. Not expected (the v1.6.1 defect): "1 eligible" person or a gap near 9.22 × 10^18. No crash, no error
   dialog.
4. **Date / time coding, units days, origin 2020-01-01:** Inspect. Expected: **1 missing time**, 1 valid visit, **0
   eligible** persons, **no gap** reported.
5. Record the window title (`StatExplore 1.6.2`), redacted screenshots of both reports and the cell format of B2 in the
   recording sheet. Any other result is a FAIL of AUD161-001 on the frozen portable.

## 3. Offline (G4; OWN-160-02, OWN-162-07) — owner-run, mandatory

The runner's offline round (FQ162, contract bound to the frozen v1.6.2 candidate) creates **temporary Windows Firewall
outbound-block rules scoped to only** the executables found on disk in the portable (exact program paths, unique rule
names), with a **positive network control** before, during and after the block and a record of the effective firewall
state; it runs the representative workflow and **always removes exactly those rules** afterwards, with a cleanup record
and a **restoration proof** (rule set and firewall state equal to the state before). The general firewall stays
**enabled** throughout and is never disabled. The round needs **one** UAC prompt and an attended 20 s real-window GUI
smoke; without elevation the round is BLOCKED, never PASS. A rehearsal (A1) on an already-released portable is run first
and is never candidate evidence. Failed attempts are preserved. Exact owner commands:
`docs/v1.6.2/OWNER_ATTENDED_STEPS.md`.

## 4. Matched performance (G4; OWN-160-20 / -21) — owner-run, mandatory

The four-version comparison of PERF-REV-1 / PERF-REV-2 with the v1.6.2 candidate in place of v1.6.1 (protocol revision
PERF162-REV-1, FQ162 workstream): the official v1.4.0 / v1.5.0 / v1.5.1 portables (every hash verified against the
official sums) and the frozen candidate, 2 warm-ups + 20 measured repetitions in attended idle blocks, thresholds and
comparison rules unchanged; the new-only workloads calibrated then timed 2 + 5 in their own blocks. An **optional**
v1.6.1 baseline block is run only if the owner wants it and is reported separately (never a substitute for a candidate
result). Never run unattended. A readiness check alone supplies no timings. Exact owner commands:
`docs/v1.6.2/OWNER_ATTENDED_STEPS.md`.

## 5. Deferred and not claimed (never reported as PASS)

Installer publication and installed qualification, physical display scaling, accessibility audit and clean-machine
installation remain deferred (v1.8 roadmap), kept separate from G4. They are recorded as deferred, not PASS.

## 6. Recording sheet

| Item | Status (PASS / FAIL / BLOCKED / PENDING / PENDING_OWNER) | Evidence file | Notes |
|---|---|---|---|
| §0 identity | | | |
| §1.1 kit real display 502 / 502, 0 widget dialogs | | | |
| §1.1 N1 standalone 9 / 9 | | | |
| §1.2 ATA configured + frozen pilot + killed pilot | | | |
| §1.3 suite of record, stress checks, traceability re-run, Q1, Q2, 26-row review register | | | |
| §2.1 – §2.22 | | | |
| §2.23 AUD161-001 real Excel workbook: numeric coding refused | | | |
| §2.23 AUD161-001 real Excel workbook: Date / time 1 missing time, 0 eligible, no gap | | | |
| §3 offline rehearsal A1 (not candidate evidence) | | | |
| §3 offline candidate A2 (positive control, rules created / removed, restoration proof) | | | |
| §4 matched performance (four versions) | | | |
| §4 new workloads (calibration + timing) | | | |
| §4 optional v1.6.1 baseline block (separate) | | | |
