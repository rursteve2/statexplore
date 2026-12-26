"""Measurement quality of reflective CFA models (workstream meas, v1.7.0 group D): model-based composite reliability
(omega), average variance extracted (AVE), HTMT / HTMT2, residual-correlation and cross-loading diagnostics.

Two independent routes, shown side by side in the contract:
  * semTools 0.5-10 in R (compRelSEM, AVE, htmt) inside the `measurement_quality` output block;
  * the formulas below, recomputed in Python from the matrices of the same fit (lavInspect "est", "implied",
    "sampstat"); `check` records the largest absolute difference.

Scope rules (never silently widened):
  * only measurement models (factors measured by observed indicators, no regressions, no second-order factors);
    anything else gets a typed "not computed" record with the reason, never a number;
  * the simplified formulas omega = (sum l)^2 psi / ((sum l)^2 psi + sum theta) and AVE = mean of standardized
    loadings^2 are used ONLY for factors with simple structure (no cross-loading indicator) and uncorrelated residuals;
    otherwise the general matrix formula is reported and labelled, and AVE is not computed for a factor with a
    cross-loading indicator;
  * factors whose standardized loadings have mixed signs get no unit-weight omega (the unit-weight composite is not
    the scale score until the item direction is mapped; see the preflight reverse-scored mapping);
  * ordered indicators: values are on the continuous LATENT-RESPONSE scale (polychoric correlations), except the
    Green & Yang (2009) omega, which is on the observed ordinal composite scale; each value carries its scale label.
No validity verdict is produced: no cut-offs, no "valid" / "established" wording; the numbers are descriptions.
"""
from __future__ import annotations

import math
from typing import Any, Sequence

from ...core.schema import Table
from . import engine as E
from .model import SemModel

QUALITY_SCHEMA = "sx-sem-quality/1"
CHECK_TOL = 1e-8          # semTools vs formula from the same estimates (same arithmetic, different code)

DEFINITIONS = {
    "omega": "Model-based composite reliability (omega; McDonald 1999; Bentler 1968) of the unit-weighted sum of a "
             "factor's indicators: the share of the composite's variance due to the common factor(s), "
             "w' Lambda Phi Lambda' w / w' Sigma w with w = 1 for the factor's items. With simple structure and "
             "uncorrelated residuals this equals (sum lambda)^2 psi / ((sum lambda)^2 psi + sum theta).",
    "denominator": "omega_implied uses the model-implied variance of the composite (Sigma-hat); omega_observed uses "
                   "the observed (saturated) variance (semTools default, obs.var = TRUE). They coincide only when "
                   "the model reproduces the item covariances exactly.",
    "ave": "Average variance extracted (Fornell & Larcker 1981; semTools AVE): the share of the indicators' total "
           "variance reproduced by their factor, sum(lambda^2 psi) / sum(sigma_ii) (= the mean squared "
           "standardized loading under simple structure). Denominator: model-implied item variances (ave_implied) "
           "or observed item variances (ave_observed, semTools default). Not defined for an indicator that loads "
           "on more than one factor.",
    "htmt": "Heterotrait-monotrait ratio (Henseler, Ringle & Sarstedt 2015): mean absolute correlation between "
            "items of two factors divided by the geometric mean of the mean absolute within-factor item "
            "correlations (arithmetic means). HTMT2 (Roemer, Schuberth & Henseler 2021) uses geometric means "
            "throughout. Computed from the fit's sample correlations of each group.",
    "item_direction": "Every value is for the items as analysed: a reverse-worded item must be reverse-scored "
                      "(Derived variables) before it enters a unit-weighted composite; mixed signs of the "
                      "standardized loadings within a factor block the unit-weight omega.",
    "scale_continuous": "observed item scale (continuous indicators)",
    "scale_latent_response": "latent-response scale: computed from polychoric correlations of the ordered items "
                             "(the continuous responses assumed to underlie the categories), not from the item "
                             "scores",
    "scale_ordinal_composite": "observed ordinal composite scale (Green & Yang 2009 formula 21, semTools "
                               "ord.scale = TRUE): reliability of the actual sum of the category codes",
}
LIMITATIONS = [
    "These are descriptions of the fitted measurement model in this sample; they do not establish the validity of a "
    "scale, its reliability in other populations, or that it is a validated clinical measure.",
    "omega and AVE depend on the model being correctly specified (no omitted cross-loadings or residual "
    "covariances); check the residual correlations and the exploratory cross-loading prompts below.",
    "HTMT summarises item correlations; it does not test whether two constructs are distinct. Values are shown "
    "without cut-offs.",
    "Multigroup models: values are per group and use that group's own estimates and sample statistics.",
]


