"""v170/cfa (group B): modification indices with expected parameter changes — EXPLORATORY PROMPTS ONLY.

The `modindices` block lists lavaan's score-test modification indices (MI, 1 df) with the expected parameter change
(EPC) and its standardized versions. Nothing is ever applied automatically: `apply_modification` adds ONE listed
parameter only when called with `confirmed=True` (the user's explicit confirmation) for the slot's CURRENT fit, and it
creates a new model version (new model hash; the previous version stays on the undo stack, its result becomes a
previous result). Each applied modification is recorded in the model's meta (`modifications`) with the MI / EPC that
prompted it and a note that the change is data-driven (capitalising on chance; confirm in new data).
"""
from __future__ import annotations

from typing import Any

from . import engine as E
from .fit_blocks import _with_helpers
from .model import Param
from .refusals import SemRefused, declare

MAX_ROWS = 100
EXPLORATORY_NOTE = ("Modification indices are exploratory prompts: each MI estimates the chi-square drop if that one "
                    "parameter were freed. They are data-driven; adding parameters on their basis capitalises on "
                    "chance. Nothing is applied automatically; a modification must be confirmed and creates a new "
                    "model version that should be confirmed in independent data.")

declare("sem.cfa.modification_unconfirmed", "a model modification is applied only after an explicit confirmation",
        "review the modification index and expected change, then confirm the modification explicitly")
declare("sem.cfa.modification_stale", "the modification index does not belong to the current fit of this model",
        "refit the current model and choose a modification from its own list")
declare("sem.cfa.modification_not_interpretable", "modification indices of a solution that did not converge or is "
        "not interpretable (not identified or inadmissible) are not valid prompts: the score tests are evaluated at "
        "estimates that are not a usable solution", "resolve the convergence / admissibility problem shown in the "
        "Admissibility table first, then use the modification indices of an interpretable fit")
declare("sem.cfa.modification_invalid", "this modification cannot be added to the model",
        "choose a row of the modification-index list of the current fit")


def mi_r(ctx: Any) -> list[str]:
    return _with_helpers([
        "sx_mi_eqnote <- FALSE",
        "sx_mi <- withCallingHandlers(lavaan::modindices(sx_fit, standardized = TRUE, power = FALSE, sort. = TRUE,",
        "  minimum.value = 0), warning = function(w) if (grepl(\"ignores equality constraints\", conditionMessage(w)))",
        "  { sx_mi_eqnote <<- TRUE; invokeRestart(\"muffleWarning\") })   # disclosed in the block instead",
        f"sx_mi <- utils::head(sx_mi, {MAX_ROWS})",
        "if (is.null(sx_mi$group)) sx_mi$group <- rep(1L, nrow(sx_mi))",
        "for (sx_c in c(\"sepc.lv\", \"sepc.all\")) if (is.null(sx_mi[[sx_c]])) sx_mi[[sx_c]] <- rep(NA_real_, nrow(sx_mi))",
        "sx_blocks[[\"modindices\"]] <- list(lhs = I(sx_mi$lhs), op = I(sx_mi$op), rhs = I(sx_mi$rhs),",
        "  group = I(as.integer(sx_mi$group)), mi = I(sx_mi$mi), epc = I(sx_mi$epc), sepc_lv = I(sx_mi$sepc.lv),",
        "  sepc_all = I(sx_mi$sepc.all), equality_note = sx_mi_eqnote)",
    ])


def mi_parse(raw: Any, ctx: Any) -> dict[str, Any]:
    back = ctx.binding.names.from_r
    glab = ctx.binding.group_labels
    rows = []
    for r in E._cols(raw):
        g = int(r["group"] or 1)
        rows.append({"lhs": back.get(r["lhs"], r["lhs"]), "op": r["op"], "rhs": back.get(r["rhs"], r["rhs"]),
                     "group": g, "group_label": glab[g - 1] if glab and g <= len(glab) else "",
                     "mi": r["mi"], "epc": r["epc"], "sepc_lv": r["sepc_lv"], "sepc_all": r["sepc_all"]})
    out = {"exploratory": True, "note": EXPLORATORY_NOTE, "rows": rows, "max_rows": MAX_ROWS}
    if isinstance(raw, dict) and raw.get("equality_note"):
        out["equality_note"] = ("the model has equality constraints: modification indices do not consider releasing "
                                "them (lavaan modindices ignores equality constraints; a score test is needed)")
    return out


