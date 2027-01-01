"""Time to an event (v1.9.0, extensions E01-E04): Fine-Gray, Cox with rows (start, stop], accelerated failure time.

Conventions, in addition to analysis.survival:
  - Fine-Gray: people with the competing event stay at risk with the weight G(t-) / G(T-), G = Kaplan-Meier curve of censoring,
    calculated for everybody or per censoring group; Breslow ties as in the original definition; standard errors: sandwich,
    clustered by person, the weights taken as known;
  - start-stop: a row is at risk at t when start < t <= stop. Rows of a person do not overlap, the event or competing event can
    only end the last row, and values that change must be known at the start of their row (the user confirms this);
  - accelerated failure time: log T = x'B + scale x W by maximum likelihood; exp(B) is a time ratio. The distribution is the
    user's choice; the AIC table compares the three on the same rows and changes nothing.
Engine: the recommended package `survival`.
"""
from __future__ import annotations

from typing import Any

from ..rbridge.codegen import factor_label, r_str, r_vec
from .framework import CONF, INTERACTIONS, AnalysisSpec, Ctx, Option, Slot
from .survival import (_CENS, _COMP, _EVENT, _ID, _MISSING, _STATUS, _TIME, _check, _cox, _head, _preflight, _profiles, _refuse, _rows,
                       _tail, rounded, FAMILY, design, interaction_note, monotone)

KEYS = ("surv_fg", "surv_cox_ss", "surv_aft")
MAX_FG_ROWS = 1_500_000            # about 1.7 GB in R
DISTS = [("weibull", "Weibull (default)"), ("exponential", "Exponential (constant rate)"), ("lognormal", "Log-normal")]


# ---- Fine-Gray ------------------------------------------------------------------------------------------------------

def _fg_size(ds: Any, vars_: dict[str, list[str]], opts: dict[str, Any]) -> int:
    """Rows after the expansion: one per person, plus one per later censoring time for everybody with the competing event."""
    import numpy as np

    t, s, g = vars_["time"][0], vars_["status"][0], (vars_.get("censor_group") or [None])[0]
    f = ds.analysis_frame(list(dict.fromkeys(n for v in vars_.values() for n in v))).dropna()
    total = len(f)
    for _, d in (f.groupby(g, observed=True) if g else [(None, f)]):
        cens = np.unique(d.loc[d[s] == opts.get("censored"), t].astype(float))
        comp = d.loc[d[s] == opts.get("competing"), t].astype(float)
        total += int((len(cens) - np.searchsorted(cens, comp)).sum())
    return total


def _fg_preflight(ds: Any, vars_: dict[str, list[str]], opts: dict[str, Any]) -> None:
    n = _fg_size(ds, vars_, opts)
    if n > MAX_FG_ROWS:
        _refuse("s04.fg.size", f"about {n:,} weighted rows, the limit is {MAX_FG_ROWS:,}.")
    if monotone(ds, vars_, opts, stay=True):
        _refuse("s03.cox.monotone")


_WEIGHTS = r"""sx_fg_rows <- function(time, code, group) {
  # one row (0, T] per person; after a competing event further rows with the weight G(t-) / G(T-) up to the last event.
  # survival::finegray (3.8-12) leaves gaps between these rows when censoring is estimated by group, so it is not used.
  last <- max(time[code == 1]); n <- length(time)
  out <- list(data.frame(row = seq_len(n), start = 0, stop = time, status = as.integer(code == 1), weight = 1))
  for (g in unique(group)) { k <- which(group == g); t <- time[k]; ct <- sort(unique(t[code[k] == 0]))
    keep <- vapply(ct, function(u) 1 - sum(t == u & code[k] == 0) / (sum(t >= u) - sum(t == u & code[k] != 0)), 0)   # events leave first
    G <- c(1, cumprod(keep)); i <- k[code[k] == 2 & t < last]; if (!length(i)) next
    a <- findInterval(time[i], ct); b <- a - (time[i] %in% ct)   # censoring times up to T, and before T
    m <- length(ct) - a + 1; who <- rep(seq_along(i), m); step <- sequence(m) - 1
    start <- ifelse(step == 0, time[i][who], c(0, ct)[a[who] + step + 1]); stop <- c(ct, Inf)[a[who] + step + 1]
    x <- data.frame(row = i[who], start = start, stop = pmin(stop, last), status = 0L, weight = G[a[who] + step + 1] / G[b[who] + 1])
    out[[length(out) + 1]] <- x[x$start < x$stop & x$weight > 0, ] }
  Reduce(rbind, out) }"""


