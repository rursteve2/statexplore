# Display precision policy (v1.5.0, requirement A11, master spec section 4)

Status: design, pinned before implementation. Owner of the algorithm: `prec` workstream. Single authority:
`statexplore.core.numfmt` (frozen API: `Policy`, `get_policy` / `set_policy`, `raw`, `fmt_num`, `fmt_many`,
`fmt_interval -> IntervalText`, `fmt_p`, `MISSING`, `NONESTIMABLE`).

## 1. Principles

1. **Presentation only.** Formatting produces text. Stored values, typed records, canonical hashes, replay scripts,
   exact exports (CSV, XLSX, typed JSON, Copy-tables TSV), decision thresholds, sort / rank keys and plot data always use
   the unrounded value. No function of `numfmt` returns a number; nothing may parse a displayed text back into a value
   that is then stored or compared.
2. **Truthful.** A displayed number is the round-to-nearest of the unrounded value at the displayed digits, or an
   explicit bound (`< 1e-300`, `< 1`, `> 0.8`). Never: a nonzero value shown as `0`, a nonzero p as `0`, a probability /
   correlation / proportion that is not exactly 0 / 1 / -1 shown as exactly that bound, a value shown on the other side
   of (or equal to) a declared decision threshold it does not meet, an interval end shown equal to its estimate or to
   the other end when the unrounded values differ (unless a warning is attached).
3. **Not falsely precise.** The starting precision is 4 significant digits; more digits appear only where a rule needs
   them (section 4) up to `max_sig` = 8 significant digits.
4. **Deterministic.** The text depends only on the value(s), the kind, the policy and the explicit reference points;
   never on locale, time, or previous calls.
5. **Exact view.** `raw()` is the shortest round-trip text (`repr`) of the stored value; the GUI offers it as a
   view-time toggle (View > Exact values) and a copy action. It never changes what is stored.

## 2. Policy and user settings

| Field | Default | Meaning |
|---|---|---|
| `mode` | `adaptive` | `adaptive` (sig digits with legacy floor and expansion), `significant` (exactly `sig` significant digits), `fixed` (exactly `decimals` decimals) |
| `sig` | 4 | starting / fixed significant digits (1..`max_sig`) |
| `max_sig` | 8 | expansion limit (`sig`..17) |
| `decimals` | 3 | fixed-decimal mode (0..15) |
| `sci_small` | 1e-4 | nonzero \|x\| below -> scientific (adaptive / significant) |
| `sci_large` | 1e6 | \|x\| at or above -> scientific (all modes) |
| `p_floor` | 1e-300 | smallest p shown as a number; below -> bound (+ log tail when known) |
| `floor_decimals` | 3 | **adaptive only**: fixed-form numbers keep at least this many decimals and scientific mantissas at least this many digits (the v1.4 display contract, see section 7) |
| `apply_to_exports` | False | opt-in: Word / PDF / report-text exports use this policy instead of the v1.4 text profile |

User preference: Settings page, "Display precision" (mode, significant digits, decimals, "apply to exports"). Stored
in the application QSettings under `display/precision` as JSON `{"schema": "sx-display-precision/1", ...}`. A damaged,
unknown-schema or invalid value is ignored (default policy), never fatal. `set_policy` validates: mode in the three
modes, `1 <= sig <= max_sig <= 17`, `0 <= decimals <= 15`, `0 <= floor_decimals <= 15`, `0 < sci_small < 1 <=
sci_large`, `0 < p_floor < 1e-4`; anything else raises `ValueError` and leaves the policy unchanged. Changing the
policy or the exact view notifies subscribers (`numfmt.subscribe`): open result views and result tables re-render
in place (sort order, selection and stored results untouched).

## 3. Special values (all kinds, all modes)

