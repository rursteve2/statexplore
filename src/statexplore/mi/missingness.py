"""Typed per-cell missingness of an exact frozen data view, and the Overview diagnostics (v1.5.0, M01 / M02).

A `FrozenView` binds every later step (MCAR test, imputation plan, imputation set) to the exact rows and values that
were seen: the dataset's content and view identities (core.identity), the selected variables with their coding, the
row identities in order, the per-cell states and the applicability mask. `verify_current` refuses a view whose dataset
changed since (capability `mi.view.stale`).

Cell states (predeclared, tests/fixtures/v150/mi_predeclared_defaults.json), precedence top-down:

* STRUCTURAL - a missing value in a not-applicable cell (per-cell `StructuralRule`) or a value equal to a declared
  structural code. Never imputed; excluded from the eligible denominator (both denominators are reported).
* DECLARED   - a value equal to a declared missing code: the dataset's own user-missing definitions (SPSS values /
  ranges, `Dataset.user_missing_mask`) plus codes declared explicitly in the `MissingSpec`. A sentinel such as 999
  is missing ONLY when declared.
* INVALID    - a nonfinite numeric value (inf / -inf). Never imputed automatically.
* BLANK      - system missing (empty cell, NaN).
* OBSERVED   - everything else. An observed value in a not-applicable cell stays observed and is counted as an
  inconsistency (`observed_not_applicable`).

Nothing here classifies a missingness mechanism: patterns, co-missingness and observed-vs-missing comparisons
describe the observed data (exploratory; MAR and MNAR cannot be distinguished from observed data alone).
Numbers are unrounded; display goes through `statexplore.core.numfmt`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any, Iterable, Mapping

import numpy as np
import pandas as pd

from ..core.identity import canonical, content_id, digest, view_id
from ..core.variables import CATEGORICAL, Measure, Role, Storage
from ..core import numfmt
from ..core.numfmt import fmt_num
from . import defaults as D
from .capabilities import MIRefusal

VIEW_SCHEMA = "sx-mi-view/1"
MECHANISM_CAVEAT = ("Missingness patterns, co-missingness and observed-versus-missing comparisons describe the observed "
                    "data only. They cannot establish whether data are MCAR, MAR or MNAR: MAR and MNAR cannot be "
                    "distinguished from the observed data alone, and no test proves MCAR.")
COMPARISON_CAVEAT = ("Exploratory comparisons of rows where a variable is missing versus observed; not a test of the "
                     "missingness mechanism. Several comparisons are made: raw and Holm-adjusted p are shown together.")


class CellState(IntEnum):
    OBSERVED = 0
    BLANK = 1
    DECLARED = 2
    INVALID = 3
    STRUCTURAL = 4


MISSING_STATES = (CellState.BLANK, CellState.DECLARED, CellState.INVALID)     # eligible missing (imputable if valid)
KEY_ROLES = {Role.ID: "id", Role.TIME: "time", Role.CLUSTER: "cluster"}
DESIGN_KEY_KINDS = ("weight", "strata", "psu", "id", "time", "cluster")


# ---- specification ------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class StructuralRule:
    """Cells of `variable` are NOT applicable in rows where `condition_variable <op> value` holds (FilterSpec operators;
    a comparison with a missing condition value does not hold, so such cells stay applicable)."""

    variable: str
    condition_variable: str
    op: str
    value: Any = None

    def to_dict(self) -> dict[str, Any]:
        return {"variable": self.variable, "condition_variable": self.condition_variable, "op": self.op,
                "value": list(self.value) if isinstance(self.value, (list, tuple)) else self.value}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "StructuralRule":
        v = d.get("value")
        return cls(d["variable"], d["condition_variable"], d["op"], tuple(v) if isinstance(v, list) else v)

    def describe(self) -> str:
        return f"{self.variable} not applicable where {self.condition_variable} {self.op} {self.value!r}"


def _codes(m: Mapping[str, Iterable[Any]] | None) -> tuple[tuple[str, tuple[Any, ...]], ...]:
    out = []
    for k, vals in sorted((m or {}).items()):
        vs = tuple(vals)
        for v in vs:
            if isinstance(v, bool) or not isinstance(v, (int, float, str)):
                raise MIRefusal("mi.view.invalid_rule", f"code {v!r} of {k!r} is not a number or text")
            if isinstance(v, float) and not math.isfinite(v):
                raise MIRefusal("mi.view.invalid_rule", f"code {v!r} of {k!r} is not finite")
        out.append((str(k), vs))
    return tuple(out)


@dataclass(frozen=True)
class MissingSpec:
    """Explicit missing-data declarations for the MI workspace (on top of the dataset's own user-missing codes)."""

    declared_codes: tuple[tuple[str, tuple[Any, ...]], ...] = ()
    structural_codes: tuple[tuple[str, tuple[Any, ...]], ...] = ()
    structural_rules: tuple[StructuralRule, ...] = ()

    @classmethod
    def make(cls, declared: Mapping[str, Iterable[Any]] | None = None,
             structural_codes: Mapping[str, Iterable[Any]] | None = None,
             rules: Iterable[StructuralRule] = ()) -> "MissingSpec":
        return cls(_codes(declared), _codes(structural_codes), tuple(rules))

    def declared(self, name: str) -> tuple[Any, ...]:
        return dict(self.declared_codes).get(name, ())

    def structural(self, name: str) -> tuple[Any, ...]:
        return dict(self.structural_codes).get(name, ())

    def to_dict(self) -> dict[str, Any]:
        return {"declared_codes": [[k, list(v)] for k, v in self.declared_codes],
                "structural_codes": [[k, list(v)] for k, v in self.structural_codes],
                "structural_rules": [r.to_dict() for r in self.structural_rules]}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "MissingSpec":
        return cls(tuple((k, tuple(v)) for k, v in d.get("declared_codes", [])),
                   tuple((k, tuple(v)) for k, v in d.get("structural_codes", [])),
                   tuple(StructuralRule.from_dict(r) for r in d.get("structural_rules", [])))


# ---- frozen view --------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class VariableInfo:
    name: str
    alias: str
    display_name: str
    measure: str            # core.variables.Measure value
    storage: str            # core.variables.Storage value
    role: str               # core.variables.Role value, or a declared design key kind ("weight", "strata", "psu")
    levels: tuple[Any, ...] | None     # categorical: codes in the declared order (Dataset.levels); else None
    level_labels: tuple[str, ...] | None

    @property
    def is_categorical(self) -> bool:
        return Measure(self.measure) in CATEGORICAL

    @property
    def is_key(self) -> bool:
        return self.role in DESIGN_KEY_KINDS

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "alias": self.alias, "display_name": self.display_name, "measure": self.measure,
                "storage": self.storage, "role": self.role,
                "levels": list(self.levels) if self.levels is not None else None,
                "level_labels": list(self.level_labels) if self.level_labels is not None else None}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "VariableInfo":
        return cls(d["name"], d["alias"], d["display_name"], d["measure"], d["storage"], d["role"],
                   tuple(d["levels"]) if d.get("levels") is not None else None,
                   tuple(d["level_labels"]) if d.get("level_labels") is not None else None)


