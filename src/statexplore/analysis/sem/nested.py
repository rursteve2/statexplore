"""v170/cfa (group B): nested model comparisons with estimator-specific difference tests.

`compatibility(res_restricted, res_unrestricted)` checks, from the two fitted contracts and before anything is computed:
both are current-style fitted, converged, identified and admissible results; the SAME analysed cases (data content and
view identity, and the SHA-256 of lavaan's analysed row numbers), the same grouping (variable and group order), the same
estimator, missing-data rule, scaling, WLSMV parameterization, ordered / continuous treatment and observed variables,
and a positive df difference. Anything else is refused (`sem.nested.*`). ACTUAL nesting is then verified in R by
lavaan 0.7-4's NET check (Bentler & Satorra 2010; internal `lav_test_net_pair`: parameter-table fast path, else the
unrestricted model is refitted to the restricted model's implied moments and must reproduce them, fx < 1e-7). Where
lavaan cannot run the NET check, the Python check by parameter restriction (`structural_nested`: free set, fixed
values, equalities, explicit constraints) must hold. Not verified as nested -> refused, no statistic is shown.

`compare(session, ds, res_restricted, res_unrestricted)` refits both models in ONE R run (exact replay, same data load)
and calls lavaan::lavTestLRT with the method passed explicitly:
* ML    -> method "standard": LR difference chi-square = T0 - T1 on df0 - df1;
* MLR   -> method "satorra.bentler.2001": scaled difference (T0 - T1) / cd, cd = (df0 c0 - df1 c1) / (df0 - df1) from the
           ML statistics and the Yuan-Bentler scaling factors (robust chi-squares are never subtracted);
* WLSMV -> method "satorra.2000", scaled_shifted = TRUE, a_method = "delta" (DIFFTEST-type; R-replay verified only).
The ML and MLR statistics are also recomputed in Python from the stored fit statistics (`recomputed`), as a check.
"""
from __future__ import annotations

import math
from typing import Any

from ...core.schema import AnalysisResult, EngineInfo, Status, Table
from . import engine as E
from . import numerics as N
from .model import SemModel
from .refusals import SemRefused, declare

KIND = "sem_nested"
SCHEMA = "sx-sem-nested/1"
METHOD = {"ML": "standard", "MLR": "satorra.bentler.2001", "WLSMV": "satorra.2000"}

declare("sem.nested.incompatible", "the two models cannot be compared with a difference test: they were not fitted to "
        "the same cases with the same grouping, estimator and parameterization",
        "fit both models to the same data view with the same options, then compare them")
declare("sem.nested.not_nested", "the models are not nested by parameter restriction (or the df difference is not "
        "positive), so a difference test is not valid", "compare models where one is the other with parameters fixed "
        "or constrained equal; non-nested models can be compared descriptively (e.g. by AIC / BIC under ML)")
declare("sem.nested.nesting_unverified", "it could not be verified that the models are nested, so no difference test is "
        "shown; this does not mean that they are not nested", "if the variables have very different units (standard "
        "deviations that differ by a factor of about 100,000 or more), rescale them to similar units, fit both models "
        "again and compare them; otherwise compare the models descriptively (e.g. by AIC / BIC under ML)")
declare("sem.nested.negative_scaling", "the Satorra-Bentler (2001) scaled difference is not defined here: its "
        "scaling term cd = (df0 c0 - df1 c1) / (df0 - df1) is not positive, so the scaled difference would be negative "
        "or infinite", "compare the models with the ML likelihood-ratio test and report its normal-theory assumption, "
        "or use a strictly positive scaled difference (Satorra-Bentler 2010, not offered in this version)")
declare("sem.nested.not_interpretable", "a model of the comparison has no interpretable solution (not converged, not "
        "identified or inadmissible)", "resolve the admissibility problem of that model first")


def _c(res: Any) -> dict[str, Any]:
    c = (getattr(res, "values", None) or {}).get("sem") or {}
    if c.get("state") != "fitted":
        raise SemRefused("sem.nested.incompatible", "a result is not a fitted SEM result")
    return c


