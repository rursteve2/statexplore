"""'Your analysis in R' for the v1.6.0 structured mixed models (workstream E, L01-L05; registered through
extensions/ws_mixed, hook EDU_CODE_ROUTES). Concise, copy/export only (never executed by the app).

The code is generated from the RECORDED StructuredModel of the result (the workspace stores it in inputs.model; an
Analysis Builder result is re-parsed from its recorded formula options with the production editor) with the real
variable names: explicit grouping factors built exactly as StatExplore builds them (one factor per grouping path;
nesting written out as ward / patient = (1 | ward) + (1 | ward:patient)), the exposure as offset(log(e)) once, the
REML flag, nAGQ, the df method and the app's convergence settings:
  - lme4::glmer / glmer.nb: glmerControl(tolPwrss = 1e-12) (or lme4's default when the recorded result says the
    tight PIRLS tolerance failed and the app refitted with the default);
  - GLMMadaptive::mixed_model: control list(iter_qN_outer = 200, iter_qN = 50, tol1 = 1e-12, tol2 = 1e-12,
    tol3 = 1e-14, numeric_deriv = "cd", update_GH_every = 1); Gamma: the renamed Gamma.fam() object and the Gamma-log
    glm start with mustart = mean(y) (analysis/mixed_struct.py).
Because every setting that changes the numbers is reproduced, the status is EXACT_EQUIVALENT; the developer tests
(tests/test_v160_mixed_educode.py) replay each engine in a fresh Rscript and compare with the stored result. Predictions,
VPC, contrasts, diagnostics and influence refits are not part of the concise code (Full reproducibility code).
"""
from __future__ import annotations

import re
from types import SimpleNamespace

from .common import RecordError, RecordView, begin, data_block, num, r_str, rvec_str

EX = "EXACT_EQUIVALENT"
NA = "NOT_AVAILABLE"
GLMMA_CONTROL = ("list(iter_qN_outer = 200L, iter_qN = 50L, tol1 = 1e-12, tol2 = 1e-12, tol3 = 1e-14,\n"
                 "    numeric_deriv = \"cd\", update_GH_every = 1L)")
_TITLE = {"lmer": "linear mixed model (lme4 / lmerTest)", "glmer": "generalized linear mixed model (lme4::glmer)",
          "glmer.nb": "negative binomial (NB2) mixed model (lme4::glmer.nb)",
          "GLMMadaptive": "mixed model by adaptive Gauss-Hermite quadrature (GLMMadaptive)",
          "clmm": "ordinal mixed model (ordinal::clmm)"}


def model_of(rv: RecordView):
    """The StructuredModel recorded with the result (workspace) or re-parsed from the recorded builder options."""
    from ...analysis import model_builder as MB

    d = rv.inputs.get("model")
    if isinstance(d, dict):
        try:
            return MB.StructuredModel.from_dict(d)
        except (TypeError, ValueError) as e:
            raise RecordError(f"the recorded model specification cannot be read ({e})") from None
    if "formula" not in rv.options:
        raise RecordError("no model specification was recorded with this result")
    from ...analysis.mixed_struct import _ctx_model
    from ...core.refusals import Refused

    try:
        return _ctx_model(SimpleNamespace(variables=list(rv.vars)), {"outcome": [rv.one("outcome")]}, rv.options)
    except (KeyError, Refused) as e:
        raise RecordError(f"the recorded formula cannot be re-read ({e})") from None


def _event_label(rv: RecordView, m) -> str | None:
    v = rv.var(m.outcome)
    if not v.categorical:
        return None if m.event is None else num(m.event)
    if m.event is None:
        return None
    for c, lb in zip(v.codes, v.labels):
        if c == m.event or str(c) == str(m.event) or (isinstance(m.event, (int, float)) and c == float(m.event)):
            return lb
    raise RecordError("the event category of the binary outcome is not in the recorded categories")


