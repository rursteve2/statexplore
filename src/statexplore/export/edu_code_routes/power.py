"""'Your analysis in R' for the v1.6.0 model-refitting power simulation and planning routes (workstream H, P01-P06;
registered through extensions/ws_power, hook EDU_CODE_ROUTES). Concise, copy/export only (never executed by the app).

* ``sim_code(spec, settings)``: a standalone simulation loop in plain R for a declared design (DGP + planned analysis,
  ``design.simulate.SimSpec.to_dict()``) and Monte Carlo settings (``MCSettings`` fields): L'Ecuyer-CMRG stream i per
  replicate (parallel::nextRNGStream applied i times to the seed), the pinned draw order (WS_POWER_NOTES.md 1.1), the
  planned test with its variance estimation (lmerTest / lme4 / ordinal / geepack as the analysis needs, or the
  labelled known-covariance GLS z control), failures counted and never redrawn, unconditional and conditional power
  with the Wilson interval (Clopper-Pearson at 0 or all rejections) and, in adaptive mode, the precision stopping rule.
  Status ILLUSTRATIVE_TEMPLATE (CONTRACTS.md section 7: a stochastic simulation loop): it is written for the user's
  design, and the developer tests (tests/test_v160_power_educode.py) run it in a fresh Rscript and find the same
  datasets (identity h1 / h2) and the same decisions as the application for the tested designs, but it is not the
  application's engine (no journal, batching or worker processes; a simplified failure classification).
* deterministic planning closed forms (P03 recruitment, P04 ICC / alpha / limits-of-agreement precision and ICC power):
  EXACT_EQUIVALENT - verified against design.planning in a fresh Rscript at the SF tier; the kappa precision code
  computes the exact expectation by enumeration while the application simulates (EQUIVALENT_ESTIMAND_DIFFERENT_METHOD).
"""
from __future__ import annotations

from typing import Any

from .rsafe import r_number, r_str, rvec_str
from .writer import Script

EX = "EXACT_EQUIVALENT"
DIFF = "EQUIVALENT_ESTIMAND_DIFFERENT_METHOD"
ILL = "ILLUSTRATIVE_TEMPLATE"


class SimCodeError(ValueError):
    """A design the concise code does not cover (use the Full reproducibility code)."""


def _n(x: Any) -> str:
    return r_number(x)


def _v(xs) -> str:
    return "c(" + ", ".join(_n(x) for x in xs) + ")"


# ============================================================================================ simulation loop

def _term_names(a: dict[str, Any]) -> tuple[list[str], str]:
    fixed = [list(t) for t in a.get("fixed") or [["trt"]]]
    tgt = sorted(a.get("target") or ["trt"])
    tname = next((":".join(t) for t in fixed if sorted(t) == tgt), None)
    if tname is None:
        raise SimCodeError(f"the tested term {'*'.join(tgt)} is not a fixed term of the planned analysis")
    return [":".join(t) for t in fixed], tname