def _freeze_array(a: np.ndarray) -> np.ndarray:
    a = np.array(a, copy=True)
    a.flags.writeable = False
    return a


@dataclass(frozen=True, eq=False)
class FrozenView:
    """The exact view the MI service works on. `values` holds the analysis values of OBSERVED cells (every other cell is
    missing); `states` the CellState codes; `applicable` the per-cell applicability mask; `row_ids` the dataset row
    labels (raw index) in view order and `row_positions` their 1-based positions in the imported data."""

    variables: tuple[VariableInfo, ...]
    row_ids: np.ndarray
    row_positions: np.ndarray
    values: pd.DataFrame
    states: np.ndarray
    applicable: np.ndarray
    spec: MissingSpec
    content_id: str
    view_id: str
    part: str
    flow: dict[str, Any]
    membership: dict[str, Any]
    design_keys: tuple[tuple[str, str], ...] = ()
    view_hash: str = field(default="")

    # -- lookups
    @property
    def names(self) -> list[str]:
        return [v.name for v in self.variables]

    @property
    def n_rows(self) -> int:
        return int(len(self.row_ids))

    def var(self, name: str) -> VariableInfo:
        for v in self.variables:
            if v.name == name:
                return v
        raise MIRefusal("mi.view.unknown_variable", repr(name))

    def index(self, name: str) -> int:
        return self.names.index(self.var(name).name)

    def state(self, name: str) -> np.ndarray:
        return self.states[:, self.index(name)]

    def missing_mask(self, name: str) -> np.ndarray:
        """Eligible missing cells (blank, declared, invalid) of `name`."""
        s = self.state(name)
        return (s == CellState.BLANK) | (s == CellState.DECLARED) | (s == CellState.INVALID)

    def describe(self) -> dict[str, Any]:
        return {"schema": VIEW_SCHEMA, "view_hash": self.view_hash, "content_id": self.content_id,
                "view_id": self.view_id, "part": self.part, "n_rows": self.n_rows,
                "variables": [v.to_dict() for v in self.variables], "spec": self.spec.to_dict(),
                "flow": self.flow, "membership": self.membership, "design_keys": [list(k) for k in self.design_keys],
                "row_ids_sha256": _ids_sha(self.row_ids)}

    def verify_current(self, ds: Any) -> None:
        """Refuse (mi.view.stale) when the dataset no longer has the content / view identity this view was frozen from."""
        if content_id(ds) != self.content_id or view_id(ds) != self.view_id:
            raise MIRefusal("mi.view.stale")

    def is_current(self, ds: Any) -> bool:
        try:
            self.verify_current(ds)
        except MIRefusal:
            return False
        return True


