# StatExplore 1.4.0-alpha.2 — Milestone 0 corrective checkpoint (internal)

**This is an internal acceptance checkpoint, not the v1.4.0 feature release.** It corrects the one remaining
material finding of the independent alpha.1 acceptance (AUD140A1-01) and reconciles source-to-build provenance.
No statistical method, screen, export format or project format changed. alpha.1 artifacts are unchanged.
Developer-reported success is not independent acceptance.

Primary acceptance target: the **portable** application (`StatExplore-1.4.0-alpha.2-portable.zip`).
Evidence: [`docs/v1.4.0-alpha.2/evidence_report_v1.4.0-alpha.2.md`](v1.4.0-alpha.2/evidence_report_v1.4.0-alpha.2.md)
(red/green logs, JUnit, provenance, kit results, register, traceability).

**Final build `1e6b388` (= tag):**
- Full suite on the bundled pandas 3.1.1 with real R: 980 passed, 0 failed.
- Full suite on pandas 2.2.3: 1116 passed, 0 failed.
- Suite without R on pandas 2.3.3: 722 passed, 0 failed.
- Acceptance kit on the portable executable: 173 / 173 PASS.
- Provenance check: PASS.

## AUD140A1-01 — imported values could be edited through an older alias (pandas 2.x, copy-on-write off)

**Finding (independent probe).** With pandas 2.2.3 and copy-on-write off, a write through
`d.raw["num"].to_numpy()` succeeded. pandas 2.2.3 is inside the declared range `pandas>=2.2`. The content and view
identities stayed the same, and the R session kept the old worker CSV. The bundled runtime (pandas 3.1.1) and normal
GUI use were not affected.

**Root cause.** alpha.1 "froze" the imported frame in place by making each block's array read-only. That flag affects
only that one array object. In pandas 2 without copy-on-write, the frame already held other writeable views of the same
memory: the column Series cached while importing, and the writeable base array under a block view. Writing through
either changed the values behind the cached identity. With copy-on-write off this affected numeric, text and
datetime columns. In both modes, and on pandas 3.1.1, three more gaps existed. An array taken from the frame passed in
still reached the installed values. A non-range index and the column labels were shared with that frame. A storage
kind whose buffers the guard did not know (sparse) was cached as if frozen. The last two were found by the
independent second-opinion review.

**Correction (root cause, no narrower support range).**

- A dataset now installs a **private deep copy** of the frame. The copy covers the values, the index and the column
  labels. Its own buffers are made read-only, so no view made earlier can reach them.
- The cached value digest is reused only when every buffer **and every array it is a view of** is read-only.
- A storage kind whose buffers are not known (for example sparse) is never cached: it is re-hashed every time (fail
  closed).
- Any in-place edit is therefore either refused, or it replaces storage and the data gets a new identity and a worker
  reload. Valid cache reuse is unchanged: one digest per imported revision, and no reload without a change.
- The declared dependency range stays `pandas>=2.2`. It is now verified under pandas 2.2.3 and 2.3.3, with
  copy-on-write off and on, and under 3.1.1.

**Regression protection.** `tests/test_v140a2.py` tries 17 write paths on CSV-imported and typed storage: float,
integer, text, masked integer, boolean, categorical, datetime and string. The paths include `iloc`, `iat`, `loc` and
`at`, Series `to_numpy`, `.values` and `.array`, `np.asarray`, chained assignment, the frame's `.values` and
`to_numpy`, the internal blocks, in-place `fillna`, `replace` and `sort`, and column assignment. Each case is run with
copy-on-write off and on.

- **Oracle.** A separately built dataset. A control arm skips any attempt that does not change an ordinary writeable
  frame, so no case passes vacuously.
- **Further tests.** The worker reload, valid cache reuse, the index and labels, unrecognised storage, and an alias
  made before install.
- **Red on alpha.1:** 44 failures on pandas 2.2.3, 44 on 2.3.3 and 6 on 3.1.1 (final test file; the tagged
  copy of these notes said 42 / 42 / 5, counted before the two decimal tests). **Green on alpha.2:** all pass.
  The auditor's probe, run verbatim, is green.
