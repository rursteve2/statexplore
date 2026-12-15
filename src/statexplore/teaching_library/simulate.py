"""Teaching Studio 2.0 interactive simulations SIM01-SIM11 (T05, spec 04 section 3).

Offline, seeded, bounded and cancellable educational simulations with numpy (shipped). Every run:

- validates its controls BEFORE computing (finite numbers, integer counts in range, SD > 0, |correlation| < 1,
  positive-definite implied covariance, total work within ``MAX_DRAWS``) and refuses with ``SimError`` naming the
  control (never a silent clamp);
- uses ``numpy.random.Generator(PCG64(seed))`` and records the seed, bit generator, numpy version, every parameter,
  the number of replications completed and any non-finite / failed replications;
- distinguishes ONE simulated sample, the repeated-sampling (Monte Carlo) quantities with their Monte Carlo standard
  errors, and the analytic / known reference;
- checks a cancel callback between chunks of replications (``SimCancelled``; nothing partial is returned as complete);
- returns a deterministic plot payload (layers in data coordinates) and a text alternative.

These are teaching demonstrations, not a model-fitting or power feature: a simulation illustrates a property under a
stated data-generating process and never establishes a universal theorem or a clinical finding.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Callable

import numpy as np
from scipy import stats

from ..core import numfmt

MAX_DRAWS = 6_000_000          # total random numbers per run (bounded work)
MAX_REPS = 20_000
CHUNK = 250                    # replications between cancel checks


class SimError(ValueError):
    """Invalid simulation controls (refused before any computation)."""


class SimCancelled(RuntimeError):
    """The user cancelled the simulation; no result is produced."""


@dataclass(frozen=True)
class Control:
    key: str
    label: str
    kind: str                       # "int" | "float" | "choice" | "bool"
    default: Any
    lo: float | None = None
    hi: float | None = None
    choices: tuple[tuple[str, str], ...] = ()
    help: str = ""
    open_lo: bool = False           # lo excluded (e.g. SD > 0)
    open_hi: bool = False


@dataclass(frozen=True)
class SimSpec:
    sim_id: str
    title: str
    concepts: str
    controls: tuple[Control, ...]
    assumptions: str
    illustrative_note: str


@dataclass
class SimResult:
    sim_id: str
    params: dict[str, Any]
    seed: int
    rng: str
    reps_requested: int
    reps_completed: int
    failures: int
    failure_notes: list[str]
    one_sample: dict[str, Any]
    empirical: dict[str, dict[str, float]]          # name -> {"estimate", "mc_se", ("lo", "hi")}
    reference: dict[str, dict[str, Any]]            # name -> {"value", "kind": "analytic"|"known truth"|"nominal"}
    payload: dict[str, Any]
    notes: list[str] = field(default_factory=list)
    labels: dict[str, str] = field(default_factory=dict)    # display label per one_sample / empirical key (optional)

    def record(self) -> dict[str, Any]:
        """Everything needed to replay and audit the run (parameters, seed, RNG, counts, failures)."""
        return {"sim_id": self.sim_id, "params": dict(self.params), "seed": self.seed, "rng": self.rng,
                "reps_requested": self.reps_requested, "reps_completed": self.reps_completed,
                "failures": self.failures, "failure_notes": list(self.failure_notes)}


def _c(key, label, kind, default, lo=None, hi=None, choices=(), help="", open_lo=False, open_hi=False) -> Control:
    return Control(key, label, kind, default, lo, hi, tuple(choices), help, open_lo, open_hi)


_REPS = _c("reps", "Repeated samples (replications)", "int", 2000, 100, MAX_REPS)
_POP = (("normal", "Normal"), ("uniform", "Uniform(0, 1)"), ("exponential", "Exponential (rate 1, skewed)"),
        ("lognormal", "Log-normal (0, 1), strongly skewed"), ("t3", "t with 3 df (heavy tails, finite variance)"),
        ("cauchy", "Cauchy (no finite mean or variance)"))

CATALOG: dict[str, SimSpec] = {
    "SIM01": SimSpec("SIM01", "Sampling distributions, central limit theorem and standard error",
                     "the distribution of the sample mean across repeated samples; SE = sigma / sqrt(n)",
                     (_c("population", "Population", "choice", "exponential", choices=_POP),
                      _c("n", "Sample size n", "int", 10, 1, 2000), _REPS),
                     "Independent draws from the chosen population; the population mean and SD are known exactly.",
                     "Shows a property of the sample mean for this population; for a population without finite "
                     "variance (Cauchy) the sample mean does not settle down and there is no standard error."),
    "SIM02": SimSpec("SIM02", "Confidence interval coverage",
                     "how often t intervals computed by the same method contain the fixed true mean",
                     (_c("population", "Population", "choice", "normal", choices=_POP[:3]),
                      _c("n", "Sample size n", "int", 15, 2, 2000), _c("sd", "Population SD (normal only)", "float",
                                                                         1.0, 0, 1e6, open_lo=True),
                      _c("conf", "Confidence level", "float", 0.95, 0.5, 0.999), _REPS),
                     "Independent draws; the t interval is exact for normal data and approximate otherwise.",
                     "Coverage is a property of the method over repeated samples, not the probability that one "
                     "computed interval contains the parameter."),
    "SIM03": SimSpec("SIM03", "Hypothesis tests, Type I / II errors and power",
                     "rejection rates of a two-sample t-test when H0 is true and when it is false",
                     (_c("n", "n per group", "int", 20, 2, 2000), _c("delta", "True mean difference", "float", 0.5,
                                                                     -1e6, 1e6),
                      _c("sd", "Common SD", "float", 1.0, 0, 1e6, open_lo=True),
                      _c("alpha", "Significance level alpha", "float", 0.05, 0.0001, 0.5),
                      _c("sides", "Alternative", "choice", "two", choices=(("two", "two-sided"),
                                                                          ("greater", "one-sided (greater)"))),
                      _REPS),
                     "Two independent normal groups with equal SD; pooled (Student) t-test.",
                     "The analytic power of the matching pooled t-test is the reference; the simulated rate has "
                     "Monte Carlo error."),
    "SIM04": SimSpec("SIM04", "Correlation and regression",
                     "slope, interval and correlation of a simple linear regression; association is not causation",
                     (_c("n", "Sample size n", "int", 40, 3, 5000), _c("slope", "True slope", "float", 0.5, -1e3, 1e3),
                      _c("noise", "Residual SD", "float", 1.0, 0, 1e6, open_lo=True),
                      _c("x_range", "Range of x (equally spaced from 0)", "float", 10.0, 0, 1e6, open_lo=True),
                      _c("curvature", "Quadratic term (0 = straight line)", "float", 0.0, -1e3, 1e3),
                      _c("leverage", "Add one high-leverage outlier", "bool", False), _REPS),
                     "Fixed x design; y = 1 + slope x + curvature (x - mean x)^2 + normal noise.",
                     "With curvature the straight-line slope is a summary of a misspecified model; a leverage point "
                     "can move the slope and r strongly."),
    "SIM05": SimSpec("SIM05", "Confounding",
                     "a common cause Z of X and Y makes the unadjusted X-Y slope differ from the X effect",
                     (_c("n", "Sample size n", "int", 200, 5, 20000), _c("effect", "True effect of X on Y", "float",
                                                                         0.0, -100, 100),
                      _c("z_to_x", "Effect of Z on X", "float", 1.0, -100, 100),
                      _c("z_to_y", "Effect of Z on Y", "float", 1.0, -100, 100), _REPS),
                     "Known synthetic DGP: Z ~ N(0,1); X = a Z + e_x; Y = b X + c Z + e_y; unit-variance errors.",
                     "Adjusting for Z recovers b only because Z is the only common cause here and is measured "
                     "without error; real data never guarantee that."),
    "SIM06": SimSpec("SIM06", "Moderation and interaction",
                     "how an interaction term changes the slope of X across moderator levels",
                     (_c("n", "Sample size n", "int", 200, 8, 20000), _c("slope", "Slope of X when M = 0", "float",
                                                                         0.5, -100, 100),
                      _c("interaction", "Interaction (slope change per unit M)", "float", 0.5, -100, 100),
                      _c("moderator", "Moderator", "choice", "binary", choices=(("binary", "binary 0 / 1"),
                                                                               ("continuous", "continuous N(0,1)"))),
                      _c("noise", "Residual SD", "float", 1.0, 0, 1e6, open_lo=True), _REPS),
                     "Y = 1 + b1 X + 0.3 M + b3 X M + e with X ~ N(0,1); the coding of M (0 / 1 or centred) "
                     "defines what b1 means.",
                     "Conditional slopes b1 + b3 m are on the outcome scale of this linear model."),
    "SIM07": SimSpec("SIM07", "Mediation",
                     "the indirect effect a x b of X on Y through M, its sampling variability and its assumptions",
                     (_c("n", "Sample size n", "int", 100, 10, 20000), _c("a", "Path a (X -> M)", "float", 0.4, -10, 10),
                      _c("b", "Path b (M -> Y)", "float", 0.4, -10, 10),
                      _c("c_direct", "Direct effect c'", "float", 0.2, -10, 10),
                      _c("confounder", "Unmeasured M-Y confounder strength", "float", 0.0, -10, 10), _REPS),
                     "X randomised N(0,1); M = a X + u U + e_m; Y = c' X + b M + u U + e_y with U unmeasured.",
                     "A product estimate a_hat x b_hat recovers a x b only without M-Y confounding; a nonzero "
                     "estimate is not proof of a causal mechanism."),
    "SIM08": SimSpec("SIM08", "Clustering and repeated data",
                     "why analysing clustered or paired observations as independent misstates uncertainty",
                     (_c("mode", "Design", "choice", "cluster", choices=(("cluster", "cluster-randomised (ICC)"),
                                                                        ("prepost", "pre / post on the same people"))),
                      _c("clusters", "Clusters per arm (cluster design)", "int", 10, 2, 500),
                      _c("m", "People per cluster (cluster design)", "int", 20, 1, 500),
                      _c("icc", "Intraclass correlation (cluster design)", "float", 0.05, 0, 0.99),
                      _c("n", "People (pre / post design)", "int", 30, 3, 5000),
                      _c("rho", "Pre-post correlation (pre / post design)", "float", 0.6, -0.99, 0.99),
                      _c("effect", "True effect (in SD units)", "float", 0.0, -100, 100),
                      _c("alpha", "alpha", "float", 0.05, 0.0001, 0.5), _REPS),
                     "Normal outcomes; cluster design: treatment assigned to whole clusters; pre / post: one "
                     "bivariate normal pair per person.",
                     "The valid analysis respects the unit of randomisation / pairing (cluster means, paired "
                     "differences); the naive one treats every row as independent (pseudoreplication)."),
    "SIM09": SimSpec("SIM09", "Multiple comparisons",
                     "familywise error rate, false discovery rate and power with and without adjustment",
                     (_c("m", "Number of hypotheses", "int", 20, 1, 500), _c("m0", "True null hypotheses", "int", 10,
                                                                             0, 500),
                      _c("effect", "z-shift of false nulls", "float", 3.0, -50, 50),
                      _c("rho", "Equicorrelation of test statistics", "float", 0.0, 0, 0.99),
                      _c("alpha", "alpha", "float", 0.05, 0.0001, 0.5), _REPS),
                     "One-sided z tests; nulls N(0,1), alternatives shifted; equicorrelated statistics.",
                     "The family is the declared set of m hypotheses; adjusting a different family changes the error "
                     "rate that is controlled."),
    "SIM10": SimSpec("SIM10", "Missingness, multiple imputation and sensitivity",
                     "complete-case analysis vs multiple imputation under MCAR, MAR and MNAR; delta adjustment",
                     (_c("n", "Sample size n", "int", 200, 20, 5000), _c("rho", "Correlation of X and Y", "float", 0.6,
                                                                         -0.95, 0.95),
                      _c("mechanism", "Missingness mechanism of Y", "choice", "MAR",
                         choices=(("MCAR", "MCAR"), ("MAR", "MAR (depends on observed X)"),
                                  ("MNAR", "MNAR (depends on Y itself)"))),
                      _c("strength", "Strength of dependence (log-odds per SD)", "float", 1.5, -5, 5),
                      _c("frac", "Target fraction of Y missing", "float", 0.3, 0.05, 0.8),
                      _c("m", "Imputations m", "int", 20, 2, 100), _c("delta", "MNAR sensitivity shift delta (Y units)",
                                                                      "float", 0.0, -10, 10),
                      _c("reps", "Repeated samples (replications)", "int", 300, 50, 2000)),
                     "(X, Y) bivariate normal, mean 0, SD 1; X complete; Y missing by the chosen mechanism. MI: "
                     "proper Bayesian normal linear regression imputation of Y given X (the 'norm' method; exact "
                     "posterior draws, no iterations needed for one incomplete variable) and Rubin's rules.",
                     "The true mean of Y (0) is known only because this is a simulation. Observed data cannot tell "
                     "MAR from MNAR; delta is an assumption explored, not an estimate."),
    "SIM11": SimSpec("SIM11", "Equivalence (TOST) vs a non-significant test",
                     "TOST with prespecified margins vs the mistaken 'non-significant means equivalent'",
                     (_c("n", "n per group", "int", 30, 2, 5000), _c("delta", "True mean difference", "float", 0.0,
                                                                     -100, 100),
                      _c("sd", "Common SD", "float", 1.0, 0, 1e6, open_lo=True),
                      _c("margin", "Equivalence margin (+/-)", "float", 0.5, 0, 1e6, open_lo=True),
                      # SX150-AUD-016: alpha = 0.5 would make the 1 - 2 alpha interval a 0% interval of zero width
                      # (a degenerate TOST): refused explicitly, never run
                      _c("alpha", "alpha (each one-sided test)", "float", 0.05, 0.0001, 0.5, open_hi=True,
                         help="Each one-sided test at alpha; the matching interval is 100(1 - 2 alpha)% "
                              "(90% for 0.05). alpha must be below 0.5 (at 0.5 the interval has level 0%)."),
                      _REPS),
                     "Two independent normal groups with equal SD; pooled t; TOST rejects when the 100(1 - 2 alpha)% "
                     "interval lies within (-margin, margin). The ordinary comparison is the usual two-sided pooled t "
                     "test at a FIXED 0.05 (the common mistaken practice), whatever the TOST alpha. Noninferiority (a "
                     "single one-sided test against one margin) is not simulated here; it is taught in the "
                     "noninferiority lesson and the Research Design page.",
                     "Equivalence is a conclusion about a prespecified margin, never about a nonsignificant test."),
}


# ---- validation -----------------------------------------------------------------------------------------------------

def validate(sim_id: str, params: dict[str, Any] | None) -> dict[str, Any]:
    """Validated parameters (defaults filled in). Any invalid control raises SimError naming it."""
    spec = CATALOG.get(sim_id)
    if spec is None:
        raise SimError(f"unknown simulation {sim_id!r}")
    params = dict(params or {})
    unknown = set(params) - {c.key for c in spec.controls}
    if unknown:
        raise SimError(f"{sim_id}: unknown control(s) {sorted(unknown)}")
    out: dict[str, Any] = {}
    for c in spec.controls:
        v = params.get(c.key, c.default)
        if c.kind == "choice":
            if v not in [k for k, _ in c.choices]:
                raise SimError(f"{c.label}: {v!r} is not one of {[k for k, _ in c.choices]}")
        elif c.kind == "bool":
            if not isinstance(v, bool):
                raise SimError(f"{c.label}: must be true or false")
        else:
            if isinstance(v, bool) or not isinstance(v, (int, float, np.integer, np.floating)):
                raise SimError(f"{c.label}: must be a number (got {v!r})")
            fv = float(v)
            if not math.isfinite(fv):
                raise SimError(f"{c.label}: must be a finite number (got {v!r})")
            if c.kind == "int":
                if fv != int(fv):
                    raise SimError(f"{c.label}: must be a whole number (got {v!r})")
                v = int(fv)
            else:
                v = fv
            if c.lo is not None and (fv < c.lo or (c.open_lo and fv == c.lo)):
                raise SimError(f"{c.label}: must be {'>' if c.open_lo else '>='} {c.lo:g} (got {v!r})")
            if c.hi is not None and (fv > c.hi or (c.open_hi and fv == c.hi)):
                raise SimError(f"{c.label}: must be {'<' if c.open_hi else '<='} {c.hi:g} (got {v!r})")
        out[c.key] = v
    _cross_checks(sim_id, out)
    if _draws(sim_id, out) > MAX_DRAWS:
        raise SimError(f"{sim_id}: this setting needs about {_draws(sim_id, out):,} random draws, more than the "
                       f"teaching budget of {MAX_DRAWS:,}; lower the sample size or the number of replications")
    return out


def _cross_checks(sim_id: str, p: dict[str, Any]) -> None:
    if sim_id in _EXTRA_CHECKS:           # v1.6.0: simulations kept in their own modules (sim_reliability, ...)
        _EXTRA_CHECKS[sim_id](p)
    if sim_id == "SIM09" and p["m0"] > p["m"]:
        raise SimError("True null hypotheses: cannot exceed the number of hypotheses")
    if sim_id == "SIM08" and p["mode"] == "cluster" and p["m"] < 2 and p["icc"] > 0:
        pass  # one person per cluster: the ICC has no effect, valid
    if sim_id == "SIM07":
        # implied covariance of (X, M, Y) must be positive definite (errors have unit variance, so it always is for
        # finite paths; checked explicitly to refuse numerically degenerate inputs)
        cov = _sim07_cov(p)
        if not np.all(np.isfinite(cov)) or np.linalg.eigvalsh(cov).min() <= 1e-12:
            raise SimError("Mediation paths: the implied covariance of X, M and Y is not positive definite")


def _draws(sim_id: str, p: dict[str, Any]) -> int:
    if sim_id in _EXTRA_DRAWS:
        return _EXTRA_DRAWS[sim_id](p)
    reps = p["reps"]
    if sim_id == "SIM08":
        per = 2 * p["clusters"] * (p["m"] + 1) if p["mode"] == "cluster" else 2 * p["n"]
        return reps * per
    if sim_id == "SIM09":
        return reps * (p["m"] + 1)
    if sim_id == "SIM10":
        return reps * (p["n"] * (3 + p["m"]) + 3 * p["m"])
    n = p.get("n", 1)
    k = {"SIM03": 4, "SIM05": 3, "SIM06": 3, "SIM07": 4, "SIM11": 2}.get(sim_id, 1)
    return reps * n * k


# ---- running --------------------------------------------------------------------------------------------------------

def rng_label() -> str:
    return f"numpy {np.__version__} Generator(PCG64)"


def _check_seed(seed: Any) -> int:
    if isinstance(seed, bool) or not isinstance(seed, (int, np.integer)) or not 0 <= int(seed) < 2 ** 63:
        raise SimError(f"seed must be a whole number between 0 and 2^63 - 1 (got {seed!r})")
    return int(seed)


def run(sim_id: str, params: dict[str, Any] | None = None, seed: int = 20261211,
        cancel: Callable[[], bool] | None = None, progress: Callable[[int, int], None] | None = None) -> SimResult:
    """Run one simulation. Deterministic for (sim_id, validated params, seed, numpy version)."""
    p = validate(sim_id, params)
    seed = _check_seed(seed)
    rng = np.random.Generator(np.random.PCG64(seed))
    fn = _RUNNERS[sim_id]
    ctl = _Ctl(p["reps"], cancel, progress)
    res = fn(p, rng, ctl)
    res.sim_id, res.params, res.seed, res.rng = sim_id, p, seed, rng_label()
    res.reps_requested = p["reps"]
    res.notes = [CATALOG[sim_id].assumptions, CATALOG[sim_id].illustrative_note] + res.notes
    return res


class _Ctl:
    def __init__(self, reps: int, cancel, progress):
        self.reps, self.cancel, self.progress = reps, cancel, progress

    def chunks(self):
        done = 0
        while done < self.reps:
            if self.cancel is not None and self.cancel():
                raise SimCancelled(f"cancelled after {done} of {self.reps} replications; no result is shown")
            k = min(CHUNK, self.reps - done)
            yield k
            done += k
            if self.progress is not None:
                self.progress(done, self.reps)


def _blank() -> SimResult:
    return SimResult("", {}, 0, "", 0, 0, 0, [], {}, {}, {}, {})


def _mean_q(x: np.ndarray) -> dict[str, float]:
    x = np.asarray(x, float)
    return {"estimate": float(x.mean()), "mc_se": float(x.std(ddof=1) / math.sqrt(len(x)))}


def _prop_q(hits: np.ndarray) -> dict[str, float]:
    k, n = int(np.sum(hits)), len(hits)
    ph = k / n
    lo, hi = stats.beta.ppf(0.025, k, n - k + 1) if k > 0 else 0.0, stats.beta.ppf(0.975, k + 1, n - k) if k < n else 1.0
    return {"estimate": ph, "mc_se": math.sqrt(ph * (1 - ph) / n), "lo": float(lo), "hi": float(hi), "count": k,
            "reps": n}


def _hist(values: np.ndarray, bins: int = 40, label: str = "") -> dict[str, Any]:
    v = np.asarray(values, float)
    v = v[np.isfinite(v)]
    counts, edges = np.histogram(v, bins=bins)
    return {"kind": "hist", "label": label, "edges": edges.tolist(), "counts": counts.tolist()}


def _vline(x: float, label: str, role: str = "reference") -> dict[str, Any]:
    return {"kind": "vline", "x": float(x), "label": label, "role": role}


def _payload(title: str, xlab: str, layers: list[dict[str, Any]], alt: str) -> dict[str, Any]:
    return {"schema": "sx-teach-sim-payload/1", "title": title, "xlab": xlab, "layers": layers, "alt_text": alt}


def _draw_pop(rng, pop: str, size, mu=0.0, sd=1.0) -> np.ndarray:
    if pop == "normal":
        return rng.normal(mu, sd, size)
    if pop == "uniform":
        return rng.uniform(0.0, 1.0, size)
    if pop == "exponential":
        return rng.exponential(1.0, size)
    if pop == "lognormal":
        return rng.lognormal(0.0, 1.0, size)
    if pop == "t3":
        return rng.standard_t(3, size)
    if pop == "cauchy":
        return rng.standard_cauchy(size)
    raise SimError(f"unknown population {pop!r}")


POP_MOMENTS = {"normal": (0.0, 1.0), "uniform": (0.5, math.sqrt(1 / 12)), "exponential": (1.0, 1.0),
               "lognormal": (math.exp(0.5), math.sqrt((math.e - 1) * math.e)), "t3": (0.0, math.sqrt(3.0)),
               "cauchy": (math.nan, math.nan)}


# ---- SIM01 ----------------------------------------------------------------------------------------------------------

def _sim01(p, rng, ctl) -> SimResult:
    n, pop = p["n"], p["population"]
    one = _draw_pop(rng, pop, n)
    means = np.concatenate([_draw_pop(rng, pop, (k, n)).mean(axis=1) for k in ctl.chunks()])
    r = _blank()
    r.reps_completed = len(means)
    r.one_sample = {"n": n, "mean": float(one.mean()), "sd": float(one.std(ddof=1)) if n > 1 else math.nan,
                    "se_estimate": float(one.std(ddof=1) / math.sqrt(n)) if n > 1 else math.nan}
    mu, sigma = POP_MOMENTS[pop]
    r.empirical = {"mean_of_means": _mean_q(means)}
    sd_means = float(means.std(ddof=1))
    r.empirical["sd_of_means"] = {"estimate": sd_means, "mc_se": sd_means / math.sqrt(2 * (len(means) - 1))}
    if pop == "cauchy":
        r.reference = {"population_mean": {"value": None, "kind": "undefined (no finite mean)"},
                       "theoretical_se": {"value": None, "kind": "undefined (no finite variance)"}}
        r.notes.append("Cauchy: the mean of n draws has the same Cauchy distribution as one draw; averaging does not "
                       "reduce spread, so the 'standard error' and its Monte Carlo SE are meaningless here.")
    else:
        r.reference = {"population_mean": {"value": mu, "kind": "analytic"},
                       "theoretical_se": {"value": sigma / math.sqrt(n), "kind": "analytic (sigma / sqrt(n))"}}
        r.notes.append("The Monte Carlo SE of the SD of the means uses the normal-theory approximation "
                       "sd / sqrt(2 (R - 1)); for skewed populations at small n it is only indicative.")
    lay = [_hist(means, label="sample means")]
    if pop != "cauchy":
        lay.append(_vline(mu, "population mean"))
    r.payload = _payload(f"Means of {len(means):,} samples of n = {n}", "sample mean", lay,
                         f"Histogram of {len(means):,} simulated sample means (n = {n}, {pop} population).")
    return r


# ---- SIM02 ----------------------------------------------------------------------------------------------------------

def _sim02(p, rng, ctl) -> SimResult:
    n, pop, conf = p["n"], p["population"], p["conf"]
    sd = p["sd"] if pop == "normal" else POP_MOMENTS[pop][1]
    mu = 0.0 if pop == "normal" else POP_MOMENTS[pop][0]
    q = stats.t.ppf(1 - (1 - conf) / 2, n - 1)
    lows, highs = [], []
    for k in ctl.chunks():
        x = _draw_pop(rng, pop, (k, n), 0.0, sd)
        m, s = x.mean(axis=1), x.std(axis=1, ddof=1)
        lows.append(m - q * s / math.sqrt(n))
        highs.append(m + q * s / math.sqrt(n))
    lo, hi = np.concatenate(lows), np.concatenate(highs)
    cover = (lo <= mu) & (mu <= hi)
    r = _blank()
    r.reps_completed = len(lo)
    r.one_sample = {"lower": float(lo[0]), "upper": float(hi[0]), "covers": bool(cover[0])}
    r.empirical = {"coverage": _prop_q(cover), "mean_width": _mean_q(hi - lo)}
    r.reference = {"nominal_coverage": {"value": conf, "kind": "nominal (exact for normal data)" if pop == "normal"
                                        else "nominal (approximate for this population)"},
                   "true_mean": {"value": mu, "kind": "known truth (simulation only)"}}
    show = min(60, len(lo))
    r.payload = _payload(f"First {show} of {len(lo):,} {conf:.0%} intervals", "interval",
                         [{"kind": "intervals", "lo": lo[:show].tolist(), "hi": hi[:show].tolist(),
                           "covers": cover[:show].tolist()}, _vline(mu, "true mean")],
                         f"{int(cover.sum())} of {len(lo)} intervals contain the true mean {mu:g}.")
    return r


# ---- SIM03 ----------------------------------------------------------------------------------------------------------

def t_two_sample(x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, int]:
    """Pooled two-sample t statistics row-wise (x, y: reps x n)."""
    n1, n2 = x.shape[1], y.shape[1]
    sp2 = ((n1 - 1) * x.var(axis=1, ddof=1) + (n2 - 1) * y.var(axis=1, ddof=1)) / (n1 + n2 - 2)
    t = (y.mean(axis=1) - x.mean(axis=1)) / np.sqrt(sp2 * (1 / n1 + 1 / n2))
    return t, n1 + n2 - 2


def analytic_power_t2(n: int, delta: float, sd: float, alpha: float, sides: str) -> float:
    """Exact power of the pooled two-sample t-test (noncentral t), as R's power.t.test(strict = TRUE)."""
    df = 2 * n - 2
    ncp = delta / (sd * math.sqrt(2 / n))
    if sides == "two":
        qc = stats.t.ppf(1 - alpha / 2, df)
        return float(stats.nct.sf(qc, df, ncp) + stats.nct.cdf(-qc, df, ncp))
    qc = stats.t.ppf(1 - alpha, df)
    return float(stats.nct.sf(qc, df, ncp))


