"""Mixed-effects, marginal (mmrm) and GEE models of the Mixed & Longitudinal workspace (C48-C50)."""
from __future__ import annotations

from .common import RecordError, RecordView, begin, data_block, num, r_str, rvec_str

EX = "EXACT_EQUIVALENT"
NA = "NOT_AVAILABLE"


def ROUTES(Route):
    return [
        Route("mixed.lme4", ("C48",), EX, lme_like, "C48",
              configurations="random intercept / correlated or uncorrelated slope, nested cluster, REML / ML, "
                             "Satterthwaite / Kenward-Roger / LRT tests, time continuous / quadratic / categorical"),
        Route("mixed.nlme", ("C48",), EX, lme_like, "C48", configurations="AR(1) on the occasion index, CAR(1)"),
        Route("mixed.mmrm", ("C48",), EX, lme_like, "C48", configurations="unstructured covariance, categorical time"),
        Route("mixed.glmer", ("C49",), EX, lme_like, "C49", configurations="binary, Laplace or adaptive quadrature"),
        Route("mixed.clmm", ("C49",), EX, lme_like, "C49"),
        Route("mixed.geepack", ("C50",), EX, lme_like, "C50",
              configurations="Gaussian / binary, exchangeable / AR(1) / independence / unstructured working correlation"),
        Route("mixed.mblogit", ("C49",), NA, None, "C49",
              reason="the multinomial mixed model (mclogit::mblogit, PQL) has no concise equivalent here; the Full "
                     "reproducibility code is the exact route (listed for owner review)"),
        Route("other.mixed_comparison", ("C48",), NA, None, "C48",
              reason="a comparison of specifications runs several fits; open each fitted model for its own code, "
                     "or use the Full reproducibility code of the comparison"),
    ]


def _spec(rv: RecordView):
    from ...analysis.mixed import MixedSpec

    sp = rv.inputs.get("spec")
    if not isinstance(sp, dict):
        raise RecordError("no model specification was recorded with this result")
    return MixedSpec.from_dict(sp) if hasattr(MixedSpec, "from_dict") else MixedSpec(**{
        k: v for k, v in sp.items() if k in MixedSpec.__dataclass_fields__})