def _gen_lines(g: dict[str, Any]) -> list[str]:
    """Design frame + one replicate's random part in the pinned draw order (WS_POWER_NOTES.md 1.1)."""
    st, fam = g["structure"], g["family"]
    b = g["beta"]
    G = [list(r) for r in g["G"]]
    q = len(G)
    times = list(g.get("times") or [])
    at = g.get("attrition") or {}
    L = ["# The design is identical in every replicate (rows in the pinned order).",
         f"arms <- {_v(g['arms'])}   # units per arm at the assignment level: control, treatment"]
    if st == "two_level":
        L += ["J <- sum(arms); unit_trt <- rep(c(0, 1), arms)"]
        if times:
            L += [f"times <- {_v(times)}   # visit schedule", "m <- rep(length(times), J)"]
        else:
            L += [f"m <- rep({_v(g['sizes'])}, length.out = J)   # observations per cluster"]
        L += ["design <- data.frame(cluster = rep(seq_len(J), m), occ = sequence(m))",
              "design$trt <- unit_trt[design$cluster]",
              "design$time <- " + ("times[design$occ]" if times else "0"),
              "unit <- design$cluster"]
    elif st == "three_level":
        L += [f"K <- {int(g['sites'])}; C <- {int(g['clusters_per_site'])}; J <- K * C   # sites, clusters per site",
              f"m <- rep({_v(g['sizes'])}, length.out = J)",
              "design <- data.frame(cluster = rep(seq_len(J), m), occ = sequence(m))",
              "design$site <- (design$cluster - 1) %/% C + 1",
              "design$trt <- rep(c(0, 1), arms)[" + ("design$site]   # treatment by site" if int(g.get("assign_level", 3)) == 3
                                                   else "design$cluster]   # treatment by cluster"),
              "design$time <- 0", "unit <- design$cluster"]
    elif st == "crossed":
        L += [f"S <- sum(arms); B <- {int(g['items'])}; Rr <- {int(g.get('reps', 1))}; J <- S   # subjects, items, replicates",
              "design <- expand.grid(r = seq_len(Rr), item = seq_len(B), subject = seq_len(S))[, c(\"subject\", \"item\")]",
              "design$trt <- rep(c(0, 1), arms)[design$subject]; design$occ <- 1L; design$time <- 0",
              "unit <- design$subject"]
    else:
        raise SimCodeError(f"structure {st!r}")
    L.append("N <- nrow(design)")
    gv = [x for r in G for x in r]
    L += [f"G <- matrix({_v(gv)}, {q}, {q}, byrow = TRUE)   # level-2 random-effect covariance"]
    L += ["", "simulate_one <- function() {   # draws in the pinned order"]
    if st == "three_level":
        L.append(f"  v3 <- rnorm(K) * {_n(g['sd3'])}                 # 2. site effects")
    L.append(f"  U <- matrix(rnorm(J * {q}), J, {q}) %*% chol(G)   # 3. level-2 effects")
    if st == "crossed":
        L.append(f"  w <- rnorm(B) * {_n(g['sd_item'])}                 # 4. item effects")
    if g.get("covariate"):
        L.append("  x <- rnorm(N)                                  # 5. covariate")
    ex = g.get("exposure")
    if ex:
        L.append(f"  exposure <- runif(N, {_n(ex[0])}, {_n(ex[1])})  # 6. exposure (offset)")
    eta = _n(b.get("intercept", 0.0))
    for key, expr in (("trt", "design$trt"), ("time", "design$time"), ("trt_time", "design$trt * design$time"),
                      ("x", "x")):
        c = float(b.get(key, 0.0))
        if c != 0.0:      # a + (-c) x equals a - c x exactly in floating point: the same values as StatExplore
            eta += f" {'-' if c < 0 else '+'} {_n(abs(c))} * {expr}"
    eta += " + U[unit, 1]"
    if q == 2:
        eta += " + U[unit, 2] * design$time"
    if st == "three_level":
        eta += " + v3[design$site]"
    if st == "crossed":
        eta += " + w[design$item]"
    L.append("  eta <- " + eta)
    off = " + log(exposure)" if ex else ""
    if fam == "gaussian":
        rho = float(g.get("rho") or 0.0)
        L.append(f"  z <- rnorm(N); e <- {_n(g['sigma'])} * z         # 7. outcome")
        if rho:
            L.append(f"  for (r in seq_len(N)) if (design$occ[r] > 1) e[r] <- {_n(rho)} * e[r - 1] + "
                     f"{_n(g['sigma'])} * sqrt(1 - {_n(rho)}^2) * z[r]   # AR(1) within a unit")
        L.append("  y <- eta + e")
    elif fam == "binomial":
        L.append("  y <- rbinom(N, 1, plogis(eta))                 # 7. outcome")
    elif fam == "poisson":
        L.append(f"  y <- rpois(N, exp(eta{off}))                 # 7. outcome")
    elif fam == "nb2":
        L.append(f"  y <- rnbinom(N, size = {_n(g['theta'])}, mu = exp(eta{off}))   # 7. outcome")
    elif fam == "ordinal":
        L += ["  ystar <- eta + qlogis(runif(N))                # 7. outcome (cumulative logit)",
              f"  y <- 1L + as.integer(rowSums(outer(ystar, {_v(g['thresholds'])}, \">\")))"]
    else:
        raise SimCodeError(f"family {fam!r}")
    mar = "mar_a" in at
    L += ["  ud <- runif(N); ui <- runif(N)                 # 8. attrition (always drawn)",
          "  miss <- logical(N); gone <- FALSE",
          "  for (r in seq_len(N)) {",
          "    if (design$occ[r] == 1) { gone <- FALSE; next }   # the first visit is always observed",
          ("    if (!gone && ud[r] < plogis(" + _n(at["mar_a"]) + " + " + _n(at["mar_b"]) + " * y[r - 1])) gone <- TRUE"
           "   # MAR dropout" if mar else
           f"    if (!gone && ud[r] < {_n(at.get('dropout', 0.0))}) gone <- TRUE   # MCAR dropout hazard"),
          f"    miss[r] <- gone || ui[r] < {_n(at.get('intermittent', 0.0))}   # intermittent MCAR",
          "  }",
          "  y[miss] <- NA",
          "  d <- design; d$y <- y"]
    if g.get("covariate"):
        L.append("  d$x <- x")
    if ex:
        L.append("  d$exposure <- exposure")
    L += ["  d", "}"]
    return L


