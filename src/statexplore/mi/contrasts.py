"""Custom pooled contrasts, joint tests and margin decisions (v1.6.0 I07; closes V150-MIGUI-02 / CF-04).

One structured specification, used by the API (`routes.MIAnalysisSpec.contrast_specs / joint_specs /
contrast_adjust`) and by the GUI editor of the Pooled Analyses tab. Everything is computed from the SAME
per-imputation estimates Q_i and complete-data covariances U_i of the route (`pooling.VectorPool`), never from
per-imputation p values or intervals.

Contract (pinned before implementation, docs/v1.6.0/WS_MI_NOTES.md section I07):

* Term identities: weights are keyed by the R coefficient names of the pooled route (stable ids `term_r`; the display
  form `var=Level` is accepted on input and mapped to the id). Each pooled coefficient is described in the record
  (`term_identities`): its model term, the variables and levels it codes, the coding (treatment coding with the
  stated reference level, or sum-to-zero coding for the pooled ANOVA keys). A contrast may carry the `basis` it was
  written for (the ordered coefficient ids); a run whose coefficient basis differs is refused (`i07.contrast.basis`).
* Contrast c = L'theta: pooled estimate L'Qbar, within L'Ubar L, between L'BL, total L'TL (exactly
  `pooling.contrast`), Barnard-Rubin df with the route's complete-data df (Rubin 1987 df when it is infinite), FMI.
  Test of H0: L'theta = null with the stated sidedness (two.sided / greater / less); the interval is two-sided at the
  analysis' confidence level, or the matching one-sided bound. The confidence level is the analysis' level; a
  contrast asking for another level is refused (`i07.contrast.invalid_adjustment`).
* Multiplicity over the family of custom contrasts: Holm (default), Bonferroni or none, applied to the pooled p values
  (each with its own sidedness), computed on the log scale (as p.adjust). Margin decisions and joint tests are not
  part of that family and are labelled as unadjusted.
* Margin decision of a contrast (optional): noninferiority {margin, direction, alpha} - one-sided pooled t test of
  L'theta against the margin; equivalence {lower, upper, alpha} - TOST with both one-sided pooled tests and the
  (1 - 2 alpha) interval. Same decision rule as the pooled margin route (precision-aware boundary at alpha).
* Joint test: D1 (Li, Raghunathan & Rubin 1991, Reiter 2007 df when the complete-data df is finite, the inherited
  Reiter-domain refusal) or D2 (per-imputation Wald chi-square statistics, Li, Meng, Raghunathan & Rubin 1991) of
  R theta = r0, where the rows of R are coefficient ids or defined contrasts; R must have full row rank. Joint tests
  are two-sided F tests only; D2 is refused for quasi-likelihood / Pearson-scaled routes.
"""
from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

import numpy as np

from ..core.refusals import Refused
from . import pooling as P

CUSTOM_VERSION = "sx-mi-custom-contrasts/1"
ADJUSTMENTS = ("holm", "bonferroni", "none")
JOINT_METHODS = ("D1", "D2")
MARGIN_TYPES = ("noninferiority", "equivalence")
DIRECTIONS = ("higher_better", "lower_better")
REL_TOL = 1e-9          # precision-aware decision boundary relative to alpha (as routes.REL_TOL / analysis.margin)
ALPHA_MIN, ALPHA_MAX = 0.001, 0.5
# routes whose complete-data covariance is Pearson-scaled (quasi): no chi-square statistic -> D2 refused
NO_D2_KEYS = ("glm_quasipoisson", "glm_gamma")
ANOVA_SUM_KEYS = ("anova_oneway", "anova_factorial")



def _why(rid: str) -> tuple[str, str]:
    """(reason, alternative) of a declared id (extensions/ws_mi.py REFUSALS; fail closed on an unknown id)."""
    from ..core.refusals import lookup

    d = lookup(rid)
    return d.reason, d.alternative


def refused(rid: str, detail: str = "") -> Refused:
    return Refused(rid, detail)


