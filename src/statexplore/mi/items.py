"""Questionnaire item imputation and derived scoring after MI (v1.6.0 I02).

Contract (docs/v1.6.0/WS_MI_NOTES.md section I02):
* Impute the ITEMS (never the score and its items independently - `i02.score_items_inconsistent`) with the
  type-compatible methods of the plan: ordinal items polr, binary logreg, nominal polyreg (I02.items.polr /
  I02.items.logreg_polyreg) or continuous items pmm (I02.items.pmm; labelled: the item is treated as numeric).
  Structural (not-applicable) item cells are never imputed (inherited mi.plan.structural_target / where masks).
* Post-imputation scoring (I02.score.post_imputation): the CONFIRMED D02 scale definition (core.scoring.score:
  reverse map, range, weights, rule, aggregate, structural rule) is applied in EVERY completed dataset; the score
  column of each completed dataset is then analysed by any pooled route (routes.run) like an observed variable. A
  respondent's score that was computable from the observed items must be identical in every completed dataset
  (verified by routes.check_completed against the dataset's own score variable).
* Passive scoring inside the chained equations (I02.score.passive): only for numeric items, rule complete,
  aggregate sum or mean, no structural codes and no category map: score = sum_j w_j x'_j (x' = min + max - x for a
  reversed item), divided by sum w for mean. Anything else is refused with `i02.score.definition` (the alternative:
  post-imputation scoring).
"""
from __future__ import annotations

from typing import Any, Sequence

import pandas as pd

from .multilevel import DesignRefusal


def check_plan(plan: Any, defn: Any, score_var: str | None = None) -> None:
    """Refuse plans that impute a score inconsistently with its items, or that miss an item of the definition."""
    if not getattr(defn, "confirmed_by_user", False):
        raise DesignRefusal("i02.score.definition", f"{defn.name} v{defn.version} is not confirmed")
    items = [it.name for it in defn.items]
    missing = [i for i in items if i not in plan.variables]
    if missing:
        raise DesignRefusal("i02.score.definition", f"items not in the imputation plan: {', '.join(missing)}")
    if score_var:
        targets = {t.name for t in plan.targets}
        if score_var in targets and targets & set(items):
            raise DesignRefusal("i02.score_items_inconsistent", f"{score_var} and its items are both imputed")
        for t in plan.targets:
            if t.name in items and score_var in t.predictors:
                raise DesignRefusal("i02.score_items_inconsistent", f"{score_var} predicts its own item {t.name}")


def recommend(view: Any, defn: Any, *, auxiliaries: Sequence[str] = (), score_var: str | None = None,
              **kw: Any) -> Any:
    """plan.recommend for the items of a confirmed scale (type-compatible default methods), with the I02 checks."""
    from . import plan as PL

    items = [it.name for it in defn.items]
    aux = [a for a in auxiliaries if a != score_var]
    targets = [i for i in items if view.missing_mask(i).any()]
    rec = PL.recommend(view, targets, auxiliaries=[i for i in items if i not in targets] + aux, **kw)
    check_plan(rec.plan, defn, score_var)
    rat = list(rec.plan.rationale) + [("items:scoring", f"Items of {defn.name} v{defn.version} are imputed with their "
                                       "type's method; the score is computed by the confirmed definition in every "
                                       "completed dataset (post-imputation scoring), never imputed on its own.")]
    rec.plan = rec.plan.with_changes(rationale=tuple(rat))
    return rec


def score_frames(defn: Any, completed: Sequence[pd.DataFrame], score_var: str, subscale: str | None = None
                 ) -> list[pd.DataFrame]:
    """Each completed dataset with the score column (re)computed from its completed items (core.scoring.score)."""
    from ..core.scoring import score

    out = []
    for f in completed:
        res = score(defn, lambda n, f=f: f[n], subscale)
        g = f.copy()
        g[score_var] = res.scores.to_numpy()
        out.append(g)
    return out


def passive_expr(defn: Any) -> Any:
    """The passive expression of a simple sum / mean score (plan.Expr), or refuse."""
    from .plan import Expr

    if defn.rule != "complete" or defn.aggregate not in ("sum", "mean") or defn.subscales:
        raise DesignRefusal("i02.score.definition", "passive scoring needs rule 'complete' and aggregate sum / mean")
    expr = None
    wsum = 0.0
    for it in defn.items:
        if it.ordinal_map is not None or it.structural_codes:
            raise DesignRefusal("i02.score.definition", f"{it.name}: category map or structural codes")
        x = Expr.var(it.name)
        if it.reverse:
            x = Expr.const(float(it.min) + float(it.max)) - x
        w = 1.0 if it.weight is None else float(it.weight)
        term = x if w == 1.0 else Expr.const(w) * x
        wsum += w
        expr = term if expr is None else expr + term
    return expr / wsum if defn.aggregate == "mean" else expr