def _groups(st: str, a: dict[str, Any]) -> tuple[list[str], list[str]]:
    """Grouping factors built as StatExplore builds them (from the ID labels as text; nested paths joined by ' / ')."""
    col = {"cluster": "cluster", "site": "site", "subject": "subject", "item": "item"}
    prep, terms = [], []
    for blk in a.get("random") or []:
        grp = list(blk["group"])
        slopes = list(blk.get("slopes") or [])
        inner = " + ".join((["1"] if blk.get("intercept", True) else ["0"]) + slopes)
        bar = "|" if blk.get("correlated", True) or not slopes else "||"
        paths = [grp[:k] for k in range(1, len(grp) + 1)] if blk.get("nested") and len(grp) > 1 else [grp]
        for pth in paths:
            if any(v not in col for v in pth):
                raise SimCodeError(f"grouping variable {pth}")
            nm = "g_" + "_".join(pth)
            if len(pth) == 1:
                prep.append(f"  d${nm} <- factor(as.character(d${pth[0]}))")
            else:
                prep.append(f"  d${nm} <- factor(paste(" + ", ".join(f"d${v}" for v in pth) + ", sep = \" / \"))")
            terms.append(f"({inner} {bar} {nm})")
    if not terms:
        raise SimCodeError("the planned mixed model needs a random-effect block")
    return prep, terms


