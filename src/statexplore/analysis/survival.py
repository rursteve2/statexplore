"""Time to an event (v1.9.0, group A): Kaplan-Meier with log-rank, cumulative incidence with competing events, Cox models.

Conventions (docs/v1.9.0/PLAN_v1.9.0.md; approved handoff D2, D6):
  - one row = one independent person or admission; observation starts at time 0; the status codes are mapped explicitly
    (event of interest, censored, competing event) and a code without a meaning is refused, never guessed;
  - everyone observed up to a time is at risk at that time: removals count after the events of the same time;
  - Kaplan-Meier: Greenwood variance, log-log limits; median = first time the curve reaches 0.5, null = not reached;
  - a competing event can be treated as censored only after the user says so: the result is then a NET quantity, not the
    observed risk. The probability with competing events is the Aalen-Johansen cumulative incidence;
  - Cox: Efron ties by default, Breslow explicit, model-based SE, Wald z; with competing events the hazard is cause-specific;
  - an infinite hazard ratio (monotone partial likelihood) is found exactly by a linear program before R starts.
Engine: the recommended package `survival` of the bundled R; no new package.
"""
from __future__ import annotations

from typing import Any

from ..rbridge.codegen import level_labels, r_str, r_vec
from .framework import CONF, INTERACTIONS, AnalysisInputError, AnalysisSpec, Ctx, Option, Slot

FAMILY = "Time to event"
KEYS = ("surv_km", "surv_cif", "surv_cox")
MAX_CURVES = 12

_TIME = Slot("time", "Time from the start of observation", "continuous", help="One unit for all rows, for example days since admission.")
_STATUS = Slot("status", "How the observation ended", "categorical", help="A column with one code per row: event, last observation, other event.")
_ID = Slot("id", "Person or admission (optional, checks for repeated rows)", "any", 0, 1)
_EVENT = Option("event", "Event of interest", "level", None, slot="status")
_CENS = Option("censored", "Observation ended without an event (censored)", "level", None, slot="status", required=False)
_COMP = Option("competing", "Competing event (makes the event of interest impossible)", "level", None, slot="status", required=False)
_MISSING = "Complete cases of the assigned variables; excluded rows are counted."


def _refuse(rid: str, detail: str = "") -> None:
    from .route_refusals import RouteRefusal

    raise RouteRefusal(rid, detail)


def _rows(mask: Any) -> str:
    """Row numbers of the imported data, 1-based, at most ten."""
    idx = [int(i) + 1 for i in mask.index[mask]] if all(isinstance(i, (int,)) or hasattr(i, "__index__")
                                                      for i in mask.index[:1]) else list(mask.index[mask])
    return f"row{'s' if len(idx) != 1 else ''} {', '.join(map(str, idx[:10]))}" + (f" and {len(idx) - 10} more" if len(idx) > 10 else "")


def _check(key: str):
    def check(ds: Any, vars_: dict[str, list[str]], opts: dict[str, Any]) -> None:
        codes = [opts.get(k) for k in ("event", "censored", "competing")]
        named = [c for c in codes if c is not None]
        if len(named) != len(set(named)):
            raise AnalysisInputError("Event, censored and competing event must be three different codes.")
        t, s = vars_["time"][0], vars_["status"][0]
        used = list(dict.fromkeys(n for v in vars_.values() for n in v))
        f = ds.analysis_frame(used)
        known = f[s].notna()
        odd = known & ~f[s].isin(named)
        if odd.any():
            found = sorted({str(ds.level_label(s, c)) for c in f.loc[odd, s].unique()})
            _refuse("s01.status.unmapped", f"{', '.join(found[:8])}: {_rows(odd)}.")
        bad = f[t].notna() & ~(f[t].astype(float).between(0, float("inf"), inclusive="left"))
        if bad.any():
            _refuse("s01.time.invalid", f"{_rows(bad)}.")
        d = f.dropna()
        if vars_.get("id"):
            rep = d.duplicated(vars_["id"][0], keep=False)
            if rep.any():
                _refuse("s01.rows.repeated", f"{_rows(rep)}.")
        ev = d[s] == opts["event"]
        if not ev.any():
            _refuse("s01.events.none")
        comp = opts.get("competing") is not None and bool((d[s] == opts["competing"]).any())
        if key == "surv_km" and comp and not opts.get("net_confirmed"):
            _refuse("s01.km.competing", f"{int((d[s] == opts['competing']).sum())} rows end with the competing event.")
        if key == "surv_cif" and not comp:
            _refuse("s02.cif.no_competing")
        g = (vars_.get("group") or vars_.get("strata") or [None])[0]
        if g is not None and d[g].nunique() > MAX_CURVES:
            raise AnalysisInputError(f"{ds.var(g).display_name} has more than {MAX_CURVES} groups.")

    return check


