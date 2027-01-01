"""Declarative analysis specs: role slots + options -> R body -> AnalysisResult.

A spec knows nothing about Qt. The Analysis Builder generates its form from
`slots` and `options`, and tests call `run_analysis()` directly.
"""
from __future__ import annotations

import math
import numbers
import re
from dataclasses import dataclass, field
from typing import Any, Callable

from ..core.dataset import Dataset
from ..core.schema import AnalysisResult, Status, Table
from ..core.variables import Measure, Role, Storage
from ..rbridge.codegen import alias, r_num, r_str, r_vec
from .session import RSession

KIND_LABELS = {
    "continuous": "continuous",
    "categorical": "categorical (nominal/ordinal)",
    "binary": "exactly two values",
    "any": "continuous or categorical",
    "rankable": "continuous or ordinal",
    "ordinal": "ordinal (ordered categories)",
}


class AnalysisInputError(ValueError):
    """User-facing message explaining why an analysis cannot run."""


@dataclass
class Slot:
    key: str
    label: str
    kind: str                 # continuous | categorical | binary | any
    min: int = 1
    max: int = 1
    help: str = ""


@dataclass
class Option:
    key: str
    label: str
    kind: str                 # float | int | choice | bool | level (a category of the variable in `slot`) | text
    default: Any
    choices: list[tuple[str, str]] | None = None   # (value, label)
    min: float | None = None
    max: float | None = None
    help: str = ""
    slot: str = ""            # kind "level": the slot whose variable's categories are offered
    required: bool = True     # kind "level": False = may be left unset (the builder's default applies)
    extra_slots: tuple[str, ...] = ()   # kind "level": further slots whose categories are offered too (union)
    decimals: int = 4         # kind "float": decimals shown / accepted by the form (raw-unit margins need more)


@dataclass
class AnalysisSpec:
    key: str
    family: str
    label: str
    description: str
    slots: list[Slot]
    options: list[Option]
    packages: list[str]
    build: Callable[["Ctx"], str]
    n_plots: int = 0
    missing_data: str = "Complete cases on the analysis variables (listwise deletion)."
    # Optional extra validation (ds, variables, cleaned options) -> raises AnalysisInputError.
    check: Callable[[Dataset, dict[str, list[str]], dict[str, Any]], None] | None = None
    # W1.03: slots whose variable may be constant in the analysed rows (a paired column, an all-success binary outcome);
    # the builder handles the degenerate case itself with an explicit status. Every other slot keeps the refusal.
    constant_ok: tuple[str, ...] = ()
    # v1.6.0 (A06): slots whose variable may have many categories (a rater identifier); the "id" / "variables" slots
    # always may
    many_levels_ok: tuple[str, ...] = ()
    # v1.9.0: slots whose variable may also be used in another slot (Fine-Gray: a predictor that also forms the censoring groups)
    shared_ok: tuple[str, ...] = ()
    # v1.9.0: record what the analysis read, so that the result is marked out of date when it changes (core.data_used)
    track_data: bool = False
    # Optional expensive check run by run_analysis only (the worker), never by the GUI's pre-run validation (AUD6-02)
    preflight: Callable[[Dataset, dict[str, list[str]], dict[str, Any]], None] | None = None
    # v1.6.0 (F03 pairwise matrices): (option key, value) that declares pairwise deletion. When the request sets it, the
    # shared per-variable checks use each variable's OWN available rows instead of the complete cases of all chosen
    # variables (the spec's `check` then owns the per-pair rules). None (default): unchanged listwise validation.
    pairwise_when: tuple[str, Any] | None = None
    # v1.6.0 (workstream G): optional post-processing of a completed run (result, dataset, variables, cleaned options)
    # -> result, applied by run_analysis on every surface (Analysis Builder, workspaces, worked examples) before the
    # stored interpretation is formed; None = unchanged behaviour
    finalize: Callable[[AnalysisResult, Dataset, dict[str, list[str]], dict[str, Any]], AnalysisResult] | None = None