def _analysis_lines(g: dict[str, Any], a: dict[str, Any], s: Script) -> list[str]:
    fam, eng = g["family"], a.get("engine", "structured")
    fixed, tname = _term_names(a)
    rhs = " + ".join(fixed)
    alpha = float(a.get("alpha", 0.05))
    L = ["", "analyse <- function(d) {   # the planned analysis of one dataset -> list(status, estimate, p)",
         "  d <- d[!is.na(d$y), , drop = FALSE]          # listwise: missing outcomes are not imputed"]
    if eng == "known_cov":
        if fam != "gaussian" or g["structure"] != "two_level" or float(g.get("rho") or 0):
            raise SimCodeError("the known-covariance control covers the Gaussian two-level design")
        q = len(g["G"])
        L += ["  # CONTROL, not a refitted analysis: GLS z test with the TRUE covariance (variances known)",
              f"  X <- model.matrix(~ {rhs}, d); u <- d$cluster",
              "  Z <- " + ("cbind(1, d$time)" if q == 2 else "matrix(1, nrow(d), 1)"),
              f"  V <- (Z %*% G %*% t(Z)) * outer(u, u, \"==\") + diag({_n(g['sigma'])}^2, nrow(d))",
              "  Vi <- solve(V); C <- solve(t(X) %*% Vi %*% X); b <- C %*% t(X) %*% Vi %*% d$y",
              f"  k <- match({r_str(tname)}, colnames(X))",
              "  list(status = \"valid\", estimate = b[k], p = 2 * pnorm(-abs(b[k] / sqrt(C[k, k]))))", "}"]
        s.explain("known-covariance control", "Uses the true variances, so it is NOT the planned analysis; it "
                  "overstates power when the variances must be estimated (StatExplore labels it as a control).")
        return L
    if eng == "gee":
        if fam not in ("binomial", "gaussian") or g["structure"] != "two_level":
            raise SimCodeError("the GEE route covers binary and Gaussian outcomes of a two-level design")
        s.need("geepack")
        L += ["  d <- d[order(d$cluster), ]; d$id <- factor(d$cluster)   # rows of a cluster together",
              "  fit <- tryCatch(geepack::geeglm(y ~ " + rhs + ", id = id, data = d, family = "
              + ("binomial()" if fam == "binomial" else "gaussian()") + f", corstr = {r_str(a.get('corstr', 'exchangeable'))}),",
              "    error = function(e) NULL)",
              "  if (is.null(fit)) return(list(status = \"failed:error\", estimate = NA, p = NA))",
              f"  co <- summary(fit)$coefficients[{r_str(tname)}, ]",
              "  list(status = \"valid\", estimate = co$Estimate, p = pchisq(co$Wald, 1, lower.tail = FALSE))   # robust Wald",
              "}"]
        s.explain("geeglm(...)", "Population-average model with an exchangeable working correlation and robust "
                  "(sandwich) Wald test, as StatExplore's GEE route.")
        return L
    prep, rterms = _groups(g["structure"], a)
    off = " + offset(log(exposure))" if a.get("offset") else ""
    L += prep
    L.append(f"  f <- y ~ {rhs}{off} + {' + '.join(rterms)}")
    ok_lme4 = ["  msg <- as.character(unlist(fit@optinfo$conv$lme4$messages))",
               "  conv <- isTRUE(fit@optinfo$conv$opt == 0) && all(grepl(\"singular\", msg))   # a singular fit is valid"]
    if fam == "gaussian":
        s.need("lmerTest")
        reml = str(a.get("method", "REML")).upper() == "REML"
        inf = a.get("inference", "satterthwaite")
        L += [f"  fit <- tryCatch(lmerTest::lmer(f, data = d, REML = {'TRUE' if reml else 'FALSE'}), error = function(e) NULL)",
              "  if (is.null(fit)) return(list(status = \"failed:error\", estimate = NA, p = NA))", *ok_lme4]
        if inf == "z":
            L += ["  co <- summary(fit)$coefficients",
                  f"  est <- co[{r_str(tname)}, \"Estimate\"]; p <- 2 * pnorm(-abs(est / co[{r_str(tname)}, \"Std. Error\"]))   # Wald z"]
        else:
            if inf == "kenward_roger":
                s.need("pbkrtest")
            ddf = "Kenward-Roger" if inf == "kenward_roger" else "Satterthwaite"
            L += [f"  co <- summary(fit, ddf = {r_str(ddf)})$coefficients",
                  f"  est <- co[{r_str(tname)}, \"Estimate\"]; p <- co[{r_str(tname)}, \"Pr(>|t|)\"]   # t test, {ddf} df"]
        s.explain("lmerTest::lmer(...)", "Refits the planned linear mixed model to every simulated dataset: the "
                  "variance components are ESTIMATED in each replicate (never the true values).")
    elif fam in ("binomial", "poisson", "nb2"):
        if a.get("approximation") == "aghq" and (len(rterms) != 1 or not rterms[0].startswith("(1 |") or fam == "nb2"):
            raise SimCodeError("adaptive quadrature beyond one scalar random intercept uses GLMMadaptive in "
                               "StatExplore: use the Full reproducibility code")
        s.need("lme4")
        ctl = "lme4::glmerControl(tolPwrss = 1e-12)"
        if fam == "binomial":
            s.need("detectseparation")
            L += [f"  sep <- glm(y ~ {rhs}, family = binomial(), data = d, method = detectseparation::detect_separation)",
                  "  if (isTRUE(sep$outcome)) return(list(status = \"failed:refused:separation\", estimate = NA, p = NA))"]
        nagq = int(a.get("nagq", 15)) if a.get("approximation") == "aghq" else 1
        call = ("lme4::glmer.nb(f, data = d, control = ctl)" if fam == "nb2" else
                f"lme4::glmer(f, data = d, family = {'binomial()' if fam == 'binomial' else 'poisson()'}, nAGQ = {nagq}, control = ctl)")
        L += [f"  fitc <- function(ctl) {call}",
              f"  fit <- tryCatch(fitc({ctl}), error = function(e) if (grepl(\"PIRLS|pwrss\", conditionMessage(e)))",
              "    tryCatch(fitc(lme4::glmerControl()), error = function(e2) NULL) else NULL)   # recorded fallback",
              "  if (is.null(fit)) return(list(status = \"failed:error\", estimate = NA, p = NA))", *ok_lme4]
        if fam == "nb2":
            L.append("  if (lme4::getME(fit, \"glmer.nb.theta\") > 1e4) return(list(status = \"failed:refused:poisson_boundary\", "
                     "estimate = NA, p = NA))")
        L += [f"  est <- lme4::fixef(fit)[[{r_str(tname)}]]; se <- sqrt(diag(as.matrix(vcov(fit))))[[{r_str(tname)}]]",
              "  p <- 2 * pnorm(-abs(est / se))   # Wald z"]
        s.explain("glmer(...)", "Generalized linear mixed model refitted to every dataset (Laplace unless adaptive "
                  "quadrature is planned); Wald z test of the planned coefficient.")
    elif fam == "ordinal":
        s.need("ordinal")
        nagq = int(a.get("nagq", 15)) if a.get("approximation") == "aghq" else 1
        L += ["  d$y <- factor(d$y, levels = sort(unique(d$y)), ordered = TRUE)",
              f"  fit <- tryCatch(ordinal::clmm(f, data = d, link = \"logit\", nAGQ = {nagq}), error = function(e) NULL)",
              "  if (is.null(fit)) return(list(status = \"failed:error\", estimate = NA, p = NA))",
              "  conv <- isTRUE(fit$optRes$convergence == 0)",
              f"  est <- fit$beta[[{r_str(tname)}]]; se <- sqrt(diag(as.matrix(vcov(fit))))[[{r_str(tname)}]]",
              "  p <- 2 * pnorm(-abs(est / se))   # Wald z"]
    else:
        raise SimCodeError(f"family {fam!r}")
    L += ["  if (!conv) return(list(status = \"failed:nonconvergence\", estimate = est, p = NA))",
          "  if (!is.finite(p)) return(list(status = \"failed:nonestimable\", estimate = est, p = NA))",
          "  list(status = \"valid\", estimate = est, p = p)", "}"]
    s.meta["alpha"] = alpha
    return L