# ===================================================================================================== validation

def _finite_number(x: Any) -> bool:
    return isinstance(x, (int, float, np.integer, np.floating)) and not isinstance(x, bool) and math.isfinite(float(x))


def normalize(contrast_specs: Sequence[Mapping[str, Any]], joint_specs: Sequence[Mapping[str, Any]], adjust: str,
              level: float) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str]:
    """Validated canonical copies (raises core.refusals.Refused). Nothing here depends on data: the same checks run
    before any fit."""
    adj = adjust or "holm"
    if adj not in ADJUSTMENTS:
        raise refused("i07.contrast.invalid_adjustment", f"adjustment {adjust!r}")
    out_c: list[dict[str, Any]] = []
    ids: set[str] = set()
    for i, c in enumerate(contrast_specs, start=1):
        if not isinstance(c, Mapping):
            raise refused("i07.contrast.invalid_spec", f"contrast {i} is not a mapping")
        cid = str(c.get("id") or f"C{i}")
        if cid in ids:
            raise refused("i07.contrast.invalid_spec", f"duplicate contrast id {cid!r}")
        ids.add(cid)
        if "level" in c and c["level"] is not None and (not _finite_number(c["level"]) or
                                                         abs(float(c["level"]) - float(level)) > 1e-12):
            raise refused("i07.contrast.invalid_adjustment", f"contrast {cid}: level {c['level']!r} differs from the "
                          f"analysis level {level!r}")
        w = c.get("weights")
        if not isinstance(w, Mapping) or not w:
            raise refused("i07.contrast.invalid_spec", f"contrast {cid}: no weights")
        weights = {}
        for t, x in w.items():
            if not _finite_number(x):
                raise refused("i07.contrast.invalid_spec", f"contrast {cid}: weight of {t!r} is not a finite number")
            if float(x) != 0.0:
                weights[str(t)] = weights.get(str(t), 0.0) + float(x)
        if not any(v != 0.0 for v in weights.values()):
            raise refused("i07.contrast.invalid_spec", f"contrast {cid}: every weight is 0")
        null = c.get("null", 0.0)
        if not _finite_number(null):
            raise refused("i07.contrast.invalid_spec", f"contrast {cid}: null value {null!r}")
        alt = c.get("alternative", "two.sided") or "two.sided"
        if alt not in P.ALTERNATIVES:
            raise refused("i07.contrast.invalid_spec", f"contrast {cid}: alternative {alt!r}")
        entry = {"id": cid, "label": str(c.get("label") or cid), "weights": weights, "null": float(null),
                 "alternative": alt}
        if c.get("basis") is not None:
            entry["basis"] = [str(t) for t in c["basis"]]
        mg = c.get("margin")
        if mg:
            entry["margin"] = _norm_margin(cid, mg)
        out_c.append(entry)
    out_j: list[dict[str, Any]] = []
    jids: set[str] = set()
    for i, j in enumerate(joint_specs, start=1):
        if not isinstance(j, Mapping):
            raise refused("i07.joint.invalid", f"joint test {i} is not a mapping")
        jid = str(j.get("id") or f"J{i}")
        if jid in jids:
            raise refused("i07.joint.invalid", f"duplicate joint test id {jid!r}")
        jids.add(jid)
        method = j.get("method", "D1") or "D1"
        if method not in JOINT_METHODS:
            raise refused("i07.joint.invalid", f"{jid}: method {method!r}")
        if (j.get("alternative") or "two.sided") != "two.sided":
            raise refused("i07.joint.invalid", f"{jid}: joint tests are two-sided")
        rows = [str(r) for r in (j.get("rows") or [])]
        if not rows or len(set(rows)) != len(rows):
            raise refused("i07.joint.invalid", f"{jid}: rows {rows!r}")
        null = j.get("null")
        if null is not None:
            if not isinstance(null, (list, tuple)) or len(null) != len(rows) or not all(_finite_number(x)
                                                                                         for x in null):
                raise refused("i07.joint.invalid", f"{jid}: null vector {null!r}")
            null = [float(x) for x in null]
        out_j.append({"id": jid, "label": str(j.get("label") or jid), "method": method, "rows": rows,
                      "null": null})
    return out_c, out_j, adj


