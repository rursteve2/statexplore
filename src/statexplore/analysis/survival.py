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

from ..rbridge.codegen import factor_label, r_str, r_vec
from .framework import CONF, INTERACTIONS, AnalysisInputError, AnalysisSpec, Ctx, Option, Slot

FAMILY = "Time to event"
KEYS = ("surv_km", "surv_cif", "surv_cox")
MAX_CURVES = 12

_TIME = Slot("time", "Time from the start of observation", "continuous", help="One unit for all rows, for example days since admission.")
_STATUS = Slot("status", "How the observation ended", "categorical", help="A column with one code per row: event, last observation, other event.")
_ID = Slot("id", "Person or admission (optional, checks for repeated rows)", "any", 0, 1,
           help="Rows without a number are left out, because the program cannot check them.")
ENTRY = Slot("entry", "Late entry: time at which observation began (optional)", "continuous", 0, 1,
             help="Only if some people came under observation after time 0. They count as at risk from then on.")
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


def rounded(x: Any) -> Any:
    """Times with 12 significant digits, as in the R code, so that 1.1 + 2.2 and 3.3 are the same time."""
    return x.astype(float).map(lambda v: float(f"{v:.12g}"))


def check_entry(f: Any, start: str, stop: str) -> None:
    """Start of observation: a number of 0 or more that lies before the end of the same row."""
    a, b = rounded(f[start]), rounded(f[stop])
    bad = a.notna() & b.notna() & ~(a.ge(0) & (a < b))
    if bad.any():
        _refuse("s01.entry.invalid", f"{_rows(bad)}.")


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
        if vars_.get("entry"):
            check_entry(f, vars_["entry"][0], t)
        d = f.dropna()
        if vars_.get("id") and key != "surv_cox_ss":
            rep = d.duplicated(vars_["id"][0], keep=False)
            if rep.any():
                _refuse("s01.rows.repeated", f"{_rows(rep)}.")
        ev = d[s] == opts["event"]
        if not ev.any():
            _refuse("s01.events.none")
        comp = opts.get("competing") is not None and bool((d[s] == opts["competing"]).any())
        if key in ("surv_km", "surv_aft") and comp and not opts.get("net_confirmed"):
            _refuse("s01.km.competing" if key == "surv_km" else "s06.aft.competing", f"{int((d[s] == opts['competing']).sum())} rows end with the competing event.")
        if key in ("surv_cif", "surv_fg") and not comp:
            _refuse("s02.cif.no_competing")
        g = (vars_.get("group") or [None])[0]
        if g is not None and d[g].nunique() > MAX_CURVES:
            raise AnalysisInputError(f"{ds.var(g).display_name} has more than {MAX_CURVES} groups.")

    return check


def _labels(ctx: Ctx, key: str) -> str | None:
    c = ctx.opts.get(key)
    return None if c is None else factor_label(ctx.ds, ctx.vars["status"][0], c)