def _ids_sha(ids: np.ndarray) -> str:
    import hashlib

    return hashlib.sha256(np.asarray(ids, dtype="<i8").tobytes()).hexdigest()


def _hash_view(v: FrozenView) -> str:
    import hashlib

    h = hashlib.sha256()
    h.update(canonical([VIEW_SCHEMA, v.content_id, v.view_id, v.part, [x.to_dict() for x in v.variables],
                        v.spec.to_dict(), [list(k) for k in v.design_keys]]).encode("utf-8"))
    h.update(np.asarray(v.row_ids, dtype="<i8").tobytes())
    h.update(np.asarray(v.row_positions, dtype="<i8").tobytes())
    h.update(np.ascontiguousarray(v.states, dtype="<i1").tobytes())
    h.update(np.packbits(np.ascontiguousarray(v.applicable, dtype=bool)).tobytes())
    from ..core.identity import _column_bytes   # typed, bit-exact value encoding (the dataset identity's own)

    for c in v.values.columns:
        sub = hashlib.sha256()
        kind = _column_bytes(v.values[c].reset_index(drop=True), sub)
        h.update(canonical([str(c), kind, sub.hexdigest()]).encode("utf-8"))
    return h.hexdigest()


def _same(col: pd.Series, codes: tuple[Any, ...]) -> np.ndarray:
    """Cells of `col` equal to one of `codes` (numbers compared as floats; text exactly; missing never equal)."""
    out = np.zeros(len(col), dtype=bool)
    if not codes:
        return out
    if pd.api.types.is_numeric_dtype(col):
        fl = col.to_numpy(dtype="float64", na_value=np.nan)
        for c in codes:
            if not isinstance(c, str):
                out |= fl == float(c)
        return out
    vals = col.to_numpy(dtype=object)
    for i, v in enumerate(vals):
        if v is None or v is pd.NA or (isinstance(v, float) and v != v):
            continue
        out[i] = any(v == c for c in codes if isinstance(c, str))
    return out