def _fg(ctx: Ctx) -> str:
    from .builders import _rhs

    conf, preds, cg = ctx.num("conf"), ctx.aliases("predictors"), ctx.aliases("censor_group")
    L = [*_head(ctx), "Surv <- survival::Surv",
         "sx_ut <- sort(unique(sx_d$.t)); sx_d$.u <- match(sx_d$.t, sx_ut)   # only the order of the times matters",
         _WEIGHTS, f"sx_w <- sx_fg_rows(sx_d$.u, sx_d$.s, {'as.character(sx_d$' + cg[0] + ')' if cg else 'rep(' + r_str('all') + ', nrow(sx_d))'})",
         f"sx_w <- cbind(sx_d[sx_w$row, {r_vec(preds)}, drop = FALSE], .id = sx_w$row, fgstart = sx_w$start, fgstop = sx_w$stop, fgstatus = sx_w$status, fgwt = sx_w$weight)",
         "sx_warn <- character()",
         f"sx_fit <- withCallingHandlers(survival::coxph(Surv(fgstart, fgstop, fgstatus) ~ {_rhs(ctx)}, data = sx_w, weights = fgwt, cluster = .id, ties = \"breslow\",",
         "  control = survival::coxph.control(eps = 1e-10, iter.max = 50)), warning = function(w) { sx_warn <<- c(sx_warn, conditionMessage(w)); invokeRestart(\"muffleWarning\") })",
         "sx_b <- stats::coef(sx_fit)",
         "if (anyNA(sx_b)) stop(\"The model is not identifiable (aliased coefficients): \", paste(names(sx_b)[is.na(sx_b)], collapse = \", \"))",
         "if (length(sx_warn)) stop(\"Withheld: the engine did not reach a reliable solution (\", paste(unique(sx_warn), collapse = \"; \"), \").\")",
         "sx_V <- stats::vcov(sx_fit); sx_se <- sqrt(diag(sx_V)); sx_z <- sx_b / sx_se",
         "if (any(!is.finite(sx_se)) || any(sx_se <= 0)) stop(\"Withheld: the standard errors cannot be calculated.\")",
         f"sx_crit <- stats::qnorm(1 - (1 - {conf}) / 2); sx_lo <- sx_b - sx_crit * sx_se; sx_hi <- sx_b + sx_crit * sx_se",
         "sx_lp <- log(2) + stats::pnorm(abs(sx_z), lower.tail = FALSE, log.p = TRUE)",
         "sx_add(\"Coefficients\", data.frame(term = names(sx_b), B = unname(sx_b), robust_se = unname(sx_se), z = unname(sx_z), p = exp(unname(sx_lp)),",
         "  log10_p = unname(sx_lp) / log(10), ci_low = unname(sx_lo), ci_high = unname(sx_hi), subdistribution_hr = exp(unname(sx_b)),",
         "  shr_ci_low = exp(unname(sx_lo)), shr_ci_high = exp(unname(sx_hi))), notes = \"Subdistribution hazard ratio: above 1 means a higher cumulative incidence of the event, "
         "below 1 a lower one. Its size is not a risk ratio and not the ratio of the rates among people still on observation. It is assumed to be constant over time: there is no test for this here, so look at the plot. Standard errors clustered by person." + interaction_note(ctx, "ratio") + "\")",
         "sx_wald <- drop(crossprod(sx_b, solve(sx_V, sx_b)))",
         "sx_add(\"Overall test\", data.frame(test = \"Wald (robust)\", chi2 = sx_wald, df = length(sx_b), p = stats::pchisq(sx_wald, length(sx_b), lower.tail = FALSE)))",
         "sx_ev <- sum(sx_d$.s == 1)",
         "sx_add(\"Model fit\", data.frame(n = nrow(sx_d), events = sx_ev, competing_events = sum(sx_d$.s == 2), censored = sum(sx_d$.s == 0), weighted_rows = nrow(sx_w),",
         "  events_per_coefficient = sx_ev / length(sx_b)), notes = \"weighted_rows: people with the competing event stay at risk with a weight that falls as others are censored.\")",
         "sx_cp <- which(sx_d$.s == 2); sx_end <- tapply(sx_w$fgstop, factor(sx_w$.id, levels = sx_cp), max); sx_lv0 <- sum(sx_end < max(sx_d$.u[sx_d$.s == 1]))   # weight 0 before the last event",
         "sx_wt <- sx_w[sx_w$fgwt < 1, ]; sx_add(\"Weights\", data.frame(people_with_reduced_weight = length(unique(sx_wt$.id)), weight_falls_to_0 = sx_lv0, smallest_weight = if (sx_lv0 > 0) 0 else min(sx_w$fgwt)),",
         "  notes = \"Only people with the competing event have a weight below 1.\")",
         "if (sx_lv0 > 0) sx_checks <- c(sx_checks, paste0(\"Observation ended for everybody (or for everybody in a censoring group) before the last event: \", sx_lv0, \" people with the competing event then no longer count. Later parts of the curves rest on the others.\"))",
         "if (sx_ev < 10 * length(sx_b)) sx_checks <- c(sx_checks, paste0(\"Only \", format(sx_ev / length(sx_b), digits = 2), \" events per coefficient: estimates and limits are unstable.\"))",
         *_profiles(ctx),
         "sx_pc <- do.call(rbind, lapply(seq_len(nrow(sx_nd)), function(i) { f <- survival::survfit(sx_fit, newdata = sx_nd[i, , drop = FALSE], se.fit = FALSE); k <- f$n.event > 0",
         "  data.frame(group = sx_names_p[i], time = sx_ut[f$time[k]], estimate = 1 - f$surv[k]) }))",
         "sx_add(\"Predicted cumulative incidence\", sx_pc, notes = \"For one named profile each: the first predictor varies, the others stay at their mean or reference level. No limits are calculated.\")",
         f"grDevices::png({r_str(ctx.plot_paths[0])}, width = 1500, height = 1000, res = 170)",
         "sx_py <- tryCatch(survival::cox.zph(sx_fit, transform = \"identity\", terms = FALSE, global = FALSE), error = function(e) NULL)",
         "if (is.null(sx_py)) { graphics::plot.new(); graphics::text(0.5, 0.5, \"The change over time cannot be drawn\") } else {",
         "  sx_rename <- function(x) { for (a in names(sx_names)) x <- gsub(a, paste0(sx_names[[a]], \" \"), x, fixed = TRUE); trimws(x) }",
         "  sx_k <- min(4, ncol(sx_py$y)); graphics::par(mfrow = grDevices::n2mfrow(sx_k), mar = c(4, 4.5, 2, 1))",
         "  for (i in seq_len(sx_k)) { graphics::plot(sx_ut[sx_py$time], sx_py$y[, i], xlab = \"Time\", ylab = \"Log ratio over time\", main = sx_rename(colnames(sx_py$y)[i]), cex.main = 0.9)",
         "    if (length(unique(sx_py$time)) > 5) graphics::lines(stats::lowess(sx_ut[sx_py$time], sx_py$y[, i]), lwd = 2); graphics::abline(h = sx_b[i], lty = 2) } }",
         "invisible(grDevices::dev.off())",
         f"sx_result <- list(tables = sx_tabs, checks = sx_checks, {_tail()})"]
    return "\n".join(L) + "\n"