def _labels(ctx: Ctx, key: str) -> str | None:
    c = ctx.opts.get(key)
    return None if c is None else level_labels(ctx.ds, ctx.vars["status"][0], [c])[0]


def _head(ctx: Ctx) -> list[str]:
    """Analysed rows `sx_d` (row names kept) with .t and .s: 0 = censored, 1 = event, 2 = competing event."""
    used = list(dict.fromkeys(a for s in ctx.vars for a in ctx.aliases(s)))
    t, s = ctx.one("time"), ctx.one("status")
    codes = [(1, _labels(ctx, "event")), (0, _labels(ctx, "censored")), (2, _labels(ctx, "competing"))]
    codes = [(n, x) for n, x in codes if x is not None]
    return [f"sx_d <- sx_complete(dat, {r_vec(used)})",
            f"sx_d$.t <- as.numeric(sx_d${t})",
            f"sx_d$.s <- c({', '.join(str(n) for n, _ in codes)})[match(as.character(sx_d${s}), {r_vec([x for _, x in codes])})]",
            "if (anyNA(sx_d$.s) || any(!is.finite(sx_d$.t)) || any(sx_d$.t < 0)) stop(\"Invalid time or status code.\")",
            "if (!any(sx_d$.s == 1)) stop(\"No event of interest in the analysed rows.\")",
            "sx_checks <- character(); sx_tabs <- list()",
            "sx_add <- function(...) sx_tabs[[length(sx_tabs) + 1]] <<- sx_table(...)"]


def _group(ctx: Ctx) -> list[str]:
    g = ctx.aliases("group")
    return [f"sx_d$.g <- {'factor(sx_d$' + g[0] + ')' if g else 'factor(rep(' + r_str('All') + ', nrow(sx_d)))'}"]


def _tail() -> str:
    return "n_used = nrow(sx_d), n_excluded = nrow(dat) - nrow(sx_d)"


_PLOT = r"""
sx_curves <- function(path, cur, ylab, rising, risk) {
  gs <- unique(cur$group); cols <- grDevices::hcl.colors(max(3, length(gs)), "Dark 3"); mx <- max(cur$time, 1e-12)
  at <- pretty(c(0, mx), 5); at <- at[at <= mx]
  grDevices::png(path, width = 1500, height = 950 + 50 * length(gs), res = 170)
  on.exit(grDevices::dev.off()); lab <- ifelse(nchar(gs) > 22, paste0(substr(gs, 1, 20), "..."), gs)
  graphics::par(mar = c(6.5 + 1.1 * length(gs), max(6, 2 + 0.55 * max(nchar(c(lab, "Number at risk")))), 1, 1), las = 1)
  graphics::plot(NA, xlim = c(0, mx), ylim = c(0, 1), xlab = "", ylab = "", xaxt = "n")
  graphics::title(ylab = ylab, line = 3); left <- graphics::par("mar")[2] - 0.5
  graphics::axis(1, at); graphics::mtext("Time", 1, 2.2)
  for (i in seq_along(gs)) { k <- cur[cur$group == gs[i], ]
    # ends at the last observation of the group
    graphics::lines(c(0, k$time), c(if (rising) 0 else 1, k$estimate), type = "s", col = cols[i], lty = i, lwd = 2)
    m <- k[k$censored > 0, ]; graphics::points(m$time, m$estimate, pch = 3, col = cols[i]) }
  x0 <- graphics::par("usr")[1] - left * graphics::par("cxy")[1] * graphics::par("csi") / graphics::par("cin")[1]
  graphics::mtext("Number at risk", 1, 3.4, adj = 0, at = x0, cex = 0.8, font = 2)
  for (i in seq_along(gs)) { graphics::mtext(lab[i], 1, 3.4 + 1.1 * i, at = x0, adj = 0, cex = 0.8, col = cols[i])
    graphics::mtext(vapply(at, function(a) sum(risk$g == gs[i] & risk$t >= a), 0), 1, 3.4 + 1.1 * i, at = at, cex = 0.8) }
  if (length(gs) > 1) graphics::legend(if (rising) "topleft" else "bottomleft", legend = gs, col = cols[seq_along(gs)], lty = seq_along(gs), lwd = 2, bty = "n")
}
"""