def _sim03(p, rng, ctl) -> SimResult:
    n, d, sd, alpha, sides = p["n"], p["delta"], p["sd"], p["alpha"], p["sides"]
    t0s, t1s = [], []
    for k in ctl.chunks():
        t0, df = t_two_sample(rng.normal(0, sd, (k, n)), rng.normal(0, sd, (k, n)))
        t1, _ = t_two_sample(rng.normal(0, sd, (k, n)), rng.normal(d, sd, (k, n)))
        t0s.append(t0)
        t1s.append(t1)
    t0, t1 = np.concatenate(t0s), np.concatenate(t1s)
    df = 2 * n - 2
    qc = stats.t.ppf(1 - alpha / 2, df) if sides == "two" else stats.t.ppf(1 - alpha, df)
    rej = (lambda t: np.abs(t) >= qc) if sides == "two" else (lambda t: t >= qc)
    r = _blank()
    r.reps_completed = len(t0)
    r.one_sample = {"t_under_H1": float(t1[0]), "rejected": bool(rej(t1[:1])[0]), "df": df}
    r.empirical = {"type_I_error": _prop_q(rej(t0)), "power": _prop_q(rej(t1))}
    r.reference = {"alpha": {"value": alpha, "kind": "nominal (exact under the model)"},
                   "power": {"value": analytic_power_t2(n, d, sd, alpha, sides),
                             "kind": "analytic (noncentral t)"}}
    lay = [_hist(t0, label="t when H0 is true"), _hist(t1, label="t when the difference is delta"),
           _vline(qc, "critical value", "critical")] + ([_vline(-qc, "critical value", "critical")]
                                                         if sides == "two" else [])
    r.payload = _payload("Null and alternative distributions of t", "t statistic", lay,
                         f"Rejection rate {rej(t0).mean():.3f} when H0 is true and {rej(t1).mean():.3f} when the "
                         f"true difference is {d:g}.")
    return r