def _keyset(c: dict[str, Any]) -> dict[tuple, dict[str, Any]]:
    out = {}
    for p in c.get("parameters") or []:
        if p["op"] in ("=~", "~", "~~", "~1", "|", "~*~"):
            a, b = (sorted((p["lhs"], p["rhs"])) if p["op"] == "~~" else (p["lhs"], p["rhs"]))
            out[(a, p["op"], b, p["group"])] = p
    return out


def _eq_classes(ps: dict[tuple, dict[str, Any]]) -> list[set[tuple]]:
    by: dict[str, set[tuple]] = {}
    for k, p in ps.items():
        if p.get("label"):
            by.setdefault(p["label"], set()).add(k)
    return [v for v in by.values() if len(v) > 1]


def compatibility(res0: Any, res1: Any) -> dict[str, Any]:
    """res0 = restricted, res1 = unrestricted. Returns the verified facts or raises SemRefused."""
    c0, c1 = _c(res0), _c(res1)
    for name, c in (("restricted", c0), ("unrestricted", c1)):
        ad = c.get("admissibility") or {}
        from .stored_notices import reasons

        if not ad.get("interpretable", False) or reasons(c):
            raise SemRefused("sem.nested.not_interpretable", f"the {name} model")
        if c.get("fit_unavailable"):          # v171/pre: no test statistic to difference
            raise SemRefused("sem.data.no_saturated_model", f"nested comparison, the {name} model")
    problems = []
    if c0.get("data_identity") != c1.get("data_identity"):
        problems.append("different data (content or view identity)")
    s0, s1 = c0.get("sample") or {}, c1.get("sample") or {}
    n0, n1 = sum(s0.get("nobs") or []), sum(s1.get("nobs") or [])
    if s0.get("engine_rows_sha256") != s1.get("engine_rows_sha256"):     # review B P4: say what differs
        problems.append(f"different analysed cases ({n0:,} vs {n1:,} rows)" if n0 != n1 else
                        f"different analysed cases (both {n0:,} rows, but not the same rows)")
    elif s0.get("nobs") != s1.get("nobs"):
        problems.append(f"the same rows split into groups differently ({s0.get('nobs')} vs {s1.get('nobs')} per "
                        f"group)")
    o0, o1 = c0.get("options") or {}, c1.get("options") or {}
    for k, what in (("group", "grouping variable"), ("group_levels", "group order"), ("estimator", "estimator"),
                    ("missing", "missing-data handling"), ("scaling", "factor scaling"),
                    ("parameterization", "parameterization"), ("ordered", "ordered indicators"),
                    ("treat_continuous", "continuous treatment"), ("conf", "confidence level")):
        if o0.get(k) != o1.get(k):
            problems.append(f"different {what} ({o0.get(k)!r} vs {o1.get(k)!r})")
    b0, b1 = c0.get("binding") or {}, c1.get("binding") or {}
    if b0.get("group_labels") != b1.get("group_labels"):
        problems.append("different group labels")
    m0 = SemModel.from_dict(c0["model"], verify_hash=True)
    m1 = SemModel.from_dict(c1["model"], verify_hash=True)
    if sorted(m0.observed()) != sorted(m1.observed()):
        problems.append("different observed variables")
    lo0, lo1 = c0.get("lavaan_options") or {}, c1.get("lavaan_options") or {}
    for k in ("estimator", "se", "test", "parameterization", "information", "meanstructure"):
        if lo0.get(k) != lo1.get(k):
            problems.append(f"different lavaan {k} ({lo0.get(k)!r} vs {lo1.get(k)!r})")
    if problems:
        raise SemRefused("sem.nested.incompatible", "; ".join(problems))
    # actual nesting by parameter restriction
    p0, p1 = _keyset(c0), _keyset(c1)
    why = []
    for k, p in p0.items():
        if p.get("free") and not (k in p1 and p1[k].get("free")):
            why.append(f"{k[0]} {k[1]} {k[2]} is free in the restricted model but not in the unrestricted one")
    for k, p in p1.items():
        if p.get("free"):
            continue
        q = p0.get(k)
        val = p.get("est")
        if q is None:
            if isinstance(val, (int, float)) and val != 0:
                why.append(f"{k[0]} {k[1]} {k[2]} is fixed to {val} only in the unrestricted model")
        elif q.get("free") or not _same(q.get("est"), val):
            why.append(f"{k[0]} {k[1]} {k[2]} is fixed in the unrestricted model but not identically in the "
                       f"restricted one")
    cls0 = _eq_classes(p0)
    for cl in _eq_classes(p1):
        if not any(cl <= c for c in cls0):
            why.append("an equality of the unrestricted model (" + ", ".join(f"{a} {o} {b}" for a, o, b, _g in
                                                                            sorted(cl)) + ") is not kept")
    k0 = {(x.lhs, x.op, x.rhs) for x in m0.constraints}
    for x in m1.constraints:
        if (x.lhs, x.op, x.rhs) not in k0:
            why.append(f"the constraint {x.lhs} {x.op} {x.rhs} is not kept")
    df0, df1 = (c0.get("fit") or {}).get("df"), (c1.get("fit") or {}).get("df")
    if not (isinstance(df0, (int, float)) and isinstance(df1, (int, float)) and df0 > df1):
        raise SemRefused("sem.nested.not_nested", f"df difference {df0} - {df1} is not positive")
    return {"estimator": o0.get("estimator"), "df_restricted": df0, "df_unrestricted": df1,
            "n": sum(s0.get("nobs") or []), "rows_sha256": s0.get("engine_rows_sha256"),
            "checks": ["same data content and view identity", "same analysed rows (SHA-256 of row numbers)",
                       "same grouping and group order", "same estimator, missing-data rule, scaling and "
                       "parameterization", "same observed variables",
                       f"positive df difference ({df0:g} - {df1:g})"],
            "structural_nested": not why, "structural_reasons": why}