# ---- start-stop -----------------------------------------------------------------------------------------------------

def _ss_check(ds: Any, vars_: dict[str, list[str]], opts: dict[str, Any]) -> None:
    _check("surv_cox_ss")(ds, vars_, opts)                         # codes, times, start before stop, at least one event
    pid, a, t, s = vars_["id"][0], vars_["entry"][0], vars_["time"][0], vars_["status"][0]
    f = ds.analysis_frame(list(dict.fromkeys(n for v in vars_.values() for n in v)))
    lost = f[pid].isna()
    if lost.any():
        _refuse("s05.ss.no_id", f"{_rows(lost)}.")
    known = f.dropna(subset=[pid, a, t, s])                         # the structure is checked on every row with a known time and ending
    d = known.assign(**{a: rounded(known[a]), t: rounded(known[t])}).sort_values([pid, a, t], kind="stable")
    same = d[pid].eq(d[pid].shift())
    bad = same & (d[a].astype(float) < d[t].astype(float).shift())
    if bad.any():
        _refuse("s05.ss.overlap", f"{_rows(bad.reindex(f.index, fill_value=False))}.")
    late = d[s].ne(opts.get("censored")) & d[pid].eq(d[pid].shift(-1))
    if late.any():
        _refuse("s05.ss.after_end", f"{_rows(late.reindex(f.index, fill_value=False))}.")
    change = [v for v in [*vars_["predictors"], *(vars_.get("strata") or [])] if (d.groupby(pid, observed=True)[v].nunique() > 1).any()]
    if change and not opts.get("known_confirmed"):
        _refuse("s05.ss.future", ", ".join(ds.var(v).display_name for v in change) + ".")