def freeze_view(ds: Any, variables: Iterable[str], spec: MissingSpec | None = None, *, part: str = "train",
                design_keys: Mapping[str, str] | None = None) -> FrozenView:
    """Freeze the current filtered view of `ds` for `variables` (in that order) under `spec`.

    Rows: the dataset's filters and holdout (`part` = "train" | "holdout" | "all", Dataset.row_mask); every excluded
    row is counted once, at the first step that removes it (`flow`). Design keys: variables with role id / time /
    cluster are keys automatically; `design_keys` declares more (name -> "weight" | "strata" | "psu" | ...). Keys are
    never imputed by default (core plan rule)."""
    from ..core.derive import filter_mask

    spec = spec or MissingSpec()
    names = list(variables)
    if len(set(names)) != len(names):
        raise MIRefusal("mi.view.duplicate_variable")
    if not names:
        raise MIRefusal("mi.view.unknown_variable", "no variables selected")
    for n in names:
        if n not in ds.variables:
            raise MIRefusal("mi.view.unknown_variable", repr(n))
    dk = dict(design_keys or {})
    for n, kind in dk.items():
        if n not in ds.variables or kind not in DESIGN_KEY_KINDS:
            raise MIRefusal("mi.view.invalid_rule", f"design key {n!r}: {kind!r}")
    for k, _ in spec.declared_codes + spec.structural_codes:
        if k not in names:
            raise MIRefusal("mi.view.invalid_rule", f"declared code for unselected variable {k!r}")
    for r in spec.structural_rules:
        if r.variable not in names or r.condition_variable not in ds.variables:
            raise MIRefusal("mi.view.invalid_rule", r.describe())
        from ..core.derive import FILTER_OPS, VALUELESS_FILTER_OPS

        if r.op not in FILTER_OPS or (r.op not in VALUELESS_FILTER_OPS and r.value is None):
            raise MIRefusal("mi.view.invalid_rule", r.describe())
    if part not in ("train", "holdout", "all"):
        raise MIRefusal("mi.view.invalid_rule", f"part {part!r}")

    raw_index = ds.raw.index
    if not raw_index.is_unique:
        raise MIRefusal("mi.view.duplicate_row_id")
    cid, vid = content_id(ds), view_id(ds)
    keep = ds.row_mask(part).to_numpy(dtype=bool)
    if not keep.any():
        raise MIRefusal("mi.view.no_rows")
    row_ids = np.asarray(raw_index[keep], dtype="int64")
    row_positions = np.flatnonzero(keep).astype("int64") + 1

    infos, cols, states, appl = [], {}, [], []
    for n in names:
        meta = ds.var(n)
        if meta.storage is Storage.DATETIME:
            raise MIRefusal("mi.view.datetime_variable", n)
        role = dk.get(n, meta.role.value)
        levels = labels = None
        if meta.is_categorical:      # codes declared missing / structural here are not categories of the variable
            excluded = spec.declared(n) + spec.structural(n)
            levels = tuple(c for c in ds.levels(n) if not any(_eq(c, x) for x in excluded))
            labels = tuple(str(ds.level_label(n, c)) for c in levels)
        infos.append(VariableInfo(n, meta.alias, meta.display_name, meta.measure.value, meta.storage.value, role,
                                  levels, labels))
        raw = ds.column(n)[keep]
        analysis = ds.analysis_column(n)[keep]
        st = np.full(len(raw), int(CellState.OBSERVED), dtype="int8")
        blank = analysis.isna().to_numpy(dtype=bool) & ~ds.user_missing_mask(n)[keep].to_numpy(dtype=bool)
        st[blank] = CellState.BLANK
        if pd.api.types.is_numeric_dtype(raw):
            fl = raw.to_numpy(dtype="float64", na_value=np.nan)
            st[np.isinf(fl)] = CellState.INVALID
        declared = ds.user_missing_mask(n)[keep].to_numpy(dtype=bool) | _same(raw, spec.declared(n))
        st[declared] = CellState.DECLARED
        not_app = np.zeros(len(raw), dtype=bool)
        for r in spec.structural_rules:
            if r.variable == n:
                cond = ds.analysis_column(r.condition_variable)
                from ..core.derive import FilterSpec

                val = list(r.value) if isinstance(r.value, tuple) else r.value
                not_app |= filter_mask(FilterSpec(r.condition_variable, r.op, val), cond)[keep].to_numpy(dtype=bool)
        missing_now = st != CellState.OBSERVED
        struct = (not_app & missing_now) | _same(raw, spec.structural(n))
        st[struct] = CellState.STRUCTURAL
        a = ~(not_app | _same(raw, spec.structural(n)))
        vals = analysis.copy()
        obs = st == CellState.OBSERVED
        vals = vals.where(pd.Series(obs, index=vals.index))
        if pd.api.types.is_numeric_dtype(vals):
            vals = vals.astype("float64")
        cols[n] = vals.to_numpy()
        states.append(st)
        appl.append(a)
    values = pd.DataFrame({n: cols[n] for n in names}, index=pd.Index(row_ids, name="row_id"))
    for n in names:            # numeric columns float64, text columns object (exact strings)
        if not pd.api.types.is_numeric_dtype(values[n]):
            values[n] = values[n].astype("object").where(values[n].notna(), None)
    S = np.column_stack(states) if states else np.zeros((len(row_ids), 0), dtype="int8")
    A = np.column_stack(appl) if appl else np.zeros((len(row_ids), 0), dtype=bool)
    flow = _flow(ds, part, filter_mask)
    membership = _membership(ds, keep, names, S, dk)
    from ..core.identity import freeze

    v = FrozenView(tuple(infos), _freeze_array(row_ids), _freeze_array(row_positions), freeze(values),
                   _freeze_array(S.astype("int8")), _freeze_array(A.astype(bool)), spec, cid, vid, part, flow,
                   membership, tuple(sorted(dk.items())))
    object.__setattr__(v, "view_hash", _hash_view(v))
    return v