def _km(ctx: Ctx) -> str:
    conf, comp = ctx.num("conf"), ctx.opts.get("competing") is not None
    L = [*_head(ctx), *_group(ctx),
         "sx_d$.e <- as.integer(sx_d$.s == 1)",
         "sx_one <- function(lv) { d <- sx_d[sx_d$.g == lv, ]",
         f"  survival::survfit(survival::Surv(.t, .e) ~ 1, data = d, conf.int = {conf}, conf.type = \"log-log\") }}",
         "sx_lv <- levels(sx_d$.g); sx_fits <- stats::setNames(lapply(sx_lv, sx_one), sx_lv)",
         "sx_sum <- do.call(rbind, lapply(sx_lv, function(lv) { f <- sx_fits[[lv]]; q <- stats::quantile(f, 0.5); e <- sum(f$n.event)",
         "  data.frame(group = lv, n = f$n, events = e, censored = f$n - e, median = unname(q$quantile), median_ci_low = unname(q$lower),",
         "    median_ci_high = unname(q$upper), last_time = max(f$time), survival_at_last_time = utils::tail(f$surv, 1)) }))",
         "sx_cur <- do.call(rbind, lapply(sx_lv, function(lv) { f <- sx_fits[[lv]]",
         "  data.frame(group = lv, time = f$time, at_risk = f$n.risk, events = f$n.event, censored = f$n.censor, estimate = f$surv,",
         "    se = f$surv * f$std.err, ci_low = f$lower, ci_high = f$upper) }))",
         "sx_add(\"Survival summary\", sx_sum, notes = \"Median: first time at which the curve reaches 0.5 (the middle of the interval when it stays exactly at 0.5). "
         "Empty = not reached. Limits from the log-log limits of the curve.\")",
         "sx_add(\"Survival curve\", sx_cur, notes = \"Kaplan-Meier. at_risk is counted before the events and removals of that time. se: Greenwood. "
         "Limits: log-log scale.\")",
         "if (length(sx_lv) > 1) {",
         "  sx_lr <- survival::survdiff(survival::Surv(.t, .e) ~ .g, data = sx_d, rho = 0); sx_q <- sum(sx_lr$exp > 0) - 1",
         "  sx_lp <- stats::pchisq(sx_lr$chisq, sx_q, lower.tail = FALSE, log.p = TRUE)",
         "  sx_add(\"Log-rank test\", data.frame(chi2 = sx_lr$chisq, df = sx_q, p = exp(sx_lp), log10_p = sx_lp / log(10)),",
         "    notes = \"Tests whether the hazards are equal over the whole period. It does not measure the size of a difference.\")",
         "  sx_add(\"Log-rank groups\", data.frame(group = sx_lv, n = as.vector(sx_lr$n), observed = sx_lr$obs, expected = sx_lr$exp),",
         "    notes = \"Expected events if the hazards were equal; tied times with the hypergeometric variance.\")",
         "  sx_tt <- sort(unique(sx_d$.t[sx_d$.e == 1])); sx_mat <- sapply(sx_fits, function(f) stats::stepfun(f$time, c(1, f$surv))(sx_tt))",
         "  sx_mat <- matrix(sx_mat, nrow = length(sx_tt)); sx_ok <- outer(sx_tt, sapply(sx_fits, function(f) max(f$time)), \"<=\")",
         "  sx_cross <- FALSE",
         "  for (i in seq_len(ncol(sx_mat) - 1)) for (j in (i + 1):ncol(sx_mat)) { z <- (sx_mat[, i] - sx_mat[, j])[sx_ok[, i] & sx_ok[, j]]",
         "    if (any(z > 1e-12) && any(z < -1e-12)) sx_cross <- TRUE }",
         "  if (sx_cross) sx_checks <- c(sx_checks, \"The curves cross. The log-rank test can miss differences that change direction over time; compare the curves themselves.\")",
         "}",
         "if (any(sx_sum$events < 5)) sx_checks <- c(sx_checks, \"Fewer than 5 events in a group: the curve and its limits are very uncertain.\")"]
    if comp:
        L.append("sx_checks <- c(sx_checks, \"The competing event is treated as censored, as you confirmed. 1 minus this curve is a net risk in an "
                 "imagined setting without the competing event, not the observed risk. Use cumulative incidence for that.\")")
    L += [_PLOT, f"sx_curves({r_str(ctx.plot_paths[0])}, sx_cur, \"Survival probability\", FALSE, data.frame(t = sx_d$.t, g = as.character(sx_d$.g)))",
          f"sx_result <- list(tables = sx_tabs, checks = sx_checks, {_tail()})"]
    return "\n".join(L) + "\n"


