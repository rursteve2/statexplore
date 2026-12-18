# StatExplore v1.6.1 — G5 fresh-context review of the frozen candidate 33d9509

Reviewer: independent fresh-context agent (read-only; wrote only under `E:\sx_v161_work\review\G5\`).
Baseline: v1.6.0 3b4309b (a clean `git archive` copy in `review\G5\v160src`). Candidate: 33d9509 (records tip cdc439c).
Date: 2026-12-17.

## Verdict

**GO for the application change (G5 review PASS with findings). G6 is NOT clear.**

- AUD160-001, -002 and -003 are corrected as the directive asks. The audit's `reproduce.py` / `reproduce_extra.py`
  now give the expected results on 33d9509 (3 persons, 1 eligible, gaps 1–1; key site+pid `nested_declared`;
  inf and non-numeric values refused). I reproduced this myself.
- I found no P0–P2 defect and no regression of v1.6.0 behaviour that the application can reach.
- No tolerance was weakened.
- The raw evidence matches the records: suite-of-record reconciliation, Q1/Q2 stage counts, kit 495/495, and asset
  hashes.
- One P3 (G5-06) concerns the owner-attended instructions; they cannot be run verbatim. It is records-only and needs no
  rebuild.
- G6 remains blocked by:
  - the known privacy finding FREEZE161-02 (the computer name in the PF128 JUnit). I found no other occurrence.
  - G4 PENDING_OWNER.
  - owner ratification of INT-161-01..06, which covers the R1 P3 dispositions.

## Findings

| ID | Sev | Status | Where | Summary |
|---|---|---|---|---|
| G5-01 | P4 | CONFIRMED | src/statexplore/core/structure.py:102-104 | The `wide_to_long` declared-time guard only checks floats. `None`, `pd.NA` and `pd.NaT` still create missing-time rows. `Decimal('Infinity')` becomes the string time "Infinity". |
| G5-02 | P4 | CONFIRMED (API only) | src/statexplore/analysis/structure_checks.py:151-157 | A non-unique DataFrame index gives false ties and conflicts. This is a regression against v1.6.0. |
| G5-03 | P4 | CONFIRMED (pre-existing) | structure_checks.py:153-154 | With `values=[]`, identical duplicate rows are reported as "ties with different values: 1". |
| G5-04 | P4 | CONFIRMED (pre-existing) | structure_checks.py:160-165 | The irregular-gap test uses exact float equality. [0.1, 0.2, 0.3] is reported as irregular with "gaps 0.1 to 0.1". |
| G5-05 | P4 | CONFIRMED (pre-existing) | structure.py:192 (`_finite_times`) | An object time column holding an int > 1e308 raises an untyped `OverflowError` instead of `d03.reshape.invalid_spec`. |
| G5-06 | P3 | CONFIRMED | docs/v1.6.1/OWNER_ATTENDED_STEPS.md §B ("set SX_PERF_PYTHON=<main checkout>\...") | The perf commands depend on a placeholder, so they are not exact or runnable verbatim. |
| G5-07 | P4 | CONFIRMED | docs/v1.6.1/RELEASE_NOTES_v1.6.1.md header and §6 G6 row | The header is stale ("every qualification field PENDING"). The G6 row says "identifier gate PASS", but the Run register says IDENTIFIER_GATE = FAIL. |
| G5-08 | P4 | CONFIRMED | docs/v1.6.1/qualification/trace_v161/gaps.csv (X04.offline_no_network, G08.gate) | Stale annotations: G4 "DEFERRED by the owner (OWN-160-23)", which for v1.6.1 is PENDING_OWNER; "PF130 … absent in PF v0.18.0". |
| G5-09 | P4 | PLAUSIBLE (coverage residual, disclosed as R1-F6) | tests/test_v161_aud160.py `_oracle` + randomized grid | The oracle shares no code with the implementation, but it restates the same definitions. Its grid covers only numeric coding, float times and object ids. |

### G5-01 (P4): the `wide_to_long` declared-time guard is narrower than its comment and the release notes

- **Code and claims.**
  - The code at structure.py:102 refuses only `float` / `np.floating` values that are not finite.
  - The comment and release notes §2 say the declared times of wide → long are refused when they are non-finite or
    would "become a missing … time".
- **Failing scenario.** `ReshapeSpec("id", {"y": ["y_1","y_2"]}, [1, None])` and `[1, pd.NA]` / `[pd.NaT, 1]` each
  return 4 long rows whose time is `<NA>`.
  - That is a silently missing occasion. Declaring `[1, np.nan]` is refused for the same reason.
  - `[Decimal('Infinity'), 1]` gives time "Infinity", stored as STRING and ordered as text.
- **Reachability.** The GUI (gui/pages/mixed.py:101-105) builds the values with `float()` or as plain strings, so it
  cannot produce these values. The issue is reachable only from the API.
- **Reproduction.** `review\G5\probe1.py` → `probe1_v161.txt`, lines `w2l [1, None]`, `w2l [1, <NA>]`, `w2l [NaT, 1]`,
  `w2l [Decimal('Infinity'), 1]`. v1.6.0 behaves the same (`probe1_v160.txt`), so this is an incomplete fix, not a new
  regression.
- **Also not refused (pre-existing).** Duplicate declared times `[1, 1]` silently create duplicate (id, time) cells.

### G5-02 (P4): a non-unique index gives a false conflict (regression against v1.6.0, API only)

- **Failing scenario.** `_ds({"pid":[1,1,2,2],"t":[0,0,0,1],"y":[5,5,1,2]}, index=[0,1,0,1])`:
  - v1.6.1 reports `ties 1`, `conflicting_cells {'y': 1}`, "y 1 cell(s) in 1 person(s)". The duplicate values are
    identical (5, 5).
  - v1.6.0 reported `ties 0`.
- **Cause.** `vf.loc[idx]` uses index labels from `groupby(...).groups`. With repeated labels, the lookup also pulls in
  rows of other persons.
- **Reachability.**
  - Importers create a RangeIndex, and `project.py:309` saves with `index=False`. I found no app path that produces a
    duplicate index.
  - Fix suggestion: positional indexing, or `reset_index(drop=True)` on `f`.
- **Reproduction.** probe1, line `dup_index`, in both output files.

### G5-03 (P4, pre-existing)

`inspect(..., values=[])` on a duplicate (person, time) cell prints "ties with different values: 1". With no columns,
`drop_duplicates()` keeps every row, so there is nothing to compare. v1.6.0 printed the same. The GUI does not stop
Inspect when no value variable is checked. probe1, line `values_empty`.

### G5-04 (P4, pre-existing)

- `len(set(gaps.tolist())) > 1` uses exact float equality.
- For times 0.1, 0.2, 0.3 the result is: 1 person with irregular gaps, "gaps between distinct times 0.1 to 0.1".
- The occasion-index check uses a 1e-12 relative tolerance on the same data, so the two disagree.
- probe1, line `float_gap_noise`. v1.6.1 rewrote this loop (distinct times) but kept the comparison.

### G5-05 (P4, pre-existing)

`TimeCoding("numeric").encode(pd.Series([0, 10**400], dtype=object))` raises `OverflowError` and is shown as "Cannot
inspect: …". It should be a typed refusal. The string "1e309" is correctly refused as non-finite. probe1, line `bigint`.

### G5-06 (P3): the owner-attended perf commands are not exact

- **The problem.**
  - Section B of OWNER_ATTENDED_STEPS.md tells the owner to run `set SX_PERF_PYTHON=<main checkout>\.venv\Scripts\python.exe`.
  - Every command in B1–B5 and O depends on this variable, either through `perf_block.bat` / `perf_new_block.bat` or
    as `"%SX_PERF_PYTHON%"`.
  - The directive says: "Obtain exact session setup and block commands from developer before timing; do not improvise."
- **Why it matters.** The owner must fill in a path. The harness needs the same CPython 3.11.1 venv that ran B0, and
  the doc does not record which interpreter that was.
- **Fix suggestion.** Give the exact interpreter. If privacy forbids writing the `C:\Users` path, use `%USERPROFILE%`
  plus the exact relative path, or a launcher on E:. Record the B0 interpreter's SHA-256 or version in `init_log`.
- **What does resolve.** I checked every other path in the doc and all of them exist: inputs, the runner, the
  rehearsal contract, `E:\fq\FQ\.venv\Scripts\python.exe`, the src_extract tools, `art\v161`, `f151_runner`,
  `G4_v161`, the spec files and the baseline sums. The freeze inputs match the candidate hashes. `f161_offline.py`
  accepts the A1 arguments, and `Run_Offline_F161.cmd` supports the A2 form and the `-cleanup` form.
- **Minor.** The A1 command does not set the PYTHONUTF8 / PYTHONNOUSERSITE environment that `Run_Offline_F161.cmd`
  sets.

### G5-07 (P4)

- The release notes still open with "Draft written before the freeze. Every qualification field below is PENDING".
  §1 and §6 now carry bound values.
- §6 G6 says "identifier gate PASS on the 8 staged assets". `Run_Register_v1.6.1.csv` IDENTIFIER_GATE gives
  status **FAIL** (FREEZE161-02). The text does mention FREEZE161-02, but the two records should read the same.

### G5-08 (P4)

`trace_v161/gaps.csv` carries v1.6.0-era annotations into the v1.6.1 trace:

- X04.offline_no_network: "G4: DEFERRED by the owner (OWN-160-23), not PASS". For v1.6.1, G4 is PENDING_OWNER
  (INT-161-06).
- G08.gate: "PF130 campaign folder absent in PF v0.18.0". PF130 is in PF v0.19.0 / v0.19.1.

Also, Run register DEV_AUD160_REDGREEN ("red: 23 failed … green: 41 passed") describes 4b611b8. The file now has 32
tests (27 red / 5 green on v1.6.0). The row is historically accurate but could be misread.

### G5-09 (P4, PLAUSIBLE; already disclosed as the R1-F6 accepted residual)

`_oracle` uses plain tuples and shares no code with the implementation, so it is independent at the code level. It is
not independent in its definitions, and the grid leaves a lot out:

- **Shared definitions:**
  - gaps over every valid-time row whether or not the outcome was observed;
  - persons who have only missing-time rows count as "absent" at every scheduled time;
  - row-metric semantics.
- **Not covered:** ordered-visit, occasion-index and datetime codings; filters and holdout; nullable, categorical and
  string dtypes; a non-unique index (G5-02 would have been caught).
- **Where the gap is partly closed:** my dtype probes (categorical, Int64, Float64, string, pyarrow string) all behaved
  correctly. Kit X161 adds ties, duplicates and conflicting persons.

## Verification performed

### Red/green, independently re-run

I ran `tests/test_v161_aud160.py` against a clean `git archive 3b4309b` source:

- v1.6.0: **27 failed, 5 passed**. The 5 that pass are controls and pre-existing refusals.
- 33d9509: **32 passed**.
- This matches `redgreen/red_tests_v160src.txt` (23 + the R1 file's 4).
- Logs: re-runnable with `review\G5\red160.bat` / `grn161.bat`.

### Edge-case probes

`review\G5\probe1.py`, outputs `probe1_v161.txt` and `probe1_v160.txt`.

**Behaved correctly:**

- All keys missing: 0 persons, "no person is eligible".
- A filter that would leave 0 rows: the Dataset refuses it with DatasetError ("filter would remove every row"), so
  `inspect` never sees 0 rows.
- Categorical / Int64 / string keys with NA: NA rows reported as incomplete-key rows.
- Group missing with nested=True: the row is counted as incomplete; nested=False ignores the group.
- Time all missing: in each of the numeric, occasion-index and ordered codings.
- Occasion-index equal spacing after exclusions (R1-F2). The new behaviour refuses the inspection when the included
  rows are irregular even though an excluded row would have made them regular. That is defensible and disclosed.
- Ordered-visit level mismatch (int vs str): a typed refusal, as in v1.6.0. pd.NA and string dtype work (R1-F1).
- inf, -inf, "inf", "-Infinity", "1e309", Decimal('Infinity'), np.float32 inf, and Float64 / pyarrow-string inf:
  refused in the numeric and occasion-index codings.
- Datetime "inf": refused as before.
- The source frame is unchanged in every case.

**Defects found:** G5-01..G5-05.

### Existing tests

`git diff --stat 3b4309b 33d9509 -- tests/` shows 18 modified (not added) files.

- **v1.6.1 changes.** Every change is a version or kit successor admission: the "1.6.1" / "SX-ACC-1.6.1-1" / X161
  exclusions, plus test_v160_kit_fq160 using the pinned byte copy of the 1.6.0 `contract.py`. These are disclosed in
  WS_FREEZE_NOTES §1 and covered by INT-161-02 (pending ratification).
- **v1.6.0 post-freeze changes in the same range.** The relaxed register assertions in
  `test_v160_prefreeze_release.py` and the three new tests in `test_v160_kit_fq160_bind.py` come from v1.6.0
  post-freeze records commits (95ff86a..0df9bf8), not from v1.6.1.
- No numeric tolerance or fixture value was changed.

### Records against raw evidence

- **Suite of record:**
  - `freeze\sor\run\reconciliation.json` SHA-256 a8d02b1a… = the claim: RECONCILED, 9791 PASS / 0 FAIL / 265
    declared skips / 10056.
  - `suite_manifest.json` commit 33d95094, source_zip 65d098d1….
  - Stage v161_aud160 32/32.
- **Q1:** `E:\sx161fq\Results` Q1 a6d942f7… gives 51 PASS_WITHIN_SCOPE / 17 REVIEW_REQUIRED. The REVIEW stage names
  match WS_FREEZE_NOTES §9.4.
- **Q2:** c4d52245… gives 33 / 8. Its `q1_evidence_link` matches. Both are on build 33d95094.
- **Kit:** results ZIP dfcb9d37… has 495 PASS, contract SX-ACC-1.6.1-1, build 1.6.1 (33d95094c96f).
- **Assets:** `publish161\assets\SHA256SUMS.txt` verifies 8/8 OK. It matches `candidate_SHA256SUMS.txt`, the
  release notes, Gate register and OWNER_ATTENDED_STEPS.
- **Disclosure:** the Q2-POWER-ENV check-level FAIL, the attempt-1 SoR FAIL (FREEZE161-01), the v1.6.0 blocked Q1
  attempts, X02.backlog_p4 NO_TEST_EVIDENCE and FREEZE161-02 are all disclosed. I found nothing hidden.

### Privacy

Scope:

- every file added or modified in 3b4309b..33d9509 (3488 files) and in 33d9509..cdc439c (34 files);
- the staged Evidence, Runner, Kit, ATA-kit and source ZIPs;
- nested ZIP and gzip members, raw bytes and UTF-16LE.

Patterns searched:

- the host name (any case or partial form);
- the Windows user name;
- the e-mail local part and domain;
- `X:\Users\` in single, doubled or forward-slash escaping;
- `/mnt/x/Users/`;
- any e-mail address.

Results:

- **Only one real identifier: the known PF128 `junit.xml` `hostname=`.** It appears in the committed fixture and in
  the source ZIP.
- Every other hit is either synthetic (Probeuser, Probeperson, Zedperson, `x`, `<user>`, `<name>`, someone@…invalid)
  or the accepted public author identity under OWN-160-24 (LICENSE / AppPublisher first name, the public GitHub
  release URLs).
- The post-freeze PF130 bound files have 0 hits.
- Informational: the same junit.xml timestamp carries the host's UTC offset (-05:00). That is a weak location hint;
  consider it when the FREEZE161-02 derivative is made.
- Scan outputs: `review\G5\priv\` (the host value is masked in the printed lines).

## Not reviewed in depth

- The FQ161 runner port logic.
- PF v0.19.x builder internals.
- ATA adapter internals.
- The 703-row traceability mapping row by row (I checked the counts and gap classes only).
- Native-R numerical results.

---

## Developer disposition of the G5 findings (freeze workstream, Phase C, 2026-12-17)

This table is the developer's response; it is not part of the review and does not close the review.

| Id | Severity | Disposition | Where |
|---|---|---|---|
| G5-01 | P4 | FIXED (a1a0182): the `wide_to_long` declared-time guard also refuses missing declared times (None / pd.NA / NaT) and a non-finite Decimal, with `d03.reshape.invalid_spec`; regression tests | `src/statexplore/core/structure.py`, `tests/test_v161_aud160.py` |
| G5-02 | P4 | FIXED (a1a0182): the inspector works on positional labels, so a non-unique DataFrame index no longer makes false ties / conflicts (regression against v1.6.0 removed); the randomized oracle grid now also runs with a non-unique index | `structure_checks.py`, `tests/test_v161_aud160.py` |
| G5-03 | P4 (pre-existing) | FIXED (a1a0182): with no value variable, identical duplicate rows are not counted as ties | `structure_checks.py` |
| G5-04 | P4 (pre-existing) | NOT CHANGED, disclosed: the irregular-gap test keeps exact float equality (v1.6.0 behaviour preserved; [0.1, 0.2, 0.3] can be reported irregular); a tolerance would be a behaviour change outside this corrective scope | release notes §4, defect register |
| G5-05 | P4 (pre-existing) | FIXED (a1a0182): an integer time beyond the float range is a typed refusal `d03.reshape.invalid_spec`, not an untyped OverflowError | `structure.py` |
| G5-06 | P3 | FIXED: OWNER_ATTENDED_STEPS uses exact commands (`set SX_PERF_PYTHON=%USERPROFILE%\Desktop\My stuff\statexplore\.venv\Scripts\python.exe`; no placeholder, no literal user path) and records the interpreter that ran B0 | `docs/v1.6.1/OWNER_ATTENDED_STEPS.md` |
| G5-07 | P4 | FIXED: release-notes header and the identifier-gate / privacy wording follow the bound evidence | `RELEASE_NOTES_v1.6.1.md` |
| G5-08 | P4 | FIXED: v1.6.1 trace annotations (`tools/trace161/route_annotations_v161.csv`): G4 is PENDING_OWNER (not the v1.6.0 OWN-160-23 deferral), PF130 is in PF v0.19.0 / bound in v0.19.1 | trace re-run on the new suite of record |
| G5-09 | P4 (plausible) | ACCEPTED RESIDUAL (R1-F6), scope noted: the oracle restates the inspector's definitions; its grid covers numeric coding, float times, object ids and now a non-unique index; ordered-visit / datetime coding and string dtypes are covered by targeted tests and kit X161, not by the grid | release notes §4 |
| FREEZE161-02 | P2 proposed (privacy) | FIXED in Phase C: pf history rewritten (`v161/pf2`), PF v0.19.0 re-cut, extended host gate in the PF builds and the release scan, full re-freeze | `docs/v1.6.1/WS_FREEZE_NOTES.md` §10 |