def _flow(ds: Any, part: str, filter_mask) -> dict[str, Any]:
    """Imported rows, then each filter and the holdout as SEQUENTIAL exclusions: a row is counted once, at the first
    step that removes it (core.missing.sample_flow convention)."""
    keep = pd.Series(True, index=ds.raw.index)
    steps = [{"step": "imported rows", "excluded": 0, "remaining": int(keep.sum())}]
    for f in ds.filters:
        new = keep & filter_mask(f, ds.analysis_column(f.variable))
        steps.append({"step": f"filter: {f.describe()}", "excluded": int((keep & ~new).sum()),
                      "remaining": int(new.sum())})
        keep = new
    hold = getattr(ds, "_holdout_mask", None)
    if hold is not None and part != "all":
        new = keep & (hold if part == "holdout" else ~hold)
        steps.append({"step": f"holdout split ({part} rows kept)", "excluded": int((keep & ~new).sum()),
                      "remaining": int(new.sum())})
        keep = new
    total = sum(s["excluded"] for s in steps)
    assert steps[0]["remaining"] - total == int(keep.sum())
    return {"steps": steps, "rows_in_view": int(keep.sum()), "rows_excluded": total,
            "order": "filters in recorded order, then the holdout; each row counted once"}


def _membership(ds: Any, keep: np.ndarray, names: list[str], S: np.ndarray, dk: Mapping[str, str]) -> dict[str, Any]:
    """Units of the id / time / cluster roles (and declared design keys) in the view: counts, rows per unit, rows
    with a missing key, and, for units with exactly two rows (pairs), how many pairs each variable breaks (one row
    observed, the other missing)."""
    out: dict[str, Any] = {}
    keys = {v.name: KEY_ROLES[v.role] for v in ds.variables.values() if v.role in KEY_ROLES}
    keys.update(dk)
    for name, kind in sorted(keys.items()):
        col = ds.analysis_column(name)[keep]
        miss = int(col.isna().sum())
        rec: dict[str, Any] = {"kind": kind, "rows_with_missing_key": miss}
        if kind in ("id", "cluster"):
            counts = col.dropna().value_counts()
            rec.update({"units": int(len(counts)), "rows_per_unit_min": int(counts.min()) if len(counts) else 0,
                        "rows_per_unit_max": int(counts.max()) if len(counts) else 0,
                        "units_with_two_rows": int((counts == 2).sum())})
            if kind == "id" and len(counts):
                pair_units = set(counts[counts == 2].index.tolist())
                codes = col.to_numpy(dtype=object)
                broken = {}
                for j, n in enumerate(names):
                    obs = S[:, j] == CellState.OBSERVED
                    by: dict[Any, list[bool]] = {}
                    for c, o in zip(codes, obs):
                        if c in pair_units:
                            by.setdefault(c, []).append(bool(o))
                    broken[n] = int(sum(1 for v in by.values() if sum(v) == 1))
                rec["pairs_broken_by_variable"] = broken
        if kind == "id":
            times = [t for t, k in keys.items() if k == "time"]
            if times:
                both = pd.DataFrame({"u": col, "t": ds.analysis_column(times[0])[keep]}).dropna()
                rec["duplicate_unit_time_rows"] = int(both.duplicated(keep=False).sum())
        elif kind == "time":
            rec["time_points"] = [x for x in sorted(col.dropna().unique().tolist(), key=lambda x: (str(type(x)), x))]
        out[name] = rec
    return out


# ---- overview diagnostics (M02) -----------------------------------------------------------------------------------------

def variable_summary(view: FrozenView) -> pd.DataFrame:
    """Per variable: counts of every state, the two denominators (all rows; eligible = rows where the cell is not
    structural) and missing percentages on each (unrounded)."""
    rows = []
    for j, v in enumerate(view.variables):
        s = view.states[:, j]
        n = len(s)
        cnt = {st.name.lower(): int((s == st).sum()) for st in CellState}
        miss = cnt["blank"] + cnt["declared"] + cnt["invalid"]
        elig = n - cnt["structural"]
        obs_na = int(((s == CellState.OBSERVED) & ~view.applicable[:, j]).sum())
        rows.append({"variable": v.name, "display_name": v.display_name, "n": n, **cnt, "eligible": elig,
                     "missing_eligible": miss, "pct_missing_of_eligible": (100.0 * miss / elig) if elig else None,
                     "pct_missing_of_all": (100.0 * miss / n) if n else None,
                     "observed_not_applicable": obs_na})
    return pd.DataFrame(rows)


def row_summary(view: FrozenView) -> dict[str, Any]:
    miss = np.isin(view.states, [int(s) for s in MISSING_STATES])
    per_row = miss.sum(axis=1)
    p = view.states.shape[1]
    dist = {int(k): int((per_row == k).sum()) for k in range(p + 1)}
    return {"n_rows": view.n_rows, "per_row_missing_distribution": dist, "rows_complete": int((per_row == 0).sum()),
            "rows_any_missing": int((per_row > 0).sum()),
            "rows_all_missing": int((per_row == p).sum()) if p else 0,
            "structural_cells": int((view.states == CellState.STRUCTURAL).sum()),
            "denominator": "rows of the frozen view; structural cells are neither observed nor missing"}