@dataclass
class Ctx:
    """What a builder sees: the dataset, validated parameters, and plot file paths."""
    ds: Dataset
    vars: dict[str, list[str]]           # slot key -> variable names
    opts: dict[str, Any]
    plot_paths: list[str] = field(default_factory=list)

    def a(self, name: str) -> str:
        return alias(self.ds.var(name).alias)

    def aliases(self, slot: str) -> list[str]:
        return [self.a(n) for n in self.vars.get(slot, [])]

    def one(self, slot: str) -> str:
        return self.aliases(slot)[0]

    def used(self, *slots: str) -> list[str]:
        out: list[str] = []
        for s in slots:
            for a in self.aliases(s):
                if a not in out:
                    out.append(a)
        return out

    def is_cat(self, name_or_alias: str) -> bool:
        v = self.ds.by_alias(name_or_alias) if re.fullmatch(r"v\d{3,}", name_or_alias) else self.ds.var(name_or_alias)
        return v.is_categorical

    def num(self, key: str) -> str:
        return r_num(self.opts[key])

    def str_(self, key: str) -> str:
        return r_str(self.opts[key])

    def vec(self, items: list[Any]) -> str:
        return r_vec(items)


# ---- validation -------------------------------------------------------------

def _matches(ds: Dataset, name: str, kind: str) -> bool:
    v = ds.var(name)
    if v.storage is Storage.DATETIME:
        return False
    if kind == "continuous":
        return v.measure is Measure.CONTINUOUS and v.storage is Storage.NUMERIC
    if kind == "categorical":
        return v.is_categorical
    if kind == "binary":
        return ds.analysis_frame([name])[name].dropna().nunique() == 2
    if kind == "any":
        return v.is_categorical or (v.measure is Measure.CONTINUOUS and v.storage is Storage.NUMERIC)
    if kind == "ordinal":
        return v.measure is Measure.ORDINAL
    if kind == "rankable":
        return v.measure is Measure.ORDINAL or (v.measure is Measure.CONTINUOUS and v.storage is Storage.NUMERIC)
    raise ValueError(kind)


def treatable(ds: Dataset, name: str) -> bool:
    """A numeric categorical variable that may be treated as continuous for one analysis (§6)."""
    from .measurement import continuous_problem

    v = ds.var(name)
    return v.is_categorical and v.storage is Storage.NUMERIC and not continuous_problem(ds, name)


def eligible(ds: Dataset, slot: Slot, offer_treatment: bool = False) -> list[str]:
    """Variables offered for a slot: right kind, not constant, and not the ID (except in ID slots).
    With `offer_treatment`, continuous slots also list numeric categorical variables, which
    become usable once the user ticks "treat as continuous for this analysis"."""
    from ..core.variables import Role

    out = []
    for n in ds.names():
        v = ds.var(n)
        if v.role is Role.ID and slot.key != "id":
            continue
        ok = _matches(ds, n, slot.kind) or (offer_treatment and slot.kind in ("continuous", "rankable")
                                            and treatable(ds, n))
        if ok and ds.analysis_frame([n])[n].dropna().nunique() > 1:
            out.append(n)
    return out


