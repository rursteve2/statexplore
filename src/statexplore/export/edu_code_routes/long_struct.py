"""'Your analysis in R' for the v1.6.0 longitudinal routes (workstream F, L06-L08; registered through
extensions/ws_long, hook EDU_CODE_ROUTES). Concise, copy/export only (never executed by the app).

The code is generated from the RECORDED StructuredModel of the result (inputs.model of the workspace route; an Analysis
Builder result is rebuilt from its recorded options and the growth-basis constants written in its recorded script) with
the real variable names:
  - growth bases as small named R functions holding the recorded constants (origin, knots, boundary knots), e.g.
    week_after_4 <- function(t) pmax(t - (4), 0), so model.matrix builds the same columns;
  - lme4 / lmerTest and glmer fits: the workstream E generator (edu_code_routes.mixed_struct.structured) with the basis
    functions added; within-between models add the within / between / contextual contrasts (lmerTest::contest1D, or
    Wald z for GLMMs);
  - residual covariance: mmrm with the app's control (mmrm_control(method, optimizer_control = list(factr = 1e5,
    pgtol = 0))), occasions built from the sorted distinct times (never the row order), the continuous-time AR(1) as
    sp_exp on the actual times; nlme::gls varIdent; nlme::lme with corAR1 / corCAR1;
  - nonlinear growth: nlme::nlme with stats::getInitial start values and the app's nlmeControl (recorded PNLS fallback).
Every setting that changes the numbers is reproduced, so the status is EXACT_EQUIVALENT (tests/test_v160_long_educode.py
replays each engine in a fresh Rscript). The growth curve / derivative tables, plots and trace data are not part of the
concise code (Full reproducibility code).
"""
from __future__ import annotations

import dataclasses
import re

from .common import RecordError, RecordView, begin, data_block, num, r_str

EX = "EXACT_EQUIVALENT"
NA = "NOT_AVAILABLE"
MMRM_CONTROL = "optimizer_control = list(factr = 1e5, pgtol = 0)"


def _builder_model(rv: RecordView):
    """Rebuild the StructuredModel of an Analysis Builder result (same construction as long_struct.build) from the
    recorded options and the basis constants of the recorded script (never from the current data)."""
    from ...analysis import long_basis as LB
    from ...analysis import long_struct as LS
    from ...analysis import model_builder as MB

    o = rv.options
    try:
        y, t, s = rv.one("outcome"), rv.one("time"), rv.one("subject")
        form = o["form"]
    except KeyError as e:
        raise RecordError(f"option {e} was not recorded with this result") from None
    tfs = re.findall(r"# growth basis (\S+)", getattr(rv.result, "script", "") or "")
    if not tfs:
        raise RecordError("the recorded script carries no growth basis")
    parsed = [LB.parse(tf) for tf in tfs]
    origin = next((p["origin"] for p in parsed if p["kind"] in ("linear", "quadratic")), 0.0)
    bnd = next((p["boundary"] for p in parsed if p["kind"] in ("ns", "bs")), None)
    deg = next((p["degree"] for p in parsed if p["kind"] == "bs"), 3)
    knots = sorted(LS._nums_text(o.get("knots")))
    toks_tf = LS.growth_tfs(form, float(origin), knots, bnd, deg)
    if sorted(toks_tf) != sorted(tfs):
        raise RecordError("the recorded growth basis does not match the recorded options")
    toks = [MB.Tok(t, tf) for tf in toks_tf]
    fixed: list = [MB.term(k) for k in toks]
    for v in rv.names("covariates"):
        if MB.term(MB.Tok(v)) not in fixed:
            fixed.append(MB.term(MB.Tok(v)))
    for v in rv.names("by"):
        if MB.term(MB.Tok(v)) not in fixed:
            fixed.append(MB.term(MB.Tok(v)))
        fixed += [MB.term(MB.Tok(v), k) for k in toks]
    rnd: tuple = ()
    random = o.get("random", "intercept")
    if random != "none":
        slopes = () if random == "intercept" else (toks[0],) if random == "linear" else tuple(toks)
        rnd = (MB.RandomBlock((s,), True, slopes, True),)
    resid = o.get("residual") or "none"
    growth = {"time": t, "units": str(o.get("units") or ""), "origin": float(origin), "form": form, "knots": knots,
              "boundary": bnd, "degree": int(deg), "subject": s, "tokens": toks_tf}
    return MB.StructuredModel(outcome=y, fixed=tuple(fixed), random=rnd, method=o.get("method"),
                              inference=o.get("inference"), growth=growth,
                              residual=None if resid == "none" else {"structure": resid, "subject": s, "time": t})