| Value | Text |
|---|---|
| `None` (missing / not computed) | `—` (`MISSING`) |
| NaN (undefined / not estimable) | `n/e` (`NONESTIMABLE`) |
| +inf / -inf | `∞` / `−∞` |
| 0.0 | `0` |
| -0.0 (signed zero) | `-0` (the sign is real: e.g. an underflowed negative quantity); raw view `-0.0` |
| `True` / `False` | `yes` / `no` |
| integer `int`, or integer-valued float with \|x\| < 1e12 | the integer, exactly (`2`, `25000`; with grouping `25,000`); no decimals are invented |

## 4. Numbers

Let `e = floor(log10 |x|)` and `k >= 0` the expansion step (0 first; see 4.3).

### 4.1 Base text
- **adaptive**: scientific if `|x| < sci_small` or `|x| >= sci_large`, mantissa decimals `max(sig - 1, floor_decimals) + k`;
  otherwise fixed with `max(sig - 1 - e, floor_decimals) + k` decimals (so at least `sig` significant digits are visible).
- **significant**: scientific as above with `sig - 1 + k` mantissa decimals; otherwise fixed with
  `max(sig - 1 - e, 0) + k` decimals (integer digits are never replaced by zeros or exponents below `sci_large`).
- **fixed**: `decimals + k` decimals; `|x| >= sci_large`, or a nonzero value whose fixed text would be zero, is shown
  in scientific with `sig - 1 + k` mantissa decimals (a nonzero value is never shown as 0).

### 4.2 Kinds
`estimate` (default), `se`, `stat`, `ratio` and `count` use 4.1 unchanged (counts are normally integers, section 3;
ratios are inherently relative: significant digits are the log-scale-aware precision, and a positive ratio is never
shown as 0). Kind-specific honesty rules (checked on the displayed value, i.e. the text parsed back as a number):
- `probability` (proportions, power, R², η², AUC ...): bounds 0 and 1;
- `correlation`: bounds -1 and 1;
- `percent`: bounds 0 and 100; text gets the unit `%` (unless `unit=""` is passed);
- `df`: an integer-valued df is an integer; a fractional df (Satterthwaite, Kenward-Roger, BR, design df) must not look
  like an integer (its text must contain a decimal point or exponent);
- `p`: see section 5.

### 4.3 Expansion (every mode)
Reference points = the kind's bounds + the caller's `refs` (decision thresholds: alpha, target power, a null value).
For each reference `r`, the displayed value must lie on the same side of `r` as the unrounded value, and equal `r` only
if the value equals `r`. If a rule fails, `k` increases by 1 up to `max_sig - sig` extra digits (at least 2). If it
still fails, the text is the bound `< r` or `> r` (`r` itself formatted), e.g. power 0.7999999999 with target 0.8 ->
`< 0.8`; a probability 1 - 1e-12 -> `< 1`.