# ---- formulas (plain Python arithmetic: exact with fractions.Fraction inputs) ---------------------------------------

def _mat_quad(w: Sequence[Any], M: Sequence[Sequence[Any]]) -> Any:
    n = len(w)
    return sum(w[i] * M[i][j] * w[j] for i in range(n) for j in range(n))


def common_cov(L: Sequence[Sequence[Any]], Phi: Sequence[Sequence[Any]]) -> list[list[Any]]:
    """Lambda Phi Lambda' (items x items)."""
    p, k = len(L), len(Phi)
    return [[sum(L[i][a] * Phi[a][b] * L[j][b] for a in range(k) for b in range(k)) for j in range(p)]
            for i in range(p)]


def omega_general(L, Phi, Sigma, items: Sequence[int]) -> Any:
    """w' L Phi L' w / w' Sigma w for unit weights on `items` (true-score variance from all common factors)."""
    w = [1 if i in items else 0 for i in range(len(L))]
    return _mat_quad(w, common_cov(L, Phi)) / _mat_quad(w, Sigma)


def omega_factor_only(L, Phi, Sigma, items: Sequence[int], fj: int) -> Any:
    """(sum of the items' loadings on factor fj)^2 psi_jj / w' Sigma w: only factor fj's common variance."""
    s = sum(L[i][fj] for i in items)
    w = [1 if i in items else 0 for i in range(len(L))]
    return s * s * Phi[fj][fj] / _mat_quad(w, Sigma)


def omega_simple(loadings: Sequence[Any], psi: Any, thetas: Sequence[Any]) -> Any:
    """(sum lambda)^2 psi / ((sum lambda)^2 psi + sum theta): simple structure, uncorrelated residuals only."""
    s = sum(loadings)
    return s * s * psi / (s * s * psi + sum(thetas))


def ave(loadings: Sequence[Any], psi: Any, item_vars: Sequence[Any]) -> Any:
    """sum(lambda^2 psi) / sum(sigma_ii) (semTools AVE; Fornell-Larcker with factor variance psi)."""
    return sum(x * x * psi for x in loadings) / sum(item_vars)


def ave_standardized(std_loadings: Sequence[Any]) -> Any:
    """Mean squared standardized loading (simple structure). None when a standardized loading is undefined (e.g. a
    negative latent variance: lavaan returns NA; v170/cfa merge fix, the fit itself is flagged inadmissible)."""
    if any(x is None for x in std_loadings):
        return None
    return sum(x * x for x in std_loadings) / len(std_loadings)


def htmt_parts(R: Sequence[Sequence[Any]], items_a: Sequence[int], items_b: Sequence[int]) -> tuple[Any, Any, Any]:
    """(mean |r| between, mean |r| within A, mean |r| within B), arithmetic means of absolute correlations."""
    het = [abs(R[i][j]) for i in items_a for j in items_b]
    mono = lambda its: [abs(R[i][j]) for x, i in enumerate(its) for j in its[x + 1:]]  # noqa: E731
    ma, mb = mono(items_a), mono(items_b)
    return sum(het) / len(het), sum(ma) / len(ma), sum(mb) / len(mb)