def _head(ctx: Ctx) -> list[str]:
    """Analysed rows `sx_d` (row names kept) with .t and .s: 0 = censored, 1 = event, 2 = competing event."""
    used = list(dict.fromkeys(a for s in ctx.vars for a in ctx.aliases(s)))
    t, s, a = ctx.one("time"), ctx.one("status"), ctx.aliases("entry")
    codes = [(1, _labels(ctx, "event")), (0, _labels(ctx, "censored")), (2, _labels(ctx, "competing"))]
    codes = [(n, x) for n, x in codes if x is not None]
    return [f"sx_d <- sx_complete(dat, {r_vec(used)})",
            f"sx_d$.t <- signif(as.numeric(sx_d${t}), 12)   # 12 digits: 1.1 + 2.2 and 3.3 are the same time",
            *([f"sx_d$.a <- signif(as.numeric(sx_d${a[0]}), 12)", "if (any(!is.finite(sx_d$.a)) || any(sx_d$.a < 0) || any(sx_d$.a >= sx_d$.t)) stop(\"Invalid start of observation.\")"]
              if a else []),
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
    graphics::mtext(vapply(at, function(a) sum(risk$g == gs[i] & risk$t >= a & (if (is.null(risk$a)) TRUE else risk$a < a | (a == 0 & risk$a == 0))), 0), 1, 3.4 + 1.1 * i, at = at, cex = 0.8) }
  if (length(gs) > 1) graphics::legend(if (rising) "topleft" else "bottomleft", legend = gs, col = cols[seq_along(gs)], lty = seq_along(gs), lwd = 2, bty = "n")
}
"""


_LOGRANK_LATE = r"""  sx_logrank <- function(a, t, e, g) {   # risk set at s: a < s <= t; survdiff does not take a start time
    lv <- levels(g); K <- length(lv); O <- as.numeric(tapply(e, g, sum)); E <- numeric(K); V <- matrix(0, K, K)
    for (s in sort(unique(t[e == 1]))) { r <- a < s & t >= s; n <- sum(r); d <- sum(r & t == s & e == 1)
      p <- as.numeric(table(g[r])) / n; E <- E + d * p
      if (n > 1) V <- V + d * (n - d) / (n - 1) * (diag(p, K) - tcrossprod(p)) }
    k <- which(E > 0)[-1]; u <- (O - E)[k]; D <- sqrt(diag(V)[k]); if (length(k) && (any(D <= 0) || qr(V[k, k, drop = FALSE] / outer(D, D), tol = 1e-9)$rank < length(k))) k <- integer()   # groups never at risk together
    list(n = as.numeric(table(g)), obs = O, exp = E, df = length(k), chisq = if (length(k)) drop(crossprod(u, solve(V[k, k, drop = FALSE], u))) else NA_real_) }"""


def _km(ctx: Ctx) -> str:
    conf, comp = ctx.num("conf"), ctx.opts.get("competing") is not None
    late = bool(ctx.aliases("entry"))
    y = "survival::Surv(.a, .t, .e)" if late else "survival::Surv(.t, .e)"
    L = [*_head(ctx), *_group(ctx),
         "sx_d$.e <- as.integer(sx_d$.s == 1)",
         "sx_one <- function(lv) { d <- sx_d[sx_d$.g == lv, ]",
         f"  survival::survfit({y} ~ 1, data = d, conf.int = {conf}, conf.type = \"log-log\") }}",
         "sx_lv <- levels(sx_d$.g); sx_fits <- stats::setNames(lapply(sx_lv, sx_one), sx_lv)",
         "sx_sum <- do.call(rbind, lapply(sx_lv, function(lv) { f <- sx_fits[[lv]]; q <- stats::quantile(f, 0.5); e <- sum(f$n.event)",
         "  data.frame(group = lv, n = sum(sx_d$.g == lv), events = e, censored = sum(sx_d$.g == lv) - e, median = unname(q$quantile), median_ci_low = unname(q$lower),",
         "    median_ci_high = unname(q$upper), last_time = max(f$time), survival_at_last_time = utils::tail(f$surv, 1)) }))",
         "sx_cur <- do.call(rbind, lapply(sx_lv, function(lv) { f <- sx_fits[[lv]]",
         "  data.frame(group = lv, time = f$time, at_risk = f$n.risk, events = f$n.event, censored = f$n.censor, estimate = f$surv,",
         "    se = f$surv * f$std.err, ci_low = ifelse(f$surv < 1, f$lower, NA_real_), ci_high = ifelse(f$surv < 1, f$upper, NA_real_)) }))",
         "sx_add(\"Survival summary\", sx_sum, notes = \"Median: first time at which the curve reaches 0.5 (the middle of the interval when it stays exactly at 0.5). "
         "Empty = not reached. Limits from the log-log limits of the curve.\")",
         "sx_add(\"Survival curve\", sx_cur, notes = \"Kaplan-Meier. at_risk is counted before the events and removals of that time. se: Greenwood. "
         "Limits: log-log scale; empty before the first event and when the curve is at 0.\")",
         "if (length(sx_lv) > 1) {",
         *([_LOGRANK_LATE, "  sx_lr <- sx_logrank(sx_d$.a, sx_d$.t, sx_d$.e, sx_d$.g); sx_q <- sx_lr$df"] if late else
           ["  sx_lr <- tryCatch(survival::survdiff(survival::Surv(.t, .e) ~ .g, data = sx_d, rho = 0), error = function(e) list(n = as.vector(table(sx_d$.g)), obs = as.vector(tapply(sx_d$.e, sx_d$.g, sum)), exp = rep(NA_real_, nlevels(sx_d$.g)))); sx_q <- sum(sx_lr$exp > 0, na.rm = TRUE) - 1"]),
         "  if (sx_q < 1) sx_checks <- c(sx_checks, \"No log-rank test: at least one group was never at risk together with the others at the times of the events, or the events leave no variation. Leave such a group out to compare the rest.\") else {",
         "  sx_lp <- stats::pchisq(sx_lr$chisq, sx_q, lower.tail = FALSE, log.p = TRUE)",
         "  sx_add(\"Log-rank test\", data.frame(chi2 = sx_lr$chisq, df = sx_q, p = exp(sx_lp), log10_p = sx_lp / log(10)),",
         "    notes = \"Tests whether the hazards are equal over the whole period. It does not measure the size of a difference.\") }",
         "  sx_add(\"Log-rank groups\", data.frame(group = sx_lv, n = as.vector(sx_lr$n), observed = sx_lr$obs, expected = sx_lr$exp),",
         "    notes = \"Expected events if the hazards were equal; tied times with the hypergeometric variance.\")",
         "  sx_tt <- sort(unique(sx_d$.t[sx_d$.e == 1])); sx_mat <- sapply(sx_fits, function(f) stats::stepfun(f$time, c(1, f$surv))(sx_tt))",
         "  sx_mat <- matrix(sx_mat, nrow = length(sx_tt)); sx_ok <- outer(sx_tt, sapply(sx_fits, function(f) max(f$time)), \"<=\")",
         "  sx_cross <- FALSE",
         "  for (i in seq_len(ncol(sx_mat) - 1)) for (j in (i + 1):ncol(sx_mat)) { z <- (sx_mat[, i] - sx_mat[, j])[sx_ok[, i] & sx_ok[, j]]",
         "    if (any(z > 1e-12) && any(z < -1e-12)) sx_cross <- TRUE }",
         "  if (sx_cross && sx_q >= 1) sx_checks <- c(sx_checks, \"The curves cross. The log-rank test can miss differences that change direction over time; compare the curves themselves.\")",
         "}",
         "if (any(sx_sum$events < 5)) sx_checks <- c(sx_checks, \"Fewer than 5 events in a group: the curve and its limits are very uncertain.\")"]
    if late:
        L.append("sx_f1 <- tapply(sx_d$.a, sx_d$.g, min); for (lv in names(sx_f1)[sx_f1 > 0]) sx_checks <- c(sx_checks, paste0(\"Nobody was observed before time \", format(sx_f1[[lv]]), if (length(sx_f1) > 1) paste0(\" in group \", lv), \". This curve holds only for people without the event until then.\"))\n"
                 "for (lv in sx_lv) { k <- sx_d$.g == lv; u <- sort(unique(sx_d$.t[k])); z <- u[vapply(u, function(v) !any(sx_d$.a[k] <= v & sx_d$.t[k] > v) && any(sx_d$.t[k] > v), TRUE)]   # everybody gone, others enter later\n"
                 "  if (length(z)) sx_checks <- c(sx_checks, paste0(\"Group \", lv, \": nobody was at risk just after time \", format(z[1]), \", and others enter later. The curve cannot see what happens in between.\")) }")
        L.append("for (lv in sx_lv) { f <- sx_fits[[lv]]; z <- which(f$surv <= 0)\n  if (length(z) && any(sx_d$.t[sx_d$.g == lv] > f$time[z[1]])) sx_checks <- "
                 "c(sx_checks, paste0(\"Group \", lv, \": everybody at risk at time \", format(f$time[z[1]]), \" had the event, so the curve falls to 0 and stays there, although other "
                 "people are observed later. Choose a later starting point, from which enough people are observed.\")) }\n"
                 "if (any(sx_cur$at_risk[sx_cur$events > 0] < 5)) sx_checks <- c(sx_checks, \"At some event times fewer than 5 people are at risk (late entry): the curve is unstable there.\")")
    if comp:
        L.append("if (any(sx_d$.s == 2)) sx_checks <- c(sx_checks, \"The competing event is treated as censored, as you confirmed. 1 minus this curve is a net risk in an "
                 "imagined setting without the competing event, not the observed risk. Use cumulative incidence for that.\")")
    late_col = "a = sx_d$.a, " if late else ""
    L += [_PLOT, f"sx_curves({r_str(ctx.plot_paths[0])}, sx_cur, \"Survival probability\", FALSE, data.frame(t = sx_d$.t, {late_col}g = as.character(sx_d$.g)))",
          f"sx_result <- list(tables = sx_tabs, checks = sx_checks, {_tail()})"]
    return "\n".join(L) + "\n"


def _cif(ctx: Ctx) -> str:
    conf = ctx.num("conf")
    ev, co = _labels(ctx, "event"), _labels(ctx, "competing")
    L = [*_head(ctx), *_group(ctx),
         "sx_d$.m <- factor(sx_d$.s, levels = 0:2, labels = c(\"censored\", \"event\", \"competing\"))",
         f"sx_causes <- {r_vec([str(ev), str(co)])}",
         "sx_lv <- levels(sx_d$.g); sx_cur <- NULL; sx_sum <- NULL",
         "sx_quiet <- function(x) withCallingHandlers(x, warning = function(w) if (grepl(\"NaNs\", conditionMessage(w))) invokeRestart(\"muffleWarning\"))   # limits at 0",
         "for (lv in sx_lv) { d <- sx_d[sx_d$.g == lv, ]",
         f"  f <- sx_quiet(survival::survfit(survival::Surv(.t, .m) ~ 1, data = d, conf.int = {conf}, conf.type = \"log-log\"))",
         "  n1 <- survival::survfit(survival::Surv(.t, .s == 1) ~ 1, data = d); r <- f$n.risk[, 1]; free <- f$pstate[, 1]",
         "  for (k in 1:2) { j <- match(c(\"event\", \"competing\")[k], f$states)",
         "    est <- f$pstate[, j]; z <- est <= 0 | est >= 1 | !(f$std.err[, j] > 0)   # no interval at 0 and 1",
         "    lo <- ifelse(z, NA, f$lower[, j]); hi <- ifelse(z, NA, f$upper[, j])",
         "    sx_cur <- rbind(sx_cur, data.frame(group = lv, outcome = sx_causes[k], time = f$time, at_risk = r, events = f$n.event[, j],",
         "      censored = f$n.censor[, 1], estimate = est, se = f$std.err[, j], ci_low = lo, ci_high = hi, event_free = free))",
         "    w <- length(est); sx_sum <- rbind(sx_sum, data.frame(group = lv, outcome = sx_causes[k], n = nrow(d), events = sum(f$n.event[, j]),",
         "      last_time = max(f$time), cumulative_incidence = est[w], se = f$std.err[w, j], ci_low = lo[w], ci_high = hi[w],",
         "      one_minus_km = if (k == 1) 1 - utils::tail(n1$surv, 1) else NA_real_)) }",
         "  if (max(abs(rowSums(f$pstate) - 1)) > 1e-9) stop(\"Internal check: the probabilities do not add up to 1.\") }",
         "sx_add(\"Cumulative incidence summary\", sx_sum, notes = \"Probability that the event has happened by last_time, while the competing event can "
         "prevent it. one_minus_km treats the competing event as censored: a different quantity, shown only for comparison and not the observed risk.\")",
         "if (length(unique(tapply(sx_d$.t, sx_d$.g, max))) > 1) sx_checks <- c(sx_checks, \"The last time differs between the groups, so the values of the summary are not directly comparable. "
         "Compare the curves at one common time.\")",
         "sx_add(\"Cumulative incidence curve\", sx_cur, notes = \"Aalen-Johansen. At every time both incidences and event_free add up to 1. Limits: log-log scale, pointwise.\")",
         "if (any(sx_sum$events < 5)) sx_checks <- c(sx_checks, \"Fewer than 5 events of one kind in a group: the curve and its limits are very uncertain.\")",
         _PLOT,
         "sx_p <- sx_cur[sx_cur$outcome == sx_causes[1], ]",
         f"sx_curves({r_str(ctx.plot_paths[0])}, sx_p, paste(\"Cumulative incidence:\", sx_causes[1]), TRUE, data.frame(t = sx_d$.t, g = as.character(sx_d$.g)))",
         f"sx_result <- list(tables = sx_tabs, checks = sx_checks, {_tail()})"]
    return "\n".join(L) + "\n"


def interaction_note(ctx: Ctx, what: str = "hazard ratio") -> str:
    if ctx.opts.get("interactions", "none") == "none" or len(ctx.aliases("predictors")) < 2:
        return ""
    return (f" The model contains interactions: the {what} of a single predictor holds only where the other predictors are 0 or at their reference level, "
            f"and the value of a product term is a ratio of two such ratios.")


def _profiles(ctx: Ctx, more: list[str] | None = None) -> list[str]:
    """Named reference profiles sx_nd / sx_names_p: the first predictor varied, the others at the mean or the reference level."""
    preds = ctx.aliases("predictors")
    focal, others = preds[0], preds[1:] + [p for p in more or [] if p not in preds]
    split = bool(ctx.aliases("entry"))
    return [
        *([f"sx_b0 <- sx_d[order(sx_d$.a), ]; sx_b0 <- sx_b0[!duplicated(sx_b0${ctx.one('id')}), ]   # first row of each person"] if split else ["sx_b0 <- sx_d"]),
        f"sx_base <- lapply(sx_b0[, {r_vec(others) if others else 'character(0)'}, drop = FALSE], function(v) if (is.factor(v)) factor(levels(v)[1], levels = levels(v)) else mean(v))",
        f"sx_fv <- sx_d${focal}; sx_u <- sort(unique(sx_fv))",
        "sx_fx <- if (is.factor(sx_fv)) factor(levels(sx_fv), levels = levels(sx_fv)) else if (length(sx_u) <= 5) sx_u else unique(unname(stats::quantile(sx_fv, c(0.25, 0.5, 0.75))))",
        f"sx_nd <- do.call(data.frame, c(list({focal} = sx_fx), sx_base)); sx_names_p <- paste0(sx_names[[{r_str(focal)}]], \" = \", as.character(sx_fx))"]


def _cox(ctx: Ctx) -> str:
    from .builders import _rhs

    conf, ties = ctx.num("conf"), ctx.str_("ties")
    preds, strata = ctx.aliases("predictors"), ctx.aliases("strata")
    inter = interaction_note(ctx)
    split = bool(ctx.aliases("entry"))                     # rows (start, stop]: late entry or predictors that change
    surv = "Surv(.a, .t, .e)" if split else "Surv(.t, .e)"
    pid = ctx.one("id") if split else None
    st = f" + strata({strata[0]})" if strata else ""
    L = [*_head(ctx), "sx_d$.e <- as.integer(sx_d$.s == 1)",
         "strata <- survival::strata; Surv <- survival::Surv",
         f"sx_form <- {surv} ~ {_rhs(ctx)}{st}",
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
         f"assumed constant over time. It is not a ratio of probabilities (risk ratio). Wald tests and limits. Factors compare with the reference level.{inter}\")",
         *([f"sx_checks <- c(sx_checks, {r_str(inter.strip())})"] if inter else []),
         "sx_s <- summary(sx_fit); sx_ts <- rbind(sx_s$logtest, sx_s$waldtest, sx_s$sctest)",
         "sx_w <- drop(crossprod(sx_b, solve(sx_V, sx_b))); sx_chi <- c(2 * diff(sx_fit$loglik), sx_w, sx_fit$score)",
         "sx_add(\"Overall tests\", data.frame(test = c(\"likelihood ratio\", \"Wald\", \"score\"), chi2 = sx_chi, df = length(sx_b), p = stats::pchisq(sx_chi, length(sx_b), lower.tail = FALSE)),",
         "  notes = \"All coefficients together against a model without predictors.\")",
         f"sx_add(\"Model fit\", data.frame({'persons = length(unique(sx_d$' + pid + ')), ' if split else ''}n = sx_fit$n, events = sx_fit$nevent, ties = {ties}, log_likelihood_null = sx_fit$loglik[1], log_likelihood = sx_fit$loglik[2],",
         "  AIC = -2 * sx_fit$loglik[2] + 2 * length(sx_b), concordance = unname(sx_fit$concordance[\"concordance\"]), events_per_coefficient = sx_fit$nevent / length(sx_b)),",
         "  notes = \"Partial likelihood: comparable only for the same rows and the same treatment of ties.\")",
         "sx_ph <- tryCatch(survival::cox.zph(sx_fit, transform = \"km\", terms = TRUE, global = TRUE), error = function(e) e)",
         "if (inherits(sx_ph, \"error\")) sx_checks <- c(sx_checks, \"Proportional hazards could not be checked: there are too few different event times for these predictors.\") else {",
         "  sx_pt <- data.frame(term = rownames(sx_ph$table), chi2 = sx_ph$table[, 1], df = sx_ph$table[, 2], p = sx_ph$table[, 3], row.names = NULL)",
         "  sx_add(\"Proportional hazards\", sx_pt, notes = \"Score test on scaled Schoenfeld residuals against the Kaplan-Meier transform of time. A small p speaks against a constant "
         "hazard ratio; a large p does not prove one. Look at the plot as well.\")",
         "  if (any(sx_pt$p < 0.05, na.rm = TRUE)) sx_checks <- c(sx_checks, paste0(\"The hazard ratio may change over time (\", paste(sub(\"^GLOBAL$\", \"all terms together\", sx_pt$term[which(sx_pt$p < 0.05)]), collapse = \", \"), \"). One number then describes an average only.\")) }",
         *([f"sx_pid <- as.character(sx_d${pid}); sx_df <- as.matrix(stats::residuals(sx_fit, type = \"dfbetas\", collapse = sx_pid))",
            "sx_rows <- rownames(sx_d)[match(rownames(sx_df), sx_pid)]   # first row of each person"] if split else
           ["sx_df <- as.matrix(stats::residuals(sx_fit, type = \"dfbetas\")); sx_rows <- rownames(sx_d)"]),
         "sx_mx <- apply(abs(sx_df), 1, max); sx_o <- utils::head(order(-sx_mx), 10)",
         "sx_add(\"Influence\", data.frame(row = sx_rows[sx_o], term = names(sx_b)[max.col(abs(sx_df[sx_o, , drop = FALSE]), ties.method = \"first\")],",
         f"  largest_change_in_se = unname(sx_mx[sx_o])), notes = \"The ten {'persons (first row of each)' if split else 'rows'} that move a coefficient most when left out, in standard errors (approximation). Check them; do not delete them for this reason.\")",
         "if (sx_fit$nevent < 10 * length(sx_b)) sx_checks <- c(sx_checks, paste0(\"Only \", format(sx_fit$nevent / length(sx_b), digits = 2), \" events per coefficient: estimates and limits are unstable.\"))",
         *_profiles(ctx)]
    if strata:
        L += [f"sx_sl <- levels(factor(sx_d${strata[0]})); sx_nd <- do.call(rbind, lapply(sx_sl, function(s) {{ x <- sx_nd; x${strata[0]} <- "
              f"if (is.factor(sx_d${strata[0]})) factor(s, levels = levels(sx_d${strata[0]})) else type.convert(s, as.is = TRUE); x }}))",
              "sx_names_p <- paste0(rep(sx_names_p, length(sx_sl)), \"; stratum \", rep(sx_sl, each = length(sx_names_p)))"]
    net = (" With a competing event this is the survival in an imagined setting without that event, not the observed probability." if ctx.opts.get("competing") is not None else "")
    L += ["sx_pc <- do.call(rbind, lapply(seq_len(nrow(sx_nd)), function(i) {",
          f"  f <- survival::survfit(sx_fit, newdata = sx_nd[i, , drop = FALSE], conf.int = {conf}, conf.type = \"log-log\"); k <- f$n.event > 0; if (!any(k)) return(NULL)   # a stratum without events",
          "  data.frame(group = sx_names_p[i], time = f$time[k], estimate = f$surv[k], se_cumulative_hazard = f$std.err[k], ci_low = f$lower[k], ci_high = f$upper[k]) }))",
          "sx_held <- if (length(sx_base)) paste(sprintf(\"%s = %s\", sx_names[names(sx_base)], vapply(sx_base, function(v) if (is.factor(v)) as.character(v) else format(signif(v, 6)), \"\")), collapse = \"; \") else \"none\"",
          "if (!is.null(sx_pc)) sx_add(\"Adjusted survival curves\", sx_pc, notes = paste0(\"Predicted for one named profile each, other predictors held at: \", sx_held, \". Not an average over the sample. "
          f"Shown only up to the last observed event. Pointwise log-log limits.{net}\"))",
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


def design(ds: Any, f: Any, predictors: list[str], opts: dict[str, Any]) -> Any:
    """Columns of the model without an intercept (reference coding, scaled numbers, products), for the exact checks only."""
    from itertools import combinations

    import numpy as np
    import pandas as pd

    blocks = []
    for v in predictors:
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
    return np.hstack(cols)


def monotone(ds: Any, vars_: dict[str, list[str]], opts: dict[str, Any], stay: bool = False) -> bool:
    """True when a Cox coefficient is infinite: a direction d exists in which every event has the largest x'd of its risk set
    (within its stratum), and one risk set is not constant. With m_t = the largest value at risk at event time t this is a
    linear program with one chain of variables per stratum, so its size grows with the rows and not with events x rows.
    With a start of observation the risk sets are not nested: the event times of a row are then covered by the nodes of a
    binary tree over the event times, which needs at most 2 log2(events) constraints per row."""
    import numpy as np
    from scipy import sparse
    from scipy.optimize import linprog

    t, s, strata, entry = vars_["time"][0], vars_["status"][0], vars_.get("strata") or [], vars_.get("entry") or []
    f = ds.analysis_frame(list(dict.fromkeys([t, s, *vars_["predictors"], *strata, *entry, *(vars_.get("id") or [])]))).dropna()
    X, time, event = design(ds, f, vars_["predictors"], opts), rounded(f[t]).to_numpy(float), (f[s] == opts["event"]).to_numpy()
    start = rounded(f[entry[0]]).to_numpy(float) if entry else None
    if stay:                                                        # Fine-Gray: after the competing event people stay at risk
        time = np.where((f[s] == opts.get("competing")).to_numpy(), np.inf, time)
    part = f[strata[0]].astype(str).to_numpy() if strata else np.zeros(len(f), int)
    p, ub, eq, obj, nm = X.shape[1], [], [], np.zeros(X.shape[1]), 0
    first = []
    for g in np.unique(part):
        w = part == g
        ts = np.unique(time[w & event])
        if not len(ts):
            continue
        if start is not None:
            nm = _tree_rows(X, time, start, event, w, ts, nm, ub, eq, obj, first)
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
        c[p + np.asarray(j)] -= n
    try:
        r = linprog(c, A_ub=A, b_ub=None if A is None else np.zeros(A.shape[0]), A_eq=E, b_eq=np.zeros(E.shape[0]),
                    bounds=[(-1, 1)] * p + [(None, None)] * nm, method="highs", options={"time_limit": 20.0})
    except (MemoryError, ValueError):
        return False                                                # R's own convergence warning then decides
    return bool(r.status == 0 and -r.fun > 1e-6)


def _tree_rows(X: Any, time: Any, start: Any, event: Any, w: Any, ts: Any, nm: int, ub: list, eq: list, obj: Any, first: list) -> int:
    """Constraints of one stratum with rows (start, stop]. Variables nm + 1 .. nm + 2 m - 1: a tree whose leaves m .. 2 m - 1 are
    the risk-set maxima of the event times; a node is at most its children, a row at most every node that covers it."""
    import numpy as np

    m = len(ts)
    lo, hi = np.searchsorted(ts, start, side="right"), np.searchsorted(ts, time, side="right")      # start < t <= stop
    at = np.flatnonzero(w & (hi > lo))
    child = np.arange(2, 2 * m)
    if len(child):
        ub.append((np.zeros((len(child), X.shape[1])), (child // 2 + nm, child + nm)))
    a, b, who, node = lo[at] + m, hi[at] + m, [], []
    live = np.arange(len(at))
    while len(live):
        for take, idx in (((a[live] & 1) == 1, a[live]), ((b[live] & 1) == 1, b[live] - 1)):
            who.append(at[live[take]])
            node.append(idx[take])
        a[live], b[live] = (a[live] + 1) // 2, b[live] // 2
        live = live[a[live] < b[live]]
    who_, node_ = np.concatenate(who), np.concatenate(node)
    u = np.unique(np.column_stack([node_, np.round(X[who_], 12)]), axis=0)
    ub.append((u[:, 1:], u[:, 0].astype(int) + nm))
    e = np.flatnonzero(w & event)
    u = np.unique(np.column_stack([np.searchsorted(ts, time[e]) + m, np.round(X[e], 12)]), axis=0)
    eq.append((u[:, 1:], u[:, 0].astype(int) + nm))
    obj += (X[at] * (hi - lo)[at][:, None]).sum(axis=0)
    size = np.cumsum(np.bincount(lo[at], minlength=m + 1) - np.bincount(hi[at], minlength=m + 1))[:m]
    first.append((np.arange(m) + m + nm, size))
    return nm + 2 * m


def _preflight(ds: Any, vars_: dict[str, list[str]], opts: dict[str, Any]) -> None:
    if monotone(ds, vars_, opts):
        _refuse("s03.cox.monotone")


def specs() -> list[AnalysisSpec]:
    return [
        AnalysisSpec("surv_km", FAMILY, "Survival curves and log-rank test",
                     "Kaplan-Meier curves with numbers at risk, median time and the log-rank test.",
                     [_TIME, _STATUS, Slot("group", "Groups (optional)", "categorical", 0, 1), ENTRY, _ID],
                     [_EVENT, _CENS, _COMP,
                      Option("net_confirmed", "Treat the competing event as censored (net risk, not the observed risk)", "bool", False), CONF],
                     ["survival"], _km, n_plots=1, missing_data=_MISSING, track_data=True, check=_check("surv_km"), many_levels_ok=("id", "strata"), constant_ok=("status", "entry")),
        AnalysisSpec("surv_cif", FAMILY, "Cumulative incidence with a competing event",
                     "Probability of the event over time when another event can prevent it (Aalen-Johansen).",
                     [_TIME, _STATUS, Slot("group", "Groups (optional)", "categorical", 0, 1), _ID],
                     [_EVENT, _CENS, Option("competing", _COMP.label, "level", None, slot="status"), CONF],
                     ["survival"], _cif, n_plots=1, missing_data=_MISSING, track_data=True, check=_check("surv_cif"), many_levels_ok=("id", "strata"), constant_ok=("status",)),
        AnalysisSpec("surv_cox", FAMILY, "Cox regression (hazard ratios)",
                     "Hazard ratios for one or more predictors, with checks of proportional hazards and influence.",
                     [_TIME, _STATUS, Slot("predictors", "Predictors", "any", 1, 10),
                      Slot("strata", "Strata (own baseline per group, no estimate; optional)", "categorical", 0, 1), _ID],
                     [_EVENT, _CENS, _COMP,
                      Option("ties", "Tied event times", "choice", "efron", [("efron", "Efron (default)"), ("breslow", "Breslow")]),
                      INTERACTIONS, CONF],
                     ["survival"], _cox, n_plots=1, missing_data=_MISSING, track_data=True, check=_check("surv_cox"), preflight=_preflight,
                     many_levels_ok=("id", "strata"), constant_ok=("status",)),
    ]


def capabilities() -> dict[str, Any]:
    from ..core.effects import FeatureStatus
    from ..core.registry import Capability, _ops

    from .survival_ext import specs as more

    spec = {s.key: s for s in specs() + more()}

    def cap(cid: str, key: str, **kw: Any) -> Any:
        return Capability(cid, key, FeatureStatus.IMPLEMENTED_UNVERIFIED, FAMILY,
                          design="independent persons, one or more rows (start, stop] each" if key == "surv_cox_ss" else "independent persons or admissions, one row each",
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
        "surv_fg": cap("S04", "surv_fg", estimator="weighted partial likelihood (Fine-Gray), Breslow ties", inference="Wald z, sandwich clustered by person",
                       interval="Wald on the log scale, weights taken as known", null_value=1.0, estimand="subdistribution hazard ratio",
                       limitations=common + ("predictors are fixed at the start of observation", "no test of a constant ratio", "no limits for predicted curves")),
        "surv_cox_ss": cap("S05", "surv_cox_ss", estimator="Cox partial likelihood with rows (start, stop], Efron or Breslow ties",
                           inference="Wald z; likelihood ratio, Wald and score overall", interval="Wald on the log hazard scale", null_value=1.0,
                           estimand="hazard ratio for the current value of a predictor (cause-specific with competing events)",
                           limitations=common + ("only one event per person", "the program cannot see whether a value was known in time")),
        "surv_aft": cap("S06", "surv_aft", estimator="maximum likelihood, log T = x'B + scale x W", inference="Wald z; likelihood ratio overall",
                        interval="Wald on the log time scale", null_value=1.0, estimand="time ratio",
                        limitations=common + ("Weibull, exponential and log-normal only", "predictors are fixed at the start of observation")),
    }


_TYPED = {"surv_km": ("Survival summary", "Survival curve", "Log-rank test", "Log-rank groups"),
          "surv_cif": ("Cumulative incidence summary", "Cumulative incidence curve"),
          "surv_cox": ("Coefficients", "Overall tests", "Model fit", "Proportional hazards", "Influence", "Adjusted survival curves"),
          "surv_fg": ("Coefficients", "Overall test", "Model fit", "Weights", "Predicted cumulative incidence"),
          "surv_cox_ss": ("Coefficients", "Overall tests", "Model fit", "Proportional hazards", "Influence", "Adjusted survival curves"),
          "surv_aft": ("Coefficients", "Time distribution", "Hazard ratios", "Model fit", "Distributions compared", "Predicted times")}


def typed_body(result: Any, cap: Any, opts: dict[str, Any]) -> dict[str, Any]:
    from ..core.typed_result import TypedResultError, inference_metadata

    have = {t.name: {"columns": list(t.columns), "rows": [list(r) for r in t.rows]} for t in result.tables}
    if _TYPED[result.kind][0] not in have:
        raise TypedResultError(f"{result.kind}: no stored table {_TYPED[result.kind][0]!r}")
    return {"inference": inference_metadata(opts.get("conf")), "sample": {"n": result.n_used, "n_excluded": result.values.get("n_excluded", 0), "rule": _MISSING},
            "estimand": {"quantity": cap.estimand, "confidence_level": opts.get("conf"), "event": str(opts.get("event")),
                         "censored": str(opts.get("censored")), "competing": str(opts.get("competing")), "ties": opts.get("ties")},
            "descriptives": {"survival": {n: have[n] for n in _TYPED[result.kind] if n in have}},
            "diagnostics": [{"check": m} for m in result.messages if m.startswith("Check:")]}


def typed_kinds() -> dict[str, Any]:
    from ..core.typed_result import TypedKind

    return {k: TypedKind(typed_body, {"estimand": ("quantity",)}) for k in _TYPED}


def short_text(result: Any) -> str:
    """Two or three plain sentences for the result view, from the stored tables."""
    from .reporting import fmt_number as n
    from .reporting import fmt_p_text

    def rows(name: str) -> list[dict[str, Any]]:
        t = next((t for t in result.tables if t.name == name), None)
        return [dict(zip(t.columns, r)) for r in t.rows] if t else []

    conf = f"{float((result.inputs.get('options') or {}).get('conf') or 0.95) * 100:g}% CI"
    net = " The competing event counts as censored: these are net results for an imagined setting without it." if any("competing event is treated as censored" in m for m in result.messages) else ""
    end = net + " These are associations in the data, not proof of an effect."
    if result.kind == "surv_km":
        out = "; ".join(f"{r['group']}: {r['events']} events in {r['n']} people, " + (
            f"median {n(r['median'])}" if r["median"] is not None else "median not reached") for r in rows("Survival summary")[:6]) + "."
        for r in rows("Log-rank test"):
            out += f" Log-rank test: {fmt_p_text(r['p'], r.get('log10_p'))}. It does not show the size of a difference."
        return out + net
    if result.kind == "surv_cif":
        return "; ".join(f"{r['group']}: probability of {r['outcome']} by time {n(r['last_time'])} = {n(r['cumulative_incidence'])}"
                         for r in rows("Cumulative incidence summary")[:8]) + "."
    col, word, lo, hi = {"surv_fg": ("subdistribution_hr", "subdistribution hazard ratio", "shr_ci_low", "shr_ci_high"),
                         "surv_aft": ("time_ratio", "time ratio", "tr_ci_low", "tr_ci_high")}.get(
        result.kind, ("hazard_ratio", "hazard ratio", "hr_ci_low", "hr_ci_high"))
    co = [r for r in rows("Coefficients") if r["term"] != "(Intercept)"]
    out = "; ".join(f"{r['term']}: {word} {n(r[col])} ({conf} {n(r[lo])} to {n(r[hi])})" for r in co[:6]) + "."
    if len(co) > 6:
        out += f" {len(co) - 6} more terms are in the table."
    if (result.inputs.get("options") or {}).get("interactions", "none") != "none" and any(":" in str(r["term"]) for r in co):
        out += (" The model contains interactions: the ratio of a single predictor holds only where the other predictors are 0 or at their "
                "reference level.")
    return out + end
