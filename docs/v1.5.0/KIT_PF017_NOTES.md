# Permanent Fixtures v0.17.0 (kit workstream) — PF086-PF104, builder, runner successor

> **Update 2026-12-12 (fix workstream, `docs/v1.5.0/WS_FIX_NOTES.md` items 1-2):** v0.17.0 was re-derived with the same
> builder after (a) the PF102 README was reconciled with `design.json`, (b) the migui fixtures merged after this pin
> were reconciled (`V15-PF15/mi_cases.json` and its data helper `tests/v150_migui_data.py` added to PF100; the migui
> red-run outputs excluded as test evidence via `excluded_sources`). Current private ZIP SHA-256
> `6ab3de15ab1f1b08c9006e417d935937520074a0a7ac69efac8a622ba0fdc23a` (993 files; pin `tools/pf017/expected_zip.sha256`);
> public derivative (owner decision: the carried owner identifier replaced) `...public-1.zip` SHA-256
> `6889fd9714066d6acdd410b10568f94ed8305f70dfe5e259615d0343f2f5108f` (pin `tools/pf017/expected_public_zip.sha256`).
> The numbers below describe the first build and are kept as its record.

Append-only successor of the accepted Permanent Fixtures v0.16.0 (ZIP SHA-256
`959c42ccf0aa6f5a837a18189d80f79391d6a2a86873e6d073dfdd9659db60f7`). It adds the v1.5.0 reference cases of
`tests/fixtures/v150` as family `PF086_104/` with permanent ids, an append-only changelog, an acceptance addendum,
a route / oracle mapping, a complete cumulative manifest, a runner successor and the recorded re-execution of every
archived oracle. All 755 v0.16.0 files are carried byte-identically. Nothing in `tests/fixtures/v150`, `src/` or `qa/`
was changed.

## 1. Deliverables