def _cif(ctx: Ctx) -> str:
    conf = ctx.num("conf")
    ev, co = ctx.ds.level_label(ctx.vars["status"][0], ctx.opts["event"]), ctx.ds.level_label(ctx.vars["status"][0], ctx.opts["competing"])
    L = [*_head(ctx), *_group(ctx),
         "sx_d$.m <- factor(sx_d$.s, levels = 0:2, labels = c(\"censored\", \"event\", \"competing\"))",
         f"sx_causes <- {r_vec([str(ev), str(co)])}",
         "sx_lv <- levels(sx_d$.g); sx_cur <- NULL; sx_sum <- NULL",
         "for (lv in sx_lv) { d <- sx_d[sx_d$.g == lv, ]",
         f"  f <- survival::survfit(survival::Surv(.t, .m) ~ 1, data = d, conf.int = {conf}, conf.type = \"log-log\")",
         "  n1 <- survival::survfit(survival::Surv(.t, .s == 1) ~ 1, data = d); r <- f$n.risk[, 1]; free <- f$pstate[, 1]",
         "  for (k in 1:2) { j <- match(c(\"event\", \"competing\")[k], f$states)",
         "    est <- f$pstate[, j]; z <- est <= 0",
         "    lo <- ifelse(z, NA, f$lower[, j]); hi <- ifelse(z, NA, f$upper[, j])",
         "    sx_cur <- rbind(sx_cur, data.frame(group = lv, outcome = sx_causes[k], time = f$time, at_risk = r, events = f$n.event[, j],",
         "      censored = f$n.censor[, 1], estimate = est, se = f$std.err[, j], ci_low = lo, ci_high = hi, event_free = free))",
         "    w <- length(est); sx_sum <- rbind(sx_sum, data.frame(group = lv, outcome = sx_causes[k], n = nrow(d), events = sum(f$n.event[, j]),",
         "      last_time = max(f$time), cumulative_incidence = est[w], se = f$std.err[w, j], ci_low = lo[w], ci_high = hi[w],",
         "      one_minus_km = if (k == 1) 1 - utils::tail(n1$surv, 1) else NA_real_)) }",
         "  if (max(abs(rowSums(f$pstate) - 1)) > 1e-9) stop(\"Internal check: the probabilities do not add up to 1.\") }",
         "sx_add(\"Cumulative incidence summary\", sx_sum, notes = \"Probability that the event has happened by the last time, while the competing event can "
         "prevent it. one_minus_km treats the competing event as censored: a different quantity, shown only for comparison and not the observed risk.\")",
         "sx_add(\"Cumulative incidence curve\", sx_cur, notes = \"Aalen-Johansen. At every time both incidences and event_free add up to 1. Limits: log-log scale, pointwise.\")",
         "if (any(sx_sum$events < 5)) sx_checks <- c(sx_checks, \"Fewer than 5 events of one kind in a group: the curve and its limits are very uncertain.\")",
         _PLOT,
         "sx_p <- sx_cur[sx_cur$outcome == sx_causes[1], ]",
         f"sx_curves({r_str(ctx.plot_paths[0])}, sx_p, paste(\"Cumulative incidence:\", sx_causes[1]), TRUE, data.frame(t = sx_d$.t, g = as.character(sx_d$.g)))",
         f"sx_result <- list(tables = sx_tabs, checks = sx_checks, {_tail()})"]
    return "\n".join(L) + "\n"