def _norm_margin(cid: str, mg: Mapping[str, Any]) -> dict[str, Any]:
    typ = mg.get("type")
    alpha = mg.get("alpha", 0.05)
    if typ not in MARGIN_TYPES or not _finite_number(alpha) or not ALPHA_MIN <= float(alpha) <= ALPHA_MAX:
        raise refused("i07.contrast.invalid_spec", f"contrast {cid}: margin {dict(mg)!r}")
    if typ == "noninferiority":
        m, d = mg.get("margin"), mg.get("direction")
        if not _finite_number(m) or float(m) == 0.0 or d not in DIRECTIONS:
            raise refused("i07.contrast.invalid_spec", f"contrast {cid}: noninferiority needs a finite non-zero margin "
                          "and a stated direction (higher_better / lower_better); a margin of 0 is the ordinary "
                          "one-sided contrast test")
        return {"type": typ, "margin": float(m), "direction": d, "alpha": float(alpha)}
    lo, hi = mg.get("lower"), mg.get("upper")
    if not (_finite_number(lo) and _finite_number(hi)) or not float(lo) < float(hi):
        raise refused("i07.contrast.invalid_spec", f"contrast {cid}: equivalence needs lower < upper (never "
                      "reordered)")
    return {"type": typ, "lower": float(lo), "upper": float(hi), "alpha": float(alpha)}


# ===================================================================================================== term identities

def term_identities(key: str, terms_r: Sequence[str], display: Sequence[str], groups: Any,
                    levels: Mapping[str, Sequence[str]], alias_to_name: Mapping[str, str]) -> list[dict[str, Any]]:
    """What each pooled coefficient is: model term, variables, level coded and the reference / coding convention.
    `groups` = term label -> coefficient names (R model matrix assign), `levels` = factor (alias) -> levels in model
    order (first = reference under treatment coding)."""
    owner: dict[str, str] = {}
    if isinstance(groups, Mapping):
        for lab, cols in groups.items():
            for c in (cols if isinstance(cols, list) else [cols]):
                owner[str(c)] = str(lab)
    sum_coding = key in ANOVA_SUM_KEYS
    out = []
    for t, d in zip(terms_r, display):
        lab = owner.get(t, "(Intercept)" if t == "(Intercept)" else t)
        facs = []
        for part in lab.split(":"):
            if part in levels:
                lv = list(levels[part])
                facs.append({"variable": alias_to_name.get(part, part), "levels": lv,
                             "reference": None if sum_coding else (lv[0] if lv else None)})
        coding = ("intercept" if t == "(Intercept)" else
                  "sum-to-zero (contr.sum): the coefficient is a deviation from the unweighted grand mean"
                  if sum_coding and facs else
                  "treatment (dummy) coding: the coefficient compares the coded level with the reference level"
                  if facs else "numeric (slope per unit)")
        out.append({"id": t, "display": d, "model_term": lab, "factors": facs, "coding": coding})
    return out


# ===================================================================================================== computation

def _decide(lp: float, alpha: float) -> str:
    p = math.exp(lp)
    if abs(p - alpha) <= REL_TOL * alpha:
        return "boundary"
    return "reject" if p < alpha else "not_rejected"


def _one_sided_interval(s: P.ScalarPool, alternative: str) -> None:
    if not s.ok or alternative == "two.sided":
        return
    crit = P.t_quantile(s.level, s.df)
    if alternative == "greater":
        s.ci_low, s.ci_high = s.qbar - crit * s.se, math.inf
    else:
        s.ci_low, s.ci_high = -math.inf, s.qbar + crit * s.se