def validate(spec: AnalysisSpec, ds: Dataset, vars_: dict[str, list[str]], opts: dict[str, Any]) -> dict[str, Any]:
    seen: dict[str, str] = {}
    for slot in spec.slots:
        chosen = vars_.get(slot.key, [])
        if len(chosen) < slot.min:
            need = "at least one variable" if slot.min == 1 else f"at least {slot.min} variables"
            raise AnalysisInputError(f"{slot.label}: choose {need}.")
        if len(chosen) > slot.max:
            raise AnalysisInputError(f"{slot.label}: choose at most {slot.max}.")
        for n in chosen:
            if n in seen and slot.key not in spec.shared_ok:
                raise AnalysisInputError(f"{ds.var(n).display_name} is used in both "
                                         f"'{seen[n]}' and '{slot.label}'.")
            seen.setdefault(n, slot.label)
            if not _matches(ds, n, slot.kind):
                hint = ""
                if slot.kind in ("continuous", "rankable") and treatable(ds, n):
                    hint = (f" It is {ds.var(n).measure.value} in this project: tick \"Treat "
                            f"{ds.var(n).display_name} as continuous for this analysis\" to use its numeric codes.")
                raise AnalysisInputError(f"{slot.label}: {ds.var(n).display_name} must be "
                                         f"{KIND_LABELS[slot.kind]}.{hint}")
    from .models import variable_problem

    chosen_all = [n for names in vars_.values() for n in names]
    _require_current(ds, chosen_all, AnalysisInputError)     # D01 / D04: no stale derived input, no stale sample
    pairwise = False
    if spec.pairwise_when is not None:
        pk, pv = spec.pairwise_when
        default = next((o.default for o in spec.options if o.key == pk), None)
        pairwise = opts.get(pk, default) == pv
    if chosen_all:
        frame = ds.analysis_frame(list(dict.fromkeys(chosen_all))).dropna()
        for slot in spec.slots:
            for n in vars_.get(slot.key, []):
                if pairwise:          # each variable on its own available rows (pairwise deletion declared)
                    frame = ds.analysis_frame([n]).dropna()
                why = variable_problem(ds, n, frame, allow_many_levels=slot.key in ("id", "variables")
                                       or slot.key in spec.many_levels_ok,
                                       allow_constant=slot.key in spec.constant_ok)
                if why:
                    raise AnalysisInputError(why)
    clean: dict[str, Any] = {}
    for o in spec.options:
        val = opts.get(o.key, o.default)
        if o.kind in ("float", "int"):
            val = _finite_number(o, val)
        elif o.kind == "bool":
            val = bool(val)
        elif o.kind == "text":
            val = "" if val is None else val
            if not isinstance(val, str):
                raise AnalysisInputError(f"{o.label} must be text (got {type(val).__name__}).")
            bad = sorted({f"U+{ord(c):04X}" for c in val if ord(c) < 32 and c not in "\t\n\r" or 0x7F <= ord(c) < 0xA0
                          or 0xD800 <= ord(c) <= 0xDFFF or ord(c) in (0xFFFE, 0xFFFF)})   # not XML / UTF-8 safe
            if bad:   # AUD3-03: NUL broke the R run; other control characters broke DOCX export
                raise AnalysisInputError(f"{o.label} contains control characters ({', '.join(bad)}); remove them.")
        elif o.kind == "choice" and val not in [c[0] for c in o.choices or []]:
            raise AnalysisInputError(f"{o.label}: invalid choice {val!r}.")
        elif o.kind == "level":
            chosen = vars_.get(o.slot, [])
            if val is None and o.required:
                raise AnalysisInputError(f"{o.label}: choose a category.")
            pool = level_pool(o, vars_)
            if val is not None and chosen and not any(val in ds.levels(n) for n in pool):
                raise AnalysisInputError(f"{o.label}: {val!r} is not a category of "
                                         f"{' / '.join(ds.var(n).display_name for n in pool)}.")
        if o.min is not None and val < o.min or o.max is not None and val > o.max:
            raise AnalysisInputError(f"{o.label} must be between {o.min} and {o.max}.")
        clean[o.key] = val
    if spec.check is not None:
        spec.check(ds, vars_, clean)
    return clean


def _require_current(ds: Dataset, names: list[str], error: type) -> None:
    """v1.6.0 D01 / D04: a stale derived variable (d01.derive.stale_source) or a centred variable whose eligible sample
    differs from the analysed rows (d04.center.stale_sample) is refused before any fit (re-derive it explicitly)."""
    from statexplore.core.refusals import Refused

    check = getattr(ds, "require_current", None)
    if check is None:
        return
    try:
        check(names)
    except Refused as e:
        raise error(str(e)) from None


def _finite_number(o: Option, val: Any) -> float | int:
    """W0-D13: a numeric option must be a finite real number before anything reaches R. NaN / +-inf (mu = inf gave
    t = -Inf, p = 0; conf = NaN reached t.test), values too large for a double (10**400), booleans and text (coerced
    by float()) are refused with the option's name, never converted."""
    if isinstance(val, bool) or not isinstance(val, numbers.Real):
        raise AnalysisInputError(f"{o.label} must be a number (got {type(val).__name__}).")
    try:
        x = float(val)
    except OverflowError:
        raise AnalysisInputError(f"{o.label} must be a finite number.") from None
    if not math.isfinite(x):
        raise AnalysisInputError(f"{o.label} must be a finite number.")
    if o.kind == "int":
        if x != int(x):
            raise AnalysisInputError(f"{o.label} must be a whole number.")
        return int(x)
    return x


def level_pool(o: Option, vars_: dict[str, list[str]]) -> list[str]:
    """Variables whose categories a 'level' option may take: the slot's first variable (inherited behaviour) or, with
    `extra_slots` / a multi-variable slot of such an option, every chosen variable of those slots (AUD3-04)."""
    chosen = vars_.get(o.slot, [])
    if not o.extra_slots:
        return chosen[:1]
    return [n for s in (o.slot, *o.extra_slots) for n in vars_.get(s, [])]


