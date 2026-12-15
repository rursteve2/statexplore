"""'Your analysis in R' for multilevel mediation / moderation (v1.6.0 workstream G, M01-M05; registered through
extensions/ws_med, hook EDU_CODE_ROUTES). Concise, copy/export only (never executed by the app).

Mediation (`mlmed_mediation`): the code rebuilds the recorded specification (result.values["mlmed"]["plan"]): the D04
within / between decomposition on the analysed rows, the two lmerTest REML equations (or the cluster-level lm of the
2-2-1 a path, or the stacked nlme model with the app's random part and lmeControl), the level-specific products and
the recorded interval with the same seed, RNG kind and draw / resampling order (cluster bootstrap with relabelled
clusters and the app's invalid-replicate rule; independent or joint Monte Carlo). Every operation is the one the app
performs, so the status is EXACT_EQUIVALENT (tests/test_v160_med_educode.py replays it in a fresh Rscript).
Moderation (`mlmed_moderation`): E's structured-model code (export/edu_code_routes/mixed_struct.structured, EXACT
for lmer / glmer) for the recorded model, plus the conditional effects L b with SE sqrt(L V L') and the contrast df.
"""
from __future__ import annotations

import copy

from .common import RecordError, RecordView, begin, data_block, num
from .rsafe import r_str, rvec_str

EX = "EXACT_EQUIVALENT"


def _plan(rv: RecordView) -> dict:
    mm = (getattr(rv.result, "values", {}) or {}).get("mlmed") or {}
    p = mm.get("plan")
    if not isinstance(p, dict):
        raise RecordError("the fitted mediation specification was not recorded with this result")
    return p | {"wvals": mm.get("wvals") or []}


def _vec(xs) -> str:
    return "c(" + ", ".join(num(float(v)) for v in xs) + ")" if xs else "numeric(0)"


def _quant_fn(p: dict) -> list[str]:
    """R function of the reported quantities from named coefficient vectors (the app's order and arithmetic)."""
    L = ["quantities <- function(cm, cy, sab = 0) {   # level-specific products (never across levels)", "  out <- c()"]
    for pa in p["paths"]:
        add = " + sab" if (p["random"] and pa["level"] == "within") else " + 0"
        L.append(f"  out[\"ind.{pa['level']}\"] <- unname(cm[\"{pa['a']}\"]) * unname(cy[\"{pa['b']}\"]){add}"
                 f"   # {pa['level']} indirect")
    if p["stage"] != "none":
        pa = p["paths"][p["target_i"] - 1]
        L += [f"  a <- unname(cm[\"{pa['a']}\"]); b <- unname(cy[\"{pa['b']}\"]); w <- {_vec(p['wvals'])}"]
        if p["stage"] == "first":
            L += ["  a3 <- unname(cm[\"int\"]); cond <- (a + a3 * w) * b; idx <- a3 * b   # first stage: (a + a3 w) b"]
        else:
            L += ["  b3 <- unname(cy[\"int\"]); cond <- a * (b + b3 * w); idx <- a * b3   # second stage: a (b + b3 w)"]
        L += ["  out[paste0(\"cond.\", seq_along(w))] <- cond", "  out[\"index\"] <- idx   # index of moderated mediation"]
        if len(p["wvals"]) > 1:
            L += ["  out[paste0(\"contrast.\", seq_len(length(w) - 1L))] <- idx * diff(w)"]
    L += ["  out", "}"]
    return L