def margin_decision(s: P.ScalarPool, mg: Mapping[str, Any]) -> dict[str, Any]:
    """Noninferiority / equivalence decision for a pooled contrast (pooled estimate, total variance, pooled df)."""
    if not s.ok:
        return {"status": s.status, "reason": s.reason}
    alpha = float(mg["alpha"])
    crit = P.t_quantile(1.0 - alpha, s.df)
    if mg["type"] == "equivalence":
        lo, hi = mg["lower"], mg["upper"]
        lpl = P.log_p_t((s.qbar - lo) / s.se, s.df, "greater")
        lpu = P.log_p_t((s.qbar - hi) / s.se, s.df, "less")
        dl, du = _decide(lpl, alpha), _decide(lpu, alpha)
        eq = dl == "reject" and du == "reject"
        return {"status": "ok", "type": "equivalence", "lower": lo, "upper": hi, "alpha": alpha,
                "log_p_lower": lpl, "log_p_upper": lpu, "p_lower": math.exp(lpl), "p_upper": math.exp(lpu),
                "log_p_tost": max(lpl, lpu), "p_tost": math.exp(max(lpl, lpu)), "ci_level": 1.0 - 2.0 * alpha,
                "ci_low": P._inf(s.qbar - crit * s.se), "ci_high": P._inf(s.qbar + crit * s.se),
                "lower_test": dl, "upper_test": du, "equivalent": eq,
                "decision": "equivalence demonstrated (both one-sided pooled tests reject)" if eq else
                ("at the decision boundary: not demonstrated" if "boundary" in (dl, du) else
                 "equivalence not demonstrated")}
    higher = mg["direction"] == "higher_better"
    lp = P.log_p_t((s.qbar - mg["margin"]) / s.se, s.df, "greater" if higher else "less")
    d = _decide(lp, alpha)
    return {"status": "ok", "type": "noninferiority", "margin": mg["margin"], "direction": mg["direction"],
            "alpha": alpha, "log_p": lp, "p": math.exp(lp), "bound_level": 1.0 - alpha,
            "decision_bound": P._inf(s.qbar - crit * s.se if higher else s.qbar + crit * s.se),
            "result": d, "noninferior": d == "reject",
            "decision": "noninferiority demonstrated" if d == "reject" else
            ("at the decision boundary: not demonstrated" if d == "boundary" else
             "noninferiority not demonstrated (not evidence of inferiority)")}


def adjust_log_p(log_ps: Sequence[float | None], method: str) -> list[float | None]:
    """Holm / Bonferroni adjusted p values on the natural-log scale (identical to R p.adjust on the p scale where p is
    representable); None entries (withheld contrasts) are not part of the family."""
    idx = [i for i, x in enumerate(log_ps) if x is not None]
    k = len(idx)
    out: list[float | None] = [None] * len(log_ps)
    if method == "none":
        for i in idx:
            out[i] = log_ps[i]
        return out
    if method == "bonferroni":
        for i in idx:
            out[i] = min(0.0, math.log(k) + log_ps[i])
        return out
    order = sorted(idx, key=lambda i: log_ps[i])
    run = -math.inf
    for r, i in enumerate(order):
        v = min(0.0, math.log(k - r) + log_ps[i])
        run = max(run, v)
        out[i] = run
    return out


def _resolve(weights: Mapping[str, float], lookup: Mapping[str, int], k: int) -> tuple[np.ndarray, list[str]]:
    L = np.zeros(k)
    unknown = []
    for t, w in weights.items():
        if t not in lookup:
            unknown.append(t)
            continue
        L[lookup[t]] += w
    return L, unknown