def model_of(rv: RecordView):
    from ...analysis import model_builder as MB

    d = rv.inputs.get("model")
    if isinstance(d, dict):
        try:
            return MB.StructuredModel.from_dict(d)
        except (TypeError, ValueError) as e:
            raise RecordError(f"the recorded model specification cannot be read ({e})") from None
    return _builder_model(rv)


def _ident(s: str) -> str:
    s = re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_") or "t"
    return s if re.match(r"^[A-Za-z]", s) else f"t_{s}"


def _basis_names(m, nm) -> dict[str, tuple[str, str]]:
    """tf -> (readable R function name, R definition)."""
    from ...analysis import long_basis as LB

    out: dict[str, tuple[str, str]] = {}
    taken = set(nm.r.values())
    tfs = list(dict.fromkeys([k.tf for t in m.fixed for k in t if LB.is_growth(k.tf)]
                             + [k.tf for b in m.random for k in b.slopes if LB.is_growth(k.tf)]))
    var = {k.tf: k.var for t in m.fixed for k in t if LB.is_growth(k.tf)}
    for tf in tfs:
        p = LB.parse(tf)
        base = _ident(nm.r[var[tf]])
        suffix = {"linear": "lin", "quadratic": "sq", "hinge": "after_" + re.sub(r"[^A-Za-z0-9]+", "_", f"{p.get('knot', 0):g}".replace("-", "m")).strip("_"),
                  "ns": f"ns{p.get('j')}", "bs": f"bs{p.get('j')}"}[p["kind"]]
        name, k = f"{base}_{suffix}", 1
        while name in taken:
            k += 1
            name = f"{base}_{suffix}{k}"
        taken.add(name)
        body = LB.r_def(tf).split(" <- ", 1)[1]
        out[tf] = (name, f"{name} <- {body}")
    return out


def _rename(text: str, basis: dict[str, tuple[str, str]]) -> str:
    from ...analysis import long_basis as LB

    for tf, (name, _) in basis.items():
        text = text.replace(LB.fname(tf) + "(", name + "(")
    return text


def _add_basis(s, m, basis) -> None:
    if not basis:
        return
    from ...analysis import long_basis as LB

    if any(LB.parse(tf)["kind"] in ("ns", "bs") for tf in basis):
        s.need("splines")
    g = m.growth or {}
    s.add("Data", f"# Time basis exactly as StatExplore built it from the declared time {g.get('time', '')} "
                  f"({g.get('units', '')}; origin {num(g.get('origin', 0))}, form {g.get('form', '')}"
                  + (f", knots {', '.join(num(k) for k in g.get('knots') or [])}" if g.get("knots") else "") + "):",
          *[d for _, d in basis.values()])
    s.explain(next(iter(basis.values()))[0], "Each time column is a small function holding the recorded constants "
              "(origin, knots, boundary knots), so new data get exactly the same columns; the schedule comes from the "
              "time values, never from the row order.")