def pattern_key(states_row: np.ndarray) -> str:
    return "".join("S" if s == CellState.STRUCTURAL else ("0" if s == CellState.OBSERVED else "1") for s in states_row)


def patterns(view: FrozenView) -> pd.DataFrame:
    """Missingness patterns over the view's variables (in order): '0' observed, '1' missing (blank / declared /
    invalid), 'S' structural. Sorted by rows (descending), then pattern text (deterministic)."""
    keys = [pattern_key(r) for r in view.states]
    s = pd.Series(keys, dtype="object").value_counts()
    df = pd.DataFrame({"pattern": s.index.astype(str), "rows": s.to_numpy(dtype="int64")})
    df = df.sort_values(["rows", "pattern"], ascending=[False, True], kind="stable").reset_index(drop=True)
    n = view.n_rows
    df["pct_of_rows"] = 100.0 * df["rows"] / n if n else None
    df["n_missing_variables"] = df["pattern"].map(lambda k: k.count("1"))
    df["n_structural"] = df["pattern"].map(lambda k: k.count("S"))
    df.attrs["variables"] = view.names
    df.attrs["denominator"] = n
    return df


def comissingness(view: FrozenView) -> pd.DataFrame:
    """Rows where both variables are (eligibly) missing; the diagonal is each variable's missing count."""
    M = np.isin(view.states, [int(s) for s in MISSING_STATES]).astype("int64")
    C = M.T @ M
    return pd.DataFrame(C, index=view.names, columns=view.names)


def _welch(a: np.ndarray, b: np.ndarray, conf: float) -> tuple[float, float, float, float, float]:
    from scipy import stats

    na, nb = len(a), len(b)
    va, vb = a.var(ddof=1), b.var(ddof=1)
    diff = a.mean() - b.mean()
    se2 = va / na + vb / nb
    if not se2 > 0:
        return diff, math.nan, math.nan, math.nan, math.nan
    se = math.sqrt(se2)
    df = se2 ** 2 / ((va / na) ** 2 / (na - 1) + (vb / nb) ** 2 / (nb - 1))
    q = stats.t.ppf(0.5 + conf / 2, df)
    t = diff / se
    return diff, diff - q * se, diff + q * se, float(2 * stats.t.sf(abs(t), df)), df


def group_comparisons(view: FrozenView, indicators: Iterable[str] | None = None,
                      compared: Iterable[str] | None = None, conf: float = 0.95) -> pd.DataFrame:
    """For each indicator variable X with missing values and each other variable Y: Y in rows where X is missing versus
    rows where X is observed (Y observed in both groups). Continuous Y: difference of means (missing - observed), Welch
    t CI and p; categorical Y: per level difference in proportions with a Wald CI and z p. Exploratory: every row
    carries the comparison count, and Holm-adjusted p is reported next to the raw p (all comparisons of the call)."""
    from scipy import stats

    inds = list(indicators) if indicators is not None else view.names
    comps = list(compared) if compared is not None else view.names
    zq = stats.norm.ppf(0.5 + conf / 2)
    rows = []
    for xi in inds:
        mx = view.missing_mask(xi)
        if not mx.any() or mx.all():
            continue
        ox = view.state(xi) == CellState.OBSERVED
        for yn in comps:
            if yn == xi:
                continue
            y = view.var(yn)
            oy = view.state(yn) == CellState.OBSERVED
            gm, go = mx & oy, ox & oy
            base = {"indicator": xi, "variable": yn, "n_missing_group": int(gm.sum()), "n_observed_group": int(go.sum())}
            col = view.values[yn].to_numpy()
            if not y.is_categorical:
                a, b = col[gm].astype(float), col[go].astype(float)
                if len(a) < 2 or len(b) < 2:
                    rows.append({**base, "kind": "mean difference", "level": None, "estimate_missing_group": None,
                                 "estimate_observed_group": None, "difference": None, "ci_low": None, "ci_high": None,
                                 "p": None, "note": "fewer than 2 observed values in a group: not estimable"})
                    continue
                d, lo, hi, p, _df = _welch(a, b, conf)
                rows.append({**base, "kind": "mean difference", "level": None, "estimate_missing_group": float(a.mean()),
                             "estimate_observed_group": float(b.mean()), "difference": float(d),
                             "ci_low": None if math.isnan(lo) else float(lo),
                             "ci_high": None if math.isnan(hi) else float(hi), "p": None if math.isnan(p) else p,
                             "note": "Welch t"})
            else:
                n1, n0 = int(gm.sum()), int(go.sum())
                for lev, lab in zip(y.levels or (), y.level_labels or ()):
                    if n1 == 0 or n0 == 0:
                        continue
                    k1 = int(sum(1 for v in col[gm] if _eq(v, lev)))
                    k0 = int(sum(1 for v in col[go] if _eq(v, lev)))
                    p1, p0 = k1 / n1, k0 / n0
                    se = math.sqrt(p1 * (1 - p1) / n1 + p0 * (1 - p0) / n0)
                    d = p1 - p0
                    if se > 0:
                        lo, hi, p = d - zq * se, d + zq * se, float(2 * stats.norm.sf(abs(d / se)))
                    else:
                        lo = hi = p = None
                    rows.append({**base, "kind": "proportion difference", "level": lab, "estimate_missing_group": p1,
                                 "estimate_observed_group": p0, "difference": d, "ci_low": lo, "ci_high": hi, "p": p,
                                 "note": "Wald" if se > 0 else "zero variance in both groups: no interval"})
    df = pd.DataFrame(rows)
    if df.empty:
        df.attrs["n_comparisons"] = 0
        df.attrs["caveat"] = COMPARISON_CAVEAT
        return df
    ok = [p is not None and not (isinstance(p, float) and math.isnan(p)) for p in df["p"]]
    ps = [float(p) for p, k in zip(df["p"], ok) if k]
    df["p_holm"] = [_holm(float(p), ps) if k else None for p, k in zip(df["p"], ok)]
    df["n_comparisons"] = len(ps)
    df["conf"] = conf
    df.attrs["n_comparisons"] = len(ps)
    df.attrs["caveat"] = COMPARISON_CAVEAT
    return df