| Item | Location |
|---|---|
| Library ZIP | `E:\sx_v150_work\kit\pf017\StatExplore_Permanent_Fixtures_v0.17.0.zip` |
| ZIP SHA-256 (also in the `.zip.sha256` sidecar and `tools/pf017/expected_zip.sha256`) | `6e6a771fd756efec997c3cefe6aa7a10aa8fd373812682f22214c85437478a81` |
| Extracted tree | `E:\sx_v150_work\kit\pf017\StatExplore_Permanent_Fixtures_v0.17.0\` |
| Files | 991 = 755 carried from v0.16.0 + 236 new (232 in `PF086_104/`, plus `CHANGELOG_v0170.md`, `ACCEPTANCE_v0170.md`, `SHA256SUMS_v0170.txt`, `verify_manifest_v0170.py`) |
| Builder (stdlib only) | `tools/make_permanent_fixtures.py` |
| Builder data | `tools/pf017/cases.json` (layout, id map, case metadata, oracle steps), `source_inputs.sha256` (pinned inputs: 155 fixture files + 1 supplement), `test_nodes.json` (consuming test nodes), `runner/` (runner, its tests, README), `evidence/runner_execution/` (recorded runner run), `expected_zip.sha256` |
| Tests | `tests/test_v150_kit_pf017.py` |

Build (WSL or Windows Python, no third-party package):
`python tools/make_permanent_fixtures.py <v0.16.0 folder or ZIP> tests/fixtures/v150 <out folder>`.
Maintenance: `--scan-tests tests` regenerates `test_nodes.json`; `--pin-sources` re-pins the inputs (only for a new
library version: the builder refuses changed inputs so v0.17.0 can only be rebuilt from exactly what it contains).

## 2. Id assignment (no collisions)

Collision check: every v0.16.0 file name and content, including the 34 nested ZIPs, was scanned for
`PF[-_ ]?0?NNN`: the highest id used is PF085 (one "PF99" match is inside compressed bytes of
`PF019_031/evidence/archives/StatExplore_PF019_031_Candidate.zip`, not an id). Dataset ids SX001-SX022 occur
(SX018-SX020 reserved in the planning documents); **no new SX id is introduced** (the v1.5 inputs are case-local; SX009
is reused by byte copy, verified by the builder against `PF042_048/datasets/SX009_Missingness.csv`).

| PF | Provisional | Folder | Covers | Requirements (07) | Routes (08) |
|---|---|---|---|---|---|
| PF086 | V15-PF01 | `PF086_V15-PF01` | missingness states, masks, denominators (PF042 reuse) | M01, M02 | - |
| PF087 | V15-PF02 | `PF087_V15-PF02` | Little MCAR (EM ML), adverse refusals | M02, M03 | - |
| PF088 | V15-PF03 | `PF088_V15-PF03` | PMM native replay (PF044 reuse) | M04, M07 | - |
| PF089 | V15-PF04 | `PF089_V15-PF04` | logreg / polyreg / polr draws | M04 | - |
| PF090 | V15-PF05 | `PF090_V15-PF05` | passive / structural imputation | M04 | - |
| PF091 | V15-PF06 | `PF091_V15-PF06` | Rubin scalar / vector pooling, BR df, FMI, log p, D1 / D2 (PF043 reuse) | M08 | MI-R01..R11 (algebra) |
| PF092 | V15-PF07 | `PF092_V15-PF07` | core routes on fixed completions | M09, M10 | MI-R01..R05 |
| PF093 | V15-PF08 | `PF093_V15-PF08` | conditional routes on fixed completions | M09, M10 | MI-R06..R11 |
| PF094 | V15-PF09 | `PF094_V15-PF09` | design-aware MI: refusal contract | M09 | MI-R12, R13, R14, R20 |
| PF095 | V15-PF10 | `PF095_V15-PF10` | MNAR delta comparison, tipping, CC comparator | M11 | MI-R21 |
| PF095-a | V15-PF10a | `PF095-a_V15-PF10a` | sub-case a: MNAR engine replay | M11 | MI-R21 |
| PF096 | V15-PF11 | `PF096_V15-PF11` | MI predictions on the link scale | M10 | MI-R17 |
| PF097 | V15-PF12 | `PF097_V15-PF12` | AMD + MI refusals, training-only leakage evidence | M12 | MI-R18, R19 |
| PF098 | V15-PF13 | `PF098_V15-PF13` | adaptive m, budget, extension streams | M05 | - |
| PF099 | V15-PF14 | `PF099_V15-PF14` | Teaching SIM01-11, worked examples | T03, T05-T08 | - |
| PF100 | V15-PF15 | `PF100_V15-PF15` | educational R routes (paired-route contract) | R01-R06 | - |
| PF101 | V15-PF16 | `PF101_V15-PF16` (README only) | imputation-set storage adverse controls | M06, M13, A05 | - |
| PF102 | V15-PF17 | `PF102_V15-PF17` | MI calibration / coverage experiment (design) | M08, M09, M11 | MI-R03..R05 |
| PF103 | V15-PREC01 | `PF103_V15-PREC01` | v1.4.0 display-text regression golden | A11, Q03 | - |
| PF104 | A07 | `PF104_A07` | genuine v1.4.0 projects (F140-OD-01) | A07 | - |

Decisions and rationale:
- **Sub-case**: V15-PF10a is `PF095-a` (lower-case letter after a hyphen). The library's upper-case suffixes (PF014B,
  PF073B, PF034C) denote corrected families; a sub-case must not look like a correction. It keeps its own folder
  because its source was a separate folder and its own scripts address it by that name.
- **PF094 / PF101 / PF102** keep their ids although they hold no numeric reference: PF094 is the refusal contract
  (README), PF101 points to `shared/mi_pf16_storage_cases.json` (V15-PF16 had no folder; the folder holds only its
  README), PF102 is the predeclared design + 10-replicate smoke. No expected value was invented for any of them.
- **V15-PREC01 -> PF103, A07 -> PF104**: both are v1.4.0 application outputs used as regression goldens by v1.5
  tests (A11 stored-text profile; A07 read-time notices). Giving them ids makes them immutable library members with
  manifests instead of loose repository files; they are labelled "regression golden, not a statistical reference".
- **Shared files** (`mi_tools/`, `mi_mice_reference.json`, `mi_pf16_storage_cases.json`,
  `mi_predeclared_defaults.json`) go to `PF086_104/shared/` (one copy; used by several cases). `tests/v150_rcode_data.py`
  (PF100 data generator, outside the fixtures folder) is carried as `PF086_104/supplement/tests/v150_rcode_data.py`.
- Every source file is a byte copy; original READMEs keep their provisional ids. The only added per-case file is
  `README_PFxxx.md` (route / oracle mapping, tolerance, reference and application status).

## 3. Library contents (new)

- `PF086_104/ID_MAP_v0170.csv`; `PF086_104/ROUTE_ORACLE_MAPPING_v0170.csv` (case -> requirement ids 07 -> method ids 06
  -> route ids 08 -> oracles -> expected files -> declared tolerance class -> runner steps -> reference status ->
  application status -> consuming test node ids, from `tools/pf017/test_nodes.json`: an AST scan of
  `tests/test_v150_*.py` following module-level names / fixtures that mention a case, plus two explicit links for
  PF094 whose test module mentions the case only in its docstring; PF102 has no application test).
- `PF086_104/README.md`, `shared/README.md`, `supplement/README.md`, `SHA256SUMS.txt` (family-local).
- `CHANGELOG_v0170.md` (starts the append-only changelog), `ACCEPTANCE_v0170.md` (reference status = what the
  v0.17.0 re-execution verified; application status PROPOSED / NOT_RUN for every new case; v0.16.0 statuses
  unchanged), `SHA256SUMS_v0170.txt` (all files except itself, sorted, same format as v0160),
  `verify_manifest_v0170.py` (v0160 logic + rejects unlisted files, ignoring `__pycache__`).

## 4. Runner successor

`PF086_104/runner/run_fixtures_v0170.py` (stdlib). The prototype `PF055_085/runner/run_fixtures.py` is not edited: the
successor verifies the archive (unique complete top-level manifest, every digest), loads the prototype from the
verified archive bytes and uses JOBS = prototype JOBS (unchanged, asserted by its tests) + one job per new case; the
historical groups are delegated to the prototype's own `execute`. `--release 1.5.0` adds PF086-104 to the prototype's
cumulative bound. Default = inspect (integrity + plan incl. the exact oracle commands); `--execute` runs the new
family's oracle steps declared in `runner/cases_v0170.json`:
- per step a fresh work folder with the provisional `tests/fixtures/v150` layout reconstructed from the archive;
- compared outputs are deleted from the work copy before running (a script that writes nothing fails; an archived copy
  can never pass for a regenerated file); generators run into an empty folder and every produced file must be
  byte-identical to its archived counterpart (an unexpected file fails);
- comparison `exact` (byte-identical or parsed-identical), `{rel, abs}` = the case's tightest declared class, `info`
  (reported, not gating); R warnings -> REVIEW; non-zero exit / mismatch -> FAIL; unavailable / timeout -> BLOCKED;
- logs with work folder, libraries and interpreters replaced by tokens; R child processes get `R_LIBS` explicitly and
  Python children no `PYTHONPATH` (except `mpmath` for the two tail scripts).
Tests: `runner/test_runner_v0170.py` (10 unittest cases, no R): manifest / tamper, JOBS carry-over, release filter,
byte / tolerance / exact comparison, missing output fails closed, fresh generator incl. unexpected file, info not
gating, JSON comparison, sanitizing.

## 5. Re-execution results (native R and independent Python oracles)

Run on the pre-evidence build (ZIP SHA-256 `5b9917cc11110b712235bae40b09a1c374b7a839524fb3ae9baa4ddf0835b1d8`; it differs from the published ZIP only by the evidence folder,
texts derived from it and manifests). R 4.6.2, application library (mice 3.20.0), reference-only library
`E:\sx_v150_work\kit\reflib` (R: copies of the mi / pool workstreams' reference packages norm 1.0-11.1, naniar 1.1.0,
mitml 0.4-5 + deps; Python: mpmath 1.4.1 copied from the pool workstream's reference venv; nothing downloaded or
installed into the application library), Python 3.11.1 venv (numpy, pandas, scipy).

Per step (`summary_steps.csv`; every compared file was byte-identical, none needed the tolerance path):

| Step | Cases | Commands (R / Python) | Compared (gating) | Byte-identical | Info files | Warnings | Status |
|---|---|---|---|---|---|---|---|
| gen_mi | PF086-090, PF098 | Python generator into an empty folder | 22 | 22 | 0 | 0 | PASS |
| ref_pf01 | PF086 | R base + jsonlite | 1 | 1 | 0 | 0 | PASS |
| ref_pf02 | PF087 | R norm EM + Little d2, fixed-parameter d2, naniar | 1 | 1 | 0 | 0 | PASS |
| ref_mice | PF088-090, PF098 | R mice 3.20.0 native replay | 1 | 1 | 0 | 0 | PASS |
| pf06 | PF091 | Python gen_cases; R mice / mitml; Python exact rational; Python mpmath tails + grid; Python agreement | 8 | 8 | 2 | 2 | REVIEW (dispositioned) |
| pf07 | PF092 | R gen_data; R native; Python numpy oracle; Python agreement; Python adverse | 14 | 14 | 1 | 3 | REVIEW (dispositioned) |
| pf08 | PF093 | same chain as pf07 | 9 | 9 | 1 | 0 | PASS |
| pf10 | PF095 | R gen_data; R native | 4 | 4 | 0 | 0 | PASS |
| ref_mnar | PF095-a | R mnar.norm / mnar.logreg replay | 1 | 1 | 0 | 0 | PASS |
| pf11 | PF096 | R native predictions | 1 | 1 | 0 | 0 | PASS |
| pf12 | PF097 | R ignore= leakage experiment | 1 | 1 | 0 | 0 | PASS |
| pf14_sim | PF099 | R base analytic values (stdout) | 1 | 1 | 0 | 0 | PASS |
| pf14_examples | PF099 | R worked examples (stdout) | 1 | 1 | 0 | 0 | PASS |

Totals: 13 steps, 65 / 65 gating files reproduced byte-identically (+ 4 informational logs, also byte-identical).
Per case: PASS 12 (PF086-090, PF093, PF095, PF095-a, PF096-099), REVIEW 2 (PF091, PF092: outputs byte-identical,
warnings dispositioned below), FAIL 0, BLOCKED 0, NOT_RUN 6 (PF094, PF100-104).

Warnings: PF091 (`pf06`): "Large sample assumed" + "sqrt: NaNs produced", identical to the archived original
`logs/oracle_mice_run.log`; PF092 (`pf07`): three "Large sample assumed" messages = `mice::pool(dfcom = Inf)` for the
three declared asymptotic configurations C07-C09. Outputs byte-identical; the runner reports REVIEW (warnings are
never suppressed); dispositions recorded in `ACCEPTANCE_v0170.md` and the case READMEs.

Not re-run (no oracle to re-execute, reason recorded): PF094 (refusal contract), PF100 (both oracles need the
application candidate), PF101 (storage contract), PF102 (design; long run needs the application engine), PF103 / PF104
(v1.4.0 application output). The old PF001-085 groups were not re-run (outside this scope; the prototype README says
not to start historical reruns).

Earlier identical results: three preparatory runs of the same steps (`run1`-`run3` in `E:\sx_v150_work\kit\pf017\`)
gave the same statuses and byte-identical outputs. Runner fixes between them: run1 counted byte-identical
informational files as gating (reporting only); run3's runner kept the ZIP file open, which broke temporary-folder
cleanup of its unit tests on Windows (now read into memory). The recorded run (`run4`) used the final runner bytes.

## 6. Reproducibility proof

- Final ZIP SHA-256 `6e6a771fd756efec997c3cefe6aa7a10aa8fd373812682f22214c85437478a81` (13,237,326 bytes).
- Built three times from the same committed inputs: (1) WSL Python 3.14 (zlib 1.3.1) from the parent ZIP into
  `E:\sx_v150_work\kit\pf017\`, (2) again with WSL Python into `pf017\repro_wsl\`, (3) Windows venv Python 3.11.1 from
  the extracted parent folder into `pf017\repro_win_dir\`: identical ZIP SHA-256 and `diff -r`-identical trees.
  (An earlier pre-evidence stage was also built identically under both interpreters.)
- `tools/pf017/expected_zip.sha256` pins the published SHA; `test_PF017_zip_matches_tree_sidecar_and_pinned_sha`
  rebuilds from the repository and asserts it.
- Deterministic by construction: sorted entries, one root folder, fixed timestamp 2026-12-12 00:00:00, fixed
  attributes (unix 0644), deflate level 9, LF text, no clock / host / user data in generated text; the builder
  refuses inputs that differ from `source_inputs.sha256`.
- `verify_manifest_v0170.py`: PASS 990/990 (complete); `verify_manifest_v0160.py` in the same tree: PASS 754/754;
  runner inspect of the final ZIP: "Archive integrity PASS 990/990: SHA256SUMS_v0170.txt".
- Final vs pre-evidence tree (`diff -r`): only `PF086_104/evidence/`, the case / family READMEs, the mapping CSV,
  `ACCEPTANCE_v0170.md`, `CHANGELOG_v0170.md` (family file count) and the manifests differ.

## 7. Privacy

Scan of the final ZIP with Python `zipfile`, descending into nested ZIPs and SQLite projects (incl. zlib blobs), for
the owner / developer names, e-mail, computer name, `Users\` / `Users/`, `/home/`, `/mnt/c`, with a positive control
(found): **0 hits in the 236 new files**; 2 hits in carried v0.16.0 files (owner's e-mail in
`PF055_085/planning/StatExplore_Development_Continuity_rev2.2.md` and its copy inside
`PF055_085/evidence/StatExplore_PF055_085_Candidate.zip`), carried unchanged as required. The A07 projects embed
only scratch paths under `E:/sx_v150_work/carry/...` (no user path). Runner logs replace work folder, libraries
and interpreters by tokens. Scanner: `E:\sx_v150_work\kit\pf017\privacy_scan.py`.

## 8. Tests

- `cmd.exe /c 'E:\sx_v150_work\t_kit.bat pf017c tests\test_v150_kit_pf017.py -v'` -> **10 passed, 0 skipped, 0 failed**:
  `test_PF017_id_map_unique_contiguous_and_after_v016`, `test_PF017_ids_do_not_collide_with_v016`,
  `test_PF017_sources_match_pin_and_every_file_is_mapped`, `test_PF017_consuming_test_nodes_exist`,
  `test_PF017_v016_carried_byte_identical_and_manifest_complete`, `test_PF017_zip_matches_tree_sidecar_and_pinned_sha`,
  `test_PF017_new_files_have_no_private_paths`, `test_PF017_builder_deterministic_on_synthetic_input`,
  `test_PF017_builder_rejects_tampered_parent_and_unmapped_source`, `test_PF017_runner_unit_tests`.
  Parent-bound tests skip with a stated reason when the v0.16.0 library is absent (`SX_PF016` to point at it).
- Runner unit tests `runner/test_runner_v0170.py`: 10 / 10 OK under Windows Python 3.11.1, WSL Python 3.14 (stub
  prototype) and inside the extracted final tree (real prototype).

## 9. Open items

- PF102: `V15-PF17/README.md` (pool: R = 2000, DGPs D1-D5, m = 20) and `design.json` (mi: R = 500, 3 DGPs, m = 10)
  describe different experiments; reconcile (owner / integrator) before the long run. Neither has been run beyond the
  10-replicate smoke. **Resolved (fix item 1):** design.json is authoritative; README reconciled; scope question reported.
- PF099 datasets are generated by application code (`statexplore.teaching_library.datasets`); the archive pins their
  bytes but the runner does not regenerate them.
- PF100 has no archived numeric expected values by design (paired-route contract evaluated at test time).
- PF103 / PF104 regenerate only with the published v1.4.0 tree; the consuming tests do that.
- Application status of all new cases stays PROPOSED / NOT_RUN until candidate-bound qualification (handoff 09); the
  ATA contract / evidence ZIP for v1.5 is the integrator's.
- When `tests/fixtures/v150` changes after this pin (new or corrected cases), `test_PF017_sources_match_pin...` fails
  on purpose: build a v0.18.0 (new pin, new changelog section), never rebuild v0.17.0 differently.
- `test_nodes.json` is a snapshot; rerun `--scan-tests tests` after test renames (`test_PF017_consuming_test_nodes_exist`
  detects removed / renamed nodes).
- v0.16.0 carried files contain the owner's e-mail in two planning documents (see section 7); carried unchanged as
  required (append-only); flag for the publication privacy review. **Resolved (fix item 2, owner decision 2026-12-12):** the
  identifier is the owner's account name (the e-mail's local part) in repository URLs, not an e-mail address; a public
  derivative replaces it (`tools/make_public_fixtures.py`), the private archive is kept.