def _wb_contrasts(s, m, nm, glmm: bool, conf: str) -> None:
    if not m.wb:
        return
    for j, d in enumerate(m.wb, 1):
        a, b = (d["within"], d["between"]) if d.get("param", "wb") == "wb" else (d["x"], d["between"])
        sa, sb = nm.s(a), nm.s(b)
        L = {"wb": (f"L_within <- setNames(as.numeric(names(est) == {r_str(nm.r[a])}), names(est))",
                    f"L_between <- setNames(as.numeric(names(est) == {r_str(nm.r[b])}), names(est))",
                    "L_contextual <- L_between - L_within"),
             "mundlak": (f"L_within <- setNames(as.numeric(names(est) == {r_str(nm.r[a])}), names(est))",
                         f"L_contextual <- setNames(as.numeric(names(est) == {r_str(nm.r[b])}), names(est))",
                         "L_between <- L_within + L_contextual")}[d.get("param", "wb")]
        s.add("Results", f"# within / between / contextual effects of {d['x']} ({sa}, {sb}): explicit contrasts L b",
              "est <- lme4::fixef(fit)", *L)
        if glmm:
            s.add("Results", "V <- as.matrix(vcov(fit))",
                  "wb <- t(sapply(list(within = L_within, between = L_between, contextual = L_contextual), function(L) {",
                  f"  e <- sum(L * est); se <- sqrt(drop(t(L) %*% V %*% L)); crit <- qnorm(1 - (1 - {conf}) / 2)",
                  "  c(estimate = e, se = se, z = e / se, p = 2 * pnorm(-abs(e / se)), lower = e - crit * se, "
                  "upper = e + crit * se) }))", "wb   # link scale, Wald z")
        else:
            ddf = "Kenward-Roger" if m.inference == "kenward_roger" else "Satterthwaite"
            s.add("Results", "wb <- t(sapply(list(within = L_within, between = L_between, contextual = L_contextual),",
                  f"  function(L) unlist(lmerTest::contest1D(fit, L, ddf = {r_str(ddf)}, confint = TRUE, "
                  f"level = {conf}))))", "wb   # estimate, SE, df, t, CI and p of each contrast")
        s.explain("L_contextual", "The contextual effect is the explicit contrast between - within, with its SE from "
                  "the full fixed-effect covariance (an association, not a causal effect).")


_D04_FUN = r"""d04_eligible <- function(e) { e[is.na(e)] <- FALSE; e }
d04_derive <- function(op, x, g, e, weight) {
  x <- as.numeric(x); n <- length(x); ok <- e & !is.na(x)
  if (op == "center_grand" && weight == "observation") { out <- x - mean(x[ok]); out[!e] <- NA_real_; return(out) }
  ge <- e & !is.na(g)
  u <- unique(g[ok & !is.na(g)])
  gi <- match(g, u)
  gm_by <- vapply(seq_along(u), function(i) mean(x[ok & !is.na(gi) & gi == i]), 0)
  gm <- rep(NA_real_, n); sel <- ge & !is.na(gi); gm[sel] <- gm_by[gi[sel]]
  out <- rep(NA_real_, n)
  if (op == "group_mean") { out[ge] <- gm[ge]; return(out) }
  if (op == "center_within") { out[ge] <- x[ge] - gm[ge]; return(out) }
  grand <- if (weight == "observation") mean(x[ok]) else mean(gm_by)
  if (op == "center_grand") { out <- x - grand; out[!e] <- NA_real_; return(out) }
  out[ge] <- gm[ge] - grand
  out
}"""


