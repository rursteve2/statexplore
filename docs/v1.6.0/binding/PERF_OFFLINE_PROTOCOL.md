# G4 — matched performance and actual offline protocol (pre-registered, binding)

Pre-registered 2026-12-14, before any v1.6.0 candidate exists. The thresholds below come from the last
**accepted and executed** protocol: v1.4.0 PERF `SX_F140_PERF_20261211_094732_116ea6e8.zip` (owner decision 6,
2026-12-11, harness `SX-BENCH-FROZEN 1.0.0-reviewer-fix1`, SHA-256 `efca4eb3…`). New-workload budgets come from the
v1.5.1 runner contract `contracts/perf_f151.json`. Those workloads were predeclared but never run (OWN-151-01).

Nothing here may change after the first candidate measurement. Any change needs a dated protocol revision made **before**
the affected run, recorded in the run manifest. Owner decisions in force:
- OWN-160-02: offline method.
- OWN-160-03: owner-attended idle machine, never unattended.
- OWN-160-01: publication after green gates.

## Part A — matched performance

### A1. Artifacts

All four artifacts are the official portables, verified against `References/Baseline_Assets.csv` SHA-256 before every
session:
- v1.4.0 (`fa919a9`, exe `0c9fb66a…`)
- v1.5.0 (`241076d`)
- v1.5.1 (`2d8f5fd`)
- the frozen v1.6.0 candidate

Every artifact runs with its **own** acceptance kit for tier K. Same host, same storage volume (E:), same CPython 3.11.1
harness host, and the same TEMP/TMP/TMPDIR on E:.

### A2. Harness

`tools/sx_bench_frozen.py` 1.0.0 handles two artifacts with order `ab|abba`. v1.6 needs a version bump to
**SX-BENCH-FROZEN 1.1.0** (owned by workstream K). The changes are limited to:
- N ≥ 2 artifacts.
- Order `random`: per repetition, a seeded random permutation of the artifacts. Seed `20261214`. The schedule is written
  to `session.json` **before** the first run.
- Pairwise comparison of the candidate against each baseline.
- Warm-up count as a parameter.

Workloads, fixture generator (seed 20261202, 100,000 rows), tiers, metric definitions, the LOADED rule and thresholds stay
byte-identical in meaning. A `selfcheck` proves the workload lists and fixture bytes are unchanged. The v1.4.0
reviewer-fix (controller identity, TEMP alignment, stricter load accounting) is retained.

### A3. Common (overlapping) workloads

Tiers E, B and K exactly as in v1.4.0:
- **E**: `--selftest`, GUI launch to first window, `--ata-pilot` cases ATA-001/003/004/101/113.
- **B**: frozen bytecode phases — import, R start, data load, fit per inherited analysis, report, export, Rscript replay,
  project save/open, Research Design.
- **K**: kit cases 60, 61, A3, B1 (100k import, 100k lmer search, large project, cancellation latency).

A workload that does not exist in an older artifact is compared only among the artifacts that have it. The absence is
listed, never imputed.

### A4. Repeats and order

- **2 warm-ups + 20 measured repeats** per artifact (protocol 11 minimum).
- Order: per repetition, a random permutation of the 4 artifacts, so every repetition block contains each artifact once
  (paired design).
- Identical inputs, seeds and expected outputs across artifacts.
- All result tables must be identical across artifacts for overlapping analyses, and the base-R oracle must match at rel
  1e-9. A speed-up from skipping work is a FAIL.

Estimated duration (from the v1.4.0 session: 22 runs in 84 min, about 3.8 min/run) for 4 × 22 = 88 runs: **about 5.6 h**.
The session is split into **3 owner-attended blocks** of about 2 h each (OWNER_DECISION_REQUEST D8):
- Each block holds whole repetition blocks (every artifact once per repetition).
- Warm-ups (2 per artifact) are repeated at the start of every block and are never measured.

### A5. Idle criteria and exclusions (predeclared)

**Owner attestation (OWN-160-03), at the start of each block:** heavy applications closed, no interactive use, Windows
Update not installing. The harness records this; it is not a measured control.

**LOADED rule (inherited `is_loaded`).** A run is LOADED if any of these holds at start or end:
- another R, Python or StatExplore process is running, other than the verified controller;
- a process is unreadable;
- system CPU busy is above **25 %** over 1 s.

**New in v1.6**, because this machine is memory-constrained (lessons):
- A run is LOADED if available physical memory is below **4 GB** at its start.
- Power plan, CPU count, OS build, Python and R versions are recorded per block.

