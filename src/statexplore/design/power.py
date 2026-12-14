"""Research Design (W1.07, Milestone B-02, capabilities P01-P12): prospective power, minimal integer sample size,
minimum detectable effect (MDE) and power curves -- independent of any imported data.

Declared power models (reference campaigns PF007 / PF015 / PF041B; all approximations are labelled as such):
  one_t / paired_t   noncentral t, df = n - 1, ncp = d sqrt(n) (paired: d = d_z, n = pairs)
  two_t              pooled-variance planning: n1 = n, n2 = ceil(ratio n), df = n1 + n2 - 2,
                     ncp = d sqrt(n1 n2 / (n1 + n2)) (equal variances; NOT a Welch planning model)
  correlation        Fisher-z normal approximation, mean atanh(r) sqrt(n - 3), unit variance (approximate)
  anova              balanced one-way, k groups, total n multiple of k: noncentral F (k - 1, n - k), lambda = n f^2
  regression         fixed-design noncentral F (u, n - k - 1), lambda = n f^2; overall: u = k, f^2 = R^2 / (1 - R^2);
                     incremental: f^2 = (R^2_full - R^2_reduced) / (1 - R^2_full), u tested of k total predictors
  chi_square         noncentral chi-square, df = u, lambda = n w^2
  one_prop           normal approximation: null SD sqrt(p0 (1 - p0) / n), alternative SD sqrt(p1 (1 - p1) / n)
  two_prop           normal approximation: pooled null SD with the n-weighted alternative proportions, separate
                     alternative SDs; n1 = n, n2 = ceil(ratio n)
Tests reject beyond the central critical value(s) on the indicated sides; power includes the opposite tail for two-sided
tests. One-sided t power is for the direction of a positive effect ("greater"); a negative effect with a one-sided test
gives the power of the "less" alternative (signed, PF015 lower / upper).

Sample size: the FIRST n (from the smallest valid n; ANOVA in steps of k) whose power reaches the target; the power at
the preceding feasible n is reported and must be below the target. Two proportions (power not monotone in n): an
exhaustive vectorized scan; every other design (power non-decreasing in n): galloping + bisection with that check. Recruitment
inflates each analysed arm separately: ceil(n_arm / (1 - attrition)) (ANOVA per group; paired counts participants).
Cluster designs (equal cluster size m, ICC): design effect DE = 1 + (m - 1) ICC (approximation), clusters =
ceil(n_eff DE / m), participants = clusters m. MDE: bracketed root of power(effect) = target at fixed n (Brent).
No observed (post hoc) power is ever computed.
"""
from __future__ import annotations

import functools
import math
from dataclasses import asdict, dataclass, field
from fractions import Fraction
from typing import Any

DESIGNS = {
    "one_t": "One-sample t test", "paired_t": "Paired t test", "two_t": "Two independent groups (t test, pooled)",
    "one_prop": "One proportion (normal approximation)", "two_prop": "Two proportions (normal approximation)",
    "correlation": "Pearson correlation (Fisher-z approximation)", "anova": "One-way ANOVA (balanced)",
    "regression_overall": "Linear regression: overall R^2", "regression_incremental": "Linear regression: R^2 change",
    "chi_square": "Chi-square test (effect size w)",
}
EFFECT_LABEL = {"one_t": "Cohen's d", "paired_t": "Cohen's d_z", "two_t": "Cohen's d", "one_prop": "p1 (alternative)",
                "two_prop": "p2 (second group)", "correlation": "r", "anova": "Cohen's f",
                "regression_overall": "f^2", "regression_incremental": "f^2", "chi_square": "Cohen's w"}
MAX_N = 100_000
MAX_PLANNED_N = 10_000_000        # a planned n beyond this is refused (EXT-A3-07: no overflow, no unbounded work)
MAX_K = 1_000                     # groups / predictors / chi-square df
MAX_CLUSTER = 100_000
# effect magnitudes beyond these reach any target at the smallest valid n; larger inputs are refused rather than
# pushed into noncentralities where the distribution functions overflow (EXT-A3-07)
EFFECT_MAX = {"one_t": 10.0, "paired_t": 10.0, "two_t": 10.0, "anova": 10.0, "regression_overall": 100.0,
              "regression_incremental": 100.0, "chi_square": 10.0}
# REQ-12: the declared validity domain of the normal approximation for proportions (P04 / P05): every group's expected
# events and non-events n p and n (1 - p) are at least PROP_MIN_EXPECTED at the null and at the alternative proportion
PROP_MIN_EXPECTED = 5.0
# owner decision 5 (2026-12-05): the threshold is an ELIGIBILITY HEURISTIC, applied to every group at the null AND at the
# alternative; the selected calibration below is recorded as a statement, not a guarantee or a numerical tolerance
PROP_CALIBRATION_NOTE = (
    "Normal approximation, not an exact binomial test. The rule of at least 5 expected events and 5 non-events in every "
    "group, at the null and at the alternative, is an eligibility heuristic only. Selected calibration (not a "
    "guarantee): for a nominal 80% power, exact enumeration of the normal-score rule gave 75.79-84.08% actual power for "
    "one proportion and 78.13-81.96% for two proportions (pooled score) in the eligible domain; these are not exact-test "
    "design values or tolerances.")
PROP_DIRECTION_NOTE = (
    "Direction: the alternative proportion is searched on the side of the comparison proportion that was entered "
    "(above or below); a one-sided test has power only in that direction, a two-sided test includes both tails.")


class DesignError(ValueError):
    """Invalid or impossible design input: refused with a reason, never approximated."""


class PropDomainError(DesignError):
    """The proportion MDE exists but lies outside the eligibility domain (owner decision 5): refused; the crossing is
    kept so the actual expected counts can be shown."""

    def __init__(self, message: str, p_alt: float):
        super().__init__(message)
        self.p_alt = p_alt


def _whole(value: Any, name: str, lo: int, hi: int) -> int:
    """A whole number in [lo, hi] (EXT-A3-07): booleans, fractions, text, non-finite values and out-of-range values are
    refused with a reason; an integral float (3.0, e.g. from a stored project) is accepted as that integer."""
    import numbers

    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        raise DesignError(f"{name} must be a whole number (got {type(value).__name__}).")
    if isinstance(value, numbers.Integral):
        iv = int(value)
    else:
        try:
            fv = float(value)
        except (OverflowError, ValueError, TypeError):
            raise DesignError(f"{name} is too large to be represented as a number.") from None
        if not math.isfinite(fv) or not fv.is_integer():
            raise DesignError(f"{name} must be a whole number (got {value!r}).")
        iv = int(fv)
    if not lo <= iv <= hi:
        raise DesignError(f"{name} must be between {lo:,} and {hi:,} (got {iv:,}).")
    return iv


def _finite(value: Any, name: str) -> float:
    """A finite real number as float (EXT-A3-07): booleans, text, arrays, complex, non-finite values and integers too
    large for a float (10**400) are refused with a reason before any arithmetic."""
    import numbers

    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        raise DesignError(f"{name} must be a finite number (got {type(value).__name__}).")
    try:
        fv = float(value)
    except (OverflowError, ValueError, TypeError):
        raise DesignError(f"{name} is too large to be represented as a number.") from None
    if not math.isfinite(fv):
        raise DesignError(f"{name} must be a finite number (got {fv!r}).")
    return fv