def compute(key: str, vp: P.VectorPool, terms_r: Sequence[str], display: Sequence[str],
            contrast_specs: Sequence[Mapping[str, Any]], joint_specs: Sequence[Mapping[str, Any]], adjust: str,
            level: float, *, transform=None, identities: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """The `custom` block of a pooled record. `transform(s) -> dict|None` back-transforms a pooled scalar (ratio
    scales). Validation errors give typed refused entries (the rest of the record is unaffected)."""
    out: dict[str, Any] = {"version": CUSTOM_VERSION, "adjust": adjust, "level": level, "basis": list(terms_r),
                           "term_identities": identities or [], "contrasts": [], "joint_tests": [],
                           "notes": ["Custom contrasts: L'theta pooled from the same per-imputation estimates and "
                                     "covariances (within L'Ubar L, between L'B L, total L'T L); Barnard-Rubin df with "
                                     "the route's complete-data df.",
                                     f"Multiplicity: {adjust} over the family of custom contrast tests "
                                     "(each with its own sidedness); margin decisions and joint tests are not "
                                     "adjusted."]}
    k = len(terms_r)
    lookup = {**{t: i for i, t in enumerate(terms_r)}, **{d: i for i, d in enumerate(display)}}
    Ls: dict[str, np.ndarray] = {}
    pools: list[tuple[dict[str, Any], P.ScalarPool | None]] = []
    for c in contrast_specs:
        entry: dict[str, Any] = {"id": c["id"], "label": c["label"], "null": c["null"], "alternative": c["alternative"]}
        if c.get("basis") is not None and list(c["basis"]) != list(terms_r):
            entry.update(status="refused", capability_id="i07.contrast.basis",
                         reason=_why("i07.contrast.basis")[0], alternative_action=_why("i07.contrast.basis")[1])
            pools.append((entry, None))
            continue
        L, unknown = _resolve(c["weights"], lookup, k)
        if unknown:
            entry.update(status="refused", capability_id="i07.contrast.unknown_term", unknown_terms=unknown,
                         reason=_why("i07.contrast.unknown_term")[0],
                         alternative_action=_why("i07.contrast.unknown_term")[1])
            pools.append((entry, None))
            continue
        if not np.any(L != 0.0):
            entry.update(status="refused", capability_id="i07.contrast.invalid_spec",
                         reason="the weights cancel to the zero vector")
            pools.append((entry, None))
            continue
        Ls[c["id"]] = L
        s = P.contrast(vp, L, null=c["null"], alternative=c["alternative"], level=level)
        _one_sided_interval(s, c["alternative"])
        entry["weights"] = {terms_r[i]: float(L[i]) for i in range(k) if L[i] != 0.0}
        entry["weights_display"] = {display[i]: float(L[i]) for i in range(k) if L[i] != 0.0}
        entry.update(s.to_dict())
        entry["interval"] = ("two-sided" if c["alternative"] == "two.sided" else
                             f"one-sided ({c['alternative']})")
        if transform is not None and s.ok:
            tr = transform(s)
            if tr:
                entry["ratio"] = tr
        if c.get("margin"):
            entry["margin_decision"] = margin_decision(s, c["margin"])
        pools.append((entry, s))
    lps = [s.log_p if (s is not None and s.ok) else None for _, s in pools]
    adj = adjust_log_p(lps, adjust)
    for (entry, s), la in zip(pools, adj):
        if la is not None:
            entry["log_p_adjusted"] = la
            entry["p_adjusted"] = math.exp(la)
            entry["adjustment"] = adjust
        out["contrasts"].append(entry)
    out["family_size"] = sum(1 for x in lps if x is not None)
    for j in joint_specs:
        out["joint_tests"].append(_joint(key, vp, j, Ls, lookup, terms_r, k))
    return out


def _joint(key: str, vp: P.VectorPool, j: Mapping[str, Any], Ls: Mapping[str, np.ndarray],
           lookup: Mapping[str, int], terms_r: Sequence[str], k: int) -> dict[str, Any]:
    entry: dict[str, Any] = {"id": j["id"], "label": j["label"], "method": j["method"], "rows": list(j["rows"])}
    rows = []
    for r in j["rows"]:
        if r in Ls:
            rows.append(Ls[r])
        elif r in lookup:
            e = np.zeros(k)
            e[lookup[r]] = 1.0
            rows.append(e)
        else:
            entry.update(status="refused", capability_id="i07.joint.invalid",
                         reason=f"row {r!r} is neither a pooled coefficient nor a defined (valid) contrast")
            return entry
    R = np.vstack(rows)
    if np.linalg.matrix_rank(R) < R.shape[0]:
        entry.update(status="refused", capability_id="i07.joint.rank_deficient",
                     reason=_why("i07.joint.rank_deficient")[0])
        return entry
    null = np.zeros(R.shape[0]) if j.get("null") is None else np.asarray(j["null"], dtype=float)
    entry["null"] = [float(x) for x in null]
    entry["matrix"] = [{terms_r[i]: float(row[i]) for i in range(k) if row[i] != 0.0} for row in R]
    Q = vp.Q @ R.T
    U = np.einsum("rj,ijk,sk->irs", R, vp.U, R)
    U = (U + np.transpose(U, (0, 2, 1))) / 2.0
    if j["method"] == "D1":
        w = P.d1(Q, U, vp.df_com, null=null, tested=list(j["rows"]))
    else:
        if key in NO_D2_KEYS:
            entry.update(status="refused", capability_id="i07.joint.d2_quasi", reason=_why("i07.joint.d2_quasi")[0])
            return entry
        stats_ = []
        for i in range(Q.shape[0]):
            d = Q[i] - null
            try:
                stats_.append(float(d @ np.linalg.solve(U[i], d)))
            except np.linalg.LinAlgError:
                entry.update(status="nonestimable", reason="singular_ubar",
                             message=f"the complete-data covariance of the tested rows is singular in imputation "
                                     f"{i + 1}")
                return entry
        w = P.d2(stats_, R.shape[0])
        w.tested = list(j["rows"])
        entry["statistics"] = stats_
    entry.update(w.to_dict())
    entry["method"] = j["method"]
    if w.reason in P.REASONS and w.status != "ok":
        entry["message"] = P.REASONS[w.reason]
    return entry


def complete_case(vec: Sequence[float], V: np.ndarray, df: float, terms_r: Sequence[str], display: Sequence[str],
                  contrast_specs: Sequence[Mapping[str, Any]], adjust: str, level: float) -> list[dict[str, Any]]:
    """The same custom contrasts on the complete-case fit (single fit: t on the complete-data df, or z), for the
    complete-case comparator of the sensitivity tab (a different sample, labelled there)."""
    k = len(terms_r)
    lookup = {**{t: i for i, t in enumerate(terms_r)}, **{d: i for i, d in enumerate(display)}}
    b = np.asarray(vec, dtype=float)
    out, lps = [], []
    for c in contrast_specs:
        e: dict[str, Any] = {"id": c["id"], "label": c["label"], "null": c["null"], "alternative": c["alternative"]}
        L, unknown = _resolve(c["weights"], lookup, k)
        if unknown or not np.any(L != 0.0):
            e.update(status="refused", capability_id="i07.contrast.unknown_term", unknown_terms=unknown)
            out.append(e)
            lps.append(None)
            continue
        est = float(L @ b)
        var = float(L @ V @ L)
        if not (math.isfinite(est) and math.isfinite(var) and var > 0):
            e.update(status="nonestimable", reason="nonfinite")
            out.append(e)
            lps.append(None)
            continue
        se = math.sqrt(var)
        stat = (est - c["null"]) / se
        lp = P.log_p_t(stat, df, c["alternative"])
        alt = c["alternative"]
        crit = P.t_quantile(1 - (1 - level) / 2 if alt == "two.sided" else level, df)
        e.update(status="ok", estimate=est, se=se, df=P._inf(df), stat=stat, log_p=lp, p=math.exp(lp),
                 ci_low=P._inf(est - crit * se) if alt != "less" else "-Inf",
                 ci_high=P._inf(est + crit * se) if alt != "greater" else "Inf")
        out.append(e)
        lps.append(lp)
    for e, la in zip(out, adjust_log_p(lps, adjust)):
        if la is not None:
            e["log_p_adjusted"], e["p_adjusted"], e["adjustment"] = la, math.exp(la), adjust
    return out
