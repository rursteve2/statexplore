"""In-memory dataset: the original data (never mutated) plus metadata and a change log."""
from __future__ import annotations

import datetime as _dt
from dataclasses import asdict, dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from .derive import (
    DerivedSpec, DeriveError, FilterSpec, compute, filter_mask, validate_derived,
)
from .lineage import (
    RESERVED_NAMES, STALE, Lineage, LineageNode, make_node, norm_name, numeric_looking, spec_inputs,
)
from .refusals import Refused
from .variables import EDITABLE_FIELDS, Measure, Role, Storage, VariableMeta, make_alias


class DatasetError(Exception):
    pass


class DerivedRefused(DatasetError, Refused):
    """A typed D01-D04 refusal raised by the dataset (id, reason, supported alternative; core.refusals)."""

    def __init__(self, rid: str, detail: str = "", **facts: Any):
        Refused.__init__(self, rid, detail, **facts)


@dataclass
class SourceInfo:
    path: str
    format: str  # "csv" | "sav" | "xlsx"
    options: dict[str, Any] = field(default_factory=dict)
    sha256: str = ""
    size_bytes: int = 0
    imported_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class HoldoutSpec:
    """Rows (or whole participants/clusters) reserved before exploration (§13.1)."""
    fraction: float
    seed: int
    group: str | None = None       # split by participant/cluster when set
    evaluations: int = 0           # how often the holdout has been used for evaluation

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Change:
    op: str
    variable: str
    field: str
    old: Any
    new: Any
    at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _coerce(field_name: str, value: Any) -> Any:
    if field_name == "measure":
        return Measure(value)
    if field_name == "role":
        return Role(value)
    return value


def _plain(value: Any) -> Any:
    """Enum -> value so the log is JSON-serialisable."""
    return value.value if isinstance(value, (Measure, Role)) else value