# ---- SIM04 ----------------------------------------------------------------------------------------------------------

def sim04_x(p) -> np.ndarray:
    x = np.linspace(0.0, p["x_range"], p["n"])
    return x


def ols(x: np.ndarray, y: np.ndarray) -> dict[str, float]:
    n = len(x)
    xm = x.mean()
    sxx = float(((x - xm) ** 2).sum())
    b = float(((x - xm) * (y - y.mean())).sum() / sxx)
    a = float(y.mean() - b * xm)
    res = y - a - b * x
    s2 = float((res ** 2).sum() / (n - 2))
    se = math.sqrt(s2 / sxx)
    q = stats.t.ppf(0.975, n - 2)
    r = float(np.corrcoef(x, y)[0, 1])
    return {"intercept": a, "slope": b, "se": se, "ci_low": b - q * se, "ci_high": b + q * se, "r": r,
            "df": n - 2}


def _sim04_y(p, rng, x, k):
    xm = x.mean()
    mu = 1.0 + p["slope"] * x + p["curvature"] * (x - xm) ** 2
    return mu + rng.normal(0, p["noise"], (k, len(x)))


def _sim04(p, rng, ctl) -> SimResult:
    x = sim04_x(p)
    if p["leverage"]:
        x = np.append(x, p["x_range"] * 3.0)
    y1 = _sim04_y(p, rng, x, 1)[0]
    if p["leverage"]:
        y1[-1] = 1.0 + p["slope"] * x[-1] - 5 * p["noise"] * max(1.0, abs(p["slope"]) * p["x_range"])
    one = ols(x, y1)
    slopes = []
    for k in ctl.chunks():
        y = _sim04_y(p, rng, x, k)
        if p["leverage"]:
            y[:, -1] = 1.0 + p["slope"] * x[-1] - 5 * p["noise"] * max(1.0, abs(p["slope"]) * p["x_range"])
        xm = x.mean()
        slopes.append(((x - xm) * (y - y.mean(axis=1, keepdims=True))).sum(axis=1) / ((x - xm) ** 2).sum())
    s = np.concatenate(slopes)
    r = _blank()
    r.reps_completed = len(s)
    r.one_sample = dict(one, n=len(x), x=x.tolist(), y=y1.tolist())
    sxx = float(((x - x.mean()) ** 2).sum())
    r.empirical = {"mean_slope": _mean_q(s), "sd_slope": {"estimate": float(s.std(ddof=1)),
                                                          "mc_se": float(s.std(ddof=1)) / math.sqrt(2 * (len(s) - 1))}}
    r.reference = {"true_slope": {"value": p["slope"], "kind": "known truth (linear part of the DGP)"},
                   "theoretical_se": {"value": p["noise"] / math.sqrt(sxx),
                                      "kind": "analytic sigma / sqrt(Sxx) (fixed x, correct linear model)"}}
    if p["curvature"] != 0 or p["leverage"]:
        r.notes.append("The DGP is not a straight line with normal errors (curvature or a planted outlier): the slope "
                       "summarises a misspecified model and the analytic SE no longer describes it.")
    r.notes.append("A slope or correlation describes association in these data; it is not evidence that x causes y.")
    r.payload = _payload("One simulated sample with its least-squares line", "x",
                         [{"kind": "points", "x": x.tolist(), "y": y1.tolist()},
                          {"kind": "abline", "intercept": one["intercept"], "slope": one["slope"], "label": "OLS fit"}],
                         f"Scatter of {len(x)} points; fitted slope {one['slope']:.3f} (95% CI {one['ci_low']:.3f} to "
                         f"{one['ci_high']:.3f}), r = {one['r']:.3f}.")
    return r


