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