def _group_name(path: tuple[str, ...], nm, taken: set[str]) -> str:
    base = "_".join(re.sub(r"[^A-Za-z0-9]+", "_", nm.r[g]).strip("_") or "g" for g in path) + "_grp"
    cand, k = base, 1
    while cand in taken:
        k += 1
        cand = f"{base}{k}"
    taken.add(cand)
    return cand


def structured(rv: RecordView):
    from ...analysis import model_builder as MB

    m = model_of(rv)
    eng = m.selected_engine()
    if eng not in _TITLE:
        raise RecordError(f"engine {eng} has no concise route")
    used = m.variables()
    missing = [v for v in used if v not in rv.vars]
    if missing:
        raise RecordError(f"model variables {missing} are not in the recorded data view")
    s, nm = begin(rv, "edu.mixed_structured", EX, _TITLE[eng])
    D = nm.dollar
    data_block(s, nm, rv, used, complete=used, n_check=rv.n_used,
               rows_note="Long format: one row per observation; grouping variables identify the groups.")
    # ---- outcome coding (binary event / ordered categories) exactly as StatExplore codes it
    yname = None
    fam = m.family
    if fam == "binomial" and not m.trials:
        v = rv.var(m.outcome)
        ev = _event_label(rv, m)
        yv = D("your_data", m.outcome)
        if not v.categorical:          # numeric 0 / 1 outcome
            evx = ev if ev is not None else f"max({yv})"
            s.add("Data", f"your_data$y_event <- as.integer({yv} == {evx})   # 1 = event, 0 = otherwise")
        else:
            if ev is None:
                s.add("Data", f"event <- tail(intersect({rvec_str(v.labels)}, as.character({yv})), 1)"
                              "   # event = the last observed category (StatExplore's default)")
                evx = "event"
            else:
                evx = r_str(ev)
            s.add("Data", f"your_data$y_event <- as.integer(as.character({yv}) == {evx})   # 1 = event, 0 = otherwise")
        yname = "y_event"
    elif fam == "ordinal":
        v = rv.var(m.outcome)
        s.add("Data", f"your_data$y_ord <- factor(as.character({D('your_data', m.outcome)}), levels = intersect("
                      f"{rvec_str(v.labels)}, as.character({D('your_data', m.outcome)})), ordered = TRUE)")
        yname = "y_ord"
    # ---- grouping factors: one per grouping path, built as StatExplore builds them
    taken = set(nm.r.values()) | {"y_event", "y_ord", "event", "fit"}
    gcols: dict[tuple[str, ...], str] = {}
    for b in m.random:
        if b.group in gcols:
            continue
        g = _group_name(b.group, nm, taken)
        gcols[b.group] = g
        if len(b.group) == 1:
            s.add("Data", f"your_data${g} <- factor(as.character({D('your_data', b.group[0])}))   # grouping factor "
                          f"{b.group[0]}")
        else:
            parts = ", ".join(f"as.character({D('your_data', x)})" for x in b.group)
            s.add("Data", f"your_data${g} <- factor(paste({parts}, sep = \" / \"))   # {' : '.join(b.group)}: "
                          f"{b.group[-1]} within {' / '.join(b.group[:-1])} (nested; IDs may restart in each group)")
    sym = lambda v: (yname if (v == m.outcome and yname) else nm.s(v))  # noqa: E731
    fixed_f, rand = MB.r_formula(m, sym, gcols)
    conf = num(0.95 if not isinstance(rv.options.get("conf"), (int, float)) else rv.options["conf"])
    if any(len(b.group) > 1 for b in m.random):
        s.explain(" + ".join(f"(... | {gcols[b.group]})" for b in m.random if len(b.group) > 1),
                  "Nesting written out: each grouping path is its own factor, i.e. (1 | a) + (1 | a:b) for (1 | a/b).")
    if m.offset:
        s.explain(f"offset(log({nm.s(m.offset)}))", "Exposure entered exactly once: log(exposure) with its coefficient "
                  "fixed at 1, so the model describes the rate per unit of exposure.")
    tol_default = any("refitted with lme4's default tolerance" in str(x) for x in getattr(rv.result, "messages", []))
    ctl = "lme4::glmerControl()" if tol_default else "lme4::glmerControl(tolPwrss = 1e-12)"
    q = m.nagq if m.approximation == "aghq" else 1
    if eng == "lmer":
        s.need("lme4", "lmerTest")
        reml = "TRUE" if m.method == "REML" else "FALSE"
        s.add("Fit", f"fit <- lmerTest::lmer({fixed_f} + {rand},", f"  data = your_data, REML = {reml})")
        if m.inference == "z":
            s.add("Results", "ct <- summary(fit)$coefficients[, c(\"Estimate\", \"Std. Error\")]",
                  "z <- ct[, 1] / ct[, 2]",
                  f"cbind(ct, z = z, p = 2 * pnorm(-abs(z)), lower = ct[, 1] - qnorm(1 - (1 - {conf}) / 2) * ct[, 2],",
                  f"  upper = ct[, 1] + qnorm(1 - (1 - {conf}) / 2) * ct[, 2])   # asymptotic Wald z")
        else:
            ddf = "Satterthwaite" if m.inference == "satterthwaite" else "Kenward-Roger"
            if ddf == "Kenward-Roger":
                s.need("pbkrtest")
            s.add("Results", f"ct <- summary(fit, ddf = {r_str(ddf)})$coefficients   # t tests with {ddf} df",
                  f"crit <- qt(1 - (1 - {conf}) / 2, ct[, \"df\"])",
                  "cbind(ct, lower = ct[, \"Estimate\"] - crit * ct[, \"Std. Error\"],",
                  "  upper = ct[, \"Estimate\"] + crit * ct[, \"Std. Error\"])")
        s.add("Results", "lme4::VarCorr(fit)   # random-effect SDs / correlations and the residual SD",
              "logLik(fit)")
        s.explain(f"REML = {reml}", "REML for the variance components; ML is needed to compare different fixed parts.")
    else:
        if eng == "glmer":
            s.need("lme4")
            famr = {"binomial": f"binomial(link = {r_str(m.link_)})", "poisson": "poisson(link = \"log\")",
                    "gamma": "Gamma(link = \"log\")"}[fam]
            s.add("Fit", f"fit <- lme4::glmer({fixed_f} + {rand},", f"  data = your_data, family = {famr}, "
                  f"nAGQ = {int(q)}L, control = {ctl})")
            s.explain(f"nAGQ = {int(q)}L", "1 = Laplace approximation; more nodes = adaptive Gauss-Hermite quadrature "
                      "(lme4 offers it for one scalar random intercept).")
        elif eng == "glmer.nb":
            s.need("lme4", "MASS")
            s.add("Fit", f"fit <- lme4::glmer.nb({fixed_f} + {rand},", f"  data = your_data, control = {ctl})")
            s.explain("glmer.nb", "NB2 (Var = mu + mu^2 / theta) by the Laplace approximation; theta is profiled.")
        elif eng == "GLMMadaptive":
            s.need("GLMMadaptive")
            b = m.random[0]
            inner = " + ".join((["1"] if b.intercept else ["0"]) + [MB._r_tok(t, sym) for t in b.slopes])
            famr = {"nb2": "GLMMadaptive::negative.binomial()", "gamma": "gfam",
                    "poisson": "poisson()", "binomial": f"binomial(link = {r_str(m.link_)})"}[fam]
            init = ""
            if fam == "gamma":
                s.add("Fit", "# Gamma (log link) exactly as StatExplore fits it: GLMMadaptive's Gamma.fam() renamed so that "
                             "it is started", "# from the Gamma-log glm with mustart = mean(y) (the package's own "
                             "start uses the inverse link)",
                      "gfam <- GLMMadaptive::Gamma.fam(); gfam$family <- \"Gamma-log (StatExplore start)\"",
                      "gstart <- Gamma(link = \"log\"); gstart$initialize <- expression({ n <- rep.int(1, nobs); "
                      "mustart <- rep(mean(y), nobs) })")
                init = ", initial_values = list(betas = gstart), n_phis = 1L"
            s.add("Fit", f"fit <- GLMMadaptive::mixed_model(fixed = {fixed_f},",
                  f"  random = ~ {inner} {'|' if b.correlated else '||'} {gcols[b.group]}, data = your_data,",
                  f"  family = {famr}, nAGQ = {int(m.nagq)}L{init},", f"  control = {GLMMA_CONTROL})")
            s.explain(f"nAGQ = {int(m.nagq)}L", "Integrated ML by adaptive Gauss-Hermite quadrature with this many nodes "
                      "per random-effect dimension; control = StatExplore's tight stopping rules (re-centred every "
                      "iteration).")
        else:   # clmm
            s.need("ordinal")
            s.add("Fit", f"fit <- ordinal::clmm({fixed_f} + {rand},", f"  data = your_data, link = {r_str(m.link_)}, "
                  f"nAGQ = {int(q)}L)")
        if eng == "clmm":
            s.add("Results", "summary(fit)   # cumulative-link coefficients (conditional), thresholds, random-effect SD",
                  "logLik(fit)")
        else:
            fx = "GLMMadaptive::fixef(fit)" if eng == "GLMMadaptive" else "lme4::fixef(fit)"
            vc = "as.matrix(vcov(fit, parm = \"fixed-effects\"))" if eng == "GLMMadaptive" else "as.matrix(vcov(fit))"
            s.add("Results", f"est <- {fx}; se <- sqrt(diag({vc}))",
                  f"z <- est / se; crit <- qnorm(1 - (1 - {conf}) / 2)",
                  "tab <- cbind(estimate = est, se = se, z = z, p = 2 * pnorm(-abs(z)), lower = est - crit * se, "
                  "upper = est + crit * se)", "tab   # Wald z on the link scale, conditional on the random effects")
            if m.link_ in ("log", "logit"):
                lab = "rate_ratio" if m.link_ == "log" else "odds_ratio"
                s.add("Results", f"exp(tab[, c(\"estimate\", \"lower\", \"upper\")])   # {lab.replace('_', ' ')}s "
                                 "(conditional)")
            s.add("Results", ("fit$D   # random-effect covariance matrix" if eng == "GLMMadaptive"
                              else "lme4::VarCorr(fit)   # random-effect SDs / correlations"), "logLik(fit)")
        s.explain("Wald z", "GLMM inference is asymptotic Wald z; small-sample df corrections are for Gaussian models.")
    s.meta["omitted"] = ("predictions, VPC, contrasts, diagnostics, influence refits and plots of the StatExplore "
                         "result (see Full reproducibility code)")
    return s


def routes(Route) -> list:
    return [
        Route("mixed_structured", ("L01", "L02", "L03", "L04", "L05"), EX, structured, "C48",
              configurations="Gaussian lmerTest::lmer (REML / ML; Satterthwaite, Kenward-Roger or z), binomial / "
                             "Poisson glmer (Laplace or scalar-RI AGHQ), NB2 glmer.nb, GLMMadaptive AGHQ (NB2, Gamma, "
                             "Poisson / binomial random slopes), ordinal clmm; nested / crossed grouping, offsets",
              packages=("lme4", "lmerTest", "pbkrtest", "MASS", "GLMMadaptive", "ordinal")),
        Route("mixed_struct_compare", ("L11",), NA, None, "C48",
              reason="a model comparison refits several models (ML refits, chi-bar-square or parametric bootstrap); "
                     "open each fitted model for its own code, or use the Full reproducibility code of the "
                     "comparison"),
    ]


__all__ = ["routes", "structured", "model_of"]