def code_type_warnings(ds: Any, spec: MissingSpec) -> list[str]:
    """Declared-missing / structural codes whose storage type cannot match the variable under the matcher `_same`
    (v1.5.1 SX151-FIX2-AF6 / SX151-MI-C6): a text code on a numeric variable, a number on a text variable, and any code
    on a date/time variable or on a categorical variable whose categories are numbers. Under storage-typed identity
    (SX150-AUD-005) such a code matches no cell; this does not change that (no coercion), it only makes the no-op
    visible instead of silent. Variables not in `ds` are left to freeze_view's typed refusal."""
    out = []
    for kind, pairs in (("declared missing", spec.declared_codes), ("structural", spec.structural_codes)):
        for name, codes in pairs:
            if name not in getattr(ds, "variables", ()):
                continue
            storage = _code_storage(ds.column(name))
            for code in codes:
                out.extend(_code_type_warning(name, kind, code, storage))
    return out


def _code_storage(col: pd.Series) -> str:
    """The storage class `_same` matches codes by: numeric dtypes compare number codes; every other dtype compares
    text codes with the cell values exactly (so date/time cells and non-text categories never match a code)."""
    if pd.api.types.is_numeric_dtype(col):
        return "numeric"
    if pd.api.types.is_datetime64_any_dtype(col):
        return "datetime"
    if isinstance(col.dtype, pd.CategoricalDtype):
        cats = list(col.cat.categories)
        if cats and not any(isinstance(c, str) for c in cats):
            return "numeric_categories"
        return "text_categories" if cats and all(isinstance(c, str) for c in cats) else "mixed"
    return "text"


def _code_type_warning(name: str, kind: str, code: Any, storage: str) -> list[str]:
    shown = repr(code) if isinstance(code, str) else numfmt.fmt_param(code)
    if storage == "numeric" and isinstance(code, str):
        return [f"{name}: the {kind} code {shown} is text but {name} is numeric, so it matches no value (codes are "
                "compared by storage type; enter it as a number)."]
    if storage in ("text", "text_categories") and not isinstance(code, str):
        what = "stored as text" if storage == "text" else "a categorical variable with text categories"
        return [f"{name}: the {kind} code {shown} is a number but {name} is {what}, so it matches no value (codes "
                "are compared by storage type; enter it as text)."]
    if storage == "datetime":
        return [f"{name}: the {kind} code {shown} cannot match {name}, a date/time variable, so it matches no value "
                "(codes are never matched against date/time values)."]
    if storage == "numeric_categories":
        return [f"{name}: the {kind} code {shown} cannot match {name}, a categorical variable whose categories are "
                "numbers, so it matches no value (codes are compared by storage type; such categories match no "
                "code)."]
    return []


