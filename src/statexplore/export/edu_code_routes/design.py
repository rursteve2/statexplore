"""Research design (P01-P12): prospective power / sample size with the standard R functions and the rounding rule."""
from __future__ import annotations

from typing import Any

from .rsafe import r_number
from .writer import Script

EX = "EXACT_EQUIVALENT"
_P = {"one_t": "P01", "paired_t": "P02", "two_t": "P03", "one_prop": "P04", "two_prop": "P05", "correlation": "P06",
      "anova": "P07", "regression_overall": "P08", "regression_incremental": "P09", "chi_square": "P10"}


def ROUTES(Route):
    out = [Route(f"design.{d}", (p, "P11", "P12"), EX, None, p,
                 configurations="minimal n, power at a planned n, attrition (P11) and cluster design effect (P12)")
           for d, p in _P.items()]
    return out


def for_design(report: dict[str, Any]) -> Script:
    """Concise prospective code for a Research Design report (the page's immutable calculation record)."""
    sp = report["spec"]
    d = sp["design"]
    alpha, target, sides, e = sp["alpha"], sp["target"], int(sp["sides"]), sp["effect"]
    n_plan = (report.get("power_at_n") or {}).get("n")
    s = Script(title=f"Your analysis in R: sample size for {report.get('design_label', d)}", status=EX,
               route_id=f"edu.design.{d}")
    s.head_notes.append("Prospective planning from your stated assumptions; no data are used (never post hoc power).")
    s.head_notes.append("Status EXACT_EQUIVALENT: the same power model and rounding rule as StatExplore's calculation.")
    a, t, ef = r_number(alpha), r_number(target), r_number(e)
    L = [f"alpha <- {a}; target <- {t}; effect <- {ef}   # {report.get('effect_label', 'effect')}"]
    alt = '"two.sided"' if sides == 2 else '"one.sided"'
    if d in ("one_t", "paired_t") or (d == "two_t" and float(sp.get("ratio", 1)) == 1.0):
        typ = {"one_t": "one.sample", "paired_t": "paired", "two_t": "two.sample"}[d]
        L += [f"power_at <- function(n) power.t.test(n = n, delta = abs(effect), sd = 1, sig.level = alpha,",
              f"  type = \"{typ}\", alternative = {alt}, strict = TRUE)$power",
              f"power.t.test(power = target, delta = abs(effect), sd = 1, sig.level = alpha, type = \"{typ}\",",
              f"  alternative = {alt}, strict = TRUE)   # continuous solution for n" +
              (" (per group)" if d == "two_t" else "")]
        s.explain("power.t.test(..., strict = TRUE)", "Noncentral-t power; strict = TRUE counts both rejection "
                  "tails of a two-sided test (as StatExplore). sd = 1 makes delta the standardized effect.")
        start = 4
    elif d == "two_t":
        L += [f"ratio <- {r_number(sp['ratio'])}   # n2 / n1",
              "power_at <- function(n) { n2 <- ceiling(ratio * n); df <- n + n2 - 2; ncp <- effect * sqrt(n * n2 / (n + n2))",
              f"  q <- qt(alpha / {sides}, df, lower.tail = FALSE)",
              "  pt(q, df, ncp = abs(ncp), lower.tail = FALSE)" + (" + pt(-q, df, ncp = abs(ncp))" if sides == 2 else "")
              + " }   # noncentral t (power.t.test has no unequal allocation)"]
        start = 4
    elif d == "anova":
        k = int(sp["k"])
        L += [f"k <- {k}   # groups (balanced)",
              "power_at <- function(n) power.anova.test(groups = k, n = n / k, between.var = effect^2 * k / (k - 1),",
              "  within.var = 1, sig.level = alpha)$power   # Cohen's f: between.var / within.var = f^2 k / (k - 1)",
              "power.anova.test(groups = k, between.var = effect^2 * k / (k - 1), within.var = 1, sig.level = alpha,",
              "  power = target)   # continuous n per group"]
        s.explain("power.anova.test(...)", "Noncentral-F power of the balanced one-way ANOVA (lambda = N f^2).")
        start = 2 * k
    elif d == "correlation":
        L += ["power_at <- function(n) { crit <- qnorm(alpha / " + str(sides) + ", lower.tail = FALSE); "
              "mu <- atanh(abs(effect)) * sqrt(n - 3)",
              "  pnorm(crit - mu, lower.tail = FALSE)" + (" + pnorm(-crit - mu)" if sides == 2 else "")
              + " }   # Fisher-z normal approximation"]
        start = 4
    elif d in ("regression_overall", "regression_incremental"):
        u = int(sp["k"]) if d == "regression_overall" else int(sp["u"])
        L += [f"k <- {int(sp['k'])}; u <- {u}   # predictors in the model; tested predictors",
              "power_at <- function(n) pf(qf(alpha, u, n - k - 1, lower.tail = FALSE), u, n - k - 1, ncp = n * effect,",
              "  lower.tail = FALSE)   # noncentral F, lambda = n f^2"]
        start = max(4, int(sp["k"]) + 3)
    elif d == "chi_square":
        L += [f"df <- {int(sp['u'])}",
              "power_at <- function(n) pchisq(qchisq(alpha, df, lower.tail = FALSE), df, ncp = n * effect^2, "
              "lower.tail = FALSE)   # lambda = n w^2"]
        start = 4
    else:
        L += [f"p0 <- {r_number(sp['p0'])}" + (f"; ratio <- {r_number(sp['ratio'])}" if d == "two_prop" else ""),
              "power_at <- function(n) { crit <- qnorm(alpha / " + str(sides) + ", lower.tail = FALSE); delta <- effect - p0"]
        if d == "one_prop":
            L.append("  se0 <- sqrt(p0 * (1 - p0) / n); se1 <- sqrt(effect * (1 - effect) / n)")
        else:
            L += ["  n2 <- ceiling(ratio * n); pool <- (n * p0 + n2 * effect) / (n + n2)",
                  "  se0 <- sqrt(pool * (1 - pool) * (1 / n + 1 / n2)); se1 <- sqrt(p0 * (1 - p0) / n + effect * (1 - effect) / n2)"]
        L += ["  up <- pnorm((crit * se0 - delta) / se1, lower.tail = FALSE); dn <- pnorm((-crit * se0 - delta) / se1)",
              ("  up + dn }" if sides == 2 else "  if (delta > 0) up else dn }") + "   # normal approximation"]
        start = 4
    step = int(sp["k"]) if d == "anova" else 1
    L += ["# Rounding rule: the smallest whole n (analysable) whose power reaches the target",
          f"n <- {start}; while (power_at(n) < target) n <- n + {step}",
          "c(n = n, power = power_at(n))"]
    if d in ("two_t", "two_prop"):
        L.append(f"c(n1 = n, n2 = ceiling({r_number(sp.get('ratio', 1))} * n))   # per group")
    att = float(sp.get("attrition", 0) or 0)
    if att > 0:
        L.append(f"ceiling(n / (1 - {r_number(att)}))   # to recruit, allowing for attrition (per arm)")
    m = int(sp.get("cluster_size", 1) or 1)
    if m > 1:
        L.append(f"de <- 1 + ({m} - 1) * {r_number(sp.get('icc', 0))}; ceiling(n * de / {m})   # clusters (design effect)")
    if n_plan:
        L.append(f"power_at({int(n_plan)})   # power at the planned n")
    s.add("Calculation", *L)
    s.add("Plot", "ns <- seq(" + str(start) + ", 2 * n, by = " + str(step) + "); plot(ns, sapply(ns, power_at), "
          "type = \"l\", xlab = \"n\", ylab = \"power\"); abline(h = target, lty = 2)")
    s.explain("while (power_at(n) < target) n <- n + 1", "The sample size is rounded UP to the first whole n that "
              "reaches the target power.")
    return s
