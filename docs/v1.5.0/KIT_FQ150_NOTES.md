# Replacement text for `docs/v1.5.0/KIT_FQ150_NOTES.md` (paste over the whole file at integration)

# Final Qualification runner 1.0.0-F150.1 (kit workstream notes)

Status: **prepared, UNBOUND, not run** (revision 2026-12-12). The v1.5.0 final qualification runner `1.0.0-F150.1` (revision of `1.0.0-F150.0`) was
versioned from the actual v1.4.0 bound runner `0.9.2-F140.3` (handoff 11 section 2) in the kit workstream's scratch folder
(`kit/FQ150`, outside the repository). It is a copy; the v1.4 runner was not modified. No Q1, Q2, performance, real-display,
native dialog, ATA, PF, or offline stage was run against a candidate; no firewall rule was created; the GUI was not
launched.

## What it is

- One binding file, `BINDING_F150.json`, holds every candidate identity (50 placeholders starting with `@@UNBOUND`); every
  entry point refuses (`REFUSED[UNBOUND_PLACEHOLDER]`) before creating anything. `worker.R` (`d7fe1f46...`) and
  `r/packages.lock.json` (`812edbf6...`) are predeclared constants. `BIND_F150.md` is the step list with exact commands
  for all 50 placeholders; `tools/bind_f150.py` computes every value from the frozen artifacts (subcommands hashes,
  provenance, inventory, acceptance, groups, recovery, ata, pf017, offline, perf, seal, evidence, verify, coverage),
  checks everything before writing once, and never rebinds.
- Inherited stages, rosters and negative controls are all kept. Q1 = 35 stages (10 inherited unchanged, 13 rebound,
  12 new); Q2 = 26 (8, 13, 5). Separate rounds: PERF (matched, rebound), PERFCAL / PERFNEW (new MI / teaching workloads),
  OFFLINE (new).
- Acceptance kit SX-ACC-1.5.0-1: the current dev/v150 contract (345 inherited + C15 7 + P15 5 + R15 4 + T15 4 + M15 11 +
  G15 11 + N1 9 = 396 checks, 12 measurements) satisfies the runner rule unchanged; the roster is bound from the frozen
  candidate's own `contract.py`. Full kit only on the real display (`-RealDisplay`); N1 BLOCKED offscreen is a FAIL.