def _same(a: Any, b: Any) -> bool:
    return isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) <= 1e-12 * max(1, abs(b))


def recompute(c0: dict[str, Any], c1: dict[str, Any]) -> dict[str, Any]:
    """ML LR and MLR Satorra-Bentler (2001) scaled difference from the stored statistics (Python check)."""
    from scipy.stats import chi2

    f0 = ((c0.get("blocks") or {}).get("fit_full") or {}).get("measures") or {}
    f1 = ((c1.get("blocks") or {}).get("fit_full") or {}).get("measures") or {}
    t0, t1, d0, d1 = f0["chisq"], f1["chisq"], f0["df"], f1["df"]
    out: dict[str, Any] = {"lr_chisq": t0 - t1, "df": d0 - d1, "lr_pvalue": float(chi2.sf(t0 - t1, d0 - d1))}
    est = (c0.get("options") or {}).get("estimator")
    if est == "MLR":
        a0, a1 = f0["chisq.scaling.factor"], f1["chisq.scaling.factor"]
        cd = (d0 * a0 - d1 * a1) / (d0 - d1)
        td = (t0 - t1) / cd
        out.update(c0=a0, c1=a1, cd=cd, scaled_chisq=td,
                   scaled_pvalue=float(chi2.sf(td, d0 - d1)) if td >= 0 and math.isfinite(td) else None,
                   cd_negative=cd <= 0)
    return out


def _fit_lines(ds: Any, model: SemModel, tag: str) -> tuple[list[str], Any]:
    b, _view, pre = E.prepare(ds, model)
    body = E.build_body(E.Ctx(b, pre), blocks=())
    return [body, f"if (inherits(sx_fit, \"error\")) stop(\"{tag} model: \", conditionMessage(sx_fit))",
            f"sx_fit_{tag} <- sx_fit"], b


