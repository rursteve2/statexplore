# StatExplore 1.4.0-alpha.2 — evidence report (Milestone 0 corrective checkpoint)

Scope: the HOLD items of the independent alpha.1 acceptance (`StatExplore_alpha1_Consolidated_Acceptance_Report.md`,
`StatExplore_v1.4.0-alpha.1_Independent_Identity_Compatibility_Probe.md`, owner follow-up of 2026-11-29). These are
AUD140A1-01, provenance reconciliation, regression evidence, and a disposition of the nonblocking observations. No
feature work is included. Developer-reported success is not independent acceptance.

## 1. Identity of what is delivered

| Item | Value |
|---|---|
| Tag `v1.4.0-alpha.2` | `1e6b38869cb3e84fd0d46c7458a770402efb8c8c` = **the build commit** (no source/build gap) |
| Embedded `_build.json` | commit `1e6b388…`, `clean: true`, src digest `084343a3e3e4a752…` (87 files), Python 3.11.1, pandas 3.1.1, numpy 2.4.6, pyarrow 26.0.1, PySide6 6.12.0, scipy 1.17.1, pyreadstat 1.3.8, openpyxl 3.1.5, python-docx 1.2.0, PyInstaller 6.22.3, Windows 10 (`evidence/portable_build.json`); R 4.6.2 + packages in `rlib/packages.lock.json` |
| `StatExplore.exe` | SHA-256 `6eaf9e652ece2ee6767a8ea7da3645fedde36847fbd8e6394731a8006313ab1b` |
| `StatExplore-1.4.0-alpha.2-portable.zip` | `b81784d2571323782aa1a32f5d1920cce49c8d08699f69dfe3e24df6b757380b` |
| `StatExplore-1.4.0-alpha.2-Setup.exe` | `4f62ca4681308f9a293ae570602a3e2cdba36b69a23ffc09f4d710300d511df6` |
| `statexplore-1.4.0-alpha.2-source.zip` | `b9c24312434938cf11927f6712e19405172381e62d21a92505f51c74bee94d82` (`git archive` of the tag; zip comment = commit) |
| `StatExplore-1.4.0-alpha.2-Acceptance-Kit.zip` | `5784ec52ef840e5433eec6285fc1290a56628cca53ab39fbc6d425e5f4b590c6` |

The evidence documents (this folder) are committed **after** the tag on `main`. They are also attached to the release
as `StatExplore-1.4.0-alpha.2-Evidence.zip`. `SHA256SUMS-1.4.0-alpha.2.txt` on the release page covers every asset.

Commits since `v1.4.0-alpha.1` (`5954deb`):

| Commit | Content |
|---|---|
| `fa7bda3` | AUD140A1-01 (private frozen copy, base-chain guard, fail-closed unknown storage, axes), kit +3 checks, `_build.json`, `tools/sx_provenance.py`, version, release notes, README, manual guide |
| `f0b5e83` | correctly rounded decimal import on pandas 2.x (V140A2-D5, found by the pandas-2.2.3 full suite) |
| `1e6b388` | faster `exact_numeric` (review performance note), pinned validity cases — **build + tag** |

## 2. AUD140A1-01 — disposition: root-cause correction (no narrower support proposal)

**Red, reproduced verbatim.** The auditor's probe (`evidence/auditor_probe.py`, copied unchanged from the probe
document) was run on the alpha.1 source.

- pandas 2.2.3, copy-on-write off: `array writeable True / write succeeded / raw 9.0 content unchanged True … digest
  matches copy False / worker calls 2 2 csv changed False` (`red_probe_pd223.txt`). This is exactly the auditor's
  observation.
- pandas 3.1.1: refused in both modes (`red_probe_pd311.txt`).

**Root cause.**

- `freeze` set `flags.writeable = False` on each block's array object only.
- With pandas 2.x and copy-on-write off, the imported frame already held writeable aliases of the same memory: the
  Series in its item cache, created during import, and the writeable base array under the block view (diagnosed
  directly).
- The guard checked only the flags of the objects it had frozen. So a write changed the values, and the cached digest,
  the view id, the prepare signature and the worker CSV all stayed the same.

**Correction (`core/identity.py`, `core/dataset.py`).**

