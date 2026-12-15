"""D02 (v1.6.0): questionnaire scale definitions and scoring.

A ScaleDefinition is immutable and versioned. It declares, per item, the valid range (numeric) or an explicit
category-id -> score map (ordinal), the reverse flag (declared, never inferred), an optional weight (all items or
none), structural (not applicable) codes; and, for the scale, subscales, the rule (complete / min_answered with a count
or a proportion), the aggregate (sum / mean / prorated_sum) and the structural rule. Scores are produced as D01
derived variables (op "scale_score", core.derive) bound to the definition's version and digest.

Per respondent i and item j the cell is: structural (value in the item's structural codes), missing, out_of_range
(numeric outside [min, max]; category not in the map) or answered. Out-of-range values are excluded and flagged, never
clipped. k_i = k minus the structural cells when structural_rule = exclude_from_denominator; a_i = answered cells.
complete: scored iff a_i == k_i > 0; min_answered: a_i >= count, or a_i >= ceil(p k_i) (computed as
ceil(p k_i - 1e-12)). sum = sum w x'; mean = sum w x' / sum_answered w; prorated_sum = (sum_applicable w /
sum_answered w) sum w x' (unweighted: k_i / a_i sum x'). a_i == 0 or k_i == 0: no score (reason zero_answered), never a
division by zero. Reverse: x' = min + max - x with the DECLARED range; ordinal: the explicit map by category id.

Structural codes are matched on the analysis values (user-missing codes are already missing there, in Python and in
the generated R alike); a structural code that the source declares user-missing is refused (`validate_for_dataset`).
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import math
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Callable

import numpy as np
import pandas as pd

from .derive import DeriveRefused

if TYPE_CHECKING:   # pragma: no cover
    from .dataset import Dataset

SCALE_SCHEMA = "sx-scale-definition/1"
RULES = ("complete", "min_answered")
AGGREGATES = ("sum", "mean", "prorated_sum")
STRUCTURAL_RULES = ("count_as_missing", "exclude_from_denominator")
_AUTO_KEYS = ("impute", "imputation", "drop_items", "auto_drop", "auto_delete", "fill_missing")
_INFER_KEYS = ("infer_direction", "direction_from_correlation", "auto_reverse")


def _refuse(rid: str, detail: str = "") -> None:
    raise DeriveRefused(rid, detail)


def _finite(v: Any) -> bool:
    return type(v) in (int, float) and math.isfinite(v)


@dataclass(frozen=True)
class ItemDef:
    name: str
    min: float | None = None
    max: float | None = None
    reverse: bool = False
    weight: float | None = None
    structural_codes: tuple[float, ...] = ()
    ordinal_map: dict[str, float] | None = None      # category id (exact text) -> score

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "min": self.min, "max": self.max, "reverse": self.reverse, "weight": self.weight,
                "structural_codes": list(self.structural_codes),
                "ordinal_map": dict(self.ordinal_map) if self.ordinal_map is not None else None}


@dataclass(frozen=True)
class ScaleDefinition:
    name: str
    version: int
    items: tuple[ItemDef, ...]
    rule: str
    aggregate: str
    structural_rule: str = "count_as_missing"
    min_answered: dict[str, Any] | None = None
    subscales: dict[str, tuple[str, ...]] = field(default_factory=dict)
    created: str = ""
    confirmed_by_user: bool = False
    schema: str = SCALE_SCHEMA

    # -- construction --
    @classmethod
    def from_simple(cls, name: str, d: dict[str, Any], *, version: int = 1, confirmed: bool = False,
                    subscales: dict[str, list[str]] | None = None) -> "ScaleDefinition":
        """The compact declared form (PF105 definitions.json): items, range, reverse (item list), weights, rule,
        min_answered, aggregate, structural_codes, structural_rule, ordinal_map."""
        for k in d:
            if k in _AUTO_KEYS:
                _refuse("d02.score.auto_impute", f"setting {k!r}")
            if k in _INFER_KEYS:
                _refuse("d02.score.inferred_direction", f"setting {k!r}")
        known = {"items", "range", "reverse", "weights", "rule", "min_answered", "aggregate", "structural_codes",
                 "structural_rule", "ordinal_map", "ranges"}
        if set(d) - known:
            _refuse("d02.score.invalid_definition", f"unknown settings {sorted(set(d) - known)}")
        rev = d.get("reverse", [])
        if not isinstance(rev, list):
            _refuse("d02.score.inferred_direction", f"reverse must list the reversed items explicitly, got {rev!r}")
        rng = d.get("range")
        ranges = d.get("ranges") or {}
        weights = d.get("weights")
        omap = d.get("ordinal_map") or {}
        items = []
        for j in d.get("items") or []:
            lo, hi = (ranges.get(j) or rng or (None, None)) if j not in omap else (None, None)
            items.append(ItemDef(j, lo, hi, j in rev, None if weights is None else weights.get(j, None),
                                 tuple(float(c) for c in (d.get("structural_codes") or {}).get(j, [])),
                                 omap.get(j)))
        unknown_rev = [r for r in rev if r not in (d.get("items") or [])]
        if unknown_rev:
            _refuse("d02.score.invalid_definition", f"reversed items not in the scale: {unknown_rev}")
        if weights is not None and set(weights) - set(d.get("items") or []):
            _refuse("d02.score.invalid_definition", f"weights for items not in the scale: "
                                                    f"{sorted(set(weights) - set(d.get('items') or []))}")
        out = cls(name, version, tuple(items), d.get("rule", ""), d.get("aggregate", ""),
                  d.get("structural_rule", "count_as_missing"), d.get("min_answered"),
                  {k: tuple(v) for k, v in (subscales or {}).items()},
                  _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"), confirmed)
        out.validate()
        return out

    def validate(self) -> None:
        if not str(self.name).strip():
            _refuse("d02.score.invalid_definition", "the scale needs a name")
        if not isinstance(self.version, int) or self.version < 1:
            _refuse("d02.score.invalid_definition", "version must be a positive integer")
        names = [i.name for i in self.items]
        if not names:
            _refuse("d02.score.invalid_definition", "no items")
        dup = sorted({n for n in names if names.count(n) > 1})
        if dup:
            _refuse("d02.score.duplicate_item", ", ".join(dup))
        for sub, its in self.subscales.items():
            d2 = sorted({n for n in its if list(its).count(n) > 1})
            if d2:
                _refuse("d02.score.duplicate_item", f"subscale {sub!r}: {', '.join(d2)}")
            missing = [n for n in its if n not in names]
            if missing or not its:
                _refuse("d02.score.invalid_definition", f"subscale {sub!r} lists items not in the scale: {missing}")
        for it in self.items:
            if not isinstance(it.reverse, bool):
                _refuse("d02.score.inferred_direction", f"{it.name}: reverse must be declared true / false")
            if it.ordinal_map is not None:
                if not it.ordinal_map or not all(isinstance(k, str) and _finite(v) for k, v in it.ordinal_map.items()):
                    _refuse("d02.score.invalid_definition", f"{it.name}: the category map needs category ids (text) "
                                                            "mapped to finite scores")
                if it.reverse:
                    _refuse("d02.score.invalid_definition", f"{it.name}: an ordinal item is reversed by its explicit "
                                                            "category map, not by the reverse flag")
            elif not (_finite(it.min) and _finite(it.max) and it.min < it.max):
                _refuse("d02.score.invalid_definition", f"{it.name}: declare the valid range min < max")
            if any(not _finite(c) for c in it.structural_codes):
                _refuse("d02.score.invalid_definition", f"{it.name}: structural codes must be numbers")
            if it.ordinal_map is None and any(it.min <= c <= it.max for c in it.structural_codes):
                _refuse("d02.score.invalid_definition", f"{it.name}: a structural code lies inside the valid range")
        ws = [it.weight for it in self.items]
        if any(w is not None for w in ws) and any(w is None for w in ws):
            _refuse("d02.score.weights_implicit", "weights declared for some items only: "
                    + ", ".join(it.name for it in self.items if it.weight is None) + " have none")
        if any(w is not None and not (_finite(w) and w > 0) for w in ws):
            _refuse("d02.score.invalid_definition", "weights must be finite and > 0 (a zero weight would drop an item)")
        if self.rule not in RULES:
            _refuse("d02.score.invalid_definition", f"rule must be one of {RULES}")
        if self.aggregate not in AGGREGATES:
            _refuse("d02.score.invalid_definition", f"aggregate must be one of {AGGREGATES}")
        if self.structural_rule not in STRUCTURAL_RULES:
            _refuse("d02.score.invalid_definition", f"structural rule must be one of {STRUCTURAL_RULES}")
        ma = self.min_answered
        if self.rule == "complete":
            if ma not in (None, {}):
                _refuse("d02.score.invalid_definition", "a complete-case rule takes no minimum answered")
        else:
            ok = isinstance(ma, dict) and len(ma) == 1 and (
                ("count" in ma and type(ma["count"]) is int and ma["count"] >= 1) or
                ("proportion" in ma and _finite(ma["proportion"]) and 0 < ma["proportion"] <= 1))
            if not ok:
                _refuse("d02.score.invalid_definition", "declare the minimum answered as {'count': c >= 1} or "
                                                        "{'proportion': 0 < p <= 1}")
            if self.aggregate == "sum":
                _refuse("d02.score.invalid_definition", "a plain sum over different numbers of answered items is not "
                                                        "comparable: use the mean or the prorated sum")

    # -- identity --
    def to_dict(self) -> dict[str, Any]:
        return {"schema": self.schema, "name": self.name, "version": self.version,
                "items": [i.to_dict() for i in self.items], "rule": self.rule, "aggregate": self.aggregate,
                "structural_rule": self.structural_rule, "min_answered": self.min_answered,
                "subscales": {k: list(v) for k, v in self.subscales.items()}, "created": self.created,
                "confirmed_by_user": self.confirmed_by_user}

    @classmethod
    def from_dict(cls, d: Any) -> "ScaleDefinition":
        if not isinstance(d, dict) or d.get("schema") != SCALE_SCHEMA:
            _refuse("d02.score.invalid_definition", f"scale definition schema "
                    f"{d.get('schema') if isinstance(d, dict) else None!r} is not readable by this version")
        known = {"schema", "name", "version", "items", "rule", "aggregate", "structural_rule", "min_answered",
                 "subscales", "created", "confirmed_by_user"}
        if set(d) - known:
            _refuse("d02.score.invalid_definition", f"unknown fields {sorted(set(d) - known)}")
        items = []
        for i in d["items"]:
            if set(i) - {"name", "min", "max", "reverse", "weight", "structural_codes", "ordinal_map"}:
                _refuse("d02.score.invalid_definition", f"unknown item fields {sorted(i)}")
            items.append(ItemDef(i["name"], i.get("min"), i.get("max"), i.get("reverse", False), i.get("weight"),
                                 tuple(i.get("structural_codes") or ()), i.get("ordinal_map")))
        out = cls(d["name"], d["version"], tuple(items), d["rule"], d["aggregate"], d.get("structural_rule", ""),
                  d.get("min_answered"), {k: tuple(v) for k, v in (d.get("subscales") or {}).items()},
                  d.get("created", ""), bool(d.get("confirmed_by_user", False)))
        out.validate()
        return out

    def digest(self) -> str:
        body = {k: v for k, v in self.to_dict().items() if k not in ("created", "confirmed_by_user")}
        return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                                         allow_nan=False).encode("utf-8")).hexdigest()

    def items_of(self, subscale: str | None) -> list[str]:
        if subscale is None:
            return [i.name for i in self.items]
        if subscale not in self.subscales:
            _refuse("d02.score.invalid_definition", f"unknown subscale {subscale!r}")
        return list(self.subscales[subscale])

    def item(self, name: str) -> ItemDef:
        return next(i for i in self.items if i.name == name)


# ---- scoring ---------------------------------------------------------------------------------------------------------

@dataclass
class ScoreResult:
    scores: pd.Series
    audit: pd.DataFrame
    flags: list[dict[str, Any]]


ANSWERED, MISSING, STRUCTURAL, OUT_OF_RANGE = "answered", "missing", "structural", "out_of_range"


def _classify(it: ItemDef, col: pd.Series) -> tuple[np.ndarray, np.ndarray]:
    """(class per row, scored value x' per row (nan unless answered))."""
    n = len(col)
    cls = np.full(n, MISSING, dtype=object)
    val = np.full(n, np.nan)
    if it.ordinal_map is not None:
        for i, v in enumerate(col.to_numpy(dtype=object)):
            if v is None or v is pd.NA or (isinstance(v, float) and math.isnan(v)):
                continue
            key = v if isinstance(v, str) else None
            if key is not None and key in it.ordinal_map:
                cls[i], val[i] = ANSWERED, float(it.ordinal_map[key])
            else:
                cls[i] = OUT_OF_RANGE
        return cls, val
    x = pd.to_numeric(col, errors="coerce").to_numpy(dtype=float)
    present = ~np.isnan(x)
    struct = present & np.isin(x, np.asarray(it.structural_codes, dtype=float)) if it.structural_codes else \
        np.zeros(n, dtype=bool)
    oor = present & ~struct & ((x < it.min) | (x > it.max))
    ans = present & ~struct & ~oor
    cls[struct], cls[oor], cls[ans] = STRUCTURAL, OUT_OF_RANGE, ANSWERED
    val[ans] = (it.min + it.max - x[ans]) if it.reverse else x[ans]
    return cls, val


def score(defn: ScaleDefinition, get: Callable[[str], pd.Series], subscale: str | None = None) -> ScoreResult:
    names = defn.items_of(subscale)
    its = [defn.item(n) for n in names]
    cols = [get(n) for n in names]
    index = cols[0].index
    k = len(its)
    cls = np.empty((len(index), k), dtype=object)
    val = np.full((len(index), k), np.nan)
    for j, (it, c) in enumerate(zip(its, cols)):
        cls[:, j], val[:, j] = _classify(it, c)
    w = np.array([1.0 if it.weight is None else float(it.weight) for it in its])
    ans = cls == ANSWERED
    struct = cls == STRUCTURAL
    excl = defn.structural_rule == "exclude_from_denominator"
    k_i = k - struct.sum(axis=1) if excl else np.full(len(index), k)
    a_i = ans.sum(axis=1)
    if defn.rule == "complete":
        ok = a_i == k_i
    elif "count" in defn.min_answered:
        ok = a_i >= int(defn.min_answered["count"])
    else:
        need = np.ceil(float(defn.min_answered["proportion"]) * k_i - 1e-12)
        ok = a_i >= need
    zero = (a_i == 0) | (k_i == 0)
    scored = ok & ~zero
    wx = np.where(ans, val * w, 0.0)
    swx = wx.sum(axis=1)
    sw_ans = np.where(ans, w, 0.0).sum(axis=1)
    applicable = ~struct if excl else np.ones_like(ans)
    sw_app = np.where(applicable, w, 0.0).sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        if defn.aggregate == "sum":
            s = swx
        elif defn.aggregate == "mean":
            s = swx / sw_ans
        else:
            s = sw_app / sw_ans * swx
    scores = pd.Series(np.where(scored, s, np.nan), index=index, dtype=float)
    reason = np.where(zero, "zero_answered", np.where(scored, "", "below_minimum_answered"))

    def items_with(mask_row: np.ndarray) -> str:
        return ";".join(n for n, m in zip(names, mask_row) if m)

    audit = pd.DataFrame({
        "row": np.asarray(index), "k": k, "k_i": k_i.astype(int), "a_i": a_i.astype(int),
        "n_missing": (cls == MISSING).sum(axis=1).astype(int), "n_structural": struct.sum(axis=1).astype(int),
        "n_out_of_range": (cls == OUT_OF_RANGE).sum(axis=1).astype(int),
        "out_of_range_items": [items_with(r) for r in cls == OUT_OF_RANGE],
        "structural_items": [items_with(r) for r in struct], "missing_items": [items_with(r) for r in cls == MISSING],
        "score": scores.to_numpy(), "reason": reason})
    flags: list[dict[str, Any]] = []
    n_oor = int((cls == OUT_OF_RANGE).any(axis=1).sum())
    if n_oor:
        flags.append({"id": "d02.score.out_of_range", "rows": n_oor,
                      "detail": f"{int((cls == OUT_OF_RANGE).sum())} value(s) in {n_oor} row(s) outside the declared "
                                "range / category map: excluded, never clipped"})
    if zero.any():
        flags.append({"id": "d02.score.zero_answered", "rows": int(zero.sum()),
                      "detail": f"{int(zero.sum())} respondent(s) with no answered item: no score"})
    if excl and struct.any():
        flags.append({"id": "d02.score.structural_item", "rows": int(struct.any(axis=1).sum()),
                      "detail": f"{int(struct.sum())} structural cell(s) left out of the denominator"})
    base = scored if scored.any() else np.ones(len(index), dtype=bool)
    for j, n in enumerate(names):
        v = val[base & ans[:, j], j]
        if not ans[:, j].any():
            flags.append({"id": "d02.score.all_missing_item", "item": n, "detail": f"{n}: no answered value"})
        elif len(v) and np.nanmax(v) == np.nanmin(v):
            flags.append({"id": "d02.score.zero_variance_item", "item": n,
                          "detail": f"{n}: zero variance in the scored sample"})
    rng = {(it.max - it.min) for it in its if it.ordinal_map is None}
    if len(rng) > 1 or (rng and any(it.ordinal_map is not None for it in its)):
        flags.append({"id": "d02.score.inconsistent_scoring", "detail": "items have different declared ranges or mix "
                      "numeric and category-mapped scoring"})
    return ScoreResult(scores, audit, flags)


def validate_for_dataset(ds: "Dataset", defn: ScaleDefinition) -> None:
    """Item variables exist, numeric items are numeric, category maps name observed or declared categories only as
    text ids, and no structural code is a user-missing code of the source (see module docstring)."""
    from .variables import Storage

    for it in defn.items:
        if it.name not in ds.variables:
            _refuse("d02.score.invalid_definition", f"item {it.name!r} is not a variable of this dataset")
        v = ds.var(it.name)
        if it.ordinal_map is None and v.storage is not Storage.NUMERIC:
            _refuse("d02.score.invalid_definition", f"{it.name} is not numeric: declare a category map instead")
        if it.ordinal_map is not None and v.storage is Storage.NUMERIC:
            _refuse("d02.score.invalid_definition", f"{it.name} is numeric: declare its valid range (category maps "
                                                    "are for text category ids)")
        for c in it.structural_codes:
            if ds.is_user_missing_value(v, c):
                _refuse("d02.score.invalid_definition", f"{it.name}: structural code {c:g} is declared user-missing in "
                                                        "the source; remove it from the user-missing values first")


# ---- dataset integration (versioned definitions, scores as D01 derived variables) -------------------------------------

def register_definition(ds: "Dataset", defn: ScaleDefinition) -> ScaleDefinition:
    """Keep `defn` as the next version of its scale (versions are immutable; an identical definition is not stored
    twice). Returns the stored definition (its version set to the next free number)."""
    from dataclasses import replace

    validate_for_dataset(ds, defn)
    versions = ds.scales.setdefault(defn.name, [])
    for old in versions:
        if replace(old, version=defn.version).digest() == defn.digest():
            return old
    stored = replace(defn, version=max((d.version for d in versions), default=0) + 1)
    stored.validate()
    versions.append(stored)
    return stored


def definition(ds: "Dataset", name: str, version: int | None = None) -> ScaleDefinition:
    versions = ds.scales.get(name) or []
    hit = [d for d in versions if version is None or d.version == version]
    if not hit:
        _refuse("d02.score.invalid_definition", f"no stored definition {name!r}" + (f" v{version}" if version else ""))
    return hit[-1]


def score_to_variable(ds: "Dataset", defn: ScaleDefinition, out_name: str, *, subscale: str | None = None,
                      confirmed: bool = False, cancel: Any = None) -> Any:
    """Score a STORED definition into a new derived variable (op scale_score) whose lineage node records the scale,
    version and definition digest. Returns the VariableMeta."""
    from .derive import DerivedSpec
    from .variables import Measure

    if defn not in (ds.scales.get(defn.name) or []):
        _refuse("d02.score.invalid_definition", "score only a stored (confirmed) definition version")
    validate_for_dataset(ds, defn)
    spec = DerivedSpec(out_name, "scale_score", defn.items_of(subscale),
                       {"definition": defn.to_dict(), "subscale": subscale},
                       label=f"{defn.name} v{defn.version}" + (f" / {subscale}" if subscale else "") + f" ({defn.aggregate})")
    return ds.add_derived(spec, Measure.CONTINUOUS, confirmed=confirmed, cancel=cancel,
                          extra={"scale": defn.name, "scale_version": defn.version,
                                 "definition_digest": defn.digest(), "subscale": subscale})