- Offline (owner decision 2026-12-12): temporary outbound-block rules for StatExplore.exe, `Rscript.exe` / `R.exe` in
  `R\bin` and `R\bin\x64`, and `R\bin\x64\Rterm.exe` (6 programs), each scoped by program path only, unique names
  `SX150-OFFLINE-<stamp>-<n>`; every rule verified before the workload, removed in `finally` and each name verified
  absent; unrelated rules and profiles unchanged; not elevated => BLOCKED; the socket monitor stays supplementary.
  `f150_offline.verify_evidence()` re-checks the evidence (a missing Rterm rule is ROSTER_MISSING_ROW). Session folder
  `OfflineRuns\`.
- PF v0.17.0: the runner qualifies the PRIVATE archive (`inputs.pf017`, 6ab3de15..., manifest + comparator re-execution)
  and pins the PUBLISHED copy `...v0.17.0.public-1.zip` (`inputs.pf017_public`, 6889fd97..., predeclared) with the pinned
  changed members; the pf017 stage proves it is the declared derivative (every other member byte-identical, note hashes =
  private / public members). Placeholder count unchanged (50).
- Matched performance (inherited workloads): v1.4.0 stable vs v1.5.0, corrected v1.4 harness (`efca4eb3...`), 1 warm-up +
  10 interleaved pairs, thresholds unchanged (>20 %, >= 1 s, load 25 %).
- New MI / teaching workloads (no v1.4 predecessor): driver `perf_newwl_f150.py` (runner code; no application hook) drives
  the candidate's own frozen bytecode / real pages through the pinned harness host and Job Object accounting. 13 workloads
  / 23 variants: MI-W01 PMM scaling grid (n {1k, 10k} x p {5, 15} x m {5, 20} x maxit {5, 10}, 2^(4-1) half fraction),
  MI-W02 Cancel + m extension, MI-W03 one large-n bounds run (n 100k), MI-W04 categorical routes, MI-W05 cluster key,
  MI-W06 pooled analyses + export, MI-W07 save / reopen / delete / recovery, MI-W08 UI latency + Cancel (GUI), MI-W09
  Little's MCAR, MI-W10 delta grid, TE-W01 lessons + first plot (GUI), TE-W02 simulations + Cancel, TE-W03 educational code
  export. Protocol: calibration 1 + 3, timing 1 + 5 (MI-W03 once). Each session prints its estimate (application
  estimator + predeclared allowances) and refuses to start above 2.5 h: calibration 1.64 h, timing 2.36 h. Absolute
  ceilings: Cancel <= 5 s, GUI stall p95 <= 250 ms, peak commit <= 4 GB. Budgets (95) are placeholders until a calibration
  session on the frozen candidate (idle machine, before any candidate timing); `bind_f150.py perf` derives them by the
  predeclared rule; a timing session refuses any budget that differs from that rule (no loosening after results).

- **Performance deferred by the owner (OWN-150-09, 2026-12-12; runner 1.0.0-F150.1):** no matched PERF vs v1.4.0, no
  new-workload calibration or timing; not a PASS. `perf.disposition` = DEFERRED_OWNER_APPROVED; the three calibration values
  are explicit nulls (placeholders 50 -> 47); PERF / PERFCAL refuse with DEFERRED_OWNER_APPROVED; `contracts/perf_f150.json`
  is sealed as the DEFERRED skeleton; the stage inventory marks both perf rounds DEFERRED_OWNER_APPROVED; Q1 / Q2 / OFFLINE
  sessions record the disposition. The perf code and contract are kept unchanged for later use. G4 performance is recorded
  as DEFERRED_OWNER_APPROVED.

## Self-test (synthetic stand-ins only)

`Run_Selftest_F150.bat` with the v1.4 runner's isolated venv (CPython 3.11.1): inherited `selftest.py` 16/16;
`selftest_f150.py` 170/170; `tools/selftest_bind_f150.py` 71/71 (all exit 0). Negative controls refuse with their named
reasons (unbound placeholder, mismatched exe / runtime / archive / evidence, tampered evidence, missing / extra /
duplicate roster rows, inherited check removed, contract edited after sealing, loosened threshold or budget, offscreen kit
/ N1 run, offline without elevation, offline rule missing / extra / narrowed / not removed, calibration over a ceiling or
of another executable / driver, session estimate over the cap). The non-GUI workload functions were smoke-run once with
tiny parameters against the source tree (not the candidate, not timing evidence).

## Findings for the integrator (kit)

1. G15: resolved (present in the current contract, 396 checks).
2. Offline Rterm.exe: resolved by the owner decision of 2026-12-12 (implemented and self-tested).
3. `matched_power` keeps the inherited environment anchor; `Q2-POWER-ENV` is expected to fail again (v1.4 deviation was
   build-specific).
4. MI / teaching workload driver: implemented (runner code); the two GUI workloads (MI-W08, TE-W01) were not executed at
   preparation (no GUI launch); their first execution is the calibration session. If PySide6 cannot start in the bytecode
   host, the smallest fallback hook is a `--perf-gui <variant json> --out <dir>` branch next to `--ata-gui`.
5. Binding blockers after the build: the ATA adapter's `INVENTORY_BOUND_150` must be set after rebuilding the inventory from
   the real portable; ATA anchors / runtime files and the configured-suite counts come from a kit verification run and a
   qualification-mode configured run.

Binding procedure: `BIND_F150.md`; change list, stage inventory diff and exclusions: `BINDING_REPORT_F150.md` in the
runner folder.
