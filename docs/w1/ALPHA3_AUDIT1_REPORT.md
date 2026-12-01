# Alpha.3 independent internal audit 1: W0-D12..D14 corrections and W1 audit-1 dispositions

Auditor role: independent internal auditor (not the implementer). I made no edits to the repository, the branch or the
developer checkout. Target: `dev/alpha3` @ `c195134` (pinned read-only at `E:\sx_a3_aud1`). Baseline for reproducing
old behaviour: `336489d` at `E:\sx_a3_base`. Python: the repo `.venv` (SciPy 1.17.1, numpy 2.4.6, pandas 3.0.x).
R 4.6.2 with the pinned library (effectsize 1.0.3).

All probe scripts and their raw outputs are in `E:\sx_a3_work\audit1\`. The launchers are `py.bat` (pinned checkout),
`py_base.bat` (baseline 336489d), `py_mut.bat` (mutation copy under `E:\sx_tmp\mut`, used only for test-quality checks)
and `R.bat` (Rscript with the pinned library). Each `X.py` writes `X.out`, or `X_new.out` / `X_base.out` when it ran on
both trees.

## Scope and method

* **D12.** I probed the worker input through the real `RSession.run` (`d12_worker.py`, `d12_xlsx.py`, `d12_sav.py`). I
  replayed runnable and code-only bundles in a fresh `Rscript --vanilla` against SciPy (`d12_bundle.py`). I read every
  bundle data file with pandas, R's default `read.csv` and StatExplore's `import_file`. I compared worker-input bytes
  between the baseline and the new code for 9 dataset shapes (`d12_bytes.py`). I ran the R-console import using the
  console worker's own `write.csv` call verbatim (`d12_console.R` + `d12_console.py`).
* **D13.** I tested `validate` / `_finite_number` with numpy scalars, Fraction, Decimal, bool, None, pd.NA, complex,
  arrays, subnormal and overflow values, and int options (`d13_probe.py`). I sent extreme finite values through R
  (`d13_extreme.py`, new and base). I reviewed every caller that can reach a builder: GUI builder / EDA, discovery
  detail, AMD transfer, `ata_pilot`, `ata_gui`, acceptance cases and `__main__` self-test. `run_analysis` is the only
  route to `spec.build`.
* **D14.** I used my own oracle, `d14_oracle.py`. Oracle B is an independent CDF that integrates over the **normal**
  variable: P(T<=t; ncp) = Phi(-ncp) + ∫_{z>-ncp} phi(z)·chi2.sf(df(z+ncp)²/t², df) dz. The app integrates over the
  chi-square variable instead. I inverted it with Brent's method and cross-checked against oracle A (SciPy `nct.cdf`,
  Boost) wherever Boost returns a value. I ran the app's `sx_nct_ci` R code verbatim over 192 + 35 + 21 + 145 (t, df,
  conf) points (`d14_grid*.R/csv`) and ran 36 complete in-app analyses (`d14_app.py`). I checked effectsize 1.0.3's
  source for estimator, standardizer, df, `hn` and J (`es_src.out`), and checked ATA-001 against SUP1 (`ata001.py`).
* **Audit-1 corrections.** I made tamper and edit attempts on stored typed records and checked what an export then
  writes. I also checked the console import's effect on typed records and the round trip of a corrupt cell
  (`aud_typed.py`), and reviewed the code of every W1-AUD-06 surface.
* **Tests.** I ran both new test files (`tests_run.out`: 47 passed). I ran three mutants (M1–M3) against them (`mut_M*`).

## Findings

| ID | Sev | Location | Finding | Reproduction (probe → output) | Expected (independent oracle) |
|---|---|---|---|---|---|
| AUD-A3-01 | **P2** | `analysis/builders.py:123` (`_independent`, Student branch) | **Student t-test with a group of ONE observation: Cohen's d, Hedges' g and both CIs are silently NA. The status stays `ok` and no message is given.** `(sx_n1 - 1) * sx_v1` is `0 * NA = NA` in R (`var()` of one value is NA), so the pooled SD is NA. effectsize computed the pooled SD from sums of squares and returned numbers. This is a regression: the claim of the "same standardizer as effectsize" does not hold here. The design is admissible (n = 1 + 3 ≥ 3, two levels). The typed record carries `None` effects with status `ok`. | `d14_n1.py` → `d14_n1_new.out`: `Effect size [["Cohen's d", None, None, None, ...` status ok; `d14_n1_base.out` (effectsize): d = 1.456985592771548, CI −1.27861, 3.96522 | Pooled SD = sqrt(SS₁+SS₂ / (n−2)): d = 1.45698559277155, CI (−1.27861261045508, 3.96522218484133); g = 0.822016094820861, CI (−0.721379916211563, 2.23713705313996) (`d14_app.out`, last case) |
| AUD-A3-02 | **P2** | `analysis/builders.py:47-63` (`_NCT_R`: `sx_pnct` integrate / `sx_nct_ci` uniroot), `:73` | **Above roughly \|t\| ≈ 1e8 (df ≥ 99), or ≈ 1e10 (df 1–9), the exact CDF's `integrate()` throws. The WHOLE C01/C02/C03 analysis then becomes `failed` ("R error: roundoff error was detected"), so t, p and the mean CI are lost too.** The baseline (effectsize) returned the full result. Realistic trigger: a precise measurement far from the test value. Example: 1000 air-pressure readings, 101325 Pa ± 0.01, default mu = 0. Above \|t\| ≈ 1.3e154, `w <- 8*sqrt(1+t^2/(2df))` overflows ("invalid 'xmin' value"). The paired d_z has had the same code since W0-Q01 (accepted), so C04 also fails there. Below the threshold the bounds are accurate (≤ 4e-14 relative). | `d14_huge_t.py` → `d14_huge_t_new.out`: one-sample sd = 0.01 / 0.001 `status=failed ... roundoff error was detected`; Student / Welch sd = 1e-7 `failed`. `d14_huge_t_base.out`: all `ok`, t = 3.22e8 / 3.22e9 / −1.59e8. Grid `d14_ext3_R.csv`: first failure df = 1e4 at t = 1e8, df = 99 at t = 1.78e8, df = 2 at t = 3.16e10. `d14_ext2_R.csv`: t = 1e12–1e17 all error, 1e155 "invalid 'xmin'". | The t-test result must survive. For example, catch the effect-size failure and report the d/g CI as NA with a message. Or use the asymptotic ncp interval t ± z·sqrt(1+t²/(2df)) where the quadrature cannot resolve it. That interval is correct to <1e-6 relative at these t (oracle B agrees to 2.5e-9 at t = 1e4, df = 1e6). |
| AUD-A3-03 | **P2** | `core/typed_result.py:313-338` (`verify_stored` returns the stored record), `:345-350` (`_METADATA`); `export/exporters.py:463` | **The W1-AUD-03 correction stops comparing registry "metadata" but still returns and exports the stored copy of it. Status and method claims in a stored record are therefore neither verified nor refreshed.** An edited record for C03 (Welch d/g interval, genuinely `proposed`) relabelled `verified_supported`, with method text "independently verified exact CI" and `limitations: []`, passes `verify_stored` and is written verbatim to `typed_results.json`. So does a record with the CI `status` key deleted. The same path would keep a stale status after a future registry demotion, for example an interval found defective. The ledger presents these fields as "may change". In fact they are the gating claims consumers read. | `aud_typed.py` → `aud_typed.out`: `ACCEPTED by verify_stored` (×4), then `exported typed record: feature_status verified_supported \| ci status verified_supported \| ci method independently verified exact CI \| limitations []` | Either compare these fields, or emit them fresh from the current registry (overlay registry descriptions on the verified stored facts). Never pass a stored status claim through unverified. |
| AUD-A3-04 | **P2** | `r/console_worker.R:119` (`write.csv(..., na = "")`) → `core/console_import.py:54` (`pd.read_csv`, default `skip_blank_lines=True`) | **W0-D12 class, adjacent path, not corrected: the R Console "Import resulting dataset" of a ONE-column `my_data` drops every missing row.** R writes NA as a bare empty line. pandas skips it. A text `""` survives because R quotes it. The diff dialog shows "Rows: 5 → 3" as if the user's code had removed rows, although `my_data` still has 5 rows. `meta["rows"]` (5) is available but not checked. This is unchanged since the baseline (files identical). The owner's D12 title is "single-column dataset import and missing-value row preservation". | `d12_console.R` (console write code verbatim) + `d12_console.py` → `d12_console.out`: `num R my_data rows = 5 \| imported rows = 3`; `chr ... rows = 5 \| imported rows = 4` | 5 rows (2 NA numeric; 1–2 NA text). Fix: `skip_blank_lines=False` for a one-column file and/or a check that `len(raw) == meta["rows"]`. |
| AUD-A3-05 | P3 | `core/console_import.py:146` (`apply_import`) | The console import carries `results`, `artifacts`, `models` and `searches` into the new project but not `typed`. Every at-fit typed record is lost and its results degrade to "migrated" records. Numbers are unchanged. Pre-existing in W1 provisional, not touched by c195134. | `aud_typed.out`: `typed records before 1 after 0 \| how after: migrated` | Records carried over (they still verify: same results, same content). |
| AUD-A3-06 | P3 | `core/project.py:157` | W1-AUD-07 disposition: "written back unchanged". The record cell is unchanged, but the `schema` column of an unreadable row is rewritten from `sx-typed-result/0.4-provisional` to `""`. The test checks only the record column. | `aud_typed.out`: `schema column before: ('sx-typed-result/0.4-provisional',)` → `after reopen+save: schema, record = ('', '{"schema": broken')` | Schema column also kept (store it in `UnreadableRecord`). |
| AUD-A3-07 | P3 | `analysis/framework.py:214-230` | D13 residual. Non-finite values are refused, but a finite `mu` near the double range still yields the symptom D13 named. `mu = 1.797e308` / `−1e308` gives t = −Inf (shown as missing), p = 0, missing mean CI and d CI, status `ok`, and the typed record is refused ("confidence bound low missing"). `mu = 1e300` fails with an opaque R error. This is identical on the baseline, so it is not a regression. | `d13_extreme.py` → `d13_extreme.out` / `d13_extreme_base.out` | Refuse a test value whose t statistic overflows, or warn. At least do not report p = 0 with status `ok` and t missing. |
| AUD-A3-08 | P3 | `export/exporters.py:402` (manifest `data.columns`), README text | Code-only bundle of a one-column-with-NA analysis: the script requires `sx_row` (and `sx_split` with a holdout), but the manifest lists `columns: ['v001']` and the README asks for "the analysis-columns file". The SHA-256 check prevents a wrong run, so this is documentation only. | `d12_bundle.out` case H: `sx_row in script=True ... manifest columns=['v001']` | List the helper columns in the manifest (or state that the exact exported file is required). |
| AUD-A3-09 | P3 | `tests/test_alpha3_d12_d14.py`, `tests/test_alpha3_audit1.py`, `tests/test_w1_01_contracts.py` | **Test gaps, shown by surviving mutants.** M1: dropping the `== ""` test in `csv_frame` (one-column DATETIME with NaT then loses its row in R: n = 2 of 3) passes all 30 D12–D14 tests. M2: removing the int whole-number rule passes all 47. M3: treating hypothesis and effect CI bounds as metadata in `_facts` passes all 80 W1 typed / contract tests (the only tamper tests edit an estimate). Further gaps: no test of a group of 1 (AUD-A3-01), \|t\| ≥ 1e8 (AUD-A3-02), conf ≠ 0.95, or n < 5 for D14; no test of int options or numpy scalars for D13. `test_d12_one_column_worker_input_keeps_every_row` takes its expected NA count and values from the application's own `ds.analysis_frame` (importer output), not from hand-written values. `test_aud03` asserts `verify_stored(...) is stored`, which encodes AUD-A3-03. | `mut_M1_tests.out` (30 passed) + `mut_M1_probe.out` (`R n=2 na=0` for 3 rows, 1 NaT); `mut_M2_tests.out` (47 passed); `mut_M3_tests.out` (80 passed, 6 skipped) | Each mutant should fail at least one test. |
| AUD-A3-10 | P3 | `export/exporters.py:706-716`; `gui/pages/eda.py:119-124` | W1-AUD-06 wording. When the registry withdraws `code`, the multi-result export still writes the exact script as `recorded_code_not_runnable.R`, and the Code dialog still offers Copy. Only the runnable bundle is gated. This is defensible (historical record), but the ledger says "code ... every surface". Also, operations are derived from the builders (`_surfaces`), so today no key can be withdrawn without code change. The gates are exercised only by tests that monkeypatch the registry. | Code reading | State in the ledger that `code` gates runnable bundles only, or gate the record and Copy too. |

## Verified correct

**D12 (worker input, bundles, bytes)**
* The worker input keeps every row, NA count and text value for these one-column cases:
  * numeric with NA;
  * text with `""`-escaped quotes, a bare `"`, `"x,y"`, a multi-line value containing a `"`-only line, UTF-8 and `''`;
  * all-NA;
  * text imported from XLSX with whitespace-only cells (the importer makes them NA);
  * a real DATETIME column with NaT (written as `""` and then given `sx_row`);
  * a column named `sx_row`, and a column named `sx_split` (the file header uses aliases `v001`, so there is no
    collision);
  * one column + holdout (2 columns, no `sx_row`; R sees the 8 train rows);
  * one source column + a derived variable;
  * filters `not_missing` / `is_missing`;
  * a SAV file with only user-missing codes (exported as NA, gets `sx_row`, R mean = 6).

  No helper column reaches `dat` (`cols=v001`). Evidence: `d12_worker.out`, `d12_xlsx.out`, `d12_sav.out`.
* Fresh-R bundle replays matched the SciPy t and p (rel 1e-9) and the n_used / n_excluded counts for these cases:
  * one-column dataset;
  * two columns pruned to one;
  * holdout pruned to `v001,sx_split`;
  * a filter on another column (2 columns kept);
  * a derived variable whose source is pruned to one column;
  * analysis column complete while another column has NA (no `sx_row`, file `v001\n...`);
  * a filter on the analysed column.

  pandas, R `read.csv` and `import_file` read all 12 rows of every bundle data file (`d12_bundle.out`).
* Byte identity: 2-column with NA, one-column numeric / text / quote-only / datetime without NA, and one column +
  holdout are byte-identical between the baseline and c195134. Only one-column files WITH an empty field changed, as the
  ledger discloses (`d12_bytes_*.out`).
* `_pseudonymize`: unaffected (an ID analysis needs at least 3 columns; with `sx_row` the file has 2 columns, read
  with `dtype=str`).
* The R console's own data load uses the same `export_data` / `data_load_script` pair, so it is consistent.

**D13 (numeric options)**
* Correctly refused: NaN, ±inf, 10**309, Decimal, bool / `np.bool_`, None, `pd.NA`, complex, 0-d and 1-d arrays, str.
* Correctly accepted and converted to float: np.float16/32/64, np.int32/64, np.uint8, `np.longdouble`, Fraction,
  5e-324, 1.797e308.
* Int options (seed, boot, nl_degree, max_*): 3, 3.0, np.int64, np.float64(3.0) and np.uint64 are accepted. 3.5, "3"
  and True are refused. Out-of-range values are refused by `min`/`max`.
* `2**53+1` is rounded, but it lies outside every int option's max, so this is unreachable.
* No existing caller passes a str or a fractional value to a numeric option (GUI QSpinBox / QDoubleSpinBox, discovery
  `s.conf`, `ata_pilot` / `ata_gui`, acceptance and `__main__` all use defaults or literals), so there is no regression.
* `run_analysis` is the only caller of `spec.build`.

**D14 (d / g intervals)**
* The app's `sx_nct_ci` agrees with oracle B to ≤ 6.7e-12 relative over:
  * t ∈ {0, 1e-6, 0.5, −3, 13, 37, 38, 40, 67, 100, 150, ±200, 1000, 1e4, ±1e6};
  * df ∈ {1, 1.0001, 1.0799, 2, 3, 4.5, 10, 58, 4998, 1e6};
  * conf ∈ {0.5, 0.8, 0.95, 0.99, 0.999, 0.9999}.

  Oracle A (Boost) agrees with B to ≤ 1.7e-12 where it returns values. There were no R warnings, and each inversion
  took ≤ 0.07 s (`d14_oracle.out`, `d14_ext_oracle.out`).
* df < 1 fails ("integral is probably divergent"). This is unreachable: Welch df ≥ min(n_i) − 1 ≥ 1.
* In-app checks (36 analyses, `d14_app.out`): estimates match to ≤ 1e-15 and CI bounds to ≤ 1.2e-12 relative (oracle B
  with hand-computed d, SD, `hn`, df and J). Cases covered:
  * one-sample n = 3 at five confidence levels, t = ±13766 (n = 3), n = 5000 (t = 2.2 and 213), d = 0, tiny mu, data
    near 1e8;
  * Student and Welch: 2 v 2 (Welch df 1.47 / 1.31), 2 v 300 (Welch df 1.03, t = −56.6), 300 v 2, a constant first
    group, d = 0, 2500 v 2500 (t ≈ −253), t ≈ −800 at conf 0.999, and moderate data at conf 0.5 / 0.8 / 0.99.
* The estimator, standardizer, noncentrality df, `hn` and Hedges J are those of effectsize 1.0.3 (source dump
  `es_src.out`, `.effect_size_difference`). effectsize multiplies `Hedges_g`, `CI_low` and `CI_high` by `.J(df1)`, so
  g limits = J × d limits matches effectsize. The only standardizer difference is the n = 1 group (AUD-A3-01).
* ATA-001 (SX001, Welch Control vs Simulation): every d/g value is within SUP1 tolerance (worst relative 1.14e-8,
  tolerance 1e-7). The new bounds equal oracle B to 3e-15; the SUP1 values themselves are effectsize's, off by 1e-8
  (`ata001.out`). The added `ci_method` column does not disturb the adapter's column-by-name selection. I did not run the
  adapter end to end.
* effectsize is no longer emitted in the C01–C03 scripts or registry packages. The paired d_z code text is unchanged.

**Audit-1 corrections**
* W1-AUD-02: the raw mean and CI are kept, and `difference_from_null` = mean − mu (one-sided bound stays unbounded).
  Covered by the existing tests, whose oracle is SciPy.
* W1-AUD-03 (facts part): an edited estimate (+1e-12), an edited `method_label` and an added numeric key are refused.
  A different `config_id` is refused with its own message.
* The legacy reader: only C01–C03 OK/WARNING results without `ci_method` are read as cfg1. The CI is typed unsupported
  with LEGACY_D_G_CI. C04 and failed results are unaffected. A cfg2 record never covers a legacy result.
* W1-AUD-06: `run_analysis` (ordinary, before R), plot attach, `write_portable(kind=)` and the dialog save button
  (including the mode switch), `from_candidate` and `detail.full_analysis` all consult `refusal` / `amd_destination`.
  Unregistered kinds return "".
* W1-AUD-07: a corrupt cell no longer blocks opening and is refused on use (but see AUD-A3-06).
* W1-AUD-10 / -13 / -14 / -15: these hold. `LANGUAGE=en` is set before `extra_env`, so it also applies to the console
  worker. No consumer of the old `invalid_input` / `fit_failed` strings remains.
* Both new test files pass (47). Apart from the gaps in AUD-A3-09, their numeric oracles are independent: SciPy, hand
  formulas, hard-coded bytes, fresh Rscript.

## Residual risks / not done
* I did not run the full suite (instructed), the ATA adapter end to end, or the GUI interactively. I checked the GUI
  surfaces by code reading and through the existing qtbot test.
* The importer drops whitespace-only lines of a user's one-column CSV (pre-existing, noted in W1 audit 1). It is outside
  this change.

## Verdicts
* **W0-D12: GO-with-fixes.** The worker CSV and bundle correction is correct and complete for the defect as recorded.
  Byte identity holds and every standard reader keeps every row. AUD-A3-04 (console import of a one-column dataset loses
  missing rows, same defect class) must be corrected or formally dispositioned against the owner's D12 title.
  AUD-A3-08 and the D12 gaps in AUD-A3-09 should also be addressed.
* **W0-D13: GO.** Non-finite and non-numeric values are refused before R on the only builder path, with no caller
  regression. AUD-A3-07 (finite overflow) and the missing int / numpy tests (AUD-A3-09) are P3.
* **W0-D14: GO-with-fixes.** The intervals are numerically exact wherever they are produced, and ATA-001 still passes.
  Two regressions must be fixed with red/green tests and re-audited: AUD-A3-01 (Student n = 1 group gives NA d/g) and
  AUD-A3-02 (\|t\| ≳ 1e8 fails the whole t-test). For AUD-A3-02 the pre-existing C04 exposure should be fixed in the
  same change.
* **Audit-1 corrections: GO-with-fixes.** AUD-A3-03 (stored status / method claims pass verification and are exported)
  must be fixed and re-verified. AUD-A3-05, -06 and -10 are P3.