def htmt(R, items_a, items_b) -> float:
    h, a, b = htmt_parts(R, items_a, items_b)
    return float(h) / math.sqrt(float(a) * float(b))


def htmt2(R, items_a, items_b) -> float:
    """Geometric-mean version (Roemer et al. 2021)."""
    gm = lambda xs: math.exp(sum(math.log(abs(float(x))) for x in xs) / len(xs))  # noqa: E731
    het = [R[i][j] for i in items_a for j in items_b]
    ma = [R[i][j] for x, i in enumerate(items_a) for j in items_a[x + 1:]]
    mb = [R[i][j] for x, i in enumerate(items_b) for j in items_b[x + 1:]]
    return gm(het) / math.sqrt(gm(ma) * gm(mb))


def cov2cor(S: Sequence[Sequence[float]]) -> list[list[float]]:
    d = [math.sqrt(float(S[i][i])) for i in range(len(S))]
    return [[float(S[i][j]) / (d[i] * d[j]) for j in range(len(S))] for i in range(len(S))]


# ---- model structure ----------------------------------------------------------------------------------------------

def structure(m: SemModel) -> dict[str, Any]:
    """Per-factor compatibility facts from the model definition (no data)."""
    lat = m.latents()
    obs = set(m.observed())
    loads: dict[str, list[str]] = {f: [] for f in lat}
    for p in m.params:
        if p.op == "=~":
            loads[p.lhs].append(p.rhs)
    n_fac: dict[str, int] = {}
    for f, its in loads.items():
        for it in its:
            n_fac[it] = n_fac.get(it, 0) + 1
    rescov = sorted({tuple(sorted((p.lhs, p.rhs))) for p in m.params
                     if p.op == "~~" and p.lhs != p.rhs and p.lhs in obs and p.rhs in obs})
    regressions = [p.text() for p in m.params if p.op == "~"]
    out = {"factors": {}, "regressions": regressions}
    for f, its in loads.items():
        second = [x for x in its if x in lat]
        cross = [x for x in its if n_fac.get(x, 0) > 1]
        rc = [list(pr) for pr in rescov if pr[0] in its or pr[1] in its]
        ordered = [x for x in its if x in m.options.ordered]
        out["factors"][f] = {"items": its, "second_order": bool(second), "cross_loading_items": cross,
                             "residual_covariances": rc,
                             "scale": ("mixed" if ordered and len(ordered) != len(its) else
                                       "latent_response" if ordered else "continuous")}
    return out


def _not_computed(reason: str) -> dict[str, Any]:
    return {"computed": False, "reason": reason}


def model_reason(m: SemModel) -> str | None:
    st = structure(m)
    if not m.latents():
        return "the model has no factors measured by indicators"
    if st["regressions"]:
        return ("the model contains regressions (" + "; ".join(st["regressions"]) + "): reliability, AVE and HTMT "
                "are computed for measurement models (CFA) only, because semTools uses the total factor variances; "
                "fit the measurement model to obtain them")
    if any(v["second_order"] for v in st["factors"].values()):
        return "second-order factors are not supported for measurement-quality indices in v1.7.0"
    if any(v["scale"] == "mixed" for v in st["factors"].values()):
        return "a factor mixes ordered and continuous indicators; semTools cannot compute reliability for such a " \
               "composite"
    return None


# ---- R block --------------------------------------------------------------------------------------------------------