# ---- running & parsing --------------------------------------------------------

PAIRWISE_SAMPLES = frozenset({"cor_matrix"})   # analyses whose rows differ per pair (pairwise deletion)


_GROUP_PAIRS = (("group1", "group2"), ("first_group", "second_group"))


def two_group_selection(ctx: "Ctx") -> tuple[str, list[Any]] | None:
    """EXT-A3-08: (grouping variable, [first, second]) when a two-group analysis (t / rank / margin / proportion tests)
    compares two CHOSEN groups of its grouping variable; None otherwise (the variable then has exactly two groups)."""
    g = (ctx.vars.get("group") or [None])[0]
    if g is None:
        return None
    for k1, k2 in _GROUP_PAIRS:
        a, b = ctx.opts.get(k1), ctx.opts.get(k2)
        if a is not None and b is not None:
            return g, [a, b]
    return None


def run_analysis(session: RSession, ds: Dataset, spec: AnalysisSpec, vars_: dict[str, list[str]],
                 opts: dict[str, Any] | None = None, internal: dict[str, Any] | None = None,
                 title: str | None = None, treatments: list[Any] | None = None,
                 ) -> tuple[AnalysisResult, dict[str, bytes]]:
    """`internal` holds program-built options that never come from the UI (e.g. an explicit
    model formula from the discovery engine); values must be built from validated aliases.
    `treatments` are analysis-specific encodings (measurement.VariableTreatment): this
    analysis sees a view of the dataset; the project metadata is not changed."""
    from .measurement import TreatmentError, apply_treatments, as_treatments, record

    project_ds = ds
    try:
        ds = apply_treatments(ds, as_treatments(treatments))
    except TreatmentError as e:
        raise AnalysisInputError(str(e)) from None
    from ..core.registry import refusal

    why = refusal(spec.key, "ordinary")       # W1-AUD-06: the registry governs direct invocation too
    if why:
        raise AnalysisInputError(why)
    clean = validate(spec, ds, vars_, opts or {})
    if spec.preflight is not None:
        spec.preflight(ds, vars_, clean)
    clean.update(internal or {})
    plot_paths = [session.new_plot_path() for _ in range(spec.n_plots)]
    ctx = Ctx(ds=ds, vars={k: list(v) for k, v in vars_.items()}, opts=clean,
              plot_paths=[p.as_posix() for p in plot_paths])
    body = spec.build(ctx)
    from .plots import payload_r

    body += payload_r(spec.key, ctx)     # B-07: plot data from the SAME fitted object, in the same run (never fatal)
    from .pred_basis import ordinary_r as basis_r

    body += basis_r(spec.key, ctx)       # REQ-10 (alpha.7): stored prediction basis, same run (never fatal)
    inputs = {
        "analysis": spec.key,
        "variables": {k: [{"name": n, "alias": ds.var(n).alias} for n in v] for k, v in ctx.vars.items()},
        "options": clean,
        "filters": [f.describe() for f in ds.filters],
    }
    dependence = independence_check(ds, spec, ctx.vars)
    used = None
    if spec.track_data:      # taken before R starts: the data can be changed on the dataset page while R calculates
        from ..core import data_used
        from ..core.identity import view_id

        view = view_id(ds)
        used = data_used.record(project_ds, [n for v in ctx.vars.values() for n in v])
    result, raw = session.run(ds, kind=spec.key, title=title or spec.label, body=body,
                              packages=spec.packages, inputs=inputs)
    if used:
        if result.values["analysis_provenance"]["view_id"] != view:      # changed before R had read them
            raise AnalysisInputError("The data were changed while the analysis was starting. Run it again.")
        result.values[data_used.KEY] = used
    result.missing_data = spec.missing_data
    record(result, ds)
    try:   # B-04: sequential sample flow (complete cases of the analysis variables), stored as a value, not a table
        from ..core.missing import flow_record, sample_flow

        names = [n for v in ctx.vars.values() for n in v]
        flow = flow_record(sample_flow(ds, names, ctx.vars.get("id", [None])[0], groups=two_group_selection(ctx)))
        if "pairwise" in (spec.missing_data or "").lower() or spec.key in PAIRWISE_SAMPLES:
            flow["applies"] = False   # AUD4B-16: per-pair samples; complete cases are not this result's sample
        result.values["sample_flow"] = flow
    except Exception as e:  # noqa: BLE001 - a summary must never block the analysis; the failure is stated
        result.values["sample_flow"] = {"status": "unavailable", "reason": f"{type(e).__name__}: {e}"}
    if dependence and raw is not None:
        result.messages.append(f"Check: {dependence}")
        if result.status is Status.OK:
            result.status = Status.WARNING
    artifacts: dict[str, bytes] = {}
    names = _alias_map(ds)
    if raw is None:
        result.messages = [_rename(m, names) for m in result.messages]   # AUD2-10: v003 -> the variable's name
        return result, artifacts
    if isinstance(raw, dict) and raw.get("refusal") is not None:   # v1.6.0: typed refusal decided inside the script
        from .route_refusals import text as refusal_text, typed as typed_refusal

        rec = typed_refusal(raw["refusal"])
        rec["detail"] = _rename(rec["detail"], names)
        result.status = Status.INVALID
        result.values["refusal"] = rec
        result.n_used = _scalar(raw.get("n_used"))
        result.messages = [_rename(m, names) for m in result.messages] + [refusal_text(rec["id"], rec["detail"])]
        return result, artifacts
    for t in raw.get("tables") or []:
        result.tables.append(_parse_table(t, names))
    result.n_used = _scalar(raw.get("n_used"))
    if isinstance(raw.get("identity"), dict):
        from .descriptor import parse_identity

        result.values["identity"] = parse_identity(raw["identity"])
    if isinstance(raw.get("values"), dict):   # W1.02 / W1.06: supplementary typed values (e.g. an effect interval)
        def ren(v: Any) -> Any:                  # term names in display form, as in the tables
            if isinstance(v, dict):
                return {k: ren(x) for k, x in v.items()}
            return _rename(v, names) if isinstance(v, str) else [ren(x) for x in v] if isinstance(v, list) else v
        names = _alias_map(ds)
        result.values["supplement"] = {k: ren(v) for k, v in raw["values"].items()}   # kept out of the tables:
        #                                                                               accepted inventories unchanged
    if raw.get("draws") is not None:       # bootstrap distribution (W1.04): kept with the result for verification
        result.values["bootstrap_draws"] = [float(x) for x in _as_list(raw["draws"])]
    excluded = _scalar(raw.get("n_excluded"))
    if excluded:
        result.values["n_excluded"] = excluded
    result.values["notes"] = [_rename(str(n), names) for n in _as_list(raw.get("notes"))]
    if raw.get("plot_data") is not None:
        from .plots import parse as parse_plot

        from .plots import bind

        pdat = parse_plot(raw["plot_data"], spec.key)
        if isinstance(pdat.get("coef_names"), list):     # the same names as the coefficient table (aliases renamed)
            pdat["coef_names"] = [_rename(str(n), names) for n in pdat["coef_names"]]
        result.values["plot_data"] = bind(pdat, result)
    if raw.get("pred_basis") is not None:       # REQ-10 (alpha.7): the stored prediction basis (aliases kept)
        from . import pred_basis as PB

        result.values["pred_basis"] = PB.bind(PB.parse(raw["pred_basis"], _alias_map(ds)), result)
    checks = [_rename(str(c), names) for c in _as_list(raw.get("checks"))]
    if checks:
        result.messages.extend(f"Check: {c}" for c in checks)
        if result.status is Status.OK:
            result.status = Status.WARNING
    plot_refused = refusal(spec.key, "plot") if plot_paths else ""
    if plot_refused:                          # W1-AUD-06: a withdrawn plot operation attaches no plot
        result.messages.append(f"Plots not attached: {plot_refused}.")
    for p in plot_paths:
        if p.is_file() and not plot_refused:
            key = f"plots/{p.name}"
            artifacts[key] = p.read_bytes()
            result.plots.append(key)
    result.messages = [_rename(m, names) for m in result.messages]
    if spec.finalize is not None:
        result = spec.finalize(result, ds, ctx.vars, clean)
    from .interpret import brief

    if result.status.value in ("ok", "warning"):
        result.values["interpretation"] = brief(result)
    return result, artifacts


