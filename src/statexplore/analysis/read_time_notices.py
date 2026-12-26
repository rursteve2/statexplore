"""v1.6.0 X01: read-time notices for stored historical records (INT-151-08, SX151-MI-D7, SX151-KL-01).

Stored results, interpretations, tables and digests are never edited. A surface that shows a stored result (result
view / PDF, Word, Excel, teaching report text) adds these notices at read time. Detection is from the stored content
itself, so a record that is not misleading gets no notice and its rendering is byte-identical to v1.5.1.
"""
from __future__ import annotations

import re
from typing import Any

_P_TEXT = re.compile(r"\bp = (0?\.\d+|1\.0+|1)\b")


def _alpha(result: Any) -> float | None:
    opts = (getattr(result, "inputs", None) or {}).get("options") or {}
    a = opts.get("alpha")
    return float(a) if isinstance(a, (int, float)) and not isinstance(a, bool) and 0 < a < 1 else None


def _table_ps(result: Any) -> list[float]:
    from ..gui.result_view import is_p_column

    out = []
    for t in getattr(result, "tables", None) or []:
        cols = [i for i, c in enumerate(t.columns) if is_p_column(str(c))]
        for r in t.rows:
            for i in cols:
                v = r[i] if i < len(r) else None
                if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 1:
                    out.append(float(v))
    return out


def interpretation_notices(result: Any) -> list[str]:
    """INT-151-08: the stored interpretation writes a 3-decimal 'p = .xxx' that is rounded onto or across the user's
    alpha or a conventional level for a p value of the stored tables."""
    from ..core import numfmt

    text = (getattr(result, "values", None) or {}).get("interpretation")
    if not isinstance(text, str) or not text:
        return []
    alpha = _alpha(result)
    ps = _table_ps(result)
    out: list[str] = []
    for m in dict.fromkeys(_P_TEXT.findall(text)):
        shown = float(("0" + m) if m.startswith(".") else m)
        for p in ps:
            if f"{p:.3f}" != f"{shown:.3f}":
                continue
            level = numfmt.p_text_misleading(m, p, alpha=alpha)
            if level is not None:
                out.append(f"Read-time notice (StatExplore 1.6.0, INT-151-08): the stored interpretation writes "
                           f"'p = {m}' for p = {numfmt.p_apa(p, alpha=alpha)[4:]}, which is rounded onto or across "
                           f"the {numfmt.fmt_param(level)} level. The stored text is kept unchanged; read the exact p "
                           "in the table.")
                break
    return out


def notices(result: Any) -> list[str]:
    """Every read-time notice of a stored result (MI one-sided v1.5.0 records, misleading stored p texts,
    robust indices of multigroup WLSMV fits stored by v1.7.0)."""
    from ..mi.results import read_time_notices as mi_notices
    from .sem.robust_wls import result_notice          # v1.7.1 NUM-1

    msgs = getattr(result, "messages", None) or []
    return [n for n in mi_notices(result) + interpretation_notices(result) + [result_notice(result)]
            if n and n not in msgs]


def collapsed_level_notices(manifest: Any, original: Any = None) -> list[str]:
    """SX151-KL-01: an imputation set frozen by StatExplore 1.5.0 whose stored level set of a text variable does not
    list every observed category (numeric-looking ids such as '01' / '1' were collapsed, SX150-AUD-005). The stored
    descriptor is kept; re-freezing the view gives the correct levels. `original`: the set's original data frame."""
    if not isinstance(manifest, dict):
        return []
    out = []
    for v in manifest.get("variables") or []:
        if not isinstance(v, dict) or v.get("storage") != "string" or v.get("levels") is None:
            continue
        name = v.get("name")
        if original is None or name not in getattr(original, "columns", []):
            continue
        observed = {x for x in original[name].dropna().tolist() if isinstance(x, str)}
        stored = {x for x in v["levels"] if isinstance(x, str)}
        missing = sorted(observed - stored)
        if missing:
            out.append(f"Read-time notice (StatExplore 1.6.0, SX151-KL-01): the stored level set of "
                       f"{v.get('display_name') or name} does not list the observed categories {missing[:5]} "
                       "(numeric-looking text ids were collapsed by StatExplore 1.5.0, SX150-AUD-005). The stored "
                       "set is unchanged; freeze the view again and create a new imputation set for correct levels.")
    return out