def sim_code(spec: dict[str, Any], settings: dict[str, Any] | None = None) -> Script:
    """Concise standalone simulation loop for a declared design (``SimSpec.to_dict()``) and MC settings
    (``asdict(MCSettings)``); copy / export only."""
    g, a = spec["dgp"], spec["analysis"]
    st = dict(settings or {})
    mode = st.get("mode", "adaptive")
    seed = int(st.get("seed", 20261215))
    conf = float(st.get("conf", 0.95))
    alpha = float(a.get("alpha", 0.05))
    if a.get("true_variance") and a.get("engine") != "known_cov":
        raise SimCodeError("true variances inside a refitted analysis are refused (p01.true_variance_in_analysis)")
    if a.get("design_effect"):
        raise SimCodeError("a design-effect substitute is refused (p01.design_effect_substitution)")
    if st.get("stop_when_power") is not None:
        raise SimCodeError("stopping on a power value is refused (p06.stop_on_power)")
    s = Script(title="Your analysis in R: model-refitting power simulation", status=ILL, route_id="edu.sim_power")
    s.head_notes.append("Status ILLUSTRATIVE_TEMPLATE (a stochastic simulation loop): written for YOUR declared design "
                        "and planned analysis. With the same seed it draws the same datasets in the same order as "
                        "StatExplore (one L'Ecuyer-CMRG stream per replicate), but it is not StatExplore's engine "
                        "(no journal, batches or worker processes; simplified failure reasons). Copy or export it; "
                        "StatExplore never runs it.")
    s.head_notes.append("Prospective planning from stated assumptions: no data are used. Power = P(the planned test "
                        "rejects | this data-generating process).")
    s.add("Settings", f"seed <- {seed}; alpha <- {_n(alpha)}; conf <- {_n(conf)}")
    if mode == "fixed":
        s.add("Settings", f"R <- {int(st.get('replicates', 1000))}   # fixed number of replicates")
    else:
        s.add("Settings", f"batch <- {int(st.get('batch', 200))}; min_reps <- {int(st.get('min_reps', 400))}; "
                          f"max_reps <- {int(st.get('max_reps', 5000))}; half_width <- {_n(st.get('half_width', 0.02))}",
              "R <- max_reps   # adaptive: stop after a batch once the interval is precise enough (never on the "
              "power value)")
    s.add("Design", *_gen_lines(g))
    s.add("Planned analysis", *_analysis_lines(g, a, s))
    s.add("Monte Carlo interval",
          "wilson <- function(k, n, conf, exact_at_ends = TRUE) {   # Clopper-Pearson when 0 or all replicates reject",
          "  if (exact_at_ends && (k == 0 || k == n)) return(as.numeric(binom.test(k, n, conf.level = conf)$conf.int))",
          "  z <- qnorm(1 - (1 - conf) / 2); ph <- k / n; den <- 1 + z^2 / n",
          "  (ph + z^2 / (2 * n)) / den + c(-1, 1) * z / den * sqrt(ph * (1 - ph) / n + z^2 / (4 * n^2))",
          "}")
    loop = ["RNGkind(\"L'Ecuyer-CMRG\", \"Inversion\", \"Rejection\"); set.seed(seed)",
            "s <- .Random.seed",
            "res <- data.frame(rep = seq_len(R), h1 = NA_character_, h2 = NA_character_, n_obs = NA_integer_,",
            "                  status = NA_character_, estimate = NA_real_, p = NA_real_, reject = NA_integer_)",
            "done <- 0",
            "for (i in seq_len(R)) {",
            "  s <- parallel::nextRNGStream(s); .Random.seed <- s   # stream i: independent of batching",
            "  d <- simulate_one(); y <- d$y",
            "  res$h1[i] <- sprintf(\"%.17g\", sum(y, na.rm = TRUE))   # dataset identity",
            "  res$h2[i] <- sprintf(\"%.17g\", sum(y * seq_along(y), na.rm = TRUE)); res$n_obs[i] <- sum(!is.na(y))",
            "  a <- tryCatch(suppressWarnings(suppressMessages(analyse(d))),",
            "                error = function(e) list(status = \"failed:error\", estimate = NA, p = NA))",
            "  res$status[i] <- a$status; res$estimate[i] <- a$estimate; res$p[i] <- a$p",
            "  res$reject[i] <- as.integer(a$status == \"valid\" && a$p < alpha)   # a failure is a non-rejection",
            "  done <- i"]
    if mode != "fixed":
        loop += ["  if (i %% batch == 0 && i >= min_reps) {   # precision rule: the interval width only",
                 "    ci <- wilson(sum(res$reject[1:i]), i, conf, exact_at_ends = FALSE)   # Wilson half-width rule",
                 "    if (diff(ci) / 2 <= half_width) break",
                 "  }"]
    loop += ["}", "res <- res[seq_len(done), ]"]
    s.add("Simulation loop", *loop)
    s.add("Results",
          "k <- sum(res$reject); n <- nrow(res); valid <- sum(res$status == \"valid\")",
          "c(attempts = n, valid = valid, rejections = k, power_unconditional = k / n,",
          "  power_conditional = if (valid > 0) k / valid else NA, mcse = sqrt(k / n * (1 - k / n) / n))",
          "wilson(k, n, conf)   # 95 % interval of the unconditional power" +
          ("" if mode == "fixed" else " (descriptive under adaptive stopping)"),
          "table(res$status)   # failures by reason (never redrawn)",
          "if ((n - valid) / n > 0.10) message(\"More than 10 % of the attempts failed: no validated recommendation.\")")
    s.explain("parallel::nextRNGStream", "Replicate i uses its own L'Ecuyer-CMRG stream (the seed's stream advanced "
              "i times), so a replicate's data do not depend on how the run is split or ordered.")
    s.explain("power_unconditional", "Rejections / attempts: a failed fit counts as a non-rejection. The conditional "
              "power (rejections / valid fits) is shown too, labelled.")
    s.explain("wilson", "Monte Carlo interval of the power estimate (the simulation's own uncertainty).")
    s.meta.update({"seed": seed, "mode": mode, "packages": list(s.packages)})
    return s


