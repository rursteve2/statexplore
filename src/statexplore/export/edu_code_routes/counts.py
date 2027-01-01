"""'Your analysis in R' of the v1.9.0 count models (N01-N03) and of diagnostic accuracy (D01, D02R), with the recorded options.
tests/test_v190_counts_accuracy_integration.py runs every route in a fresh R session and compares its numbers with the result."""
from __future__ import annotations

from .common import RecordError, RecordView, begin, data_block, need_opt, num, r_str
from .models import EX, rhs


def _count_data(rv: RecordView, what: str):
    s, nm = begin(rv, f"edu.{rv.key}", EX, what)
    cols = list(dict.fromkeys([rv.one("dependent"), *rv.names("predictors", "zero_predictors", "exposure", "id")]))
    data_block(s, nm, rv, cols, complete=cols, n_check=rv.n_used)
    r, _used = rhs(rv, nm)
    ex = rv.names("exposure")
    off = f"offset(log({nm.s(ex[0])} / {num(need_opt(rv, 'unit'))}))" if ex else ""
    if ex:
        s.explain("offset(log(exposure / unit))", "The exposure enters once, with a fixed coefficient of 1, so the model describes rates.")
    return s, nm, r, off


INDEPENDENT = (
    "# the numerical standard errors are wrong for predictors with large or related values, so the fit uses independent columns (QR)",
    "independent <- function(M) { q <- qr(M, tol = 1e-12); R <- qr.R(q) / sqrt(nrow(M)); d <- sign(diag(R))",
    "  list(Q = sweep(qr.Q(q) * sqrt(nrow(M)), 2, d, \"*\"), back = solve(R * d), names = colnames(M)) }   # back: to the original predictors",
)


def two_part(rv: RecordView):
    hurdle = rv.key == "cnt_hurdle"
    if any("usual starting values led to a worse solution" in m for m in rv.result.messages):
        raise RecordError("this result needed special starting values, which this short script does not use")
    fn, conf = ("hurdle" if hurdle else "zeroinfl"), num(need_opt(rv, "conf"))
    s, nm, r, off = _count_data(rv, "hurdle count model" if hurdle else "zero-inflated count model")
    s.need("pscl")
    z = " + ".join(nm.s(v) for v in rv.names("zero_predictors"))
    dist = "negbin" if need_opt(rv, "dist") == "nb2" else "poisson"
    s.add("Data", *INDEPENDENT, f"cx <- independent(model.matrix(~ {r}, your_data)); X <- cx$Q[, -1, drop = FALSE]",
          *([f"cz <- independent(model.matrix(~ {z}, your_data)); Z <- cz$Q[, -1, drop = FALSE]"] if z else []))
    s.add("Fit", f"fit <- {fn}({nm.s(rv.one('dependent'))} ~ X{' + ' + off if off else ''} | {'Z' if z else '1'}, data = your_data, dist = {r_str(dist)},",
          f"  control = {fn}.control(reltol = 1e-16, maxit = 10000))   # before the bar: counts; after the bar: zeros")
    s.add("Results", "# back to the original predictors", "V <- vcov(fit)", "original <- function(part, C) { i <- startsWith(rownames(V), paste0(part, \"_\")); B <- drop(C$back %*% coef(fit, part)); se <- sqrt(diag(C$back %*% V[i, i, drop = FALSE] %*% t(C$back)))",
          f"  z <- qnorm(1 - (1 - {conf}) / 2); cbind(B, se, ratio = exp(B), lower = exp(B - z * se), upper = exp(B + z * se), p = 2 * pnorm(-abs(B / se))) }}",
          "count_part <- original(\"count\", cx); rownames(count_part) <- cx$names; count_part   # the ratio of an intercept has no meaning",
          "zero_part <- original(\"zero\", cz); rownames(zero_part) <- cz$names; zero_part" if z else "zero_part <- original(\"zero\", list(back = diag(1))); zero_part", "fit$theta   # NB2 only")
    s.add("Diagnostics", "k <- 0:10", "rbind(observed = sapply(k, function(i) mean(fit$y == i)), fitted = colMeans(predict(fit, type = \"prob\", at = k)))   # shares of each count",
          "AIC(fit)")
    s.add("Plot", "barplot(rbind(sapply(k, function(i) mean(fit$y == i)), colMeans(predict(fit, type = \"prob\", at = k))), beside = TRUE,",
          "  names.arg = k, legend.text = c(\"observed\", \"fitted\"))")
    s.explain("zero part", "Here the odds of ANY event (a count of 1 or more)." if hurdle else "Here the odds of an EXTRA zero: above 1 means more zeros.")
    return s


