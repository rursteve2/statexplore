# Workstream freeze — v1.6.3 freeze and qualification (developer side)

Branch `v163/freeze` from `dev/v163` b65dc06f (every v1.6.3 workstream merged: TIME / AUD162 fixes 86f493f1 + 08dc7caf,
FREEZE162-05 fixture isolation 9486eefb, kit SX-ACC-1.6.3-1 509 / 12 + ATA 0.11.3, runner FQ163 + owner bundle tooling,
records, REV1 corrections 88029a93, final-audit corrections a1bad630 + registers b65dc06f), worktree `E:\sx_v163_freeze` (Windows git, `core.autocrlf=false`). Recipe:
`docs/v1.6.2/WS_FREEZE_NOTES.md` one version further. Scripts: `E:\sx_v163_work\freeze\` (ported from
`E:\sx_v162_work\freeze\`, every path / name / commit id reviewed before use). Nothing is pushed, tagged or published.

## 1. Build commit

This commit is the build commit. Pre-build state: `f163_rules.PENDING_WS163 = ()`; no v1.6.3 docs test reads
`src_digest` (no IDENTITY preset needed). Pre-build sanity `test_v163_records`, `test_v163_records_reconciliation`,
`test_v163_kit`, `test_v163_kit_cases`, `test_v163_kit_fq163`, `test_v163_kit_owner_bundle`, `test_v162_kit_fq162`,
`test_v163_aud162`: 146 passed (`E:\sx_v163_work\ev\freeze\prebuild_sanity_attempt2.log`; attempt 1 on 6d801adb without
`test_v163_aud162`: 71 passed, `prebuild_sanity.log`).

Records preset (lesson FREEZE162-06, test only): `tests/test_v163_records.py` carries, in this commit, the post-freeze
branches of its pre-build rules, keyed on `make_registers.FROZEN`: owner steps DRAFT with placeholders or FINAL with
none and the frozen commit; gate rows NOT_RUN or EVIDENCE_RECORDED on the frozen commit (verdict PENDING the review;
G4 PENDING_OWNER unchanged); qualification runs NOT_RUN / PENDING_OWNER or bound to the frozen commit with evidence
(owner-attended runs stay PENDING_OWNER); qualification-register raw PASS only with v1.6.3 evidence + SHA-256 (no
SX_F162 evidence, disposition never PASS); defect status `CORRECTED_IN_FROZEN_BUILD` allowed once frozen. With
`FROZEN = None` every pre-build assertion is unchanged (11 passed, `prebuild_records_preset.log`). Results of the freeze
are added by the records commit(s) after the build; those commits do not change application bytes
(`src/statexplore/**`, `packaging/**`).

## 2. Attempt 1 (build 3cbbfb8 on 6d801adb, superseded) and the attempt-2 build commit

Attempt 1 built 3cbbfb8 (selftest OK, tree diff = the 5 expected files, pilots 49 + 2 / 32 GUI, configured ATA 471 + 15,
runner bound + PREFLIGHT CLEAN, suite of record 9551 PASS / 0 FAIL / 0 ERROR until it was stopped in its last stage
ata_configured on the integrator's request: the final audit found P3 defects needing `core/structure.py` changes,
a1bad630 + registers b65dc06f). Outputs kept in `E:\sx_v163_work\freeze\superseded_attempt1_3cbbfb8\` (incl. the bound
runner and the partial suite of record); nothing is carried. This commit (45b4b87, cherry-pick of 3cbbfb8 onto b65dc06f)
is the attempt-2 build commit.

## 3. Attempt 2: candidate 45b4b87 (results so far)

Build `45b4b87102fc18c200d890619e0be84f9ed775e1`; `_build.json` 1.6.3 / candidate null / clean, src_digest `d0dbeb1b…`.
Hashes (`E:\sx_v163_work\freeze\candidate_SHA256SUMS.txt`): portable `e0b382e568d531517899e1ae7b2aa8af4d3f278d9701a5a33585d7c097c17c1f`,
exe `c7a007f58a4239e48166c0a4cdf2a1c51f60aa0c70e70ec820f33ce6c1f4f1a8`, source (git archive) `a2c5354f…`, kit `2e569348…`,
ATA kit `6d642d07…`, Setup.exe (not an asset) `43972b55…`.

| Step | Result | Evidence |
|---|---|---|
| `--selftest --full` | OK (37 checks) | `freeze\logs\selftest.txt` |
| Portable vs v1.6.2 | 10803 / 10803; only README.md, StatExplore.exe, base_library.zip, `_build.json`, `_build.txt` differ | `treediff_v162_v163.json` (`f3213ea9…`) |
| Runtime inventory | CANDIDATE_INVENTORY_1.6.0, 8882 files, `f1d7f1a1…` (= INVENTORY_PIN_160) | `Candidate_Runtime_Inventory_1.6.3.json` |
| ATA pilots 0.11.3 (digest 09fc05e2…) | source `…030621_0091acd0` (`f1a5d84f…`) / frozen `…031156_ffd0016c` (`e75d250c…`): 49 CONTRACT_PASS + 2 REFUSAL_PASS + 32 GUI_PASS, 0 FAIL; killed `…032115_38842307` (`1fb39d6f…`): 30 + genuine time-limit failures | `ata\pilots` |
| Declared-skip probe (new + successor-edited tests, SoR environment) | 415 testcases, 8 skips, all declared, 0 failed (266 declarations unchanged, `87b3c499…`) | `skipprobe\probe.xml` |
| Configured ATA | ACCOUNTED QUALIFICATION RUN 471 testcases + 15 subtests passed, RECONCILED; Legacy0112 (the v1.6.2 0.11.2 pilots) + Legacy0111 replays passed; CPython 3.11 + 3.13 | `ata\out_q` (recon.json `26bbb5b7…`) |
| Runner FQ163 (E:\sx163fq) | 377 files; hashes, provenance, acceptance 509 / 12, recovery, offline (19 programs), collect, groups, inventory, ata, seal: 0 refusals; PREFLIGHT CLEAN (383 files, PARTIAL) | `fq\bind*.log`, `superseded_attempt2_q1_sx163fq` |
| Roster / suite of record | 10298 nodes / 56 stages; **RECONCILED: 10033 PASS, 0 FAIL / ERROR / NOT_RUN, 265 declared skips** | `E:\sx163sor\reconciliation.json` (`6caee6f2…`) |
| Kit, real display | first run offscreen (FREEZE163-01, 500 PASS + 9 BLOCKED, kept); **509 / 509 PASS (X163 7 / 7), 16 native dialog interactions**; `-NativeDialogs` N1 9 / 9 | `kitx\…\results` (results ZIP `862aae46…`) |
| Review scripts after (labels / fixed / clock / extra) | 'now' text and origin: typed refusal; fixed date twice: 1 duplicate cell (control); numeric schedules refused; 'today' / NaT / None refused | `freeze\review_after` |
| Trace (trace161/1.1) on the v1.6.3 SoR | 716 rows: 604 ALL_PASS, 101 REFUSAL_VERIFIED, 8 GATE_EVIDENCE_ONLY, 3 PARTIAL, 0 NO_TEST_EVIDENCE | `qualification/trace_v163/` |
| Conditional route map from that trace | 142 routes: 45 ROUTE_NAMED_NODE, 40 SHARED_INVARIANT, 57 OPEN (byte-identical to the pre-freeze map) | `CONDITIONAL_ROUTE_MAP_v1.6.3.csv` |
| Q1 #1 (E:\sx163fq) | 58 PASS_WITHIN_SCOPE + 19 REVIEW_REQUIRED; **v162_kit PASS_WITHIN_SCOPE** (FREEZE162-05 resolved); v163_kit 31 PASS + 4 ERROR (FREEZE163-02, path 260 characters); Q2 stopped by me | `ev\freeze\FREEZE163-02` (`SX_F163_Q1_20261223_102624_42b170ee.zip` `7e02f33d…`) |
| Runner re-bound at E:\q3 | fresh assembly from the frozen source, same bind sequence, PREFLIGHT CLEAN (383 files) | `runner3_steps.txt` |
| Q1 #2 (E:\q3) + 2 runner retries | 16 PASS + 6 REVIEW_REQUIRED, then suite_g8 BLOCKED ([WinError 1455] paging file too small) each time: FREEZE163-03 | `ev\freeze\FREEZE163-03` |
| Stress | see `freeze\stress\out\STRESS_SUMMARY_v163.md` (`3d0c5e83…`): 1M-row inspector (numeric, date, ISO text) identical across reps, typed refusals, XLSX 200k, GUI 25x, cancel / recovery 3x 98 passed, ATA stress 3 cycles | Run register STRESS_REGRESSION |

### Script port review (E:\sx_v163_work\freeze, ported from v1.6.2)

Fixed before use: commit ids (build commit; history range dc386fb..v163/freeze), version names, inherited inputs = the
v1.6.2 freeze inputs (PF v0.19.0 / v0.19.1 included), env from `env_f162.bat` + `ATA_LEGACY112_ZIPS` = the three v1.6.2
pilots, `tools\fq163\mk_runner_f163.py`, treediff v1.6.2 → v1.6.3, staging paths, CRLF for every .bat, PF130 dest
`tests/fixtures/v163/PF130_candidate`, declared-skip probe with a short basetemp. Found in use: the kit driver lacked
`-RealDisplay` (FREEZE163-01); the 20-character runner root is too long for F163 (FREEZE163-02).

## 4. Not done (blocked) and open items

- **Q1 / Q2 incomplete (FREEZE163-03):** host commit memory (other applications) is exhausted during suite_g8. Resume
  after freeing memory: `E:\sx_v163_work\freeze\q12r.sh` (runner retry of the blocked stage + the remaining stages, then
  evidence pin, manifest + preflight, Q2). Then: PF130 (`kitpf.sh`), Q2-POWER-ENV recheck, staging `publish163`,
  privacy / host / identifier / history gates, owner bundle + relocated READY preflight, the records fill (FROZEN,
  RUN_RESULTS / GATE_RESULTS, qualification register, owner steps, release notes).
- FREEZE163-02: runner-only rule change (ROOT_MAX_CHARS for F163) for the integrator / owner; the owner bundle's default
  runner root `%SystemDrive%\sx163fq` has the same depth (owner rounds do not run v163_kit).
- G4 (offline firewall round, matched timing, real Excel) PENDING_OWNER; not run.