- `Dataset.raw` installs a private deep copy of the frame. The copy covers the values, and its index and column labels
  are copied deeply too, because `DataFrame.copy(deep=True)` shares the axis arrays. Every numpy buffer of the copy is
  made read-only. Views made later are read-only, and no earlier view shares the memory.
- The digest cache is reused only when every buffer **and every array in its `.base` chain** is read-only.
- An extension array with no known buffer (e.g. sparse) adds a marker that makes the frame uncacheable. It is
  re-hashed every time (fail closed).
- RSession was not changed: once the identity follows the values, its existing rule (reuse = generation + CSV
  signature + prepare signature) reloads the worker.

**Green.**

- The auditor's probe gives `write refused / … digest matches copy True / worker calls 2 2` on pandas 2.2.3 and 3.1.1,
  in both modes (`green_probe_*.txt`).
- `tests/test_v140a2.py` has 334 nodes. Its oracle is a separately built dataset, never `d.raw.copy()`: in pandas 2,
  that clears the item cache and hides the alias. A control arm skips attempts that do not change an ordinary
  writeable frame. Only read-only refusals are accepted.

| Runtime | alpha.1 source | alpha.2 (`1e6b388`) |
|---|---|---|
| pandas 2.2.3 / numpy 2.3.5 (CoW off + on) | 44 failed | 236 passed, 98 declared skips, 0 failed |
| pandas 2.3.3 / numpy 2.3.5 (CoW off + on) | 44 failed | 236 passed, 98 declared skips, 0 failed |
| pandas 3.1.1 / numpy 2.4.6 (bundled; CoW always on) | 6 failed | 100 passed, 234 declared skips, 0 failed |

Declared skips are of two kinds only: "no-op control" (the attempt does not change a writeable frame in that mode),
and "copy-on-write is always on" (the CoW-off parameter on pandas ≥ 3). The register gate rejects any other skip.

The 6 failures on 3.1.1 are structural properties that alpha.1 did not have:

- an alias made before install;
- buffers owned and read-only along the base chain;
- the index and labels;
- unrecognised storage;
- the writeable-base guard;
- the decimal helper.

No stale identity was found on the bundled runtime through public pandas APIs. This matches the auditor's
"not demonstrated on bundled pandas 3.1.1".

**Valid cache reuse preserved.** The digest is computed once per installed revision; reads do not invalidate it; and
the worker is not reloaded without a change (`test_aud140a1_01_valid_cache_reuse_preserved`). Kit 61:
identity_warm 0.96 ms (alpha.1: 0.82 ms).

**Acceptance kit, on the portable executable.** Contract `SX-ACC-1.4.0a2-1` adds three checks to case I:
`I.raw.alias_refused`, `I.raw.buffers_read_only` and `I.raw.alias_before_install`.

**Reachability.** Unchanged from alpha.1: no GUI workflow writes into `ds.raw`. Every caller drops the frame it hands
to a `Dataset`.

**Remaining limitations.**

- On a pandas-2 source install, `to_csv`, `merge`, `concat(axis=1)` and `memory_usage(deep=True)` called directly
  on `ds.raw` raise for python-string columns, because the object buffer is read-only. This was already the case in
  alpha.1. Production code uses `analysis_frame()`.
- Writing pandas-private buffers (e.g. `Index._data` of Arrow labels) can corrupt a frame. Identity then fails loudly
  (`KeyError`), never stale.

## 3. V140A2-D5 — decimal parsing on pandas 2.x (found by this checkpoint's full suite)

The full suite on pandas 2.2.3 (`fa7bda3`) failed one real-R test:
`test_v134::test_51h3_bootstrap_matches_fresh_log_oracle`. Its lme4 log-likelihood was off by up to 0.0145 from the
owner's fresh refits, against a tolerance of 1e-6. The identical value occurs on the alpha.1 source
(`G3_base_pd223_51h3.txt`), so the defect is **pre-existing**.

Cause: the worker CSV differed in the last digit (`-0.0072333486884134` vs `-0.00723334868841347`). The imported value
was already 1 ulp off, because pandas 2.x `to_numeric` is not correctly rounded.