E.register_block(E.OutputBlock("modindices", mi_r, mi_parse))


def _mi_table(c: dict[str, Any]) -> list[Any]:
    from ...core.schema import Table

    blk = (c.get("blocks") or {}).get("modindices")
    if not isinstance(blk, dict) or not blk.get("rows"):
        return []
    rows = [[r["group_label"], f"{r['lhs']} {r['op']} {r['rhs']}", r["mi"], r["epc"], r["sepc_all"]]
            for r in blk["rows"][:25]]
    return [Table("Modification indices (exploratory prompts only)", ["group", "parameter", "MI", "EPC", "sEPC (all)"],
                  rows, notes=EXPLORATORY_NOTE)]



def not_usable(result: Any) -> str:
    """Why `result`'s modification indices must not be offered ('' when they may): not converged, or group B's
    admissibility verdict is missing or not interpretable (fail closed)."""
    c = (getattr(result, "values", None) or {}).get("sem") or {}
    if not (c.get("convergence") or {}).get("converged"):
        return "the estimation did not converge"
    from .stored_notices import reasons

    if reasons(c):                                           # v1.7.1: a stored result an earlier version computed wrongly
        return " ".join(reasons(c))
    ad = c.get("admissibility")
    if not isinstance(ad, dict) or ad.get("interpretable") is not True:
        why = (ad or {}).get("reasons") if isinstance(ad, dict) else None
        return "the solution is NOT INTERPRETABLE" + (": " + " ".join(why) if why else
                                                      " (no admissibility verdict)")
    return ""


def apply_modification(slot: Any, result: Any, ds: Any, row: dict[str, Any], *, confirmed: bool) -> Any:
    """Add the parameter of one modification-index row of `result` to `slot`'s model as a NEW model version.

    Refused unless `confirmed` is True, unless `result` is the slot's current fit, and unless `row` is in that result's
    list. Multigroup rows add the parameter to the model (it is then free in every group). Returns the new model."""
    if confirmed is not True:
        raise SemRefused("sem.cfa.modification_unconfirmed", f"{row.get('lhs')} {row.get('op')} {row.get('rhs')}")
    st = slot.result_status(result, ds)
    if not st.current:
        raise SemRefused("sem.cfa.modification_stale", "; ".join(st.reasons))
    why = not_usable(result)
    if why:                                   # v170/fix2 (review F-8)
        raise SemRefused("sem.cfa.modification_not_interpretable", why)
    rows = (((result.values.get("sem") or {}).get("blocks") or {}).get("modindices") or {}).get("rows") or []
    key = lambda r: (r.get("lhs"), r.get("op"), r.get("rhs"), r.get("group", 1))  # noqa: E731
    hit = next((r for r in rows if key(r) == key(row)), None)
    if hit is None:
        raise SemRefused("sem.cfa.modification_stale", "the row is not in this result's modification indices")
    if hit["op"] not in ("=~", "~~", "~"):
        raise SemRefused("sem.cfa.modification_invalid", f"operator {hit['op']!r}")
    m = slot.model
    new = Param(hit["op"], hit["lhs"], hit["rhs"])
    if any(p.key() == new.key() for p in m.params):
        raise SemRefused("sem.cfa.modification_invalid", f"{new.text()} is already in the model (fixed or "
                                                         f"constrained); edit it explicitly instead")
    record = {"parameter": new.text(), "mi": hit["mi"], "epc": hit["epc"], "sepc_all": hit["sepc_all"],
              "group": hit.get("group_label", ""), "from_result": result.id, "from_model_hash": m.model_hash(),
              "note": "data-driven modification confirmed by the user (exploratory)"}
    from dataclasses import replace

    from .syntax import emit

    nm = replace(m, params=m.params + (new,))
    nm = nm.with_meta(modifications=list(m.meta.get("modifications") or []) + [record], source_syntax=emit(nm))
    return slot.set_model(nm)
