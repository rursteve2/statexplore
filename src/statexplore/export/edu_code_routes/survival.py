"""'Your analysis in R' of the v1.9.0 time-to-event analyses (S01-S06): package survival, with the recorded options.
tests/test_v190_survival_integration.py runs every route in a fresh R session and compares its numbers with the result."""
from __future__ import annotations

from .common import RecordError, RecordView, begin, data_block, need_opt, num, r_str
from .models import EX, rhs


def _label(rv: RecordView, key: str) -> str | None:
    code = rv.opt(key)
    if code is None:
        return None
    v = rv.var(rv.one("status"))
    hit = [lab for c, lab in zip(v.codes, v.labels) if c == code or str(c) == str(code)]
    if len(hit) != 1:
        raise RecordError(f"the recorded code for {key!r} is not a category of {v.name!r}")
    return hit[0]


def _start(rv: RecordView, what: str, used: list[str]):
    s, nm = begin(rv, f"edu.{rv.key}", EX, what)
    t, st = rv.one("time"), rv.one("status")
    cols = list(dict.fromkeys([t, st, *used, *rv.names("id")]))
    data_block(s, nm, rv, cols, complete=cols, n_check=rv.n_used)
    s.need("survival")
    for v in dict.fromkeys([t, *rv.names("entry")]):
        s.add("Data", f"{nm.dollar('your_data', v)} <- signif({nm.dollar('your_data', v)}, 12)   # 12 digits: 1.1 + 2.2 and 3.3 are the same time")
    return s, nm, nm.s(t), nm.s(st)


def km(rv: RecordView):
    conf, g, late = num(need_opt(rv, "conf")), rv.names("group"), rv.names("entry")
    s, nm, t, st = _start(rv, "Kaplan-Meier curves" + (" and log-rank test" if g else ""), g + late)
    y = f"Surv({nm.s(late[0]) + ', ' if late else ''}{t}, {st} == {r_str(_label(rv, 'event'))})"
    s.add("Fit", f"fit <- survfit({y} ~ {nm.s(g[0]) if g else 1}, data = your_data,",
          f"  conf.int = {conf}, conf.type = \"log-log\")")
    s.add("Results", "print(fit)     # events and median per group (NA: not reached)", "summary(fit)   # the curve at every event time")
    if g and late:
        from ...analysis.survival import _LOGRANK_LATE

        dl = lambda v: nm.dollar("your_data", v)  # noqa: E731
        s.add("Results", "# survdiff() takes no start time; this function counts people as at risk from their entry on",
              *_LOGRANK_LATE.replace("  sx_logrank", "logrank_late").splitlines(),
              f"logrank <- logrank_late({dl(late[0])}, {dl(rv.one('time'))}, as.integer({dl(rv.one('status'))} == {r_str(_label(rv, 'event'))}), {dl(g[0])})",
              "c(chi2 = logrank$chisq, df = logrank$df, p = pchisq(logrank$chisq, logrank$df, lower.tail = FALSE))")
    elif g:
        s.add("Results", f"logrank <- survdiff({y} ~ {nm.s(g[0])}, data = your_data)",
              "logrank        # log-rank test, every time with weight 1")
    s.add("Plot", "plot(fit, mark.time = TRUE, xlab = \"Time\", ylab = \"Survival probability\", col = seq_along(fit$n), lty = seq_along(fit$n))")
    if rv.opt("competing") is not None:
        s.head_notes.append("The competing event counts as censored here, as you confirmed: 1 minus the curve is a net risk, "
                            "not the observed risk.")
    s.explain("Surv(time, status == ...)", "Time and event together. Every other ending counts as censored at its time.")
    s.explain("conf.type = \"log-log\"", "The scale of the limits; it keeps them between 0 and 1.")
    return s


