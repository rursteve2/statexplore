# Workstream freeze — v1.6.2 freeze and qualification (developer side)

Branch `v162/freeze` from `dev/v162` e0140727 (fix 867402c, kit SX-ACC-1.6.2-1 502 / 12, ATA 0.11.2, runner FQ162 with
the post-bind manifest + preflight, records skeleton), worktree `E:\sx_v162_freeze` (Windows git, `core.autocrlf=false`).
Recipe: `docs/v1.6.1/WS_FREEZE_NOTES.md` §7 / §11 (v1.6.1 attempt 3) one version further. Scripts:
`E:\sx_v162_work\freeze\` (ported from `E:\sx_v161_work\freeze\`, every path / name reviewed before use). Nothing is
pushed, tagged or published.

## 1. Build commit

This commit is the build commit. Pre-build state: `PENDING_WS162 = ()` (records merged), no v1.6.2 docs test reads
`src_digest` (so no records preset is needed, lesson v1.5.1 checked), pre-build sanity `test_v162_records`,
`test_v162_kit_fq162`, `test_v161_kit_fq161`, `test_v162_kit`, `test_v162_kit_cases`: 52 passed
(`E:\sx_v162_work\ev\freeze\prebuild_sanity.log`). Results of the freeze are added by the records commit(s) after the
build; those commits do not change application bytes (`src/statexplore/**`, `packaging/**`).

## 2. Attempt 1 (build 91d4dc9, superseded) and the attempt-2 build commit

Attempt 1 built 91d4dc9 (`_build.json` 1.6.2 / candidate null / clean; selftest --full OK; portable vs v1.6.1: the 5
expected files differ), ran the ATA pilots (49 + 2 / 32 GUI), the configured ATA suite (463 + 15 subtests, incl. the
0.11.1 legacy replay) and the suite of record: **NOT_RECONCILED** (9865 PASS, 1 FAIL, 3 ERROR, 265 declared skips).
Both findings are test-harness / staging defects, not application defects:

- **FREEZE162-02** (test harness, pre-existing on main since a0d69ea4): `tests/test_v161_pf019.py::
  test_PF019_private_build_is_append_only_reproducible_and_pinned` rebuilt the immutable PF v0.19.0 from the live
  repository, which since a0d69ea4 also holds the PF130 binding folder `tests/fixtures/v161/PF130_candidate/
  bound_v1.6.1-e23cff2/` (a PF v0.19.1 member). Fix (this commit, test only): the rebuild reads a view of the v0.19.0
  inputs without the `bound_*` folders (asserted to be the only difference); same for the public-derivative rebuild.
  Red: `E:\sx_v162_work\ev\freeze\FREEZE162-02\red_sor_attempt1_v161_pf019.log`; green (worktree, private parent +
  identity file): 2 passed, `green_worktree.log`. No pin changed.
- **FREEZE162-03** (staging): the 3 `runner`-fixture tests of `tests/test_v162_kit_fq162.py` ERROR at setup with
  FileNotFoundError: the F162 assembly nests `_f161_assembly\_f160_assembly\_f151_extract\...` (about 217 characters
  below the pytest basetemp) and the suite-of-record root `E:\sx_v162_work\freeze\sor\run` made the paths exceed the
  Windows 259-character limit (the same class as the runner's 20-character root rule). Fix: the suite of record runs
  from the short root `E:\sx162sor`; no test or tool changed. Red: `E:\sx_v162_work\ev\freeze\red_sor_attempt1_v162_kit.log`.

Attempt-1 artifacts are kept under `E:\sx_v162_work\freeze\superseded_attempt1_91d4dc9\`; nothing of them is carried.
This commit is the attempt-2 build commit.

## 3. Attempt 2: frozen candidate dc386fb (results)

Build `dc386fb082df73dd2606428cc3751da6a4de9b12` (attempt-2 build commit), Windows-git worktree (core.autocrlf=false),
`STATEXPLORE_BUILD_DIR=E:\sx_v162_build`. `_build.json`: version 1.6.2, candidate null, clean, commit dc386fb…, src_digest
`7903df6a…` (538 files; identical to attempt 1: no application byte changed). Hashes (`E:\sx_v162_work\freeze\candidate_SHA256SUMS.txt`):

| Asset | SHA-256 |
|---|---|
| StatExplore-1.6.2-portable.zip | `b6af3ebfbab77a69d2ddcec6138aef6f89ddc8bc866e6895e6e383991a9afd4a` |
| StatExplore.exe | `12197883318ce1a664ab902770af0fe6d834ce57ea9428b9ac77922e013fa783` |
| statexplore-1.6.2-source.zip (git archive dc386fb, comment = commit) | `23a94134412e6d521c4b63360b531d99cd7943ae819fd47840df3e63562d80b7` |
| StatExplore-1.6.2-Acceptance-Kit.zip | `1a27a8b892b073db1fa268852bdc13c67fb9a6a3f75cc1cce20a8ce535ae9f08` |
| StatExplore-1.6.2-ATA-Pilot-Kit.zip | `6ea68dd88ea4fcbf7dcecabeda0a811c97469fd441277f5fb1a5d4b2b175c4aa` |
| StatExplore-1.6.2-Setup.exe (built by packaging, not a v1.6.2 asset) | `6bb6cad6994ce5e85ce0230a108189be061fb7c21c1418688d3214e665133140` |

Changed application files since v1.6.1 e23cff2 (`git diff --stat e23cff2 dc386fb -- src/statexplore`):
`__init__.py` (version), `acceptance/cases.py`, `acceptance/cases_v162.py` (new, X162), `acceptance/contract.py`
(SX-ACC-1.6.2-1), `analysis/structure_checks.py`, `core/structure.py` (`_finite_times`, `TimeCoding.encode` and the
wide-to-long coding check; see WS_DEV_NOTES.md). `design/`, `r/` and packaging unchanged.

| Step | Result | Evidence |
|---|---|---|
| `--selftest --full` (frozen exe) | OK (37 checks) | `E:\sx_v162_work\freeze\logs\selftest.txt` |
| Portable vs v1.6.1 portable | 10803 / 10803 files; only README.md, StatExplore.exe, `_internal/base_library.zip`, `_internal/statexplore/_build.json`, `_build.txt` differ (the v1.6.1 set) | `treediff_v161_v162.json` |
| Runtime inventory (`build_inventory.py`) | CANDIDATE_INVENTORY_1.6.0: 8882 files, 159 packages, `f1d7f1a1…` = INVENTORY_PIN_160 | `Candidate_Runtime_Inventory_1.6.2.json` |
| ATA pilots (adapter 0.11.2) | source c910c339 / frozen 6fa56a3f: 49 CONTRACT_PASS + 2 REFUSAL_PASS + 32 GUI_PASS, 0 FAIL; killed 95702fd8: 30 + genuine time-limit failures; digest 828d924c… (source = kit) | `ata\pilots` |
| Configured ATA | ACCOUNTED QUALIFICATION RUN 463 testcases + 15 subtests, 0 fail; Legacy0111 (the three v1.6.1 0.11.1 pilots of `E:\sx_v161_work\freeze\ata\pilots`) and Legacy0110 replays passed; CPython 3.11 + 3.13 | `ata\out_q` (recon.json `a78a40d4…`) |
| Runner FQ162 | assembled (354 files), moved to `E:\sx162fq`; hashes (incl. PF v0.19.1 `a0b17d28…`), provenance (ancestry e23cff2 / 3b4309b / 2d8f5fd / 241076d / fa919a9 checked), acceptance (502 / 12), recovery, offline (19 programs), groups, inventory, ata, seal: 0 refusals; `manifest` + `preflight`: PREFLIGHT CLEAN (360 files) | `fq\bind1.log`, `bind2.log` |
| Roster + declared skips | 10134 nodes / 51 stages; the 266 v1.6.1 declarations unchanged (`87b3c499…`); pre-run probe of the new test files in the SoR environment: 191 passed, 8 skipped, all declared (no new declaration needed) | `skips\declared_f162.json`, `superseded_attempt1_91d4dc9\skipprobe` |
| Suite of record | RECONCILED: 9869 PASS, 0 FAIL / ERROR / NOT_RUN, 265 declared skips, 1 unused declaration | `E:\sx162sor\reconciliation.json` (`7cefc32e…`) |
| Kit, real display | 502 / 502 PASS (X162 7 / 7), 16 native dialog interactions, 0 Qt widget dialogs, 0 unexpected; `-NativeDialogs` N1 9 / 9 | `kitx\...\results` (results ZIP `21a4cd85…`) |
| Q1 (first try) / Q2 (first try) | BLOCKED before any stage: `'NoneType' object has no attribute 'casefold'` (FREEZE162-04); preserved | `superseded_q_blocked_dc386fb` |
| FREEZE162-04 fix | runner-only, commit 60c093b (`tools/fq162/port_f162.py` patch of `f162.pins`); runner re-assembled from `git archive 60c093b`, re-bound (binding identical to the first one except the evidence pin), sealed, manifest, PREFLIGHT CLEAN | `runner2_steps.txt`, `ev\freeze\FREEZE162-04_*` |
| Q1 | 72 stages: 53 PASS_WITHIN_SCOPE, 19 REVIEW_REQUIRED, 0 FAIL / BLOCKED (`SX_F162_Q1_20261222_102049_8cde2d40.zip`, `642e7c22…`); evidence pinned; manifest rewritten; PREFLIGHT CLEAN | `qual\logs` |
| Q2 | 42 stages: 34 PASS_WITHIN_SCOPE, 8 REVIEW_REQUIRED, 0 FAIL / BLOCKED (`SX_F162_Q2_20261222_115818_d41a2ad0.zip`, `736684e8…`); PREFLIGHT CLEAN after Q2 | `qual\logs` |
| Trace on the v1.6.2 SoR | 711 rows: 598 ALL_PASS, 101 REFUSAL_VERIFIED, 8 GATE_EVIDENCE_ONLY, 3 PARTIAL, 1 NO_TEST_EVIDENCE; the 708 baseline rows identical to the v1.6.1 trace | `qualification/trace_v162/` |
| PF130 | bound to dc386fb in `tests/fixtures/v162/PF130_candidate/bound_v1.6.2-dc386fb` (ata / sor / kit / runner present, timing / offline ABSENT); `f162_rules.PF130_V162_*` NOT set (no PF archive carries the binding; PF v0.19.2 is an owner decision) | `qualification/RECONCILIATION_NOTES.md` §7 |
| Stress (OWN-162-06) | see `E:\sx_v162_work\freeze\stress\out\STRESS_SUMMARY_v162.md` (raw outcomes + limitations) | Run register STRESS_REGRESSION |
| Q2-POWER-ENV | environmental by construction (anchor = Windows 11 / Python 3.14.6 / NumPy 2.5.5 / SciPy 1.18.1; host Windows 10 / 3.11.1 / 2.4.6 / 1.17.1); 10 / 10 exact pins in all v1.6.1 and v1.6.2 sessions; written equivalence | `E:\sx_v162_work\freeze\power\Q2_POWER_ENV_EQUIVALENCE.md` |
| Perf B0 init | G4_v162 initialised (exit 0, session `6742b9a4…`); a first init with the attempt-1 hashes in the spec was REFUSED[IDENTITY] (kept) | `perf\init_log.txt` |
| Review register | 26 / 26 rows answered, baseline columns byte-identical, status DEVELOPER_RESPONSE | `qualification/StatExplore_v1.6.2_Qualification_Review.csv` |

Q1's 19th REVIEW_REQUIRED stage (v1.6.1 had 18) is the new `v162_kit` (26 PASS + 3 ERROR, FREEZE162-05): it is not a row
of the 26-row baseline register and is reported here and in the defect register.

### Runner manifest chronology (v1.6.2)

Assembly manifest `RUNNER_SHA256SUMS_F162_ASSEMBLY.txt` `e69fdeaf…` (written by `mk_runner_f162.py`, never rewritten);
final `RUNNER_SHA256SUMS_F162.txt` written by `bind_f162.py manifest` after seal (360 files) and rewritten after the Q1
evidence pin (`8469edee…`, binding `b64eac2b…`, 7 late placeholders = perf.* + the perf contract file, owner-run);
`preflight` CLEAN after seal, after the evidence pin and after Q2. Re-run `manifest` + `preflight` after `bind perf`.

### Script port review (E:\sx_v162_work\freeze, mechanically ported from v1.6.1)

Fixed before use: commit ids (build commit everywhere instead of e23cff2), build TEMP names; inherited inputs from the
v1.6.1 freeze inputs + PF v0.19.0 / v0.19.1 from their v1.6.1 locations; runtime-inventory file name; ATA env from the
v1.6.1 `env_f161.bat` with `ATA_LEGACY111_ZIPS` = the v1.6.1 pilots; `bind_f162.py hashes --pf0191`; `manifest` +
`preflight` after seal; treediff labels v1.6.1 → v1.6.2; history-gate range e23cff2..v162/freeze; staging PF archives,
evidence folders (`E:\sx_v162_work\ev`, stress, power), attempt-1 evidence; CRLF for every .bat; the PF130 binder
`--dest tests/fixtures/v162/PF130_candidate` (not the v0.19.1 input folder); the Q round driver stops on an empty /
BLOCKED session (the first driver did not, and pinned the BLOCKED Q1 ZIP before the runner was replaced).

## 4. Staging and privacy (private; nothing pushed, tagged or published)

`E:\sx_v162_work\publish162\assets` + `SHA256SUMS.txt`: portable `b6af3ebf…`, source `23a94134…`, kit `1a27a8b8…`, ATA kit
`6ea68dd8…`, runner (privacy derivative of the bound runner) `aec67e8f…`, evidence (sanitized derivative, 149 of 33176
members changed) `0d71855f…`, PF v0.19.0 public-1 `f706523e…`, PF v0.19.1 public-1 `c6ed26c9…`. Raw private ZIPs and
ledgers in `publish162\private`. Identifier gate PASS (8 assets, 0 hits, self-test 0); host gate PASS (0 unexpected, 20
allowed by `E:\sx_v162_work\freeze\assets_allow.txt` = the reviewed v1.6.1 declarations with the 1.6.2 names, 0 unused;
self-test 10 cases passed); token scan with a positive control on the evidence and runner derivatives: 0 hits, control
OK; runner derivative VERIFIED.

History gate (`tools/v161_privacy/host_gate.py --git --range e23cff2..v162/freeze`, at records commit 0e6d0dd): 192
items, **0 hit rows**; with the committed `allow_synthetic.txt` the raw verdict is FAIL only because its line for
`tests/test_v161_pf019_privacy_gate.py` has no blob in this range (an unused allow line fails by rule; raw report kept
as `E:\sx_v162_work\freeze\history_gate_v162_raw_fail.json`); with the same file minus that line
(`E:\sx_v162_work\freeze\allow_history_v162.txt`, 3 lines used) **PASS** (exit 0, `history_gate_v162.json`).

## 5. Open items and owner / reviewer decisions

1. **G4** (offline firewall round + four-version matched performance) is PENDING_OWNER: final steps in
   `OWNER_ATTENDED_STEPS.md` (B0 done; A1 rehearsal contract `0f393ad4…`). Confirm the PERF162-REV-1 candidate
   substitutions (v1.6.2 for v1.6.1; optional block v1.6.1).
2. **FREEZE162-05** (open, disclosed): Q1 v162_kit 3 ERROR from module shadowing in the runner session (the nodes PASS
   in the suite of record). Accept as an environment observation for this candidate, or require the test fix (load the
   source tools by path) — which is a re-freeze.
3. **Q2-POWER-ENV**: accept the written equivalence or provide a host with the anchor environment.
4. **PF130**: bound in `tests/fixtures/v162/PF130_candidate/bound_v1.6.2-dc386fb`; decide on a PF v0.19.2 append build
   (then `f162_rules.PF130_V162_*` + `bind_f162.py hashes --pf130-v162`, runner-only).
5. Reconciliation decisions (`qualification/RECONCILIATION_NOTES.md`): X02.backlog_p4, family-level mapping of the
   conditional routes, PF019 alternative evidence, the records-format flag on `D03.v162.w2l_declared_coding_binding`.
6. The attended real-Excel AUD161-001 step (`manual_acceptance_v1.6.2.md` §2.23) is not run (operator step).
7. Ratification of INT-162-01..10 and the FREEZE162-02..06 dispositions; the review register rows are
   DEVELOPER_RESPONSE (acceptance is the reviewer's); gate verdicts G0–G3, G5, G6 stay PENDING the review, G4
   PENDING_OWNER.
8. FREEZE162-06 is a records-test successor edit made after the build (`tests/test_v162_records.py`, owner steps);
   the frozen source (dc386fb) carries the pre-build rule.