# ============================================================================================ planning closed forms

def _plan(title: str, route: str, status: str = EX) -> Script:
    s = Script(title=f"Your analysis in R: {title}", status=status, route_id=f"edu.{route}")
    s.head_notes.append("Prospective planning from stated assumptions; no data are used. Base R only.")
    if status == EX:
        s.head_notes.append("Status EXACT_EQUIVALENT: the same closed form, search rule and rounding as StatExplore "
                            "(verified in a fresh R session).")
    return s


def recruitment_code(analysable: list[int], attrition: str | float, capacity: int) -> Script:
    """P03: recruited per arm = smallest whole r with r (1 - attrition) >= analysable, in exact decimal arithmetic on
    the entered attrition; clusters = ceil(recruited / capacity); planned capacity = clusters x capacity."""
    from fractions import Fraction

    from ...design.power import entered

    a = entered(attrition)
    if not 0 <= a < 1:
        raise SimCodeError("attrition must be in [0, 1)")
    fr = Fraction(a)
    s = _plan("recruitment per arm (analysable, recruited, clusters, capacity)", "plan_recruitment")
    s.add("Plan",
          f"analysable <- {_v(analysable)}   # analysable participants needed per arm",
          f"att_num <- {fr.numerator}; att_den <- {fr.denominator}   # attrition {_n(float(a))} as an exact fraction",
          f"capacity <- {int(capacity)}   # places per cluster",
          "recruit <- function(n) {   # smallest whole r with r (1 - attrition) >= n, exact integer arithmetic",
          "  r <- ceiling(n * att_den / (att_den - att_num))",
          "  while (r > 0 && (r - 1) * (att_den - att_num) >= n * att_den) r <- r - 1",
          "  while (r * (att_den - att_num) < n * att_den) r <- r + 1",
          "  r",
          "}",
          "recruited <- sapply(analysable, recruit)",
          "clusters <- ceiling(recruited / capacity)",
          "data.frame(arm = seq_along(analysable) - 1, analysable, recruited, clusters, planned_capacity = clusters * capacity,",
          "           unused_places = clusters * capacity - recruited)")
    s.explain("recruit", "Whole-number arithmetic on the entered decimal avoids binary rounding: 42 / (1 - 0.3) is 60 "
              "exactly, but the floating-point division gives 60.00000000000001 and ceiling() would give 61.")
    return s


def _icc_df2(icc_type: str) -> str:
    return "n * (k - 1)" if icc_type == "ICC1" else "(n - 1) * (k - 1)"


def icc_precision_code(rho: float, k: int, width: float, conf: float = 0.95, icc_type: str = "ICC1") -> Script:
    s = _plan(f"sample size for the width of an {'ICC(1)' if icc_type == 'ICC1' else 'ICC(C,1)'} interval",
              "plan_icc_precision")
    s.add("Plan",
          f"rho <- {_n(rho)}; k <- {int(k)}; w <- {_n(width)}; conf <- {_n(conf)}   # planning ICC, raters, width",
          "z <- qnorm(1 - (1 - conf) / 2)",
          "bonett_n <- ceiling(8 * z^2 * (1 - rho)^2 * (1 + (k - 1) * rho)^2 / (k * (k - 1) * w^2) + 1)   # approximation",
          "expected_width <- function(n) {   # exact E[width] of the F interval under the normal model",
          f"  d1 <- n - 1; d2 <- {_icc_df2(icc_type)}; c0 <- 1 + k * rho / (1 - rho); a <- 1 - conf",
          "  q1 <- qf(1 - a / 2, d1, d2); q2 <- qf(1 - a / 2, d2, d1)",
          "  g <- function(x) { F <- c0 * x; FL <- F / q1; FU <- F * q2",
          "    ((FU - 1) / (FU + k - 1) - (FL - 1) / (FL + k - 1)) * df(x, d1, d2) }",
          "  integrate(g, 0, Inf, rel.tol = 1e-12, subdivisions = 2000L)$value",
          "}",
          "n <- 3; while (expected_width(n) > w) n <- n + 1   # smallest n (scan)",
          "c(bonett_n = bonett_n, n = n, expected_width = expected_width(n))")
    s.explain("bonett_n", "Bonett (2002) large-sample approximation, shown alongside the exact scan.")
    return s