**Handling:**
- LOADED runs are excluded as acceptance evidence but kept raw.
- The repetition block is re-run until 20 valid blocks exist, with at most 30 attempted blocks. Beyond that the result is
  BLOCKED and goes to the owner, never PASS.
- A sensitivity analysis recomputes every flag with LOADED runs included, and is reported side by side.
- Stray processes: at the end of each run, no Rscript/Rterm/StatExplore process may remain. A survivor is a FAIL of that
  run.

### A6. Metrics and thresholds (pinned from v1.4.0)

**Metrics per workload:**
- wall, CPU (app / R / other scopes);
- peak working set and peak commit per process and per job;
- temporary disk growth;
- worker launch time;
- cancellation latency;
- the GUI first-window time;
- process count.

**Statistics:** median, IQR and range per artifact; paired per-repetition differences and their median.

**Flags (identical to v1.4.0 `compare`):**

| Constant | Value | Meaning |
|---|---|---|
| `REGRESSION_REL` | 0.20 | relative median regression above 20 % … |
| `NOISE_FLOOR_S` | 0.05 s | … with an absolute increase of at least 0.05 s … |
| `NOISE_FLOOR_MB` | 10 MB | … or at least 10 MB |
| `ABS_DELAY_S` | 1.0 s | median increase of at least 1 s at any percentage |

**Primary comparison:** candidate vs v1.5.1. Secondary: candidate vs v1.5.0 and vs v1.4.0.

**Disposition:** a flag is never a blanket pass. Each flag gets a root-cause investigation with absolute and relative
impact and oracle equality, then an owner disposition. There are no new or changed thresholds.

### A7. New v1.6 workloads

There is no predecessor, so they are calibrated and budgeted rather than compared.

**Inherited from the predeclared F151 contract** (driver `perf_newwl_f151.py` and the F151 calibration rule), unchanged
and now executed:
- MI-W01 … MI-W10
- TE-W01 … TE-W03

**New for v1.6.0** (variants fixed now, synthetic, seeded):

| ID | Workload (exact app operation) | Variants |
|---|---|---|
| SC-W01 | Scale scoring + lineage (D02) | n ∈ {10k, 100k} × 50 items, 5 subscales, 10 % missing |
| SC-W02 | Reshape long↔wide + inspector (D03) | 100k persons × 10 waves |
| RE-W01 | α + ω with BCa bootstrap B = 2000 (R01/R02/R08) | n = 2000, k ∈ {10, 30} |
| RE-W02 | Polychoric matrix + ordinal ω (R06/F03) | p = 20, n = 2000, 5 categories |
| AG-W01 | Agreement (κ, Fleiss, Krippendorff with bootstrap) and ICC (A01–A05) | 500 subjects × 6 raters |
| FA-W01 | EFA ML + oblimin (50 starts) + PA B = 1000 permutation (F02/F05/F07) | p = 60, n = 5000 |
| FA-W02 | Bootstrap stability B = 500 (F08) | p = 24, n = 1000 |
| LM-W01 | Crossed LMM (L02) | n = 50k, 500 × 200 crossed levels |
| LM-W02 | NB2 GLMM AGHQ with offset (L04, GLMMadaptive) | n = 20k, 1000 clusters, RI+RS |
| LM-W03 | Marginalised GLMM predictions, 2-D quadrature (L10) | 200-point grid |
| PW-W01 | Simulation power, lmer refits (P01/P06) | fixed R = 1000; adaptive run to cap; Cancel probe |
| MI-W11 | 2-level imputation 2l.norm/2l.lmer + pooled LMM (I03/I04) | n = 10k, 200 clusters, m = 20 |
| AM-W01 | AMD mixed candidate search + grouped CV (V01/V02) | 12 candidates, 5 folds |
| ED-W01 | Concise R code generation and export for all new routes (T04) | all shipped route keys |

**Protocol for new workloads** (justified before execution: no baseline comparison, budget only):
- Calibration: 2 warm-ups + 5 repeats.
- Timing: 2 warm-ups + 10 repeats, rep-major round-robin.

**Budget per metric (inherited calibration rule):**

budget = round_up(max(1.5 × calibration max, calibration max + floor), 2 significant digits)

where the floor is 1 s, 50 ms or 50 MB depending on the unit.