def cif(rv: RecordView):
    conf, g = num(need_opt(rv, "conf")), rv.names("group")
    s, nm, t, st = _start(rv, "cumulative incidence with a competing event", g)
    ev, co, ce = _label(rv, "event"), _label(rv, "competing"), _label(rv, "censored")
    levels = ", ".join(r_str(x) for x in (ce or "(censored)", ev, co))
    col = nm.dollar("your_data", rv.one("status"))      # the column itself: a new name could hide a column of the data
    s.add("Data", "# survival needs this order: the first level means censored",
          f"{col} <- factor(as.character({col}), levels = c({levels}))")
    s.add("Fit", f"fit <- survfit(Surv({t}, {st}) ~ {nm.s(g[0]) if g else 1}, data = your_data,",
          f"  conf.int = {conf}, conf.type = \"log-log\")   # Aalen-Johansen")
    s.add("Results", "summary(fit)   # columns: no event yet, event of interest, competing event",
          f"event <- match({r_str(ev)}, fit$states)   # column of the event of interest",
          "last <- if (is.null(fit$strata)) length(fit$time) else cumsum(fit$strata)",
          "data.frame(time = fit$time[last], cumulative_incidence = fit$pstate[last, event], se = fit$std.err[last, event],",
          "  lower = fit$lower[last, event], upper = fit$upper[last, event])   # at the last time of each group")
    s.add("Plot", "plot(fit, xlab = \"Time\", ylab = \"Cumulative incidence\")   # both events of every group")
    s.explain("Surv(time, factor)", "With a factor, the first level means censored and every other level is its own event.")
    return s


def cox(rv: RecordView):
    conf, ties = num(need_opt(rv, "conf")), need_opt(rv, "ties")
    strata, late = rv.names("strata"), rv.names("entry")
    s, nm, t, st = _start(rv, "Cox regression" + (" with rows (start, stop]" if late else ""), rv.names("predictors") + strata + late)
    r, _used = rhs(rv, nm)
    tail = f" + strata({nm.s(strata[0])})" if strata else ""
    s.add("Fit", f"fit <- coxph(Surv({nm.s(late[0]) + ', ' if late else ''}{t}, {st} == {r_str(_label(rv, 'event'))}) ~ {r}{tail},",
          f"  data = your_data, ties = {r_str(ties)}, control = coxph.control(eps = 1e-10, iter.max = 50))")
    s.add("Results", f"summary(fit, conf.int = {conf})   # log hazard ratios, hazard ratios, Wald z and overall tests")
    s.add("Diagnostics", "ph <- cox.zph(fit, transform = \"km\")   # score tests of proportional hazards", "ph",
          "plot(ph)   # a clear slope speaks against a constant hazard ratio")
    s.add("Plot", "plot(survfit(fit, newdata = your_data[1, , drop = FALSE]), xlab = \"Time\", ylab = \"Survival probability\")   "
          "# predicted for the first person")
    s.explain("coxph(...)", "Cox model. exp(coef) is the hazard ratio among the people still at risk, not a ratio of probabilities.")
    s.explain("ties", "How people with the same event time are handled.")
    if late:
        s.explain("Surv(start, stop, ...)", "A row counts at risk after its start, up to and including its end.")
    if strata:
        s.explain("strata(...)", "Every group has its own baseline hazard. It gets no hazard ratio.")
    if rv.opt("competing") is not None:
        s.head_notes.append("People leave the risk set at the competing event: this is a cause-specific hazard ratio.")
    return s