# Analyses that model repeated measurements themselves.
HANDLES_REPEATED = {"anova_rm", "anova_mixed"}


def independence_check(ds: Dataset, spec: AnalysisSpec, vars_: dict[str, list[str]]) -> str:
    """If a participant-ID variable is set and the analysed rows repeat IDs, the analysis's
    independence assumption is violated (§7.2 effective sample size)."""
    if spec.key in HANDLES_REPEATED:
        return ""
    ids = [v.name for v in ds.variables.values() if v.role is Role.ID]
    used = [n for names in vars_.values() for n in names]
    if not ids or not used:
        return ""
    frame = ds.analysis_frame(list(dict.fromkeys(used + ids[:1]))).dropna(subset=used)
    n_rows, n_ids = len(frame), frame[ids[0]].nunique()
    if n_ids >= n_rows:
        return ""
    return (f"The {n_rows:,} analysed rows come from only {n_ids:,} participants "
            f"({ds.var(ids[0]).display_name}). Rows from the same participant are not independent, "
            "so standard errors and p-values here are too small. Analyse one row per participant "
            "(e.g. filter to one wave) or use a mixed model (Phase 5).")


def _as_list(x: Any) -> list[Any]:
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def _scalar(x: Any) -> Any:
    if isinstance(x, list):
        return x[0] if x else None
    return x