# ---- SIM05 ----------------------------------------------------------------------------------------------------------

def sim05_marginal_slope(b: float, a: float, c: float) -> float:
    """Population slope of Y on X alone: b + c a / (a^2 + 1) (unit error variances)."""
    return b + c * a / (a * a + 1.0)


def _reg2(x, z, y):
    """Row-wise OLS slopes of y on x alone and on (x, z)."""
    xc = x - x.mean(axis=1, keepdims=True)
    zc = z - z.mean(axis=1, keepdims=True)
    yc = y - y.mean(axis=1, keepdims=True)
    sxx, szz, sxz = (xc * xc).sum(1), (zc * zc).sum(1), (xc * zc).sum(1)
    sxy, szy = (xc * yc).sum(1), (zc * yc).sum(1)
    marg = sxy / sxx
    det = sxx * szz - sxz * sxz
    adj = (szz * sxy - sxz * szy) / det
    return marg, adj


def _sim05(p, rng, ctl) -> SimResult:
    n, b, a, c = p["n"], p["effect"], p["z_to_x"], p["z_to_y"]
    ms, ads = [], []
    for k in ctl.chunks():
        z = rng.normal(size=(k, n))
        x = a * z + rng.normal(size=(k, n))
        y = b * x + c * z + rng.normal(size=(k, n))
        m, ad = _reg2(x, z, y)
        ms.append(m)
        ads.append(ad)
    m, ad = np.concatenate(ms), np.concatenate(ads)
    r = _blank()
    r.reps_completed = len(m)
    r.one_sample = {"unadjusted_slope": float(m[0]), "adjusted_slope": float(ad[0])}
    r.empirical = {"unadjusted_slope": _mean_q(m), "adjusted_slope": _mean_q(ad)}
    r.reference = {"effect_of_x": {"value": b, "kind": "known truth (simulation only)"},
                   "unadjusted_slope": {"value": sim05_marginal_slope(b, a, c),
                                        "kind": "analytic b + c a / (a^2 + 1)"}}
    r.notes.append("Adjustment helps here because the DGP is known; in real data the causal structure is an "
                   "assumption, and adjusting for a mediator or collider can create bias instead.")
    r.payload = _payload("Unadjusted vs adjusted slope across samples", "slope of X",
                         [_hist(m, label="unadjusted (Y ~ X)"), _hist(ad, label="adjusted (Y ~ X + Z)"),
                          _vline(b, "true effect of X")],
                         f"Mean unadjusted slope {m.mean():.3f}; mean adjusted slope {ad.mean():.3f}; true effect {b:g}.")
    return r


