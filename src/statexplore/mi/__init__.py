"""Missing data and multiple imputation service layer (v1.5.0, requirements M01-M07 and the imputation side of M11).

No GUI here: the Missing Data & Imputation workspace (workstream `migui`) and pooled analyses (workstream `pool`) are
built on this API. Every refusal carries a stable capability id (`capabilities.MIRefusal`, registry hook
`core.registry.mi_capability`); numbers are unrounded (display through `core.numfmt`).

Typical flow::

    from statexplore.mi import missingness, mcar, plan, engine, store, diagnostics, mnar

    view = missingness.freeze_view(ds, ["age", "score", "group"],
                                   missingness.MissingSpec.make(declared={"score": [999]}))
    overview = missingness.overview(view)                    # counts, denominators, patterns, co-missingness, flow
    comps = missingness.group_comparisons(view)              # exploratory observed-vs-missing comparisons (Holm)
    little = mcar.little_mcar(view, ["age", "score"])        # MCARResult (status ok / refused + capability id)
    rec = plan.recommend(view, ["score"], auxiliaries=["age", "group"])   # plan + rationale + flags
    p = rec.plan.with_m(30, recommended=rec.plan.m)          # explicit user choices (overrides recorded)
    s = engine.run(p, view, workdir, ds=ds, progress=cb, cancel=event, is_current=lambda: state.is_current(ctx))
    store.attach(project, s)                                 # saved with the project (format 3), checksummed
    s.require_poolable(); frames = s.completed_all()         # pool workstream input
    diag = diagnostics.summary(s)                            # traces, distributions, donors, events
    sets = mnar.run_scenarios(p, view, [mnar.DeltaScenario.of({"score": -2.0})], workdir)   # MNAR sensitivity

Pooled-analysis side (pool workstream): pooling (Rubin rules, D1 / D2), routes (MI route registry and
per-imputation fits), sensitivity (complete-case / alternative plan / MNAR delta comparisons), amd_mi (AMD + MI
feasibility and refusals), records (typed pooled results), route_capabilities (capability ids).
"""
from __future__ import annotations

__all__ = ["capabilities", "defaults", "diagnostics", "engine", "mcar", "missingness", "mnar", "plan", "store",
           "pooling", "routes", "sensitivity", "amd_mi", "records", "route_capabilities"]
