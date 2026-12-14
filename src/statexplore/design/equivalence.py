"""Research Design: power and minimal sample size for MEAN EQUIVALENCE (TOST) and MEAN NONINFERIORITY designs
(Milestone B-02, owner decision 1 of the alpha.5 consolidated directive, 2026-12-05; conditional development).

This is a separate engine from design.power on purpose: design.power.DesignSpec is a frozen request shape (the accepted
ATA-114 case compares its asdict() exactly), so the new designs have their own specification.

Declared models (normal observations; raw units; no log scale):
  equiv_one / noninf_one        one sample of n observations, SD sigma of the observations; the difference is
                                mean - reference value; df = n - 1, SE = sigma / sqrt(n)
  equiv_paired / noninf_paired  n pairs, sigma = SD of the PAIRED DIFFERENCES (not of either measurement);
                                df = n - 1, SE = sigma / sqrt(n)
  equiv_two / noninf_two        two independent groups, pooled equal-variance t, common within-group SD sigma;
                                n1 = n, n2 = ceil(ratio n), df = n1 + n2 - 2, SE = sigma sqrt(1 / n1 + 1 / n2)
  theta = the expected true difference (one sample: mean - reference; paired: mean of the differences; two groups:
  mean of group 2 (comparison) - mean of group 1 (reference)).

TOST (equivalence, margins lower < upper on the difference scale): two one-sided t tests, each at level alpha
(equivalently the 1 - 2 alpha confidence interval inside the margins). Power = P(BOTH tests reject) =
P(lower + t s SE < D < upper - t s SE), D ~ N(theta, SE^2), s = sqrt(V / df), V ~ chi-square(df), t = qt(1 - alpha, df),
i.e. the joint rejection probability (Owen's Q / bivariate noncentral t; Phillips 1990), evaluated here by direct
numerical integration over s -- NOT the product of the two marginal powers.

Noninferiority (one-sided, margin m > 0, the direction FIXED BY THE DESIGN, never chosen from an observed effect):
  direction "higher" (higher is better): H0 theta <= -m vs H1 theta > -m; reject when (D + m) / SE_hat > t;
      power = P(T' > t), T' noncentral t with df and ncp (theta + m) / SE
  direction "lower"  (lower is better):  H0 theta >= m vs H1 theta < m; reject when (D - m) / SE_hat < -t;
      power = P(T' < -t), ncp (theta - m) / SE

Minimal n: the FIRST analysable n (from 2) whose power reaches the target; power is non-decreasing in n for these models
(galloping + bisection), and the preceding n is verified below the target. Impossible targets (theta on or outside an
equivalence margin, theta on the null side of a noninferiority margin, or the target not reached below MAX_N) are
refused. The minimum detectable effect is not defined for these designs and is reported as unavailable.

Validation: reference campaign tests/fixtures/a6/mean_equiv_power (PowerTOST power.TOST / power.noninf and TOSTER
power_t_TOST, generated in a separate R library; never a production dependency).
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any

from .power import (MAX_N, MAX_PLANNED_N, DesignError, _controlled, _finite, _nct_tail, _whole, inflate,
                    n2_exact, r_n2_def, r_recruit_def)

EQ_DESIGNS = {
    "equiv_one": "Mean equivalence (TOST): one sample",
    "equiv_paired": "Mean equivalence (TOST): paired differences",
    "equiv_two": "Mean equivalence (TOST): two independent groups (pooled t)",
    "noninf_one": "Mean noninferiority: one sample",
    "noninf_paired": "Mean noninferiority: paired differences",
    "noninf_two": "Mean noninferiority: two independent groups (pooled t)",
}
DIFF_LABEL = {"one": "mean - reference value", "paired": "mean of the paired differences",
              "two": "mean of group 2 - mean of group 1"}
SD_LABEL = {"one": "SD of the observations", "paired": "SD of the paired differences",
            "two": "common within-group SD (equal variances)"}
DIRECTIONS = {"higher": "higher is better (H0: difference <= -margin)",
              "lower": "lower is better (H0: difference >= +margin)"}
REFERENCE_CAMPAIGN = "A6-MEQ-1 (tests/fixtures/a6/mean_equiv_power)"
START_N = 2                   # the smallest analysable n with df >= 1 (two groups: n1 = 2, n2 = ceil(ratio 2) >= 1)
SMALL_N_SCAN = 200            # exhaustive minimal-n scan below this n (see solve_n)
_MAX_ABS = 1e12               # raw-unit inputs beyond this magnitude are refused (EXT-A3-07: no overflow downstream)


def is_mean_equiv(design: Any) -> bool:
    return isinstance(design, str) and design in EQ_DESIGNS


def _kind(design: str) -> tuple[str, str]:
    test, layout = design.split("_", 1)
    return test, layout


@dataclass
class MeanEquivSpec:
    design: str
    diff: float                   # expected true difference theta (raw units, see DIFF_LABEL)
    sd: float                     # see SD_LABEL
    lower: float = -1.0           # TOST: lower equivalence margin (difference scale)
    upper: float = 1.0            # TOST: upper equivalence margin
    margin: float = 1.0           # noninferiority: margin m > 0 (raw units)
    direction: str = "higher"     # noninferiority: "higher" / "lower" is better
    alpha: float = 0.05           # level of EACH one-sided test
    target: float = 0.80
    ratio: float = 1.0            # n2 / n1 (two groups)
    attrition: float = 0.0

    def validate(self) -> "MeanEquivSpec":
        """A plannable specification: computable (check_domain) and a reachable target (the expected difference strictly
        inside the equivalence margins / on the alternative side of the noninferiority margin)."""
        self.check_domain()
        test, layout = _kind(self.design)
        if test == "equiv":
            if not self.lower < self.diff < self.upper:
                raise DesignError(f"The expected difference {self.diff:g} is not strictly inside the equivalence margins "
                                  f"({self.lower:g}, {self.upper:g}): TOST power cannot exceed alpha, so no sample size "
                                  "reaches the target (impossible target).")
            ratio_ = (self.upper - self.lower) / self.sd
            if ratio_ < 1e-6:
                raise DesignError("The equivalence range is negligible relative to the SD; refused.")
        else:
            null_side = self.diff <= -self.margin if self.direction == "higher" else self.diff >= self.margin
            if null_side:
                raise DesignError(f"The expected difference {self.diff:g} lies in the noninferiority null hypothesis "
                                  f"({DIRECTIONS[self.direction]}, margin {self.margin:g}): power cannot exceed alpha "
                                  "(impossible target).")
        return self

    def check_domain(self) -> "MeanEquivSpec":
        """EXT-A3-07 (alpha.7): types, finiteness and the ranges where power is COMPUTABLE, checked before any
        arithmetic (fields normalized to float). A difference on or outside a margin is computable (power <= alpha)."""
        if not is_mean_equiv(self.design):
            raise DesignError(f"Unknown mean equivalence / noninferiority design {self.design!r}.")
        for name in ("diff", "sd", "lower", "upper", "margin", "alpha", "target", "ratio", "attrition"):
            fv = _finite(getattr(self, name), name)
            if abs(fv) > _MAX_ABS:
                raise DesignError(f"{name} = {fv:g} is outside the supported range (|value| <= {_MAX_ABS:g}).")
            setattr(self, name, fv)
        test, layout = _kind(self.design)
        if not self.sd > 0:
            raise DesignError(f"The {SD_LABEL[layout]} must be > 0.")
        if not 0 < self.alpha < 0.5:
            raise DesignError("alpha (the level of each one-sided test) must be between 0 and 0.5.")
        if not self.alpha < self.target < 1:
            raise DesignError("Target power must be above alpha and below 1.")
        if not 0 <= self.attrition < 1:
            raise DesignError("Attrition must be at least 0 and below 1.")
        if layout == "two" and not 0.1 <= self.ratio <= 10:
            raise DesignError("Allocation ratio n2 / n1 must be between 0.1 and 10.")
        if test == "equiv":
            if not self.lower < self.upper:
                raise DesignError("The lower equivalence margin must be below the upper margin.")
        else:
            if not isinstance(self.direction, str) or self.direction not in DIRECTIONS:
                raise DesignError("Noninferiority direction must be 'higher' or 'lower' (fixed by the design).")
            if not self.margin > 0:
                raise DesignError("The noninferiority margin must be > 0 (raw units).")
        return self


def _checked(spec: Any, plan: bool = False) -> MeanEquivSpec:
    """EXT-A3-07 (alpha.7): the shared public boundary of this engine (as design.power._checked)."""
    if not isinstance(spec, MeanEquivSpec):
        raise DesignError(f"A MeanEquivSpec is required (got {type(spec).__name__}).")
    return spec.validate() if plan else spec.check_domain()


@_controlled
def n2_of(spec: MeanEquivSpec, n: int) -> int:
    _checked(spec)
    return _n2(spec, _n_at(n))


def _n2(spec: MeanEquivSpec, n: int) -> int:
    return n2_exact(spec.ratio, n) if _kind(spec.design)[1] == "two" else 0


@_controlled
def df_se(spec: MeanEquivSpec, n: int) -> tuple[int, float]:
    _checked(spec)
    return _df_se(spec, _n_at(n))


def _df_se(spec: MeanEquivSpec, n: int) -> tuple[int, float]:
    if _kind(spec.design)[1] == "two":
        n2 = _n2(spec, n)
        return n + n2 - 2, spec.sd * math.sqrt(1.0 / n + 1.0 / n2)
    return n - 1, spec.sd / math.sqrt(n)


def _st():
    import scipy.stats as st

    return st


def _kernel_args(alpha: Any, se: Any, df: Any, **vals: Any) -> tuple[float, float, float, dict[str, float]]:
    """EXT-A3-07: the numeric arguments of the power kernels, checked before any arithmetic."""
    alpha, se, df = _finite(alpha, "alpha"), _finite(se, "se"), _finite(df, "df")
    if not 0 < alpha < 0.5:
        raise DesignError("alpha (the level of each one-sided test) must be between 0 and 0.5.")
    if not se > 0:
        raise DesignError("se must be > 0.")
    if not 1 <= df <= 1e9:
        raise DesignError("df must be between 1 and 1e9.")
    out = {}
    for k, v in vals.items():
        out[k] = _finite(v, k)
        if abs(out[k]) > _MAX_ABS:
            raise DesignError(f"{k} = {out[k]:g} is outside the supported range (|value| <= {_MAX_ABS:g}).")
    return alpha, se, df, out


@_controlled
def tost_power(alpha: float, lower: float, upper: float, theta: float, se: float, df: float) -> float:
    """P(both one-sided t tests reject) = integral over s = sqrt(V / df), V ~ chi-square(df), of
    [Phi((upper - theta) / se - t s) - Phi((lower - theta) / se + t s)] on 0 < s < s* = (upper - lower) / (2 t se)."""
    from scipy import integrate

    alpha, se, df, v = _kernel_args(alpha, se, df, lower=lower, upper=upper, theta=theta)
    lower, upper, theta = v["lower"], v["upper"], v["theta"]
    st = _st()
    t = float(st.t.isf(alpha, df))
    a, b = (upper - theta) / se, (lower - theta) / se
    s_star = (upper - lower) / (2.0 * t * se)
    if not s_star > 0:
        return 0.0
    # scalar Phi and chi-square log density in closed form (scipy's per-call overhead dominated the quadrature)
    c0 = math.log(2.0 * df) - (df / 2.0) * math.log(2.0) - math.lgamma(df / 2.0)
    r2 = math.sqrt(2.0)

    def f(s: float) -> float:
        if s <= 0:
            return 0.0
        h = 0.5 * math.erfc(-(a - t * s) / r2) - 0.5 * math.erfc(-(b + t * s) / r2)
        if h <= 0:
            return 0.0
        v = df * s * s
        return h * math.exp(c0 + math.log(s) + (df / 2.0 - 1.0) * math.log(v) - v / 2.0)

    probs = (1e-14, 1e-10, 1e-6, 1e-3, 0.02, 0.1, 0.3, 0.5, 0.7, 0.9, 0.98, 0.999, 1 - 1e-6, 1 - 1e-10)
    qs = [math.sqrt(float(st.chi2.ppf(p, df)) / df) for p in probs]
    pts = sorted({0.0, s_star, *[q for q in qs if 0 < q < s_star]})
    tot = 0.0
    for lo, hi in zip(pts, pts[1:]):
        tot += integrate.quad(f, lo, hi, epsabs=1e-15, epsrel=1e-12, limit=400)[0]
    return tot


@_controlled
def noninf_power(alpha: float, margin: float, direction: str, theta: float, se: float, df: float) -> float:
    alpha, se, df, v = _kernel_args(alpha, se, df, margin=margin, theta=theta)
    margin, theta = v["margin"], v["theta"]
    if not isinstance(direction, str) or direction not in DIRECTIONS:
        raise DesignError("Noninferiority direction must be 'higher' or 'lower' (fixed by the design).")
    st = _st()
    t = float(st.t.isf(alpha, df))
    if direction == "higher":
        return _nct_tail(t, df, (theta + margin) / se, True)
    return _nct_tail(-t, df, (theta - margin) / se, False)


def _n_at(n: Any, name: str = "n") -> int:
    n = _whole(n, name, 1, 2 * MAX_PLANNED_N + 10)
    if n < START_N:
        raise DesignError(f"{name} must be at least {START_N} (got {n}).")
    return n


@_controlled
def power(spec: MeanEquivSpec, n: int) -> float:
    """Power at analysable n (pairs; observations; first group for two groups). Non-probabilities are refused. Public
    boundary (EXT-A3-07, alpha.7): the specification is checked (check_domain) before any arithmetic."""
    _checked(spec)
    return _power_at(spec, n)


def _power_at(spec: MeanEquivSpec, n: int) -> float:
    """power() for a specification already checked by the caller."""
    n = _n_at(n)
    df, se = _df_se(spec, n)
    if df < 1:
        raise DesignError(f"n = {n} leaves no degrees of freedom.")
    try:
        if _kind(spec.design)[0] == "equiv":
            v = tost_power(spec.alpha, spec.lower, spec.upper, spec.diff, se, df)
        else:
            v = noninf_power(spec.alpha, spec.margin, spec.direction, spec.diff, se, df)
    except (OverflowError, ZeroDivisionError, FloatingPointError) as e:
        raise DesignError(f"Power is not computable for this input ({type(e).__name__}).") from None
    if not (math.isfinite(v) and -1e-9 <= v <= 1 + 1e-9):
        raise DesignError(f"Power is not computable for this input (got {v!r}).")
    return min(1.0, max(0.0, v))


@_controlled
def recruitment(spec: MeanEquivSpec, n: int) -> dict[str, int]:
    _checked(spec)
    n = _n_at(n)
    a = spec.attrition
    n2 = _n2(spec, n)
    rec = inflate(n, a) + (inflate(n2, a) if n2 else 0)      # exact per-arm ceiling (SX151-TEACH-A01)
    return {"n1": n, "n2": n2, "total_analyzable": n + n2, "recruited": rec}


@_controlled
def solve_n(spec: MeanEquivSpec) -> dict[str, Any]:
    _checked(spec, plan=True)
    start = START_N
    reach = lambda n: _power_at(spec, n) >= spec.target  # noqa: E731
    lo, hi = start - 1, start
    while not reach(hi):
        if hi >= MAX_N:
            raise DesignError(f"The target power is not reached below n = {MAX_N}: the margins are too narrow for this "
                              "SD and expected difference (impossible target within the supported range).")
        lo, hi = hi, min(MAX_N, hi * 2)
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (lo, mid) if reach(mid) else (mid, hi)
    m = hi
    # TOST power is not monotone at very small df (n = 2 can exceed n = 3): below SMALL_N_SCAN every n is checked, so the
    # minimal n there is the first reaching size by exhaustive scan, not only a bisection result
    for k in range(start, min(m, SMALL_N_SCAN)):
        if reach(k):
            m = k
            break
    prev = m - 1
    p_prev = _power_at(spec, prev) if prev >= start else float("nan")
    if prev >= start and not p_prev < spec.target:
        raise DesignError("Internal check failed: the preceding n already reaches the target.")
    return {"min_n": m, "power_at_min": _power_at(spec, m), "previous_n": prev, "power_previous": p_prev,
            "counts": recruitment(spec, m), "cluster": None}


@_controlled
def planned_n(spec: MeanEquivSpec, n: Any) -> int:
    _checked(spec)
    n = _whole(n, "The planned n", 1, MAX_PLANNED_N)
    if n < START_N:
        raise DesignError(f"The planned n must be at least {START_N}.")
    return n


@_controlled
def curve(spec: MeanEquivSpec, n_to: int, points: int = 40) -> list[tuple[int, float]]:
    _checked(spec)
    n_to = _whole(n_to, "Curve end", START_N, 2 * MAX_PLANNED_N + 10)
    points = _whole(points, "Curve points", 1, 1000)
    grid = sorted({max(START_N, int(round(START_N + (n_to - START_N) * i / max(1, points - 1)))) for i in range(points)})
    return [(n, _power_at(spec, n)) for n in grid]


@_controlled
def labels(spec: MeanEquivSpec) -> dict[str, str]:
    _checked(spec)
    test, layout = _kind(spec.design)
    return {"design_label": EQ_DESIGNS[spec.design], "effect_label": f"expected difference ({DIFF_LABEL[layout]})",
            "sd_label": SD_LABEL[layout], "test": test, "layout": layout}


def report(spec: MeanEquivSpec, n: int | None = None) -> dict[str, Any]:
    """Everything the Research Design page shows for these designs; every failure is a DesignError with a reason."""
    try:
        return _report(spec, n)
    except DesignError:
        raise
    except (TypeError, ValueError, OverflowError, ZeroDivisionError, FloatingPointError, MemoryError) as e:
        raise DesignError(f"Not computable for this input ({type(e).__name__}: {e}).") from None


def _report(spec: MeanEquivSpec, n: int | None) -> dict[str, Any]:
    _checked(spec, plan=True)
    if n is not None:
        n = planned_n(spec, n)
    lab = labels(spec)
    out: dict[str, Any] = {"spec": asdict(spec), "design_label": lab["design_label"], "effect_label": lab["effect_label"],
                           "family": "mean_equivalence", "reference_campaign": REFERENCE_CAMPAIGN}
    ss = solve_n(spec)
    out["sample_size"] = ss
    if n is not None:
        out["power_at_n"] = {"n": n, "power": _power_at(spec, n), "counts": recruitment(spec, n), "cluster": None}
        out["mde"] = {"n": n, "unavailable": "a minimum detectable effect is not defined for equivalence / "
                                             "noninferiority designs (the margins, not the effect, are planned)"}
    hi = max(ss["min_n"] * 2, (n or 0) + 10)
    out["curve"] = curve(spec, hi)
    out["r_code"] = r_code(spec, n, out)
    return out


@_controlled
def notes(spec: MeanEquivSpec) -> list[str]:
    _checked(spec)
    test, layout = _kind(spec.design)
    out = [f"Normal {'paired differences' if layout == 'paired' else 'observations'}; raw units; "
           + ("pooled equal-variance t (not a Welch planning model); " if layout == "two" else "")
           + f"sigma = {SD_LABEL[layout]}."]
    if test == "equiv":
        out.append(f"TOST: two one-sided t tests, each at alpha = {spec.alpha:g} (the {1 - 2 * spec.alpha:.0%} confidence "
                   "interval inside the margins). Power is the probability that BOTH tests reject (exact joint "
                   "probability, Owen's Q), not the product of the two one-sided powers.")
    else:
        out.append(f"Noninferiority: one one-sided t test at alpha = {spec.alpha:g} against the shifted null; the "
                   f"direction ({DIRECTIONS[spec.direction]}) is fixed by the design, never chosen from data.")
    out.append(f"Validated against an external reference campaign ({REFERENCE_CAMPAIGN}: PowerTOST / TOSTER, generated in a "
               "separate R library).")
    return out


_R_TOST = r"""# TOST power: P(both one-sided tests reject) = integral over s = sqrt(V / df), V ~ chi-square(df), of
# P(lower + t s se < D < upper - t s se), D ~ N(theta, se^2) (exact joint probability, Owen's Q; not a product of powers)
tost_power <- function(lower, upper, theta, se, df) {
  t <- qt(1 - alpha, df); a <- (upper - theta) / se; b <- (lower - theta) / se
  s_star <- (upper - lower) / (2 * t * se)
  f <- function(s) { h <- pnorm(a - t * s) - pnorm(b + t * s); h[h < 0] <- 0
    out <- h * exp(log(2 * df) + log(s) + dchisq(df * s^2, df, log = TRUE)); out[s <= 0] <- 0; out }
  q <- sqrt(qchisq(c(1e-14, 1e-10, 1e-6, 1e-3, 0.02, 0.1, 0.3, 0.5, 0.7, 0.9, 0.98, 0.999, 1 - 1e-6, 1 - 1e-10), df) / df)
  pts <- sort(unique(c(0, s_star, q[q > 0 & q < s_star])))
  sum(mapply(function(l, h) integrate(f, l, h, rel.tol = 1e-12, abs.tol = 1e-15, subdivisions = 400L)$value,
             pts[-length(pts)], pts[-1]))
}
"""


@_controlled
def r_code(spec: MeanEquivSpec, n: int | None = None, displayed: dict[str, Any] | None = None) -> str:
    """A base-R script reproducing the calculation (as for EXT-A4-20): power_at(), the minimal n with the power at it and
    at the preceding n, counts, the power at the planned n, the displayed curve and a self-check."""
    from .power import _R_NCT

    _checked(spec, plan=True)
    if n is not None:
        n = planned_n(spec, n)
    test, layout = _kind(spec.design)
    lab = labels(spec)
    head = [f"# StatExplore Research Design: {lab['design_label']}",
            f"# difference = {DIFF_LABEL[layout]}; sigma = {SD_LABEL[layout]}; raw units",
            f"alpha <- {spec.alpha!r}; target <- {spec.target!r}; theta <- {spec.diff!r}; sigma <- {spec.sd!r}; "
            f"ratio <- {spec.ratio!r}; attrition <- {spec.attrition!r}",
            "num <- function(x) sprintf(\"%.15g\", x)"]
    if layout == "two":
        dfse = [r_n2_def(spec.ratio), "df_se <- function(n) { n2 <- n2_of(n); c(df = n + n2 - 2, se = sigma * sqrt(1 / n + 1 / n2)) }"]
    else:
        dfse = ["df_se <- function(n) c(df = n - 1, se = sigma / sqrt(n))"]
    if test == "equiv":
        body = [_R_TOST.rstrip("\n"), f"lower <- {spec.lower!r}; upper <- {spec.upper!r}"] + dfse + [
            "power_at <- function(n) { v <- df_se(n); tost_power(lower, upper, theta, v[[\"se\"]], v[[\"df\"]]) }"]
    else:
        sgn = "TRUE" if spec.direction == "higher" else "FALSE"
        body = [_R_NCT.rstrip("\n"), f"margin <- {spec.margin!r}; higher_is_better <- {sgn}  # fixed by the design"] + dfse + [
            "power_at <- function(n) { v <- df_se(n); t <- qt(1 - alpha, v[[\"df\"]])",
            "  if (higher_is_better) nct_tail(t, v[[\"df\"]], (theta + margin) / v[[\"se\"]], TRUE)",
            "  else nct_tail(-t, v[[\"df\"]], (theta - margin) / v[[\"se\"]], FALSE) }"]
    two = layout == "two"
    tail = [f"start <- {START_N}",
            r_recruit_def(spec.attrition),
            "counts_at <- function(n) {   # recruited = recruit(n_arm) per arm",
            ("  n2 <- n2_of(n); c(n1 = n, n2 = n2, total = n + n2, recruited = recruit(n) + recruit(n2)) }" if two
             else "  c(n1 = n, n2 = 0, total = n, recruited = recruit(n)) }"),
            "# ---- minimal n: the first n reaching the target (the preceding n must fail it) ----",
            "n <- start; while (power_at(n) < target) n <- n + 1",
            "cat(\"minimal n:\", n, \" power:\", num(power_at(n)), \" previous:\", if (n - 1 >= start) num(power_at(n - 1)) "
            "else \"none (smallest valid n)\", \"\\n\")",
            "cn <- counts_at(n); cat(\"counts at minimal n: n1\", cn[[\"n1\"]], \"n2\", cn[[\"n2\"]], \"total\", cn[[\"total\"]], "
            "\"recruited\", cn[[\"recruited\"]], \"\\n\")"]
    if n is not None:
        tail += [f"N <- {int(n)}", "cat(\"planned n:\", N, \" power:\", num(power_at(N)), \"\\n\")",
                 "cp <- counts_at(N)",
                 "cat(\"MDE: not defined for equivalence / noninferiority designs\\n\")"]
    pts = [int(x) for x, _ in (displayed or {}).get("curve") or []]
    if pts:
        tail += ["# ---- the displayed power curve ----", f"curve_n <- c({', '.join(str(x) for x in pts)})",
                 "curve_power <- vapply(curve_n, function(x) power_at(x), 0)"]
    if displayed:
        ss = displayed["sample_size"]
        r = lambda v: "NA" if v is None or (isinstance(v, float) and math.isnan(v)) else repr(float(v))  # noqa: E731
        tail += ["# ---- self-check: the values StatExplore displayed ----",
                 "check <- function(what, got, want, tol) cat(sprintf(\"check %s: %s (R %s, StatExplore %s)\\n\", what,",
                 "  if (identical(is.na(got), is.na(want)) && (is.na(want) || abs(got - want) <= tol * max(1, abs(want)))) "
                 "\"OK\" else \"MISMATCH\", num(got), num(want)))",
                 f"check(\"minimal n\", n, {ss['min_n']}, 0)",
                 f"check(\"power at minimal n\", power_at(n), {r(ss['power_at_min'])}, 1e-6)",
                 f"check(\"power at previous n\", if (n - 1 >= start) power_at(n - 1) else NA_real_, "
                 f"{r(ss['power_previous'])}, 1e-6)",
                 f"check(\"recruited\", cn[[\"recruited\"]], {ss['counts']['recruited']}, 0)"]
        pn = displayed.get("power_at_n")
        if pn:
            tail.append(f"check(\"power at planned n\", power_at(N), {r(pn['power'])}, 1e-6)")
        if pts:
            tail.append("check(\"curve (largest difference)\", max(abs(curve_power - c("
                        + ", ".join(r(p) for _, p in displayed["curve"]) + "))), 0, 1e-6)")
    return "\n".join(head + body + tail) + "\n"