# ---- SIM06 ----------------------------------------------------------------------------------------------------------

def ols_matrix(X: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray, int]:
    """Coefficients and covariance of OLS (single sample)."""
    n, k = X.shape
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    res = y - X @ beta
    s2 = float(res @ res) / (n - k)
    cov = s2 * np.linalg.inv(X.T @ X)
    return beta, cov, n - k


def _sim06_data(p, rng, k):
    n = p["n"]
    x = rng.normal(size=(k, n))
    m = (rng.integers(0, 2, size=(k, n)).astype(float) if p["moderator"] == "binary" else rng.normal(size=(k, n)))
    y = 1.0 + p["slope"] * x + 0.3 * m + p["interaction"] * x * m + rng.normal(0, p["noise"], (k, n))
    return x, m, y


def _sim06(p, rng, ctl) -> SimResult:
    x1, m1, y1 = _sim06_data(p, rng, 1)
    X = np.column_stack([np.ones(p["n"]), x1[0], m1[0], x1[0] * m1[0]])
    beta, cov, df = ols_matrix(X, y1[0])
    levels = (0.0, 1.0) if p["moderator"] == "binary" else (-1.0, 0.0, 1.0)
    q = stats.t.ppf(0.975, df)
    slopes1 = {}
    for lv in levels:
        g = np.array([0, 1, 0, lv])
        est, se = float(g @ beta), math.sqrt(float(g @ cov @ g))
        slopes1[f"{lv:g}"] = {"slope": est, "se": se, "ci_low": est - q * se, "ci_high": est + q * se}
    ints = []
    for k in ctl.chunks():
        x, m, y = _sim06_data(p, rng, k)
        out = np.empty(k)
        for i in range(k):
            Xi = np.column_stack([np.ones(p["n"]), x[i], m[i], x[i] * m[i]])
            out[i] = np.linalg.lstsq(Xi, y[i], rcond=None)[0][3]
        ints.append(out)
    ii = np.concatenate(ints)
    r = _blank()
    r.reps_completed = len(ii)
    r.one_sample = {"coefficients": beta.tolist(), "interaction": float(beta[3]),
                    "interaction_se": math.sqrt(float(cov[3, 3])), "df": df, "conditional_slopes": slopes1,
                    "x": x1[0].tolist(), "m": m1[0].tolist(), "y": y1[0].tolist()}
    r.empirical = {"interaction": _mean_q(ii)}
    r.reference = {"interaction": {"value": p["interaction"], "kind": "known truth (simulation only)"}}
    for lv in levels:
        r.reference[f"slope_at_m={lv:g}"] = {"value": p["slope"] + p["interaction"] * lv,
                                             "kind": "known truth b1 + b3 m"}
    r.notes.append("b1 is the slope of X when M = 0; with a continuous M centred at 0 that is the average person, "
                   "with a binary M it is the reference group. Changing the coding of M changes b1, not the model.")
    lay = [{"kind": "lines", "label": f"M = {k}", "x": [-2.0, 2.0],
            "y": [float(beta[0] + beta[2] * float(k) + (-2.0) * v["slope"]),
                  float(beta[0] + beta[2] * float(k) + 2.0 * v["slope"])]} for k, v in slopes1.items()]
    r.payload = _payload("Fitted lines of Y on X at moderator values (one sample)", "x", lay,
                         "; ".join(f"slope at M = {k}: {v['slope']:.3f} (95% CI {v['ci_low']:.3f} to "
                                   f"{v['ci_high']:.3f})" for k, v in slopes1.items()))
    return r


# ---- SIM07 ----------------------------------------------------------------------------------------------------------

def _sim07_cov(p) -> np.ndarray:
    a, b, c, u = p["a"], p["b"], p["c_direct"], p["confounder"]
    # X = e_x ; M = a X + u U + e_m ; Y = c X + b M + u U + e_y ; all unit-variance independent
    A = np.array([[1, 0, 0, 0, 0], [a, u, 1, 0, 0], [c + b * a, u + b * u, b, 1, 0]], float)
    # columns: e_x, U, e_m, e_y, (pad)
    A = A[:, :4]
    return A @ A.T


def _sim07(p, rng, ctl) -> SimResult:
    n, a, b, c, u = p["n"], p["a"], p["b"], p["c_direct"], p["confounder"]
    ind, sobel_rej = [], []
    for k in ctl.chunks():
        x = rng.normal(size=(k, n))
        U = rng.normal(size=(k, n))
        m = a * x + u * U + rng.normal(size=(k, n))
        y = c * x + b * m + u * U + rng.normal(size=(k, n))
        xc = x - x.mean(1, keepdims=True)
        mc = m - m.mean(1, keepdims=True)
        yc = y - y.mean(1, keepdims=True)
        ah = (xc * mc).sum(1) / (xc * xc).sum(1)
        ra = mc - ah[:, None] * xc
        se_a = np.sqrt((ra * ra).sum(1) / (n - 2) / (xc * xc).sum(1))
        sxx, smm, sxm = (xc * xc).sum(1), (mc * mc).sum(1), (xc * mc).sum(1)
        sxy, smy = (xc * yc).sum(1), (mc * yc).sum(1)
        det = sxx * smm - sxm * sxm
        bh = (sxx * smy - sxm * sxy) / det
        ch = (smm * sxy - sxm * smy) / det
        rb = yc - ch[:, None] * xc - bh[:, None] * mc
        s2 = (rb * rb).sum(1) / (n - 3)
        se_b = np.sqrt(s2 * sxx / det)
        ab = ah * bh
        se_ab = np.sqrt(ah ** 2 * se_b ** 2 + bh ** 2 * se_a ** 2)
        ind.append(ab)
        sobel_rej.append(np.abs(ab / se_ab) >= stats.norm.ppf(0.975))
    ab, rj = np.concatenate(ind), np.concatenate(sobel_rej)
    r = _blank()
    r.reps_completed = len(ab)
    r.one_sample = {"indirect": float(ab[0])}
    r.empirical = {"indirect": _mean_q(ab), "sobel_rejection_rate": _prop_q(rj)}
    r.reference = {"true_indirect": {"value": a * b, "kind": "known truth a x b (simulation only)"}}
    if u != 0:
        r.notes.append("With an unmeasured M-Y confounder the regression of Y on M is biased, so a_hat x b_hat does "
                       "not estimate a x b; no statistical output reveals this from the observed data.")
    r.notes.append("The Sobel normal test is shown only as a familiar approximation; StatExplore's mediation analysis "
                   "uses a bootstrap interval for the indirect effect.")
    r.payload = _payload("Estimated indirect effects across samples", "a_hat x b_hat",
                         [_hist(ab, label="a_hat x b_hat"), _vline(a * b, "true a x b")],
                         f"Mean estimated indirect effect {ab.mean():.3f}; true value {a * b:g}.")
    return r