def _lost(ctx: Ctx) -> str:
    """Rows of a known person that are left out because a predictor, a time or the ending is missing."""
    pid, core = ctx.one("id"), r_vec([ctx.one("id"), ctx.one("entry"), ctx.one("time"), ctx.one("status")])
    ev = r_str(factor_label(ctx.ds, ctx.vars["status"][0], ctx.opts["event"]))
    both = r_vec([ctx.one("entry"), ctx.one("time"), ctx.one("status")])
    return (f"sx_lk <- dat[!is.na(dat${pid}) & !stats::complete.cases(dat[, {both}]), , drop = FALSE]\n"
            f"if (nrow(sx_lk)) sx_checks <- c(sx_checks, paste0(\"Rows without a known start, end or ending: \", nrow(sx_lk), \" (persons: \", length(unique(sx_lk${pid})), \"). They are left out, so an event in them is not counted. Complete these rows if you can.\"))\n"
            f"sx_ls <- dat[stats::complete.cases(dat[, {core}]) & !(rownames(dat) %in% rownames(sx_d)), , drop = FALSE]\n"
            f"if (nrow(sx_ls)) sx_checks <- c(sx_checks, paste0(\"Rows left out because a predictor is missing: \", nrow(sx_ls), \" (persons: \", length(unique(sx_ls${pid})), \"; rows with the event: \", sum(as.character(sx_ls${ctx.one('status')}) == {ev}), "
            "\"). These persons are missing completely, count as censored earlier, or have a gap there. If values are missing because of what happened to the person, the result is biased. Fill in the values or leave these persons out completely, and compare.\"))")


def _ss(ctx: Ctx) -> str:
    pid, body = ctx.one("id"), _cox(ctx)
    gaps = [f"sx_go <- order(sx_d${pid}, sx_d$.a); sx_gi <- as.character(sx_d${pid})[sx_go]; sx_gn <- length(sx_go)",
            "sx_gap <- sum(sx_gi[-1] == sx_gi[-sx_gn] & sx_d$.a[sx_go][-1] > sx_d$.t[sx_go][-sx_gn])",
            "if (sx_gap > 0) sx_checks <- c(sx_checks, paste0(\"Gaps between the rows of a person: \", sx_gap, \". During a gap the person does not count as at risk.\"))",
            _lost(ctx)]
    i = body.rindex("sx_result <- list(")
    return body[:i] + "\n".join(gaps) + "\n" + body[i:]


# ---- accelerated failure time ---------------------------------------------------------------------------------------

