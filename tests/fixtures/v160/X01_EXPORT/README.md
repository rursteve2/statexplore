# X01_EXPORT — v1.6.0 report-profile export golden (INT-160-01)

Default Word / PDF (HTML) / report-text export bytes of the X01 report profile (`sx-report-precision/1.6.0`) for the
V15-PREC01 synthetic results (`../../v150/V15-PREC01/make_v14_golden.py::synthetic`, fixed ids / timestamps, no R).

- `oracle_x01.py` — independent oracle (no `statexplore` import; exact `decimal` arithmetic on the binary values):
  exact expected text of every p cell (4 decimals / 2-decimal mantissa, digits added until the shown value is on the
  same side of 0, 1, .1, .05, .01, .001 as p, else the honest bound; p < 1e-300 -> `< 1e-300`); half-unit check of
  every other number, no probability shown at a bound it does not equal; no `p = 0`, `p = .000`, `= <`; every report
  `p = x` is the oracle text of a stored p.
- `make_report_profile_golden.py <src> <out.json>` — runs the candidate tree with a non-default display policy and the
  exact view on (exports must not depend on them), and writes `report_profile_golden.json` only when the oracle
  reports no problem.
- `report_profile_golden.json` — `docx_paragraphs`, `docx_cells`, `build_html` (PDF), `report_text` (all levels x
  styles, export profile).

Produced 2026-12-14 on branch v16/infra2 (base dev/v160 31e74e7) with the app's Windows Python. Adverse control: the
v1.4 default (V15-PREC01 golden) fails the oracle on 4 cells (p 0.049996 shown `0.0500`, p 1e-310 shown as a number
below the floor, R2 0.99996 / adj_R2 0.9999 shown `1.000`). The V15-PREC01 golden remains the reference of the explicit,
warned legacy rendering.