def _controlled(fn):
    """EXT-A3-07 (alpha.7): a public Research Design entry point. Inputs are validated at the start of each entry
    (before any arithmetic); this wrapper is the safety net that turns any remaining arithmetic failure into a
    controlled DesignError with a reason, never another exception type."""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except DesignError:
            raise
        except (TypeError, ValueError, OverflowError, ZeroDivisionError, FloatingPointError, MemoryError) as e:
            raise DesignError(f"Not computable for this input ({type(e).__name__}: {e}).") from None
    return wrapper


def _effect_arg(spec: "DesignSpec", effect: Any, bounded: bool = True) -> float:
    """An explicit effect passed to power() (EXT-A3-07): a finite real number inside the design's COMPUTABLE domain.
    The null value (0, or p = p0 for proportions) is allowed: power at the null (= the type I error rate) is a
    legitimate calculation (curves, MDE brackets, null checks); only solve_n / mde / report refuse a null planned effect."""
    e = _finite(effect, "effect")
    _effect_domain(spec.design, e, "effect", bounded)
    return e


def _effect_domain(d: str, e: float, what: str, bounded: bool = True) -> None:
    """The effect's computable domain; `bounded` adds the supported magnitude EFFECT_MAX (public inputs). The MDE
    bracket (private path) may probe beyond that bound, exactly as before alpha.7."""
    if bounded and d in EFFECT_MAX and abs(e) > EFFECT_MAX[d]:
        raise DesignError(f"{EFFECT_LABEL[d]} = {e:g} is outside the supported range (|effect| <= {EFFECT_MAX[d]:g}); "
                          "such an effect is detected at the smallest valid n.")
    if d in ("one_prop", "two_prop") and not 0 < e < 1:
        raise DesignError("Proportions must be strictly between 0 and 1.")
    if d == "correlation" and not -1 < e < 1:
        raise DesignError("r must be between -1 and 1 and not 0.")
    if d in ("anova", "regression_overall", "regression_incremental", "chi_square") and e < 0:
        raise DesignError(f"{EFFECT_LABEL[d]} must be > 0.")


def _checked(spec: Any, plan: bool = False) -> "DesignSpec":
    """EXT-A3-07 (alpha.7): the shared public boundary. A DesignSpec whose fields are checked (and normalized) before
    any arithmetic: validate() for planning entries (solve_n / mde / curve / report / r_code: an effect to detect is
    required), check_domain() for the computational entries (power, counts: the null effect is allowed)."""
    if not isinstance(spec, DesignSpec):
        raise DesignError(f"A DesignSpec is required (got {type(spec).__name__}).")
    return spec.validate() if plan else spec.check_domain()


def _n_at(spec: "DesignSpec", n: Any, name: str = "n") -> int:
    """An analysable size accepted by power / recruitment / r_code (EXT-A3-07): a whole number from the design's
    smallest valid n to twice the largest planned n (the curve's upper end)."""
    start, _ = _start(spec)
    n = _whole(n, name, 1, 2 * MAX_PLANNED_N + 10)
    if n < start:
        raise DesignError(f"{name} must be at least {start} for this design (got {n}).")
    return n


@dataclass
class DesignSpec:
    design: str
    effect: float                 # d, d_z, r, f, f^2, w; for proportions: p1 (one_prop) / p2 (two_prop)
    alpha: float = 0.05
    target: float = 0.80
    sides: int = 2
    ratio: float = 1.0            # n2 / n1 for two-group designs
    p0: float = 0.5               # null proportion (one_prop) / first group proportion (two_prop)
    k: int = 0                    # groups (anova) / total predictors (regression)
    u: int = 0                    # tested predictors (incremental regression) / chi-square df
    attrition: float = 0.0
    cluster_size: int = 1
    icc: float = 0.0

    def validate(self) -> "DesignSpec":
        """A plannable specification: computable (check_domain) AND an effect to detect (not the null value)."""
        self.check_domain()
        d = self.design
        if d in ("one_prop", "two_prop"):
            if self.effect == self.p0:
                raise DesignError("The alternative proportion equals the null / comparison proportion: no effect to detect.")
        elif d == "correlation":
            if self.effect == 0:
                raise DesignError("r must be between -1 and 1 and not 0.")
        elif d in ("anova", "regression_overall", "regression_incremental", "chi_square"):
            if self.effect <= 0:
                raise DesignError(f"{EFFECT_LABEL[d]} must be > 0.")
        elif self.effect == 0:
            raise DesignError("The effect must not be 0 (nothing to detect).")
        return self

    def check_domain(self) -> "DesignSpec":
        """EXT-A3-07: every field has the right type, is finite and inside the range where the power model is
        COMPUTABLE (checked before any arithmetic; the fields are normalized to float / int). Unlike validate(), the null
        effect (0, or p1 = p0) is allowed here: power at the null is a legitimate calculation."""
        if not isinstance(self.design, str) or self.design not in DESIGNS:
            raise DesignError(f"Unknown design {self.design!r}.")
        for name in ("effect", "alpha", "target", "ratio", "p0", "attrition", "icc"):
            setattr(self, name, _finite(getattr(self, name), name))
        # EXT-A3-07: dimensions are whole numbers within bounds (never booleans, fractions, arrays or text); checked
        # before any comparison, so an array or a huge integer cannot reach a truth test or a float conversion
        self.sides = _whole(self.sides, "sides", 1, 2)
        self.k = _whole(self.k, "k (groups / predictors)", 0, MAX_K)
        self.u = _whole(self.u, "u (tested predictors / df)", 0, MAX_K)
        self.cluster_size = _whole(self.cluster_size, "Cluster size", 1, MAX_CLUSTER)
        if self.design in EFFECT_MAX and abs(self.effect) > EFFECT_MAX[self.design]:
            raise DesignError(f"{EFFECT_LABEL[self.design]} = {self.effect:g} is outside the supported range "
                              f"(|effect| <= {EFFECT_MAX[self.design]:g}); such an effect is detected at the smallest "
                              "valid n.")
        if not 0 < self.alpha < 0.5:
            raise DesignError("alpha must be between 0 and 0.5.")
        if not self.alpha < self.target < 1:
            raise DesignError("Target power must be above alpha and below 1.")
        if not 0 <= self.attrition < 1:
            raise DesignError("Attrition must be at least 0 and below 1.")
        if not 0 <= self.icc < 1:
            raise DesignError("ICC must be at least 0 and below 1.")
        d = self.design
        if d in ("two_t", "two_prop") and not 0.1 <= self.ratio <= 10:
            raise DesignError("Allocation ratio n2 / n1 must be between 0.1 and 10.")
        if d in ("one_prop", "two_prop") and not 0 < self.p0 < 1:
            raise DesignError("Proportions must be strictly between 0 and 1.")
        _effect_domain(d, self.effect, "effect")
        if d == "anova" and self.k < 2:
            raise DesignError("ANOVA needs k >= 2 groups.")
        if d == "anova" and 2 * self.k > MAX_N:
            raise DesignError(f"ANOVA with k = {self.k} groups needs more than n = {MAX_N} (two per group).")
        if d == "regression_overall" and self.k < 1:
            raise DesignError("Regression needs k >= 1 predictors.")
        if d == "regression_incremental" and not 1 <= self.u <= self.k:
            raise DesignError("Tested predictors u must be between 1 and the total number of predictors k.")
        if d == "chi_square" and self.u < 1:
            raise DesignError("Chi-square df must be >= 1.")
        if d in ("anova", "regression_overall", "regression_incremental", "chi_square") and self.sides != 2:
            raise DesignError("F and chi-square tests are omnibus (sides = 2 in the design form).")
        return self