# ---- SIM08 ----------------------------------------------------------------------------------------------------------

def _sim08(p, rng, ctl) -> SimResult:
    alpha, eff = p["alpha"], p["effect"]
    r = _blank()
    if p["mode"] == "cluster":
        k, m, icc = p["clusters"], p["m"], p["icc"]
        sb, sw = math.sqrt(icc), math.sqrt(1 - icc)
        naive, valid = [], []
        qn = stats.t.ppf(1 - alpha / 2, 2 * k * m - 2)
        qv = stats.t.ppf(1 - alpha / 2, 2 * k - 2)
        for kk in ctl.chunks():
            def arm(shift):
                u = rng.normal(0, sb, (kk, k, 1))
                return shift + u + rng.normal(0, sw, (kk, k, m))
            c0, c1 = arm(0.0), arm(eff)
            tn, _ = t_two_sample(c0.reshape(kk, k * m), c1.reshape(kk, k * m))
            tv, _ = t_two_sample(c0.mean(axis=2), c1.mean(axis=2))
            naive.append(np.abs(tn) >= qn)
            valid.append(np.abs(tv) >= qv)
        nv, vv = np.concatenate(naive), np.concatenate(valid)
        de = 1 + (m - 1) * icc
        r.empirical = {"rejection_naive": _prop_q(nv), "rejection_cluster_means": _prop_q(vv)}
        r.reference = {"design_effect": {"value": de, "kind": "analytic 1 + (m - 1) ICC"}}
        if eff == 0:
            r.reference["alpha_cluster_means"] = {"value": alpha, "kind": "exact (balanced normal cluster means)"}
            r.reference["naive_type_I_approx"] = {"value": 2 * stats.norm.sf(stats.norm.ppf(1 - alpha / 2) /
                                                                               math.sqrt(de)),
                                                  "kind": "large-sample approximation 2 Phi(-z / sqrt(DE))"}
        r.one_sample = {"design_effect": de}
        lab = "cluster-randomised"
    else:
        n, rho = p["n"], p["rho"]
        naive, valid = [], []
        qn = stats.t.ppf(1 - alpha / 2, 2 * n - 2)
        qv = stats.t.ppf(1 - alpha / 2, n - 1)
        for kk in ctl.chunks():
            z1 = rng.normal(size=(kk, n))
            z2 = rho * z1 + math.sqrt(1 - rho * rho) * rng.normal(size=(kk, n))
            post = z2 + eff
            tn, _ = t_two_sample(z1, post)
            dd = post - z1
            tv = dd.mean(1) / (dd.std(1, ddof=1) / math.sqrt(n))
            naive.append(np.abs(tn) >= qn)
            valid.append(np.abs(tv) >= qv)
        nv, vv = np.concatenate(naive), np.concatenate(valid)
        r.empirical = {"rejection_independent_t": _prop_q(nv), "rejection_paired_t": _prop_q(vv)}
        r.reference = {"sd_ratio_paired_vs_independent": {"value": math.sqrt(1 - rho),
                                                          "kind": "analytic sqrt(1 - rho) (SE of the difference)"}}
        if eff == 0:
            r.reference["alpha_paired"] = {"value": alpha, "kind": "exact (normal differences)"}
        r.one_sample = {"rho": rho}
        lab = "pre / post"
    r.reps_completed = len(nv)
    r.notes.append("Treating dependent rows as independent (pseudoreplication) gives standard errors that are too "
                   "small with positive clustering, or wastes the pairing; the valid analysis uses the right unit.")
    keys = list(r.empirical)
    r.payload = _payload(f"Rejection rates ({lab})", "analysis",
                         [{"kind": "bars", "labels": keys, "values": [r.empirical[k]["estimate"] for k in keys],
                           "lo": [r.empirical[k]["lo"] for k in keys], "hi": [r.empirical[k]["hi"] for k in keys]},
                          {"kind": "hline", "y": alpha, "label": "alpha"}],
                         "; ".join(f"{k}: {r.empirical[k]['estimate']:.3f}" for k in keys))
    return r


# ---- SIM09 ----------------------------------------------------------------------------------------------------------

def holm_reject(p: np.ndarray, alpha: float) -> np.ndarray:
    """Holm step-down rejections row-wise."""
    reps, m = p.shape
    order = np.argsort(p, axis=1)
    ps = np.take_along_axis(p, order, 1)
    thr = alpha / (m - np.arange(m))
    ok = ps <= thr
    first_fail = np.where(ok.all(1), m, np.argmin(ok, axis=1))
    rej_sorted = np.arange(m)[None, :] < first_fail[:, None]
    out = np.zeros_like(rej_sorted)
    np.put_along_axis(out, order, rej_sorted, 1)
    return out


def bh_reject(p: np.ndarray, alpha: float) -> np.ndarray:
    """Benjamini-Hochberg step-up rejections row-wise."""
    reps, m = p.shape
    order = np.argsort(p, axis=1)
    ps = np.take_along_axis(p, order, 1)
    ok = ps <= alpha * (np.arange(1, m + 1) / m)
    kmax = np.where(ok.any(1), m - np.argmax(ok[:, ::-1], axis=1), 0)
    rej_sorted = np.arange(m)[None, :] < kmax[:, None]
    out = np.zeros_like(rej_sorted)
    np.put_along_axis(out, order, rej_sorted, 1)
    return out


def _sim09(p, rng, ctl) -> SimResult:
    m, m0, eff, rho, alpha = p["m"], p["m0"], p["effect"], p["rho"], p["alpha"]
    shift = np.r_[np.zeros(m0), np.full(m - m0, eff)]
    res = {k: {"fwer": [], "fdp": [], "power": []} for k in ("unadjusted", "bonferroni", "holm", "bh")}
    for k in ctl.chunks():
        common = rng.normal(size=(k, 1))
        z = math.sqrt(rho) * common + math.sqrt(1 - rho) * rng.normal(size=(k, m)) + shift
        pv = stats.norm.sf(z)
        rej = {"unadjusted": pv <= alpha, "bonferroni": pv <= alpha / m, "holm": holm_reject(pv, alpha),
               "bh": bh_reject(pv, alpha)}
        for name, R in rej.items():
            false = R[:, :m0].sum(1)
            tot = R.sum(1)
            res[name]["fwer"].append(false > 0)
            res[name]["fdp"].append(np.where(tot > 0, false / np.maximum(tot, 1), 0.0))
            res[name]["power"].append(R[:, m0:].mean(1) if m > m0 else np.zeros(k))
    r = _blank()
    r.empirical = {}
    for name, d in res.items():
        r.empirical[f"FWER_{name}"] = _prop_q(np.concatenate(d["fwer"]))
        r.empirical[f"FDR_{name}"] = _mean_q(np.concatenate(d["fdp"]))
        if m > m0:
            r.empirical[f"power_{name}"] = _mean_q(np.concatenate(d["power"]))
    r.reps_completed = len(np.concatenate(res["unadjusted"]["fwer"]))
    r.reference = {"FWER_unadjusted_independent": {"value": 1 - (1 - alpha) ** m0 if rho == 0 else None,
                                                   "kind": "analytic 1 - (1 - alpha)^m0 (independent tests only)"},
                   "FWER_bound_bonferroni_holm": {"value": alpha, "kind": "upper bound (any dependence)"},
                   "FDR_BH_independent": {"value": alpha * m0 / m if rho == 0 else None,
                                          "kind": "exact alpha m0 / m (independent continuous p-values)"}}
    keys = [f"FWER_{n}" for n in res]
    r.payload = _payload("Familywise error rate by procedure", "procedure",
                         [{"kind": "bars", "labels": list(res), "values": [r.empirical[k]["estimate"] for k in keys],
                           "lo": [r.empirical[k]["lo"] for k in keys], "hi": [r.empirical[k]["hi"] for k in keys]},
                          {"kind": "hline", "y": alpha, "label": "alpha"}],
                         "; ".join(f"{n}: FWER {r.empirical['FWER_' + n]['estimate']:.3f}, FDR "
                                   f"{r.empirical['FDR_' + n]['estimate']:.3f}" for n in res))
    return r


