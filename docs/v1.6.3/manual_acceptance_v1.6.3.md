# StatExplore 1.6.3: real-display, real-Excel, offline, performance and residual manual acceptance plan for the portable application

This plan belongs to the **v1.6.3 corrective candidate** (metadata `1.6.3`, no candidate label; a PRIVATE frozen
candidate returned for independent review; no publication without the owner's explicit approval, OWN-163-10). It is
shipped with the acceptance kit (`tools/make_acceptance_kit.py` copies `docs/v1.6.3/manual_acceptance_v1.6.3.md`). The
predecessor plans (`docs/v1.6.2/manual_acceptance_v1.6.2.md` and earlier) are kept unchanged as history.

Differences from v1.6.2: the acceptance contract is `SX-ACC-1.6.3-1` (= `SX-ACC-1.6.2-1` unchanged + case X163); the ATA
adapter is 0.11.3 (contract `ATA-CONTRACT-1.10.0` unchanged); the qualification runner is FQ163 `1.0.0-F163.0` with the
performance protocol revision PERF163-REV-1; the real-Excel checks postponed from v1.6.2 are now mandatory **owner-run**
checks on the final portable (§2.24, OWN-163-06), covering the original AUD161-001 blank-date case and the AUD162-001
cases. The offline test and the four-version matched performance stay **mandatory and owner-run** (the owner runs them
personally on the final Windows portable from the owner bundle, `docs/v1.6.3/OWNER_ATTENDED_STEPS_v1.6.3.md`; until the
owner's runs exist, G4 is **PENDING_OWNER**). Nothing qualified on v1.6.2 (build dc386fb) is transferred to v1.6.3:
every gate is completed on the v1.6.3 frozen bytes.

Evidence kinds are kept apart, as in v1.4.0 – v1.6.2:

- **Automated (offscreen):** the acceptance kit inside the frozen program with offscreen Qt and the source test suite.
  Never counted as a real-display or physical PASS.
- **Automated real display:** the same program on the real Windows display, driven by the kit; native file dialogs are
  operated from a separate UI Automation process. Reported as automated real-display evidence, **not** as a person's
  physical session.
- **Operator steps:** steps the operator performs on the real display and records with redacted screenshots and logs.
- **Owner-attended steps:** the real-Excel checks, the offline round (one UAC prompt, a 20 s GUI smoke) and the idle
  performance blocks, run by the owner.

## 0. Identify the candidate

| Where | Expected |
|---|---|
| Window title (no project open) | `StatExplore 1.6.3` (no candidate label) |
| `StatExplore\_internal\statexplore\_build.json` | `"version": "1.6.3"`, `"candidate": null`, `"clean": true`, `"commit"` = the build commit bound in the qualification runner (`BINDING_F163.json`) |
| Status bar after start | `R ready: R version 4.6.2` |
| `StatExplore.exe` SHA-256 | = `exe_sha256` of the kit's `expected_build.json` = the bound value |
| Portable ZIP / kit ZIP | `StatExplore-1.6.3-portable.zip`, `StatExplore-1.6.3-Acceptance-Kit.zip`: SHA-256 = the private `SHA256SUMS.txt` |
| Bundled runtime | unchanged since v1.6.0 (worker.R and r/packages.lock.json byte-identical): the ATA runtime pin of CANDIDATE_INVENTORY_1.6.0 verifies |
| Teaching library | unchanged since v1.6.0 (kit check `T15.library_loads`, same manifest pin) |

If any of these differ, stop: this is not the candidate under qualification.

## 1. Automated parts (run first)

### 1.1 Acceptance kit `SX-ACC-1.6.3-1` on the real display

`Run_Acceptance.cmd "<portable folder>\StatExplore\StatExplore.exe" -RealDisplay`. Contract `SX-ACC-1.6.3-1`: **509
mandatory checks and 12 measurements** = the 502 checks and 12 measurements of `SX-ACC-1.6.2-1` unchanged (every id,
threshold, pin and semantic; identity of the tables proven against the v1.6.2 build, `tests/test_v163_kit.py`) + the 7
checks of the v1.6.3 corrective case X163 (no measurement, no fixture, no R).

| Case | Checks | Covers |
|---|---:|---|
| X163 | 7 | AUD162-001: genuine workbooks with text "now" / "now" / "today" refused under Date / time coding (repeated with a pause), origins now / today / partial refused, the fixed-date duplicate control (one duplicate cell, not two visits) and the AUD161-001 blank Excel date control; AUD162-002: the four numeric / mixed schedules under a declared Date / time coding refused before any write, a valid ISO schedule replays identically; INT-162-10: the AR(1) advisory is never computed from date storage ticks |
| X162, X161, V16, G16, I16, A16, W16, N1 and every earlier case | 502 | unchanged from `SX-ACC-1.6.2-1` (see `docs/v1.6.2/manual_acceptance_v1.6.2.md` §1.1) |

Pass condition: exit code 0, **509 / 509 PASS**, and the summary line `File dialogs: ...` shows **0 Qt widget dialog
interaction(s)** (F140-QUAL-04). Offscreen the nine N1 checks are BLOCKED and the run cannot pass. Also run
`Run_Acceptance.cmd "<exe>" -NativeDialogs` once (standalone N1, 9 / 9) and keep both result sets.

### 1.2 ATA adapter

ATA adapter **0.11.3**, `ATA-CONTRACT-1.10.0` unchanged (the adapter changes only the expected candidate version to
1.6.3; the 0.11.2 archives of v1.6.2 replay with `--legacy`; see `qa/ata_adapter/README.md`): the runtime pin bound to
the frozen bytes, the frozen pilot and a killed pilot through the kit controller, and the configured suite
(`tools/ata_configured/run_configured_suite.bat`, `ATA_REQUIRE_FROZEN=1`). Reconciliation must read
`ACCOUNTED (QUALIFICATION RUN)`.

### 1.3 Permanent fixtures, the qualification runner, the time audit and stress checks

The PF130 successor record is bound from this candidate's gate evidence (append-only; the v1.6.2 binding stays as it is,
OWN-163-09.6) and the qualification runner FQ163 `1.0.0-F163.0` is bound to the frozen candidate. The suite of record
is run from a clean source extract of the build commit (the three FREEZE162-05 nodes must execute and pass), the
traceability reconciliation (trace161/1.1) and the conditional-route map are re-run on that suite of record, the
time-handling audit matrix TIME-01 … TIME-14 is run on the candidate (OWN-163-11), the stress checks are run, then Q1
and Q2 on the same frozen bytes, and the qualification register (the owner's 27 prior stage rows + the new v1.6.3
stages) is answered. These are operated by the runner, not by this plan.

## 2. Real-display operator steps (G2) and the owner's real-Excel checks (G4)

Items 2.1 – 2.22 are the v1.6.1 items, unchanged (`docs/v1.6.1/manual_acceptance_v1.6.1.md` §2). Item 2.23 (the
AUD161-001 workbook built in real Excel, `docs/v1.6.2/manual_acceptance_v1.6.2.md` §2.23) was postponed in v1.6.2; it is
now case C1 of §2.24. New in v1.6.3:

| # | Item | Automated evidence (not a substitute) | Step on the real display |
|---|---|---|---|
| 2.24 | Real Excel checks C1 – C5 (owner-run, OWN-163-06) | X163.date.*, X162.date.excel_blank_refused, X162.gui.inspector_dates (the kit writes its own workbooks with openpyxl) | §2.24 below; the owner bundle carries the same text as `EXCEL_CHECKLIST_v1.6.3.md` |

### 2.24 Real Excel checklist

<!-- EXCEL_CHECKLIST_BEGIN -->
Synthetic data only. Use **Microsoft Excel (desktop)** on the owner computer and the **final v1.6.3 portable** (window
title `StatExplore 1.6.3`). Save every workbook, screenshot and note in the bundle folder `evidence\excel\` (create it
if needed). No redaction is needed: the workbooks hold only the values below. Any result other than the expected one
is a FAIL of that case on the frozen portable; record it exactly as shown, do not retry until it passes.

**Common steps for every case**

1. In Excel create a new workbook; type `pid`, `t`, `y` in A1:C1 and the case's rows from row 2. Save it as
   `<case>.xlsx` (for example `C1_blank_date.xlsx`) in `evidence\excel\`. Note the cell format Excel shows for column
   `t` (Home > Number format box: `Date` / `Custom` for a genuine date, `General` / `Text` for text).
2. Start StatExplore, **File > Import Dataset…** (Ctrl+I), choose the workbook in the native file dialog.
3. Open **Mixed & Longitudinal Models**, press **Inspect / long → wide…**. In the dialog set **Person key** `pid`,
   **Group** `(none)`, **Time variable** `t`, the **Time coding**, **Units** and **Origin** given for the case, leave
   **Duplicates** at `None: refuse duplicate (person, time) cells`, and tick `y` under **Value variables**.
4. Press **Inspect** and read the report pane. Press **Inspect** a **second time** (after a few seconds) and confirm the
   report text is **identical** both times. Take one screenshot of the dialog with the report.

The report lines quoted below are exact (they were produced by the same calls on the source tree of the candidate).
For a refusal, the pane starts with `Refused:` and ends with
`[d03.reshape.invalid_spec]. Supported alternative: declare the person key, the time key / mapping and the value columns`.

**C1 — AUD161-001, the original blank Excel date (regression)**

Rows: `1 | 2020-01-01 | 5` and `1 | (leave B3 empty) | 6`. Type B2 as a **genuine date** (Excel right-aligns it and shows
a date format, not text).

- C1a, **Time coding** `Numeric time (declare units)`, **Units** `days`, **Origin** empty. Expected: `Refused:` …
  `t: the time values are calendar dates / times (datetime64[us]); numeric coding would use their internal storage
  ticks as times. Choose the Date / time coding with explicit units (e.g. days) and an origin date (e.g. 2020-01-01)
  [d03.reshape.invalid_spec]`. Not expected (the v1.6.1 defect): `1` eligible person or a gap near 9.22 × 10^18.
- C1b, **Time coding** `Date / time (units and origin)`, **Units** `days`, **Origin** `2020-01-01`. Expected lines:
  `Rows with a missing time value (excluded from the visit checks below): 1`,
  `Duplicate (person, time) cells: 0 (ties with different values: 0)`,
  `Persons with >= 2 distinct observed visits (repeated-measures eligible): y 0 -- no person is eligible`; no gap is
  reported.

**C2 — AUD162-001, the text "now" twice**

Rows: `1 | now | 5` and `1 | now | 6` (type the three letters `now`; Excel keeps them as text, left-aligned).
**Time coding** `Date / time (units and origin)`, **Units** `seconds`, **Origin** `2020-01-01`. Expected, identical on
both presses: `Refused:` … `t: a time value is text that is not a fixed, complete date ('now'); write each date as a
fixed, complete ISO date such as 2020-01-31, optionally with a time (2020-01-31 14:30 or 2020-01-31T14:30:00+01:00) (2
row(s)); the Date / time coding reads only fixed, complete dates [d03.reshape.invalid_spec]`. Not expected (the v1.6.2
defect): two visits, `y 1` eligible, or a gap that changes between the two presses.

**C3 — the same fixed date twice (duplicate control)**

Rows: `1 | 2020-01-01 | 5` and `1 | 2020-01-01 | 6`, both typed as genuine dates. **Time coding** `Date / time (units
and origin)`, **Units** `seconds`, **Origin** `2020-01-01`. Expected lines, identical on both presses:
`Duplicate (person, time) cells: 1 (ties with different values: 1)`,
`Duplicate cells with conflicting observed values (each still counts as one visit; not resolved): y 1 cell(s) in 1 person(s)`,
`Persons with >= 2 distinct observed visits (repeated-measures eligible): y 0 -- no person is eligible`.
Optional variant: type both cells as text (`'2020-01-01` with a leading apostrophe): the same lines are expected.

**C4 — two distinct dates (positive control)**

Rows: `1 | 2020-01-01 | 5` and `1 | 2020-01-03 | 6`, both genuine dates. **Time coding** `Date / time (units and
origin)`, **Units** `days`, **Origin** `2020-01-01`. Expected lines, identical on both presses:
`Duplicate (person, time) cells: 0 (ties with different values: 0)`,
`Singletons (one row): 0; persons with irregular gaps: 0 (gaps between distinct times 2 to 2)`,
`Persons with >= 2 distinct observed visits (repeated-measures eligible): y 1`.

**C5 — clock-dependent origins "now" and "today"**

Use the C4 workbook. **Time coding** `Date / time (units and origin)`, **Units** `days`.
- C5a, **Origin** `now`. Expected: `Refused:` … `datetime origin 'now' is not a fixed, complete ISO date / time; write
  each date as a fixed, complete ISO date such as 2020-01-31, optionally with a time (2020-01-31 14:30 or
  2020-01-31T14:30:00+01:00) [d03.reshape.invalid_spec]`.
- C5b, **Origin** `today`. Expected: the same text with `'today'`.
- Then set **Origin** back to `2020-01-01` and press **Inspect**: the C4 report must appear unchanged (a refusal leaves
  nothing behind).

**Record for each case** (in `evidence\excel\EXCEL_RESULTS.txt`): case id, PASS / FAIL, the window title, the cell
format of column `t`, whether both presses gave identical text, and the screenshot file name. No crash and no error
dialog may appear in any case.
<!-- EXCEL_CHECKLIST_END -->

## 3. Offline (G4; OWN-160-02, OWN-163-06) — owner-run, mandatory

The runner's offline round (FQ163, contract F163 bound to the frozen v1.6.3 candidate) creates **temporary Windows
Firewall outbound-block rules scoped to only** the executables found on disk in the portable (exact program paths,
unique rule names), with a **positive network control** before, during and after the block and a record of the
effective firewall state; it runs the representative workflow and **always removes exactly those rules** afterwards,
with a cleanup record and a **restoration proof** (rule set and firewall state equal to the state before). The general
firewall stays **enabled** throughout and is never disabled. The round needs **one** UAC prompt and an attended 20 s
real-window GUI smoke; without elevation the round is BLOCKED, never PASS. A rehearsal (A1) on the published v1.6.2
portable is run first and is never candidate evidence. Failed attempts are preserved. Exact owner commands: the owner
bundle (`docs/v1.6.3/OWNER_ATTENDED_STEPS_v1.6.3.md`).

## 4. Matched performance (G4; OWN-163-05, OWN-163-08.4) — owner-run, mandatory

The four-version comparison of PERF-REV-1 / PERF-REV-2 with the v1.6.3 candidate in place of v1.6.2 (protocol revision
PERF163-REV-1): the official v1.4.0 / v1.5.0 / v1.5.1 portables (required baselines; every hash verified against the
official sums) and the frozen candidate, 2 warm-ups + 20 measured repetitions in attended idle blocks, thresholds and
comparison rules unchanged; the new-only workloads calibrated then timed in their own blocks. Before any block the owner
confirms the candidate substitution (PERF163-C1) and whether the **optional** historical v1.6.1 block is run
(PERF163-C2; it stays v1.6.1 as originally specified, is reported separately and never substitutes a candidate result).
Never run unattended. A readiness check alone supplies no timings. Exact owner commands: the owner bundle.

## 5. Deferred and not claimed (never reported as PASS)

Installer publication and installed qualification, physical display scaling, accessibility audit and clean-machine
installation remain deferred (v1.8 roadmap), kept separate from G4. They are recorded as deferred, not PASS.

## 6. Recording sheet

| Item | Status (PASS / FAIL / BLOCKED / PENDING / PENDING_OWNER) | Evidence file | Notes |
|---|---|---|---|
| §0 identity | | | |
| §1.1 kit real display 509 / 509, 0 widget dialogs | | | |
| §1.1 N1 standalone 9 / 9 | | | |
| §1.2 ATA configured + frozen pilot + killed pilot | | | |
| §1.3 suite of record, time audit, stress checks, traceability + conditional map re-run, Q1, Q2, qualification register | | | |
| §2.1 – §2.22 | | | |
| §2.24 C1 AUD161-001 blank Excel date: numeric refused / Date / time 1 missing time, 0 eligible | | | |
| §2.24 C2 AUD162-001 "now" twice refused, identical on both presses | | | |
| §2.24 C3 fixed date twice: one duplicate cell, 0 eligible | | | |
| §2.24 C4 two distinct dates: 1 eligible, gap 2 to 2 | | | |
| §2.24 C5 origins now / today refused; fixed origin afterwards unchanged | | | |
| §3 offline rehearsal A1 (not candidate evidence) | | | |
| §3 offline candidate A2 (positive control, rules created / removed, restoration proof) | | | |
| §4 owner confirmations PERF163-C1 / PERF163-C2 | | | |
| §4 matched performance (four versions) | | | |
| §4 new workloads (calibration + timing) | | | |
| §4 optional v1.6.1 historical block (separate) | | | |
