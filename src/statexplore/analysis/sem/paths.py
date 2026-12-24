"""Path analysis and latent SEM (workstream path; tracker C05, C06, C08; spec 02 section C).

Identified recursive models with observed predictors, latent predictors, endogenous constructs, covariates,
covariances and multiple outcomes are fitted by the ordinary engine (engine.fit). This module adds:

* structure checks (appended to model.STRUCTURE_CHECKS, so they also guard imported / builder models):
  - a covariance between two variables that lie on one directed path (e.g. ``y ~ m`` with ``y ~~ m``, or
    ``x ~~ y`` with ``x -> m -> y``) makes the model non-recursive in the strict sense: refused
    (`sem.paths.disturbance_on_path`). Cycles are refused by the foundation (`sem.model.nonrecursive`).
    Covariances between variables that are not on one directed path stay allowed (exogenous covariates, residuals
    of parallel mediators, residuals of indicators).
  - a latent interaction that reaches the model without the syntax parser (an imported / stored model or a builder
    parameter whose name is a product such as ``A:B``, ``A*B`` or ``A XWITH B`` of a factor) is refused with the
    deferral explanation (`sem.model.latent_interaction`): nothing is fitted, no reduced model is fitted, and the
    model / file it came from is not changed.
* `roles(model)`: observed / latent predictors, mediators, outcomes, covariances (the auditable route definition).
* output block ``path_summary`` (any model with a regression): roles, df, saturation, the outcome scale and the
  interpretation caveats (observational paths are not proof of causation; df = 0 cannot demonstrate theoretical
  validity).
"""
from __future__ import annotations

import re
from typing import Any

from . import engine as E
from . import model as M
from .model import SemModel
from .refusals import SemRefused, declare
from ...core.schema import Table

declare("sem.paths.disturbance_on_path",
        "a covariance links a variable with one of its descendants on a directed path (for example y ~ m together "
        "with y ~~ m, or x ~~ y with x -> m -> y); such models are not supported in this version (a covariance "
        "beside a direct path, a 'bow', is not identified; other forms may be identified but are not validated here)",
        "remove the covariance or the path; covariances are supported between variables that are not on one "
        "directed path (exogenous covariates, residuals of parallel mediators, residuals of indicators)")

CAUSAL_CAVEAT = ("Paths are estimated associations under the assumed model. With observational data a path, an "
                 "indirect effect or a total effect is not proof of causation: it depends on the assumed direction, "
                 "on no omitted confounders and on correct measurement.")
SATURATED_CAVEAT = ("df = 0 (saturated model): chi-square 0 and perfect fit indices are a consequence of saturation "
                    "and cannot demonstrate theoretical validity.")


def scale_statement(model: SemModel) -> str:
    """The scale every unstandardized path / defined effect is expressed in."""
    lat = model.latents()
    s = ("Unstandardized estimates (est, se, ci) are in the units of the variables: change in the outcome per unit "
         "of the predictor")
    if lat:
        s += ("; a latent variable takes the units of its marker indicator (marker scaling)" if not model.options.std_lv
              else "; latent variables have unit variance (unit-variance scaling); endogenous latent variables have "
                   "unit residual variance")
    if model.options.ordered:
        s += "; ordered outcomes are on the latent-response (probit) scale"
    return s + ". std_all: completely standardized (standard-deviation units of predictor and outcome)."


# ---- structure checks ---------------------------------------------------------------------------------------------

def _edges(m: SemModel) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for p in m.params:
        if p.op == "=~":
            out.setdefault(p.lhs, set()).add(p.rhs)
        elif p.op == "~":
            out.setdefault(p.rhs, set()).add(p.lhs)
    return out


def _descendants(edges: dict[str, set[str]], start: str) -> set[str]:
    seen: set[str] = set()
    todo = [start]
    while todo:
        for n in edges.get(todo.pop(), ()):
            if n not in seen:
                seen.add(n)
                todo.append(n)
    return seen


