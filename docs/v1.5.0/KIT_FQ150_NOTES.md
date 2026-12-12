# Final Qualification runner 1.0.0-F150.0 (kit workstream notes)

Status: **prepared, UNBOUND, not run.** The v1.5.0 final qualification runner `1.0.0-F150.0` was versioned from the
actual v1.4.0 bound runner `0.9.2-F140.3` (handoff 11 section 2) in the kit workstream's scratch folder (`kit/FQ150`,
outside the repository). It is a copy; the v1.4 runner was not modified. No Q1, Q2, performance, real-display, native
dialog, ATA, PF, or offline stage was run; no firewall rule was created; the GUI was not launched.

## What it is

- One binding file, `BINDING_F150.json`, holds every candidate identity (build commit, src_digest, source / portable /
  acceptance kit / ATA kit / PF v0.17.0 archive hashes, StatExplore.exe / Rscript / `_build.json` pins, runtime inventory,
  kit / ATA / source / PF rosters and counts, perf budgets, Q1 evidence pin). Placeholders start with `@@UNBOUND`; every
  entry point refuses (`REFUSED[UNBOUND_PLACEHOLDER]`) before creating anything. `worker.R` (`d7fe1f46...`) and
  `r/packages.lock.json` (`812edbf6...`) are predeclared constants (hard constraints), not placeholders.
- Inherited stages, rosters and negative controls are all kept. Q1 = 35 stages (10 inherited unchanged, 13 rebound,
  12 new); Q2 = 26 (8, 13, 5). Separate rounds: PERF (matched, rebound), PERF new workloads (new), OFFLINE (new).
- New stages: `native_dialogs` (N1 on the real display), `ata_configured` (adapter 0.10.0 / ATA-CONTRACT-1.9.0 configured
  suite), `pf017` (PF v0.17.0 manifest + PF086-104 oracle re-execution), `pf042_044` (inherited anchors recomputed with the
  candidate's bundled R), `v150_{mi,pool,teach,rcode,prec,carry,migui,other}` (pinned `tests/test_v150_*` suites; the 8
  inherited round-robin groups now exclude `test_v150_*`).
- Rebound: `frozen_acceptance` runs the FULL SX-ACC-1.5.0-1 kit through the kit launcher with `-RealDisplay`; evidence must
  match the bound roster exactly and the summary line "File dialogs: ..." must report 0 Qt widget dialog interactions
  accepted in-process (N1 BLOCKED offscreen is a FAIL). `ata`/`ata_timeout` take the roster from the binding; Q2 requires
  the pinned, reviewed Q1 evidence ZIP.
- Offline: owner-approved temporary outbound-block firewall rules for only StatExplore.exe and the bundled R `Rscript.exe` /
  `R.exe` (`R\bin`, `R\bin\x64`), unique names `SX150-OFFLINE-<stamp>-<n>`, verified, always removed in `finally` and the
  removal verified; unrelated rules and profiles must be unchanged; not elevated => BLOCKED.
- Performance: v1.4.0 stable vs v1.5.0 with the corrected v1.4 harness (reviewer fix `efca4eb3...` over the original
  `bd0b3dea...`), 1 warm-up + 10 interleaved pairs, thresholds unchanged (>20 %, >= 1 s, load 25 %); 11 new MI / teaching
  workloads with budget placeholders to calibrate before candidate timing.

## Self-test (synthetic stand-ins only)

Inherited `selftest.py` 16/16 PASS; `selftest_f150.py` 82/82 PASS (CPython 3.11.1, isolated runner venv). Each negative
control refused with its named reason: unbound placeholder, mismatched exe, mismatched runtime file, mismatched PF /
fixture archive, PF manifest mismatch, Q1 archive changed before Q2, newer unreviewed Q1 ZIP, tampered evidence ZIP,
missing / extra / duplicate / substituted roster rows (kit, N1, ATA, PF), inherited kit check removed, G15 absent,
coverage roster differs, contract file edited after sealing, loosened perf threshold, offscreen kit / N1 run, offline
without elevation. Positive controls with a synthetic consistent binding pass. The offline PowerShell script parses; the
launchers refuse while unbound.

## Findings for the integrator (kit)

1. The kit contract in this branch declares SX-ACC-1.5.0-1 = 345 + C15 7 + P15 5 + R15 4 + T15 4 + M15 11 + N1 9 =
   385 checks, 12 measurements, and **no G15** (MI GUI). The runner predeclares G15 as a required new case; binding
   refuses the current contract. Add G15 before the freeze, or record the decision to drop it and update the runner.
2. The approved offline rule list does not include `R\bin\x64\Rterm.exe`, the process that runs R code when Rscript / R.exe
   start it. Its sockets are monitored (supplementary); blocking it needs a new owner approval.
3. `matched_power` keeps the inherited environment anchor; `Q2-POWER-ENV` is expected to fail again (v1.4 deviation was
   build-specific).
4. No MI / teaching performance workload driver exists in the source yet; budgets are placeholders.
5. The ATA adapter draft in this branch is 0.10.0 with 39 + 4 cases (ATA-216..219); counts stay placeholders until frozen.

Binding procedure, placeholder list, stage inventory diff and exclusions: `BINDING_REPORT_F150.md` in the runner folder.