def _cox(ctx: Ctx) -> str:
    from .builders import _rhs

    conf, ties = ctx.num("conf"), ctx.str_("ties")
    preds, strata = ctx.aliases("predictors"), ctx.aliases("strata")
    st = f" + strata({strata[0]})" if strata else ""
    focal, others = preds[0], preds[1:]
    L = [*_head(ctx), "sx_d$.e <- as.integer(sx_d$.s == 1)",
         "strata <- survival::strata; Surv <- survival::Surv",
         f"sx_form <- Surv(.t, .e) ~ {_rhs(ctx)}{st}",
         "sx_warn <- character()",
         f"sx_fit <- withCallingHandlers(survival::coxph(sx_form, data = sx_d, ties = {ties}, model = TRUE, x = TRUE,",
         "  control = survival::coxph.control(eps = 1e-10, iter.max = 50)), warning = function(w) { sx_warn <<- c(sx_warn, conditionMessage(w)); invokeRestart(\"muffleWarning\") })",
         "if (anyNA(stats::coef(sx_fit))) stop(\"The model is not identifiable (aliased coefficients): \", paste(names(stats::coef(sx_fit))[is.na(stats::coef(sx_fit))], collapse = \", \"))",
         "if (length(sx_warn)) stop(\"Withheld: the engine did not reach a reliable solution (\", paste(unique(sx_warn), collapse = \"; \"), \").\")",
         "sx_b <- stats::coef(sx_fit); sx_V <- stats::vcov(sx_fit); sx_se <- sqrt(diag(sx_V)); sx_z <- sx_b / sx_se",
         "if (any(!is.finite(sx_se)) || any(sx_se <= 0)) stop(\"Withheld: the standard errors cannot be calculated.\")",
         f"sx_crit <- stats::qnorm(1 - (1 - {conf}) / 2); sx_lo <- sx_b - sx_crit * sx_se; sx_hi <- sx_b + sx_crit * sx_se",
         "sx_lp <- log(2) + stats::pnorm(abs(sx_z), lower.tail = FALSE, log.p = TRUE)",
         "sx_add(\"Coefficients\", data.frame(term = names(sx_b), B = unname(sx_b), se = unname(sx_se), z = unname(sx_z), p = exp(unname(sx_lp)),",
         "  log10_p = unname(sx_lp) / log(10), ci_low = unname(sx_lo), ci_high = unname(sx_hi), hazard_ratio = exp(unname(sx_b)),",
         "  hr_ci_low = exp(unname(sx_lo)), hr_ci_high = exp(unname(sx_hi))), notes = \"Hazard ratio = ratio of the event rates among those still at risk, "
         "assumed constant over time. It is not a ratio of probabilities (risk ratio). Wald tests and limits. Factors compare with the reference level.\")",
         "sx_s <- summary(sx_fit); sx_ts <- rbind(sx_s$logtest, sx_s$waldtest, sx_s$sctest)",
         "sx_w <- drop(crossprod(sx_b, solve(sx_V, sx_b))); sx_chi <- c(2 * diff(sx_fit$loglik), sx_w, sx_fit$score)",
         "sx_add(\"Overall tests\", data.frame(test = c(\"likelihood ratio\", \"Wald\", \"score\"), chi2 = sx_chi, df = length(sx_b), p = stats::pchisq(sx_chi, length(sx_b), lower.tail = FALSE)),",
         "  notes = \"All coefficients together against a model without predictors.\")",
         f"sx_add(\"Model fit\", data.frame(n = sx_fit$n, events = sx_fit$nevent, ties = {ties}, log_likelihood_null = sx_fit$loglik[1], log_likelihood = sx_fit$loglik[2],",
         "  AIC = -2 * sx_fit$loglik[2] + 2 * length(sx_b), concordance = unname(sx_fit$concordance[\"concordance\"]), events_per_coefficient = sx_fit$nevent / length(sx_b)),",
         "  notes = \"Partial likelihood: comparable only for the same rows and the same treatment of ties.\")",
         "sx_ph <- tryCatch(survival::cox.zph(sx_fit, transform = \"km\", terms = TRUE, global = TRUE), error = function(e) e)",
         "if (inherits(sx_ph, \"error\")) sx_checks <- c(sx_checks, paste(\"Proportional hazards could not be checked:\", conditionMessage(sx_ph))) else {",
         "  sx_pt <- data.frame(term = rownames(sx_ph$table), chi2 = sx_ph$table[, 1], df = sx_ph$table[, 2], p = sx_ph$table[, 3], row.names = NULL)",
         "  sx_add(\"Proportional hazards\", sx_pt, notes = \"Score test on scaled Schoenfeld residuals against the Kaplan-Meier transform of time. A small p speaks against a constant "
         "hazard ratio; a large p does not prove one. Look at the plot as well.\")",
         "  if (any(sx_pt$p < 0.05, na.rm = TRUE)) sx_checks <- c(sx_checks, paste0(\"The hazard ratio may change over time (\", paste(sx_pt$term[which(sx_pt$p < 0.05)], collapse = \", \"), \"). One number then describes an average only.\")) }",
         "sx_df <- as.matrix(stats::residuals(sx_fit, type = \"dfbetas\")); sx_mx <- apply(abs(sx_df), 1, max); sx_o <- utils::head(order(-sx_mx), 10)",
         "sx_add(\"Influence\", data.frame(row = rownames(sx_d)[sx_o], term = names(sx_b)[max.col(abs(sx_df[sx_o, , drop = FALSE]), ties.method = \"first\")],",
         "  largest_change_in_se = unname(sx_mx[sx_o])), notes = \"The ten rows that move a coefficient most when left out, in standard errors (approximation). Check them; do not delete them for this reason.\")",
         "if (sx_fit$nevent < 10 * length(sx_b)) sx_checks <- c(sx_checks, paste0(\"Only \", format(sx_fit$nevent / length(sx_b), digits = 2), \" events per coefficient: estimates and limits are unstable.\"))",
         "# named reference profiles: first predictor varied, the others at the mean or the reference level",
         f"sx_base <- lapply(sx_d[, {r_vec(others) if others else 'character(0)'}, drop = FALSE], function(v) if (is.factor(v)) factor(levels(v)[1], levels = levels(v)) else mean(v))",
         f"sx_fv <- sx_d${focal}; sx_u <- sort(unique(sx_fv))",
         "sx_fx <- if (is.factor(sx_fv)) factor(levels(sx_fv), levels = levels(sx_fv)) else if (length(sx_u) <= 5) sx_u else unname(stats::quantile(sx_fv, c(0.25, 0.5, 0.75)))",
         f"sx_nd <- do.call(data.frame, c(list({focal} = sx_fx), sx_base)); sx_names_p <- paste0(sx_names[[{r_str(focal)}]], \" = \", as.character(sx_fx))"]
    if strata:
        L += [f"sx_sl <- levels(factor(sx_d${strata[0]})); sx_nd <- do.call(rbind, lapply(sx_sl, function(s) {{ x <- sx_nd; x${strata[0]} <- "
              f"if (is.factor(sx_d${strata[0]})) factor(s, levels = levels(sx_d${strata[0]})) else type.convert(s, as.is = TRUE); x }}))",
              "sx_names_p <- paste0(rep(sx_names_p, length(sx_sl)), \"; stratum \", rep(sx_sl, each = length(sx_names_p)))"]
    L += ["sx_pc <- do.call(rbind, lapply(seq_len(nrow(sx_nd)), function(i) {",
          f"  f <- survival::survfit(sx_fit, newdata = sx_nd[i, , drop = FALSE], conf.int = {conf}, conf.type = \"log-log\"); k <- f$n.event > 0",
          "  data.frame(group = sx_names_p[i], time = f$time[k], estimate = f$surv[k], se_cumulative_hazard = f$std.err[k], ci_low = f$lower[k], ci_high = f$upper[k]) }))",
          "sx_held <- if (length(sx_base)) paste(sprintf(\"%s = %s\", sx_names[names(sx_base)], vapply(sx_base, function(v) if (is.factor(v)) as.character(v) else format(signif(v, 6)), \"\")), collapse = \"; \") else \"none\"",
          "sx_add(\"Adjusted survival curves\", sx_pc, notes = paste0(\"Predicted for one named profile each, other predictors held at: \", sx_held, \". Not an average over the sample. "
          "Shown only up to the last observed event. Pointwise log-log limits.\"))",
          "sx_rename <- function(x) { for (a in names(sx_names)) x <- gsub(a, paste0(sx_names[[a]], \" \"), x, fixed = TRUE); trimws(x) }",
          f"grDevices::png({r_str(ctx.plot_paths[0])}, width = 1500, height = 1000, res = 170)",
          "if (inherits(sx_ph, \"error\")) { graphics::plot.new(); graphics::text(0.5, 0.5, \"Proportional hazards could not be checked\") } else {",
          "  sx_py <- survival::cox.zph(sx_fit, transform = \"km\", terms = FALSE, global = FALSE)   # residual + coefficient, one panel per coefficient",
          "  sx_k <- min(4, ncol(sx_py$y)); graphics::par(mfrow = grDevices::n2mfrow(sx_k), mar = c(4, 4.5, 2, 1))",
          "  for (i in seq_len(sx_k)) { graphics::plot(sx_py$time, sx_py$y[, i], xlab = \"Time\", ylab = \"Log hazard ratio over time\", main = sx_rename(colnames(sx_py$y)[i]), cex.main = 0.9)",
          "    if (length(unique(sx_py$time)) > 5) graphics::lines(stats::lowess(sx_py$time, sx_py$y[, i]), lwd = 2); graphics::abline(h = sx_b[i], lty = 2) } }",
          "invisible(grDevices::dev.off())"]
    if ctx.opts.get("competing") is not None:
        L.append("if (any(sx_d$.s == 2)) sx_checks <- c(sx_checks, \"Cause-specific hazard ratio: people leave the risk set at the competing event. It does not "
                 "say how the probability of the event changes; look at cumulative incidence too.\")")
    L.append(f"sx_result <- list(tables = sx_tabs, checks = sx_checks, {_tail()})")
    return "\n".join(L) + "\n"