def _prep_fn(p: dict, design: str) -> list[str]:
    L = ["decompose <- function(v, g) {   # within = v - cluster mean; between = cluster mean - mean of cluster means",
         "  gm <- stats::ave(v, g, FUN = mean); cm <- tapply(v, g, mean)", "  list(w = v - gm, b = gm - mean(cm))",
         "}", "prepare <- function(d) {", "  d$g <- factor(as.character(d$g))"]
    if design == "111":
        L.append("  k <- decompose(d$x, d$g); d$xw <- k$w; d$xb <- k$b")
    if design in ("111", "211"):
        L.append("  k <- decompose(d$m, d$g); d$mw <- k$w; d$mb <- k$b")
    if p["stage"] != "none" and p["wlevel"] == "L1":
        L.append("  k <- decompose(d$w, d$g); d$ww <- k$w; d$wb <- k$b")
    if p["stage"] != "none":
        L.append(f"  d$int <- d[[\"{p['int_of']}\"]] * d[[\"{p['wuse']}\"]]   # moderation product")
    L += ["  d", "}"]
    return L


def _form(lhs: str, terms: list[str], ri: bool = True) -> str:
    return f"{lhs} ~ {' + '.join(terms + (['(1 | g)'] if ri else []))}"


def mediation(rv: RecordView):
    p = _plan(rv)
    design = rv.opt("design")
    y, x, m, g = (rv.one(k) for k in ("outcome", "predictor", "mediator", "cluster"))
    w = rv.names("moderator")
    cols = [y, x, m, g] + w
    s, nm = begin(rv, "edu.mlmed_mediation", EX, "multilevel mediation (level-specific indirect effects)")
    D = nm.dollar
    data_block(s, nm, rv, cols, complete=cols, n_check=rv.n_used, factors=[],
               rows_note="Long format: one row per observation; the cluster column identifies the level-2 unit.")
    parts = [f"y = as.numeric({D('your_data', y)})", f"x = as.numeric({D('your_data', x)})",
             f"m = as.numeric({D('your_data', m)})", f"g = as.character({D('your_data', g)})"]
    if w:
        parts.append(f"w = as.numeric({D('your_data', w[0])})")
    s.add("Data", "d <- data.frame(" + ", ".join(parts) + ", stringsAsFactors = FALSE)", *_prep_fn(p, design),
          "dp <- prepare(d)")
    s.explain("decompose()", "Within component = value minus its cluster mean; between component = cluster mean minus "
              "the mean of the cluster means (each cluster once). Both equations use the components, so a within and a "
              "between path are never multiplied together.")
    conf = num(rv.opt("conf", 0.95))
    s.need("lme4", "lmerTest")
    s.add("Fit", *_quant_fn(p))
    if p["estimation"] == "separate":
        if p["m_cluster"]:
            wts = ", weights = n_j" if p["weight"] == "observation" else ""
            cl_cols = list(dict.fromkeys(["m"] + [t for t in p["mterms"] if t != "int"] +
                                         ([p["int_of"], p["wuse"]] if p["stage"] != "none" else [])))
            prod = (f"; cl$int <- cl[[\"{p['int_of']}\"]] * cl[[\"{p['wuse']}\"]]" if p["stage"] != "none" else "")
            s.add("Fit", "fit_paths <- function(dp, lmer) {",
                  "  sp <- split(seq_len(nrow(dp)), dp$g)   # one row per cluster (2-2-1 a path)",
                  f"  cl <- as.data.frame(lapply(stats::setNames({rvec_str(cl_cols)}, {rvec_str(cl_cols)}), "
                  "function(v) vapply(sp, function(i) dp[[v]][i[1]], 0)))",
                  "  cl$n_j <- vapply(sp, length, 0L)" + prod,
                  f"  list(m = stats::lm({_form('m', p['mterms'], False)}, data = cl{wts}),",
                  f"       y = lmer({_form('y', p['yterms'])}, data = dp, REML = TRUE))", "}")
            s.explain("lm(m ~ x, data = cl)", "The a path of a 2-2-1 design is a cluster-level regression: one row per "
                      "cluster, " + ("every cluster weighted equally." if not wts else "weighted by cluster size."))
        else:
            s.add("Fit", "fit_paths <- function(dp, lmer) list(",
                  f"  m = lmer({_form('m', p['mterms'])}, data = dp, REML = TRUE),",
                  f"  y = lmer({_form('y', p['yterms'])}, data = dp, REML = TRUE))")
        s.add("Fit", "coef_of <- function(f) if (inherits(f, \"lm\")) stats::coef(f) else lme4::fixef(f)",
              "fit <- fit_paths(dp, lmerTest::lmer)",
              "cm <- coef_of(fit$m); cy <- coef_of(fit$y)",
              "est <- quantities(cm, cy); est   # level-specific indirect associations")
        s.add("Results", "summary(fit$m)$coefficients   # M equation (Satterthwaite df for lmer)",
              "summary(fit$y)$coefficients   # Y equation")
    else:
        rnd = ("list(g = nlme::pdBlocked(list(nlme::pdSymm(~ 0 + M_xw + Y_mw), nlme::pdDiag(~ 0 + M_1 + Y_1))))"
               if p["random"] else "list(g = nlme::pdDiag(~ 0 + M_1 + Y_1))")
        fx = " + ".join(["M_1"] + [f"M_{t}" for t in p["mterms"]] + ["Y_1"] + [f"Y_{t}" for t in p["yterms"]])
        s.need("nlme")
        s.add("Fit", "n <- nrow(dp); sm <- rep(c(1, 0), each = n); sy <- 1 - sm   # stacked data: M rows, then Y rows",
              "st <- data.frame(z = c(dp$m, dp$y), dv = factor(rep(c(\"M\", \"Y\"), each = n), levels = c(\"M\", \"Y\")),",
              "                 g = factor(rep(as.character(dp$g), 2)), M_1 = sm, Y_1 = sy)",
              f"for (t in {rvec_str(p['mterms'])}) st[[paste0(\"M_\", t)]] <- sm * rep(dp[[t]], 2)",
              f"for (t in {rvec_str(p['yterms'])}) st[[paste0(\"Y_\", t)]] <- sy * rep(dp[[t]], 2)",
              f"fit <- nlme::lme(z ~ 0 + {fx},",
              f"  random = {rnd},",
              "  weights = nlme::varIdent(form = ~ 1 | dv), data = st, method = \"REML\",",
              "  control = nlme::lmeControl(msMaxIter = 500L, msMaxEval = 2000L, maxIter = 500L))",
              "b <- nlme::fixef(fit)",
              "split_b <- function(b) { cm <- b[startsWith(names(b), \"M_\")]; names(cm) <- sub(\"^M_\", \"\", names(cm))",
              "  cy <- b[startsWith(names(b), \"Y_\")]; names(cy) <- sub(\"^Y_\", \"\", names(cy)); list(m = cm, y = cy) }",
              "G <- as.matrix(nlme::getVarCov(fit))" + ("; sab <- G[\"M_xw\", \"Y_mw\"]   # Cov(a_j, b_j)"
                                                       if p["random"] else "; sab <- 0"),
              "est <- quantities(split_b(b)$m, split_b(b)$y, sab); est")
        s.add("Results", "cbind(estimate = b, se = sqrt(diag(vcov(fit))))   # Wald z (stacked model)", "G")
        s.explain("nlme::lme(z ~ 0 + ...)", "Joint (stacked) model of the M and Y equations (Bauer, Preacher & Gil "
                  "2006): dv-specific intercepts and slopes, residual variance per outcome (varIdent)" +
                  ("; random a and b paths with their covariance, so the average within indirect effect is "
                   "a b + Cov(a_j, b_j)." if p["random"] else "."))
    # ---- interval
    iv, B, R, seed = p["interval"], int(p["B"]), int(p["R"]), int(p["seed"])
    s.add("Interval", f"pr <- c((1 - {conf}) / 2, 1 - (1 - {conf}) / 2)",
          "draw <- function(R, mu, V) { Z <- matrix(stats::rnorm(R * length(mu)), R, length(mu)); "
          "sweep(Z %*% chol(V), 2, mu, \"+\") }")
    if iv == "bootstrap":
        s.add("Interval",
              f"B <- {B}L; RNGkind(\"L'Ecuyer-CMRG\"); set.seed({seed}L)",
              "lv <- levels(factor(as.character(d$g))); J <- length(lv)",
              "idx <- matrix(sample.int(J, J * B, replace = TRUE), nrow = B, byrow = TRUE)   # clusters per replicate",
              "rows_of <- split(seq_len(nrow(d)), factor(as.character(d$g), levels = lv))",
              "one_rep <- function(b) {   # refit both equations on the resampled, relabelled clusters",
              "  k <- idx[b, ]; db <- d[unlist(rows_of[k], use.names = FALSE), , drop = FALSE]",
              "  db$g <- rep(seq_len(J), times = lengths(rows_of[k]))   # a cluster drawn twice counts as two clusters",
              "  w <- character()",
              "  r <- tryCatch(withCallingHandlers({ f <- fit_paths(prepare(db), lme4::lmer)",
              "      list(q = quantities(coef_of(f$m), coef_of(f$y)), f = f) },",
              "    warning = function(e) { w <<- c(w, conditionMessage(e)); invokeRestart(\"muffleWarning\") }),",
              "    error = function(e) NULL)",
              "  if (is.null(r)) return(rep(NA_real_, length(est)))   # failed replicate: counted, not redrawn",
              "  conv <- unlist(lapply(Filter(function(f) inherits(f, \"merMod\"), r$f), function(f) f@optinfo$conv$lme4$messages))",
              "  bad <- c(conv[!grepl(\"singular\", conv, ignore.case = TRUE)], w[!grepl(\"singular\", w, ignore.case = TRUE)])",
              "  if (length(bad)) return(rep(NA_real_, length(est)))   # non-converged replicate: counted, excluded",
              "  r$q[names(est)]",
              "}",
              "reps <- matrix(t(vapply(seq_len(B), one_rep, numeric(length(est)))), nrow = B, dimnames = list(NULL, names(est)))",
              "ok <- stats::complete.cases(reps); c(attempted = B, valid = sum(ok))",
              "ci <- if (mean(!ok) > 0.05) NULL else t(apply(reps[ok, , drop = FALSE], 2, stats::quantile, probs = pr, type = 7, names = FALSE))",
              "if (is.null(ci)) message(\"more than 5 % invalid replicates: interval withheld\") else ci")
        s.explain("sample.int(J, J * B, replace = TRUE)", "Cluster bootstrap: whole clusters (the highest independent "
                  "units) are resampled; the index matrix is generated up front from the recorded seed.")
    elif iv == "mc_independent":
        s.add("Interval",
              f"R <- {R}L; RNGkind(\"L'Ecuyer-CMRG\"); set.seed({seed}L)",
              "Dm <- draw(R, cm, as.matrix(vcov(fit$m))); colnames(Dm) <- names(cm)   # M-equation draws first",
              "Dy <- draw(R, cy, as.matrix(vcov(fit$y))); colnames(Dy) <- names(cy)",
              "Q <- matrix(t(vapply(seq_len(R), function(i) quantities(Dm[i, ], Dy[i, ])[names(est)], numeric(length(est)))),",
              "  nrow = R, dimnames = list(NULL, names(est)))",
              "ci <- t(apply(Q, 2, stats::quantile, probs = pr, type = 7, names = FALSE)); ci   # percentile interval")
        s.explain("independent draws", "Draws of the two equations are independent: estimates of different equations "
                  "of a correctly specified recursive model are asymptotically independent (fixed paths only).")
    else:
        s.add("Interval", f"R <- {R}L; RNGkind(\"L'Ecuyer-CMRG\"); set.seed({seed}L)",
              "Db <- draw(R, b, as.matrix(vcov(fit))); colnames(Db) <- names(b)   # all fixed effects jointly")
        if p["random"]:
            s.add("Interval", "pars <- attr(fit$apVar, \"Pars\")   # log SD(a_j), log SD(b_j), log((1+r)/(1-r)), ...",
                  "Dv <- draw(R, pars, fit$apVar); sabs <- exp(Dv[, 1]) * exp(Dv[, 2]) * tanh(Dv[, 3] / 2)")
        else:
            s.add("Interval", "sabs <- rep(0, R)")
        s.add("Interval",
              "Q <- matrix(t(vapply(seq_len(R), function(i) { s <- split_b(Db[i, ]); quantities(s$m, s$y, sabs[i])[names(est)] },",
              "  numeric(length(est)))), nrow = R, dimnames = list(NULL, names(est)))",
              "ci <- t(apply(Q, 2, stats::quantile, probs = pr, type = 7, names = FALSE)); ci   # percentile interval")
    s.meta["omitted"] = ("the tables of assumptions, the design summary and the stored replicate checks of the "
                         "StatExplore result (see Full reproducibility code)")
    return s


