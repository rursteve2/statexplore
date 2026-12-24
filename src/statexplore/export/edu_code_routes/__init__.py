"""Code routes of the practical educational R code (contract 05): one route per production analysis endpoint.

ROUTES maps a route key (the production key a stored result resolves to, see `route_key`) to its Route: the method ids
of the coverage matrix (06), the status the analysis-specific code claims, the generator and the general template.
A route that cannot give a concise faithful workflow is NOT_AVAILABLE with its reason and a pointer to the exact code.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

EXACT = "EXACT_EQUIVALENT"
DIFF = "EQUIVALENT_ESTIMAND_DIFFERENT_METHOD"
NA = "NOT_AVAILABLE"


@dataclass(frozen=True)
class Route:
    key: str                         # production key (builder key, "mixed.<engine>", "survey.<kind>", "design.<d>", ...)
    method_ids: tuple[str, ...]      # coverage-matrix ids (06): C01 ..., P01 ..., X.., MI..
    status: str                      # status of the analysis-specific code for the supported configurations
    build: Callable[..., Any] | None = None
    template: str = ""               # template id (templates.TEMPLATES)
    reason: str = ""                 # NOT_AVAILABLE: why
    configurations: str = ""         # supported configurations / refusals (manifest text)
    packages: tuple[str, ...] = ()

    @property
    def route_id(self) -> str:
        return f"edu.{self.key}"


def _routes() -> dict[str, Route]:
    from . import basic as B
    from . import design as D
    from . import eda as E
    from . import mixed as MX
    from . import models as M
    from . import survey as S

    R: list[Route] = [
        Route("t_one_sample", ("C01",), EXACT, B.t_one_sample, "C01"),
        Route("t_independent", ("C02",), EXACT, B.t_independent, "C02"),
        Route("t_welch", ("C03",), EXACT, B.t_independent, "C03"),
        Route("t_paired", ("C04",), EXACT, B.t_paired, "C04"),
        Route("anova_oneway", ("C05", "C10"), EXACT, M.anova_between, "C05"),
        Route("anova_welch", ("C06",), EXACT, M.anova_welch, "C06"),
        Route("anova_factorial", ("C07", "C10"), EXACT, M.anova_between, "C07",
              configurations="Type I (sequential), II and III sums of squares"),
        Route("anova_rm", ("C09",), EXACT, M.anova_rm, "C09"),
        Route("anova_mixed", ("C09",), EXACT, M.anova_rm, "C09"),
        Route("ancova", ("C08",), EXACT, M.ancova, "C08", configurations="equal and proportional EMM weights"),
        Route("lm", ("C11",), EXACT, M.linear, "C11",
              configurations="main effects, two-way / full interactions, poly / ns term, AMD-transferred formula"),
        Route("lm_hierarchical", ("C12",), EXACT, M.hierarchical, "C12"),
        Route("lm_robust", ("C13",), EXACT, M.lm_robust, "C13", configurations="HC0 ... HC5 with residual-df t"),
        Route("boot_mean", ("C14",), EXACT, B.bootstrap, "C14"),
        Route("boot_paired", ("C14",), EXACT, B.bootstrap, "C14"),
        Route("boot_two_group", ("C14",), EXACT, B.bootstrap, "C14"),
        Route("cor_pair", ("C15", "C16", "C18"), EXACT, B.cor_pair, "C15",
              configurations="Pearson, Spearman, Kendall; ordinal as category positions"),
        Route("cor_partial", ("C17",), EXACT, B.cor_partial, "C17"),
        Route("cor_matrix", ("C15", "C16", "C18"), EXACT, B.cor_matrix, "C15"),
        Route("prop_one", ("C19",), EXACT, B.prop_one, "C19"),
        Route("prop_two", ("C20",), EXACT, B.prop_two, "C20"),
        Route("binom_exact", ("C21",), EXACT, B.prop_one, "C21"),
        Route("gof_chisq", ("C22",), EXACT, B.gof_chisq, "C22"),
        Route("assoc_table", ("C23", "C24"), EXACT, M.assoc_table, "C23"),
        Route("mcnemar", ("C25",), EXACT, B.mcnemar, "C25"),
        Route("cochran_q", ("C26",), EXACT, B.cochran_q, "C26"),
        Route("assoc_2x2", ("C27",), EXACT, M.assoc_2x2, "C27",
              configurations="no zero-cell correction (Haldane: EQUIVALENT_ESTIMAND_DIFFERENT_METHOD)"),
        Route("sign_one_sample", ("C28",), EXACT, B.sign_test, "C28",
              configurations="continuous outcome (ordinal one-sample reference: NOT_AVAILABLE)"),
        Route("sign_paired", ("C29",), EXACT, B.sign_test, "C28"),
        Route("wilcoxon_one_sample", ("C30",), EXACT, B.signed_rank, "C30",
              configurations="method auto / asymptotic exact; forced exact with ties: DIFFERENT_METHOD"),
        Route("wilcoxon_paired", ("C31",), EXACT, B.signed_rank, "C30"),
        Route("mann_whitney", ("C32",), EXACT, B.mann_whitney, "C32"),
        Route("kruskal_wallis", ("C33",), EXACT, B.kruskal_wallis, "C33"),
        Route("friedman", ("C34",), EXACT, B.friedman, "C34"),
        Route("ks_two_sample", ("C35",), EXACT, B.ks_two_sample, "C35"),
        Route("dunn", ("C36",), EXACT, B.kruskal_wallis, "C36"),
        Route("pairwise_wilcoxon", ("C37",), EXACT, B.pairwise_wilcoxon, "C37",
              configurations="methods auto / asymptotic (forced exact: NOT_AVAILABLE)"),
        Route("equivalence_tost", ("C38",), EXACT, B.equivalence, "C38"),
        Route("noninferiority", ("C39",), EXACT, B.equivalence, "C39"),
        Route("logistic", ("C40",), EXACT, M.logistic, "C40"),
        Route("ordinal_reg", ("C41",), EXACT, M.ordinal_reg, "C41"),
        Route("likert_sensitivity", ("C41", "X02"), EXACT, M.likert, "C41"),
        Route("multinom_reg", ("C42",), EXACT, M.multinom_reg, "C42"),
        Route("glm_poisson", ("C43",), EXACT, M.glm_family, "C43", configurations="with / without exposure offset"),
        Route("glm_nb2", ("C44",), EXACT, M.glm_family, "C44"),
        Route("glm_quasipoisson", ("C45",), EXACT, M.glm_family, "C45"),
        Route("glm_gamma", ("C46",), EXACT, M.glm_family, "C46"),
        Route("mediation", ("C47",), EXACT, M.mediation, "C47"),
        Route("alpha", ("C52",), EXACT, M.alpha, "C52"),
    ]
    R += MX.ROUTES(Route) + S.ROUTES(Route) + D.ROUTES(Route) + E.ROUTES(Route)
    from statexplore import extensions as ext   # v1.6.0: + extension code routes (hook EDU_CODE_ROUTES)

    out = {r.key: r for r in R}
    for r in ext.extension_routes(Route):
        if r.key in out:
            raise ext.ExtensionError(f"EDU_CODE_ROUTES: route {r.key!r} collides with an existing route")
        out[r.key] = r
    for r in v170_routes(Route):          # v1.7.0 (integ, REC7-01): own hook, outside the v1.6.0 one
        if r.key in out:
            raise ext.ExtensionError(f"V170_EDU_CODE_ROUTES: route {r.key!r} collides with an existing route")
        out[r.key] = r
    return out


def v170_routes(route_cls: type) -> list[Any]:
    """Education-code routes of v1.7.0 extensions (hook V170_EDU_CODE_ROUTES, e.g. edu.sem). Kept apart from
    extensions.extension_routes (v1.6.0 EDU_CODE_ROUTES), so the frozen v1.6.x capability registers do not grow."""
    from statexplore import extensions as ext

    out = []
    for mod, fn in ext._values("V170_EDU_CODE_ROUTES"):
        if not callable(fn):
            raise ext.ExtensionError(f"{mod}.V170_EDU_CODE_ROUTES must be callable(Route) -> list[Route]")
        out += list(fn(route_cls))
    return out


_CACHE: dict[str, Route] = {}


def routes() -> dict[str, Route]:
    if not _CACHE:
        _CACHE.update(_routes())
    return _CACHE


def route_key(result: Any) -> str:
    """The production key of a stored result's analysis endpoint."""
    kind = getattr(result, "kind", "") or ""
    inputs = getattr(result, "inputs", None) or {}
    if kind == "mixed_model":
        spec = inputs.get("spec") or {}
        return f"mixed.{spec.get('engine') or _mixed_engine(spec)}"
    if kind == "survey":
        return f"survey.{inputs.get('analysis', '')}"
    if kind == "screening":        # v1.6.0 (OWN-160-10): a declared count outcome on independent rows has a route
        sp = (inputs.get("screening") or {}) if isinstance(inputs.get("screening"), dict) else {}
        if sp.get("outcome_kind") == "count" and sp.get("design", "independent") == "independent":
            return "other.count"
    if kind in ("describe", "frequencies", "crosstab", "eda_plot"):
        return f"eda.{kind}"
    if kind in ("mixed_comparison", "model_comparison", "approach_comparison", "screening", "amd_validation",
                "teaching_plot", "r_console", "count", "stable"):
        return f"other.{kind}"
    return str(inputs.get("analysis") or kind)


def _mixed_engine(spec: dict) -> str:
    from ...analysis.mixed import MixedSpec

    try:
        return MixedSpec(**{k: v for k, v in spec.items() if k in MixedSpec.__dataclass_fields__}).engine
    except Exception:  # noqa: BLE001
        return "unknown"