def monotone(ds: Any, vars_: dict[str, list[str]], opts: dict[str, Any]) -> bool:
    """True when a Cox coefficient is infinite: a direction d exists in which every event has the largest x'd of its risk set
    (within its stratum), and one risk set is not constant. With m_t = the largest value at risk at event time t this is a
    linear program with one chain of variables per stratum, so its size grows with the rows and not with events x rows."""
    import numpy as np
    import pandas as pd
    from scipy import sparse
    from scipy.optimize import linprog

    from itertools import combinations

    t, s, strata = vars_["time"][0], vars_["status"][0], vars_.get("strata") or []
    f = ds.analysis_frame(list(dict.fromkeys([t, s, *vars_["predictors"], *strata]))).dropna()
    blocks = []
    for v in vars_["predictors"]:
        if ds.var(v).is_categorical or not pd.api.types.is_numeric_dtype(f[v]):
            blocks.append(pd.get_dummies(f[v].astype(str), drop_first=True).to_numpy(float))
        else:
            c = f[v].to_numpy(float)
            blocks.append(((c - c.mean()) / (c.std() or 1.0))[:, None])
    mode, k = opts.get("interactions", "none"), len(blocks)
    cols = list(blocks)
    for order in ([] if mode == "none" else [2] if mode == "two_way" else range(2, k + 1)):
        for combo in combinations(range(k), order):
            p = blocks[combo[0]]
            for i in combo[1:]:
                p = np.einsum("ni,nj->nij", p, blocks[i]).reshape(len(f), -1)
            cols.append(p)
    X, time, event = np.hstack(cols), f[t].to_numpy(float), (f[s] == opts["event"]).to_numpy()
    part = f[strata[0]].astype(str).to_numpy() if strata else np.zeros(len(f), int)
    p, ub, eq, obj, nm = X.shape[1], [], [], np.zeros(X.shape[1]), 0
    first = []
    for g in np.unique(part):
        w = part == g
        ts = np.unique(time[w & event])
        if not len(ts):
            continue
        pos = np.searchsorted(ts, time, side="right") - 1           # last event time at which the row is at risk
        at = w & (pos >= 0)
        for is_event in (False, True):                              # equal rows give equal constraints
            r = at & (event == is_event)
            if r.any():
                u = np.unique(np.column_stack([pos[r], np.round(X[r], 12)]), axis=0)
                (eq if is_event else ub).append((u[:, 1:], u[:, 0].astype(int) + nm))
        ub.append((np.zeros((len(ts) - 1, p)), (np.arange(1, len(ts)) + nm, np.arange(len(ts) - 1) + nm)))
        obj += X[at].sum(axis=0)
        first.append((nm, int(at.sum())))
        nm += len(ts)

    def rows(items: list) -> Any:
        out = []
        for a, j in items:
            if not len(a):
                continue
            i = np.arange(len(a))
            m = sparse.coo_matrix((-np.ones(len(a)), (i, j)), (len(a), nm)) if not isinstance(j, tuple) else sparse.coo_matrix(
                (np.r_[np.ones(len(a)), -np.ones(len(a))], (np.r_[i, i], np.r_[j[0], j[1]])), (len(a), nm))
            out.append(sparse.hstack([sparse.csr_matrix(a), m]))
        return sparse.vstack(out).tocsr() if out else None

    A, E = rows(ub), rows(eq)
    c = np.r_[obj, np.zeros(nm)]
    for j, n in first:
        c[p + j] -= n
    try:
        r = linprog(c, A_ub=A, b_ub=None if A is None else np.zeros(A.shape[0]), A_eq=E, b_eq=np.zeros(E.shape[0]),
                    bounds=[(-1, 1)] * p + [(None, None)] * nm, method="highs", options={"time_limit": 20.0})
    except (MemoryError, ValueError):
        return False                                                # R's own convergence warning then decides
    return bool(r.status == 0 and -r.fun > 1e-6)