### 4.4 Sets of related values (`fmt_many`, `fmt_interval`)
- **adaptive**: the smallest common `k` (0 .. `max_sig - sig`) such that every pair of distinct unrounded values
  displays as distinct numbers (compared as parsed numbers, so `2` and `2.000` collide). Applied to a column of a result
  table (`expansion`) and to an estimate with its interval ends (`fmt_interval`, `fmt_group`); in a result table each
  row's estimate + interval triple gets `max(column steps, the row's own step)`, so only the rows that need digits get
  them. Rounding is monotone, so a displayed order can never be the reverse
  of the unrounded order; it can only merge, and merging is what expansion removes.
- **significant / fixed**: no expansion (the user chose the digits); a remaining merge returns a warning
  (`fmt_interval(...).warning`, `fmt_many_checked`), shown as a note under the table: "interval end and estimate differ
  beyond the displayed digits; see the exact values".
- An interval whose stored ends are reversed (lo > hi) is shown as stored, with the warning "the stored interval ends
  are reversed". Unbounded ends are `−∞` / `∞`; a missing end is `—`.

## 5. p-values (`fmt_p`, kind `p`)
The p convention is independent of the mode (a user's 2-decimal preference must not turn p = 0.004 into `0.00`):
- `None` -> `—`; NaN without a log tail -> `n/e`; p outside [0, 1] -> shown as an ordinary number (never hidden);
- p >= 1e-4: 4 decimals (`0.0123`, `1.0000` for p = 1);
- p_floor <= p < 1e-4: scientific with 2 mantissa decimals (`1.23e-05`);
- p < p_floor or p = 0 (underflow): the bound `< 1e-300`; when the log tail is known (`log10_p`, or a natural-log twin
  converted by the caller) ` (log10 p = -412.35)` is appended. A log10 p below log10(p_floor) always uses this form;
- honesty: bounds 0 and 1, the conventional alpha levels 0.1, 0.05, 0.01 and 0.001 (always), plus `refs` (e.g. a
  non-conventional alpha): p = 0.99996 -> `0.99996`, not `1.0000`; p = 0.049996 with
  alpha 0.05 -> `0.049996`, not `0.0500`. Significance decisions are made on the unrounded p (and the log tail), never
  on the text.

## 6. Column kinds (`kind_of_column`)
Result tables have no declared kinds; the column name decides (unknown -> `estimate`). Misclassification can only add
digits (every kind is the estimate rule plus honesty rules), never remove them; p columns use the established
`is_p_column` rule (`p`, `p.value`, `pr(>f)`, `p_*`, `*_p`, never `log*`).

| Kind | Column names |
|---|---|
| p | as above |
| df | `df`, `df1`, `df2`, `ddf`, `degf`, `df_*`, `*_df` |
| count | `n`, `n_*`, `*_n`, `count`, `freq`, `events`, `non_events`, `nobs` |
| se | `se`, `SE`, `std.error`, `std_error`, `se_*`, `*_se` |
| ratio | `odds_ratio`, `rate_ratio`, `risk_ratio`, `mean_ratio`, `count_ratio`, `ratio`, `IRR`, `RRR`, `OR`, `HR`, `*_ratio`, `or_ci_*`, `rr_ci_*`, `rrr_ci_*`, `ratio_ci_*` |
| correlation | `r`, `rho`, `tau`, `cor`, `correlation`, `partial_r` |
| probability | `proportion`, `prop`, `prob*`, `power`, `eta2`, `partial_eta2`, `omega2`, `epsilon2`, `R2`, `r2`, `adj_R2`, `r_squared`, `auc`, `sensitivity`, `specificity`, `accuracy` |
| percent | `percent`, `pct`, `*_pct`, `*_percent`, names containing `%` (no `%` suffix in tables: the header says it) |
| stat | `t`, `F`, `z`, `chi2`, `chisq`, `X2`, `W`, `U`, `statistic` ... |

## 7. Where the policy applies and where the v1.4 text profile is kept

The accepted ATA display contract (FABLE-W0-05-02, `qa/ata_adapter/controller/display.py::precise_enough`) reads the
rendered result page and requires at least 3 decimals (non-integer values), a 3-digit scientific mantissa, p with 4
decimals or a 2-digit mantissa, `< 1e-300`, `—`, `yes` / `no`, thousands separators. The default adaptive policy is
built to satisfy it (`floor_decimals = 3`, p convention unchanged), so the frozen contract keeps passing without
edits. A user who chooses `significant` / `fixed` with fewer digits gets fewer digits; the ATA GUI worker runs with an
isolated default settings file.

View-time surfaces (follow the policy and the exact view): result page tables (`gui/result_view.py`, effect-size and
group tables), result frames (`gui/models.FrameModel`: descriptives, discovery, screening, dataset overview, the
Tables dialog), the on-screen report text (`analysis/reporting.py` via the Report dialog and Copy), interval lines,
Research Design report, screening p-values, Studio tooltips and the Qt plot preview axis labels.

Kept in the **v1.4 text profile** (`numfmt.v14_profile()`; byte-identical to v1.4 output, view-time policy not applied):
- text that is **stored** with a result at fit time (the interpretation, `analysis/interpret.brief`; discovery
  interpretations; teaching interpretations) — storage must not depend on a display preference;
- inherited **exported text artifacts**: Word and PDF result exports (`export/exporters.py`), the Report dialog's
  Export (.txt / .md), audit exports — unless the user opts in (`apply_to_exports`, `numfmt.export_profile()`);
- exact exports are untouched: data CSV, XLSX tables, typed JSON, replay scripts, Copy tables (repr TSV, ATA clipboard
  fidelity).
R-drawn plots keep their R-side labels (`format(signif(v, 4))`): changing them would change plot bytes and the AUD19
verification semantics ("within half a unit of the shown digit").

## 8. Examples (pinned in `tests/test_v150_prec_policy.py`)

Default policy unless stated (adaptive, sig 4, floor 3, max_sig 8).

| Input | Call | Text |
|---|---|---|
| 0.123456 | `fmt_num` | `0.1235` |
| 12.3456 | `fmt_num` | `12.346` |
| 1234.5678 | `fmt_num` | `1234.568` |
| 0.0123456 | `fmt_num` | `0.01235` |
| 0.00056789 | `fmt_num` | `0.0005679` |
| 1.23456e-05 | `fmt_num` | `1.235e-05` |
| 1234567.89 | `fmt_num` | `1.235e+06` |
| 3.57e45 (ill-scaled RRR) | `fmt_num(kind="ratio")` | `3.570e+45` |
| -1.5 | `fmt_num` | `-1.500` |
| 0.5 | `fmt_num` | `0.5000` |
| 2.0 / 25000.0 | `fmt_num` | `2` / `25000` (`group=True`: `25,000`) |
| 0.0 / -0.0 | `fmt_num` | `0` / `-0` |
| None / NaN / inf / -inf | `fmt_num` | `—` / `n/e` / `∞` / `−∞` |
| 0.123456 | significant, sig 3 | `0.123` |
| 1234.5678 | significant, sig 3 | `1235` |
| 1.23456e-05 | significant, sig 3 | `1.23e-05` |
| 0.123456 | fixed, 2 decimals | `0.12` |
| 0.001 | fixed, 2 decimals | `1.000e-03` |
| 0.99996 | `kind="probability"` | `0.99996` |
| 1 - 1e-12 | `kind="probability"` | `< 1` |
| -0.99999 | `kind="correlation"` | `-0.99999` |
| 99.99996 | `kind="percent"` | `99.99996%` |
| 0.79996, refs (0.8,) | `kind="probability"` | `0.79996` |
| 37.4823 | `kind="df"` | `37.482` |
| 37.4823 | `kind="df"`, significant sig 2 | `37.5` |
| 12.0 | `kind="df"` | `12` |
| 0.0123 | `fmt_p` | `0.0123` |
| 1.234e-05 | `fmt_p` | `1.23e-05` |
| 0.0 / 1e-320 | `fmt_p` | `< 1e-300` |
| 0.0, log10 p -412.345 | `fmt_p` | `< 1e-300 (log10 p = -412.35)` |
| 0.99996 | `fmt_p` | `0.99996` |
| 0.049996, refs (0.05,) | `fmt_p` | `0.049996` |
| 1.0 | `fmt_p` | `1.0000` |
| (1.23451, 1.23449, 1.23460) | `fmt_interval` | `1.23451`, `1.23449`, `1.23460` |
| (0.5, 0.1, inf) | `fmt_interval` | `0.5000`, `0.1000`, `∞` |
| (1.2345, 1.2341, 1.2349) | `fmt_interval`, significant sig 2 | `1.2`, `1.2`, `1.2` + warning |
| [0.1234561, 0.1234569] | `fmt_many` | `0.123456`, `0.123457` (smallest common k = 2) |
| 0.1 / 1/3 / -0.0 / 5 | `raw` | `0.1` / `0.3333333333333333` / `-0.0` / `5` |

v1.4 text profile examples (unchanged v1.4 output): result cell 0.123456 -> `0.123`, 0.0005 -> `5.000e-04`; report
`fmt_p_text(0.0123)` -> `p = 0.0123`.