# ---- SIM10 ----------------------------------------------------------------------------------------------------------

def _intercept_for_fraction(mech: str, strength: float, rho: float, frac: float) -> float:
    """Intercept g0 of P(missing) = expit(g0 + strength * V) giving the target expected missing fraction, where V is X
    (MAR) or Y (MNAR), both N(0, 1) marginally (solved by 1-D root finding on a Gauss-Hermite expectation)."""
    if mech == "MCAR":
        return math.log(frac / (1 - frac))
    nodes, weights = np.polynomial.hermite_e.hermegauss(80)
    weights = weights / weights.sum()

    def f(g0):
        return float((weights / (1 + np.exp(-(g0 + strength * nodes)))).sum()) - frac
    from scipy.optimize import brentq

    return brentq(f, -50, 50, xtol=1e-12)


def mi_norm_mean(x: np.ndarray, y: np.ndarray, miss: np.ndarray, m: int, rng, delta: float = 0.0):
    """Proper MI of Y given X by Bayesian normal linear regression (Rubin 1987 / van Buuren 2018 algorithm 3.1, mice
    'norm' without ridge), then Rubin's rules for the mean of Y. Returns (Qbar, T, df_BR, lambda, B, Ubar)."""
    obs = ~miss
    n, n1 = len(y), int(obs.sum())
    X1 = np.column_stack([np.ones(n1), x[obs]])
    beta_hat, *_ = np.linalg.lstsq(X1, y[obs], rcond=None)
    res = y[obs] - X1 @ beta_hat
    v = np.linalg.inv(X1.T @ X1)
    chol = np.linalg.cholesky(v)
    Xm = np.column_stack([np.ones(n - n1), x[miss]])
    Q, U = np.empty(m), np.empty(m)
    for j in range(m):
        sigma_star = math.sqrt(float(res @ res) / rng.chisquare(n1 - 2))
        beta_star = beta_hat + sigma_star * chol @ rng.normal(size=2)
        yy = y.copy()
        yy[miss] = Xm @ beta_star + rng.normal(0, sigma_star, n - n1) + delta
        Q[j] = yy.mean()
        U[j] = yy.var(ddof=1) / n
    qbar, ubar, b = Q.mean(), U.mean(), Q.var(ddof=1)
    t = ubar + (1 + 1 / m) * b
    lam = (1 + 1 / m) * b / t if t > 0 else 0.0
    nu_com = n - 1
    nu_old = (m - 1) / lam ** 2 if lam > 0 else math.inf
    nu_obs = (nu_com + 1) / (nu_com + 3) * nu_com * (1 - lam)
    nu = 1 / (1 / nu_old + 1 / nu_obs)
    return qbar, t, nu, lam, b, ubar


def expected_cc_bias(mech: str, strength: float, rho: float, g0: float) -> float:
    """E[Y | Y observed] - E[Y] for this DGP (Y ~ N(0, 1), corr(X, Y) = rho, P(missing) = expit(g0 + strength V)):
    MCAR 0; MAR (V = X) rho E[X | observed]; MNAR (V = Y) E[Y | observed]; by Gauss-Hermite quadrature."""
    if mech == "MCAR" or strength == 0:
        return 0.0
    nodes, weights = np.polynomial.hermite_e.hermegauss(120)
    w = weights / weights.sum() * (1 - 1 / (1 + np.exp(-(g0 + strength * nodes))))      # P(observed | V)
    m = float((w * nodes).sum() / w.sum())
    return rho * m if mech == "MAR" else m


def sim10_notes(mech: str, rho: float, strength: float, delta: float) -> list[str]:
    """SX150-AUD-017: what THIS setting implies for bias (possible / model-specific, not a universal rule), plus the
    Monte Carlo uncertainty of the simulated values."""
    out = []
    if mech == "MCAR":
        out.append("MCAR: missingness is unrelated to X and Y, so neither the complete-case mean nor MI is expected to "
                   "be biased here (expected bias 0); they differ in precision.")
    elif mech == "MAR":
        if rho == 0 or strength == 0:
            why = "rho = 0 (X carries no information about Y)" if rho == 0 else "dependence strength 0"
            out.append(f"MAR with {why}: in this setting missingness is unrelated to Y, so the complete-case mean is "
                       "NOT expected to be biased (expected bias 0), and neither is MI. MAR does not by itself imply "
                       "complete-case bias.")
        else:
            out.append(f"MAR on X with rho = {numfmt.fmt_param(rho)} and strength = {numfmt.fmt_param(strength)}: missingness is related to Y through "
                       "X, so the complete-case mean is expected to be biased in this setting (see the analytic "
                       "expected bias); MI with the correct imputation model (Y given X) is approximately unbiased.")
    else:
        if strength == 0:
            out.append("MNAR selected with dependence strength 0: missingness does not depend on Y, so this run is "
                       "effectively MCAR and neither method is expected to be biased.")
        else:
            out.append(f"MNAR (missingness depends on Y, strength = {numfmt.fmt_param(strength)}): in this setting both the "
                       "complete-case mean and MI under the MAR assumption are expected to be biased; the bias grows "
                       "with the strength of the dependence" + (" (with rho = 0, X cannot help and MI's bias is about "
                                                                  "the complete-case bias)" if rho == 0 else
                                                                  " and X only partly corrects it") + ".")
    out.append("Simulated biases carry Monte Carlo error: compare each with its Monte Carlo SE (a bias within about "
               "2 MCSE of 0 is consistent with no bias at this number of replications).")
    out.append("A delta shift is a sensitivity assumption: the data cannot say which delta is right"
               + (f" (here delta = {numfmt.fmt_param(delta)} is added to every imputed value)." if delta else "."))
    return out