def _preflight(ds: Any, vars_: dict[str, list[str]], opts: dict[str, Any]) -> None:
    if monotone(ds, vars_, opts):
        _refuse("s03.cox.monotone")


def specs() -> list[AnalysisSpec]:
    return [
        AnalysisSpec("surv_km", FAMILY, "Survival curves and log-rank test",
                     "Kaplan-Meier curves with numbers at risk, median time and the log-rank test.",
                     [_TIME, _STATUS, Slot("group", "Groups (optional)", "categorical", 0, 1), _ID],
                     [_EVENT, _CENS, _COMP,
                      Option("net_confirmed", "Treat the competing event as censored (net risk, not the observed risk)", "bool", False), CONF],
                     ["survival"], _km, n_plots=1, missing_data=_MISSING, check=_check("surv_km"), many_levels_ok=("id",)),
        AnalysisSpec("surv_cif", FAMILY, "Cumulative incidence with a competing event",
                     "Probability of the event over time when another event can prevent it (Aalen-Johansen).",
                     [_TIME, _STATUS, Slot("group", "Groups (optional)", "categorical", 0, 1), _ID],
                     [_EVENT, _CENS, Option("competing", _COMP.label, "level", None, slot="status"), CONF],
                     ["survival"], _cif, n_plots=1, missing_data=_MISSING, check=_check("surv_cif"), many_levels_ok=("id",)),
        AnalysisSpec("surv_cox", FAMILY, "Cox regression (hazard ratios)",
                     "Hazard ratios for one or more predictors, with checks of proportional hazards and influence.",
                     [_TIME, _STATUS, Slot("predictors", "Predictors", "any", 1, 10),
                      Slot("strata", "Strata (own baseline per group, no estimate; optional)", "categorical", 0, 1), _ID],
                     [_EVENT, _CENS, _COMP,
                      Option("ties", "Tied event times", "choice", "efron", [("efron", "Efron (default)"), ("breslow", "Breslow")]),
                      INTERACTIONS, CONF],
                     ["survival"], _cox, n_plots=1, missing_data=_MISSING, check=_check("surv_cox"), preflight=_preflight,
                     many_levels_ok=("id",)),
    ]