def compare(session: Any, ds: Any, res0: Any, res1: Any, *, title: str = "Nested model comparison"
            ) -> tuple[AnalysisResult, dict[str, bytes]]:
    """res0 = restricted, res1 = unrestricted (both fitted, current results of the same data view)."""
    c0, c1 = _c(res0), _c(res1)
    try:
        facts = compatibility(res0, res1)
        from .binding import data_identity

        if c0.get("data_identity") != data_identity(ds):
            raise SemRefused("sem.nested.incompatible", "the results were fitted on another data view than the "
                                                        "current one")
    except SemRefused as e:
        res = AnalysisResult(kind=KIND, title=title, engine=EngineInfo("R", "not run"), script="",
                             inputs={"analysis": KIND, "restricted": res0.id, "unrestricted": res1.id},
                             status=Status.INVALID, messages=[e.text()])
        res.values["refusal"] = e.as_dict()
        res.values[KIND] = {"schema": SCHEMA, "state": "refused", "refusal": e.as_dict()}
        return res, {}
    m0 = SemModel.from_dict(c0["model"])
    m1 = SemModel.from_dict(c1["model"])
    est = facts["estimator"]
    method = METHOD[est]
    l0, _b0 = _fit_lines(ds, m0, "r")
    l1, b1 = _fit_lines(ds, m1, "u")
    extra = ", scaled_shifted = TRUE, a_method = \"delta\"" if est == "WLSMV" else ""
    body = "\n".join(l0 + l1 + [
        N.OPEN,
        "for (sx_f in list(sx_fit_r, sx_fit_u)) { sx_s <- sx_solution(sx_f)     # v171/pre: both refits at their maximum",
        f"  if (!isTRUE(sx_s$distance <= {N.MAX_DISTANCE:g})) stop(\"a refit is not at the maximum of its likelihood\") }}",
        "sx_r_rows <- sort(unlist(lavaan::lavInspect(sx_fit_r, \"case.idx\")))",
        "sx_u_rows <- sort(unlist(lavaan::lavInspect(sx_fit_u, \"case.idx\")))",
        "if (!identical(sx_r_rows, sx_u_rows)) stop(\"the two fits analysed different rows\")",
        "sx_net <- tryCatch(lavaan:::lav_test_net_pair(m1 = sx_fit_u, m0 = sx_fit_r), error = function(e)",
        "  list(nested = NA, fx = NA_real_, method = \"error\", reason = conditionMessage(e)))",
        f"sx_lrt <- lavaan::lavTestLRT(sx_fit_u, sx_fit_r, method = \"{method}\"{extra}, check_nested = TRUE)",
        "sx_lt <- as.data.frame(sx_lrt)",
        "sx_result <- list(df = I(as.numeric(sx_lt[[\"Df\"]])), chisq = I(as.numeric(sx_lt[[\"Chisq\"]])),",
        "  diff = sx_n1(sx_lt[[\"Chisq diff\"]][2]), df_diff = sx_n1(sx_lt[[\"Df diff\"]][2]),",
        "  pvalue = sx_n1(sx_lt[[\"Pr(>Chisq)\"]][2]), method = attr(sx_lrt, \"heading\"),",
        "  scaling = if (\"scaling.factor\" %in% names(sx_lt)) sx_n1(sx_lt[[\"scaling.factor\"]][2]) else NA_real_,",
        "  converged = I(c(lavaan::lavInspect(sx_fit_r, \"converged\"), lavaan::lavInspect(sx_fit_u, \"converged\"))),",
        "  net = list(nested = sx_net$nested, fx = sx_n1(sx_net$fx), method = as.character(sx_net$method),",
        "    reason = as.character(sx_net$reason)),",
        "  lavaan_version = as.character(utils::packageVersion(\"lavaan\")))", N.CLOSE,
    ]) + "\n"
    body = "sx_n1 <- function(x) if (is.null(x) || length(x) == 0L) NA_real_ else as.numeric(x)[1]\n" + body
    view = E.analysis_view(ds, m1)
    inputs = {"analysis": KIND, "restricted": res0.id, "unrestricted": res1.id,
              "restricted_hash": m0.model_hash(), "unrestricted_hash": m1.model_hash()}
    body = E.input_check(session, view) + body           # v170/integ: the recorded script checks its input
    result, raw = session.run(view, kind=KIND, title=title, body=body, packages=["lavaan"], inputs=inputs)
    rec = recompute(c0, c1) if est in ("ML", "MLR") else None
    payload: dict[str, Any] = {"schema": SCHEMA, "state": "computed" if raw else "failed", "estimator": est,
                               "method": method, "numerical_method": N.METHOD_TEXT, "warnings": list(result.messages),
                               "compatibility": facts, "recomputed": rec,
                               "restricted": {"result_id": res0.id, "model_hash": m0.model_hash(),
                                              "df": facts["df_restricted"]},
                               "unrestricted": {"result_id": res1.id, "model_hash": m1.model_hash(),
                                                "df": facts["df_unrestricted"]},
                               "never": "robust (scaled) chi-squares are never subtracted directly"}
    if est in ("ML", "MLR"):
        N.drop_unit_warnings(result)                  # v171/pre: payload["warnings"] keeps them
    net = (raw or {}).get("net") or {}
    if raw:
        nested_ok = net.get("nested") is True or (net.get("nested") is None and facts["structural_nested"])
        payload["nesting"] = {"net": net, "structural_nested": facts["structural_nested"],
                              "structural_reasons": facts["structural_reasons"], "verified": nested_ok}
        if not nested_ok:
            if net.get("nested") is False:
                e = SemRefused("sem.nested.not_nested", f"lavaan NET check: fx = {net.get('fx')}")
            else:                           # review of pre R4-2: the check did not run, which says nothing on nesting
                e = SemRefused("sem.nested.nesting_unverified", "NET check unavailable (" + str(net.get("reason"))
                               + "); the comparison of the parameters alone does not settle it: "
                               + "; ".join(facts["structural_reasons"]))
            result.status = Status.INVALID
            result.messages.insert(0, e.text())
            result.values["refusal"] = e.as_dict()
            payload.update(state="refused", refusal=e.as_dict(), recomputed=None)
            result.values[KIND] = payload
            result.tables = []
            return result, {}
        bad_cd = est == "MLR" and (rec is None or rec.get("cd_negative") or not isinstance(raw.get("diff"),
                                                                                           (int, float)))
        if bad_cd:                          # review B P3-2: never show a negative / undefined scaled difference
            e = SemRefused("sem.nested.negative_scaling", f"cd = {(rec or {}).get('cd')!r} (c0 = "
                           f"{(rec or {}).get('c0')!r}, c1 = {(rec or {}).get('c1')!r})")
            result.status = Status.INVALID
            result.messages.insert(0, e.text())
            result.values["refusal"] = e.as_dict()
            payload.update(state="refused", refusal=e.as_dict())
            result.values[KIND] = payload
            result.tables = []
            return result, {}
        payload["lavaan"] = {k: raw.get(k) for k in ("diff", "df_diff", "pvalue", "scaling", "method", "df",
                                                     "chisq", "converged", "lavaan_version")}
        payload["reference"] = {"ML": "independent oracle (B07: LR difference)",
                                "MLR": "independent oracle (B07: Satorra-Bentler 2001 with YB scaling factors)",
                                "WLSMV": "R-replay verified only (no independent DIFFTEST reference)"}[est]
        label = {"ML": "LR chi-square difference", "MLR": "Satorra-Bentler (2001) scaled difference",
                 "WLSMV": "DIFFTEST-type (Satorra 2000, scaled-shifted) difference"}[est]
        result.tables = [Table("Nested model comparison", ["test", "chi-square difference", "df", "p"],
                               [[label, raw.get("diff"), raw.get("df_diff"), raw.get("pvalue")]],
                               notes="Compatibility verified: " + "; ".join(facts["checks"]) + ". "
                                     + payload["never"] + ".")]
    result.values[KIND] = payload
    return result, {}


def stale_reasons(result: Any, store: Any, ds: Any) -> list[str]:
    """v170/fix2 (review F-9): a computed nested comparison is current only while BOTH compared results are still the
    current fits of their model versions on unchanged data; otherwise the reasons (export guard, panels, reports)."""
    c = (getattr(result, "values", None) or {}).get(KIND) or {}
    if c.get("state") != "computed":
        return []
    out = []
    for side in ("restricted", "unrestricted"):
        rec = c.get(side) or {}
        slot = store.slot_of_result(rec.get("result_id")) if store is not None and rec.get("result_id") else None
        if slot is None:
            out.append(f"the {side} model's fit is no longer the current fit of any model version")
            continue
        if slot.model.model_hash() != rec.get("model_hash"):
            out.append(f"the {side} model ({slot.name}) changed after the comparison")
        st = slot.status(ds)
        if not st.current:
            out += [f"{side} ({slot.name}): {x}" for x in st.reasons] or [f"the {side} model's fit is not current"]
    return out
