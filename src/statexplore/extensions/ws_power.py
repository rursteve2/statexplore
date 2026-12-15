"""Workstream H (power) registrations: model-refitting power simulation and planning (P01-P06; design.simulate,
design.planning), the Simulation Power workspace, the SIM17 refit-power simulation and the refusal / flag ids of
ROUTE_ROSTER.csv workstream H (plus declared additional ids, WS_POWER_NOTES.md section 3).
Plain data at top level; application modules are imported inside the callables."""
from __future__ import annotations

from statexplore.extensions import PageEntry

SIM_IDS = ("SIM17",)       # refitted-power interactive simulation (teaching_library/sim_power.py)

REFUSALS = {
    # roster ids
    "p01.design_effect_substitution": (
        "A fixed design effect (1 + (m - 1) ICC) cannot stand in for the refitted mixed model: it ignores the "
        "estimated variance components, unequal cluster sizes, attrition and the model's degrees of freedom.",
        "Run the model-refitting simulation (each replicate fits the planned mixed model), or use the labelled "
        "design-effect approximation on the Research Design page as an approximation only."),
    "p01.true_variance_in_analysis": (
        "The refitted power analysis must estimate the variance components from each simulated dataset; using the "
        "true (generating) variances in the test would overstate power and is not the planned analysis.",
        "Use the planned analysis (variances estimated, Satterthwaite / Kenward-Roger / z test), or run the separately "
        "labelled known-covariance control (P01.control.known_cov)."),
    "p02.rare_outcome": (
        "The expected number of events per cluster under the declared model is below the predeclared minimum (1.0); "
        "GLMM fits are then dominated by failures and separation, and no validated recommendation can be made.",
        "Increase the cluster sizes or the baseline rate, or plan with more clusters; the simulation can be inspected "
        "only after the design meets the minimum."),
    "p04.icc_type_incompatible": (
        "The ICC type used for planning differs from the ICC type of the planned analysis (or has no verified planning "
        "formula here): the precision / power would describe a different coefficient.",
        "Plan with the same ICC type as the analysis: ICC(1) (one-way) or ICC(C,1) (two-way consistency); for "
        "ICC(A,1) use a simulation of the planned analysis."),
    "p05.universal_ratio": (
        "A respondents-per-item rule (e.g. 10 per item) is not a valid sample-size criterion: the sample needed for "
        "factor recovery depends on the loadings, communalities, factor correlations, number of factors and items.",
        "Declare the expected loadings and factor correlations and run the factor-recovery simulation (P05)."),
    "p06.stop_on_power": (
        "Stopping the simulation when the power estimate reaches a value (e.g. the target) biases the estimate and "
        "invalidates its interval.",
        "Use the precision rule (stop when the Monte Carlo interval half-width is small enough) or a fixed number of "
        "replicates."),
    # additional ids (declared here, WS_POWER_NOTES.md section 3)
    "p06.excess_failures": (
        "More than 10 % of the simulated replicates failed (error, non-convergence, refusal or non-estimable target): "
        "the power estimate is not a validated recommendation.",
        "Inspect the failure reasons; change the design (more or larger clusters) or the planned analysis explicitly "
        "and simulate again."),
    "p06.partial_result": (
        "The simulation was cancelled or stopped before its stopping rule was met: the result is partial and not final.",
        "Resume the run from its journal (streams verified) or start it again."),
    "p06.resume_mismatch": (
        "The journal does not belong to this simulation (design, seed, RNG kind, R / package versions or analysis "
        "script differ, or the last stored replicate did not recompute identically).",
        "Start a new run, or resume with the exact settings and installation that wrote the journal."),
    "p06.too_many_processes": (
        "At most 2 R processes may run a simulation at the same time (shared machine resources).",
        "Choose 1 or 2 worker processes."),
    "p03.capacity_exceeded": (
        "The recruitment needed per arm exceeds the declared maximum number of clusters times their capacity.",
        "Allow more clusters per arm, larger clusters, or a smaller analysable target (explicit choice)."),
    "p01.known_cov_family": (
        "The known-covariance GLS z control is defined for Gaussian outcomes only.",
        "Use the refitted simulation for this family."),
}

GUI_PAGES = [PageEntry("Simulation Power", "statexplore.gui.pages.sim_power:SimPowerPage", after="Research Design",
                       panel=(-1, 0.5, (440,)))]


def VIZ_ADAPTERS():
    from statexplore.viz.power_viz import ADAPTERS

    return dict(ADAPTERS)



def TEACHING_ROUTES():
    from statexplore.teaching_library.sim_power import teaching_routes

    return teaching_routes()


def EDU_CODE_ROUTES(Route):
    from statexplore.export.edu_code_routes.power import routes

    return routes(Route)