def _derive_wb(s, rv: RecordView, m, nm) -> None:
    """Within-between models: recompute the D04 within / between columns in R from the recorded derivation (the same
    computation as StatExplore's prepared data: person means over the eligible rows of the whole view, BEFORE the
    complete-case selection), instead of copying the exported values."""
    if not m.wb:
        return
    script = getattr(rv.result, "script", "") or ""
    alias_of = {v.name: a for a, v in rv.by_alias.items()}
    names = list(dict.fromkeys(n for d in m.wb for n in (d.get("within"), d["between"]) if n))
    lines, extra = [], []
    for n in names:
        a = alias_of.get(n)
        hit = re.search(r"^dat\$" + re.escape(a or "?") + r" <- (sx_d04\(.*\))  #", script, re.M) if a else None
        if hit is None:
            raise RecordError(f"the recorded derivation of {n} was not found")

        def sub(mm):
            nme = rv.name_of_alias(mm.group(1))
            extra.append(nme)
            return nm.dollar("your_data", nme)
        rhs = re.sub(r"dat\$(v\d+)", sub, hit.group(1))
        rhs = rhs.replace("sx_d04(", "d04_derive(").replace("sx_elig(", "d04_eligible(").replace("nrow(dat)",
                                                                                                "nrow(your_data)")
        lines.append(f"{nm.dollar('your_data', n)} <- {rhs}")
    for nme in extra:
        if nme not in s.meta.get("data_columns", []):
            s.meta.setdefault("data_columns", []).append(nme)
            nm.add(nme)
    new = []
    for name, body in s.sections:
        if name == "Data":
            out, done = [], False
            for x in body:
                if not done and x.startswith("# Missing data: complete cases"):
                    out += ["# Within / between components recomputed exactly as StatExplore derived them (D04): the "
                            "group means use", "# every eligible row of the data view, before the complete-case "
                            "selection of the model.", *_D04_FUN.split("\n"), *lines]
                    done = True
                out.append(x)
            if not done:
                raise RecordError("no complete-case step to place the derivation before")
            body = out
        new.append((name, body))
    s.sections = new
    s.explain("d04_derive", "The within component is x minus the person's mean over the eligible rows; the between "
              "component is that mean (optionally minus the declared grand mean); computed before missing rows are "
              "dropped, as recorded in the variables' lineage.")


def _lme4_route(rv: RecordView, m):
    """lme4 engines: workstream E's generator on the recorded model, plus the growth basis functions and the
    within-between contrasts."""
    from .mixed_struct import structured

    rv2 = dataclasses.replace(rv, inputs={**rv.inputs, "model": m.to_dict()})
    s = structured(rv2)
    s.route_id = "edu.mixed_longitudinal"
    s.title = s.title.replace("Your analysis in R: ", "Your analysis in R (longitudinal): ")
    from .rsafe import Names

    nm = Names(list(rv.vars))
    basis = _basis_names(m, nm)
    s.sections = [(n, [_rename(x, basis) for x in body]) for n, body in s.sections]
    s.explanation = [(_rename(a, basis), b) for a, b in s.explanation]
    _add_basis(s, m, basis)
    _derive_wb(s, rv, m, nm)
    conf = num(0.95 if not isinstance(rv.options.get("conf"), (int, float)) else rv.options["conf"])
    _wb_contrasts(s, m, nm, m.is_glmm, conf)
    s.meta["omitted"] = ("growth curve / derivative tables, trace data and plots of the StatExplore result (see Full "
                         "reproducibility code)")
    return s


_TITLE = {"mmrm": "repeated-measures model with a residual covariance structure (mmrm)",
          "gls": "generalized least squares with occasion-specific variances (nlme::gls)",
          "lme": "linear mixed model with serially correlated residuals (nlme::lme)",
          "nlme": "nonlinear growth model with a random asymptote (nlme::nlme)"}