def truncated(rv: RecordView):
    conf, nb = num(need_opt(rv, "conf")), need_opt(rv, "dist") == "nb2"
    s, nm, r, _off = _count_data(rv, "zero-truncated count model")
    y = nm.dollar("your_data", rv.one("dependent"))
    ex = rv.names("exposure")
    lexp = f"log({nm.dollar('your_data', ex[0])} / {num(need_opt(rv, 'unit'))})" if ex else "rep(0, nrow(your_data))"
    s.add("Data", *INDEPENDENT, f"cx <- independent(model.matrix(~ {r}, your_data)); X <- cx$Q; y <- {y}", f"log_exposure <- {lexp}")
    dens = "dnbinom(y, size = exp(par[ncol(X) + 1]), mu = mu, log = TRUE)" if nb else "dpois(y, mu, log = TRUE)"
    zero = "dnbinom(0, size = exp(par[ncol(X) + 1]), mu = mu)" if nb else "exp(-mu)"
    s.add("Fit", "# log-likelihood of counts that cannot be 0: log f(y) - log(1 - f(0))",
          "loglik <- function(par) { mu <- exp(drop(X %*% par[seq_len(ncol(X))]) + log_exposure)", f"  sum({dens} - log1p(-{zero})) }}",
          f"start <- c(coef(glm(y ~ X - 1 + offset(log_exposure), family = poisson())){', 0' if nb else ''})",
          "fit <- optim(start, loglik, method = \"BFGS\", control = list(fnscale = -1, reltol = 1e-15, maxit = 5000, ndeps = rep(1e-5, length(start))))",
          "hessian <- optimHess(fit$par, loglik, control = list(ndeps = rep(1e-4, length(start))))")
    s.add("Results", "# back to the original predictors", f"A <- {'rbind(cbind(cx$back, 0), c(numeric(ncol(X)), 1))' if nb else 'cx$back'}",
          f"B <- drop(A %*% fit$par); se <- sqrt(diag(A %*% solve(-hessian) %*% t(A))); names(B) <- c(cx$names{', ' + chr(34) + 'log(theta)' + chr(34) if nb else ''})",
          f"z <- qnorm(1 - (1 - {conf}) / 2); cbind(B, se, ratio = exp(B), lower = exp(B - z * se), upper = exp(B + z * se), p = 2 * pnorm(-abs(B / se)))")
    s.add("Plot", "hist(y, breaks = seq(0.5, max(y) + 0.5), main = \"Counts (no zero by design)\")")
    s.explain("log1p(-f(0))", "The probability of a zero is cut off, because a zero cannot occur in these data.")
    return s


def _label(rv: RecordView, key: str, slot: str = "reference") -> str | None:
    code = rv.opt(key)
    if code is None:
        return None
    v = rv.var(rv.one(slot))
    hit = [lab for c, lab in zip(v.codes, v.labels) if c == code or str(c) == str(code)]
    if len(hit) != 1:
        raise RecordError(f"the recorded code for {key!r} is not a category of {v.name!r}")
    return hit[0]


def _dx_data(rv: RecordView, what: str, cols: list[str]):
    s, nm = begin(rv, f"edu.{rv.key}", EX, what)
    ref = rv.one("reference")
    cols = list(dict.fromkeys([ref, *cols, *rv.names("id")]))
    data_block(s, nm, rv, cols, complete=None, n_check=None)
    dl = nm.dollar("your_data", ref)
    s.add("Data", "# people without a clear reference are left out, never counted as free of the condition",
          f"present <- ifelse({dl} == {r_str(_label(rv, 'case'))}, 1, ifelse({dl} == {r_str(_label(rv, 'noncase'))}, 0, NA))")
    return s, nm


def table_2x2(rv: RecordView):
    conf = num(need_opt(rv, "conf"))
    s, nm = _dx_data(rv, "diagnostic accuracy at one cutoff", rv.names("score", "result"))
    if rv.names("score"):
        from ...analysis.accuracy import _cutoff

        cut = num(_cutoff(rv.options))
        s.add("Data", f"positive <- signif({nm.dollar('your_data', rv.one('score'))}, 12) {'>=' if need_opt(rv, 'direction') == 'higher' else '<='} signif({cut}, 12)   # 12 digits: 0.1 + 0.2 counts as 0.3")
    else:
        v = nm.dollar("your_data", rv.one("result"))
        s.add("Data", f"positive <- ifelse({v} == {r_str(_label(rv, 'positive', 'result'))}, TRUE, ifelse({v} == {r_str(_label(rv, 'negative', 'result'))}, FALSE, NA))")
    s.add("Data", "use <- !is.na(present) & !is.na(positive)", f"stopifnot(sum(use) == {int(rv.n_used)})")
    s.add("Fit", "TP <- sum(present[use] == 1 & positive[use]); FN <- sum(present[use] == 1 & !positive[use])",
          "FP <- sum(present[use] == 0 & positive[use]); TN <- sum(present[use] == 0 & !positive[use])")
    s.add("Results", f"wilson <- function(x, n) if (n == 0) c(NA, NA, NA) else c(estimate = x / n, prop.test(x, n, conf.level = {conf}, correct = FALSE)$conf.int)   # Wilson limits",
          "suppressWarnings(rbind(sensitivity = wilson(TP, TP + FN), specificity = wilson(TN, TN + FP), PPV_sample = wilson(TP, TP + FP), NPV_sample = wilson(TN, TN + FN)))",
          "c(LR_positive = (TP / (TP + FN)) / (FP / (FP + TN)), LR_negative = (FN / (TP + FN)) / (TN / (FP + TN)))",
          "prevalence <- 0.10   # an assumed prevalence, change it", "sens <- TP / (TP + FN); spec <- TN / (TN + FP)",
          "prevalence * sens / (prevalence * sens + (1 - prevalence) * (1 - spec))   # positive predictive value there")
    s.explain("prop.test(..., correct = FALSE)", "Its interval is the Wilson interval.")
    return s


