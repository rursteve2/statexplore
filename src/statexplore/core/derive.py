"""Derived variables and row filters, defined as specs (never free-text code).

Every operation has two implementations that must agree: `compute()` here
(pandas, for previews/overviews) and the R code in rbridge.codegen (executed
in the load script so View Code reproduces from the source file). Tests
assert the two match for every operation.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any, Callable

import numpy as np
import pandas as pd

DERIVE_OPS: dict[str, str] = {
    "mean_items": "Mean of items (allows some missing items)",
    "sum_items": "Sum of items (missing if any item is missing)",
    "recode": "Recode / collapse values",
    "log": "Natural log (values <= 0 become missing)",
    "sqrt": "Square root (values < 0 become missing)",
    "zscore": "Standardize (z-score)",
    "center": "Mean-center",
    "square": "Square",
    "binarize": "Binarize at a cutoff (1/0)",
    # v1.6.0 D02 / D04 (closed list; pandas twin here, R twin in rbridge.codegen)
    "reverse": "Reverse-score an item (declared min + max - value)",
    "scale_score": "Scale / subscale score from a confirmed scale definition",
    "group_mean": "Group (person / cluster) mean over the eligible rows",
    "center_grand": "Grand-mean centring over the eligible rows",
    "center_within": "Within-group centring (value - group mean)",
    "between_grand": "Between-group component (group mean - grand mean)",
    # v1.6.0 D01 x F08 (integration): factor scores of a stored EFA solution (core.factor_scores)
    "factor_score": "Factor score from a stored EFA solution (frozen weights, training means / SDs)",
}
MULTI_SOURCE_OPS = {"mean_items", "sum_items"}
# D02: one or more items; D04: one source plus a declared grouping key / eligible rows / weighting
MULTI_OR_ONE_OPS = {"scale_score", "factor_score"}
GROUP_OPS = {"group_mean", "center_within", "between_grand"}
SAMPLE_OPS = {"group_mean", "center_grand", "center_within", "between_grand"}
WEIGHTS = ("observation", "person")

FILTER_OPS: dict[str, str] = {
    "==": "equals", "!=": "does not equal", "<": "less than", "<=": "at most", ">": "greater than",
    ">=": "at least", "in": "is one of", "not_in": "is not one of", "is_missing": "is missing",
    "not_missing": "is not missing",
}
VALUELESS_FILTER_OPS = {"is_missing", "not_missing"}


class DeriveError(ValueError):
    pass


class DeriveRefused(DeriveError):
    """A typed refusal from a derivation (id from core.refusals); the dataset re-raises it as DerivedRefused."""

    def __init__(self, rid: str, detail: str = ""):
        from .refusals import Refused

        r = Refused(rid, detail)
        self.rid, self.detail, self.reason, self.alternative = rid, detail, r.reason, r.alternative
        super().__init__(str(r))


@dataclass
class DerivedSpec:
    name: str
    op: str
    sources: list[str]
    params: dict[str, Any] = field(default_factory=dict)
    label: str = ""

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        if self.op == "recode":
            d["params"] = dict(self.params, mapping=[list(m) for m in self.params.get("mapping", [])])
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "DerivedSpec":
        return cls(**d)

    def describe(self) -> str:
        src = ", ".join(self.sources)
        if self.op == "mean_items":
            return f"mean of [{src}] (at least {self.params['min_valid']} valid)"
        if self.op == "recode":
            pairs = ", ".join(f"{a}→{b}" for a, b in self.params["mapping"])
            other = "kept" if self.params.get("keep_other", True) else "set missing"
            return f"recode {src}: {pairs}; other values {other}"
        if self.op == "binarize":
            return f"1 if {src} {'>' if self.params.get('strict') else '>='} {self.params['cutoff']} else 0"
        return f"{self.op}({src})"


@dataclass
class FilterSpec:
    variable: str
    op: str
    value: Any = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "FilterSpec":
        return cls(**d)

    def describe(self) -> str:
        if self.op in VALUELESS_FILTER_OPS:
            return f"{self.variable} {FILTER_OPS[self.op]}"
        return f"{self.variable} {FILTER_OPS[self.op]} {self.value}"


# ---- validation ----------------------------------------------------------

def validate_derived(spec: DerivedSpec, n_sources_available: Callable[[str], bool]) -> None:
    if spec.op not in DERIVE_OPS:
        raise DeriveError(f"Unknown operation {spec.op!r}.")
    if not spec.name.strip():
        raise DeriveError("The new variable needs a name.")
    if not spec.sources:
        raise DeriveError("Choose at least one source variable.")
    for s in spec.sources:
        if spec.op != "scale_score" and not n_sources_available(s):   # scale items: checked per item type (scoring)
            raise DeriveError(f"Source {s!r} is not a numeric variable defined before this one.")
    if spec.op not in MULTI_SOURCE_OPS | MULTI_OR_ONE_OPS and len(spec.sources) != 1:
        raise DeriveError(f"{DERIVE_OPS[spec.op]} uses exactly one source variable.")
    if spec.op in MULTI_SOURCE_OPS and len(spec.sources) < 2:
        raise DeriveError("Choose at least two items.")
    p = spec.params
    if spec.op == "mean_items":
        k = p.get("min_valid")
        if not isinstance(k, int) or not 1 <= k <= len(spec.sources):
            raise DeriveError(f"Minimum valid items must be between 1 and {len(spec.sources)}.")
    if spec.op == "recode":
        mapping = p.get("mapping")
        if not mapping or not all(len(m) == 2 for m in mapping):
            raise DeriveError("Add at least one 'old → new' pair.")
        try:
            olds = [float(m[0]) for m in mapping]
            [None if m[1] is None else float(m[1]) for m in mapping]
        except (TypeError, ValueError):     # v1.6.0 D01: text in a recode map is refused, never evaluated
            raise DeriveRefused("d01.derive.free_formula", "recode values must be numeric codes") from None
        if len(set(olds)) != len(olds):
            raise DeriveError("Each old value may appear only once.")
        p["mapping"] = [[float(a), None if b is None else float(b)] for a, b in mapping]
        p.setdefault("keep_other", True)
    if spec.op == "binarize":
        if p.get("cutoff") is None:
            raise DeriveError("Binarize needs a cutoff.")
        p["cutoff"] = float(p["cutoff"])
        p["strict"] = bool(p.get("strict", False))
    if spec.op == "reverse":
        lo, hi = p.get("min"), p.get("max")
        if type(lo) not in (int, float) or type(hi) not in (int, float) or not (math.isfinite(lo) and
                                                                                 math.isfinite(hi)) or lo >= hi:
            raise DeriveRefused("d02.score.invalid_definition", "reverse scoring needs the declared item range "
                                "min < max (never the observed range)")
        if set(p) - {"min", "max"}:
            raise DeriveRefused("d02.score.inferred_direction", f"unexpected settings {sorted(set(p) - {'min', 'max'})}")
        p["min"], p["max"] = float(lo), float(hi)
    if spec.op in SAMPLE_OPS:
        _validate_sample_params(spec)
    if spec.op == "scale_score":
        from .scoring import ScaleDefinition

        d = ScaleDefinition.from_dict(p.get("definition"))
        sub = p.get("subscale")
        items = d.items_of(sub)
        if list(spec.sources) != items:
            raise DeriveRefused("d02.score.invalid_definition", "the score's sources must be the definition's items "
                                "in definition order")
        if set(p) - {"definition", "subscale"}:
            raise DeriveRefused("d02.score.auto_impute", f"unexpected settings {sorted(set(p) - {'definition', 'subscale'})}")
    if spec.op == "factor_score":
        from .factor_scores import check_solution

        if set(p) != {"solution", "solution_digest", "factor"}:
            raise DeriveRefused("d01.derive.factor_solution_mismatch", f"unexpected settings {sorted(p)}")
        check_solution(p["solution"], p["solution_digest"], spec.sources, p["factor"])


def _validate_sample_params(spec: "DerivedSpec") -> None:
    p = spec.params
    allowed = {"group", "eligible", "weight"}
    if set(p) - allowed:
        raise DeriveError(f"{DERIVE_OPS[spec.op]}: unknown settings {sorted(set(p) - allowed)}")
    if spec.op in GROUP_OPS or p.get("weight") == "person":
        if not isinstance(p.get("group"), str) or not p["group"]:
            raise DeriveError(f"{DERIVE_OPS[spec.op]} needs a grouping (person / cluster) variable.")
    if spec.op in ("center_grand", "between_grand"):
        if p.get("weight") not in WEIGHTS:
            raise DeriveError("Declare the grand-mean weighting: observation-weighted or person-weighted.")
    elig = p.get("eligible", [])
    if not isinstance(elig, list):
        raise DeriveError("Eligible rows must be a list of explicit conditions.")
    for f in elig:
        if not isinstance(f, dict) or set(f) != {"variable", "op", "value"} or f["op"] not in FILTER_OPS:
            raise DeriveError(f"Eligible-row condition {f!r} is not a declared filter condition.")
    p["eligible"] = [dict(f) for f in elig]


def eligible_mask(spec: "DerivedSpec", get: Callable[[str], pd.Series], index: pd.Index) -> pd.Series | None:
    """D04: the explicitly declared eligible rows (AND of the eligibility conditions; all rows when none), or None
    for an operation without a sample."""
    if spec.op not in SAMPLE_OPS:
        return None
    m = pd.Series(True, index=index)
    for f in spec.params.get("eligible") or []:
        m &= filter_mask(FilterSpec.from_dict(f), get(f["variable"]))
    return m


def _group_key(spec: "DerivedSpec", get: Callable[[str], pd.Series], use: pd.Series) -> pd.Series:
    g = get(spec.params["group"])
    sub = g[use]
    if sub.isna().any():
        raise DeriveRefused("d04.center.mixed_ids", f"{int(sub.isna().sum())} eligible row(s) have no group id")
    kinds = {type(v).__name__ for v in sub.to_numpy(dtype=object)}
    if len({"num" if k in ("int", "float", "float64", "int64", "bool") else k for k in kinds}) > 1:
        raise DeriveRefused("d04.center.mixed_ids", f"group ids of several types ({', '.join(sorted(kinds))})")
    return g


def _sample_compute(spec: "DerivedSpec", get: Callable[[str], pd.Series], x: pd.Series) -> pd.Series:
    p = spec.params
    e = eligible_mask(spec, get, x.index)
    ok = e & x.notna()
    out = pd.Series(np.nan, index=x.index)
    if spec.op == "center_grand" and p["weight"] == "observation":
        return (x - x[ok].mean()).where(e)
    g = _group_key(spec, get, e)
    ge = e & g.notna()
    gm_by = x[ok].groupby(g[ok], sort=False).mean()            # groups with >= 1 eligible observation
    gm = g[ge].map(gm_by).astype(float)
    if spec.op == "group_mean":
        out[ge] = gm
        return out
    if spec.op == "center_within":
        out[ge] = x[ge] - gm
        return out
    grand = x[ok].mean() if p["weight"] == "observation" else gm_by.mean()
    if spec.op == "center_grand":
        return (x - grand).where(e)
    out[ge] = gm - grand                                        # between_grand
    return out


def derive_flags(spec: "DerivedSpec", get: Callable[[str], pd.Series], index: pd.Index) -> list[dict[str, Any]]:
    """Declared warnings of a derivation (never refusals): d04.center.singleton, d02.score.out_of_range (reverse)."""
    out: list[dict[str, Any]] = []
    if spec.op == "scale_score":
        from .scoring import ScaleDefinition, score

        return score(ScaleDefinition.from_dict(spec.params["definition"]), get, spec.params.get("subscale")).flags
    if spec.op in GROUP_OPS or (spec.op in SAMPLE_OPS and spec.params.get("weight") == "person"):
        x = pd.to_numeric(get(spec.sources[0]), errors="coerce").astype(float)
        e = eligible_mask(spec, get, index)
        ok = e & x.notna()
        g = get(spec.params["group"])
        sizes = x[ok].groupby(g[ok], sort=False).size()
        single = [v for v, k in sizes.items() if k == 1]
        if single:
            out.append({"id": "d04.center.singleton", "groups": len(single),
                        "detail": f"{len(single)} group(s) with one eligible observation (within value 0)"})
    if spec.op == "reverse":
        x = pd.to_numeric(get(spec.sources[0]), errors="coerce").astype(float)
        bad = x.notna() & ((x < spec.params["min"]) | (x > spec.params["max"]))
        if bad.any():
            out.append({"id": "d02.score.out_of_range", "rows": [int(i) for i in x.index[bad]],
                        "detail": f"{int(bad.sum())} value(s) outside [{spec.params['min']:g}, {spec.params['max']:g}] "
                                  "set missing (not clipped)"})
    return out


# ---- computation (Python twin of the R code in codegen) ------------------

def compute(spec: DerivedSpec, get: Callable[[str], pd.Series]) -> pd.Series:
    if spec.op == "scale_score":       # items may be text (ordinal category ids): never coerced here
        from .scoring import ScaleDefinition, score

        return score(ScaleDefinition.from_dict(spec.params["definition"]), get, spec.params.get("subscale")).scores
    cols = [pd.to_numeric(get(s), errors="coerce").astype(float) for s in spec.sources]
    x = cols[0]
    p = spec.params
    if spec.op == "mean_items":
        m = pd.concat(cols, axis=1)
        n_valid = m.notna().sum(axis=1)
        out = m.mean(axis=1, skipna=True)
        return out.where(n_valid >= p["min_valid"])
    if spec.op == "sum_items":
        return pd.concat(cols, axis=1).sum(axis=1, skipna=False, min_count=len(cols))
    if spec.op == "log":
        return x.where(x > 0).pipe(np.log)
    if spec.op == "sqrt":
        return x.where(x >= 0).pipe(np.sqrt)
    if spec.op == "zscore":
        return (x - x.mean()) / x.std(ddof=1)
    if spec.op == "center":
        return x - x.mean()
    if spec.op == "square":
        return x ** 2
    if spec.op == "binarize":
        hit = x > p["cutoff"] if p["strict"] else x >= p["cutoff"]
        return hit.astype(float).where(x.notna())
    if spec.op == "reverse":
        inside = (x >= p["min"]) & (x <= p["max"])
        return (p["min"] + p["max"] - x).where(inside)
    if spec.op in SAMPLE_OPS:
        return _sample_compute(spec, get, x)
    if spec.op == "factor_score":
        from .factor_scores import compute_scores

        return compute_scores(p["solution"], p["factor"], cols)
    if spec.op == "scale_score":
        from .scoring import ScaleDefinition, score

        d = ScaleDefinition.from_dict(p["definition"])
        return score(d, get, p.get("subscale")).scores
    if spec.op == "recode":
        lookup = {a: (np.nan if b is None else b) for a, b in p["mapping"]}
        mapped = x.map(lambda v: lookup.get(v, np.nan) if v in lookup else (v if p["keep_other"] else np.nan))
        return mapped.astype(float)
    raise DeriveError(f"Unknown operation {spec.op!r}.")


def filter_mask(f: FilterSpec, col: pd.Series) -> pd.Series:
    """True = keep. Comparisons involving missing values drop the row (like dplyr::filter)."""
    if f.op == "is_missing":
        return col.isna()
    if f.op == "not_missing":
        return col.notna()
    if f.op in ("in", "not_in"):
        values = list(f.value)
        hit = col.isin(values) & col.notna()
        return hit if f.op == "in" else (~col.isin(values)) & col.notna()
    v = f.value
    ops = {"==": col.eq, "!=": col.ne, "<": col.lt, "<=": col.le, ">": col.gt, ">=": col.ge}
    if f.op not in ops:
        raise DeriveError(f"Unknown filter operator {f.op!r}.")
    return ops[f.op](v).fillna(False).astype(bool) & col.notna()