def level_key(c: Any) -> tuple[str, Any]:
    """Storage-typed identity of a category code (the key engine.data_files and store use): text is kept exactly
    ("01", "1", "1.0" and " 1" are four categories), numbers compare as floats (1 == 1.0)."""
    return ("s", c) if isinstance(c, str) else ("n", float(c))


def same_level(v: Any, code: Any) -> bool:
    """True when the value `v` is the category `code` under storage-typed identity (`level_key`; v1.5.1,
    SX150-AUD-005): text equals text exactly, numbers equal numbers as floats, text never equals a number (a
    numeric-looking string is never coerced). Missing values are never equal to anything."""
    if v is None or v is pd.NA or (isinstance(v, float) and v != v):
        return False
    vs, cs = isinstance(v, str), isinstance(code, str)
    if vs or cs:
        return vs and cs and v == code
    try:
        return float(v) == float(code)
    except (TypeError, ValueError):
        return False


_eq = same_level


def _holm(p: float, ps: list[float]) -> float:
    """Holm step-down adjusted p of `p` within the family `ps` (ties ordered stably)."""
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    m = len(ps)
    adj, run = {}, 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (m - rank) * ps[i]))
        adj[i] = run
    i = ps.index(p)
    return adj[i]


def heatmap_payload(view: FrozenView, cap: int = D.HEATMAP_ROW_CAP, seed: int = D.DISPLAY_SAMPLE_SEED):
    """Deterministic missingness map (viz payload): one point per NON-observed cell at (variable position, row
    position), series = state; observed cells are the background. Above `cap` rows a deterministic, labelled display
    sample of rows is drawn (display only; every summary uses all rows)."""
    from ..viz.payload import Layer, Payload, display_sample

    n = view.n_rows
    rows = display_sample(n, cap, seed)
    xs, ys, ser = [], [], []
    names = {CellState.BLANK: "blank (system missing)", CellState.DECLARED: "declared missing code",
             CellState.INVALID: "invalid (nonfinite)", CellState.STRUCTURAL: "structural (not applicable)"}
    for pos, i in enumerate(rows):
        for j in range(len(view.variables)):
            s = CellState(int(view.states[i, j]))
            if s is CellState.OBSERVED:
                continue
            xs.append(j + 1)
            ys.append(pos + 1)
            ser.append(names[s])
    order = [names[s] for s in (CellState.BLANK, CellState.DECLARED, CellState.INVALID, CellState.STRUCTURAL)]
    layer = Layer("cells", "point", "raw", "non-observed cells", {"x": xs, "y": ys, "series": ser},
                  n_full=int(sum(1 for i in range(n) for j in range(len(view.variables))
                                 if view.states[i, j] != CellState.OBSERVED)), n_plotted=len(xs))
    notes = [MECHANISM_CAVEAT]
    if len(rows) < n:
        notes.insert(0, f"Display sample: {fmt_num(len(rows), kind='count')} of {fmt_num(n, kind='count')} rows (deterministic, seed {seed}); every count and "
                        "pattern uses all rows.")
    return Payload(plot_type="mi_missing_map", mode="mi", title="Missingness map",
                   source={"view_hash": view.view_hash, "view_id": view.view_id},
                   spec={"variables": view.names, "cap": cap, "seed": seed, "rows_shown": int(len(rows)),
                         "rows_total": n, "row_positions_shown_sha256": _ids_sha(rows)},
                   layers=[layer], xlab="variable", ylab="row (view order)", x_categories=view.names,
                   series_order=order, series_title="cell state", notes=notes, seed=seed)


@dataclass
class MissingnessOverview:
    view_hash: str
    variables: pd.DataFrame
    rows: dict[str, Any]
    patterns: pd.DataFrame
    comissingness: pd.DataFrame
    flow: dict[str, Any]
    membership: dict[str, Any]
    caveat: str = MECHANISM_CAVEAT

    def to_dict(self) -> dict[str, Any]:
        return {"schema": "sx-mi-overview/1", "view_hash": self.view_hash,
                "variables": self.variables.to_dict(orient="records"), "rows": self.rows,
                "patterns": self.patterns.to_dict(orient="records"),
                "comissingness": {"variables": list(self.comissingness.columns),
                                  "counts": self.comissingness.to_numpy().tolist()},
                "flow": self.flow, "membership": self.membership, "caveat": self.caveat}


def overview(view: FrozenView) -> MissingnessOverview:
    return MissingnessOverview(view.view_hash, variable_summary(view), row_summary(view), patterns(view),
                               comissingness(view), view.flow, view.membership)