def capabilities() -> dict[str, Any]:
    from ..core.effects import FeatureStatus
    from ..core.registry import Capability, _ops

    spec = {s.key: s for s in specs()}

    def cap(cid: str, key: str, **kw: Any) -> Any:
        return Capability(cid, key, FeatureStatus.IMPLEMENTED_UNVERIFIED, FAMILY, design="independent persons or admissions, one row each",
                          roles={s.key: s.kind for s in spec[key].slots}, engine="R survival", packages=("survival",),
                          alternatives=("two.sided",), operations=_ops(ordinary=True, code=True), sample_policy=_MISSING, contract_id=f"CON-{cid}", **kw)

    common = ("interval censoring, recurrent events, weights and imputed data are not supported",)
    return {
        "surv_km": cap("S01", "surv_km", estimator="Kaplan-Meier", inference="log-rank chi-square with tied-event variance",
                       interval="Greenwood, log-log scale", estimand="probability of no event up to a time", limitations=common),
        "surv_cif": cap("S02", "surv_cif", estimator="Aalen-Johansen", inference="none", interval="pointwise, log-log scale",
                        estimand="probability of the event up to a time, with a competing event", limitations=common + ("no test between groups",)),
        "surv_cox": cap("S03", "surv_cox", estimator="Cox partial likelihood, Efron or Breslow ties", inference="Wald z; likelihood ratio, Wald and score overall",
                        interval="Wald on the log hazard scale", null_value=1.0, estimand="hazard ratio (cause-specific with competing events)",
                        limitations=common + ("predictors are fixed at the start of observation",)),
    }


_TYPED = {"surv_km": ("Survival summary", "Survival curve", "Log-rank test", "Log-rank groups"),
          "surv_cif": ("Cumulative incidence summary", "Cumulative incidence curve"),
          "surv_cox": ("Coefficients", "Overall tests", "Model fit", "Proportional hazards", "Influence", "Adjusted survival curves")}


def typed_body(result: Any, cap: Any, opts: dict[str, Any]) -> dict[str, Any]:
    from ..core.typed_result import TypedResultError

    have = {t.name: {"columns": list(t.columns), "rows": [list(r) for r in t.rows]} for t in result.tables}
    if _TYPED[result.kind][0] not in have:
        raise TypedResultError(f"{result.kind}: no stored table {_TYPED[result.kind][0]!r}")
    return {"sample": {"n": result.n_used, "n_excluded": result.values.get("n_excluded", 0), "rule": _MISSING},
            "estimand": {"quantity": cap.estimand, "confidence_level": opts.get("conf"), "event": str(opts.get("event")),
                         "censored": str(opts.get("censored")), "competing": str(opts.get("competing")), "ties": opts.get("ties")},
            "descriptives": {"survival": {n: have[n] for n in _TYPED[result.kind] if n in have}},
            "diagnostics": [{"check": m} for m in result.messages if m.startswith("Check:")]}


def typed_kinds() -> dict[str, Any]:
    from ..core.typed_result import TypedKind

    return {k: TypedKind(typed_body, {"estimand": ("quantity",)}) for k in KEYS}