def r_lines(fit: str = "sx_fit", model: str = "sx_model", target: str = 'sx_blocks[["measurement_quality"]]',
            ordered: bool = False) -> list[str]:
    """R code for the semTools values and the matrices of the fit (assigns `target`). Parameterised so the same code
    runs on a fit to a covariance matrix in the verification tests."""
    L = [
        f"sx_q_fit <- {fit}",
        "sx_q_list <- function(x) if (lavaan::lavInspect(sx_q_fit, \"ngroups\") > 1L) x else list(x)",
        "sx_q_est <- sx_q_list(lavaan::lavInspect(sx_q_fit, \"est\"))",
        "sx_q_imp <- sx_q_list(lavaan::lavInspect(sx_q_fit, \"implied\"))",
        "sx_q_obs <- sx_q_list(lavaan::lavInspect(sx_q_fit, \"sampstat\"))",
        "sx_q_std <- sx_q_list(lavaan::lavInspect(sx_q_fit, \"std\"))",
        "sx_q_mat <- function(x) list(rows = I(rownames(x)), cols = I(colnames(x)), v = I(as.numeric(x)))",
        "sx_q_df <- function(x) { if (is.null(x)) return(NULL);",
        "  if (!is.data.frame(x)) x <- as.data.frame(as.list(x), check.names = FALSE);",
        "  x <- x[, vapply(x, is.numeric, logical(1)), drop = FALSE];",
        "  list(names = I(colnames(x)), rows = I(rownames(x)), v = lapply(x, function(c) I(as.numeric(c)))) }",
        "sx_q_try <- function(expr) tryCatch(expr, error = function(e) list(error = conditionMessage(e)))",
        "sx_q_groups <- lapply(seq_along(sx_q_est), function(g) list(",
        "  lambda = sx_q_mat(sx_q_est[[g]]$lambda), theta = sx_q_mat(sx_q_est[[g]]$theta),",
        "  psi = sx_q_mat(sx_q_est[[g]]$psi), implied = sx_q_mat(sx_q_imp[[g]]$cov),",
        "  observed = sx_q_mat(sx_q_obs[[g]]$cov), std_lambda = sx_q_mat(sx_q_std[[g]]$lambda),",
        f"  htmt = sx_q_try(sx_q_mat(semTools::htmt({model}, sample.cov = sx_q_obs[[g]]$cov, htmt2 = FALSE))),",
        f"  htmt2 = sx_q_try(sx_q_mat(semTools::htmt({model}, sample.cov = sx_q_obs[[g]]$cov, htmt2 = TRUE)))))",
        "sx_q_rel <- function(...) sx_q_try(sx_q_df(semTools::compRelSEM(sx_q_fit, simplify = TRUE, ...)))",
        "sx_q_ave <- function(...) sx_q_try(sx_q_df(semTools::AVE(sx_q_fit, return.df = TRUE, ...)))",
        "sx_q_res <- sx_q_try(unname(lapply(sx_q_list(lavaan::residuals(sx_q_fit, type = \"cor\")),",
        "  function(r) sx_q_mat(r$cov))))",
        "sx_q_eqn <- FALSE",
        "sx_q_mi <- sx_q_try({ sx_q_m <- withCallingHandlers(lavaan::modindices(sx_q_fit, op = \"=~\",",
        "  sort. = FALSE, minimum.value = 0, free.remove = TRUE), warning = function(w)  # v170/cfa merge: the",
        "  if (grepl(\"ignores equality constraints\", conditionMessage(w))) { sx_q_eqn <<- TRUE;",
        "    invokeRestart(\"muffleWarning\") });   # disclosed in the prompts' note instead of a warning",
        "  if (is.null(sx_q_m$group)) sx_q_m$group <- 1L;",
        "  list(lhs = I(sx_q_m$lhs), rhs = I(sx_q_m$rhs), group = I(as.integer(sx_q_m$group)),",
        "       mi = I(sx_q_m$mi), epc = I(sx_q_m$epc), sepc_all = I(sx_q_m$sepc.all), equality_note = sx_q_eqn) })",
        f"{target} <- list(groups = sx_q_groups,",
        "  omega_implied = sx_q_rel(obs.var = FALSE, ord.scale = FALSE),",
        "  omega_observed = sx_q_rel(obs.var = TRUE, ord.scale = FALSE),",
    ]
    if ordered:
        L.append("  omega_ordinal_composite = sx_q_rel(obs.var = TRUE, ord.scale = TRUE),")
    L += ["  ave_implied = sx_q_ave(obs.var = FALSE), ave_observed = sx_q_ave(obs.var = TRUE),",
          "  residual_cor = sx_q_res, cross_loading_mi = sx_q_mi)"]
    return L