**Absolute ceilings (inherited, predeclared):** every sample must satisfy all of these.
- Cancel latency ≤ 5 s.
- GUI event-loop p95 ≤ 250 ms during runs.
- Peak commit ≤ 4096 MB.

**Session cap:** 2.5 h per new-workload session (inherited). The estimate is printed before start, and the session
refuses to start if the estimate exceeds the cap.

**Identity:** result digests are identical across repetitions and equal to calibration.

## Part B — actual offline qualification (OWN-160-02)

**Method.** Temporary Windows Firewall **outbound-block** rules, created by **one elevated prompt**, for **every
executable bundled in the frozen portable**. Each rule is scoped by its exact program path only: all profiles, and no
port, address, protocol, interface or service narrowing.

The program list is **inventoried from disk** at round start: every `*.exe` and `*.com` under the portable. It must equal
the predeclared list, which is frozen in the runner contract when the candidate is bound. A difference refuses the round.

The expected list, from the v1.5.1-equivalent layout and this workstream's inspection of `r/library` and R 4.6.2:
- `StatExplore.exe`
- `R/bin/{R,Rscript}.exe`
- `R/bin/x64/{R,Rscript,Rterm,Rcmd,Rgui,Rfe,RSetReg,open}.exe`
- `rlib/processx/bin/x64/{px,sock,supervisor,interrupt}.exe`
- `rlib/ps/bin/x64/{px,interrupt}.exe`
- any `.exe` inside `_internal/`

The inherited F151 list (6 programs) is **extended** to all of these, per "and any other bundled child executables".

**Positive network control.** All three steps are required. The probe is a 5-line R script run by the **bundled**
`R/bin/x64/Rscript.exe`: `socketConnection` / `url()` to a fixed public HTTPS host, 10 s timeout, with the outcome
recorded.

1. Before rules are created: the bundled probe **succeeds**. This proves the host is online and the probe works. If it
   fails, the round is BLOCKED.
2. With rules active and verified:
   - the bundled probe **fails** with a connection error;
   - the same probe through an **unblocked control executable** (the runner's own `python.exe` socket connect, or
     `Test-NetConnection -Port 443`) **succeeds**. This proves the block is program-specific and the machine is still
     online.
3. After rule removal: the bundled probe succeeds again (restoration).

**Effective firewall state record (before, during and after):**
- `Get-NetFirewallProfile` for all profiles: Enabled, DefaultOutboundAction, AllowLocalFirewallRules (a GPO override is
  detected).
- `Get-NetConnectionProfile`: the active profile.
- `Get-NetFirewallRule -PolicyStore ActiveStore` for every created name, with its application, port, address, interface
  and service filters. This is the effective store, not only the persistent one.
- `netsh advfirewall show allprofiles`.
- A snapshot of all rule names before and after. Unrelated rules and profile settings must be byte-identical before and
  after.

**Workload while blocked.** This is a full representative workflow on the exact frozen candidate:
- `--selftest --full`;
- real-display GUI launch smoke (alive 20 s);
- the kit subset: inherited `D,I,A5,B1,F1,C15,P15,R15,T15,M15,G15` **plus** the new v1.6 kit cases for reliability,
  agreement, EFA, crossed LMM, NB2 GLMM (GLMMadaptive), simulation power with Cancel, 2-level MI, education code
  copy/export, Visualization Studio plot export, project save/reopen and replay.

A socket monitor of every StatExplore/R/child process runs throughout as supplementary evidence. A socket monitor alone is
never a PASS (11 §Offline).

**Cleanup.**
- Rules are named `SX160-OFFLINE-<stamp>-<n>`.
- They are always removed in a PowerShell `try/finally`, and the absence of every name is verified.
- `--cleanup <stamp>` exists for a killed run.
- Without elevation the round is BLOCKED, never PASS.

**Pass rule.** All of the following:
- the program inventory equals the contract;
- one verified rule per program before the workload;
- positive controls 1–3 as specified;
- workload passed;
- no connection attempt by any blocked process succeeded;
- rules removed;
- unrelated firewall state unchanged.

**Known limitation (recorded).** The workload is started from the elevated runner, as in F151. Program-path firewall
rules apply regardless of the integrity level, and this is stated in the evidence.

**Implementation.** Runner F160 (workstream K) derives `f160_offline.py` / `SX160_Offline_Firewall.ps1` from the F151 pair.
It adds the disk inventory, the three-step positive control and the ActiveStore record. The integrator binds and seals the
contracts before the candidate exists.
