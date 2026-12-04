"""The separate effect-size table (AUD10-06; A annex section 7: "one reusable effect result table").

One row per typed effect of a result (core.typed_result / core.effects): the estimate with its definition, and its
interval with the method, level and sidedness exactly as recorded, or the reason it is unavailable. The table is
derived from the stored result and its typed record; it is NEVER one of the result's own tables, so the frozen table
inventories of inherited analyses (ATA-003 one-way ANOVA) are unchanged. It is shown with the result (before the
result tables, without a table heading of its own), written as its own section in the xlsx / docx / pdf exports, and
is part of the typed results export.

Rows only restate stored values; nothing is recomputed here.
"""
from __future__ import annotations

import html
import math
from typing import Any

from ..core.schema import AnalysisResult

COLUMNS = ["effect", "estimate", "ci_low", "ci_high", "ci_level", "sidedness", "ci_method", "ci_status", "definition",
           "denominator", "orientation", "hypothesis", "reason"]
TITLE = "Effect sizes (separate table; definitions and intervals as recorded)"


def _typed(result: AnalysisResult, typed: dict[str, Any] | None) -> dict[str, Any] | None:
    if typed is not None:
        return typed
    from ..core.typed_result import TypedResultError, typeable, typed_record

    if not typeable(result.kind):
        return None
    try:
        return typed_record(result, "derived")
    except TypedResultError:
        return None
    except Exception:  # noqa: BLE001 - a display / export aid never breaks the result view; the typed export reports it
        return None


def _num(v: Any) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    f = float(v)
    return f if math.isfinite(f) else None


def _sides(ci: dict[str, Any]) -> str:
    s = str(ci.get("sides") or "two.sided")
    return {"two.sided": "two-sided", "less": "one-sided (alternative: less)",
            "greater": "one-sided (alternative: greater)"}.get(s, s)


def effect_rows(result: AnalysisResult, typed: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """The rows of the separate effect-size table ([] when the result has no typed effects)."""
    rec = _typed(result, typed)
    out: list[dict[str, Any]] = []
    for e in (rec or {}).get("effects") or []:
        ci = e.get("ci") or {}
        lo, hi = _num(ci.get("low")), _num(ci.get("high"))
        status = str(ci.get("status") or "")
        reason = e.get("reason") if e.get("status") == "nonestimable" else ci.get("reason")
        if lo is None and hi is None and not reason:
            reason = "no interval was recorded for this result"
        method = ci.get("method_label") or ci.get("method") or ""
        out.append({
            "effect": e.get("measure"), "estimate": _num(e.get("estimate")), "ci_low": lo, "ci_high": hi,
            "ci_level": _num(ci.get("level")) if (lo is not None or hi is not None) else None,
            "sidedness": _sides(ci) if (lo is not None or hi is not None) else "",
            "ci_method": str(method) if (lo is not None or hi is not None) else "",
            "ci_status": "unavailable" if lo is None and hi is None else status,
            "definition": e.get("estimand") or "", "denominator": e.get("denominator") or "",
            "orientation": e.get("orientation") or "", "hypothesis": e.get("hypothesis") or "",
            "reason": str(reason or "") + ("; " + "; ".join(e.get("notes") or []) if e.get("notes") else ""),
        })
    return out


def effect_frame(result: AnalysisResult, typed: dict[str, Any] | None = None):
    import pandas as pd

    rows = effect_rows(result, typed)
    return pd.DataFrame(rows, columns=COLUMNS) if rows else None


def effect_html(result: AnalysisResult, typed: dict[str, Any] | None = None) -> str:
    """The table as HTML for the result view / PDF. Its caption is a bold paragraph, not a table heading: the result's
    own tables (and their frozen inventories) are the level-3 headings."""
    from ..gui.result_view import fmt_cell

    rows = effect_rows(result, typed)
    if not rows:
        return ""
    shown = ["effect", "hypothesis", "estimate", "ci_low", "ci_high", "ci_level", "sidedness", "ci_method", "definition",
             "reason"]
    head = "".join(f"<th>{html.escape(c)}</th>" for c in shown)
    body = []
    for r in rows:
        cells = []
        for c in shown:
            v = r[c]
            if c == "ci_level" and v is not None:
                txt = f"{v * 100:g}%"
            elif c in ("ci_low", "ci_high") and v is None:
                txt = "not available" if r["ci_status"] == "unavailable" else "—"
            else:
                txt = fmt_cell(v) if not isinstance(v, str) else html.escape(v)
            cells.append(f"<td>{txt}</td>")
        body.append("<tr>" + "".join(cells) + "</tr>")
    return (f"<p><b>{html.escape(TITLE)}</b></p><table cellspacing='0' cellpadding='4' border='1'><tr>{head}</tr>"
            + "".join(body) + "</table><p class='note'>Derived from this result's stored values and its typed record; "
            "an interval that is not available states why. Effect magnitudes carry no small / medium / large label.</p>")
