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

## 3. Attempt 2: frozen candidate 45b4b87 (results)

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
| Q1 #3 (E:\q3, `--retry-blocked` after the integrator ended the orphaned suite_g8 tree, PID 229604) | **77 stages: 59 PASS_WITHIN_SCOPE, 18 REVIEW_REQUIRED, 0 FAIL / BLOCKED**; v162_kit 30 / 30, v163_kit 35 / 35, v163_aud162 75, v163_time 28, v163_records 17 PASS (`SX_F163_Q1_20261223_150323_812f862a.zip` `8a5ba176…`); evidence pinned, manifest + PREFLIGHT CLEAN | `freeze\q12r_steps.txt` |
| Q2 (E:\q3) | **43 stages: 35 PASS_WITHIN_SCOPE, 8 REVIEW_REQUIRED, 0 FAIL / BLOCKED** (`SX_F163_Q2_20261223_165101_3f64f3f8.zip` `518f2e09…`); PREFLIGHT CLEAN | same |
| PF130 successor | `tests/fixtures/v163/PF130_candidate/bound_v1.6.3-45b4b87` (ata / sor / kit / runner EVIDENCE_PRESENT; timing / offline ABSENT); bound_v1.6.2-dc386fb preserved; PF v0.19.2 not built (after finalization) | `freeze\kitpf.sh` |
| Q2-POWER-ENV recheck | 10 / 10 designs reproduce the original exact pins in all 6 runs (Q1 + Q2); raw Q2-POWER-ENV FAIL kept (environment); no tolerance change | `freeze\power\Q2_POWER_ENV_RECHECK_v163.md`, `power_equiv_v163.json` (`a9e35424…`) |
| Stress | see `freeze\stress\out\STRESS_SUMMARY_v163.md` (`3d0c5e83…`): 1M-row inspector (numeric, date, ISO text) identical across reps, typed refusals, XLSX 200k, GUI 25x, cancel / recovery 3x 98 passed, ATA stress 3 cycles | Run register STRESS_REGRESSION |

### Script port review (E:\sx_v163_work\freeze, ported from v1.6.2)

Fixed before use: commit ids (build commit; history range dc386fb..v163/freeze), version names, inherited inputs = the
v1.6.2 freeze inputs (PF v0.19.0 / v0.19.1 included), env from `env_f162.bat` + `ATA_LEGACY112_ZIPS` = the three v1.6.2
pilots, `tools\fq163\mk_runner_f163.py`, treediff v1.6.2 → v1.6.3, staging paths, CRLF for every .bat, PF130 dest
`tests/fixtures/v163/PF130_candidate`, declared-skip probe with a short basetemp. Found in use: the kit driver lacked
`-RealDisplay` (FREEZE163-01); the 20-character runner root is too long for F163 (FREEZE163-02).

## 4. Staging and privacy (private; nothing pushed, tagged or published)

`E:\sx_v163_work\publish163\assets` + `SHA256SUMS.txt`: portable `e0b382e5…`, source `a2c5354f…`, kit `2e569348…`, ATA kit
`6d642d07…`, runner (privacy derivative of the bound runner, VERIFIED, positive control 6 -> 0) `f2f10591…`, evidence
(sanitized derivative, strict-verified, 230 of 49 280 members changed) `a8dd96a4…`, PF v0.19.0 public-1 `f706523e…`, PF v0.19.1
public-1 `c6ed26c9…`. Raw private ZIPs, ledgers and reports in `publish163\private` (runner raw `77a38271…`, evidence raw
`5e3b2b8c…`). Two members are private-only (lesson v1.5.1), listed by SHA-256 in `evidence/PRIVATE_SUPPLEMENT_SHA256.txt` and
kept in `private\evidence_private_supplement.zip` (`ea1474a8…`): the synthetic user-folder sample of
`developer/fq/owner_bundle_1.log` and the blocked Q1 package `SX_F163_Q1_20261223_131144_7645feb2.zip` whose own SHA256SUMS
no longer verifies (FREEZE163-03 orphan). A first staging pass refused on exactly these two members (kept as
`freeze\superseded_stage1_publish163`). Identifier gate PASS (8 assets, 0 hits, self-test 0); host gate PASS (0 hit rows, 20
allowed by `freeze\assets_allow.txt` = the reviewed v1.6.2 declarations with the 1.6.3 names, 0 unused).

History gate (`tools/v161_privacy/host_gate.py --git --range dc386fb..v163/freeze`, at records commit 2937ce65): 238 items,
**0 hit rows**; with the committed `allow_synthetic.txt` the raw verdict is FAIL only because two of its lines
(`tests/test_v161_pf019_privacy_gate.py`, `tools/v161_privacy/host_gate.py`) have no blob in this range (an unused allow
line fails by rule; raw report `freeze\history_gate_v163_raw_fail.json`); with the same file minus those two lines
(`freeze\allow_history_v163.txt`, 2 lines used) **PASS** (exit 0, `freeze\history_gate_v163.json`).

Owner bundle: `tools/fq163/mk_owner_bundle_f163.py` with spec `freeze\bundle\spec_v163.json` (candidate, bound runner raw ZIP
whose extracted `bind_f163.py preflight` is CLEAN, rehearsal contract `21be7a26…` + official v1.6.2 portable / kit, baselines
v1.4.0 / v1.5.0 / v1.5.1 + official sums, PERF163-REV-1 + optional file, SX001, F151 runner, Baseline_Assets.csv, the records
Excel checklist; no optional v1.6.1 block: PERF163-C2 open) -> `freeze\bundle\out\SX163OB` (33 files; `SHA256SUMS.txt`
`fb42a45975deae7889355dede71adfdb1649688001c9936da7eaf055db88a584`); relocated copy `E:\ob163\SX163OB`: Preflight **READY**
(32 / 32 verified; warnings: PyInstaller not importable by the chosen harness Python, elevated prompt), record
`PREFLIGHT_20261223_171703_578.json`. The FREEZE163-02 runner-root note is in `OWNER_ATTENDED_STEPS_v1.6.3.md` (the builder
emits only its fixed files; an added file would fail the bundle's own preflight).

## 5. Open items and owner / reviewer decisions


- FREEZE163-02 accepted as a disclosed P3 (integrator under the owner's delegation): runner rule fix deferred to the next
  version; workaround a runner root of at most 9 characters for v163_kit (owner steps note).
- FREEZE163-03 environmental, closed by the runner retry; disclosed runner observation: a stage blocked in observe() can
  leave its child process tree running (ended by hand, PID 229604; runner unchanged).
- Records: `make_registers.FROZEN` = 45b4b87; Run / Gate registers filled (gates EVIDENCE_RECORDED, verdicts PENDING the
  independent review); REV1 / FA163 / AUD / TIME rows CORRECTED_IN_FROZEN_BUILD; qualification register 36 rows (27 baseline
  rows with v1.6.3 raw outcomes + evidence hash, 9 new; N09 real Excel PENDING_OWNER; nothing transferred); owner steps
  FINAL; release notes filled (DRAFT title kept: private candidate). The records-test successor branches were preset in the
  build commit, so no test edit was needed after the build.
- AUD162-002 blocking pending the owner's disposition; INT-163-* ratification; Q2-POWER-ENV equivalence (OWN-163-04 scope).
- G4 (offline firewall round, matched timing, real Excel) PENDING_OWNER; not run.
