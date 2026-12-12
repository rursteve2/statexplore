"""Shared pieces of the analysis-specific generators."""
from __future__ import annotations

from typing import Any

from .record import RecordError, RecordView
from .rsafe import Names, comment_text, r_number, r_str, rvec_str
from .writer import Script, data_block

STATUS_TEXT = {
    "EXACT_EQUIVALENT": "same data, coding, model and method as the StatExplore result; the developer tests run this "
                        "code in a fresh R session and compare its numbers with the stored result",
    "EQUIVALENT_ESTIMAND_DIFFERENT_METHOD": "same scientific target, but a different computation for some outputs "
                                           "(listed below); use the Full reproducibility code for the exact numbers",
    "ILLUSTRATIVE_TEMPLATE": "a generic example with made-up names and data, not your result",
}


def begin(rv: RecordView, route_id: str, status: str, what: str, *, names: list[str] | None = None) -> tuple[Script, Names]:
    res = rv.result
    title = f"Your analysis in R: {what}"
    s = Script(title=title, status=status, route_id=route_id)
    s.head_notes.append(f"StatExplore result {getattr(res, 'id', '')} ({getattr(res, 'created_at', '')}); generated "
                        "from the recorded analysis, not from the current settings.")
    s.head_notes.append(f"Status {status}: {STATUS_TEXT.get(status, '')}.")
    nm = Names(names if names is not None else list(rv.vars))
    return s, nm


def alt_text(alt: str) -> str:
    return {"two.sided": "two-sided", "less": "one-sided (less)", "greater": "one-sided (greater)"}.get(alt, alt)


def need_opt(rv: RecordView, key: str) -> Any:
    if key not in rv.options:
        raise RecordError(f"option {key!r} was not recorded with this result")
    return rv.options[key]


def num(x: Any) -> str:
    return r_number(x)


def boolr(x: Any) -> str:
    return "TRUE" if x else "FALSE"


def ordinal_positions(s: Script, nm: Names, rv: RecordView, names: list[str]) -> list[str]:
    """Ordinal variables analysed as category positions 1..k (in the category order, explicit label match)."""
    out = []
    for n in names:
        v = rv.var(n)
        if v.measure == "ordinal" and v.categorical:
            out.append(n)
            s.add("Data", f"{nm.dollar('your_data', n)} <- match(as.character({nm.dollar('your_data', n)}), "
                          f"{rvec_str(v.labels)})   # ordinal: category positions 1..k (StatExplore ranks these)")
    if out:
        s.explain("match(as.character(x), c(...))", "Ordinal categories become their positions 1..k in the category "
                  "order, exactly as StatExplore ranks them.")
    return out


__all__ = ["begin", "alt_text", "need_opt", "num", "boolr", "ordinal_positions", "data_block", "Script", "Names",
           "RecordView", "RecordError", "r_str", "rvec_str", "comment_text"]
