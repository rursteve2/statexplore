"""v1.7.1: read-time notices for stored SEM results that an earlier version computed wrongly or may have.

The stored record is never edited. Every surface that shows, narrates or exports a stored result asks this module:
`text` (a contract), `result_text` / `table_text` (a result / one of its stored tables) and `reasons` (texts that make the
result NOT INTERPRETABLE; read by report.not_interpretable, so every view, narrative and export follows).

To add a reason: write `rule(c, result) -> Notice | None` (c = the stored sx-sem-result/1 contract, {} for other result kinds;
result may be None) and append it to RULES. It must recognise the affected record from its own content and return None for
every result computed by the corrected version. Nothing else has to be changed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any, Callable

from . import robust_wls as RW
from . import stored_units as SU

HEAD = "Read-time notice (StatExplore 1.7.1): "


@dataclass(frozen=True)
class Notice:
    text: str
    invalid: bool = False                                   # True: the result is NOT INTERPRETABLE
    concerns: Callable[[Any], bool] = lambda table: True    # which stored tables carry the text (default: all)


def robust_indices(c: dict[str, Any], result: Any) -> Notice | None:
    """NUM-1: robust CFI / TLI / NNFI / RNI of multigroup WLSMV fits."""
    n = RW.stored_notice(c)
    return Notice(n, concerns=RW.shows_values) if n else None


def ignored_constraint(c: dict[str, Any], result: Any) -> Notice | None:
    """NUM-6: before 1.7.1 ML / MLR used BFGS, which ignores a bound and cannot start with a general inequality. The
    corrected version uses nlminb for these models, so the recorded optimizer identifies the affected results."""
    if c.get("state") != "fitted" or (c.get("options") or {}).get("estimator") not in ("ML", "MLR"):
        return None
    if str((c.get("lavaan_options") or {}).get("optim.method") or "bfgs").lower() != "bfgs":
        return None
    from .cfa import ACTIVE_TOL, active_inequalities
    from .model import SemModel

    ineq = [f"{x['lhs']} {x['op']} {x['rhs']}" for x in (c.get("model") or {}).get("constraints") or []
            if x.get("op") in ("<", ">")]
    if not ineq:
        return None
    has = f"{HEAD}this ML / MLR model has the inequality constraint{'s' if len(ineq) > 1 else ''} {', '.join(ineq)}, and "
    keep = " The stored record is unchanged."
    if not (c.get("convergence") or {}).get("converged"):
        return Notice(has + "the version that fitted it could not estimate such a model. Refit it in this version." + keep)
    found = active_inequalities(c, SimpleNamespace(model=SemModel.from_dict(c["model"])))
    bad = [x["constraint"] for x in found if x["slack"] is not None and x["slack"] < -ACTIVE_TOL * x["unit"]]
    if bad:
        return Notice(has + f"the version that fitted it ignored {', '.join(bad)}: the stored estimates violate "
                      f"{'them' if len(bad) > 1 else 'it'}. The result is NOT INTERPRETABLE: it is not a solution of this model; do "
                      "not use its estimates, fit statistics or tests. Refit the model in this version." + keep, invalid=True)
    if any(x["slack"] is not None for x in found):
        return Notice(has + "the stored estimates lie on the boundary that a constraint sets, where the standard errors, "
                      "intervals and tests are not valid. The result is NOT INTERPRETABLE. Refit the model in this version."
                      + keep, invalid=True)
    return Notice(has + "the version that fitted it may have ignored such a constraint. " + (
        "Whether the stored estimates satisfy it could not be checked." if found else "The stored estimates satisfy it.")
        + " Refit the model in this version before using the result." + keep)


_MODEL_TEXT = re.compile(r'^sx_model <- "((?:[^"\\]|\\.)*)"', re.M)


def nested_with_ignored_constraint(c: dict[str, Any], result: Any) -> Notice | None:
    """NUM-6 for a stored nested comparison: it refitted both models with the same optimizer (read from its own script)."""
    n = (getattr(result, "values", None) or {}).get("sem_nested") if result is not None else None
    if not isinstance(n, dict) or n.get("state") != "computed" or n.get("estimator") not in ("ML", "MLR"):
        return None
    script = getattr(result, "script", "") or ""
    if 'optim.method = "BFGS"' not in script or not any(re.search(r"[<>]", t) for t in _MODEL_TEXT.findall(script)):
        return None
    return Notice(HEAD + "a compared ML / MLR model has an inequality constraint, and the version that ran this comparison "
                  "may have ignored it, so the chi-square difference and its p value may be wrong. Do not use them; refit both "
                  "models and repeat the comparison in this version. The stored record is unchanged.")


RULES: list[Callable[[dict[str, Any], Any], Notice | None]] = [robust_indices, ignored_constraint,
                                                              nested_with_ignored_constraint, SU.rule, SU.nested_rule]


def notices(c: Any, result: Any = None) -> list[Notice]:
    c = c if isinstance(c, dict) else {}
    return [n for n in (rule(c, result) for rule in RULES) if n is not None]


def text(c: Any) -> str:
    return " ".join(n.text for n in notices(c))


def reasons(c: Any) -> tuple[str, ...]:
    return tuple(n.text for n in notices(c) if n.invalid)


def _of(result: Any) -> list[Notice]:
    v = getattr(result, "values", None)
    return notices(v.get("sem"), result) if isinstance(v, dict) else []


def result_text(result: Any) -> str:
    return " ".join(n.text for n in _of(result))


def table_text(result: Any, table: Any) -> str:
    return " ".join(n.text for n in _of(result) if n.concerns(table))