def roc(rv: RecordView):
    conf, two, grp = num(need_opt(rv, "conf")), rv.names("score2"), rv.names("group")
    s, nm = _dx_data(rv, "ROC curve and AUC", rv.names("score", "score2", "group"))
    sg = lambda k: "" if rv.opt(k, "higher") == "higher" else "-"  # noqa: E731
    dl = lambda v: nm.dollar("your_data", v)  # noqa: E731
    s.add("Data", f"score1 <- {sg('direction')}signif({dl(rv.one('score'))}, 12)   # larger = more positive")
    if two:
        s.add("Data", f"score2 <- {sg('direction2')}signif({dl(two[0])}, 12)", "use <- !is.na(present) & !is.na(score1) & !is.na(score2)   # people with both scores")
    elif grp:
        s.add("Data", f"group <- {dl(grp[0])}", "use <- !is.na(present) & !is.na(score1) & !is.na(group)")
    else:
        s.add("Data", "use <- !is.na(present) & !is.na(score1)")
    s.add("Data", f"stopifnot(sum(use) == {int(rv.n_used)})")
    s.add("Fit", "# share of people in the other class that each person beats (ties count one half)",
          "beats <- function(score, present) { x <- score[present == 1]; y <- score[present == 0]; r <- rank(c(x, y)); m <- length(x); n <- length(y)",
          "  list(x = (r[seq_len(m)] - rank(x)) / n, y = 1 - (r[m + seq_len(n)] - rank(y)) / m) }",
          "auc <- function(b) mean(b$x)", "delong <- function(a, b) cov(a$x, b$x) / length(a$x) + cov(a$y, b$y) / length(a$y)   # covariance (variance if a = b)")
    if grp:
        s.add("Fit", "g <- levels(droplevels(factor(group[use])))", "b1 <- beats(score1[use & group == g[1]], present[use & group == g[1]])", "b2 <- beats(score1[use & group == g[2]], present[use & group == g[2]])")
    else:
        s.add("Fit", "b1 <- beats(score1[use], present[use])")
        if two:
            s.add("Fit", "b2 <- beats(score2[use], present[use])")
    s.add("Results", f"z <- qnorm(1 - (1 - {conf}) / 2); se1 <- sqrt(delong(b1, b1))", "c(AUC = auc(b1), se = se1, lower = max(0, auc(b1) - z * se1), upper = min(1, auc(b1) + z * se1))")
    if two or grp:
        s.add("Results", "d <- auc(b1) - auc(b2)", f"se_d <- sqrt(delong(b1, b1) + delong(b2, b2){' - 2 * delong(b1, b2)' if two else ''})",
              "c(difference = d, se = se_d, lower = d - z * se_d, upper = d + z * se_d, p = 2 * pnorm(-abs(d / se_d)))")
    s.add("Plot", "u <- sort(unique(score1[use]), decreasing = TRUE)", "sens <- sapply(u, function(k) mean(score1[use & present == 1] >= k)); spec <- sapply(u, function(k) mean(score1[use & present == 0] < k))",
          "plot(c(0, 1 - spec), c(0, sens), type = \"b\", pch = 20, xlab = \"1 - specificity\", ylab = \"Sensitivity\"); abline(0, 1, lty = 3)")
    s.explain("beats(...)", "The AUC is the mean of these shares. Their variation gives the DeLong standard error.")
    return s


def routes(Route) -> list:
    return [Route("cnt_zi", ("v1.9:N01",), EX, two_part, "", packages=("pscl",)), Route("cnt_hurdle", ("v1.9:N02",), EX, two_part, "", packages=("pscl",)),
            Route("cnt_trunc", ("v1.9:N03",), EX, truncated, "", configurations="Poisson and NB2, with / without exposure"),
            Route("dx_table", ("v1.9:D01",), EX, table_2x2, ""),
            Route("dx_roc", ("v1.9:D02",), EX, roc, "", configurations="one curve, two scores, two groups (bootstrap: Full reproducibility code)")]