def moderation(rv: RecordView):
    from .mixed_struct import structured
    from .rsafe import Names

    vals = getattr(rv.result, "values", {}) or {}
    spec = vals.get("model_spec")
    mo = vals.get("moderation") or {}
    if not isinstance(spec, dict) or not mo:
        raise RecordError("the fitted moderation model was not recorded with this result")
    rv2 = copy.copy(rv)
    rv2.inputs = dict(rv.inputs or {}, model=spec)
    s = structured(rv2)
    s.title = "Your analysis in R: multilevel moderation (conditional effects at declared moderator values)"
    s.route_id = "edu.mlmed_moderation"
    xname = Names(list(rv.vars)).r[rv.one("predictor")]
    fam = rv.opt("family", "gaussian")
    ddf = {"satterthwaite": "Satterthwaite", "kenward_roger": "Kenward-Roger"}.get(rv.opt("inference"))
    s.add("Conditional effects",
          f"b <- lme4::fixef(fit); V <- as.matrix(vcov(fit)); w_values <- {_vec(mo.get('wvals') or [])}",
          f"ix <- grep(\":\", names(b)); jx <- match({r_str(xname)}, names(b))   # X x W and X columns",
          "slope <- function(L) { e <- sum(L * b); se <- sqrt(drop(t(L) %*% V %*% L))",
          ("  df <- lmerTest::contest1D(fit, L, ddf = " + r_str(ddf) + ")$df" if (fam == "gaussian" and ddf)
           else "  df <- Inf   # Wald z (link scale)"),
          "  c(estimate = e, se = se, df = df) }",
          "Ls <- lapply(w_values, function(w) { L <- rep(0, length(b)); L[jx] <- 1; L[ix] <- w; L })",
          "if (length(w_values) > 1) Ls[[length(Ls) + 1]] <- replace(rep(0, length(b)), ix, w_values[length(w_values)] - w_values[1])",
          "cond <- t(sapply(Ls, slope)); cond   # conditional effect of X at each W value (last row: last minus first)")
    s.explain("L b, sqrt(L V L')", "Conditional effect (simple slope) of X at a declared W value: an explicit "
              "contrast of the fixed effects with the full covariance; the X coefficient alone is the effect at W = 0.")
    return s


def routes(Route) -> list:
    return [
        Route("mlmed_mediation", ("M01", "M02", "M03", "M04"), EX, mediation, "",
              configurations="1-1-1 / 2-1-1 / 2-2-1; separate lmerTest REML equations or stacked nlme model (fixed or "
                             "random a / b paths); cluster bootstrap, independent or joint Monte Carlo intervals with "
                             "the recorded seed; first / second stage moderated mediation",
              packages=("lme4", "lmerTest", "nlme")),
        Route("mlmed_moderation", ("M05",), EX, moderation, "",
              configurations="Gaussian lmerTest (Satterthwaite / Kenward-Roger / z) or binomial / Poisson glmer "
                             "(Laplace); conditional effects of X at the declared W values",
              packages=("lme4", "lmerTest")),
    ]
