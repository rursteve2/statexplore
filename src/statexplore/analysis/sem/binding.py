"""Binding a SemModel to a dataset: name resolution, dataset checks, the reversible name table and the data identity.

Factor names and variable names are validated separately: an observed name must be a dataset variable (its `name`,
or a unique display name, which is resolved to the `name`), a factor name must NOT be one (ambiguous). R only ever
sees safe identifiers: dataset aliases (v001, ...) for variables, sx_f<i> for factors, sx_l<i> for labels and
sx_d<i> for defined parameters. `NameTable` holds both directions so every R output maps back to the user's names.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from typing import Any

from ...core.variables import Measure, Role, Storage
from .model import Param, SemModel
from .refusals import SemRefused

BINDING_SCHEMA = "sx-sem-binding/1"


@dataclass
class NameTable:
    to_r: dict[str, str] = field(default_factory=dict)        # user name -> safe R identifier
    kind: dict[str, str] = field(default_factory=dict)        # user name -> observed | latent | label | defined
    display: dict[str, str] = field(default_factory=dict)     # user name -> display text (variable display name)

    @property
    def from_r(self) -> dict[str, str]:
        return {v: k for k, v in self.to_r.items()}

    def r(self, name: str) -> str:
        return self.to_r[name]

    def user(self, rid: str) -> str:
        return self.from_r.get(rid, rid)

    def to_dict(self) -> dict[str, Any]:
        return {"to_r": dict(self.to_r), "kind": dict(self.kind), "display": dict(self.display)}

    @classmethod
    def build(cls, model: SemModel, ds: Any) -> "NameTable":
        t = cls()
        for n in model.observed() + ([model.options.group] if model.options.group else []):
            v = ds.var(n)
            t.to_r[n], t.kind[n], t.display[n] = v.alias, "observed", v.display_name
        for i, n in enumerate(model.latents(), 1):
            t.to_r[n], t.kind[n], t.display[n] = f"sx_f{i}", "latent", n
        for i, n in enumerate(model.labels(), 1):
            t.to_r[n], t.kind[n], t.display[n] = f"sx_l{i}", "label", n
        for i, d in enumerate(model.defined, 1):
            t.to_r[d.name], t.kind[d.name], t.display[d.name] = f"sx_d{i}", "defined", d.name
        if len(set(t.to_r.values())) != len(t.to_r):      # cannot happen with the fixed prefixes; fail closed
            raise SemRefused("sem.model.ambiguous_name", "two names map to one R identifier")
        return t


def resolve_names(model: SemModel, ds: Any) -> SemModel:
    """Map typed display names of variables to their dataset `name`. Unknown names and factor / variable clashes are
    refused; nothing is guessed (a display name shared by two variables is ambiguous)."""
    lat = set(model.latents())
    by_name = set(ds.variables)
    by_display: dict[str, list[str]] = {}
    for v in ds.variables.values():
        by_display.setdefault(v.display_name, []).append(v.name)
    for f in lat:
        if f in by_name or f in by_display:
            raise SemRefused("sem.model.ambiguous_name", f"factor {f!r} is also a dataset variable")
    mapping: dict[str, str] = {}
    for n in model.observed():
        if n in by_name:
            continue
        hits = by_display.get(n, [])
        if len(hits) == 1:
            mapping[n] = hits[0]
        elif len(hits) > 1:
            raise SemRefused("sem.model.ambiguous_name", f"{n!r} is the display name of {len(hits)} variables")
        else:
            raise SemRefused("sem.model.unknown_name", repr(n))
    for lab in model.labels():
        if lab in by_name or lab in by_display:
            raise SemRefused("sem.model.ambiguous_name", f"label {lab!r} is also a dataset variable")
    if not mapping:
        return model
    m = lambda n: mapping.get(n, n)  # noqa: E731
    o = model.options
    opts = replace(o, ordered=tuple(m(n) for n in o.ordered), treat_continuous=tuple(m(n) for n in o.treat_continuous),
                   not_identifiers=tuple(m(n) for n in o.not_identifiers),
                   group_partial=tuple(_map_partial(r, m) for r in o.group_partial))
    params = tuple(replace(p, lhs=m(p.lhs), rhs=m(p.rhs) if p.rhs else "") for p in model.params)
    return replace(model, params=params, options=opts).validate()


def _map_partial(text: str, m) -> str:
    import re

    t = re.fullmatch(r"\s*(\S+)\s*(=~|~~|~)\s*(\S+)\s*", text)
    if not t:
        return text
    return f"{m(t.group(1))} {t.group(2)} {t.group(3) if t.group(3) == '1' else m(t.group(3))}"


_ID_ROLES = (Role.ID, Role.CLUSTER)


def cluster_notice(ds: Any) -> str:
    """v170/fix2 (review F-4): a specific notice when the dataset declares a cluster variable ('' otherwise). This
    version fits the rows as independent observations; the declared design is never dropped silently."""
    names = [n for n, v in (getattr(ds, "variables", None) or {}).items() if getattr(v, "role", None) is Role.CLUSTER]
    if not names:
        return ""
    return ("Design: the dataset declares " + ", ".join(names) + " as a cluster variable, but this SEM version does "
            "not model clustering (no multilevel or cluster-robust SEM): the rows are analysed as independent "
            "observations, so standard errors and tests ignore the clustering and can be too small. Interpret with "
            "that limitation, or analyse the clustered design with a method that models it.")


_TOKEN_SPLIT = re.compile(r"[^0-9A-Za-z\u00c0-\uffff]+|(?<=[a-z\u00df-\u00ff])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
_ID_TOKENS = frozenset({"id", "ids"})
SEQUENTIAL_MIN_ROWS = 10


def name_tokens(text: str) -> list[str]:
    """Lower-case word tokens of a name / label: split on '_', '-', '.', spaces and other separators and at camelCase
    boundaries ("patient_id", "subjectID", "ID-number" -> ..., "id", ...)."""
    return [t.lower() for t in _TOKEN_SPLIT.split(text or "") if t]


def _looks_like_id(v: Any) -> bool:
    """ID role / cluster role, or a name / label that marks an identifier: an 'id' token ("patient_id", "subjectID",
    "ID number"), a word starting with 'identif', or the inherited pattern (measurement._ID_RE). Words that merely
    contain the letters (idea, valid, acid) are not identifiers."""
    from ..measurement import _ID_RE

    if v.role in _ID_ROLES or _ID_RE.search(f"{v.label} {v.name}"):
        return True
    toks = name_tokens(v.name) + name_tokens(v.label)
    return any(t in _ID_TOKENS or t.startswith("identif") for t in toks)


def sequential_id(ds: Any, name: str) -> bool:
    """A numeric column whose values are distinct consecutive integers (k, k+1, ..., k+n-1) on at least
    SEQUENTIAL_MIN_ROWS rows looks like a record number / ID even without an ID name. A measurement repeats values
    (e.g. a 1..5 Likert item), so it never matches."""
    import numpy as np

    v = ds.var(name)
    if v.storage is not Storage.NUMERIC:
        return False
    try:
        x = ds.column(name).dropna().to_numpy(dtype=float)       # imported or derived values
    except (TypeError, ValueError):
        return False
    if len(x) < SEQUENTIAL_MIN_ROWS or not np.all(np.isfinite(x)) or not np.all(x == np.round(x)):
        return False
    u = np.unique(x)
    with np.errstate(over="ignore"):                   # v171/pre: values near the number range (difference inf)
        return len(u) == len(x) and float(u[-1] - u[0]) == len(u) - 1


@dataclass
class Binding:
    """A validated model bound to one dataset view."""
    model: SemModel
    names: NameTable
    kinds: dict[str, str]                 # observed -> continuous | ordered
    levels: dict[str, list[Any]]          # ordered variable -> category codes in order
    level_labels: dict[str, list[str]]    # ordered variable -> R factor labels in that order
    groups: list[Any]                     # group codes in order ([] without groups)
    group_labels: list[str]
    data_identity: dict[str, str]
    categorical: dict[str, bool] = field(default_factory=dict)   # observed -> categorical in the dataset (R factor)

    def to_dict(self) -> dict[str, Any]:
        return {"schema": BINDING_SCHEMA, "model_hash": self.model.model_hash(), "names": self.names.to_dict(),
                "kinds": dict(self.kinds), "levels": {k: list(v) for k, v in self.levels.items()},
                "groups": list(self.groups), "group_labels": list(self.group_labels),
                "data_identity": dict(self.data_identity)}


def data_identity(ds: Any) -> dict[str, str]:
    """Identity of the analysed data view: the content (values) and the view (metadata, derived variables, filters,
    holdout, realized masks). Any change of either makes fitted SEM results stale."""
    from ...core.identity import IDENTITY_SCHEMA, content_id, view_id

    return {"identity_schema": str(IDENTITY_SCHEMA), "content_id": content_id(ds), "view_id": view_id(ds)}


def bind(model: SemModel, ds: Any) -> Binding:
    """Resolve names and run every dataset check (DATASET_CHECKS). Returns the Binding or raises SemRefused."""
    model = resolve_names(model.validate(), ds)
    for check in DATASET_CHECKS:
        check(model, ds)
    o = model.options
    kinds, levels, labels = {}, {}, {}
    from ...rbridge.codegen import level_labels

    for n in model.observed():
        v = ds.var(n)
        if n in o.ordered:
            kinds[n] = "ordered"
            lev = ds.levels(n)
            levels[n] = lev
            labels[n] = level_labels(ds, n, lev) if v.is_categorical else [str(x) for x in lev]
        else:
            kinds[n] = "continuous"
    groups, glabels = [], []
    if o.group:
        lev = ds.levels(o.group)
        groups = list(o.group_levels) if o.group_levels else lev
        if o.group_levels and (set(groups) - set(lev) or len(set(groups)) != len(groups)):
            raise SemRefused("sem.options.group_invalid", f"declared group order {list(groups)} does not match the "
                                                          f"groups {lev}")
        glabels = level_labels(ds, o.group, groups) if ds.var(o.group).is_categorical else [str(g) for g in groups]
        if len(groups) < 2:
            raise SemRefused("sem.options.group_invalid", f"{o.group!r} has {len(groups)} group(s)")
        for p in model.params:
            for k in ("value", "label", "start"):
                vals = getattr(p, k)
                if vals is not None and len(vals) not in (1, len(groups)):
                    raise SemRefused("sem.syntax.modifier_not_allowed",
                                     f"c(...) with {len(vals)} values in {p.text()}; the model has {len(groups)} groups")
    cat = {n: ds.var(n).is_categorical for n in model.observed()}
    return Binding(model, NameTable.build(model, ds), kinds, levels, labels, groups, glabels, data_identity(ds), cat)


# ---- dataset checks (extension point: append a callable(model, ds) that raises SemRefused) ---------------------------

def _check_variables(model: SemModel, ds: Any) -> None:
    o = model.options
    for n in model.observed():
        v = ds.var(n)
        if v.role is Role.EXCLUDED:
            raise SemRefused("sem.model.excluded_variable", v.display_name)
        if _looks_like_id(v):
            raise SemRefused("sem.model.id_as_indicator", f"{v.display_name} (role {v.role.value}"
                             + (", name / label marks an identifier" if v.role not in _ID_ROLES else "") + ")")
        if n not in o.not_identifiers and sequential_id(ds, n):
            raise SemRefused("sem.model.sequential_id", f"{v.display_name} (distinct consecutive integers on every "
                                                        f"row)")
        if v.storage is Storage.DATETIME:
            raise SemRefused("sem.model.nominal_indicator", f"{v.display_name} is a date / time")
        if v.storage is Storage.STRING and n not in o.ordered:
            raise SemRefused("sem.model.nominal_indicator", f"{v.display_name} holds text values")
        if v.measure is Measure.NOMINAL and n not in o.treat_continuous:
            raise SemRefused("sem.model.nominal_indicator", f"{v.display_name} (nominal; list it in 'treat as "
                                                            f"continuous' only if its numeric codes are quantities)")
        if v.measure is Measure.NOMINAL and n in o.ordered:
            raise SemRefused("sem.model.nominal_indicator", f"{v.display_name} is nominal (unordered) and cannot be "
                                                            f"an ordered indicator")
        if v.measure in (Measure.ORDINAL, Measure.BINARY) and n not in o.ordered and n not in o.treat_continuous:
            raise SemRefused("sem.model.ordinal_undeclared", f"{v.display_name} ({v.measure.value})")
        if n in o.treat_continuous and v.storage is Storage.STRING:
            raise SemRefused("sem.model.nominal_indicator", f"{v.display_name} holds text values")
    if o.group:
        if o.group not in ds.variables:
            raise SemRefused("sem.options.group_invalid", f"{o.group!r} is not a dataset variable")
        g = ds.var(o.group)
        if g.role is Role.EXCLUDED or g.storage is Storage.DATETIME or \
                (not g.is_categorical and g.storage is not Storage.STRING):
            raise SemRefused("sem.options.group_invalid", f"{g.display_name} must be a categorical variable")


DATASET_CHECKS: list = [_check_variables]


def make_param(op: str, lhs: str, rhs: str = "", **kw: Any) -> Param:
    """Convenience for builders and tests."""
    return Param(op, lhs, rhs, **kw)
