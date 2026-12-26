"""v1.7.1 NUM-1 (proposed restriction OWN-171-10): robust CFI / TLI / NNFI / RNI of WLSMV fits with several groups.

lavaan 0.7-4 (`lav_fit_catml_dwls`) divides each group's Gamma by n_g / N in the null-model trace without the matching
weight, so the null-model correction, and with it these four indices, is wrong for more than one group. They are withheld
in every new result (listed as unavailable with REASON); a result stored by v1.7.0 keeps its record unchanged and gets
`stored_notice` wherever it is shown, narrated or exported. The robust RMSEA and single-group fits are not affected.
"""
from __future__ import annotations

from typing import Any

KEYS = ("cfi.robust", "tli.robust", "nnfi.robust", "rni.robust")
REASON = ("not reported for WLSMV models with more than one group: the engine's null-model correction for the robust CFI, "
          "TLI, NNFI and RNI is not correct for several groups; the scaled indices and the robust RMSEA are reported")
NOTICE = ("Read-time notice (StatExplore 1.7.1): the robust CFI, TLI, NNFI and RNI stored with this multigroup "
          "WLSMV result are not correct (the engine's null-model correction is wrong for more than one group). Do not "
          "report them. Use the scaled indices and the robust RMSEA, or refit the model. The stored record is unchanged.")
_LABELS = {"cfi (robust)", "tli (robust)", *KEYS}


def applies(options: dict[str, Any]) -> bool:
    return options.get("estimator") == "WLSMV" and bool(options.get("group"))


def _number(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x


def stored_notice(c: Any) -> str:
    """NOTICE for a stored SEM contract that holds one of the four values, else ''."""
    if not isinstance(c, dict) or not applies(c.get("options") or {}):
        return ""
    ff = (c.get("blocks") or {}).get("fit_full")
    fm = (ff.get("measures") if isinstance(ff, dict) else None) or {}
    ix = (((c.get("fit_report") or {}).get("indices") or {}).get("robust")) or {}
    return NOTICE if any(_number(fm.get(k)) for k in KEYS) or any(_number(ix.get(k)) for k in ("cfi", "tli")) else ""


def result_notice(result: Any) -> str:
    return stored_notice((getattr(result, "values", None) or {}).get("sem"))


def table_notice(result: Any, table: Any) -> str:
    """NOTICE when this stored table shows one of the values, else ''."""
    n = result_notice(result)
    return n if n and any(r and isinstance(r[0], str) and r[0] in _LABELS and any(_number(x) for x in r[1:])
                          for r in table.rows) else ""