def aft_infinite(ds: Any, vars_: dict[str, list[str]], opts: dict[str, Any]) -> bool:
    """True when a coefficient is infinite: a direction exists in which x'd is the same for all events and not smaller for the
    censored rows, and larger for one of them (for example, a group without any event)."""
    import numpy as np
    from scipy.optimize import linprog

    f = ds.analysis_frame(list(dict.fromkeys(n for v in vars_.values() for n in v))).dropna()
    X = np.column_stack([np.ones(len(f)), design(ds, f, vars_["predictors"], opts)])
    ev = (f[vars_["status"][0]] == opts["event"]).to_numpy()
    E, C = np.unique(np.round(X[ev], 12), axis=0), np.unique(np.round(X[~ev], 12), axis=0)
    if not len(C):
        return False
    r = linprog(-C.sum(axis=0), A_ub=-C, b_ub=np.zeros(len(C)), A_eq=E, b_eq=np.zeros(len(E)), bounds=[(-1, 1)] * X.shape[1], method="highs")
    return bool(r.status == 0 and -r.fun > 1e-6)


def _aft_check(ds: Any, vars_: dict[str, list[str]], opts: dict[str, Any]) -> None:
    _check("surv_aft")(ds, vars_, opts)
    t = vars_["time"][0]
    f = ds.analysis_frame(list(dict.fromkeys(n for v in vars_.values() for n in v)))
    zero = f.notna().all(axis=1) & f[t].astype(float).eq(0)
    if zero.any():
        _refuse("s06.aft.zero_time", f"{_rows(zero)}.")


def _aft_preflight(ds: Any, vars_: dict[str, list[str]], opts: dict[str, Any]) -> None:
    if aft_infinite(ds, vars_, opts):
        _refuse("s06.aft.infinite")


_AFT = r"""sx_all <- function(p, X, dist) { s <- if (dist == "exponential") 1 else exp(p[ncol(X) + 1]); w <- (log(sx_d$.t) - drop(X %*% p[seq_len(ncol(X))])) / s   # complete log-likelihood
  sum(if (dist == "lognormal") ifelse(sx_d$.e == 1, stats::dnorm(w, log = TRUE) - log(s) - log(sx_d$.t), stats::pnorm(w, lower.tail = FALSE, log.p = TRUE))
      else ifelse(sx_d$.e == 1, w - exp(w) - log(s) - log(sx_d$.t), -exp(w))) }
sx_one <- function(dist, rhs = sx_rhs) {   # NULL unless a second calculation confirms a maximum of the likelihood
  form <- stats::as.formula(paste("Surv(.t, .e) ~", rhs)); X <- stats::model.matrix(stats::as.formula(paste("~", rhs)), sx_d)
  call <- function(...) tryCatch(suppressWarnings(survival::survreg(form, data = sx_d, control = sx_ctl, ...)), error = function(e) NULL)
  ex <- call(dist = "exponential"); if (dist == "exponential") fits <- list(ex) else
    fits <- list(if (!is.null(ex) && !anyNA(stats::coef(ex))) call(dist = dist, init = c(stats::coef(ex), 0)), call(dist = dist))   # the default start of survreg can fail without a warning
  ok <- Filter(function(f) { if (is.null(f) || anyNA(stats::coef(f)) || any(!is.finite(f$var)) || any(diag(as.matrix(f$var)) <= 0)) return(FALSE)
    p <- c(stats::coef(f), if (dist != "exponential") log(f$scale)); l <- sx_all(p, X, dist); L <- tryCatch(t(chol(as.matrix(f$var))), error = function(e) NULL)
    if (is.null(L) || !is.finite(l) || abs(l - f$loglik[2]) > 1e-6 * max(1, abs(l))) return(FALSE)
    for (j in seq_along(p)) { u <- sx_all(p + 1e-3 * L[, j], X, dist); d <- sx_all(p - 1e-3 * L[, j], X, dist)   # joint steps: coefficients can be strongly related
      if (!is.finite(u + d) || abs(u - d) / 2e-3 > 1e-2) return(FALSE) }   # slope in units of one standard error
    TRUE }, fits)
  if (length(ok)) ok[[which.max(vapply(ok, function(f) f$loglik[2], 0))]] }"""