def icc_power_code(rho0: float, rho1: float, k: int, alpha: float = 0.05, target: float = 0.8,
                   icc_type: str = "ICC1", n: int | None = None) -> Script:
    s = _plan("power of the F test of an ICC (Walter, Eliasziw & Donner 1998)", "plan_icc_power")
    L = [f"rho0 <- {_n(rho0)}; rho1 <- {_n(rho1)}; k <- {int(k)}; alpha <- {_n(alpha)}; target <- {_n(target)}",
         "power_at <- function(n) {   # one-sided F test of H0: rho = rho0 against rho1 > rho0 (exact, normal model)",
         f"  d1 <- n - 1; d2 <- {_icc_df2(icc_type)}",
         "  t0 <- rho0 / (1 - rho0); t1 <- rho1 / (1 - rho1)",
         "  pf((1 + k * t0) / (1 + k * t1) * qf(1 - alpha, d1, d2), d1, d2, lower.tail = FALSE)",
         "}",
         "n <- 3; while (power_at(n) < target) n <- n + 1   # smallest n (scan)",
         "c(n = n, power = power_at(n))"]
    if n is not None:
        L.append(f"power_at({int(n)})   # power at the planned n")
    s.add("Plan", *L)
    return s


def alpha_precision_code(alpha_c: float, k: int, width: float, conf: float = 0.95) -> Script:
    s = _plan("sample size for the width of Cronbach's alpha interval (Feldt)", "plan_alpha_precision")
    s.add("Plan",
          f"alpha_c <- {_n(alpha_c)}; k <- {int(k)}; w <- {_n(width)}; conf <- {_n(conf)}",
          "z <- qnorm(1 - (1 - conf) / 2)",
          "bonett_n <- ceiling(8 * k / (k - 1) * (1 - alpha_c)^2 * z^2 / w^2 + 2)   # Bonett (2002) approximation",
          "expected_width <- function(n) {   # exact E[width] of the Feldt interval (compound symmetry, normal)",
          "  d1 <- n - 1; d2 <- (n - 1) * (k - 1); a <- 1 - conf",
          "  (1 - alpha_c) * (n - 1) / (n - 3) * (qf(1 - a / 2, d1, d2) - qf(a / 2, d1, d2))",
          "}",
          "n <- 4; while (expected_width(n) > w) n <- n + 1",
          "c(bonett_n = bonett_n, n = n, expected_width = expected_width(n))")
    return s


def loa_precision_code(width: float, sigma: float = 1.0, conf: float = 0.95, n: int | None = None) -> Script:
    s = _plan("sample size for the precision of a Bland-Altman limit of agreement", "plan_loa_precision")
    L = [f"w <- {_n(width)}; sigma <- {_n(sigma)}; conf <- {_n(conf)}; zp <- qnorm(0.975)   # limit mean +/- 1.96 SD",
         "expected_width <- function(n) {   # exact CI of one limit (noncentral t; Carkeet 2015)",
         "  a <- 1 - conf; c4 <- sqrt(2 / (n - 1)) * exp(lgamma(n / 2) - lgamma((n - 1) / 2))",
         "  sigma * c4 * (qt(1 - a / 2, n - 1, zp * sqrt(n)) - qt(a / 2, n - 1, zp * sqrt(n))) / sqrt(n)",
         "}",
         "n <- 3; while (expected_width(n) > w) n <- n + 1",
         "c(n = n, expected_width = expected_width(n))"]
    if n is not None:
        L.append(f"expected_width({int(n)})   # at the planned n")
    s.add("Plan", *L)
    return s


