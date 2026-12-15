"""Independent oracle for the v1.6.0 X01 report profile of Word / PDF / report-text exports (INT-160-01).

Written from the profile's rules (docs/v1.5.0/PRECISION_POLICY.md section 5 + v1.6.0 X01), NOT from the app code: no
statexplore import. Exact decimal arithmetic on the binary value of each stored number (decimal.Decimal(float) is
exact; Python's own float formatting rounds that exact value half-even, as quantize does here).

p cells: the expected text is recomputed exactly: 4 decimals (p >= 1e-4) or a 2-decimal mantissa (1e-300 <= p < 1e-4),
digits added (at most 6) until the shown value is on the same side of 0, 1, .1, .05, .01, .001 (and a recorded alpha)
as p, else the honest bound; p < 1e-300 (incl. 0) -> '< 1e-300'. Other numeric cells: property checks (the shown value
is within half a unit of its last digit of the exact value; a nonzero value is never shown as 0; a probability never
shown at 0 / 1 unless equal). Whole texts: never 'p = 0', 'p = .000', '= <' / '= >'."""
from __future__ import annotations

import math
import re
from decimal import ROUND_HALF_EVEN, Decimal

LEVELS = (Decimal(0), Decimal(1), Decimal("0.1"), Decimal("0.05"), Decimal("0.01"), Decimal("0.001"))
FLOOR = Decimal(repr(1e-300))
PROB_COLS = {"proportion", "prop", "power", "eta2", "partial_eta2", "omega2", "epsilon2", "r2", "adj_r2",
             "r_squared", "auc", "sensitivity", "specificity", "accuracy"}


def is_p_col(name: str) -> bool:
    n = str(name).lower()
    if n.startswith("log"):
        return False
    return n in ("p", "p.value", "pr(>f)") or n.startswith("p_") or n.endswith("_p")


def _honest(shown: Decimal, v: Decimal, refs) -> bool:
    return all((shown > r) == (v > r) and (shown < r) == (v < r) for r in refs)


def _sci(v: Decimal, digits: int) -> str:
    e = v.adjusted()
    m = v.scaleb(-e).quantize(Decimal(10) ** -digits, rounding=ROUND_HALF_EVEN)
    if m >= 10:
        m, e = (m / 10).quantize(Decimal(10) ** -digits, rounding=ROUND_HALF_EVEN), e + 1
    return f"{m}e{'-' if e < 0 else '+'}{abs(e):02d}"


def _dec_of(text: str) -> Decimal:
    return Decimal(text.replace("−", "-").replace(",", ""))


def expected_p(p: float, alphas=()) -> str:
    v = Decimal(p)                       # exact binary value
    refs = LEVELS + tuple(Decimal(repr(a)) for a in alphas)
    if v < FLOOR:
        return "< 1e-300"
    for k in range(0, 7):
        t = (f"{v.quantize(Decimal(10) ** -(4 + k), rounding=ROUND_HALF_EVEN)}" if v >= Decimal("0.0001")
             else _sci(v, 2 + k))
        if _honest(_dec_of(t), v, refs):
            return t
    for r in sorted(refs):               # honest bound: the first reference the text crosses (ascending order)
        s = _dec_of(t)
        if (s > r) != (v > r) or (s < r) != (v < r):
            return ("< " if v < r else "> ") + format(r.normalize(), "f")
    return t


def number_ok(text: str, x: float, prob: bool = False) -> str | None:
    """None when the shown text honestly states x, else the reason."""
    if x is None:
        return None if text == "—" else f"missing shown as {text!r}"
    if isinstance(x, float) and math.isnan(x):
        return None if text in ("n/e", "—") else f"NaN shown as {text!r}"
    if isinstance(x, float) and math.isinf(x):
        return None if text in ("∞", "−∞") else f"inf shown as {text!r}"
    t = text.replace("−", "-").replace(",", "").strip()
    if t.startswith(("<", ">")):
        return None                      # a bound (checked by the caller where it matters)
    try:
        s = Decimal(t)
    except Exception:                    # noqa: BLE001
        return f"not a number: {text!r}"
    v = Decimal(x)
    if v != 0 and s == 0:
        return f"nonzero {x!r} shown as zero"
    exp = s.as_tuple().exponent
    if abs(s - v) > Decimal(5) * Decimal(10) ** (exp - 1) * (Decimal(1) + Decimal("1e-12")):
        return f"{text!r} is not {x!r} rounded"
    if prob and ((s in (0, 1)) and v not in (0, 1)):
        return f"probability {x!r} shown at its bound {text!r}"
    return None


MALFORMED = re.compile(r"=\s*[<>]|p = 0(?:\.0+)?(?![\d.])|p = \.0+(?![\d])|p = 0\.0+e")


def malformed(text: str) -> list[str]:
    return MALFORMED.findall(text)


def check_cells(tables, docx_rows) -> list[str]:
    """tables: [(columns, rows, row_names)] in report order; docx_rows: the exported cell texts (header + rows per
    table, concatenated). Returns the list of problems (empty = all honest, p cells exactly as the oracle)."""
    problems, i = [], 0
    for columns, rows, row_names in tables:
        head = (["row"] if row_names else []) + list(columns)
        if docx_rows[i] != head:
            problems.append(f"header {docx_rows[i]} != {head}")
        i += 1
        for r, row in enumerate(rows[:60]):
            got = docx_rows[i][1:] if row_names else docx_rows[i]
            i += 1
            for c, v in zip(columns, row):
                txt = got[list(columns).index(c)]
                if isinstance(v, str) or isinstance(v, bool):
                    continue
                if is_p_col(c) and isinstance(v, (int, float)) and not (isinstance(v, float) and math.isnan(v)) \
                        and 0 <= v <= 1:
                    want = expected_p(float(v))
                    if txt != want:
                        problems.append(f"p cell {c}={v!r}: {txt!r} != oracle {want!r}")
                    continue
                why = number_ok(txt, v, prob=str(c).lower() in PROB_COLS)
                if why:
                    problems.append(f"cell {c}: {why}")
    if i != len(docx_rows):
        problems.append(f"{len(docx_rows) - i} unexpected rows")
    return problems


_PHRASE = re.compile(r"\bp (=|<|>) ([0-9][0-9.e+-]*[0-9])")


def check_report_p(texts, pvalues) -> list[str]:
    """Every 'p = x' phrase states the oracle text of one of the stored p values; every 'p < b' bound is true for
    some stored p (b = 1e-300 needs p < 1e-300)."""
    allowed = {expected_p(float(v)) for v in pvalues}
    problems = []
    for txt in texts:
        for rel, num in _PHRASE.findall(txt):
            if rel == "=" and num not in allowed:
                problems.append(f"p = {num} is not the oracle text of any stored p")
            if rel != "=":
                b = Decimal(num)
                if not any((Decimal(v) < b) if rel == "<" else (Decimal(v) > b) for v in pvalues):
                    problems.append(f"p {rel} {num} is false for every stored p")
    return problems