def _st():
    import scipy.stats as st

    return st


def _nct_tail(x: float, df: float, nc: float, upper: bool) -> float:
    """P(T > x) (upper) or P(T <= x) for a noncentral t. SciPy (Boost) first; where it returns a non-finite value (it
    does for large noncentrality, power near 1) the same probability by quadrature of the exact identity
    P(T <= x) = E[Phi(x sqrt(V / df) - nc)], V ~ chi-square(df) (the inversion used by the R builders, W0-Q01)."""
    st = _st()
    v = st.nct.sf(x, df, nc) if upper else st.nct.cdf(x, df, nc)
    if math.isfinite(v):
        return float(v)
    from scipy import integrate

    def g(w: float) -> float:
        z = x * math.sqrt(w / df) - nc
        return (st.norm.sf(z) if upper else st.norm.cdf(z)) * st.chi2.pdf(w, df)

    lo, hi = st.chi2.ppf(1e-15, df), st.chi2.isf(1e-15, df)
    pts = sorted({lo, hi, *[w for w in (df * ((nc + c) / x) ** 2 for c in (-8, 0, 8)) if x and lo < w < hi]})
    return float(sum(integrate.quad(g, a, b, epsabs=1e-16, epsrel=1e-12, limit=500)[0] for a, b in zip(pts, pts[1:])))


@_controlled
def n2_of(spec: DesignSpec, n: int) -> int:
    """The second group's analysable size for first-group size n (0 for one-group designs); checked inputs."""
    _checked(spec)
    return _n2(spec, _n_at(spec, n))


def _n2(spec: DesignSpec, n: int) -> int:
    return n2_exact(spec.ratio, n) if spec.design in ("two_t", "two_prop") else 0


def n2_exact(ratio: float, n: int) -> int:
    """n2 = ceil(ratio n) in exact arithmetic on the entered ratio (SX151-TEACH-A01: 1.1 * 50 is 55.000000000000007 in
    binary floating point and ceil() gave 56)."""
    return math.ceil(Fraction(repr(float(ratio))) * int(n))


@_controlled
def power(spec: DesignSpec, n: int, effect: float | None = None) -> float:
    """Power at analysable size n (first group for two-group designs, pairs for paired, total otherwise). A value that
    is not a probability is refused, never returned (EXT-A3-07). Public boundary (alpha.7): the specification is
    checked (types, finiteness, computable ranges; check_domain) and an explicit effect is checked against the design's
    domain BEFORE any arithmetic. The null effect (0 / p0) stays computable (power = the type I error rate)."""
    _checked(spec)
    if effect is not None:
        effect = _effect_arg(spec, effect)
    return _power_at(spec, n, effect)


def _power_at(spec: DesignSpec, n: int, effect: float | None = None) -> float:
    """power() for a specification already checked by the caller (solve_n / mde / curve / report after validate();
    the MDE brackets pass explicit effects, including values near the null). n and an explicit effect are still
    checked here."""
    n = _n_at(spec, n)
    if effect is not None:
        effect = _effect_arg(spec, effect, bounded=False)
    try:
        v = _power(spec, n, effect)
    except (OverflowError, ZeroDivisionError, FloatingPointError) as e:
        raise DesignError(f"Power is not computable for this input ({type(e).__name__}).") from None
    if not (math.isfinite(v) and -1e-12 <= v <= 1 + 1e-12):
        raise DesignError("Power is not computable for this input (the distribution function returned "
                          f"{v!r}).")
    return min(1.0, max(0.0, v))


def _power(spec: DesignSpec, n: int, effect: float | None = None) -> float:
    st = _st()
    e = spec.effect if effect is None else effect
    a, side, d = spec.alpha, spec.sides, spec.design
    n2 = _n2(spec, n)
    if d in ("one_t", "paired_t", "two_t"):
        df = n - 1 if d != "two_t" else n + n2 - 2
        nc = e * math.sqrt(n if d != "two_t" else n * n2 / (n + n2))
        q = st.t.isf(a / side, df)
        if side == 2:
            return _nct_tail(q, df, nc, True) + _nct_tail(-q, df, nc, False)
        return _nct_tail(q, df, nc, True) if e > 0 else _nct_tail(-q, df, nc, False)
    if d == "correlation":
        crit = st.norm.isf(a / side)
        mu = math.atanh(e) * math.sqrt(n - 3)
        if side == 2:
            return float(st.norm.sf(crit - mu) + st.norm.cdf(-crit - mu))
        return float(st.norm.sf(crit - mu) if e > 0 else st.norm.cdf(-crit - mu))
    if d in ("anova", "regression_overall", "regression_incremental"):
        if d == "anova":
            d1, d2, lam = spec.k - 1, n - spec.k, n * e * e
        else:
            u = spec.k if d == "regression_overall" else spec.u
            d1, d2, lam = u, n - spec.k - 1, n * e
        if lam == 0:        # the null (power = alpha): SciPy's noncentral F is not valid at noncentrality 0
            return float(st.f.sf(st.f.isf(a, d1, d2), d1, d2))
        return float(st.ncf.sf(st.f.isf(a, d1, d2), d1, d2, lam))
    if d == "chi_square":
        if e == 0:          # the null: the central chi-square
            return float(st.chi2.sf(st.chi2.isf(a, spec.u), spec.u))
        return float(st.ncx2.sf(st.chi2.isf(a, spec.u), spec.u, n * e * e))
    crit = st.norm.isf(a / side)
    if d == "one_prop":
        p0, p1 = spec.p0, e
        se0, se1 = math.sqrt(p0 * (1 - p0) / n), math.sqrt(p1 * (1 - p1) / n)
    else:
        p0, p1 = spec.p0, e
        pool = (n * p0 + n2 * p1) / (n + n2)
        se0 = math.sqrt(pool * (1 - pool) * (1 / n + 1 / n2))
        se1 = math.sqrt(p0 * (1 - p0) / n + p1 * (1 - p1) / n2)
    delta = p1 - p0
    up, down = st.norm.sf((crit * se0 - delta) / se1), st.norm.cdf((-crit * se0 - delta) / se1)
    if side == 2:
        return float(up + down)
    return float(up if delta > 0 else down)


def _start(spec: DesignSpec) -> tuple[int, int]:
    d = spec.design
    if d == "anova":
        return 2 * spec.k, spec.k
    if d in ("regression_overall", "regression_incremental"):
        return max(4, spec.k + 3), 1        # residual df n - k - 1 >= 2
    if d == "correlation":
        return 4, 1
    return 4, 1