class Dataset:
    """Holds the raw imported frame and its variable metadata.

    The raw frame is treated as immutable: user edits only touch metadata and
    are recorded in `changes`, so every edit is reversible and the original
    values (including SPSS user-missing codes) are always preserved.
    """

    def __init__(self, raw: pd.DataFrame, variables: list[VariableMeta], source: SourceInfo):
        if list(raw.columns) != [v.name for v in variables]:
            raise DatasetError("Variable metadata does not match data columns.")
        self.raw = raw              # frozen (read-only buffers) by the property setter
        self.variables: dict[str, VariableMeta] = {v.name: v for v in variables}
        self.source = source
        self.changes: list[Change] = []
        # Derived variables (in definition order) and row filters, applied in that order.
        self.derived: dict[str, DerivedSpec] = {}
        self.filters: list[FilterSpec] = []
        self.holdout: HoldoutSpec | None = None
        self._holdout_mask: pd.Series | None = None
        self._derived_values: dict[str, pd.Series] = {}
        self.lineage = Lineage()    # D01 (v1.6.0): versioned derived-variable lineage
        self.scales: dict[str, list[Any]] = {}   # D02: scale name -> immutable ScaleDefinition versions (core.scoring)
        self.provenance: list[dict[str, Any]] = []   # D03: reshape / transformation provenance records

    # ---- raw data (immutable, AUD136-01) -------------------------------
    @property
    def raw(self) -> pd.DataFrame:
        return self._raw

    @raw.setter
    def raw(self, frame: pd.DataFrame) -> None:
        """Install a frozen private copy of a raw frame: its numpy buffers are read-only and shared with no earlier
        alias, so an in-place edit raises (or, under pandas copy-on-write, replaces the storage and is re-identified)
        instead of changing the values behind a cached content identity (core.identity). Replacing the frame is the
        supported way to change data; edits to the frame passed in do not reach the dataset."""
        from .identity import freeze

        self._raw = freeze(frame)

    # ---- basic info -------------------------------------------------
    @property
    def n_rows(self) -> int:
        return len(self.raw)

    @property
    def n_cols(self) -> int:
        return len(self.variables)

    def column(self, name: str) -> pd.Series:
        """Stored values: raw column, or computed values for a derived variable."""
        if name in self.derived:
            return self._derived_values[name]
        return self.raw[name]

    def is_derived(self, name: str) -> bool:
        return name in self.derived

    def var(self, name: str) -> VariableMeta:
        try:
            return self.variables[name]
        except KeyError:
            raise DatasetError(f"Unknown variable: {name!r}") from None

    def by_alias(self, alias: str) -> VariableMeta:
        for v in self.variables.values():
            if v.alias == alias:
                return v
        raise DatasetError(f"Unknown alias: {alias!r}")

    def names(self, include_excluded: bool = False) -> list[str]:
        return [
            v.name for v in self.variables.values()
            if include_excluded or v.role is not Role.EXCLUDED
        ]

    # ---- missing handling -------------------------------------------
    def user_missing_mask(self, name: str) -> pd.Series:
        """True where the raw value is a declared (SPSS) user-missing code."""
        v = self.var(name)
        col = self.column(name)
        mask = pd.Series(False, index=col.index)
        if not v.has_user_missing():
            return mask
        if v.missing_values:
            mask |= col.isin(v.missing_values)
        if v.missing_ranges and pd.api.types.is_numeric_dtype(col):
            for lo, hi in v.missing_ranges:
                mask |= (col >= lo) & (col <= hi)
        return mask

    def analysis_column(self, name: str) -> pd.Series:
        """Column with user-missing codes converted to NaN (raw data untouched)."""
        col = self.column(name)
        mask = self.user_missing_mask(name)
        return col.mask(mask) if mask.any() else col

    def row_mask(self, part: str = "train") -> pd.Series:
        """Rows kept by all filters (True = keep). With a holdout, `part` selects
        "train" (default: everything except the holdout), "holdout", or "all"."""
        keep = pd.Series(True, index=self.raw.index)
        for f in self.filters:
            keep &= filter_mask(f, self.analysis_column(f.variable))
        if self._holdout_mask is not None and part != "all":
            keep &= self._holdout_mask if part == "holdout" else ~self._holdout_mask
        return keep

    # ---- holdout -----------------------------------------------------
    def set_holdout(self, spec: HoldoutSpec | None) -> None:
        if spec is not None:
            if not 0.05 <= spec.fraction <= 0.5:
                raise DatasetError("The holdout fraction must be between 5% and 50%.")
            if spec.group is not None:
                self.var(spec.group)
        old = self.holdout.to_dict() if self.holdout else None
        self.holdout = spec
        self._holdout_mask = self._compute_holdout() if spec else None
        self.changes.append(Change(op="set_holdout", variable="", field="", old=old,
                                   new=spec.to_dict() if spec else None, at=_now()))

    def _compute_holdout(self) -> pd.Series:
        """Deterministic split: numpy Generator(seed) permutes rows, or sorted group values."""
        h = self.holdout
        rng = np.random.default_rng(h.seed)
        if h.group is None:
            n_hold = int(round(h.fraction * self.n_rows))
            chosen = rng.permutation(self.n_rows)[:n_hold]
            mask = np.zeros(self.n_rows, bool)
            mask[chosen] = True
            return pd.Series(mask, index=self.raw.index)
        col = self.analysis_column(h.group)
        groups = np.array(sorted(col.dropna().unique().tolist(), key=str), dtype=object)
        n_hold = int(round(h.fraction * len(groups)))
        held = set(groups[rng.permutation(len(groups))[:n_hold]].tolist())
        return col.isin(held) & col.notna()

    def holdout_labels(self) -> pd.Series | None:
        if self._holdout_mask is None:
            return None
        return self._holdout_mask.map({True: "holdout", False: "train"})

    @property
    def n_rows_filtered(self) -> int:
        return int(self.row_mask().sum())

    def restore_holdout(self, spec: HoldoutSpec | None) -> None:
        self.holdout = spec
        self._holdout_mask = self._compute_holdout() if spec else None

    def analysis_frame(self, names: list[str] | None = None, filtered: bool = True,
                       part: str = "train") -> pd.DataFrame:
        """User-missing -> NaN; derived variables computed; filters (and the holdout
        split) applied unless filtered=False."""
        names = names if names is not None else self.names()
        frame = pd.DataFrame({n: self.analysis_column(n) for n in names}, index=self.raw.index)
        if not filtered or (not self.filters and self._holdout_mask is None):
            return frame
        return frame[self.row_mask(part)]

    def missing_count(self, name: str) -> int:
        return int(self.analysis_column(name).isna().sum())

    # ---- levels ------------------------------------------------------
    def levels(self, name: str) -> list[Any]:
        """Observed non-missing codes in sorted order, plus labelled-but-unobserved codes."""
        col = self.analysis_column(name).dropna()
        v = self.var(name)
        values = set(col.unique().tolist())
        values.update(k for k in v.value_labels if not self.is_user_missing_value(v, k))
        try:
            out = sorted(values)
        except TypeError:
            out = sorted(values, key=str)
        if v.category_order:
            # explicit (user-approved) order first; any other observed codes keep sorted order after it
            first = [c for c in v.category_order if c in values]
            out = first + [c for c in out if c not in first]
        return out

    @staticmethod
    def is_user_missing_value(v: VariableMeta, value: Any) -> bool:
        if value in v.missing_values:
            return True
        if isinstance(value, (int, float, np.floating)):
            return any(lo <= value <= hi for lo, hi in v.missing_ranges)
        return False

    def level_label(self, name: str, code: Any) -> str:
        v = self.var(name)
        if code in v.value_labels:
            return str(v.value_labels[code])
        return _format_code(code)

    # ---- edits -------------------------------------------------------
    def set_variable_field(self, name: str, field_name: str, value: Any) -> None:
        if field_name not in EDITABLE_FIELDS:
            raise DatasetError(f"Field {field_name!r} is not editable.")
        v = self.var(name)
        new = _coerce(field_name, value)
        if field_name == "display_name":
            new = str(new).strip()
            if not new:
                raise DatasetError("Display name cannot be empty.")
            clash = [o for o in self.variables.values() if o.name != name and o.display_name == new]
            if clash:
                raise DatasetError(f"Display name {new!r} is already used by {clash[0].name!r}.")
        if field_name == "reference_level" and new is not None and new not in self.levels(name):
            raise DatasetError(f"{new!r} is not a level of {name!r}.")
        if field_name == "measure":
            if new is Measure.CONTINUOUS and v.storage is Storage.STRING:
                raise DatasetError(f"{v.display_name} holds text values; text cannot be continuous.")
            if new is Measure.BINARY and self.analysis_column(name).dropna().nunique() > 2:
                raise DatasetError(f"{v.display_name} has more than two categories; it cannot be binary.")
        if field_name == "category_order" and new is not None:
            new = list(new)
            if sorted(map(str, new)) != sorted(map(str, self.levels(name))):
                raise DatasetError("The category order must list every category exactly once.")
        old = getattr(v, field_name)
        if old == new:
            return
        setattr(v, field_name, new)
        self.changes.append(Change(
            op="set", variable=name, field=field_name, old=_plain(old), new=_plain(new), at=_now(),
        ))

    # ---- derived variables & filters --------------------------------
    def _next_alias(self) -> str:
        used = [int(v.alias[1:]) for v in self.variables.values()]
        return make_alias(max(used, default=0))

    def _numeric_source(self, name: str) -> bool:
        v = self.variables.get(name)
        return v is not None and v.storage is Storage.NUMERIC

    def check_new_name(self, name: str, *, keep: str | None = None) -> None:
        """D01: refuse a reserved or colliding name (case-insensitive after NFC; `keep` = the variable being
        re-derived, whose own name is allowed)."""
        key = norm_name(name)
        if not key or any(ord(c) < 32 or 0x7F <= ord(c) < 0xA0 for c in str(name)):
            raise DerivedRefused("d01.derive.reserved_name", f"{name!r} is empty or contains control characters")
        if key in {norm_name(r) for r in RESERVED_NAMES}:
            raise DerivedRefused("d01.derive.reserved_name", f"{name!r} is reserved")
        if numeric_looking(name):
            raise DerivedRefused("d01.derive.reserved_name", f"{name!r} looks like a number")
        for v in self.variables.values():
            if v.name == keep:
                continue
            if key in (norm_name(v.name), norm_name(v.display_name)):
                if v.name not in self.derived:
                    raise DerivedRefused("d01.derive.overwrite_source",
                                         f"{name!r} is the imported variable {v.display_name!r}")
                raise DerivedRefused("d01.derive.reserved_name", f"{name!r} is already used by {v.display_name!r}")

    def _prepare_derived(self, spec: DerivedSpec, keep: str | None
                         ) -> tuple[pd.Series, pd.Series | None, list[dict[str, Any]]]:
        from .derive import DERIVE_OPS, derive_flags, eligible_mask

        self.check_new_name(spec.name, keep=keep)
        if spec.op not in DERIVE_OPS:
            raise DerivedRefused("d01.derive.free_formula", f"operation {str(spec.op)[:80]!r} is not in the closed list")
        for s in spec_inputs(spec):
            if s not in self.variables:
                raise DerivedRefused("d01.derive.unknown_source", repr(s))
        path = Lineage.would_cycle(self.derived, spec.name, spec_inputs(spec))
        if path:
            raise DerivedRefused("d01.derive.cycle", " -> ".join(path))
        try:
            validate_derived(spec, self._numeric_source)
            values = compute(spec, self.analysis_column)
            sample = eligible_mask(spec, self.analysis_column, self.raw.index)
            flags = derive_flags(spec, self.analysis_column, self.raw.index)
        except DeriveError as e:
            if getattr(e, "rid", None):
                raise DerivedRefused(e.rid, e.detail) from None
            raise DatasetError(str(e)) from None
        return values, sample, flags

    def preview_derived(self, spec: DerivedSpec, *, keep: str | None = None
                        ) -> tuple[pd.Series, pd.Series | None, list[dict[str, Any]]]:
        """Validate and compute a derivation WITHOUT installing anything (the confirmation preview): (values,
        eligible rows or None, declared flags). Raises the same refusals as add_derived."""
        return self._prepare_derived(DerivedSpec.from_dict(spec.to_dict()), keep=keep)

    def add_derived(self, spec: DerivedSpec, measure: Measure = Measure.CONTINUOUS,
                    value_labels: dict[float, str] | None = None, *, confirmed: bool = False,
                    cancel: Any = None, extra: dict[str, Any] | None = None) -> VariableMeta:
        """Add a derived variable (D01): validated, computed, then installed together with its lineage node in one
        step. `confirmed` records the user's confirmation; `cancel()` is polled before anything is installed (a
        cancelled derivation leaves no variable and no node)."""
        spec.name = spec.name.strip()
        values, sample, flags = self._prepare_derived(spec, keep=None)
        if flags:
            extra = {**(extra or {}), "flags": flags}
        meta = VariableMeta(name=spec.name, alias=self._next_alias(), storage=Storage.NUMERIC,
                            measure=measure, label=spec.label or spec.describe(),
                            value_labels=dict(value_labels or {}), source_measure="derived")
        node = make_node(self, spec, values, confirmed=confirmed, label=meta.label, sample_mask=sample,
                         supersedes=None, extra=extra)
        if cancel is not None and cancel():
            raise DerivedRefused("d01.derive.cancelled")
        self._install_derived(spec, meta, values)
        self.lineage.install(node)
        self.changes.append(Change(op="add_derived", variable=spec.name, field="",
                                   old=None, new={"spec": spec.to_dict(), "meta": meta.to_dict(),
                                                  "node": node.node_id},
                                   at=_now()))
        return meta

    def rederive(self, name: str, spec: DerivedSpec | None = None, *, confirmed: bool = False,
                 cancel: Any = None) -> LineageNode:
        """D01: an explicit new version of a derived variable from the current sources (optionally a changed spec
        with the same name). The previous node stays in the history; past results keep their values."""
        if name not in self.derived:
            raise DatasetError(f"{name!r} is not a derived variable.")
        old_spec = self.derived[name]
        spec = DerivedSpec.from_dict(spec.to_dict() if spec is not None else old_spec.to_dict())
        if spec.name != name:
            raise DatasetError("Re-deriving keeps the variable's name; create a new variable for another name.")
        values, sample, flags = self._prepare_derived(spec, keep=name)
        prev = self.lineage.current.get(name)
        extra = {k: v for k, v in (self.lineage.nodes[prev].extra if prev else {}).items() if k != "flags"}
        if flags:
            extra["flags"] = flags
        node = make_node(self, spec, values, confirmed=confirmed, label=self.variables[name].label, sample_mask=sample,
                         supersedes=prev, extra=extra)
        if cancel is not None and cancel():
            raise DerivedRefused("d01.derive.cancelled")
        order = list(self.derived)
        if any(s in self.derived and order.index(s) > order.index(name) for s in spec_inputs(spec)):
            self.derived.pop(name)              # keep definition order = dependency order (the R twin runs in order)
        self.derived[name] = spec
        self._derived_values[name] = values
        self.lineage.install(node)
        self.changes.append(Change(op="rederive", variable=name, field="",
                                   old={"spec": old_spec.to_dict(), "node": prev},
                                   new={"spec": spec.to_dict(), "node": node.node_id}, at=_now()))
        return node

    def lineage_status(self, name: str) -> tuple[str, list[str]]:
        return self.lineage.status(self, name)

    def require_current(self, names: list[str], analysed: pd.Series | None = None) -> None:
        """D01 / D04: refuse a stale derived variable (`d01.derive.stale_source`) or a centred variable whose
        eligible sample differs from the analysed rows (`d04.center.stale_sample`) before any new analysis."""
        from .derive import SAMPLE_OPS

        for n in dict.fromkeys(names):
            if n not in self.derived:
                continue
            st, why = self.lineage.status(self, n)
            if st == STALE:
                raise DerivedRefused("d01.derive.stale_source", f"{self.var(n).display_name}: {'; '.join(why)}")
            node = self.lineage.node(n)
            if node is not None and self.derived[n].op in SAMPLE_OPS:
                rows = self.row_mask() if analysed is None else analysed
                avail = self.analysis_column(self.derived[n].sources[0]).notna()
                from .lineage import mask_digest
                from .derive import eligible_mask

                elig = eligible_mask(self.derived[n], self.analysis_column, self.raw.index)
                if mask_digest(elig & avail) != mask_digest(rows.reindex(self.raw.index, fill_value=False) & avail):
                    raise DerivedRefused("d04.center.stale_sample",
                                         f"{self.var(n).display_name} was centred on {int((elig & avail).sum())} "
                                         f"observations; the analysis uses {int((rows & avail).sum())}")

    def _install_derived(self, spec: DerivedSpec, meta: VariableMeta, values: pd.Series | None = None) -> None:
        if values is None:
            values = compute(spec, self.analysis_column)
        self.variables[spec.name] = meta
        self.derived[spec.name] = spec
        self._derived_values[spec.name] = values

    def _dependents(self, name: str) -> list[str]:
        deps = [d.name for d in self.derived.values() if name in spec_inputs(d)]
        deps += [f.variable for f in self.filters if f.variable == name]
        return deps

    def remove_derived(self, name: str) -> None:
        if name not in self.derived:
            raise DatasetError(f"{name!r} is not a derived variable.")
        if self._dependents(name):
            raise DatasetError(f"{name!r} is used by: {', '.join(self._dependents(name))}. Remove those first.")
        spec, meta = self.derived[name], self.variables[name]
        self._uninstall_derived(name)
        node = self.lineage.detach(name)       # the node stays in the lineage history
        old = {"spec": spec.to_dict(), "meta": meta.to_dict()}
        if node:
            old["node"] = node
        self.changes.append(Change(op="remove_derived", variable=name, field="", old=old, new=None, at=_now()))

    def _uninstall_derived(self, name: str) -> None:
        del self.derived[name], self.variables[name], self._derived_values[name]

    def add_filter(self, f: FilterSpec) -> None:
        from .derive import FILTER_OPS, VALUELESS_FILTER_OPS

        self.var(f.variable)
        if f.op not in FILTER_OPS:
            raise DatasetError(f"Unknown filter operator {f.op!r}.")
        if f.op not in VALUELESS_FILTER_OPS and (f.value is None or f.value == []):
            raise DatasetError("This filter needs a value.")
        if f.op in ("in", "not_in") and not isinstance(f.value, list):
            f.value = [f.value]
        if self.n_rows and not (self.row_mask() & filter_mask(f, self.analysis_column(f.variable))).any():
            raise DatasetError("This filter would remove every row.")
        self.filters.append(f)
        self.changes.append(Change(op="add_filter", variable=f.variable, field="", old=None,
                                   new=f.to_dict(), at=_now()))

    def remove_filter(self, index: int) -> None:
        f = self.filters.pop(index)
        self.changes.append(Change(op="remove_filter", variable=f.variable, field=str(index),
                                   old=f.to_dict(), new=None, at=_now()))

    def restore_derived(self, specs: list[DerivedSpec], metas: list[VariableMeta]) -> None:
        """Rebuild derived variables when reopening a project (no change-log entries)."""
        by_name = {m.name: m for m in metas}
        for spec in specs:
            self._install_derived(spec, by_name[spec.name])

    def undo(self) -> Change | None:
        if not self.changes:
            return None
        ch = self.changes.pop()
        if ch.op == "set":
            setattr(self.var(ch.variable), ch.field, _coerce(ch.field, ch.old))
        elif ch.op == "add_derived":
            self._uninstall_derived(ch.variable)
            nid = (ch.new or {}).get("node")
            if nid and self.lineage.current.get(ch.variable) == nid:   # the derivation is undone: no history entry
                self.lineage.detach(ch.variable)
                self.lineage.nodes.pop(nid, None)
        elif ch.op == "remove_derived":
            self._install_derived(DerivedSpec.from_dict(ch.old["spec"]), VariableMeta.from_dict(ch.old["meta"]))
            if ch.old.get("node") in self.lineage.nodes:
                self.lineage.current[ch.variable] = ch.old["node"]
        elif ch.op == "rederive":       # back to the previous version (recomputed; a changed input shows as stale)
            spec = DerivedSpec.from_dict(ch.old["spec"])
            self.derived[ch.variable] = spec
            self._derived_values[ch.variable] = compute(spec, self.analysis_column)
            self.lineage.nodes.pop(ch.new["node"], None)
            if ch.old.get("node") in self.lineage.nodes:
                self.lineage.current[ch.variable] = ch.old["node"]
            else:
                self.lineage.detach(ch.variable)
        elif ch.op == "set_holdout":
            self.holdout = HoldoutSpec(**ch.old) if ch.old else None
            self._holdout_mask = self._compute_holdout() if self.holdout else None
        elif ch.op == "add_filter":
            self.filters.pop()
        elif ch.op == "remove_filter":
            self.filters.insert(int(ch.field), FilterSpec.from_dict(ch.old))
        return ch


def _now() -> str:
    return _dt.datetime.now().isoformat(timespec="seconds")


def _format_code(code: Any) -> str:
    if isinstance(code, float) and code.is_integer():
        return str(int(code))
    return str(code)