def _block_r(ctx: E.Ctx) -> list[str]:
    if model_reason(ctx.model) or ctx.preflight.saturated_unavailable:
        return ['sx_blocks[["measurement_quality"]] <- list(skipped = TRUE)']
    return r_lines(ordered=bool(ctx.model.options.ordered))


def _mat(raw: Any, back: dict[str, str]) -> dict[str, Any] | None:
    if not isinstance(raw, dict) or "v" not in raw:
        return None
    rows = [back.get(x, x) for x in E._l(raw.get("rows"))]
    cols = [back.get(x, x) for x in E._l(raw.get("cols"))]
    v = E._l(raw["v"])
    nr = len(rows)
    return {"rows": rows, "cols": cols, "m": [[v[j * nr + i] for j in range(len(cols))] for i in range(nr)]}


def _df(raw: Any, back: dict[str, str]) -> Any:
    """semTools data frame (rows = groups) -> {factor: [value per group]}; an error dict is kept."""
    if not isinstance(raw, dict):
        return None
    if "error" in raw:
        return {"error": str(raw["error"])}
    out = {}
    for name, col in (raw.get("v") or {}).items():
        out[back.get(name, name)] = [None if x is None else float(x) for x in E._l(col)]
    return out


def compute(groups: list[dict[str, Any]], m: SemModel, group_labels: Sequence[str] = ()) -> dict[str, Any]:
    """Python recomputation per group from the matrices of the fit + compatibility rules."""
    st = structure(m)
    lat = m.latents()
    out_groups = []
    for gi, g in enumerate(groups):
        Lm, Th, Ps, Si, So, Ls = (g[k] for k in ("lambda", "theta", "psi", "implied", "observed", "std_lambda"))
        items = Lm["rows"]
        facs = Lm["cols"]
        idx = {n: i for i, n in enumerate(items)}
        pidx = {n: i for i, n in enumerate(Ps["rows"])}
        L = Lm["m"]
        Phi = [[Ps["m"][pidx[a]][pidx[b]] for b in facs] for a in facs]
        # implied / observed matrices in lambda row order
        reorder = lambda M: [[M["m"][M["rows"].index(a)][M["cols"].index(b)] for b in items] for a in items]  # noqa
        Simp, Sobs = reorder(Si), reorder(So)
        Rob = cov2cor(Sobs)
        per = {}
        for f in lat:
            info = st["factors"][f]
            its = [idx[x] for x in info["items"]]
            fj = facs.index(f)
            std = [Ls["m"][Ls["rows"].index(x)][Ls["cols"].index(f)] for x in info["items"]]
            rec: dict[str, Any] = {"items": info["items"], "scale": info["scale"],
                                   "std_loadings": dict(zip(info["items"], std)),
                                   "cross_loading_items": info["cross_loading_items"],
                                   "residual_covariances": info["residual_covariances"]}
            simple = not info["cross_loading_items"] and not info["residual_covariances"]
            neg = [x for x, s in zip(info["items"], std) if s is not None and s < 0]
            if len(its) < 2:
                rec["omega"] = rec["ave"] = _not_computed("a single-indicator factor has no composite")
            elif neg and len(neg) < len(its):
                rec["omega"] = _not_computed(
                    "mixed item direction: negative standardized loading(s) for " + ", ".join(neg) + "; "
                    "reverse-score these items (Derived variables) before a unit-weighted composite is described")
            else:
                rec["omega"] = {"computed": True,
                                "formula": "simple" if simple else "general",
                                "formula_note": ("simplified formula valid: simple structure, uncorrelated "
                                                 "residuals") if simple else
                                ("general matrix formula w' L Phi L' w / w' Sigma w: "
                                 + ("cross-loading items " + ", ".join(info["cross_loading_items"]) +
                                    " (true-score variance includes the other factor); " if
                                    info["cross_loading_items"] else "")
                                 + ("residual covariances enter the denominator" if info["residual_covariances"]
                                    else "")),
                                "omega_implied": omega_general(L, Phi, Simp, its),
                                "omega_observed": omega_general(L, Phi, Sobs, its),
                                # this factor's common variance only (equals omega_implied under simple structure)
                                "omega_factor_only_implied": omega_factor_only(L, Phi, Simp, its, fj)}
                if info["cross_loading_items"]:
                    rec["omega"]["composite_note"] = (
                        "composite omega: the true-score variance of the unit-weighted composite includes the "
                        "other factor(s) through the cross-loading item(s); omega_factor_only_implied counts only "
                        f"{f}'s contribution")
                if simple:
                    rec["omega"]["omega_simple_formula"] = omega_simple(
                        [L[i][fj] for i in its], Phi[fj][fj], [Th["m"][Th["rows"].index(items[i])]
                                                               [Th["cols"].index(items[i])] for i in its])
            if len(its) >= 2:
                if info["cross_loading_items"]:
                    rec["ave"] = _not_computed("AVE is not defined when an indicator loads on more than one factor "
                                               "(" + ", ".join(info["cross_loading_items"]) + ")")
                else:
                    lam = [L[i][fj] for i in its]
                    rec["ave"] = {"computed": True,
                                  "ave_implied": ave(lam, Phi[fj][fj], [Simp[i][i] for i in its]),
                                  "ave_observed": ave(lam, Phi[fj][fj], [Sobs[i][i] for i in its]),
                                  "ave_standardized_loadings": ave_standardized(std),
                                  "note": "item R-squared average; residual covariances do not enter AVE" if
                                  info["residual_covariances"] else "simple structure"}
            per[f] = rec
        pairs = []
        for a in range(len(lat)):
            for b in range(a + 1, len(lat)):
                ia = [idx[x] for x in st["factors"][lat[a]]["items"]]
                ib = [idx[x] for x in st["factors"][lat[b]]["items"]]
                shared = sorted(set(ia) & set(ib))
                if len(ia) < 2 or len(ib) < 2 or shared:
                    pairs.append({"factors": [lat[a], lat[b]], "computed": False,
                                  "reason": "HTMT needs two factors with at least two items each and no shared "
                                            "(cross-loading) item"})
                    continue
                h, ma, mb = htmt_parts(Rob, ia, ib)
                allit = ia + ib
                neg = sorted({(items[i], items[j]) for x, i in enumerate(allit) for j in allit[x + 1:]
                              if Rob[i][j] < 0})
                pairs.append({"factors": [lat[a], lat[b]], "computed": True, "htmt": htmt(Rob, ia, ib),
                              "htmt2": htmt2(Rob, ia, ib), "mean_heterotrait": h, "mean_monotrait": [ma, mb],
                              "scale": st["factors"][lat[a]]["scale"],
                              "negative_correlations": [list(x) for x in neg]})
        out_groups.append({"group": group_labels[gi] if gi < len(group_labels) else "", "factors": per,
                           "htmt": pairs})
    return {"groups": out_groups}