def _aft(ctx: Ctx) -> str:
    from .builders import _rhs

    conf, dist = ctx.num("conf"), ctx.str_("dist")
    L = [*_head(ctx), "sx_d$.e <- as.integer(sx_d$.s == 1)", "Surv <- survival::Surv",
         f"sx_dist <- {dist}; sx_ctl <- survival::survreg.control(rel.tolerance = 1e-12, maxiter = 200)",
         f"sx_rhs <- {r_str(_rhs(ctx))}; sx_mq <- stats::model.matrix(stats::as.formula(paste(\"~\", sx_rhs)), sx_d)",
         "if (qr(sx_mq)$rank < ncol(sx_mq)) stop(\"The model is not identifiable: some predictors are combinations of the others.\")",
         _AFT, "sx_f <- sx_one(sx_dist); if (is.null(sx_f)) stop(\"Withheld: the engine found no reliable solution. The times may not fit this distribution at all (for example, all events at one time), or there are too few events. \",",
         "  \"Try another distribution or fewer predictors.\"); sx_fit <- sx_f; sx_b <- stats::coef(sx_fit)",
         "sx_V <- sx_fit$var; sx_p <- length(sx_b); sx_fix <- sx_dist == \"exponential\"; sx_sc <- if (sx_fix) 1 else sx_fit$scale",
         "if (sx_fix) sx_V <- cbind(rbind(sx_V, 0), 0)   # the scale is fixed at 1",
         "sx_se <- sqrt(diag(sx_V))[seq_len(sx_p)]; if (any(!is.finite(sx_se)) || any(sx_se <= 0)) stop(\"Withheld: the standard errors cannot be calculated.\")",
         f"sx_z <- sx_b / sx_se; sx_crit <- stats::qnorm(1 - (1 - {conf}) / 2); sx_lo <- sx_b - sx_crit * sx_se; sx_hi <- sx_b + sx_crit * sx_se",
         "sx_lp <- log(2) + stats::pnorm(abs(sx_z), lower.tail = FALSE, log.p = TRUE); sx_i <- names(sx_b) == \"(Intercept)\"",
         "sx_tr <- function(x) ifelse(sx_i, NA_real_, exp(unname(x)))",
         "sx_add(\"Coefficients\", data.frame(term = names(sx_b), B = unname(sx_b), se = unname(sx_se), z = unname(sx_z), p = exp(unname(sx_lp)), log10_p = unname(sx_lp) / log(10),",
         "  ci_low = unname(sx_lo), ci_high = unname(sx_hi), time_ratio = sx_tr(sx_b), tr_ci_low = sx_tr(sx_lo), tr_ci_high = sx_tr(sx_hi)),",
         "  notes = \"Time ratio above 1: the event comes later. A time ratio of 1.5 means that every quantile of the time, for example the median, is 1.5 times as long. Coefficients on the log time scale." + interaction_note(ctx, "time ratio") + "\")",
         "sx_s1 <- sqrt(sx_V[sx_p + 1, sx_p + 1])",
         "sx_add(\"Time distribution\", data.frame(distribution = sx_dist, scale = sx_sc, log_scale = log(sx_sc), se_log_scale = if (sx_fix) NA_real_ else sx_s1,",
         "  scale_ci_low = if (sx_fix) NA_real_ else sx_sc * exp(-sx_crit * sx_s1), scale_ci_high = if (sx_fix) NA_real_ else sx_sc * exp(sx_crit * sx_s1),",
         "  weibull_shape = if (sx_dist == \"lognormal\") NA_real_ else 1 / sx_sc), notes = \"Weibull shape = 1 / scale: above 1 the rate of the event rises over time, below 1 it falls. Exponential: the shape is fixed at 1.\")",
         "if (sx_dist != \"lognormal\") { sx_k <- which(!sx_i); sx_lh <- -sx_b[sx_k] / sx_sc",
         "  sx_sh <- vapply(sx_k, function(k) { g <- numeric(sx_p + 1); g[k] <- -1 / sx_sc; g[sx_p + 1] <- if (sx_fix) 0 else sx_b[k] / sx_sc; sqrt(drop(t(g) %*% sx_V %*% g)) }, 0)",
         "  sx_add(\"Hazard ratios\", data.frame(term = names(sx_b)[sx_k], log_hazard_ratio = unname(sx_lh), se = unname(sx_sh), hazard_ratio = exp(unname(sx_lh)),",
         "    hr_ci_low = exp(unname(sx_lh) - sx_crit * sx_sh), hr_ci_high = exp(unname(sx_lh) + sx_crit * sx_sh)), notes = \"The same model read as rates: log hazard ratio = -B / scale. Standard errors by the delta method.\") }",
         "sx_n0 <- sx_one(sx_dist, \"1\"); sx_l0 <- if (is.null(sx_n0)) NA_real_ else sx_n0$loglik[2]; sx_ll <- sx_fit$loglik[2]; sx_q <- sum(!sx_i); sx_np <- sx_p + !sx_fix",
         "sx_add(\"Model fit\", data.frame(n = nrow(sx_d), events = sum(sx_d$.e), log_likelihood = sx_ll, AIC = -2 * sx_ll + 2 * sx_np, parameters = sx_np, lr_chi2 = 2 * (sx_ll - sx_l0), lr_df = sx_q,",
         "  lr_p = stats::pchisq(2 * (sx_ll - sx_l0), sx_q, lower.tail = FALSE)), notes = \"Likelihood ratio test of all predictors together.\")",
         "sx_dd <- c(\"weibull\", \"exponential\", \"lognormal\")",
         "sx_cmp <- do.call(rbind, lapply(sx_dd, function(k) { f <- sx_one(k); ok <- !is.null(f)",
         "  np <- sx_p + (k != \"exponential\"); data.frame(distribution = k, chosen = k == sx_dist, parameters = np, log_likelihood = if (ok) f$loglik[2] else NA_real_, AIC = if (ok) -2 * f$loglik[2] + 2 * np else NA_real_, remark = if (ok) \"\" else \"no reliable solution\") }))",
         "sx_add(\"Distributions compared\", sx_cmp, notes = \"Same rows and predictors. A lower AIC fits better for its number of parameters. The program does not change your choice. Look at the plot as well: if the distribution fits, the steps follow the dashed line.\")",
         "if (sum(sx_d$.e) < 10 * sx_q) sx_checks <- c(sx_checks, paste0(\"Only \", format(sum(sx_d$.e) / sx_q, digits = 2), \" events per coefficient: estimates and limits are unstable.\"))",
         *_profiles(ctx),
         "sx_qf <- if (sx_dist == \"lognormal\") stats::qnorm else function(p) log(-log1p(-p)); sx_pf <- if (sx_dist == \"lognormal\") stats::pnorm else function(w) -expm1(-exp(w))",
         "sx_mm <- stats::model.matrix(stats::delete.response(stats::terms(sx_fit)), sx_nd, xlev = sx_fit$xlevels)",
         "sx_last <- max(sx_d$.t)",
         "sx_pq <- do.call(rbind, lapply(seq_len(nrow(sx_mm)), function(i) do.call(rbind, lapply(c(0.1, 0.5, 0.9), function(q) { w <- sx_qf(q); g <- c(sx_mm[i, ], sx_sc * w)",
         "  eta <- sum(sx_mm[i, ] * sx_b) + sx_sc * w; s <- sqrt(drop(t(g) %*% sx_V %*% g))",
         "  data.frame(group = sx_names_p[i], share_with_event = q, time = exp(eta), se_log_time = s, ci_low = exp(eta - sx_crit * s), ci_high = exp(eta + sx_crit * s), beyond_data = exp(eta) > sx_last) }))))",
         "sx_held <- if (length(sx_base)) paste(sprintf(\"%s = %s\", sx_names[names(sx_base)], vapply(sx_base, function(v) if (is.factor(v)) as.character(v) else format(signif(v, 6)), \"\")), collapse = \"; \") else \"none\"",
         "sx_add(\"Predicted times\", sx_pq, notes = paste0(\"Time by which 10, 50 and 90 percent have the event, for one named profile each; other predictors held at: \", sx_held, \". beyond_data: later than the last observed time, so it rests on the chosen distribution only.\"))",
         "if (any(sx_pq$beyond_data)) sx_checks <- c(sx_checks, \"Some predicted times lie after the last observed time. They rest on the chosen distribution, not on data.\")",
         "sx_cs <- -log1p(-sx_pf((log(sx_d$.t) - stats::predict(sx_fit, type = \"lp\")) / sx_sc))",
         "sx_km <- survival::survfit(Surv(sx_cs, sx_d$.e) ~ 1)",
         f"grDevices::png({r_str(ctx.plot_paths[0])}, width = 1200, height = 1000, res = 170)",
         "sx_ok <- sx_km$surv > 0 & sx_km$n.event > 0; graphics::plot(sx_km$time[sx_ok], -log(sx_km$surv[sx_ok]), type = \"s\", lwd = 2, xlab = \"Cox-Snell residual\", ylab = \"Cumulative hazard of the residuals\")",
         "graphics::abline(0, 1, lty = 2); invisible(grDevices::dev.off())"]
    if ctx.opts.get("competing") is not None:
        L.append("if (any(sx_d$.s == 2)) sx_checks <- c(sx_checks, \"The competing event is treated as censored, as you confirmed: times and ratios describe an imagined setting without it.\")")
    L.append(f"sx_result <- list(tables = sx_tabs, checks = sx_checks, {_tail()})")
    return "\n".join(L) + "\n"