def _check_disturbance_on_path(m: SemModel) -> None:
    edges = _edges(m)
    for p in m.params:
        if p.op != "~~" or p.lhs == p.rhs:
            continue
        for a, b in ((p.lhs, p.rhs), (p.rhs, p.lhs)):
            if b in _descendants(edges, a):
                raise SemRefused("sem.paths.disturbance_on_path", f"{p.text()} ({a} is on a directed path to {b})")


_PRODUCT = re.compile(r"\s*(?::|\*|\^|\bXWITH\b)\s*", re.I)       # v170/integ: any case, powers


def _check_interaction_names(m: SemModel) -> None:
    """A parameter name that is a product of a factor with something (imported / builder models; the syntax parser
    refuses the same statements with the same id)."""
    lat = set(m.latents())
    for p in m.params:
        for name in (p.lhs, p.rhs):
            bare = re.sub(r"^\s*I\((.*)\)\s*$", r"\1", name or "")      # I(A*B) (v170/integ, review C P4-1)
            parts = [x for x in _PRODUCT.split(bare) if x]
            if len(parts) >= 2 and any(x.strip() in lat for x in parts):
                raise SemRefused("sem.model.latent_interaction", f"{p.text()}: {name!r} is an interaction of "
                                                                 f"latent variables")


for _chk in (_check_interaction_names, _check_disturbance_on_path):
    if _chk not in M.STRUCTURE_CHECKS:
        M.STRUCTURE_CHECKS.append(_chk)


# ---- route definition ---------------------------------------------------------------------------------------------

def roles(m: SemModel) -> dict[str, Any]:
    lat = set(m.latents())
    reg = [p for p in m.params if p.op == "~"]
    preds = {p.rhs for p in reg}
    outs = {p.lhs for p in reg}
    order = M._unique([x for p in reg for x in (p.rhs, p.lhs)])
    exo = [n for n in order if n in preds and n not in outs]
    return {
        "observed_predictors": [n for n in exo if n not in lat],
        "latent_predictors": [n for n in exo if n in lat],
        "mediators": [n for n in order if n in preds and n in outs],
        "outcomes": [n for n in order if n in outs and n not in preds],
        "endogenous_constructs": [n for n in order if n in outs and n in lat],
        "measurement": {f: [p.rhs for p in m.params if p.op == "=~" and p.lhs == f] for f in m.latents()},
        "covariances": [p.text() for p in m.params if p.op == "~~" and p.lhs != p.rhs],
        "regressions": [p.text() for p in reg],
        "recursive": True,       # validated: cycles and covariances on a directed path are refused
    }


def _applies(m: SemModel) -> bool:
    return any(p.op == "~" for p in m.params)


def _summary_r(ctx: E.Ctx) -> list[str]:
    return ['sx_ps <- lavaan::fitMeasures(sx_fit, c("df", "npar"))',
            'sx_blocks[["path_summary"]] <- list(df = as.numeric(sx_ps[["df"]]), npar = as.numeric(sx_ps[["npar"]]))']


def _summary_parse(raw: Any, ctx: E.Ctx) -> dict[str, Any]:
    m = ctx.model
    df = raw.get("df") if isinstance(raw, dict) else None
    sat = df is not None and float(df) == 0.0
    notes = [CAUSAL_CAVEAT] + ([SATURATED_CAVEAT] if sat else [])
    return {"roles": roles(m), "df": df, "npar": raw.get("npar") if isinstance(raw, dict) else None,
            "saturated": sat, "scale": scale_statement(m), "notes": notes}


E.register_block(E.OutputBlock("path_summary", _summary_r, _summary_parse, _applies))


def _summary_table(c: dict[str, Any]) -> list[Table]:
    s = (c.get("blocks") or {}).get("path_summary")
    if not isinstance(s, dict) or "roles" not in s:
        return []
    r = s["roles"]
    rows = [[k.replace("_", " "), ", ".join(r[k]) or "-"] for k in ("observed_predictors", "latent_predictors",
                                                                      "mediators", "outcomes",
                                                                      "endogenous_constructs", "covariances")]
    rows.append(["df", s["df"]])
    return [Table("Path model", ["role", "variables"], rows, notes=" ".join([s["scale"]] + s["notes"]))]


E.TABLE_BUILDERS.append(_summary_table)