def _parse(raw: Any, ctx: E.Ctx) -> dict[str, Any]:
    m = ctx.model
    reason = model_reason(m)
    base = {"schema": QUALITY_SCHEMA, "definitions": DEFINITIONS, "limitations": LIMITATIONS,
            "structure": structure(m)}
    # v171/pre: the item statistics need every observed covariance
    if getattr(getattr(ctx, "preflight", None), "saturated_unavailable", False):
        reason = reason or E.FIT_UNAVAILABLE.split(":", 1)[1].strip().split(".")[0]
    if reason:
        return {**base, "computed": False, "reason": reason}
    back = ctx.binding.names.from_r
    groups = []
    for g in E._l(raw.get("groups")):
        groups.append({k: _mat(g.get(k), back) for k in ("lambda", "theta", "psi", "implied", "observed",
                                                         "std_lambda", "htmt", "htmt2")})
    labels = list(ctx.binding.group_labels) if ctx.binding.group_labels else [""]
    out = {**base, "computed": True, "groups_raw": groups,
           "semtools": {k: _df(raw.get(k), back) for k in ("omega_implied", "omega_observed",
                                                            "omega_ordinal_composite", "ave_implied",
                                                            "ave_observed")},
           "residual_cor": [_mat(x, back) for x in E._l(raw.get("residual_cor"))]
           if isinstance(raw.get("residual_cor"), list) else raw.get("residual_cor"),
           "cross_loading_mi": _mi(raw.get("cross_loading_mi"), back, labels)}
    out.update(compute(groups, m, labels))
    out["check"] = _check(out, labels)
    return out


