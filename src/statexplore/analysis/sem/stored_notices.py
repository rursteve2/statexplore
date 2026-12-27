"""v1.7.1, v1.8.0: read-time notices for stored SEM results that an earlier version computed wrongly or may have.

The stored record is never edited. Every surface that shows, narrates or exports a stored result asks this module:
`text` (a contract), `result_text` / `table_text` (a result / one of its stored tables) and `reasons` (texts that make the
result NOT INTERPRETABLE; read by report.not_interpretable, so every view, narrative and export follows).

To add a reason: write `rule(c, result) -> Notice | None` (c = the stored sx-sem-result/1 contract, {} for other result kinds;
result may be None) and append it to RULES. It must recognise the affected record from its own content and return None for
every result computed by the corrected version. Nothing else has to be changed.
A rule may raise on a damaged record: the view then shows CHECK_FAILED instead (never an error, never silence).
"""
from __future__ import annotations

import logging
import math
import re
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any, Callable

from . import robust_wls as RW
from . import stored_units as SU

log = logging.getLogger(__name__)
HEAD = "Read-time notice (StatExplore 1.7.1): "


@dataclass(frozen=True)
class Notice:
    text: str
    invalid: bool = False                                   # True: the result is NOT INTERPRETABLE
    concerns: Callable[[Any], bool] = lambda table: True    # which stored tables carry the text (default: all)


CHECK_FAILED = (HEAD + "a check for known errors of earlier versions could not be evaluated for this stored record. Refit the model in this version before using the result. "
                "The stored record is unchanged.")


def robust_indices(c: dict[str, Any], result: Any) -> Notice | None:
    """NUM-1: robust CFI / TLI / NNFI / RNI of multigroup WLSMV fits."""
    n = RW.stored_notice(c)
    return Notice(n, concerns=RW.shows_values) if n else None


def _inequalities(c: dict[str, Any]) -> list[str]:
    return [f"{x['lhs']} {x['op']} {x['rhs']}" for x in (c.get("model") or {}).get("constraints") or []
            if x["op"] in ("<", ">")]


def _bfgs(c: dict[str, Any]) -> bool:
    return (c.get("options") or {}).get("estimator") in ("ML", "MLR") and str(
        (c.get("lavaan_options") or {}).get("optim.method") or "bfgs").lower() == "bfgs"


def boundary_solution(c: dict[str, Any], result: Any) -> Notice | None:
    """R3-1 for stored results of every estimator (WLSMV included): an inequality active at the stored solution although the
    stored verdict is 'interpretable'. This version stores such a solution as not interpretable, so it is never affected."""
    if c.get("state") != "fitted" or (c.get("admissibility") or {}).get("interpretable") is not True or _bfgs(c):
        return None                                       # (_bfgs: ignored_constraint says more)
    ineq = _inequalities(c)
    if not ineq:
        return None
    from .cfa import active_inequalities
    from .model import SemModel

    found = active_inequalities(c, SimpleNamespace(model=SemModel.from_dict(c["model"])))
    on = [x["constraint"] for x in found if x["slack"] is not None]
    if on:
        return Notice(f"{HEAD}the inequality constraint{'s' if len(on) > 1 else ''} {', '.join(on)} "
                      f"{'are' if len(on) > 1 else 'is'} active at the stored solution: it lies on the boundary that the constraint "
                      "sets, where the standard errors, intervals and tests are not valid. The result is NOT INTERPRETABLE, although "
                      "the version that fitted it did not say so. The stored record is unchanged.", invalid=True)
    return Notice(f"{HEAD}whether an inequality constraint of the model ({', '.join(ineq)}) is active at the stored solution "
                  "could not be checked. Refit the model in this version before using the result. The stored record is unchanged."
                  ) if found else None


def ignored_constraint(c: dict[str, Any], result: Any) -> Notice | None:
    """NUM-6: before 1.7.1 ML / MLR used BFGS, which ignores a bound and cannot start with a general inequality. The
    corrected version uses nlminb for these models, so the recorded optimizer identifies the affected results."""
    if c.get("state") != "fitted" or not _bfgs(c):
        return None
    from .cfa import ACTIVE_TOL, active_inequalities
    from .model import SemModel

    ineq = _inequalities(c)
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


CHISQ_TOL = 1e-6                                             # the predeclared accuracy of a fit statistic: x max(1, value)


def _fit_table(table: Any) -> bool:
    n = str(getattr(table, "name", "")).lower()
    return "fit" in n or "compact" in n


def chisq_before_last_steps(c: dict[str, Any], result: Any) -> Notice | None:
    """v1.8.0, CR-1: 1.7.1 (`numerical_method` present) could store the chi-square of the point before the last steps of a fit. The
    statistic is twice the difference of the two log-likelihoods, and both are right in such a record. Records without them
    (invariance steps, nested comparisons) cannot tell, and nothing is said about them; a result that was stored as not
    interpretable needs no notice. This version computes both from the same point, so its results never qualify."""
    if c.get("state") != "fitted" or not c.get("numerical_method") or not SU._uses_ml(c) or \
            (c.get("admissibility") or {}).get("interpretable") is not True:
        return None
    m = ((c.get("blocks") or {}).get("fit_full") or {}).get("measures") or {}
    v = [m.get(k) for k in ("chisq", "unrestricted.logl", "logl")]
    if not all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in v):
        return None
    right = 2 * (v[1] - v[2])
    if v[0] - right <= CHISQ_TOL * max(1.0, abs(right)):
        return None
    return Notice(f"Read-time notice (StatExplore 1.8.0): The chi-square of this result is slightly too high (shown {v[0]:,.6f}, "
                  f"right {right:,.6f}). Estimates and standard errors are right. Run the model again to correct it. The stored "
                  "record is unchanged.", concerns=_fit_table)


RULES: list[Callable[[dict[str, Any], Any], Notice | None]] = [robust_indices, ignored_constraint, boundary_solution,
                                                              nested_with_ignored_constraint, SU.rule, SU.nested_rule,
                                                              chisq_before_last_steps]


def notices(c: Any, result: Any = None) -> list[Notice]:
    c, out, failed = c if isinstance(c, dict) else {}, [], False
    for rule in RULES:
        try:
            n = rule(c, result)
        except Exception as e:  # noqa: BLE001 - R4-2: a damaged record must not block a view, and is not passed over in silence
            failed = True                      # the cause is for the log, not for the reader of the result
            log.warning("stored-result check %s failed: %s: %s", getattr(rule, "__name__", "?"), type(e).__name__, e)
            continue
        if n is not None:
            out.append(n)
    return out + ([Notice(CHECK_FAILED)] if failed else [])


def text(c: Any) -> str:
    return " ".join(n.text for n in notices(c))


def reasons(c: Any) -> tuple[str, ...]:
    return tuple(n.text for n in notices(c) if n.invalid)


def _of(result: Any) -> list[Notice]:
    v = getattr(result, "values", None)
    return notices(v.get("sem"), result) if isinstance(v, dict) else []


def result_text(result: Any) -> str:
    return " ".join(n.text for n in _of(result))


def _concerns(n: Notice, table: Any) -> bool:
    try:
        return bool(n.concerns(table))
    except Exception:  # noqa: BLE001 - R4-2: when in doubt the table carries the notice
        return True


def table_text(result: Any, table: Any) -> str:
    return " ".join(n.text for n in _of(result) if _concerns(n, table))