def entered(x: float) -> Fraction:
    """SX151-TEACH-A01: the decimal a proportion was entered as (the shortest repr of the float: 0.3 -> 3/10), so the
    whole-number roundings below are exact. In binary floating point 21 / (1 - 0.3) is 30.000000000000004 and
    ceil() recruited 31 instead of 30 (one participant per arm too many at every exact boundary)."""
    return Fraction(repr(float(x)))


def inflate(n_arm: int, attrition: float) -> int:
    """Recruited count of one arm: the smallest whole number r with r (1 - attrition) >= n_arm, i.e.
    ceil(n_arm / (1 - attrition)) evaluated in exact rational arithmetic on the entered attrition."""
    return math.ceil(Fraction(int(n_arm)) / (1 - entered(attrition)))


def design_effect_exact(m: int, icc: float) -> Fraction:
    """DE = 1 + (m - 1) ICC as an exact fraction of the entered ICC."""
    return 1 + (int(m) - 1) * entered(icc)


def clusters_for(n_arm: int, m: int, icc: float) -> int:
    """Whole clusters of size m for one arm of n_arm participants: ceil(n_arm DE / m), exact (SX151-TEACH-A01)."""
    return math.ceil(Fraction(int(n_arm)) * design_effect_exact(m, icc) / int(m))