def _mi(raw: Any, back: dict[str, str], labels: Sequence[str]) -> Any:
    if not isinstance(raw, dict) or "error" in (raw or {}):
        return raw
    rows = E._cols(raw)
    out = []
    for r in rows:
        g = int(r.get("group") or 1)
        out.append({"factor": back.get(r["lhs"], r["lhs"]), "item": back.get(r["rhs"], r["rhs"]),
                    "group": labels[g - 1] if 0 < g <= len(labels) else "", "mi": r.get("mi"), "epc": r.get("epc"),
                    "sepc_all": r.get("sepc_all")})
    note = ("exploratory prompts only: a large modification index suggests where the model may be "
            "misspecified; adding a cross-loading changes the model and needs a substantive reason and "
            "a new confirmation sample")
    if raw.get("equality_note") is True or raw.get("equality_note") == [True]:     # v170/cfa review round 1 (P4)
        note += ("; the model has equality constraints: these indices do not consider releasing them (lavaan "
                 "modindices ignores equality constraints; a score test is needed)")
    return {"note": note, "rows": out}


def _check(q: dict[str, Any], labels: Sequence[str]) -> dict[str, Any]:
    """semTools vs the formulas recomputed from the same estimates (largest absolute difference)."""
    worst, compared = 0.0, 0
    st = q["semtools"]
    for gi, g in enumerate(q["groups"]):
        for f, rec in g["factors"].items():
            for key, sub, name in (("omega_implied", "omega", "omega_implied"),
                                   ("omega_observed", "omega", "omega_observed"),
                                   ("ave_implied", "ave", "ave_implied"), ("ave_observed", "ave", "ave_observed")):
                r = rec.get(sub) or {}
                col = (st.get(key) or {}).get(f) if isinstance(st.get(key), dict) else None
                if not r.get("computed") or not col or gi >= len(col) or col[gi] is None:
                    continue
                worst = max(worst, abs(float(r[name]) - col[gi]))
                compared += 1
        for gi2, pair in enumerate(g["htmt"]):
            if not pair.get("computed"):
                continue
            for k in ("htmt", "htmt2"):
                M = q["groups_raw"][gi][k]
                if not M:
                    continue
                a, b = pair["factors"]
                worst = max(worst, abs(pair[k] - M["m"][M["rows"].index(b)][M["cols"].index(a)]))
                compared += 1
    return {"compared": compared, "max_abs_diff": worst, "tolerance": CHECK_TOL,
            "agree": compared > 0 and worst <= CHECK_TOL}


def _applies(m: SemModel) -> bool:
    return bool(m.latents())


E.register_block(E.OutputBlock("measurement_quality", _block_r, _parse, _applies, packages=("semTools",)))


# ---- tables ---------------------------------------------------------------------------------------------------------

def _fmt_scale(s: str) -> str:
    return {"continuous": "observed item scale", "latent_response": "latent-response scale (polychoric)"}.get(s, s)