def _alias_map(ds: Dataset) -> dict[str, str]:
    return {v.alias: v.display_name for v in ds.variables.values()}


_ALIAS_TOKEN = re.compile(r"(?<![A-Za-z0-9_.])v\d{3,4}")
_SEPARATORS = set(":*() ,|-~+^=.[]")


def _rename(text: str, names: dict[str, str]) -> str:
    """Replace internal aliases with display names. A factor coefficient such as
    'v014Female' becomes 'RAGENDER=Female'."""
    out: list[str] = []
    pos = 0
    for m in _ALIAS_TOKEN.finditer(text):
        token = m.group(0)
        # prefer the longest alias that is actually defined (v1000 vs v100 + "0")
        while token not in names and len(token) > 4:
            token = token[:-1]
        if token not in names:
            continue
        end = m.start() + len(token)
        out.append(text[pos:m.start()])
        out.append(names[token])
        if end < len(text) and text[end] not in _SEPARATORS:
            out.append("=")
        pos = end
    out.append(text[pos:])
    return "".join(out)


def _parse_table(t: dict[str, Any], names: dict[str, str], extra: dict[str, str] | None = None) -> Table:
    """`extra` maps internal non-alias tokens (e.g. sx_time) to display names."""
    if extra:
        base = names

        def names_fn(text: str) -> str:
            text = _rename(text, base)
            for k, v in extra.items():
                text = text.replace(k, v)
            return text
        return _parse_table_with(t, names_fn)
    return _parse_table_with(t, lambda text: _rename(text, names))


def _parse_table_with(t: dict[str, Any], rename) -> Table:
    columns = [str(c) for c in _as_list(t.get("columns"))]
    data = t.get("data") or {}
    cols = [_as_list(data.get(c)) for c in columns]
    n = max((len(c) for c in cols), default=0)
    rows = []
    for i in range(n):
        row = []
        for c in cols:
            v = c[i] if i < len(c) else None
            row.append(rename(v) if isinstance(v, str) else v)
        rows.append(row)
    row_names = [rename(str(r)) for r in _as_list(t.get("row_names"))]
    if row_names and len(row_names) != n:
        raise ValueError(f"Table {t.get('name')!r}: {len(row_names)} row names for {n} rows")
    return Table(
        name=rename(str(t.get("name", ""))),
        columns=[rename(c) for c in columns],
        rows=rows,
        row_names=row_names,
        notes=rename(str(t.get("notes") or "")),
    )


# ---- shared option sets -------------------------------------------------------

CONF = Option("conf", "Confidence level", "float", 0.95, min=0.5, max=0.999)
ALTERNATIVE = Option("alternative", "Alternative hypothesis", "choice", "two.sided",
                     [("two.sided", "Two-sided"), ("less", "Less"), ("greater", "Greater")])
ADJUST = Option("adjust", "Post hoc p-value adjustment", "choice", "holm",
                [("holm", "Holm"), ("tukey", "Tukey"), ("bonferroni", "Bonferroni"), ("none", "None")])
INTERACTIONS = Option("interactions", "Interactions among predictors", "choice", "none",
                      [("none", "None (main effects)"), ("two_way", "All two-way"),
                       ("full", "Full factorial (up to 4 predictors)")])
