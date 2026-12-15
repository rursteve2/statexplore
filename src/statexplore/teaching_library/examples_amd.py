"""v1.6.0 integration round 3 (ifix3): the worked example of Structured Model Discovery (lesson method.V01, workstream V
route discovery.amd16.run_search), registered into teaching_library.examples.

ex.V01: a growth roster on ds.hip_mobility (workstream F dataset; 50 patients, irregular weeks 0-12): linear vs
piecewise growth (knot at 4 weeks) x random intercept vs random intercept + linear slope, residuals independent, every
candidate by ML on the same rows, rule smallest AIC. The example runs through the production route in a NEW synthetic
dataset (``run``; examples.run_example dispatches here by id); its surface is "mixed" (the candidates are structured
mixed models fitted by the structured mixed-model route), the options are the stored SearchSpec.

Expected values: tests/fixtures/v160/PF127_amd_teaching/examples_reference.R (independent native R: the four lme4
formulas written from the definitions above, ML at a tighter optimum; AIC / BIC from logLik and its df) ->
examples_expected.json there, appended to data/examples_expected.json BEFORE the first app run.
"""
from __future__ import annotations

from typing import Any

SR, RK = "Search roster", "Ranking"
CHECKS: dict[str, list[tuple]] = {
    "ex.V01": [c for i in (1, 2, 3, 4) for c in (
        (SR, ("idx", i), "logLik", f"loglik_{i}"), (SR, ("idx", i), "k", f"k_{i}", "count"),
        (SR, ("idx", i), "AIC", f"aic_{i}"), (SR, ("idx", i), "BIC", f"bic_{i}"))]
    + [(SR, ("idx", 1), "n", "n", "count"), (RK, ("rank", 1), "idx", "selected", "count"),
       (RK, ("rank", 2), "delta_AIC", "delta_aic_second")],
}
TOLERANCE = {"ex.V01": (1e-6, "objective tier: the app's lmer ML fits stop at the package-default optimizer tolerance; "
                                "the reference drives the same likelihoods to a tighter optimum (bobyqa rhoend 1e-12), "
                                "so logLik / AIC / BIC agree to relative 1e-6 (the V01 search tests' objective tier); "
                                "parameter counts, n and the selected index are exact")}
SPEC = {"roster": "growth", "outcome": "mobility", "subject": "patient", "time": "week", "units": "weeks",
        "forms": ["linear", "piecewise"], "knots": [4.0], "random": ["intercept", "linear"], "residuals": [None],
        "correlated": True, "method": "ML", "rule": "AIC"}
RUN = {"ex.V01"}


def register(add, v, steps, checks: dict, tolerance: dict) -> None:
    add("ex.V01", "method.V01", "Which growth model describes recovery after hip surgery?", "ds.hip_mobility", "mixed",
        "amd_structured_search", v(outcome="mobility", subject="patient", time="week"), dict(SPEC),
        steps("Open ds.hip_mobility as a sandbox project.",
              "Structured Model Discovery > Search: roster 'Longitudinal growth'; outcome mobility, subject patient, "
              "time week (units weeks); growth forms linear and piecewise with a knot at 4 weeks; random parts "
              "'random intercept' and 'random intercept + linear time slope'; residuals independent; ML; rule AIC.",
              "Run the search; read the Search roster (logLik, parameters, AIC, BIC per candidate) and the Ranking.",
              "Treat the selected model as a hypothesis: validate the whole selection inside training parts "
              "(Validation) or on new patients before interpreting it."),
        "Four candidate growth models are fitted by maximum likelihood to the same 269 assessments and ranked by AIC. "
        "The ranking describes which model fits these data best among the candidates; the selected model's tests and "
        "intervals are optimistic after selection, and the selection identifies no causal effect.")
    for k, c in CHECKS.items():
        if k in checks:
            raise ValueError(f"duplicate example checks {k}")
        checks[k] = c
    tolerance.update(TOLERANCE)


def run(e: Any, session: Any, folder: Any) -> Any:
    """ex.V01 through the production route (discovery.amd16.run_search) in a new synthetic dataset."""
    from ..discovery import amd16 as A
    from .datasets import to_dataset

    ds = to_dataset(e.dataset, folder)
    return A.run_search(session, ds, A.SearchSpec.from_dict(e.options))[0]
