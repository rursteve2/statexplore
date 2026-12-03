# ALPHA3-AUD22 — final cumulative independent audit of StatExplore 1.4.0-alpha.3

Target: `a3/qual` tip `07d7365` (build commit `fc01c93`, base `dev/alpha3` `0672759`). Pinned read-only worktree
`E:\sx_a3_aud22` (detached at `07d7365`, `git status` clean at the end). No branch, tag, push or publication was made.
All auditor output is in `E:\sx_a3_work\audit22\` (logs in `logs\`, mutant definitions `m1..m5.json`, results
`m*_out.json` / `m*_progress.txt`, probes `test_aud22_probe.py`, oracles `oracle.py`, `gam.py`, `rt\`, profiling `prof*.txt`).

## Overall verdict

**GO-with-fixes** for publishing 1.4.0-alpha.3 as a **pre-release for external review**. No P0, P1 or P2 defect was found.
Six new P3 findings (AUD22-01 … AUD22-06), none of which produces a wrong statistical number in normal use.
AUD10-06 (eta² CI display, P2, OPEN_OWNER_DECISION) does **not** block a pre-release: no wrong value is shown, the interval
is typed unavailable with a reason, and the release notes list it as an open owner decision. It **does** remain a gate
item for acceptance (W0 §5: zero unresolved P0–P2), together with the owner ratification of F-04.

| Area | Verdict |
|---|---|
| Release integrity (SHA256SUMS, provenance, frozen bytecode = source, post-build commits) | **PASS** |
| Evidence numbers vs raw logs (2189 / 1948 / 241 / 0, skip classes) | **PASS** |
| Evidence redaction | **PASS** for the evidence package; P3 pre-existing leak in the portable (AUD22-06) |
| Pending corrections (AUD8, AUD18, AUD20, AUD21, QUAL, remainders) | Closed except AUD21-04 (PARTIAL, AUD22-03); residual AUD22-01 on AUD20-01 |
| F-04 / ATA-CONTRACT-1.4.3 derivation | **Independent of the application, reproduced exactly; not a weakening of the accepted baseline** |
| Statistical spot checks (13 analyses, ~45 quantities, independent oracles) | **PASS** (all within declared precision) |
| A4 performance | Cause found: one O(n) Python loop (AUD22-02, P3); not a correctness defect |

## 1. Release integrity

- `SHA256SUMS-1.4.0-alpha.3.txt`: all 6 artifacts re-hashed, all match.
- Source zip: extracted and `diff -r` against `git archive fc01c93`: **identical** (0 differences).
- `tools/sx_provenance.py` (run from the pinned tree against the release files, `--repo E:\sx_a3_aud22`): **7 / 7 PASS**,
  OVERALL PASS (`provenance.txt`, `provenance.json`). Independent recomputation of the src digest from the git tree:
  `4e564dd5…6fbc`, 117 files = the `_build.json` value.
- Stronger than the digest check: I extracted `PYZ.pyz` from the delivered `StatExplore.exe` (PyInstaller reader) and
  compared every `statexplore.*` code object (bytecode, constants, names, recursively) with a CPython 3.11.1 compile of
  the `fc01c93` source: **115 modules compared, 0 differ, 0 missing** (`pyzcmp.py`). The frozen program is the source.
- `StatExplore.exe` in the portable = `c123a9ca…` = build-dir exe; `E:\sx_a3_qbuild\dist\release\` Setup.exe and portable
  hashes equal the release copies; Setup.exe was produced by the same `build.py` run from the same `dist` (build log).
  The Inno payload could not be unpacked here (7-Zip 19 cannot open it) — installer contents not independently verified.
- `git diff fc01c93 07d7365` touches no `src/`, `packaging/`, `pyproject.toml`, `r/` or `tools/`; only `qa/ata_adapter`
  (spec + 3 test files), README and docs.
- ATA Pilot Kit: frozen controller bundles all 1.4.x contract / x14 reference files (verified in the extracted kit).
  Its `adapter_source/` equals `0b9b38f`, not the tip (see AUD22-05).

## 2. Evidence vs raw logs

- Parsed all 8 JUnit XMLs in `E:\sx_a3_work\qual\logs`: **2189 nodes = 1948 passed + 241 skipped + 0 failed + 0 errors**.
  The evidence copies differ from the raw logs only by the hostname redaction (`hostname="<computer>"`).
- Skips by message: 164 "pandas >= 3: copy-on-write is always on" (cow-off parametrisation, pandas 3.1.1 cannot disable
  CoW); 70 "… does not change a writeable frame here (no-op control)" (10+10+9×5+5; the control is vacuous under CoW, so
  the protected-frame assertion is not meaningful — correctly skipped, not counted as pass); 6 "mu exists only for the
  one-sample test" (non-applicable parametrisations); 1 screenshot evidence test. **No skip hides a required functional
  check.**
- Adapter suite at `6ddc453` (`adapter_suite3.txt`): 268 tests OK, 0 skipped (env file shows the current-archive pins set).
- I re-ran the reviewer from the pinned tree on the evidence archive `…2d949e28.zip` (hash `764030f6…` matches the report):
  exit 2, **STRICT_REPLAY CONSISTENT, 22 CONTRACT_PASS, 2 REFUSAL_PASS, A3 22 GUI_PASS, anchors 55/55** (`rv\orig.txt`).
  A copy with one observed value ×(1+1e-7) in `ATA-111/contract_checks.json` is rejected (`tampered artifact`, exit 1).
- Redaction: recursive scan (incl. nested zips, UTF-8 and UTF-16) of Evidence, ATA-Pilot-Kit and Acceptance-Kit zips for the
  user name, e-mail and computer name: **0 hits**. See AUD22-06 for the portable / source zip.

## 3. Pending register rows — red / green and mutants

Red runs use the TIP tests against the pre-fix `src` (`pre_<commit>\`); mutants are applied to a copy of the tip `src`
(`mut.py`); "killed" was checked to be an assertion failure, not an infrastructure error.

| Row | Red on pre-fix | Green on tip | Mutants (killed / run) | Decision |
|---|---|---|---|---|
| AUD20-01 (WALD_COND_MAX 1e10, cond_max per fit) | `ea74df6`: 6 of 9 fail (`logs\red_aud20.txt`) | 70 / 70 (AUD18 + AUD20 + x14 fixes) | 7 / 7: R threshold 1e8, stored cond_max ≠ R's, fallback 1e10, fit_max ignored, drawn margin ×10, withheld margin ×0.1, rounding ops | **CLOSE**; residual **AUD22-01** (new P3) |
| AUD20-02 (held-at rounding) | same run | — | max/min swap, slack 1e-3, strict `<` all killed | **CLOSE**. Property sweep vs fresh R `format(signif(v,4))`, 200 035 values incl. decade/tie boundaries: 0 correct texts rejected; the only "wrong" text accepted is the binary-tie case 2.0005 → "2.000" (intended, both tie roundings accepted) |
| AUD20-03 (12 survivors) | same run | — | covered by the 7 above | **CLOSE** |
| AUD18-01 / AUD18-02 | `af23913`: 5 of 10 fail | green | 2 / 2 (0.7 read as 0.8 layout; unknown schema read as current) | **CLOSE** |
| AUD8-01 / 02 / 03 / 04 | `7b28de4`: 11 of 19 fail (= ledger) | green | 9 / 10: M03 cache (filter-swap test fails, real R), ω token, η2 normalisation, χ² synonym, "partial" synonym, live-copy adoption, start-up notice, own-session exclusion, live-copy deletion; survivor: `pid != os.getpid()` removed (near-equivalent: own session already excluded) | **CLOSE** |
| AUD5-08 / AUD6-08 / AUD7-04 remainders | via AUD8-04 | — | M03 and the search / recovery mutants killed | **CLOSE** |
| AUD21-01 (fail-closed wrapper) | `a893f9b`: 4 tests fail + 2 errors | green | `typed_record` wrapper removed: killed; **`verify_stored` wrapper removed: SURVIVES all 7 typed-record test files** | **CLOSE** (behaviour verified by probe: `verify_stored` defect → `TypedRecordDefect`, `resolve()` refuses cleanly); test gap → **AUD22-03** |
| AUD21-03 (claimed check files) | integrator red | `test_x14.ArchiveControls.test_claimed_check_files_are_compared` OK | reviewer mutant not runnable (controller self-digest rejects modified reviewer code) | **CLOSE** |
| AUD21-04 (C13/C14 negative tests) | tests are mutant-killers | green | **4 / 9 killed** (SE-root, seed, len(draws), ok-without-limit); survivors: `draws_failed != 0`, status-set check, BCa-parameter/interval agreement, and each of the redundant `ok != requested` / `requested != request` | **NOT CLOSED — PARTIAL** (AUD22-03) |
| AUD21-05 (1.4.2 binding) | — | adapter suite OK | superseded for GLM by 1.4.3 | **CLOSE** |
| QUAL-01 (adapter 0.4.4 version per mode) | — | `test_x144` OK | 2 / 2 (always baseline; baseline-mode clause removed) | **CLOSE** |
| QUAL-02 (frozen controller spec) | `test_x144` red with the `fc01c93` spec | green | — (static test; frozen kit contents verified directly) | **CLOSE** |
| QUAL-03 (per-archive pins) | integrator log | 268 OK | diff reviewed: no assertion relaxed; `as13()` makes the relabelled copy reach the targeted check, assertions stay message-specific | **CLOSE** (kit staleness → AUD22-05) |
| F-04 / ATA-CONTRACT-1.4.3 | — | — | `test_x143` mutants per report | **Derivation verified** (below); stays ACCEPTED_DECISION pending **owner** ratification |

**F-04 / 1.4.3 derivation.** I re-ran `derive_x143_glm_tolerance.R` with fresh Rscript 4.6.2 on the SX003 fixture: the
135-key spread is **identical** (max relative difference 0) to `x143_glm_declared_spread.csv`. The script uses no
application code or output. All 30 `GLM_DECL` rows of `ATA_X143_glm_expected.csv` have `rel_tol` = exactly 10 × the
measured spread and `abs_tol` 0; no non-`GLM_DECL` row and no expected value differs from 1.4.2. Relative to the accepted
baseline (PF009 archive tolerances, which still bind every key) nothing is relaxed; relative to 1.4.2 (introduced in this
same alpha) 30 keys widen after the application was seen to fail 12 of them. The widening is principled (derived from
the declared control, independent of app output; the app uses ≤ 10 % of any bound), so I do not classify it as a
weakened tolerance under W0 §5, but it is an integrator decision and should be ratified by the owner before acceptance.
My own oracle agrees with the mechanism: Poisson-with-offset SE differ from a statsmodels IRLS fit to 1e-14 by 1.2e-7
relative (p up to 8.8e-6 relative at p ≈ 2e-21) while B agree to 2e-13 — R's SE use the working weights of the
previous iterate; Gamma (log) coefficients lie 1e-8 … 3.3e-7 relative from my own score root (`gam.py`).

## 4. Statistical spot checks (independent oracles, n = 300 synthetic, seed 777; `spot_run.py`, `oracle.py`, `oracle_out*.txt`)

Run on the tip source with real R; compared with SciPy 1.17 / statsmodels and own formulas (never app output):

| Analysis | Quantities | Max relative difference |
|---|---|---|
| Poisson GLM with exposure offset | B, rate-ratio CI, deviance, logLik, AIC, Pearson χ², LR term test | ≤ 2e-8 (SE 1.2e-7, see F-04) |
| Gamma GLM (log, Pearson dispersion) | B, SE, t-based p | 3.3e-7 / 2.5e-10 / 3.3e-6 (declared control) |
| HC3 robust regression | robust SE, t-p, CI, level contrast SE | ≤ 1.1e-13 |
| Mann–Whitney | U, asymptotic p (no cc, tie-corrected), rank-biserial | ≤ 3e-16 |
| Kruskal–Wallis | H, p, ε² | ≤ 5e-14 |
| TOST (Welch) | p_TOST, both one-sided p, 90 % CI | ≤ 1.1e-14 |
| Exact binomial | p, Clopper–Pearson CI | ≤ 6e-15 |
| Welch / Student t, Cohen's d noncentral-t CI | t, df, p, d, CI (own nct inversion) | ≤ 1e-13 |
| One-way ANOVA | F, η², ω² | ≤ 3e-15 |
| Welch ANOVA + pairwise Welch + Holm; Welch η² lower bound (noncentral F) | F, df2, p, p_adj, η², CI low | ≤ 8e-8 |

All within the declared precision. Bootstrap (boot_mean B = 2000) was run (status OK, settings recorded) but not
re-derived draw-by-draw.

## 5. A4 performance

Profiled warm runs (`prof.py`, cProfile, same data generator as `tools/sx_bench140a3.py`):

- **Cause of the common 100k-row slowdown: `core/missing.py:95`** (B-04 sample flow, new in alpha.3, commit `dac1420`):
  `"row_positions": [int(i) + 1 for i in range(len(keep)) if keep.iloc[i]]` does one pandas `.iloc` scalar access per
  row. Unprofiled: **0.27–0.30 s per analysis at 100k rows** (`sf.py`); `(np.flatnonzero(keep.to_numpy()) + 1).tolist()`
  gives the identical list in 0.001 s. It runs after every ordinary analysis. It accounts for the whole Pearson
  regression (+0.30 s; alpha.2 python-side 0.017 s vs alpha.3 1.37 s under profiler) and ~0.3 s of the Welch ANOVA and
  one-way ANOVA deltas. → **AUD22-02 (P3)**.
- Welch ANOVA: the remainder is the new pairwise Welch family (W1.02 C06), expected work.
- One-way ANOVA: besides the sample flow, the warm R call was 0.70 s (alpha.2) vs 1.04 s (alpha.3) in a single profiled
  run (B-07 plot payload computed in the same R run); the bench additionally includes cold package loading. Not fully
  attributed inside R; not a defect at this size.
- Regression n = 500 (+0.41 s): warm runs are 0.491 s (alpha.2) vs 0.536 s (alpha.3); the bench delta is a first-call
  (cold package load) effect, not steady state. Not a defect.
- Observation (inherited, not a regression): `lm` at 100k rows takes ~59 s in both versions.

## 6. Findings

### AUD22-01 (P3) — the plot verifier trusts the stored per-fit threshold `cond_max` without bound
`analysis/plots.py:662` `fit_max = float(pd_.get("cond_max") or 1e8)`; a null band row is accepted as "withheld" when
`a > fit_max·(1−1e-3)·var`. `cond_max` is a free value in the stored plot data (written by R as the constant 1e10).
**Failure scenario:** a damaged or edited project whose longitudinal plot data has every `lo`/`hi` nulled and `cond_max`
set to 1 (or 1e-300) — on a perfectly conditioned design — verifies with **no problem**, and the verification report
states the false claim "the absence of the interval band at 100 of 100 grid rows (its Wald variance is too
ill-conditioned …)". With `cond_max` 1e10 or 1e8 the same tamper is flagged. Evidence: `test_aud22_probe.py::
test_probe_cond_max_tamper`, `logs\probe1.txt`. **Fix:** accept only the thresholds a version actually used
(`{1e8, WALD_COND_MAX}`) or clamp `fit_max >= 1e8`; add the tamper as a test. Tamper-only, hence P3.

### AUD22-02 (P3) — O(n) Python loop in the sample flow after every analysis
See §5. Fix with `np.flatnonzero` (output identical, verified on 100k rows); then re-measure A4.

### AUD22-03 (P3) — test strength of the AUD21-01 / AUD21-04 corrections
- Removing `@_defects_fail_closed` from `verify_stored` (`core/typed_result.py:401`) survives
  `test_alpha3_ata_x14_fixes, test_w1_04_robust_boot, test_w1_01_contracts, test_alpha3_audit1, _audit16, _audit18,
  test_w1_02_typed_more`. Without it, any non-typed exception while verifying a stored record escapes `resolve()` and
  aborts the whole export (`export/exporters.py:469` catches only `TypedResultError`). Behaviour at the tip is correct
  (probe: `TypedRecordDefect`, `resolve()` returns "stored typed record refused … (program defect)").
- `_boot` (`core/typed_adapters.py:1157-1169`): surviving mutants — `draws_failed != 0` removed; the status-set check
  removed (an interval with status e.g. "maybe" and no limits would be typed); the BCa-parameters/BCa-interval agreement
  removed; `ok != requested` and `requested != boot_draws` each individually (the test edits only one field). Also note
  that the ok/limits rule checks `ci_low` only — `status "ok"` with `ci_low` set and `ci_high` missing is typed.
**Fix:** a verify_stored defect test (e.g. monkeypatch `schema_projections`), and negative tests for failed draws,
unknown status without limits, BCa table/interval disagreement, consistent change of requested+successful draws;
require both limits for "ok".

### AUD22-04 (P3, pre-existing since alpha.2) — Welch ANOVA η² interval displayed as [low, 1] without its sides
The "Effect size" table of `anova_welch` shows e.g. `0.0606 [0.0064, 1]` with note "eta^2 from Welch F is an
approximation." The typed record marks it "one-sided (greater): upper bound fixed at 1", but the displayed table / note
carry no level or sides, so a reader takes it for a two-sided 95 % CI. (I verified the lower bound: one-sided 95 %
noncentral-F inversion, 8e-8 relative.) Should be decided together with AUD10-06.

### AUD22-05 (P3) — the ATA Pilot Kit was not rebuilt after `6ddc453`
`adapter_source/` in the kit equals `0b9b38f`: its `tests/test_xver.py` and `tests/test_process_records.py` are the
pre-QUAL-03 versions, which fail 28 tests + 1 error against a current archive (as recorded in `adapter_suite.txt`). The
frozen controller and its digest are unaffected (tests are not part of the run). An external reviewer running the
shipped adapter tests would see failures. **Fix:** rebuild the kit from the tip or state in the kit README / evidence
that `adapter_source` is `0b9b38f` and the tests are superseded.

### AUD22-06 (P3, pre-existing, privacy) — builder identity in the portable and source zips
`StatExplore/R/unins000.dat` (the R installer's uninstall log, bundled with `R/unins000.exe`) contains the builder's
Windows user name and computer name (UTF-16). The source zip contains older evidence (`docs/v1.3.4`, `docs/v1.3.5` JUnit
and logs) with the computer name and user path. The alpha.3 evidence package itself is clean. **Fix:** exclude
`R/unins000.*` from the bundle (they serve no purpose in a portable R); optionally redact historical docs.

## 7. Register rows — explicit disposition

**CLOSED by this audit:** AUD5-08 (remainder), AUD6-08 (remainder), AUD7-04 (remainder), AUD8-01, AUD8-02, AUD8-03,
AUD8-04, AUD18-01, AUD18-02, AUD20-01 (residual AUD22-01 opened), AUD20-02, AUD20-03, AUD21-01 (test gap AUD22-03),
AUD21-03, AUD21-05, QUAL-01, QUAL-02, QUAL-03.

**NOT closed:** AUD21-04 (PARTIAL: 5 of 9 auditor mutants survive, AUD22-03).

**Unchanged owner decisions:** AUD10-06 (P2 gate for acceptance, not for pre-release), AUD10-07, AUD19-04, OWNER-DQ-01,
OWNER-DQ-02; F-04 and AUD21-02 (ACCEPTED_DECISION by integrator — F-04 derivation verified here, owner ratification
recommended).

**New:** AUD22-01 … AUD22-06, all P3.

## 8. Limits of this audit

Full suite not re-run (developer's 1948/241/0 verified from the logs). No GUI/physical-display run, no installer
unpack, no clean-machine test. Bootstrap draws and the ANOVA R-side delta not re-derived. AUD21-03 reviewer mutants
infeasible (controller self-digest). Mutants were hand-written: 33 distinct application mutants (`m1`, `m2`, `m4`, `m5`; `m3` re-runs the 6 AUD21
survivors against 7 test files) plus 3 adapter mutants (QUAL-01 ×2, AUD21-03).