def tables(c: dict[str, Any]) -> list[Table]:
    q = (c.get("blocks") or {}).get("measurement_quality")
    if not isinstance(q, dict) or "schema" not in q:
        return []
    if not q.get("computed"):
        return [Table("Measurement quality", ["status"], [["not computed: " + q.get("reason", "")]])]
    rows = []
    ord_omega = (q["semtools"] or {}).get("omega_ordinal_composite") or {}
    for gi, g in enumerate(q["groups"]):
        for f, rec in g["factors"].items():
            om, av = rec["omega"], rec["ave"]
            rows.append([g["group"], f, ", ".join(rec["items"]), _fmt_scale(rec["scale"]),
                         om.get("omega_implied") if om.get("computed") else None,
                         om.get("omega_observed") if om.get("computed") else None,
                         (ord_omega.get(f) or [None] * (gi + 1))[gi] if isinstance(ord_omega, dict) and
                         "error" not in ord_omega else None,
                         av.get("ave_implied") if av.get("computed") else None,
                         om.get("omega_factor_only_implied") if om.get("computed") else None,
                         (om.get("formula") + ("; " + om["composite_note"] if om.get("composite_note") else ""))
                         if om.get("computed") else "not computed: " + om["reason"],
                         "" if av.get("computed") else "AVE not computed: " + av["reason"]])
    out = [Table("Measurement quality (reliability and AVE)",
                 ["group", "factor", "items", "scale", "composite omega (implied denominator)",
                  "composite omega (observed denominator)", "omega (ordinal composite scale)", "AVE",
                  "omega, this factor's variance only (implied)", "formula", "note"], rows,
                 notes=" | ".join([q["definitions"]["omega"], q["definitions"]["denominator"],
                                   q["definitions"]["ave"], q["definitions"]["item_direction"]] + q["limitations"]))]
    def _hnote(p: dict[str, Any]) -> str:
        if not p.get("computed"):
            return p.get("reason", "")
        if p.get("negative_correlations"):
            return ("absolute values used; negative correlations between " +
                    ", ".join("/".join(x) for x in p["negative_correlations"]) +
                    ": check the item coding (HTMT assumes consistently coded items)")
        return ""

    hrows = [[g["group"], " / ".join(p["factors"]),
              _fmt_scale(p.get("scale") or q["structure"]["factors"][p["factors"][0]]["scale"]),
              p.get("htmt"), p.get("htmt2"), _hnote(p)] for g in q["groups"] for p in g["htmt"]]
    if hrows:
        out.append(Table("HTMT (heterotrait-monotrait ratio)", ["group", "factors", "scale", "HTMT", "HTMT2", "note"],
                         hrows, notes=q["definitions"]["htmt"] + " For ordered items the correlations are "
                         "polychoric (latent-response scale). No cut-off is applied."))
    mi = q.get("cross_loading_mi")
    if isinstance(mi, dict) and mi.get("rows"):
        top = sorted(mi["rows"], key=lambda r: -(r["mi"] or 0))[:10]
        out.append(Table("Cross-loading prompts (exploratory)", ["group", "factor", "item", "MI", "EPC", "sEPC"],
                         [[r["group"], r["factor"], r["item"], r["mi"], r["epc"], r["sepc_all"]] for r in top],
                         notes=mi["note"]))
    res = q.get("residual_cor")
    if isinstance(res, list):
        rr = []
        for gi, M in enumerate(res):
            if not M:
                continue
            n = len(M["rows"])
            cells = [(abs(M["m"][i][j]), M["rows"][i], M["cols"][j], M["m"][i][j]) for i in range(n)
                     for j in range(i)]
            for _a, r1, r2, v in sorted(cells, reverse=True)[:5]:
                rr.append([q["groups"][gi]["group"] if gi < len(q["groups"]) else "", r1, r2, v])
        if rr:
            out.append(Table("Largest residual correlations", ["group", "item", "item", "residual correlation"], rr,
                             notes="observed minus model-implied correlation; a large value marks an item pair the "
                                   "model reproduces poorly (diagnostic only)"))
    return out


E.TABLE_BUILDERS.append(tables)