def longitudinal(rv: RecordView):
    from ...analysis import long_struct as LS
    from ...analysis import model_builder as MB

    m = model_of(rv)
    eng = m.selected_engine()
    if eng not in _TITLE:
        return _lme4_route(rv, m)
    used = m.variables()
    missing = [v for v in used if v not in rv.vars]
    if missing:
        raise RecordError(f"model variables {missing} are not in the recorded data view")
    s, nm = begin(rv, "edu.mixed_longitudinal", EX, _TITLE[eng])
    D = nm.dollar
    data_block(s, nm, rv, used, complete=used, n_check=rv.n_used,
               rows_note="Long format: one row per subject and time.")
    conf = num(0.95 if not isinstance(rv.options.get("conf"), (int, float)) else rv.options["conf"])
    if eng == "nlme":
        nl = m.nonlinear
        pars = LS.NONLINEAR[nl["model"]]
        s.need("nlme")
        s.add("Data", f"your_data$subject_f <- factor(as.character({D('your_data', nl['subject'])}))")
        s.add("Fit", f"nl_formula <- {nm.s(m.outcome)} ~ {nl['model']}({nm.s(nl['time'])}, {', '.join(pars)})",
              "start <- getInitial(nl_formula, data = your_data)   # self-starting values on the analysed rows",
              "ctl <- function(ptol) nlme::nlmeControl(tolerance = 1e-8, pnlsTol = ptol, msTol = 1e-10, maxIter = 500L,",
              "  pnlsMaxIter = 100L, msMaxIter = 500L)",
              f"fit_at <- function(ptol) nlme::nlme(nl_formula, data = your_data, fixed = {' + '.join(pars)} ~ 1,",
              f"  random = Asym ~ 1 | subject_f, start = start, method = {r_str(m.method)}, control = ctl(ptol))",
              "fit <- tryCatch(fit_at(1e-8), error = function(e) { if (!grepl(\"step halving\", conditionMessage(e))) stop(e)",
              "  fit_at(1e-4) })   # StatExplore's recorded fallback: looser PNLS tolerance, same model")
        s.add("Results", "est <- nlme::fixef(fit); se <- sqrt(diag(vcov(fit)))",
              f"crit <- qnorm(1 - (1 - {conf}) / 2)",
              "cbind(estimate = est, se = se, z = est / se, p = 2 * pnorm(-abs(est / se)), lower = est - crit * se, "
              "upper = est + crit * se)   # Wald z", "nlme::VarCorr(fit)   # asymptote SD and residual SD", "logLik(fit)")
        s.explain("nlmeControl", "StatExplore's tighter convergence control (the default stops short of the "
                  "Lindstrom-Bates fixed point); ML only: nlme's nonlinear REML is refused by StatExplore.")
        s.meta["omitted"] = "curve values / derivatives at declared times and trace data (see Full reproducibility code)"
        return s
    r = m.residual
    st = r["structure"]
    basis = _basis_names(m, nm)
    _add_basis(s, m, basis)
    tv, sv = r["time"], r["subject"]
    s.add("Data", f"your_data$subject_f <- factor(as.character({D('your_data', sv)}))",
          f"your_data$time_value <- as.numeric({D('your_data', tv)})",
          "time_levels <- sort(unique(your_data$time_value))   # occasions = the distinct times, in time order",
          "your_data$visit <- factor(paste0(\"occ\", match(your_data$time_value, time_levels)),",
          "  levels = paste0(\"occ\", seq_along(time_levels)))")
    fixed_f, _ = MB.r_formula(m, nm.s, {b.group: "subject_f" for b in m.random})
    fixed_f = _rename(fixed_f, basis)
    reml = "TRUE" if m.method == "REML" else "FALSE"
    if eng == "mmrm":
        s.need("mmrm")
        cov = LS.MMRM_COV[st]
        coord = "time_value" if st == "car1" else "visit"
        meth = "Kenward-Roger" if m.inference == "kenward_roger" else "Satterthwaite"
        s.add("Fit", f"fit <- mmrm::mmrm({fixed_f} + {cov}({coord} | subject_f), data = your_data, reml = {reml},",
              f"  control = mmrm::mmrm_control(method = {r_str(meth)}, {MMRM_CONTROL}))")
        if m.inference == "z":
            s.add("Results", "est <- mmrm::component(fit, \"beta_est\"); se <- sqrt(diag(mmrm::component(fit, \"beta_vcov\")))",
                  f"crit <- qnorm(1 - (1 - {conf}) / 2)",
                  "cbind(estimate = est, se = se, z = est / se, p = 2 * pnorm(-abs(est / se)), lower = est - crit * se, "
                  "upper = est + crit * se)   # asymptotic Wald z")
        else:
            s.add("Results", f"ct <- summary(fit)$coefficients   # t tests with {meth} df",
                  f"crit <- qt(1 - (1 - {conf}) / 2, ct[, \"df\"])",
                  "cbind(ct, lower = ct[, \"Estimate\"] - crit * ct[, \"Std. Error\"],",
                  "  upper = ct[, \"Estimate\"] + crit * ct[, \"Std. Error\"])")
        s.add("Results", "mmrm::VarCorr(fit)   # residual covariance between occasions" +
              (" (sp_exp: the 2 x 2 template at distance 0 and 1 time unit)" if st == "car1" else ""), "logLik(fit)")
        s.explain(f"{cov}({coord} | subject_f)", f"{LS.STRUCTURES[st].capitalize()} within each subject; no random "
                  "effects (marginal model). The control is StatExplore's tighter L-BFGS-B stopping rule.")
    else:
        s.need("nlme")
        if eng == "gls":
            s.add("Fit", f"fit <- nlme::gls({fixed_f}, data = your_data, weights = nlme::varIdent(form = ~ 1 | visit),",
                  f"  method = {r_str(m.method)})")
            cov_line = "fit$modelStruct$varStruct   # SD ratios by occasion (reference occasion = 1)"
        else:
            b = m.random[0]
            rcols = []
            for k in b.slopes:          # nlme's random formula takes plain columns (no function calls)
                expr = _rename(MB._r_tok(k, lambda v: nm.dollar("your_data", v)), basis)
                if k.tf and k.tf in basis:
                    col = basis[k.tf][0] + "_value"
                    s.add("Data", f"your_data${col} <- {expr}   # random-slope column of the time basis")
                    rcols.append(col)
                else:
                    rcols.append(_rename(MB._r_tok(k, nm.s), basis))
            inner = " + ".join(["1"] + rcols)
            rf = (f"list(subject_f = nlme::pdDiag(~ {inner}))" if (b.slopes and not b.correlated)
                  else f"~ {inner} | subject_f")
            if st == "ar1":
                s.add("Data", "step <- diff(time_levels)[1]   # equally spaced occasions (checked by StatExplore)",
                      "your_data$occ <- as.integer(round((your_data$time_value - time_levels[1]) / step))")
                cor = "nlme::corAR1(form = ~ occ | subject_f)"
            else:
                cor = "nlme::corCAR1(form = ~ time_value | subject_f)"
            s.add("Fit", f"fit <- nlme::lme({fixed_f}, data = your_data, random = {rf},",
                  f"  correlation = {cor}, method = {r_str(m.method)})")
            cov_line = "nlme::getVarCov(fit)   # random-effect covariance (separate from the residual correlation)"
        s.add("Results", ("est <- coef(fit)" if eng == "gls" else "est <- nlme::fixef(fit)") +
              "; se <- sqrt(diag(vcov(fit)))", f"crit <- qnorm(1 - (1 - {conf}) / 2)",
              "cbind(estimate = est, se = se, z = est / se, p = 2 * pnorm(-abs(est / se)), lower = est - crit * se, "
              "upper = est + crit * se)   # Wald z (no df are invented for nlme)", cov_line,
              "fit$modelStruct$corStruct   # residual correlation parameter" if eng == "lme" else "sigma(fit)^2",
              "logLik(fit)")
    s.meta["omitted"] = ("growth curve / derivative tables, the residual covariance matrix table and trace data (see "
                         "Full reproducibility code)")
    return s


def routes(Route) -> list:
    return [Route("mixed_longitudinal", ("L06", "L07", "L08"), EX, longitudinal, "C48",
                  configurations="within-between (lmerTest / glmer with explicit contrasts), linear / quadratic / "
                                 "piecewise / natural or B-spline growth (lmerTest), residual covariance cs / csh / ar1 / "
                                 "ar1h / toep / us / sp_exp (mmrm), varIdent (nlme::gls), random intercept + corAR1 / "
                                 "corCAR1 (nlme::lme), SSasymp / SSlogis with a random asymptote (nlme::nlme, ML)",
                  packages=("lme4", "lmerTest", "pbkrtest", "mmrm", "nlme"))]


__all__ = ["routes", "longitudinal", "model_of"]