Across all 69 CSV fixtures (`fixture_identity/`), alpha.1 under pandas 2.2.3 and 2.3.3 gave a different content
identity for **23** of them than under 3.1.1. In the independent review's probe, 32,380 of 100,000 random decimals
were 1 ulp off.

**Correction.** `importers.exact_numeric`: `to_numeric` still decides what counts as a number; Python `float`
(correctly rounded, like R's parser) parses the accepted cells. It is used for CSV/Excel text typing and for the R
Console import.

**Result.**

- **69/69 fixtures identical.** The fixtures give identical identities on 2.2.3, 2.3.3 and 3.1.1.
- **Bundled runtime unchanged.** alpha.1 and alpha.2 give identical identities on 3.1.1, so existing portable projects
  are unaffected.
- **51H3 passes on 2.2.3** (`G3_new_pd223_51h3.txt`).
- **Tests.** `test_v140a2_import_parses_decimals_correctly_rounded` is red on alpha.1 under pandas 2.x (a bit
  mismatch, `0x74` vs `0xc5`), and the validity test pins to_numeric's acceptance set, including `1,000`, `1_000`,
  fullwidth digits, `True`, hex and big integers.
- **Cost.** About 30 ms per 100,000 numeric cells.

## 4. Source-to-build provenance

`tools/sx_provenance.py` relates a source archive to a portable build from the delivered files plus git.

**alpha.1** (`provenance_alpha1.txt`): **all 6 applicable checks PASS.**
- The zip comment is `5954deb`, and all 467 archive entries are byte-identical to that commit.
- The program-source digest of the build commit `0eafea7` equals the archive's (87 files, `fc393314…`).
- `git diff 0eafea7 5954deb -- src packaging pyproject.toml` is empty.
- Residual: alpha.1's clean flag did not count untracked files, so "no untracked file was compiled" cannot be
  re-proven for that build beyond the digest equality above.

**alpha.2** (`provenance_alpha2.txt`): **all 7 checks PASS.**
- The archive is commit `1e6b388` (472 files identical), and the archive's source digest equals the digest recorded
  by the build.
- The archive commit equals the build commit, and the build is clean.
- `build.py` now counts modified, staged **and untracked** build inputs as dirty.

**Hardening from the independent review.**
- Zero program files never PASS.
- Commit ids are validated as hex before any `git` call, and `--end-of-options` is used.
- The source tree is enumerated with `git ls-files -co --exclude-standard`.
- CRLF is normalised only for text files.

Wording note: the manifest's `src_digest_rule` text says "CRLF->LF". It is applied to text suffixes only, as
documented in the tool.

## 5. Final-build regression (on the tagged build commit `1e6b388`)

| Run | Result | Evidence |
|---|---|---|
| Full suite, bundled runtime (pandas 3.1.1, real R) | **980 passed, 0 failed**, 235 skipped (234 declared alpha.2 skips + 1 screenshot-evidence test), 78.8 min | `G4_full_pd311_1e6b388_junit.xml`, `_summary.txt` |
| Full suite, pandas 2.2.3 / numpy 2.3.5 (real R) | **1116 passed, 0 failed**, 99 skipped (98 declared + screenshot), 78.3 min | `G4_full_pd223_1e6b388_junit.xml`, `_summary.txt` |
| Suite without R, pandas 2.3.3 | **722 passed, 0 failed**, 99 skipped | `G4_nonR_pd233_1e6b388_junit.xml` |
| Frozen portable self-test (`--selftest --full`) | OK | `G5_frozen_selftest.txt` |
| Acceptance kit, full release run, portable exe, contract SX-ACC-1.4.0a2-1 | **173 / 173 PASS**, 0 FAIL, 0 BLOCKED, all 9 cases completed | `acceptance/` (results ZIP, summary, live log) |
| Provenance (alpha.1, alpha.2) | PASS / PASS | `provenance_alpha*.txt/json` |

The intermediate full runs on `fa7bda3` are kept: pandas 3.1.1 had 978 passed, and pandas 2.2.3 had 1 failure, which
is V140A2-D5 (`G3_full_pd223_fa7bda3_junit.xml`). A run on `f0b5e83` was stopped after a few minutes to take the review's
performance change. Its result is not used.

The real-R numerical and statistical verification is the suite's real-R tests plus kit cases D, 55–61: oracle-R,
script-R and negative controls, all re-executed on this build. No expected statistical value or tolerance was changed.

## 6. Performance (kit measurements, one run each; alpha.1 from its kit run)

| Measurement | alpha.1 | alpha.2 | Change |
|---|---:|---:|---:|
| 61 import of 100k rows (54B) | 1.43 s | 1.65 s | +15 % (private copy + exact parse) |
| 61 value digest, cold | 0.006 s | 0.013 s | +7 ms |
| 61 content + view identity, warm | 0.82 ms | 0.96 ms | +0.14 ms |
| 61 search wall time (15 lmer fits, 100k rows) | 45.6 s | 43.2 s | −5 % |
| 61 peak working set | 268.5 MB | 269.8 MB | +0.5 % |
| 60 cancel acknowledgement | 0.57 s | 0.89 s | within the case's bound; single-run noise |

No workload regressed by more than 20 %.

## 7. Independent second-opinion review (Fable)

The review covered the alpha.2 diff in three passes; all findings are in the register.

| Finding | Severity | Status |
|---|---|---|
| F1 non-range index / column labels shared and writeable (V140A2-D1) | Medium (unreachable from importers) | fixed, test |
| F2 unrecognised storage (sparse) cached as frozen (V140A2-D2) | Medium (unreachable) | fixed: fail closed, test |
| F3–F5 provenance tool: zero-file PASS, root-level zip, unvalidated git argv, ignored files, CRLF on binaries (V140A2-D3) | Low | fixed, tests |
| F6 vacuous attempts / broad except in the new tests (V140A2-D4) | Low | control arm + narrow refusals |
| exact_numeric audit: validity identical to to_numeric over a 45-cell battery; values bit-exact; alignment sound; performance note | — | performance change taken (`1e6b388`) |

The re-review found that the fixes introduced nothing new: 58 pandas operations on a frozen raw frame were tried.

## 8. Defect register and traceability

`defect_register_v1.4.0-alpha.2.csv` has 164 rows. They are generated by `make_register.py` from the final JUnit
files; the alpha.1 rows are re-gated on this build.

- **AUD140A1-01** is gated per runtime (pandas 2.2.3, 2.3.3 and 3.1.1, both module and full runs). Every gate is
  PASS.
- PROV-A2 and V140A2-D1 … D5: PASS.
- **Inherited rows.** All 4 AUD136, 7 V140-D, 7 AUD135, 6 V136-D, 11 AUD134, 3 V135-D, 92 Appendix-A and 17 V134
  rows: PASS.
- NB-1 corrected in the documentation; NB-2 and NB-3 are proposals.
- The 3 environment deferrals are NOT RUN.

`traceability_v1.4.0-alpha.2.csv` has 2,470 exact test links, each with its runtime.

## 9. Nonblocking observations (disposition)

1. **Help ▸ About does not exist.** Corrected in `manual_acceptance_v1.4.0-alpha.2.md`: the version is in the title
   bar, R in the status bar, and the build in `_build.json`. An About dialog is a proposal for the feature release.
2. **CSV underflow.** A proposal for the combined v1.4.0 feature release: machine-readable log-domain raw and adjusted
   p, and underflow distinguished from a mathematical zero. Not changed, to stay within scope.
3. **No-data export consent wording.** It does not mean anonymization, and row-level result evidence remains. A
   proposal (wording, optional suppression of row-level evidence). Not changed.

## 10. Manual acceptance and open items

The manual guide asks for a short retest of **P** (portable, offline) and **57** (restart / resume). H, 55, 59 and
60 / 61 reuse the alpha.1 manual results, because their code is unchanged and the kit re-verifies their automated
part on this build. The guide gives the reason for each.

Open and never reported as PASS:

- clean-machine offline installation (owner-approved deferral);
- installer upgrade provenance (owner-approved deferral);
- physical display scaling (previously deferred).

**Erratum in the tagged release notes.** The red counts on alpha.1 there ("42 / 42 / 5") predate the two decimal
tests. With the final test file they are **44 / 44 / 6** (§2). The corrected notes are on `main`.