def lme_like(rv: RecordView):
    s_ = _spec(rv)
    eng = s_.engine
    if s_.cluster and s_.id_policy == "local":
        raise RecordError("participant IDs numbered within clusters need StatExplore's composite key")
    title = {"lme4": "linear mixed model (lme4 / lmerTest)", "nlme": "linear mixed model with residual "
             "autocorrelation (nlme)", "mmrm": "marginal model with unstructured covariance (mmrm)",
             "glmer": "binary logistic mixed model (lme4::glmer)", "clmm": "ordinal mixed model (ordinal::clmm)",
             "geepack": "GEE, population-average model (geepack)"}[eng]
    s, nm = begin(rv, f"edu.mixed.{eng}", EX, title)
    used = [s_.outcome, s_.id] + ([s_.time] if s_.time else []) + ([s_.cluster] if s_.cluster else []) \
        + list(s_.predictors)
    extra = [v for v in s_.sample_vars if v not in used]
    data_block(s, nm, rv, used + extra, complete=used + extra, n_check=rv.n_used,
               rows_note="Long format: one row per participant and occasion.")
    if extra:
        s.add("Data", f"your_data <- droplevels(your_data[, {rvec_str([nm.r[c] for c in used])}, drop = FALSE])   "
                      "# shared sample of the AMD search: model columns only")
    D = nm.dollar
    s.add("Data", f"your_data$id <- factor({D('your_data', s_.id)})   # participant"
          + ("" if not s_.cluster else ""))
    if s_.cluster:
        s.add("Data", f"your_data$cluster <- factor({D('your_data', s_.cluster)})   # higher-level cluster")
    if s_.time:
        tv = rv.var(s_.time)
        if tv.categorical:
            try:
                codes = [float(c) for c in tv.codes]
                tnum = (f"c({', '.join(num(c) for c in codes)})[match(as.character({D('your_data', s_.time)}), "
                        f"{rvec_str(tv.labels)})]   # numeric codes of the time categories")
            except (TypeError, ValueError):
                tnum = f"as.numeric({D('your_data', s_.time)})   # text categories: occasion order"
        else:
            tnum = D("your_data", s_.time)
        s.add("Data", f"your_data$time_num <- {tnum}")
        if s_.time_type == "categorical":
            s.add("Data", f"your_data$time <- droplevels(factor({D('your_data', s_.time)}))   # one mean per occasion")
        else:
            s.add("Data", "your_data$time <- your_data$time_num")
        s.add("Data", "your_data$occasion <- as.integer(factor(your_data$time_num))   # observed-occasion index",
              "your_data <- your_data[order(your_data$id, your_data$time_num), ]   # sorted by participant and time")
    else:
        s.add("Data", "your_data <- your_data[order(your_data$id), ]")
    # ---- outcome
    v = rv.var(s_.outcome)
    yname = nm.s(s_.outcome)
    if s_.family == "binomial" or (eng == "geepack" and s_.family == "binomial"):
        observed = list(v.levels)
        ev = None
        if s_.event is not None:
            ev = next((lb for c, lb in zip(v.codes, v.labels) if c == s_.event or str(c) == str(s_.event)
                       or (isinstance(s_.event, (int, float)) and c == float(s_.event))), None)
        elif len(observed) >= 2:
            ev = observed[1]
        if not v.categorical or ev is None:
            raise RecordError("the event category of the binary outcome cannot be read from the record")
        s.add("Data", f"your_data$y <- as.integer(as.character({D('your_data', s_.outcome)}) == {r_str(ev)})   "
                      f"# 1 = {r_str(ev)}")
        yname = "y"
    elif s_.family == "ordinal":
        s.add("Data", f"your_data$y <- droplevels(factor(as.character({D('your_data', s_.outcome)}), "
                      f"levels = {rvec_str(v.labels)}, ordered = TRUE))")
        yname = "y"
    elif s_.family != "gaussian":
        raise RecordError(f"outcome family {s_.family} has no concise route")
    # ---- fixed part
    c = None
    if s_.centre_time and s_.time and s_.time_type in ("continuous", "quadratic"):
        s.add("Data", "tc <- signif(mean(your_data$time_num), 6)   # centring constant (mean analysed time)")
        c = "tc"
    tlin = "I(time - tc)" if c else "time"
    tquad = "I((time - tc)^2)" if c else "I(time^2)"
    preds = [nm.s(p) for p in s_.predictors]
    if s_.terms:
        sq = f"{s_.time}^2" if s_.time else None
        name = lambda n: tlin if n == s_.time else tquad if n == sq else nm.s(n)  # noqa: E731
        fixed = " + ".join(":".join(name(x) for x in t) for t in s_.terms)
    else:
        terms: list[str] = []
        tt = None
        if s_.time:
            tt = tlin if s_.time_type != "quadratic" else f"poly({tlin}, 2, raw = TRUE)"
            terms.append(tt)
        if s_.interactions == "all" and preds:
            fixed = f"({' + '.join(([tt] if tt else []) + preds)})^2"
        else:
            terms += preds
            if s_.interactions == "time" and tt:
                terms += [f"{tt}:{p}" for p in preds]
            fixed = " + ".join(terms) if terms else "1"
    if c and s.sections:
        pass
    slope = "time" if s_.time_type == "continuous" else "time_num"
    grp = "cluster/id" if s_.cluster else "id"
    clus = bool(s_.cluster) and s_.cluster_random
    re = {"intercept": f"(1 | {grp if clus else 'id'})", "slope": f"(1 + {slope} | id)",
          "slope_uncorrelated": f"(1 + {slope} || id)", "none": ""}.get(s_.random, "")
    if clus and s_.random in ("slope", "slope_uncorrelated"):
        re = f"(1 | cluster) + {re}"
    conf = num(s_.conf)
    reml = "TRUE" if s_.method == "REML" else "FALSE"
    if eng == "lme4":
        s.need("lme4", "lmerTest")
        s.add("Fit", f"fit <- lmerTest::lmer({yname} ~ {fixed} + {re}, data = your_data, REML = {reml})")
        inf = {"satterthwaite": "summary(fit)   # fixed effects with Satterthwaite df t tests",
               "kenward_roger": "summary(fit, ddf = \"Kenward-Roger\")   # Kenward-Roger df t tests",
               "lrt": "summary(fit); drop1(fit, test = \"Chisq\")   # likelihood-ratio tests (ML refits)"}[s_.inference]
        if s_.inference == "kenward_roger":
            s.need("pbkrtest")
        kr = ', ddf = "Kenward-Roger"' if s_.inference == "kenward_roger" else ""
        s.add("Results", inf, f"anova(fit{kr})"
              "   # Type III F tests of each term", "VarCorr(fit)   # random-effect SDs and correlation",
              f"confint(fit, parm = \"beta_\", method = \"Wald\", level = {conf})")
        s.add("Diagnostics", "plot(fit)   # residuals vs fitted", "qqnorm(residuals(fit)); qqline(residuals(fit))")
        s.explain("(1 | id)" if s_.random == "intercept" else f"(1 + {slope} | id)", {
            "intercept": "random intercept: each participant has its own baseline level",
            "slope": "correlated random intercept and time slope per participant",
            "slope_uncorrelated": "random intercept and slope, uncorrelated ('||')"}.get(s_.random, ""))
        s.explain(f"REML = {reml}", "REML (restricted ML) for variance estimates; ML when models with different fixed "
                  "parts are compared.")
    elif eng == "nlme":
        s.need("nlme")
        rnd = {"intercept": "~ 1 | id", "slope": f"~ 1 + {slope} | id"}.get(s_.random)
        if rnd is None or s_.cluster:
            raise RecordError("this nlme random structure (uncorrelated slope / nested cluster) has no concise route")
        cor = {"ar1": "corAR1(form = ~ occasion | id)", "car1": "corCAR1(form = ~ time_num | id)",
               "independent": "NULL"}[s_.residual]
        s.add("Fit", f"fit <- nlme::lme({yname} ~ {fixed}, random = {rnd}, correlation = nlme::{cor},",
              f"  data = your_data, method = {r_str(s_.method)}, control = nlme::lmeControl(msMaxIter = 200))")
        s.add("Results", "summary(fit)$tTable   # fixed effects (containment df)",
              "anova(fit, type = \"marginal\")   # Type III F tests", "fit$modelStruct$corStruct   # residual correlation")
        s.add("Diagnostics", "plot(fit)", "qqnorm(residuals(fit, type = \"normalized\"))")
        s.explain("corAR1(form = ~ occasion | id)" if s_.residual == "ar1" else "corCAR1(form = ~ time_num | id)",
                  "Residuals of the same participant are correlated, decaying with the distance between occasions.")
    elif eng == "mmrm":
        s.need("mmrm")
        if s_.time_type != "categorical":
            raise RecordError("mmrm needs categorical time")
        s.add("Fit", f"fit <- mmrm::mmrm({yname} ~ {fixed} + us(time | id), data = your_data, reml = {reml})")
        s.add("Results", "summary(fit)   # fixed effects with Satterthwaite df", "VarCorr(fit)   # unstructured covariance")
        s.explain("us(time | id)", "Unstructured covariance of the repeated measurements: no random effects.")
    elif eng == "glmer":
        s.need("lme4")
        s.add("Fit", f"fit <- lme4::glmer({yname} ~ {fixed} + {re}, data = your_data, family = binomial(), "
              f"nAGQ = {int(s_.nagq)})")
        s.add("Results", "summary(fit)   # log-odds (conditional on the random effects), Wald z tests",
              f"exp(cbind(odds_ratio = lme4::fixef(fit), confint(fit, parm = \"beta_\", method = \"Wald\", "
              f"level = {conf})))")
        s.add("Diagnostics", "lme4::VarCorr(fit)")
        s.explain(f"nAGQ = {int(s_.nagq)}", "1 = Laplace approximation; more points = adaptive Gauss-Hermite.")
    elif eng == "clmm":
        s.need("ordinal")
        s.add("Fit", f"fit <- ordinal::clmm({yname} ~ {fixed} + {re}, data = your_data, link = \"logit\", "
              f"nAGQ = {int(s_.nagq)})")
        s.add("Results", "summary(fit)   # cumulative log odds (conditional), thresholds, random-effect SD")
    else:
        s.need("geepack")
        fam = "binomial()" if s_.family == "binomial" else "gaussian()"
        waves = ", waves = occasion" if s_.time else ""
        s.add("Fit", f"fit <- geepack::geeglm({yname} ~ {fixed}, id = id, data = your_data, family = {fam},",
              f"  corstr = {r_str(s_.gee_corstr)}{waves})")
        s.add("Results", "summary(fit)   # robust (sandwich) SE and Wald tests; population-average effects",
              f"est <- coef(fit); se <- sqrt(diag(fit$geese$vbeta)); z <- qnorm(1 - (1 - {conf}) / 2)",
              "cbind(estimate = est, lower = est - z * se, upper = est + z * se)")
        s.explain("geepack::geeglm(..., corstr = ...)", f"GEE with a {s_.gee_corstr} working correlation: the robust "
                  "SE stays valid if the working correlation is wrong; rows must be sorted by participant.")
    if eng in ("lme4", "glmer", "clmm", "nlme", "mmrm"):
        s.add("Plot", "interaction.plot(your_data$time_num, your_data$id, " + (
            f"{D('your_data', s_.outcome)}" if s_.family == "gaussian" else "as.numeric(your_data$y)")
            + ", legend = FALSE, xlab = \"time\", ylab = \"outcome\")   # individual trajectories"
            if s_.time else "boxplot(fitted(fit))")
    s.meta["omitted"] = ("StatExplore's optimizer fallbacks (recorded with the result), trajectory plots and the "
                         "random-effects table (see Full reproducibility code)")
    return s