def kappa_precision_code(prevalence: float, kappa: float, n: int, conf: float = 0.95) -> Script:
    s = _plan("expected width of Cohen's kappa interval (two raters, binary)", "plan_kappa_precision", DIFF)
    s.head_notes.append("Status EQUIVALENT_ESTIMAND_DIFFERENT_METHOD: this code computes the EXACT expected width by "
                        "enumerating every 2 x 2 table; StatExplore estimates the same quantity by simulation (with a "
                        "Monte Carlo SE). Tables with an undefined kappa are excluded and their probability shown.")
    s.add("Plan",
          f"prev <- {_n(prevalence)}; kap <- {_n(kappa)}; n <- {int(n)}; conf <- {_n(conf)}; z <- qnorm(1 - (1 - conf) / 2)",
          "q <- prev * (1 - prev)",
          "pr <- c(prev^2 + kap * q, q * (1 - kap), q * (1 - kap), (1 - prev)^2 + kap * q)   # cells 11, 10, 01, 00",
          "g <- expand.grid(a = 0:n, b = 0:n, c = 0:n); g <- g[g$a + g$b + g$c <= n, ]; g$d <- n - g$a - g$b - g$c",
          "P <- exp(lfactorial(n) - lfactorial(g$a) - lfactorial(g$b) - lfactorial(g$c) - lfactorial(g$d) +",
          "  g$a * log(pr[1]) + g$b * log(pr[2]) + g$c * log(pr[3]) + g$d * log(pr[4]))",
          "fce_width <- function(a, b, cc, d) {   # FCE (1969) non-null Wald interval width",
          "  t <- matrix(c(a, cc, b, d), 2, 2) / n; r <- rowSums(t); cm <- colSums(t)",
          "  po <- sum(diag(t)); pe <- sum(r * cm); if (1 - pe <= 1e-12) return(NA_real_)",
          "  kk <- (po - pe) / (1 - pe); ws <- outer(cm, r, \"+\")",
          "  v <- (sum(t * (diag(2) - ws * (1 - kk))^2) - (kk - pe * (1 - kk))^2) / (n * (1 - pe)^2)",
          "  2 * z * sqrt(max(v, 0))",
          "}",
          "w <- mapply(fce_width, g$a, g$b, g$c, g$d); ok <- !is.na(w)",
          "c(expected_width = sum(P[ok] * w[ok]) / sum(P[ok]), p_undefined = sum(P[!ok]))")
    return s


# ============================================================================================ routes

def _from_record(fn):
    """Route builder for a stored record: the design / plan is read from the record's inputs (``spec`` and
    ``settings`` for a simulation, ``plan`` keyword arguments for a planning route)."""
    def build(rv):
        inp = getattr(rv, "inputs", None) or (rv if isinstance(rv, dict) else {})
        if fn is sim_code:
            if "spec" not in inp:
                raise SimCodeError("no simulation design was recorded with this result")
            return sim_code(inp["spec"], inp.get("settings"))
        if "plan" not in inp:
            raise SimCodeError("no planning input was recorded with this result")
        return fn(**inp["plan"])
    build.__name__ = f"build_{fn.__name__}"
    return build


# v1.6.0 requirement ids (matrix 08) P01-P06 collide with the v1.5 coverage-matrix (06) power ids P01-P12 (different
# methods: one-sample t power is v1.5 P01); the routes therefore cite them qualified as "v1.6:Pnn" (integration
# round 2; the v1.5 method-coverage record test compares every route claiming a v1.5 id with its published status).
def routes(Route) -> list:
    return [
        Route("sim_power", ("v1.6:P01", "v1.6:P02", "v1.6:P03", "v1.6:P06"), ILL, _from_record(sim_code), "",
              configurations="two-level / three-level / crossed designs; Gaussian lmerTest (Satterthwaite, "
                             "Kenward-Roger, z), binomial / Poisson / NB2 glmer, ordinal clmm, GEE, known-covariance "
                             "GLS z control; fixed or adaptive (precision) replicate counts",
              packages=("lmerTest", "lme4", "pbkrtest", "detectseparation", "ordinal", "geepack")),
        Route("plan_recruitment", ("v1.6:P03",), EX, _from_record(recruitment_code), ""),
        Route("plan_icc_precision", ("v1.6:P04",), EX, _from_record(icc_precision_code), "",
              configurations="ICC(1) and ICC(C,1); ICC(A,1) refused (p04.icc_type_incompatible)"),
        Route("plan_icc_power", ("v1.6:P04",), EX, _from_record(icc_power_code), ""),
        Route("plan_alpha_precision", ("v1.6:P04",), EX, _from_record(alpha_precision_code), ""),
        Route("plan_loa_precision", ("v1.6:P04",), EX, _from_record(loa_precision_code), ""),
        Route("plan_kappa_precision", ("v1.6:P04",), DIFF, _from_record(kappa_precision_code), "",
              configurations="exact enumeration here; the application simulates (Monte Carlo SE shown)"),
    ]


__all__ = ["routes", "sim_code", "recruitment_code", "icc_precision_code", "icc_power_code", "alpha_precision_code",
           "loa_precision_code", "kappa_precision_code", "SimCodeError"]
