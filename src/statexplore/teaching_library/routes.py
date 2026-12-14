"""Teaching Studio 2.0 (T02): the complete enumeration of PRODUCTION routes that need teaching coverage.

Every route id is derived from the actual production definitions at import time -- never from a hand-kept list -- so
a new analysis key, option value, engine, survey kind, power design, screening method, discovery family or validation
scheme appears here automatically and the coverage test (tests/test_v150_teach_coverage.py) fails until a lesson maps
it or an explicit, reasoned exception names it.

Route id grammar (stable, used by lessons in ``routes``):

    registry:<key>                      a capability-registry analysis (analysis.builders.SPECS)
    registry:<key>?<option>=<value>     one declared value of a CHOICE option of that analysis (estimator, test,
                                        covariance, interval, adjustment, design ... variants)
    mixed:<axis>=<value>                Mixed / longitudinal workspace (engine, family, estimator, random part,
                                        residual structure, GEE working correlation, df method, time coding)
    survey:<kind>  survey:rep=<type>  survey:lonely=<policy>  survey:rank=<scores>
    eda:<kind>  eda:plot=<kind>
    power:<design>  power:attrition  power:cluster  power:<equivalence design>
    screening:<method>
    amd:family=<f>  amd:long=<f>  amd:structure=<s>  amd:strategy=<s>  amd:model_type=<t>
    validation:<scheme>  validation:target=<t>  validation:amd
    comparison:<kind>   approaches:<group>
    teaching:<feature>  studio:<raw type>  studio:fitted  studio:engine=<engine>
    cross:<X id>        mi:<route>
"""
from __future__ import annotations

from functools import lru_cache

# MI routes (contract 03, matrices 06 MI01-MI15 and 08 MI-R01..MI-R22). The mi / pool workstreams implement them in
# parallel; their lessons are written now from contract 03 and stay CONDITIONAL until the integrated registry names
# the route (lesson status "conditional": never presented as an executed analysis).
MI_ROUTES = tuple(f"mi:MI{i:02d}" for i in range(1, 16)) + tuple(f"mi:MI-R{i:02d}" for i in range(1, 23))

# cross-cutting capabilities X01-X14 (Rev4) -- each is a production feature with its own surface
CROSS = tuple(f"cross:X{i:02d}" for i in range(1, 15))

TEACHING_FEATURES = ("interaction_plot", "johnson_neyman", "simple_slopes", "example_finder", "assistant",
                     "five_r_views", "report_text")


def _registry_routes() -> list[str]:
    from ..analysis.builders import SPECS

    out: list[str] = []
    for s in SPECS:
        out.append(f"registry:{s.key}")
        for o in s.options:
            if o.kind == "choice":
                out += [f"registry:{s.key}?{o.key}={c[0]}" for c in o.choices or []]
            elif o.kind == "bool":
                out += [f"registry:{s.key}?{o.key}=true", f"registry:{s.key}?{o.key}=false"]
    return out


def _mixed_routes() -> list[str]:
    from ..analysis import mixed as mx

    out = [f"mixed:engine={k}" for k in mx.ENGINE_TITLES]
    out += [f"mixed:family={k}" for k in mx.FAMILIES]
    out += [f"mixed:estimator={k}" for k in mx.ESTIMATORS]
    out += [f"mixed:random={k}" for k in mx.RANDOM]
    out += [f"mixed:residual={k}" for k in mx.RESIDUAL]
    out += [f"mixed:gee_corstr={k}" for k in mx.GEE_CORSTR]
    out += [f"mixed:inference={k}" for k in mx.INFERENCE]
    out += [f"mixed:time={k}" for k in mx.TIME_TYPES]
    out += [f"mixed:interactions={k}" for k in mx.INTERACTIONS]
    return out


def _survey_routes() -> list[str]:
    from ..analysis import survey as sv

    return ([f"survey:{k}" for k in sv.KINDS] + [f"survey:rep={k}" for k in sv.REP_TYPES]
            + [f"survey:lonely={k}" for k in sv.LONELY_PSU] + [f"survey:rank={k}" for k in sv.RANK_SCORES])


def _eda_routes() -> list[str]:
    from ..analysis import eda

    return ["eda:describe", "eda:frequencies", "eda:crosstab"] + [f"eda:plot={k}" for k in eda.PLOT_KINDS]


def _power_routes() -> list[str]:
    from ..design import equivalence as eq
    from ..design import power as pw

    return [f"power:{k}" for k in pw.DESIGNS] + ["power:attrition", "power:cluster"] + [f"power:{k}" for k in eq.EQ_DESIGNS]


def _screening_routes() -> list[str]:
    from ..analysis import screening as sc

    return [f"screening:{k}" for k in sc.METHODS] + [f"screening:rank={k}" for k in sc.RANK_SCORES]


def _amd_routes() -> list[str]:
    from ..discovery import space as sp

    return ([f"amd:family={k}" for k in sp.FAMILIES] + [f"amd:long={k}" for k in sp.LONG_FAMILIES]
            + [f"amd:structure={k}" for k in sp.STRUCTURES] + [f"amd:strategy={k}" for k in sp.STRATEGIES]
            + [f"amd:model_type={k}" for k in sp.MODEL_TYPES])


def _validation_routes() -> list[str]:
    from ..analysis import validation as va

    return ([f"validation:{k}" for k in va.SCHEMES] + [f"validation:target={k}" for k in va.TARGETS]
            + ["validation:amd"])


def _comparison_routes() -> list[str]:
    from ..analysis.approaches import GROUPS, REPEATED_MEASURES

    return (["comparison:model_comparison", "comparison:mixed_comparison", "comparison:approach_comparison"]
            + [f"approaches:{g.id}" for g in GROUPS + (REPEATED_MEASURES,)])


def _studio_routes() -> list[str]:
    from ..viz import engines, payload

    return ([f"studio:{k}" for k in payload.RAW_TYPES] + ["studio:fitted"]
            + [f"studio:engine={k}" for k in engines.ENGINES])


@lru_cache(maxsize=1)
def all_routes() -> tuple[str, ...]:
    """Every production route that needs an applicable lesson (or an explicit exception)."""
    out = (_registry_routes() + _mixed_routes() + _survey_routes() + _eda_routes() + _power_routes()
           + _screening_routes() + _amd_routes() + _validation_routes() + _comparison_routes() + _studio_routes()
           + [f"teaching:{k}" for k in TEACHING_FEATURES] + list(CROSS) + list(MI_ROUTES))
    from statexplore import extensions as ext   # v1.6.0: + extension routes (hook TEACHING_ROUTES)

    out = ext.extend_list("TEACHING_ROUTES", out)
    seen: set[str] = set()
    dup = [r for r in out if r in seen or seen.add(r)]
    if dup:
        raise ValueError(f"duplicate route ids {dup}")
    return tuple(out)


def route_option_text() -> dict[str, str]:
    """route id -> the production label / help of that option value (for authors and the 'Options' section)."""
    from ..analysis.builders import SPECS

    out: dict[str, str] = {}
    for s in SPECS:
        out[f"registry:{s.key}"] = s.label
        for o in s.options:
            if o.kind == "choice":
                for v, lab in o.choices or []:
                    out[f"registry:{s.key}?{o.key}={v}"] = f"{o.label}: {lab}"
            elif o.kind == "bool":
                out[f"registry:{s.key}?{o.key}=true"] = f"{o.label}: yes"
                out[f"registry:{s.key}?{o.key}=false"] = f"{o.label}: no"
    return out