@_controlled
def recruited_arms(spec: DesignSpec, n: int) -> list[int]:
    """Recruited count per arm (attrition, ceiling per arm, exact arithmetic)."""
    _checked(spec)
    n = _n_at(spec, n)
    a = spec.attrition
    n2 = _n2(spec, n)
    if n2:
        return [inflate(n, a), inflate(n2, a)]
    if spec.design == "anova":
        return [inflate(n // spec.k, a)] * spec.k
    return [inflate(n, a)]


@_controlled
def recruitment(spec: DesignSpec, n: int) -> dict[str, int]:
    """Analysable and recruited counts for analysable size n (attrition per arm, ceiling, exact arithmetic)."""
    _checked(spec)
    n = _n_at(spec, n)
    n2 = _n2(spec, n)
    return {"n1": n, "n2": n2, "total_analyzable": n + n2, "recruited": sum(recruited_arms(spec, n))}


@_controlled
def cluster(spec: DesignSpec, effective_n: int | list[int]) -> dict[str, Any] | None:
    """Equal-size cluster inflation (approximation): DE = 1 + (m - 1) ICC, whole clusters PER ARM (AUD4B-01: rounding
    the pooled total under-recruited a two-group / ANOVA design by up to one cluster per arm)."""
    _checked(spec)
    m = int(spec.cluster_size)
    if m <= 1:
        return None
    de = 1 + (m - 1) * spec.icc
    arms = [_whole(a, "Effective n", 1, 10 ** 15)
            for a in ([effective_n] if not isinstance(effective_n, (list, tuple)) else effective_n)]
    per_arm = [clusters_for(a, m, spec.icc) for a in arms]
    clusters = sum(per_arm)
    return {"cluster_size": m, "icc": spec.icc, "design_effect": de, "clusters": clusters,
            "clusters_per_arm": per_arm, "participants": clusters * m, "effective_n": clusters * m / de,
            "note": "Design-effect approximation for equal cluster sizes, whole clusters per arm; not a mixed-model "
                    "power analysis."}


@dataclass
class SampleSize:
    min_n: int
    power_at_min: float
    previous_n: int
    power_previous: float
    counts: dict[str, int] = field(default_factory=dict)
    cluster: dict[str, Any] | None = None


@_controlled
def solve_n(spec: DesignSpec) -> SampleSize:
    _checked(spec, plan=True)
    start, step = _start(spec)
    if spec.design == "two_prop":
        return _solve_two_prop(spec, start)
    reach = lambda k: _power_at(spec, start + k * step) >= spec.target  # noqa: E731
    # power is non-decreasing in n for every declared model: gallop to a reaching size, then bisect to the FIRST one;
    # the preceding feasible size is then verified below target (the PF007 minimality check), so a non-monotone
    # model would be caught, never hidden (AUD4B-03: the exhaustive scan froze the page for small effects)
    kmax = (MAX_N - start) // step
    lo, hi = -1, 0
    while not reach(hi):
        if hi >= kmax:
            raise DesignError(f"The target power is not reached below n = {MAX_N}: the effect is too small for this design.")
        lo, hi = hi, min(kmax, max(1, hi * 2))
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (lo, mid) if reach(mid) else (mid, hi)
    m = start + hi * step
    prev = m - step
    p_prev = _power_at(spec, prev) if prev >= start else float("nan")
    if prev >= start and not p_prev < spec.target:
        raise DesignError("Internal check failed: the preceding feasible size already reaches the target.")
    counts = recruitment(spec, m)
    return SampleSize(m, _power_at(spec, m), prev, p_prev, counts, cluster(spec, recruited_arms(spec, m)))


def _two_prop_power_vec(spec: DesignSpec, n: "np.ndarray") -> "np.ndarray":
    """power() for two proportions over an array of n (same formulas)."""
    import numpy as np

    st = _st()
    crit = st.norm.isf(spec.alpha / spec.sides)
    fr = Fraction(repr(float(spec.ratio)))
    if fr.numerator * (MAX_N + 1) < 2 ** 62:          # exact whole-number arithmetic (SX151-TEACH-A01)
        n2 = ((n.astype(np.int64) * fr.numerator + fr.denominator - 1) // fr.denominator).astype(float)
    else:
        n2 = np.array([float(n2_exact(spec.ratio, int(v))) for v in n])
    n = n.astype(float)
    p0, p1 = spec.p0, spec.effect
    pool = (n * p0 + n2 * p1) / (n + n2)
    se0 = np.sqrt(pool * (1 - pool) * (1 / n + 1 / n2))
    se1 = np.sqrt(p0 * (1 - p0) / n + p1 * (1 - p1) / n2)
    delta = p1 - p0
    up, down = st.norm.sf((crit * se0 - delta) / se1), st.norm.cdf((-crit * se0 - delta) / se1)
    return up + down if spec.sides == 2 else (up if delta > 0 else down)


def _solve_two_prop(spec: DesignSpec, start: int) -> SampleSize:
    """Two proportions: power is NOT monotone in n (n2 = ceil(ratio n) and the n-weighted pooled null SD; 808 of 3840
    grid specifications, ALPHA3-AUD5 AUD5-03), so the minimal n is found by an exhaustive (vectorized) scan, PF007's
    own rule: the first n reaching the target."""
    import numpy as np

    ns = np.arange(start, MAX_N + 1)
    pw = _two_prop_power_vec(spec, ns)
    hit = np.flatnonzero(pw >= spec.target)
    if not hit.size:
        raise DesignError(f"The target power is not reached below n = {MAX_N}: the effect is too small for this design.")
    m = int(ns[hit[0]])
    prev = m - 1
    p_prev = _power_at(spec, prev) if prev >= start else float("nan")
    counts = recruitment(spec, m)
    return SampleSize(m, _power_at(spec, m), prev, p_prev, counts, cluster(spec, recruited_arms(spec, m)))


@_controlled
def planned_n(spec: DesignSpec, n: Any) -> int:
    """A planned analysable n: a whole number from the design's smallest valid n to MAX_PLANNED_N, on the design's
    step (ANOVA: a multiple of k), else DesignError (EXT-A3-07)."""
    _checked(spec)
    start, step = _start(spec)
    n = _whole(n, "The planned n", 1, MAX_PLANNED_N)
    if n < start or (n - start) % step:
        raise DesignError(f"The planned n must be at least {start}" + (f" and a multiple of k = {spec.k} (equal groups)"
                                                                     if spec.design == "anova" else "") + ".")
    return n


@_controlled
def prop_expected_counts(spec: DesignSpec, n: int, p_alt: float) -> list[dict[str, Any]]:
    """REQ-12 / owner decision 5: the expected events and non-events of every group at the null and at the alternative
    proportion p_alt. One proportion: the null is p0. Two proportions: the null is the n-weighted pooled proportion the
    power model uses for its null SD (both groups share it); the alternative is p1 in group 1 and p_alt in group 2."""
    _checked(spec)
    if spec.design not in ("one_prop", "two_prop"):
        raise DesignError("Expected event counts are defined for proportion designs only.")
    n = _n_at(spec, n)
    p_alt = _finite(p_alt, "alternative proportion")
    _effect_domain(spec.design, p_alt, "alternative proportion")
    if spec.design == "one_prop":
        groups = [("sample", "null", spec.p0, n), ("sample", "alternative", p_alt, n)]
    else:
        n2 = _n2(spec, n)
        pool = (n * spec.p0 + n2 * p_alt) / (n + n2)
        groups = [("group 1", "null (pooled)", pool, n), ("group 2", "null (pooled)", pool, n2),
                  ("group 1", "alternative", spec.p0, n), ("group 2", "alternative", p_alt, n2)]
    return [{"group": g, "hypothesis": h, "proportion": p, "n": m, "events": m * p, "non_events": m * (1 - p)}
            for g, h, p, m in groups]


@_controlled
def prop_domain_problem(spec: DesignSpec, n: int, p_alt: float) -> str:
    """REQ-12: "" when every group's expected events and non-events reach PROP_MIN_EXPECTED at the null and at the
    alternative proportion p_alt, else the reason with the actual counts (outside the eligibility heuristic)."""
    low = []
    for c in prop_expected_counts(spec, n, p_alt):
        for what in ("events", "non_events"):
            if c[what] < PROP_MIN_EXPECTED:
                low.append(f"{c['group']} {c['hypothesis']} expected {what.replace('_', '-')} = {c[what]:.3g}")
    return ("" if not low else "outside the validated domain of the normal approximation (expected events and "
            f"non-events must be at least {PROP_MIN_EXPECTED:g} in every group at the null and at the alternative): "
            + ", ".join(low))


def _prop_power_p_vec(spec: DesignSpec, n: int, p1: "np.ndarray") -> "np.ndarray":
    """_power() for one / two proportions at fixed n over an array of alternative proportions (same formulas)."""
    import numpy as np

    st = _st()
    crit = st.norm.isf(spec.alpha / spec.sides)
    p0 = spec.p0
    if spec.design == "one_prop":
        se0, se1 = math.sqrt(p0 * (1 - p0) / n), np.sqrt(p1 * (1 - p1) / n)
    else:
        n2 = _n2(spec, n)
        pool = (n * p0 + n2 * p1) / (n + n2)
        se0 = np.sqrt(pool * (1 - pool) * (1 / n + 1 / n2))
        se1 = np.sqrt(p0 * (1 - p0) / n + p1 * (1 - p1) / n2)
    delta = p1 - p0
    up, down = st.norm.sf((crit * se0 - delta) / se1), st.norm.cdf((-crit * se0 - delta) / se1)
    return up + down if spec.sides == 2 else np.where(delta > 0, up, down)


def _mde_prop(spec: DesignSpec, n: int) -> tuple[float, float]:
    """REQ-12: the alternative proportion closest to p0 IN THE DIRECTION OF THE ENTERED ONE (p1 above or below p0) whose
    power at n reaches the target, by inverting the same power() used for the sample size. The first crossing is
    bracketed on a fine grid of the open interval between p0 and the boundary and refined by Brent's method; it is
    refused (DesignError) when no proportion in that direction reaches the target, when power falls below the target
    again beyond the crossing (no unique MDE), or when the result lies outside the approximation's domain."""
    import numpy as np
    from scipy.optimize import brentq

    sign = 1.0 if spec.effect > spec.p0 else -1.0
    room = (1.0 - spec.p0) if sign > 0 else spec.p0
    # interior grid of the distance from p0: dense near p0, never touching p0 or the boundary 0 / 1
    grid = np.unique(np.r_[room * np.geomspace(1e-6, 1e-2, 200), room * np.linspace(1e-2, 1 - 1e-6, 4000)])
    f = lambda dlt: _power_at(spec, n, spec.p0 + sign * dlt) - spec.target  # noqa: E731
    vals = _prop_power_p_vec(spec, n, spec.p0 + sign * grid) - spec.target
    hit = np.flatnonzero(vals >= 0)
    side = "above" if sign > 0 else "below"
    if not hit.size:
        raise DesignError(f"No proportion {side} p0 = {spec.p0:g} reaches the target power at n = {n}.")
    if np.any(vals[hit[0]:] < 0):
        raise DesignError(f"Power is not monotone in the proportion {side} p0 at n = {n} (it falls below the target "
                          "again): there is no unique minimum detectable proportion.")
    if hit[0] == 0:
        raise DesignError("The target is reached at the smallest bracketed difference: the MDE is not bracketed.")
    a, b = grid[hit[0] - 1], grid[hit[0]]
    if not (f(a) < 0 <= f(b)):          # the scalar power() decides; the vector scan only brackets
        raise DesignError("The minimum detectable proportion could not be bracketed reliably at this n.")
    dlt = brentq(f, a, b, xtol=1e-13, rtol=1e-14, maxiter=500)
    p_alt = spec.p0 + sign * dlt
    why = prop_domain_problem(spec, n, p_alt)
    if why:
        raise PropDomainError(f"The minimum detectable proportion ({p_alt:.4g}) is {why}.", p_alt)
    return p_alt, _power_at(spec, n, p_alt)



@_controlled
def mde(spec: DesignSpec, n: int) -> tuple[float, float]:
    """Smallest effect (in the design's effect units; negative for a one-sided test of a negative effect) reaching the
    target power at n; (effect, power). Proportions (REQ-12): the alternative proportion, see _mde_prop."""
    from scipy.optimize import brentq

    _checked(spec, plan=True)
    start, _ = _start(spec)
    n = _whole(n, "n", 1, MAX_PLANNED_N)
    if n < start:
        raise DesignError(f"n must be at least {start} for this design.")
    if spec.design in ("one_prop", "two_prop"):
        return _mde_prop(spec, n)
    limit = 0.999 if spec.design == "correlation" else 50.0
    sign = -1.0 if spec.effect < 0 and spec.sides == 1 else 1.0
    f = lambda e: _power_at(spec, n, sign * e) - spec.target  # noqa: E731
    hi = 0.05
    while f(hi) < 0:                          # grow the bracket from a small effect (no extreme noncentrality)
        if hi >= limit:
            raise DesignError("No effect within the valid range reaches the target power at this n.")
        hi = min(limit, hi * 2)
    v = brentq(f, 1e-9, hi, xtol=1e-13, rtol=1e-14, maxiter=500)
    return sign * v, _power_at(spec, n, sign * v)


@_controlled
def curve(spec: DesignSpec, n_from: int, n_to: int, points: int = 40) -> list[tuple[int, float]]:
    _checked(spec, plan=True)
    points = _whole(points, "Curve points", 1, 1000)
    n_from = _whole(n_from, "Curve start", 1, MAX_PLANNED_N)
    n_to = _whole(n_to, "Curve end", 1, 2 * MAX_PLANNED_N + 10)
    start, step = _start(spec)
    lo = max(start, n_from - n_from % step if step > 1 else n_from)
    grid = sorted({max(lo, int(round(lo + (n_to - lo) * i / max(1, points - 1)))) // step * step for i in range(points)})
    return [(n, _power_at(spec, n)) for n in grid if n >= start]


def report(spec: DesignSpec, n: int | None = None) -> dict[str, Any]:
    """Everything the workspace shows, from one specification (all numbers from the same functions). Any input the
    engine cannot compute is a DesignError with a reason, never another exception (EXT-A3-07)."""
    try:
        return _report(spec, n)
    except DesignError:
        raise
    except (TypeError, ValueError, OverflowError, ZeroDivisionError, FloatingPointError, MemoryError) as e:
        raise DesignError(f"Not computable for this input ({type(e).__name__}: {e}).") from None


def _report(spec: DesignSpec, n: int | None = None) -> dict[str, Any]:
    _checked(spec, plan=True)
    if n is not None:
        n = planned_n(spec, n)
    out: dict[str, Any] = {"spec": asdict(spec), "design_label": DESIGNS[spec.design],
                           "effect_label": EFFECT_LABEL[spec.design]}
    ss = solve_n(spec)
    out["sample_size"] = asdict(ss)
    if n is not None:
        out["power_at_n"] = {"n": n, "power": _power_at(spec, n), "counts": recruitment(spec, n),
                             "cluster": cluster(spec, recruited_arms(spec, n))}
        try:
            e, p = mde(spec, n)
            out["mde"] = {"n": n, "effect": e, "power": p}
            if spec.design in ("one_prop", "two_prop"):
                out["mde"]["expected_counts"] = prop_expected_counts(spec, n, e)
        except PropDomainError as err:     # REQ-12: refused, with the actual expected counts at the crossing
            out["mde"] = {"n": n, "unavailable": str(err), "expected_counts": prop_expected_counts(spec, n, err.p_alt)}
        except DesignError as err:   # the minimal n and the power at n stay valid (AUD4B-04)
            out["mde"] = {"n": n, "unavailable": str(err)}
    if spec.design in ("one_prop", "two_prop"):
        # owner decision 5: the expected counts at the minimal (and planned) n for the ENTERED alternative; outside the
        # heuristic domain they are a warning on the sample size (the approximation's power is still reported)
        out["prop_domain"] = {"threshold": PROP_MIN_EXPECTED, "calibration_note": PROP_CALIBRATION_NOTE,
                              "direction_note": PROP_DIRECTION_NOTE}
        for key, at in (("min_n", ss.min_n), ("planned", n)):
            if at is not None:
                out["prop_domain"][key] = {"n": at, "expected_counts": prop_expected_counts(spec, at, spec.effect),
                                           "warning": prop_domain_problem(spec, at, spec.effect)}
    hi = max(ss.min_n * 2, (n or 0) + 10)
    out["curve"] = curve(spec, _start(spec)[0], hi)
    out["r_code"] = r_code(spec, n, out)
    return out


def r_n2_def(ratio: float) -> str:
    """R definition of n2_of(n) = ceil(ratio n) in whole-number arithmetic on the entered ratio (P / Q)."""
    f = entered(ratio)
    if f.denominator == 1:
        return f"n2_of <- function(n) {f.numerator} * n   # n2 = ratio x n1"
    return (f"n2_of <- function(n) ceiling(n * {f.numerator} / {f.denominator})   # = ceiling(ratio * n) in whole numbers "
            f"(ratio = {f.numerator}/{f.denominator})")


def r_recruit_def(attrition: float) -> str:
    """R definition of recruit(x) = ceil(x / (1 - attrition)) in whole-number arithmetic on the entered attrition
    (P / Q): ceiling(x * Q / (Q - P)). The quotient of two exactly represented whole numbers is correctly rounded, so
    it lands on a whole number only when the exact value is one (SX151-TEACH-A01; see r_exact_counts)."""
    f = entered(attrition)
    if f == 0:
        return "recruit <- function(x) x   # no attrition: recruited = analysable"
    q, d = f.denominator, f.denominator - f.numerator
    return (f"recruit <- function(x) ceiling(x * {q} / {d})   # = ceiling(x / (1 - {float(attrition)!r})) in whole "
            f"numbers ({float(attrition)!r} = {f.numerator}/{q})")


def r_clusters_def(m: int, icc: float) -> str:
    """R definition of clusters(x) = ceil(x DE / m) in whole-number arithmetic, DE = 1 + (m - 1) ICC = DN / DD."""
    de = design_effect_exact(m, icc)
    return (f"clusters <- function(x) ceiling(x * {de.numerator} / {int(m) * de.denominator})   # = ceiling(x * de / m) "
            f"in whole numbers (de = {de.numerator}/{de.denominator})")


def r_exact_n2(ratio: float, n_max: int) -> bool:
    """True when R's double evaluation of n2_of() (r_n2_def) is exact for every n up to n_max: n P < 2^53 (the
    quotient of two exact whole numbers is correctly rounded, and a non-whole exact value is at least 1 / Q from a whole
    number)."""
    f = entered(ratio)
    return f.numerator * int(n_max) < 2 ** 53 and f.denominator < 2 ** 53


def r_exact_counts(arms: list[int], attrition: float, m: int, icc: float) -> bool:
    """True when R's double evaluation of recruit() / clusters() (r_recruit_def / r_clusters_def) gives the exact
    whole numbers for these analysable arms (it does unless the products exceed 2^53, i.e. absurd decimal inputs)."""
    f = entered(attrition)
    q, d = f.denominator, f.denominator - f.numerator
    de = design_effect_exact(m, icc)
    for a in arms:
        r = inflate(a, attrition)
        if f != 0 and math.ceil(float(a) * float(q) / float(d)) != r:
            return False
        if int(m) > 1 and math.ceil(float(r) * float(de.numerator) / float(int(m) * de.denominator)) \
                != clusters_for(r, m, icc):
            return False
    return True


_R_NCT = r"""# noncentral t tail as StatExplore computes it: R's pt() where it is exact; beyond ncp 37.62 pt() switches to an
# approximation, so there (as where SciPy's noncentral t is not finite) the exact identity
# P(T <= x) = E[Phi(x sqrt(V / df) - ncp)], V ~ chi-square(df), is integrated numerically
nct_tail <- function(x, df, ncp, upper) {
  if (abs(ncp) <= 37.62) return(pt(x, df, ncp = ncp, lower.tail = !upper))
  g <- function(w) pnorm(x * sqrt(w / df) - ncp, lower.tail = !upper) * dchisq(w, df)
  lo <- qchisq(1e-15, df); hi <- qchisq(1e-15, df, lower.tail = FALSE)
  pts <- if (x != 0) df * ((ncp + c(-8, 0, 8)) / x)^2 else numeric(0)
  pts <- sort(unique(c(lo, hi, pts[pts > lo & pts < hi])))
  sum(mapply(function(a, b) integrate(g, a, b, rel.tol = 1e-12, abs.tol = 1e-16, subdivisions = 500L)$value,
             pts[-length(pts)], pts[-1]))
}
"""


@_controlled
def r_code(spec: DesignSpec, n: int | None = None, displayed: dict[str, Any] | None = None) -> str:
    """A base-R script reproducing the calculation (B-06 research-design view, EXT-A4-20): the minimal n with the power
    at it and at the preceding feasible n, the analysable and recruited counts (and whole clusters), the power, counts
    and MDE at the planned n, and every point of the displayed power curve, each computed by ONE power_at() function in
    R. With `displayed` (the report the page shows) the script ends with a self-check against those values; a quantity
    StatExplore did not compute is reported as unavailable, with its reason, never as a number."""
    _checked(spec, plan=True)
    if n is not None:
        n = planned_n(spec, n)
    d, e = spec.design, spec.effect
    head = [f"# StatExplore Research Design: {DESIGNS[d]}",
            f"# effect ({EFFECT_LABEL[d]}) = {e!r}, alpha = {spec.alpha!r}, target power = {spec.target!r}, sides = {spec.sides}",
            f"alpha <- {spec.alpha!r}; target <- {spec.target!r}; sides <- {spec.sides}; eff <- {e!r}",
            "num <- function(x) sprintf(\"%.15g\", x)"]
    if d in ("one_t", "paired_t", "two_t"):
        body = [_R_NCT.rstrip("\n"), f"ratio <- {spec.ratio!r}", r_n2_def(spec.ratio),
                "power_at <- function(n, e = eff) {",
                ("  n2 <- n2_of(n); df <- n + n2 - 2; ncp <- e * sqrt(n * n2 / (n + n2))" if d == "two_t"
                 else "  df <- n - 1; ncp <- e * sqrt(n)"),
                "  q <- qt(alpha / sides, df, lower.tail = FALSE)",
                "  if (sides == 2) nct_tail(q, df, ncp, TRUE) + nct_tail(-q, df, ncp, FALSE)",
                "  else if (e > 0) nct_tail(q, df, ncp, TRUE) else nct_tail(-q, df, ncp, FALSE) }"]
    elif d == "correlation":
        body = ["power_at <- function(n, e = eff) { crit <- qnorm(alpha / sides, lower.tail = FALSE); mu <- atanh(e) * sqrt(n - 3)",
                "  if (sides == 2) pnorm(crit - mu, lower.tail = FALSE) + pnorm(-crit - mu)",
                "  else if (e > 0) pnorm(crit - mu, lower.tail = FALSE) else pnorm(-crit - mu) }  # Fisher-z approximation"]
    elif d in ("anova", "regression_overall", "regression_incremental"):
        if d == "anova":
            body = [f"k <- {spec.k}", "power_at <- function(n, e = eff) { d1 <- k - 1; d2 <- n - k",
                    "  pf(qf(alpha, d1, d2, lower.tail = FALSE), d1, d2, ncp = n * e^2, lower.tail = FALSE) }"]
        else:
            u = spec.k if d == "regression_overall" else spec.u
            body = [f"k <- {spec.k}; u <- {u}", "power_at <- function(n, e = eff) { d1 <- u; d2 <- n - k - 1",
                    "  pf(qf(alpha, d1, d2, lower.tail = FALSE), d1, d2, ncp = n * e, lower.tail = FALSE) }"]
    elif d == "chi_square":
        body = [f"u <- {spec.u}", "power_at <- function(n, e = eff) pchisq(qchisq(alpha, u, lower.tail = FALSE), u, ncp = n * e^2, "
                "lower.tail = FALSE)"]
    else:
        body = [f"p0 <- {spec.p0!r}; ratio <- {spec.ratio!r}", r_n2_def(spec.ratio),
                "power_at <- function(n, p1 = eff) { crit <- qnorm(alpha / sides, lower.tail = FALSE); delta <- p1 - p0"]
        if d == "one_prop":
            body += ["  se0 <- sqrt(p0 * (1 - p0) / n); se1 <- sqrt(p1 * (1 - p1) / n)"]
        else:
            body += ["  n2 <- n2_of(n); pool <- (n * p0 + n2 * p1) / (n + n2)",
                     "  se0 <- sqrt(pool * (1 - pool) * (1 / n + 1 / n2)); se1 <- sqrt(p0 * (1 - p0) / n + p1 * (1 - p1) / n2)"]
        body += ["  up <- pnorm((crit * se0 - delta) / se1, lower.tail = FALSE); dn <- pnorm((-crit * se0 - delta) / se1)",
                 "  if (sides == 2) up + dn else if (delta > 0) up else dn }  # normal approximation"]
    start, step = _start(spec)
    two = d in ("two_t", "two_prop")
    tail = [f"start <- {start}; step <- {step}; attrition <- {spec.attrition!r}",
            r_recruit_def(spec.attrition),
            "arms_at <- function(n) " + ("c(n, n2_of(n))" if two else "rep(n / k, k)" if d == "anova" else "n")
            + "   # analysable per arm",
            "counts_at <- function(n) {   # analysable per arm and in total; recruited = recruit(n_arm) per arm",
            ("  n2 <- n2_of(n); c(n1 = n, n2 = n2, total = n + n2, recruited = sum(recruit(arms_at(n)))) }" if two
             else "  c(n1 = n, n2 = 0, total = n, recruited = sum(recruit(arms_at(n)))) }")]
    if spec.cluster_size > 1:
        tail += [f"m <- {int(spec.cluster_size)}; icc <- {spec.icc!r}; de <- 1 + (m - 1) * icc  # design-effect approximation",
                 r_clusters_def(spec.cluster_size, spec.icc),
                 "clusters_at <- function(n) sum(clusters(recruit(arms_at(n))))   # whole clusters per (recruited) arm"]
    tail += [
        "# ---- minimal n: the first feasible size reaching the target ----",
        "n <- start; while (power_at(n) < target) n <- n + step",
        "cat(\"minimal n:\", n, \" power:\", num(power_at(n)), \" previous:\", if (n - step >= start) num(power_at(n - step)) "
        "else \"none (smallest valid n)\", \"\\n\")",
        "cn <- counts_at(n); cat(\"counts at minimal n: n1\", cn[[\"n1\"]], \"n2\", cn[[\"n2\"]], \"total\", cn[[\"total\"]], "
        "\"recruited\", cn[[\"recruited\"]], \"\\n\")",
        "cat(\"recruit:\", cn[[\"recruited\"]], \"\\n\")",
    ]
    if spec.cluster_size > 1:
        tail.append("cat(\"clusters:\", clusters_at(n), \"(whole clusters per arm)\\n\"); participants <- clusters_at(n) * m")
    if n is not None:
        tail += [
            f"# ---- the planned n ----",
            f"N <- {int(n)}",
            "cat(\"planned n:\", N, \" power:\", num(power_at(N)), \"\\n\")",
            "cp <- counts_at(N); cat(\"planned counts: n1\", cp[[\"n1\"]], \"n2\", cp[[\"n2\"]], \"total\", cp[[\"total\"]], "
            "\"recruited\", cp[[\"recruited\"]], \"\\n\")",
        ]
        if spec.cluster_size > 1:
            tail.append("cat(\"planned clusters:\", clusters_at(N), \"\\n\")")
        tail += _r_mde(spec)
    pts = [int(x) for x, _ in (displayed or {}).get("curve") or []]
    if pts:
        tail += ["# ---- the displayed power curve: the same power_at() at the plotted sizes ----",
                 f"curve_n <- c({', '.join(str(x) for x in pts)})",
                 "curve_power <- vapply(curve_n, function(x) power_at(x), 0)",
                 "for (i in seq_along(curve_n)) cat(\"curve:\", curve_n[i], num(curve_power[i]), \"\\n\")"]
    if displayed:
        tail += _r_selfcheck(spec, displayed)
    return "\n".join(head + body + tail) + "\n"


def _r_mde(spec: DesignSpec) -> list[str]:
    d = spec.design
    if d in ("one_prop", "two_prop"):
        cells = ("c(N * p0, N * (1 - p0), N * p1, N * (1 - p1))" if d == "one_prop" else
                 "{ n2 <- n2_of(N); pool <- (N * p0 + n2 * p1) / (N + n2); "
                 "c(N * pool, N * (1 - pool), n2 * pool, n2 * (1 - pool), N * p0, N * (1 - p0), n2 * p1, n2 * (1 - p1)) }")
        return [
            "# ---- MDE (REQ-12): the alternative proportion closest to p0, in the direction entered, reaching the target",
            "# power at N; first crossing on a fine grid between p0 and the boundary, refined by uniroot; refused when power",
            f"# falls below the target again beyond it, or outside the approximation domain (expected counts >= {PROP_MIN_EXPECTED:g})",
            "sgn <- if (eff > p0) 1 else -1; room <- if (sgn > 0) 1 - p0 else p0",
            "grid <- sort(unique(c(room * exp(seq(log(1e-6), log(1e-2), length.out = 200)), room * seq(1e-2, 1 - 1e-6, length.out = 4000))))",
            "fm <- function(x) power_at(N, p0 + sgn * x) - target",
            "v <- vapply(grid, fm, 0); i <- which(v >= 0)[1]; mde <- NA_real_",
            "mde_why <- if (is.na(i)) \"no proportion in this direction reaches the target\" else",
            "  if (any(v[i:length(v)] < 0)) \"power is not monotone in the proportion: no unique MDE\" else",
            "  if (i == 1) \"the target is reached at the smallest bracketed difference\" else \"\"",
            "if (!nzchar(mde_why)) { p1 <- p0 + sgn * uniroot(fm, c(grid[i - 1], grid[i]), tol = 1e-13)$root",
            f"  cells <- {cells}",
            "  cat(\"expected counts at the MDE crossing (events / non-events; null then alternative):\", num(cells), \"\\n\")",
            f"  if (any(cells < {PROP_MIN_EXPECTED!r})) mde_why <- \"outside the validated domain of the normal approximation\" else mde <- p1 }}",
            "if (is.na(mde)) cat(\"MDE at n =\", N, \": not available (\", mde_why, \")\\n\") else",
            "  cat(\"MDE at n =\", paste0(N, \":\"), num(mde), \"\\n\")",
            "if (!is.na(mde)) cat(\"MDE power:\", num(power_at(N, mde)), \"\\n\")",
        ]
    limit = "0.999" if d == "correlation" else "50"
    sgn = -1 if spec.effect < 0 and spec.sides == 1 else 1
    return [
        "# ---- MDE: the smallest effect reaching the target at N (same bracket growth as StatExplore, then uniroot) ----",
        f"sgn <- {sgn}; limit <- {limit}; fm <- function(e) power_at(N, sgn * e) - target",
        "hi <- 0.05; ok <- TRUE; while (fm(hi) < 0) { if (hi >= limit) { ok <- FALSE; break }; hi <- min(limit, hi * 2) }",
        "mde <- if (ok) sgn * uniroot(fm, c(1e-9, hi), tol = 1e-13)$root else NA_real_",
        "if (is.na(mde)) cat(\"MDE at n =\", N, \": not available (no effect within the valid range reaches the target)\\n\") else",
        "  cat(\"MDE at n =\", paste0(N, \":\"), num(mde), \"\\n\")",
        "if (!is.na(mde)) cat(\"MDE power:\", num(power_at(N, mde)), \"\\n\")",
    ]


def _r_selfcheck(spec: DesignSpec, rep: dict[str, Any]) -> list[str]:
    """R lines comparing the script's values with the ones StatExplore displayed (integers exactly; probabilities and
    the MDE to 1e-6 relative: R's pt() / pf() series and SciPy's Boost implementations are different algorithms)."""
    ss = rep["sample_size"]
    c = ss["counts"]
    r = lambda v: "NA" if v is None or (isinstance(v, float) and math.isnan(v)) else repr(float(v))  # noqa: E731
    L = ["# ---- self-check: the values StatExplore displayed for this specification ----",
         "check <- function(what, got, want, tol) cat(sprintf(\"check %s: %s (R %s, StatExplore %s)\\n\", what,",
         "  if (identical(is.na(got), is.na(want)) && (is.na(want) || abs(got - want) <= tol * max(1, abs(want)))) \"OK\" "
         "else \"MISMATCH\", num(got), num(want)))",
         f"check(\"minimal n\", n, {ss['min_n']}, 0)",
         f"check(\"power at minimal n\", power_at(n), {r(ss['power_at_min'])}, 1e-6)",
         f"check(\"power at previous n\", if (n - step >= start) power_at(n - step) else NA_real_, {r(ss['power_previous'])}, 1e-6)",
         f"check(\"n2\", cn[[\"n2\"]], {c['n2']}, 0); check(\"recruited\", cn[[\"recruited\"]], {c['recruited']}, 0)"]
    if ss.get("cluster"):
        L.append(f"check(\"clusters\", clusters_at(n), {ss['cluster']['clusters']}, 0)")
    pn = rep.get("power_at_n")
    if pn:
        L += [f"check(\"power at planned n\", power_at(N), {r(pn['power'])}, 1e-6)",
              f"check(\"planned recruited\", cp[[\"recruited\"]], {pn['counts']['recruited']}, 0)"]
        if pn.get("cluster"):
            L.append(f"check(\"planned clusters\", clusters_at(N), {pn['cluster']['clusters']}, 0)")
    m = rep.get("mde")
    if m:
        L.append(f"check(\"MDE\", mde, {r(m.get('effect'))}, 1e-6)" + ("" if "effect" in m else
                 f"  # StatExplore: not available ({str(m.get('unavailable', '')).replace(chr(10), ' ')})"))
    if rep.get("curve"):
        L.append(f"check(\"curve (largest difference)\", max(abs(curve_power - c({', '.join(r(p) for _, p in rep['curve'])}))), 0, 1e-6)")
    return L
