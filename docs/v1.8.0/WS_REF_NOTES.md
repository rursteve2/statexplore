# Workstream ref: independent references for v1.8.0

27 December 2026. Written without reading or using code of the new analysis package. No check of the program was run; every row of the validation plan stays NOT RUN.

## Where things are

| Path | Content |
|---|---|
| `tests/fixtures/v180/inputs/` | 35 handoff fixtures, byte-identical, and 43 new `FX180-*` inputs, all invented; `SHA256SUMS` |
| `tests/fixtures/v180/reference/` | numeric references; `cases.csv` lists the pooled cases; `handoff/` holds the handoff results unchanged |
| `tests/fixtures/v180/rules/` | expected states and inspection rules by check id; `00_STATES.md` first |
| `tests/fixtures/v180/crosscheck/` | comparison with metafor 5.2-1, kept apart from the references |
| `tools/ref180/` | `make_inputs.py`, `make_reference.py` and `make_plot_reference.py` (with `hp.py`, `core.py`), `crosscheck.R`, `compare.py` |

Repeat, in this order: `make_inputs.py <handoff folder> tests/fixtures/v180`, `make_reference.py tests/fixtures/v180`, `make_plot_reference.py tests/fixtures/v180`, then `crosscheck.R <library folders> tests/fixtures/v180 <output>` and `compare.py tests/fixtures/v180 <output>`.

## Method

Decimal arithmetic with 60 digits, input read as text. Normal, chi-square, t and F tails, quantiles and J are own implementations, because no arbitrary-precision package is installed. Mantel-Haenszel and the T5 decision use exact fractions. REML: all sign changes of the score on a grid of 4,000 points and zero, each refined by bisection; the highest peak is taken. The grid could miss two peaks closer together than its spacing (below 1 % in all cases here).

## Findings

1. **Hedges g with very large groups.** J from the difference of two log-gamma values, as the handoff describes and metafor does, is off by 3.3e-10 in g at 999,998 degrees of freedom (`FX180-smd_df`, J10). That is above the tolerance of 1e-10. The reference was not changed. The recursion or a series meets the tolerance.
2. **Several likelihood peaks.** metafor finds the highest peak in all four examples, but warns in `FX180-peaks_zero_over_interior`. The rule "any engine warning withholds the result" therefore withholds a correct result there.
3. **Mantel-Haenszel messages.** Exactly two engine texts appeared; they are quoted in the rule file for MA-009.
4. **T5 and coarse rounding.** 0.1 (0.1 to 0.2) is accepted by the rule although rounding allows any SE from 0 to 0.051. The rule asks to show this range.

## Decisions made here, for review

- T5: number of digits when only a number and no text is available; a floor for computer rounding of 1e-14; the entered estimate, not the center, is used.
- MA-035: all time and memory limits are proposals.
- MA-019: ratios outside the range of a double are shown as text.
- MA-031: a change of the recorded question marks the result out of date.
