# StatExplore 1.6.3 — the owner-run checks (G4: real Excel, offline, matched performance)

**DRAFT, prepared before the build (2026-12-22). Do not run anything yet.** Every `@@…@@` value is filled by the
developer after the frozen candidate is built and bound; the developer then sends the final version of this page with
the owner bundle. The owner runs these checks personally on the final Windows portable (OWN-163-05 / -06); until they
exist, G4 is **PENDING_OWNER** (not DEFERRED, never PASS). Every step uses the exact frozen v1.6.3 candidate below;
nothing is rebuilt and no result of v1.6.2 (build `dc386fb`) counts for v1.6.3.

## Portable-first: everything comes from the owner bundle

The developer delivers one folder, the **owner bundle** `SX163OB` (built by `tools/fq163/mk_owner_bundle_f163.py`, runner
workstream FQ163). Copy it to a short folder on any local drive of your computer (the bundle root must be at most 40
characters, for example a folder directly below a drive root) and run everything from there. Every path below is
**relative to the bundle root**; the bundle never assumes a drive letter or a developer folder, and its own
`Preflight.cmd` checks that.

| Item | Value |
|---|---|
| Build commit | `@@BUILD_COMMIT@@` |
| `StatExplore-1.6.3-portable.zip` | `@@PORTABLE_SHA256@@` |
| `StatExplore.exe` | `@@EXE_SHA256@@` |
| `StatExplore-1.6.3-Acceptance-Kit.zip` | `@@KIT_SHA256@@` |
| Owner bundle `SHA256SUMS.txt` | `@@BUNDLE_SUMS_SHA256@@` |
| Protocol | PERF163-REV-1 (`@@PERF_PROTOCOL_V163@@`); optional historical block file `@@PERF_PROTOCOL_OPT_V161@@` |

Prerequisites (the preflight checks them, installs nothing): Windows with every firewall profile enabled, Python 3.11
x64 with numpy for the timing harness, Microsoft Excel (desktop) for part C, enough free disk space.

## 0. Preflight (read-only)

1. Open a **normal** (not administrator) Command Prompt in the bundle root.
2. Run `Preflight.cmd`. Expected: `READY`, every file verified by SHA-256, no `SX163-OFFLINE-*` firewall rule left over.
   The record is written to `evidence\preflight\`. If it is not READY, stop and send the record to the developer.
3. Run `Stage.cmd` once (extracts the candidate and the baselines under `work\` and places the bound runner).

## A. Offline test — one UAC prompt per round, attended

Temporary outbound-block rules scoped to only the portable's executables, a **positive network control** before /
during / after, the offline workload, then exactly those rules removed with a cleanup record and a
**restoration proof**. **The general firewall stays enabled; never disable it.**

- **A1 rehearsal** on the published v1.6.2 portable (method evidence only): `@@OFFLINE_REHEARSAL_COMMAND@@`
- **A2 candidate round**: `@@OFFLINE_CANDIDATE_COMMAND@@`. Keep the result also when it is FAIL or BLOCKED.
- The 20 s GUI smoke: a StatExplore window (`StatExplore 1.6.3`; `1.6.2` in A1) opens and closes by itself; do not
  touch it.

## B. Matched performance — idle, attended blocks

Before the first block, confirm in writing: **PERF163-C1** (v1.6.3 as the candidate in place of v1.6.2) and
**PERF163-C2** (whether the optional historical v1.6.1 block is run; it stays v1.6.1 unless you confirm a switch).
Then `Session_Init.cmd`, the blocks `@@PERF_BLOCK_COMMANDS@@` (2 warm-ups + 20 measured repetitions per version,
v1.4.0 / v1.5.0 / v1.5.1 / v1.6.3; thresholds unchanged), calibration and timing of the new workloads, and the
comparison. Never run unattended; close other programs and do not use the PC while a block runs. If a block is
interrupted, follow the bundle's interruption-recovery section (`Status.cmd` shows what is complete); never edit a
result file.

## C. Real Excel checks (OWN-163-06)

Follow `inputs\excel\EXCEL_CHECKLIST_v1.6.3.md` in the bundle (the same text as §2.24 of
[manual_acceptance_v1.6.3.md](manual_acceptance_v1.6.3.md)): cases C1 – C5 (the original AUD161-001 blank Excel date,
"now" twice, a fixed date twice, two distinct dates, origins now / today). Save the workbooks, screenshots and
`EXCEL_RESULTS.txt` in `evidence\excel\`.

## D. Evidence

Run `Collect_Evidence.cmd`: one evidence ZIP with its own `SHA256SUMS.txt` under `evidence\collected\`. Send that ZIP
to the developer unchanged; it passes the evidence sanitizer before any further use.