def _sim10(p, rng, ctl) -> SimResult:
    n, rho, mech, s, frac, m, delta = (p["n"], p["rho"], p["mechanism"], p["strength"], p["frac"], p["m"],
                                       p["delta"])
    g0 = _intercept_for_fraction(mech, s, rho, frac)
    out = {k: {"bias": [], "cover": [], "width": []} for k in ("complete_case", "MI", "MI_delta")}
    fails, nmiss = 0, []
    for k in ctl.chunks():
        for _ in range(k):
            x = rng.normal(size=n)
            y = rho * x + math.sqrt(1 - rho * rho) * rng.normal(size=n)
            lin = g0 + (0.0 if mech == "MCAR" else s * (x if mech == "MAR" else y))
            miss = rng.uniform(size=n) < 1 / (1 + np.exp(-lin))
            if (~miss).sum() < 5 or miss.sum() == 0:
                fails += 1
                continue
            nmiss.append(miss.mean())
            yo = y[~miss]
            cc, se_cc = yo.mean(), yo.std(ddof=1) / math.sqrt(len(yo))
            q = stats.t.ppf(0.975, len(yo) - 1)
            ests = {"complete_case": (cc, cc - q * se_cc, cc + q * se_cc)}
            for name, dl in (("MI", 0.0), ("MI_delta", delta)):
                qb, t, nu, _lam, _b, _u = mi_norm_mean(x, y, miss, m, rng, dl)
                qq = stats.t.ppf(0.975, nu)
                ests[name] = (qb, qb - qq * math.sqrt(t), qb + qq * math.sqrt(t))
            for name, (e, lo, hi) in ests.items():
                out[name]["bias"].append(e - 0.0)
                out[name]["cover"].append(lo <= 0.0 <= hi)
                out[name]["width"].append(hi - lo)
    r = _blank()
    r.failures = fails
    if fails:
        r.failure_notes.append(f"{fails} replication(s) skipped: fewer than 5 observed or no missing values")
    r.reps_completed = len(out["MI"]["bias"])
    if r.reps_completed < 2:
        raise SimError("almost every replication had too few observed values; lower the missing fraction")
    r.empirical = {"fraction_missing": _mean_q(np.array(nmiss))}
    for name, d in out.items():
        if name == "MI_delta" and delta == 0:
            continue
        r.empirical[f"bias_{name}"] = _mean_q(np.array(d["bias"]))
        r.empirical[f"coverage_{name}"] = _prop_q(np.array(d["cover"]))
        r.empirical[f"width_{name}"] = _mean_q(np.array(d["width"]))
    r.reference = {"true_mean_of_Y": {"value": 0.0, "kind": "known truth (simulation only)"},
                   "nominal_coverage": {"value": 0.95, "kind": "nominal"}}
    r.one_sample = {"intercept_of_missingness_model": g0}
    cc_bias = expected_cc_bias(mech, s, rho, g0)
    r.reference["expected_bias_complete_case"] = {"value": cc_bias, "kind": "analytic for this data-generating "
                                                  "process (1-D quadrature)"}
    r.notes += sim10_notes(mech, rho, s, delta)
    r.labels = {"expected_bias_complete_case": "expected complete-case bias (analytic, this setting)"}
    keys = [k for k in ("complete_case", "MI", "MI_delta") if f"bias_{k}" in r.empirical]
    r.payload = _payload(f"Bias of the estimated mean of Y ({mech})", "method",
                         [{"kind": "bars", "labels": keys,
                           "values": [r.empirical[f"bias_{k}"]["estimate"] for k in keys],
                           "lo": [r.empirical[f"bias_{k}"]["estimate"] - 1.96 * r.empirical[f"bias_{k}"]["mc_se"]
                                  for k in keys],
                           "hi": [r.empirical[f"bias_{k}"]["estimate"] + 1.96 * r.empirical[f"bias_{k}"]["mc_se"]
                                  for k in keys]},
                          {"kind": "hline", "y": 0.0, "label": "no bias"}],
                         "; ".join(f"{k}: bias {r.empirical['bias_' + k]['estimate']:.3f}, coverage "
                                   f"{r.empirical['coverage_' + k]['estimate']:.3f}" for k in keys))
    return r


# ---- SIM11 ----------------------------------------------------------------------------------------------------------

def level_text(level: float) -> str:
    """A confidence level as a percentage for labels (0.9 -> '90%', 0.998 -> '99.8%'); exact for the allowed alphas."""
    return numfmt.fmt_level(level)


def _sim11(p, rng, ctl) -> SimResult:
    n, d, sd, mg, alpha = p["n"], p["delta"], p["sd"], p["margin"], p["alpha"]
    df = 2 * n - 2
    qt = stats.t.ppf(1 - alpha, df)
    q2 = stats.t.ppf(1 - 0.05 / 2, df)
    eq, nonsig = [], []
    first = None
    for k in ctl.chunks():
        x, y = rng.normal(0, sd, (k, n)), rng.normal(d, sd, (k, n))
        diff = y.mean(1) - x.mean(1)
        sp2 = (x.var(1, ddof=1) + y.var(1, ddof=1)) / 2
        se = np.sqrt(sp2 * 2 / n)
        lo, hi = diff - qt * se, diff + qt * se
        eq.append((lo > -mg) & (hi < mg))
        nonsig.append(np.abs(diff / se) < q2)
        if first is None:     # SX150-AUD-016: the interval's level is 1 - 2 alpha, recorded explicitly (not "90%")
            first = {"difference": float(diff[0]), "ci_low": float(lo[0]), "ci_high": float(hi[0]),
                     "ci_level": 1 - 2 * alpha}
    e, ns = np.concatenate(eq), np.concatenate(nonsig)
    r = _blank()
    r.reps_completed = len(e)
    r.one_sample = first or {}
    lvl = level_text(1 - 2 * alpha)
    r.labels = {"difference": "difference (group 2 - group 1)", "ci_low": f"lower end of the {lvl} interval (TOST)",
                "ci_high": f"upper end of the {lvl} interval (TOST)",
                "ci_level": "confidence level of the TOST interval (1 - 2 alpha)",
                "equivalence_declared_TOST": f"equivalence declared (TOST, {lvl} interval inside the margins)",
                "nonsignificant_ordinary_t": "ordinary two-sided t test non-significant (p > .05, fixed)"}
    r.empirical = {"equivalence_declared_TOST": _prop_q(e), "nonsignificant_ordinary_t": _prop_q(ns)}
    r.reference = {"true_difference": {"value": d, "kind": "known truth (simulation only)"}}
    if abs(d) >= mg:
        r.reference["TOST_size_bound"] = {"value": alpha, "kind": "upper bound when the true difference is at or "
                                                                    "outside the margin"}
    r.notes.append("A non-significant ordinary test happens often when n is small even if the difference is outside "
                   f"the margin; only TOST (here the {lvl} interval, 1 - 2 alpha with alpha = {numfmt.fmt_param(alpha)}, inside the "
                   "margins) supports equivalence. The ordinary test uses a fixed two-sided 0.05.")
    r.payload = _payload("Equivalence declared vs non-significant", "decision",
                         [{"kind": "bars", "labels": ["TOST equivalence", "ordinary test p > .05"],
                           "values": [r.empirical["equivalence_declared_TOST"]["estimate"],
                                      r.empirical["nonsignificant_ordinary_t"]["estimate"]],
                           "lo": [r.empirical["equivalence_declared_TOST"]["lo"],
                                  r.empirical["nonsignificant_ordinary_t"]["lo"]],
                           "hi": [r.empirical["equivalence_declared_TOST"]["hi"],
                                  r.empirical["nonsignificant_ordinary_t"]["hi"]]}],
                         f"TOST declared equivalence in {e.mean():.3f} of samples; the ordinary test was "
                         f"non-significant in {ns.mean():.3f}.")
    return r


_RUNNERS: dict[str, Callable[..., SimResult]] = {
    "SIM01": _sim01, "SIM02": _sim02, "SIM03": _sim03, "SIM04": _sim04, "SIM05": _sim05, "SIM06": _sim06,
    "SIM07": _sim07, "SIM08": _sim08, "SIM09": _sim09, "SIM10": _sim10, "SIM11": _sim11,
}

# v1.6.0: simulations implemented in separate modules register their spec, runner, cross-checks and draw budget here
_EXTRA_CHECKS: dict[str, Callable[[dict[str, Any]], None]] = {}
_EXTRA_DRAWS: dict[str, Callable[[dict[str, Any]], int]] = {}
from . import sim_reliability as _sim_rel  # noqa: E402  (SIM12, workstream B)

_sim_rel.register(CATALOG, _RUNNERS, _EXTRA_CHECKS, _EXTRA_DRAWS)

# v1.6.0 workstream C (T02): SIM13 ICC / variance components lives in its own module (teaching_library/sim_agreement.py);
# its id comes from the extensions hook SIM_IDS (extensions/ws_agreement.py).
from . import sim_agreement as _sim_agreement  # noqa: E402

CATALOG[_sim_agreement.SIM_ID] = _sim_agreement.spec()
_RUNNERS[_sim_agreement.SIM_ID] = _sim_agreement.run

# v1.6.0 workstream D (T02): SIM15 factor extraction / rotation lives in its own module (teaching_library/sim_factor.py);
# its id comes from the extensions hook SIM_IDS (extensions/ws_efa.py).
from . import sim_factor as _sim_factor  # noqa: E402

CATALOG[_sim_factor.SIM_ID] = _sim_factor.spec()
_RUNNERS[_sim_factor.SIM_ID] = _sim_factor.run

from . import sim_mixed as _sim_mixed  # noqa: E402  (SIM14, workstream E)

_sim_mixed.register(CATALOG, _RUNNERS, _EXTRA_CHECKS, _EXTRA_DRAWS)

# v1.6.0 workstream H (T02): SIM17 refitted power of a cluster-randomized design (teaching_library/sim_power.py);
# its id comes from the extensions hook SIM_IDS (extensions/ws_power.py).
from . import sim_power as _sim_power  # noqa: E402

_sim_power.register(CATALOG, _RUNNERS, _EXTRA_CHECKS, _EXTRA_DRAWS)

from . import sim_long as _sim_long  # noqa: E402  (SIM16, workstream F)

_sim_long.register(CATALOG, _RUNNERS, _EXTRA_CHECKS, _EXTRA_DRAWS)
