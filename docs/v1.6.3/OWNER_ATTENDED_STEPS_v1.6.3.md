# StatExplore 1.6.3 — the owner-run checks (G4: real Excel, offline, matched performance)

**FINAL for the frozen candidate (2026-12-23).** The values below are those of the frozen build and the owner bundle
built from it (its preflight was READY from a relocated root on the developer computer); this page travels with the
bundle. The owner runs these checks personally on the final Windows portable (OWN-163-05 / -06); until they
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
| Build commit | `45b4b87102fc18c200d890619e0be84f9ed775e1` |
| `StatExplore-1.6.3-portable.zip` | `e0b382e568d531517899e1ae7b2aa8af4d3f278d9701a5a33585d7c097c17c1f` |
| `StatExplore.exe` | `c7a007f58a4239e48166c0a4cdf2a1c51f60aa0c70e70ec820f33ce6c1f4f1a8` |
| `StatExplore-1.6.3-Acceptance-Kit.zip` | `2e569348ac122ce1c82813def6af8f672363c63ccb7b616aa9af21acf098863c` |
| Owner bundle `SHA256SUMS.txt` | `fb42a45975deae7889355dede71adfdb1649688001c9936da7eaf055db88a584` |
| Protocol | PERF163-REV-1 (`46b7a2a7b6406dd8231b09739f095a607667497a0f9b20d5d4309e4657cd8314`); optional historical block file `474eb0c86ecb606de3396609ef6110208b4af5aa6e0847ec4be887077c9a4f97` |

Prerequisites (the preflight checks them, installs nothing): Windows with every firewall profile enabled, Python 3.11
x64 with numpy for the timing harness, Microsoft Excel (desktop) for part C, enough free disk space.

Runner root (FREEZE163-02, accepted P3, fix deferred to the next version): the bound runner's own rule allows a root
of up to 20 characters, but the runner's `v163_kit` stage needs a root of **at most 9 characters** (deeper paths pass the
Windows 259-character limit). The owner rounds below do not run `v163_kit`; if you ever run a Q1 round with this
runner, set `SX_RUNNER_ROOT` to a short root such as `%SystemDrive%\q3`.

## 0. Preflight (read-only)

1. Open a **normal** (not administrator) Command Prompt in the bundle root.
2. Run `Preflight.cmd`. Expected: `READY`, every file verified by SHA-256, no `SX163-OFFLINE-*` firewall rule left over.
   The record is written to `evidence\preflight\`. If it is not READY, stop and send the record to the developer.
3. Run `Stage.cmd` once (extracts the candidate and the baselines under `work\` and places the bound runner).

## A. Offline test — one UAC prompt per round, attended

Temporary outbound-block rules scoped to only the portable's executables, a **positive network control** before /
during / after, the offline workload, then exactly those rules removed with a cleanup record and a
**restoration proof**. **The general firewall stays enabled; never disable it.**

- **A1 rehearsal** on the published v1.6.2 portable (method evidence only): README.md section A1 of the bundle: from `%SX_RUNNER_ROOT%`, `f163_offline.py round --contract inputs\rehearsal\rehearsal_contract_v162_f163.json` with the v1.6.2 portable and kit of `inputs\rehearsal\` (contract `21be7a26…`)
- **A2 candidate round**: README.md section A2: from `%SX_RUNNER_ROOT%`, `Run_Offline_F163.cmd` with `inputs\candidate\StatExplore-1.6.3-portable.zip` and `inputs\candidate\StatExplore-1.6.3-Acceptance-Kit.zip` (sealed contract `c28463ab…`). Keep the result also when it is FAIL or BLOCKED.
- The 20 s GUI smoke: a StatExplore window (`StatExplore 1.6.3`; `1.6.2` in A1) opens and closes by itself; do not
  touch it.

## B. Matched performance — idle, attended blocks

Before the first block, confirm in writing: **PERF163-C1** (v1.6.3 as the candidate in place of v1.6.2) and
**PERF163-C2** (whether the optional historical v1.6.1 block is run; it stays v1.6.1 unless you confirm a switch).
Then `Session_Init.cmd`, the blocks B1 – B3 = `work\src\statexplore-1.6.3\tools\perf_block.bat work\G4_v163 1` / `2` / `3` (README.md sections B1 – B5) (2 warm-ups + 20 measured repetitions per version,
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