# ---- registration ---------------------------------------------------------------------------------------------------

_PRED = Slot("predictors", "Predictors", "any", 1, 10)
_NET = Option("net_confirmed", "Treat the competing event as censored (net time, not the observed one)", "bool", False)


def specs() -> list[AnalysisSpec]:
    return [
        AnalysisSpec("surv_fg", FAMILY, "Fine-Gray model (subdistribution hazard ratios)",
                     "How predictors are related to the cumulative incidence when a competing event can come first.",
                     [_TIME, _STATUS, _PRED,
                      Slot("censor_group", "Censoring groups (optional)", "categorical", 0, 1,
                           help="Only if people leave observation early at different rates in these groups."), _ID],
                     [_EVENT, _CENS, Option("competing", _COMP.label, "level", None, slot="status"), INTERACTIONS, CONF],
                     ["survival"], _fg, n_plots=1, missing_data=_MISSING, track_data=True, check=_check("surv_fg"), preflight=_fg_preflight, many_levels_ok=("id", "strata"), constant_ok=("status",), shared_ok=("censor_group",)),
        AnalysisSpec("surv_cox_ss", FAMILY, "Cox regression with late entry or changing predictors",
                     "Several rows (start, stop] per person: for predictors that change, or people who come under observation late.",
                     [Slot("entry", "Start of the row", "continuous", help="Time at which this row begins. The person is at risk after this time."),
                      Slot("time", "End of the row", "continuous", help="Time at which this row ends. The person is at risk up to and including this time."),
                      Slot("status", "How the row ended", "categorical", help="Event or competing event only in the last row of a person; every other row ends as censored."),
                      Slot("id", "Person or admission", "any"), _PRED,
                      Slot("strata", "Strata (own baseline per group, no estimate; optional)", "categorical", 0, 1)],
                     [_EVENT, _CENS, _COMP,
                      Option("known_confirmed", "Every value that changes was known at the start of its row", "bool", False),
                      Option("ties", "Tied event times", "choice", "efron", [("efron", "Efron (default)"), ("breslow", "Breslow")]), INTERACTIONS, CONF],
                     ["survival"], _ss, n_plots=1, missing_data=_MISSING, track_data=True, check=_ss_check, preflight=_preflight, many_levels_ok=("id", "strata"), constant_ok=("status", "entry")),
        AnalysisSpec("surv_aft", FAMILY, "Accelerated failure time model (time ratios)",
                     "How much longer or shorter the time to the event is, with a chosen distribution of the times.",
                     [_TIME, _STATUS, _PRED, _ID],
                     [_EVENT, _CENS, _COMP, _NET, Option("dist", "Distribution of the times", "choice", "weibull", DISTS), INTERACTIONS, CONF],
                     ["survival"], _aft, n_plots=1, missing_data=_MISSING, track_data=True, check=_aft_check, preflight=_aft_preflight, many_levels_ok=("id", "strata"), constant_ok=("status",)),
    ]
