# ALPHA3-AUD23 — corrective re-audit of StatExplore 1.4.0-alpha.3 after ALPHA3-AUD22

Target: `a3/qual` `07d7365` → `0df3c50` (commits `6fb288e`, `8a31a62` = build commit, `8d1c934`, `5b05e47`, `0df3c50`).
Pinned read-only worktrees `E:\sx_a3_aud23` (detached `0df3c50`) and `E:\sx_a3_aud23_red` (detached `07d7365`), both
removed at the end (junctions removed first). No branch, commit, tag, push or publication was made. All output is in
`E:\sx_a3_work\audit23\` (`logs\`, `mut\`, `probe\`, `rv\`, `tools\`, extracted artifacts in `x\`, `git archive`
extracts `tree\` = 0df3c50 and `t8\` = 8a31a62). The builder's computer name is written `<computer>` here; it is not in
any file of this folder except as a runtime environment value that was never written to disk.

## Overall verdict

**GO-with-fixes** for publishing 1.4.0-alpha.3 (build `8a31a62`) as a **pre-release for external review**.
No P0, P1 or P2. Five new P3 (AUD23-01 … AUD23-05); none changes a statistical number, the program, or the alpha.3
evidence package. None of the fixes has to precede the pre-release; AUD23-01 and AUD23-02 should be corrected before
the acceptance build. All eight register rows in scope are **CLOSED** (§7).

| Area | Verdict |
|---|---|
| AUD22-01 cond_max fail-closed | **PASS** (red 4 / green; own mutants 2 / 3 killed, survivor benign) |
| AUD22-02 vectorized sample flow | **PASS** (600 random datasets, whole result identical incl. filters / holdout / user-missing / id) |
| AUD22-03 test strength + ok/unavailable rule | **PASS**, residual test gap (AUD23-03) |
| AUD22-04 Welch η² note | **PASS** (text accurate; no legitimately produced record rejected) |
| AUD22-05 ATA kit rebuilt | **PASS** (kit `adapter_source` = final qa tree) |
| AUD22-06 privacy | **PASS** for the product (0 computer-name hits in every artifact); guard weaker than claimed (AUD23-02); redaction side effects (AUD23-01); residual profile paths (AUD23-04) |
| QUAL-04 adapter 0.4.5 `verify_runtime` | **PASS — sound and minimal, not a weakening** |
| Redaction commit `8a31a62` | Text-only, semantics unchanged; **23 JUnit XML files made invalid, 1 hash manifest broken** (AUD23-01) |
| Release integrity at `8a31a62` | **PASS** (SHA256SUMS 6/6, provenance 7/7, PYZ 115/115 identical, nothing after 8a31a62 touches src/packaging/pyproject/r/tools) |
| Evidence numbers vs raw logs | **PASS** (2222 / 1981 / 241 / 0; 89 files; kit 185/185; adapter 273 OK; A4 numbers) — one provenance remark (AUD23-05) |

## ENVIRONMENT INCIDENT (not a product finding — owner action needed)

`C:\Users\<user>\Desktop\My stuff\statexplore\r\library` (the shared project R library that every worktree junctions to)
is **empty**; its directory mtime is **2026-12-02 20:09:00**. This happened at the start of this audit, while my
`git worktree add` was running, but this audit did not delete anything there: I only ran `git worktree add` and
`mklink /J`. The repository has no git hooks and `r/library` is git-ignored. At about the same time something else
changed `E:\sx_a3_work\qual\release` (mtime 20:08:39), so another process was active. The junctions under
`E:\sx_a3_qual\r`, `E:\sx_a3_work\qual\aud22\w\r` and `E:\sx_a3_work\qual\base_a2\...\r` now point to the empty folder.
Consequence: R tests fail in every worktree ("R worker exited unexpectedly"; `test_aud9_09` "Missing R packages: car").
I ran my R tests with `STATEXPLORE_R_LIB` set to the `rlib` of my extracted copy of the release portable. Its
`packages.lock.json` is byte-identical to `r/packages.lock.json`. **The library must be restored before the next
developer or audit run** (`r/install_packages.R` per the lock). I did not restore it because the brief forbids writing
to that tree.

## 1. AUD22 corrections — red / green and mutants

Red = the tip test file `tests/test_alpha3_audit22.py` copied into the `07d7365` worktree (removed afterwards);
green = tip. Both runs used real R (portable rlib).

| | Result | Log |
|---|---|---|
| Green at `0df3c50` | **33 passed** | `logs\green_tip.txt` |
| Red at `07d7365` | **16 failed / 17 passed** = developer's `red_aud22_on_07d7365.txt` exactly: AUD22-01 tampers 1.0, 1e-300, True, −1e10; ci_high missing ×3; unavailable+limit; Welch note; 6 privacy / unins000 tests | `logs\red_07d7365.txt` |

**Own mutants (15, beyond the developer's 13)**: `mut\m1.json`, `mut\m2.json`, results `mut\m1_progress.txt`,
`m2_progress.txt`, logs `logs\mut_*.txt`. Each kill is an assertion failure (failing test names checked), not an
infrastructure error. Test sets: AUD22 + AUD20 + x14_fixes (plots), + robust_boot + audit2_3 (boot), + w1_08_missing.

| Mutant | Result | Killed by / note |
|---|---|---|
| P1 any positive stored `cond_max` accepted | KILLED | `test_aud22_01_…[1.0]`, `[1e-300]` |
| P2 absent `cond_max` read as 1e10 (legacy results) | KILLED | `test_aud20_01_covariate_offset_band_drawn_below_threshold[gee]` |
| P3 invalid `cond_max` silently falls back to 1e8 (not fail-closed) | SURVIVED | benign: a well-conditioned nulled band is still flagged; the fail-closed message is not asserted (AUD23-03) |
| S1 row list from index labels instead of positions | SURVIVED | equivalent in practice: `Dataset.raw` always has a RangeIndex (importers, reshape `reset_index`, parquet round trip) |
| B1 "unavailable" may keep `ci_low` | **SURVIVED** | test gap (AUD23-03); tip behaviour is correct |
| B2 "ok" needs only `ci_high` | KILLED | `test_aud21_04_boot_interval_status_and_limits_must_agree[ok_without_limit]` |
| B3 "unavailable" may keep `ci_high` | KILLED | `test_aud22_03_an_unavailable_interval_with_an_upper_limit_is_refused` |
| W1 note level printed as 100·(1−CI) | KILLED | `test_aud22_04_…` |
| V1 privacy scan not case-folded | KILLED | 4 privacy tests |
| V2 privacy scan not recursive | KILLED | 5 |
| V3 one hit tolerated | KILLED | 5 |
| V4 computer-name pattern dropped | KILLED | 2 |
| V5 USERPROFILE patterns dropped | SURVIVED | equivalent while the profile is under `Users\` (covered by the `Users\<name>` pattern) |
| X1 `failed != 0` removed (re-check of AUD22 M4) | KILLED | `test_aud22_03_failed_draws_are_refused` |
| X2 `@_defects_fail_closed` removed from `verify_stored` (re-check of AUD22 M1) | KILLED | `test_aud22_03_verify_stored_defect_outside_typed_record_fails_closed` |

### Per finding

- **AUD22-01** (`analysis/plots.py:662-672`): only `None` (legacy: 1e8), 1e8 and `WALD_COND_MAX` (1e10) are accepted.
  int/float only, bool excluded; NaN, inf, strings and negatives fail closed with a named problem, and `_check_band`
  returns True, so the caller records the check as done and reports the problem. A real fit stores 1e10
  (`test_aud22_01_the_genuine_fit_still_verifies`). Residual, accepted as legacy compatibility (not a finding): a project
  whose `cond_max` is edited to 1e8 or deleted is judged at 1e8. A nulled band can then pass only on rows that really
  are ill-conditioned above 1e8. Binding "absent" to a pre-`ea74df6` result schema would remove even that.
- **AUD22-02** (`core/missing.py:98`): own property probe (`probe\sf_prop.py`, `logs\sf_prop.txt`). It builds the old
  per-row construction from the shipped source by textual substitution and runs 600 random datasets: 1–400 rows;
  numeric, integer and string columns with NaN; 0–3 random filters over all ten operators, including `in` / `not_in` /
  `is_missing`; holdout by row or by group; user-missing codes; random analysis-variable sets; `id_var` on and off.
  Result: **600 / 600 identical**. The whole `sample_flow` dict and `flow_record` (row-positions SHA-256) match;
  22,902 analysed rows were compared; all elements are Python `int`. NA in the mask cannot occur:
  `filter_mask` returns plain bool, and with NA both constructions would raise.
- **AUD22-03** (`core/typed_adapters.py:1163-1166`): "ok" needs both limits, "unavailable" neither. **No legitimately
  produced record is rejected.** R (`analysis/robust.py:126-160`) writes "ok" only with both quantiles and "unavailable"
  with NA/NA in all three branches. The rule lives only in the bootstrap adapter `_boot`. The Welch η² [low, 1] interval
  (`_anova_welch`, `fx.typed_effect`), one-sided intervals and stored legacy records of other analyses are not affected.
  Bootstrap R code is unchanged since its introduction, so old stored boot results have the same shape. The developer's
  13 mutant logs show every AUD22 survivor killed; I re-ran M1 and M4 independently (X2, X1: killed).
- **AUD22-04** (`analysis/builders.py:542-545`): the note is added only when `CI_high == 1` and reads "ONE-SIDED:
  95% lower bound; the upper limit 1 is fixed by effectsize's default". This is accurate: `effectsize(oneway.test,
  ci = conf)` defaults to `alternative = "greater"`, and AUD22 verified the one-sided noncentral-F lower bound to
  8e-8. `100 * sx_es$CI` follows the chosen level. The typed record already says one-sided. Cosmetic: the user-visible
  note contains the internal ID "AUD22-04".
- **AUD22-05**: the release kit equals the dry-run kit (`diff -r`: only `results\`). Its `adapter_source\` equals
  `qa/ata_adapter` at `5b05e47` / `0df3c50`, except the source-pilot launchers and `stress\`, which the kit deliberately
  does not contain. The frozen controller digest `10a85915…` equals `controller_digest()` computed from the tip tree.
- **AUD22-06**: the portable has no `R/unins000.*`. Build log `build_8a31a62.txt`: "privacy check: 10124 files, no
  builder identity", run before `release_artifacts()`. The `.iss` takes only `{DistDir}\StatExplore\*`, so the
  installer payload is the checked folder. For the redaction see §3 and AUD23-01; for the guard itself see AUD23-02.

## 2. QUAL-04 — adapter 0.4.5 `verify_runtime`

Judgement: **a sound, minimal test-tool rule change and not a weakening.**
- The only change in `verify_runtime`: `if relative.casefold() in {'r/unins000.dat','r/unins000.exe'} and not
  path.exists(): continue`. Everything else is the old inline code. The exemption applies to exactly two names and only
  when they are absent. If present they are still byte-compared, and every other R / rlib file is still compared and
  must form the exact file set. Neither file is used at run time; they are the R installer's uninstall log and
  uninstaller. An altered runtime cannot pass: replacing, adding or removing any other file still fails, and so does
  replacing an unins file with different bytes (`OptionalRuntime145`, 3 tests OK). A dangling link named unins000.* is
  tolerated, which is harmless.
- **Independent payload check**: alpha.2 accepted portable (`b81784d2…`) R+rlib = 8417 files; alpha.3 portable =
  **8415**. Only the two unins files are missing, **0 differ** and none is extra. This matches "8415 R / rlib files
  verified" in `atadry.txt`.
- **Contract, scoring and version rules unchanged**: `git diff 07d7365 0df3c50 -- qa/` touches only `adapter.py`
  (version, `CANDIDATE_RULE_ADAPTERS = ('0.4.4', ADAPTER_VERSION)`, `OPTIONAL_RUNTIME`, `verify_runtime` extraction),
  `review.py` (LEGACY / rescore / ids lists + the 0.4.4 legacy entry), launcher text and tests. `x14.py`, `contract.py`
  and `reference/` are untouched. The 0.4.4 legacy controller digest `eac9f448…` equals `controller_digest()` computed
  from the `07d7365` tree (adapter 0.4.4).
- **Legacy replay**: `tests.test_x144` + `tests.test_x143` at the tip with the archives: `Legacy043` and `Legacy044`
  (the three 0.4.4 archives of fc01c93: strict refused, `--legacy` STRICT CONSISTENT, cases identical) **OK**.
  `logs\ata_x14x.txt`: 18 OK, 1 skipped (Legacy042: env not set by me). The one ERROR in that log is my own empty
  argv token, not a test.
- **Frozen pilot archive** `ATA_Pilot_20261202_193248_bc7846b6.zip` (copy `rv\orig.zip`, manifest adapter 0.4.5,
  FROZEN_QA, worker `f16a48c8…` = portable `StatExplore.exe`, tree `60ac643d…`): the reviewer from my pinned tip tree
  gives exit 2 and **STRICT_REPLAY CONSISTENT: 22 CONTRACT_PASS, 2 REFUSAL_PASS; A3 22 GUI_PASS; anchors 55/55**
  (`rv\orig.txt`). A copy with one `observed` value in `cases/ATA-111/contract_checks.json` multiplied by (1+1e-7) is
  **rejected** ("tampered artifact", exit 1, `rv\tamp.txt`).
- Note (not a finding): the kit still needs the accepted alpha.2 portable as trust anchor. That archive contains the
  original `R/unins000.dat` with the builder's identity, and it cannot change without breaking its pin (AUD23-04).

## 3. Redaction commit `8a31a62`

- `diff --stat`: 45 files, all under `docs/` (historical evidence .txt / .xml / .log, plus 4 evidence scripts `.R` / `.py`
  whose only change is a hard-coded path). **No code, test or fixture changed.** I checked every file
  programmatically (`logs\redaction_check.txt`): old content with computer name → `<computer>` and `Users\<name>` →
  `Users\<user>` equals new content in all 45. No other byte differs, so semantics are unchanged.
- **JUnit XML validity: FAILED** for 23 files (AUD23-01). Computer name in the tree at `0df3c50`: **0** occurrences
  (raw, UTF-8 / UTF-16-LE / UTF-16-BE, case-insensitive, recursing into nested zips; 6,991 files incl. members;
  `logs\scan_tree_0df3c50.txt`).

## 4. Release integrity at `8a31a62`

- `SHA256SUMS-1.4.0-alpha.3.txt`: 6 / 6 OK (on my copies in `rel\`). `ATA_KIT_RELEASE_HASHES.txt` agrees.
- Source zip = `git archive 8a31a62`: `diff -r` **0 differences**.
- `tools/sx_provenance.py` from the pinned tree on the release files: **7 / 7 PASS** (`logs\provenance.txt`,
  `provenance.json`).
- `_build.json`: commit `8a31a62c1155…`, `clean: true`, `dirty_paths: []`, src digest `e55630ab…` (117 files).
- **PYZ comparison**: `StatExplore.exe` (`f16a48c8…`) PYZ code objects versus a CPython 3.11.1 compile of the `8a31a62`
  source: **115 statexplore modules, 0 differ, 0 missing** (`logs\pyzcmp.txt`). All 1,879 PYZ code objects
  (co_filename + string constants) and all CArchive entries decompressed: **0** identity hits.
- `git diff 8a31a62 0df3c50 -- src packaging pyproject.toml r tools`: **empty**. Tests are also unchanged after
  `8a31a62` (only `qa/` and docs).

## 5. Evidence numbers vs raw logs

- `full_8a31a62_g1..8.xml`: **2222 nodes = 1981 passed + 241 skipped + 0 failed + 0 errors, 89 test modules** = the 89
  `tests/test_*.py`. Skips: 164 CoW, 70 no-op controls (10+10+9×5+5), 6 "mu only one-sample", 1 screenshot. These are
  the same classes as AUD22. The console summaries add up to 2222. Run 17:07:25–18:38:46, starting 5 s after the
  `8a31a62` commit. src and tests are identical at `0df3c50`, so the result applies to the tip.
- Acceptance kit (`kit_full_frozen.txt`): **185 PASS, 0 FAIL, 0 BLOCKED of 185**, 10 / 10 cases.
- Adapter suite (`adapter_suite_final.txt`, HEAD `5b05e47`): **Ran 273 tests … OK**, 0 skipped.
- A4 (`bench_re\a2`, `bench_re\a3`): Pearson 0.059 / **0.056** s, one-way ANOVA 2.454 / **2.720** s, Welch 0.360 /
  **0.483** s. These equal the evidence report (provenance remark AUD23-05).
- Frozen self-test `selftest_frozen_8a31a62.txt`: OK.

## 6. Findings

### AUD23-01 (P3, new; introduced by `8a31a62`): the redaction broke 23 historical JUnit XML files and one hash manifest
The placeholder `hostname="<computer>"` (and `<user>` inside some XML text) is not well-formed XML, because `<` is not
allowed in an attribute value. **23 JUnit files that parsed before `8a31a62` no longer parse**: v1.3.5 ×3, v1.3.6 ×6,
v1.4.0-alpha.1 ×4, v1.4.0-alpha.2 ×10. Replacing the placeholder makes each parse again, so the placeholder is the only
cause (`logs\xml_tree.txt`). The 3 v1.3.4 XMLs were already malformed before (pre-existing). The alpha.3 evidence uses
`REDACTED-COMPUTER` and is valid: Evidence zip 32/32 XML parse.
In addition, `docs/v1.3.4/evidence/SHA256SUMS.txt` now **fails for 3 redacted files**. All 3 matched before `8a31a62`.
**Failure scenario:** an external reviewer runs `sha256sum -c` on the shipped v1.3.4 evidence and sees 3 FAILED. Or a
reviewer re-runs the historical `make_register.py <junit.xml>` (v1.3.5 … alpha.2; they use `ET.parse`) on the shipped
evidence and gets a `ParseError`. The historical evidence in the source zip is therefore neither hash-verifiable nor
machine-reproducible. **Fix:** use an XML-safe placeholder (`REDACTED-COMPUTER`, as alpha.3 does). Re-issue the v1.3.4
SHA256SUMS with the redacted hashes and a note, or keep the original hashes and state that the files were redacted.
No product impact.

### AUD23-02 (P3): `privacy_check` has false passes (guard weaker than "fails the build")
`packaging/build.py:91-104` compares raw file bytes against `<computer>`, `Users\<name>`, `Users/<name>`,
`<computer>\<name>` and the profile path, in UTF-8 and UTF-16-LE. Probe (`probe\priv_probe.py`, synthetic identity,
`logs\priv_probe.txt`) — **not detected**: a JSON- or R-escaped path (`C:\\Users\\<name>\\…`, the form JSON writes);
identity inside a zip member, a gzip (`.rds`), or a zlib stream (PYZ / CArchive); UTF-16-BE. **Detected**: plain,
UTF-16-LE at any alignment, UNC, xz. Also, `python packaging/build.py --release-only` re-zips `dist` and builds the
installer without running the check. **Failure scenario:** a future dependency or build step writes the build path
into a JSON file (e.g. a lock or manifest written with `json.dumps`) or into a compressed `.rds` / PYZ. The build passes
and the release ships the profile path or computer name. **Current build is clean**, verified independently:
portable, source, kits and Evidence, recursing into nested zips (10,306 / 4,648 / 26 / 329 / 4,689 files incl.
members); JSON-escaped patterns; all PYZ / CArchive entries; and **49,441 decompressed blobs from 1,585
`.rds` / `.rdb` / `.rda` / `.gz` files** of `rlib\` and `R\` (10 undecodable). All: 0 computer-name hits, 0 profile-path
hits (`logs\scan_*.txt`). **Fix:** add the doubled-backslash variants; scan decompressed zip / gzip / PYZ members (or
scan the zip that is actually shipped); run the check in `--release-only`; or narrow the claim in the register.

### AUD23-03 (P3): residual test gaps of the AUD22 corrections
(a) Mutant B1 ("unavailable" may keep `ci_low`) survives `test_alpha3_audit22`, `test_alpha3_ata_x14_fixes`,
`test_alpha3_audit2_3` and `test_w1_04_robust_boot`. The "unavailable needs neither limit" rule is tested only for
`ci_high`. (b) Mutant P3 (an invalid `cond_max` falls back to 1e8 instead of failing closed) survives, because no test
asserts the "stored band-withholding threshold … is not one this program uses" problem. (c) The docstring of
`test_aud22_01_a_tampered_threshold_cannot_excuse_a_missing_band` says it is red for 0 and 1e9 too; on `07d7365` those
two pass (only 1.0, 1e-300, True, −1e10 are red; the evidence report states this correctly). Behaviour at the tip is
correct in all three cases. **Failure scenario:** a later refactor drops either half of the rule and the suite stays
green. **Fix:** one negative test with `status="unavailable", ci_low=x, ci_high=None`; assert the fail-closed message;
correct the docstring.

### AUD23-04 (P3, residual of AUD22-06): Windows user-profile paths remain in the source tree / source zip
The computer name is gone everywhere. `C:\Users\<user>\AppData\Local\Temp\…` and `C:/Users/<user>/…` still occur in
(i) 23 members of `docs/v1.3.6/acceptance/StatExplore_v1.3.6_Acceptance_Results_20261128_033106.zip`
(`logs/*.log` "cwd:" lines, `artifacts/55|56/oracle/*.R`), and (ii) `tests/fixtures/v1_0_project.sxp` (embedded source
path, generated R code, ggsave paths; it is a test fixture, so redacting it changes fixture bytes). The same 24 are in
`statexplore-1.4.0-alpha.3-source.zip`. The portable, installer payload, kits and Evidence contain none. The e-mail
appears only as the GitHub account in URLs (README, `.iss` publisher URL), which is intended. Also note: the accepted
alpha.2 portable (`b81784d2…`, a trust anchor that the ATA kit requires) still contains `R/unins000.dat` with the
builder's identity. **Fix / decision:** owner to accept as first-name-only exposure, or redact the nested v1.3.6 zip
(evidence-only) and regenerate the fixture under a neutral path.

### AUD23-05 (P3, evidence provenance): the "alpha.3 now (8a31a62)" A4 column was measured on the working tree before the commit
`bench_re_a3` (PYTHONPATH `E:\sx_a3_qual\src`) wrote its JSON at 17:07:09. The correction commit `6fb288e` is 17:07:19
and the build commit `8a31a62` 17:07:20. The measurement was of uncommitted source, not of the 8a31a62 build or a
pinned tree, and the JSON does not record a commit or digest. src is identical at `6fb288e` and `8a31a62`, so the
numbers very probably apply, but the logs cannot prove it. **Fix:** relabel the column "working tree immediately before
6fb288e (src = 8a31a62)", or re-measure from the pinned tree / frozen build.

## 7. Register rows — disposition

**CLOSED by this audit:**
- **AUD21-04**: every AUD22 survivor is now killed; developer M2–M6 logs, plus my B2 / B3 / X1 kills.
- **AUD22-01**: red / green; P1 and P2 killed.
- **AUD22-02**: identical output (600-case property run plus the developer test); A4 regression gone.
- **AUD22-03**: rule correct and no legitimate record rejected; minor test gap carried as AUD23-03.
- **AUD22-04**: note accurate.
- **AUD22-05**: kit = final qa tree.
- **AUD22-06**: product clean; side effects and residuals carried as AUD23-01, -02, -04.
- **QUAL-04**: sound and minimal; payload diff exactly the two files; legacy replay OK; pilot archive STRICT
  CONSISTENT; tamper rejected. Confirmation recommended in the owner's ratification list together with F-04.

**New:** AUD23-01 … AUD23-05 (all P3). **Unchanged owner decisions:** AUD10-06 (P2 acceptance gate, not a pre-release
blocker), AUD10-07, AUD19-04, OWNER-DQ-01 / -02, F-04, AUD21-02.

## 8. Limits

No full-suite rerun: the developer logs were verified by parsing. No full adapter-suite rerun (19 min): I ran
`test_x143` / `test_x144` and the reviewer replay. The Inno payload could not be unpacked (7-Zip 19); the installer
was judged from the `.iss` (DistDir only) and the build order. R tests ran against the release portable's `rlib`
because the shared library was emptied (see the incident above). No GUI / clean-machine run.