def fine_gray(rv: RecordView):
    from ...analysis.survival_ext import _WEIGHTS

    conf, cg = num(need_opt(rv, "conf")), rv.names("censor_group")
    s, nm, t, st = _start(rv, "Fine-Gray model", rv.names("predictors") + cg)
    r, _used = rhs(rv, nm)
    dl = lambda v: nm.dollar("your_data", v)  # noqa: E731
    s.add("Data", "# one row per person; after the competing event further rows with a weight (see the function)", *_WEIGHTS.replace("sx_fg_rows", "weighted_rows").splitlines(),
          f"code <- match(as.character({dl(rv.one('status'))}), c({r_str(_label(rv, 'event'))}, {r_str(_label(rv, 'competing'))}), nomatch = 0)",
          f"w <- weighted_rows(match({dl(rv.one('time'))}, sort(unique({dl(rv.one('time'))}))), code, {'as.character(' + dl(cg[0]) + ')' if cg else 'rep(1, nrow(your_data))'})   "
          "# only the order of the times matters",
          "fg_data <- cbind(your_data[w$row, , drop = FALSE], fg_row = w$row, fg_start = w$start, fg_stop = w$stop, fg_event = w$status, fg_weight = w$weight)")
    s.add("Fit", f"fit <- coxph(Surv(fg_start, fg_stop, fg_event) ~ {r}, data = fg_data, weights = fg_weight, cluster = fg_row,",
          "  ties = \"breslow\", control = coxph.control(eps = 1e-10, iter.max = 50))")
    s.add("Results", f"summary(fit, conf.int = {conf})   # exp(coef) = subdistribution hazard ratio; robust se = clustered by person")
    s.add("Plot", "plot(cox.zph(fit, transform = \"identity\", terms = FALSE, global = FALSE))   # log ratio over time; a clear slope speaks against a constant ratio")
    s.explain("weighted_rows(...)", "People with the competing event stay at risk with a weight that falls as others are censored (Fine and Gray).")
    s.explain("cluster", "Several rows belong to one person; the standard errors take this into account.")
    return s


def aft(rv: RecordView):
    conf, dist = num(need_opt(rv, "conf")), need_opt(rv, "dist")
    s, nm, t, st = _start(rv, "accelerated failure time model", rv.names("predictors"))
    r, _used = rhs(rv, nm)
    s.add("Fit", "# survreg's own starting values can fail without a warning, so it starts from the exponential model",
          f"start <- survreg(Surv({t}, {st} == {r_str(_label(rv, 'event'))}) ~ {r}, data = your_data, dist = \"exponential\")",
          f"fit <- survreg(Surv({t}, {st} == {r_str(_label(rv, 'event'))}) ~ {r}, data = your_data, dist = {r_str(dist)}{', init = c(coef(start), 0)' if dist != 'exponential' else ''},",
          "  control = survreg.control(rel.tolerance = 1e-12, maxiter = 200))")
    s.add("Results", "summary(fit)   # coefficients on the log time scale",
          f"exp(cbind(time_ratio = coef(fit), confint.default(fit, level = {conf})))   # the intercept is a time, not a ratio")
    if dist != "lognormal":
        s.add("Results", "exp(-coef(fit)[-1] / fit$scale)   # the same relation as hazard ratios", "1 / fit$scale   # Weibull shape")
    s.add("Diagnostics", "AIC(fit)   # compare only with models for the same rows")
    s.add("Plot", "hist(residuals(fit, type = \"deviance\"), main = \"Deviance residuals\")")
    s.explain("survreg(...)", "Models log(time). exp(coef) multiplies every quantile of the time; above 1 the event comes later.")
    if rv.opt("competing") is not None:
        s.head_notes.append("The competing event counts as censored here, as you confirmed: the times describe a setting without it.")
    return s


def routes(Route) -> list:
    return [Route("surv_km", ("v1.9:S01",), EX, km, "", packages=("survival",)),
            Route("surv_cif", ("v1.9:S02",), EX, cif, "", packages=("survival",)),
            Route("surv_cox", ("v1.9:S03",), EX, cox, "", packages=("survival",), configurations="Efron and Breslow ties, strata, interactions"),
            Route("surv_fg", ("v1.9:S04",), EX, fine_gray, "", packages=("survival",), configurations="with / without censoring groups"),
            Route("surv_cox_ss", ("v1.9:S05",), EX, cox, "", packages=("survival",), configurations="Efron and Breslow ties, strata, interactions"),
            Route("surv_aft", ("v1.9:S06",), EX, aft, "", packages=("survival",), configurations="Weibull, exponential, log-normal")]