- **Acceptance kit.** Contract `SX-ACC-1.4.0a2-1` has 173 checks. Case I gains three checks that run in the portable
  executable: `I.raw.alias_refused`, `I.raw.buffers_read_only` and `I.raw.alias_before_install`.

**Limitation (pandas 2.x source installs only, pre-existing).** Some pandas operations need a writeable object buffer:
`to_csv`, `merge` and `concat(axis=1)` on the raw frame of a dataset with python-string columns. These raise. No
production code calls them on the raw frame; it uses the analysis frame, which is a fresh copy.

## Decimal numbers on pandas 2.x are imported correctly rounded (found by the pandas 2.2.3 full suite)

Running the full regression suite under pandas 2.2.3 found one real-R difference.
`test_51h3_bootstrap_matches_fresh_log_oracle` had an lme4 log-likelihood 0.0145 away from the owner's fresh
refits. The cause is pre-existing (the same value occurs on alpha.1): pandas 2.x `to_numeric`, which the CSV importer
used, is not correctly rounded. `-0.00723334868841347` became the neighbouring double. On a pandas-2 source install,
23 of the 69 CSV fixtures therefore imported values that differ from the file, from R and from pandas 3. In the
independent review's probe, 32,380 of 100,000 random decimals were 1 ulp off.

The importer and the R Console import now parse every accepted number as its correctly rounded double
(`importers.exact_numeric`); `to_numeric` still decides what is a number. Result: all 69 fixtures are bit-identical
under pandas 2.2.3, 2.3.3 and 3.1.1. On the bundled runtime, imported values and content identities are unchanged, so
existing projects are not affected. Regression tests: `test_v140a2_import_parses_decimals_correctly_rounded` (red on
alpha.1 under pandas 2.x) and `test_v140a2_exact_numeric_keeps_to_numeric_validity`. Cost: about 30 ms per 100,000
numeric cells at import.

## Source-to-build provenance

- **alpha.1 reconciled** (`tools/sx_provenance.py`):
  - The source zip (`ab566940…`) is byte-identical to tag `v1.4.0-alpha.1` (`5954deb`): 467 files.
  - The program source of the build commit `0eafea7` equals the archive's (87 files, same digest).
  - No build input (src, packaging, pyproject) changed between `0eafea7` and `5954deb`; the later commits are docs only.
  - Residual: alpha.1's "clean" flag did not consider untracked files.
- **alpha.2 has no gap.** The tag `v1.4.0-alpha.2` is the build commit. The evidence documents are committed after the
  tag, on `main`, and are also attached to the release.
- **New build manifest.** The portable build embeds `_internal/statexplore/_build.json`, which records:
  - the full commit;
  - a clean flag that now also counts untracked build inputs;
  - the SHA-256 digest of the compiled program source;
  - Python, platform and package versions.
- **Independent check.** `python tools/sx_provenance.py --source-zip … --portable … [--repo .]` recomputes the
  digest from the source archive and compares it with the build's.

## Manual acceptance

`manual_acceptance_v1.4.0-alpha.2.md` (also in the kit):

- **Corrected:** StatExplore has no Help ▸ About. The version is in the window title, R in the status bar, and the
  build in `_build.json`.
- **Retest:** P (portable, offline) and 57 (restart / resume).
- **Reused from alpha.1, with reasons:** H, 55, 59, 60 / 61.

## Not changed (proposals for the combined v1.4.0 feature release, subject to scope approval)

- **CSV underflow.** Add machine-readable log-domain raw and adjusted p columns, and distinguish floating-point
  underflow from a mathematical zero.
- **Export consent wording.** Make clear that a no-data export is not anonymized and still contains row-level result
  evidence, and consider optional suppression of that evidence.
- **About dialog.**

## Open items (never reported as PASS)

- Clean-machine offline installation — NOT RUN, owner-approved deferral.
- Installer upgrade provenance — NOT RUN, owner-approved deferral.
- Physical display scaling — NOT RUN, previously deferred.
