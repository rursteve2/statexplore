"""Compare statistical approaches from an existing result (B-03).

From a fitted result, the registry's compatible approaches (analysis.approaches) are fitted AGAIN, explicitly, as new
results of their own; the original result is never changed. Two samples:

- common (default): every approach on the rows eligible for ALL of them. The restriction is made explicit as
  "is not missing" filters on the union of the approaches' variables, so each fit's recorded script, provenance and
  sample flow show it.
- original: every approach on its own complete cases of the current data view.

The comparison result holds the exact roster (every fit's result ID, analysis, options, n and the SHA-256 of its
1-based row positions), the overlap / exclusions against the common sample and against the original result, every
estimate / interval / test of every fit side by side, and fit criteria only where they are commensurate (ordinary
likelihoods on identical rows; never quasi-likelihoods, never two covariance estimators of the same fit). Nothing is
ranked by p, and no approach is chosen.
"""
from __future__ import annotations

import copy
import hashlib
import json
import uuid
from dataclasses import dataclass, field
from typing import Any

from ..core.dataset import Dataset
from ..core.derive import FilterSpec
from ..core.schema import AnalysisResult, EngineInfo, Status, Table
from .approaches import Approach, ApproachGroup, group_of

TWO_GROUP_KEYS = ("t_independent", "t_welch", "boot_two_group", "mann_whitney", "ks_two_sample")
CARRY = ("alternative", "conf", "mu", "p0", "event", "interactions", "seed", "boot_draws", "correct", "max_predictors")
MODES = ("common", "original")


class CompareError(ValueError):
    pass


@dataclass
class PlanItem:
    approach: Approach
    variables: dict[str, list[str]]
    options: dict[str, Any]
    refused: str = ""
    rows: list[int] = field(default_factory=list)       # planned 1-based row positions
    orientation: str = ""

    @property
    def label(self) -> str:
        return self.approach.label


@dataclass
class Plan:
    source: AnalysisResult
    group: ApproachGroup
    mode: str
    items: list[PlanItem]
    view: Dataset
    treatments: list[Any]
    common_rows: list[int]
    own_rows: dict[str, list[int]]
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])

    def runnable(self) -> list[PlanItem]:
        return [i for i in self.items if not i.refused]


def rows_sha(rows: list[int]) -> str:
    """The same identity as the B-04 sample flow (core.missing.flow_record)."""
    return hashlib.sha256(",".join(map(str, rows)).encode()).hexdigest()


def _roles(source: AnalysisResult, me: Approach) -> dict[str, list[str]]:
    by_slot = {k: [v.get("name") if isinstance(v, dict) else str(v) for v in vs]
               for k, vs in (source.inputs.get("variables") or {}).items()}
    return {role: list(by_slot.get(slot, [])) for role, slot in me.slots.items()}


def _source_pair(source: AnalysisResult, view: Dataset, roles: dict[str, list[str]]) -> tuple | None:
    """The two groups the source compared, in its order: its group1 / group2 options, otherwise the first two rows of
    its group table (labels mapped back to codes). None when the source does not record them."""
    opts = source.inputs.get("options") or {}
    if opts.get("group1") is not None and opts.get("group2") is not None:
        return opts["group1"], opts["group2"]
    g = roles["group"][0]
    t = next((t for t in source.tables if "group" in t.columns and t.name in ("Group descriptives", "Sample")
              and len(t.rows) == 2), None)
    if t is None:
        return None
    by_label = {view.level_label(g, c): c for c in view.levels(g)}
    labels = [r[t.columns.index("group")] for r in t.rows]
    if not all(lb in by_label for lb in labels):
        return None
    return by_label[labels[0]], by_label[labels[1]]


def _orientation_pair(res: AnalysisResult) -> tuple[str, str] | None:
    """The direction a fit used, from STRUCTURED fields (AUD11-06): its two-row group table in the fit's own order (the
    first group is the first of the comparison), else its group1 / group2 options. Never parsed from note text."""
    for t in res.tables:
        if "group" in t.columns and len(t.rows) == 2:
            g = [str(r[t.columns.index("group")]) for r in t.rows]
            return g[0], g[1]
    o = res.inputs.get("options") or {}
    if o.get("group1") is not None and o.get("group2") is not None:
        return str(o["group1"]), str(o["group2"])
    return None


def _orientation(res: AnalysisResult) -> str:
    p = _orientation_pair(res)
    return "" if p is None else f"{p[0]} vs {p[1]} (first minus / relative to second)"


def _flow_rows(ds: Dataset, names: list[str]) -> list[int]:
    from ..core.missing import sample_flow

    return sample_flow(ds, [n for n in names if n])["row_positions"]


def plan(source: AnalysisResult, ds: Dataset, keys: list[tuple[str, tuple]] | None = None,
         mode: str = "common") -> Plan:
    """`keys`: the chosen approaches as (production key, sorted fixed options); None = every registered member."""
    from .builders import BY_KEY
    from .framework import AnalysisInputError, validate
    from .measurement import TreatmentError, apply_treatments, as_treatments

    if mode not in MODES:
        raise CompareError(f"unknown sample mode {mode!r}")
    if source.status not in (Status.OK, Status.WARNING):
        raise CompareError(f"the source result did not complete (status {source.status.value}); nothing to compare")
    opts0 = dict(source.inputs.get("options") or {})
    hit = group_of(source.kind, opts0)
    if hit is None:
        raise CompareError("no compatible approaches are registered for this analysis")
    group, me = hit
    used = {k for k, vs in (source.inputs.get("variables") or {}).items() if vs}
    extra = sorted(used - set(me.slots.values()))
    if extra:   # e.g. a nonlinear term of lm: the other approaches cannot carry it, so they would fit another model
        raise CompareError(f"the source result also uses {', '.join(extra)}, which the compatible approaches do not "
                           "take: they would fit a different model")
    roles = _roles(source, me)
    missing = [r for r in group.roles if not roles.get(r) and r != "exposure"]
    if missing:
        raise CompareError(f"the source result does not record the role(s) {', '.join(missing)}")
    for names in roles.values():
        for n in names:
            if n not in ds.variables:
                raise CompareError(f"variable {n!r} of the source result is not in the current data")
    members = [a for a in group.members
               if keys is None or (a.key, tuple(sorted(a.options.items()))) in {(k, tuple(o)) for k, o in keys}]
    if len(members) < 2:
        raise CompareError("choose at least two approaches")
    treatments = as_treatments([{k: v for k, v in t.items() if k != "description"}
                                for t in (source.inputs.get("treatments") or [])])
    try:
        tview = apply_treatments(ds, treatments)
    except TreatmentError as e:
        raise CompareError(f"the source result's variable treatment no longer applies: {e}") from None
    names = list(dict.fromkeys(n for role in group.roles for n in roles.get(role, [])))
    pair = _source_pair(source, tview, roles) if "group" in roles else None
    if pair is not None:
        # AUD9-02: the source compared exactly these two groups (in this order); every approach uses the same subset
        g = roles["group"][0]
        rows_g = set(tview.analysis_column(g).iloc[[r - 1 for r in _flow_rows(tview, names)]].dropna())
        if rows_g - set(pair):
            tview = copy.copy(tview)
            tview.filters = list(tview.filters) + [FilterSpec(g, "in", list(pair))]
            tview.changes = []
    own = _flow_rows(tview, names)
    view = tview
    if mode == "common":
        view = copy.copy(tview)
        view.filters = list(tview.filters) + [FilterSpec(n, "not_missing") for n in names]
        view.changes = []
    common = _flow_rows(view, names) if mode == "common" else own
    items = []
    for a in members:
        spec = BY_KEY[a.key]
        sopts = {o.key: o for o in spec.options}
        vars_ = {slot: list(roles.get(role, [])) for role, slot in a.slots.items()}
        opts: dict[str, Any] = {}
        for k in CARRY:
            if k in opts0 and k in sopts:
                o = sopts[k]
                if not o.choices or opts0[k] in [c[0] for c in o.choices]:
                    opts[k] = opts0[k]
        opts.update(a.options)
        item = PlanItem(a, vars_, opts)
        if "group" in roles and a.key in TWO_GROUP_KEYS:
            g = roles["group"][0]
            present = [c for c in view.levels(g) if c in set(view.analysis_column(g).iloc[[r - 1 for r in common]])]
            if len(present) != 2:      # refused BEFORE R (AUD9-02), never sent to fail there
                item.refused = (f"{view.var(g).display_name} has {len(present)} categories in the analysed rows; "
                                f"{a.label} compares exactly two")
            elif "group1" in sopts and "group2" in sopts:
                opts["group1"], opts["group2"] = pair if pair is not None else present   # the source's orientation
                lab = lambda c: view.level_label(g, c)  # noqa: E731
                item.orientation = f"{lab(opts['group1'])} vs {lab(opts['group2'])}"
            else:
                item.orientation = "first level minus second level of the factor (read back from the fit)"
        if not item.refused:
            try:
                validate(spec, view, vars_, opts)
            except AnalysisInputError as e:
                item.refused = str(e)
        item.rows = list(common)
        items.append(item)
    if len([i for i in items if not i.refused]) < 2:
        raise CompareError("fewer than two approaches can be fitted here: " + "; ".join(
            f"{i.label}: {i.refused}" for i in items if i.refused))
    return Plan(source, group, mode, items, view, treatments, common, {"own": own})


def _facts(result: AnalysisResult) -> list[Any]:
    from .reporting import is_diagnostic, table_facts

    out = []
    for t in result.tables:
        if is_diagnostic(t.name) or t.name.lower().startswith(("group descriptives", "coefficient covariance",
                                                               "robust covariance", "model fit")):
            continue
        out += [f for f in table_facts(t) if f.has_inference()]
    return out


def _fit_row(result: AnalysisResult) -> dict[str, Any]:
    t = next((t for t in result.tables if t.name == "Model fit" and t.rows), None)
    if t is None:
        return {}
    r = dict(zip(t.columns, t.rows[0]))
    return {"AIC": r.get("AIC"), "BIC": r.get("BIC"), "logLik": r.get("logLik", r.get("log_likelihood"))}


def run(session, p: Plan) -> list[tuple[AnalysisResult, dict[str, bytes]]]:
    """Fit every runnable approach (new results), then the comparison result. Returns [(result, artifacts)], the
    comparison last."""
    from .builders import BY_KEY
    from .framework import run_analysis

    fits: list[tuple[PlanItem, AnalysisResult, dict[str, bytes]]] = []
    for item in p.runnable():
        res, art = run_analysis(session, p.view, BY_KEY[item.approach.key], item.variables, item.options,
                                title=f"{item.label} — compare approaches ({'common' if p.mode == 'common' else 'own'} sample)",
                                treatments=p.treatments)
        res.values["comparison_member"] = {"comparison_id": p.id, "source_result": p.source.id, "sample": p.mode,
                                           "approach": item.label}
        fits.append((item, res, art))
    return [(r, a) for _i, r, a in fits] + [(summarize(p, [(i, r) for i, r, _a in fits]), {})]


def summarize(p: Plan, fits: list[tuple[PlanItem, AnalysisResult]]) -> AnalysisResult:
    src = p.source
    sflow = src.values.get("sample_flow") or {}
    src_sha = sflow.get("row_positions_sha256")
    own, common = p.own_rows["own"], p.common_rows
    own_sha, common_sha = rows_sha(own), rows_sha(common)
    reproducible = src_sha is not None and src_sha == own_sha
    msgs: list[str] = []
    roster_rows, roster = [], []

    def roster_row(label, key, res, sample, sha, note=""):
        opts = json.dumps(res.inputs.get("options") or {}, sort_keys=True, default=str)
        roster_rows.append([label, key, res.id, sample, res.status.value, res.n_used, sha, _orientation(res), opts,
                            note])

    roster_row(f"{src.title} (original result, as recorded)", src.kind, src, "original (as recorded)", src_sha or "",
               "" if reproducible else ("its rows are not the current complete cases (data, filters or coding changed "
                                        "since it was fitted)" if src_sha else "no row identity was recorded"))
    for item, res in fits:
        fsha = (res.values.get("sample_flow") or {}).get("row_positions_sha256", "")
        note = ""
        if res.status not in (Status.OK, Status.WARNING):
            note = "fit did not complete: " + "; ".join(res.messages)[:300]
            msgs.append(f"Check: {item.label} did not complete")
        elif fsha and fsha != rows_sha(item.rows):
            note = "analysed rows differ from the planned sample"
            msgs.append(f"Check: {item.label}: analysed rows differ from the planned sample")
        roster_row(item.label, item.approach.key, res, "common eligible sample" if p.mode == "common" else "own complete "
                   "cases", fsha, note)
        roster.append({"result_id": res.id, "label": item.label, "key": item.approach.key,
                       "options": res.inputs.get("options") or {}, "sample": p.mode, "n_used": res.n_used,
                       "rows_sha256": fsha, "orientation": _orientation(res)})
    pairs = {}
    by_id = {res.id: res for _item, res in fits}
    for row in roster:
        pr = _orientation_pair(by_id[row["result_id"]]) if row["result_id"] in by_id else None
        if pr is not None:
            pairs[row["label"]] = pr
    if len(set(pairs.values())) > 1:     # AUD9-02: never mix orientations silently
        msgs.append("Check: the approaches are oriented differently (" + "; ".join(
            f"{k}: {a} vs {b}" for k, (a, b) in pairs.items()) + "): their signs are not directly comparable")
    for item in p.items:
        if item.refused:
            roster_rows.append([item.label, item.approach.key, None, "not fitted", "refused", None, "", item.orientation,
                                json.dumps(item.options, sort_keys=True, default=str), item.refused])
            msgs.append(f"Check: {item.label} was not fitted: {item.refused}")
    tables = [Table("Approaches compared (exact roster)",
                    ["approach", "analysis", "result_id", "sample", "status", "n", "rows_sha256", "orientation", "options",
                     "note"],
                    roster_rows, notes="Every fit is its own result in the history (the original result is unchanged). "
                    "rows_sha256 = SHA-256 of the 1-based analysed row positions (the B-04 sample identity); equal "
                    "values mean exactly the same rows. No approach is selected, and nothing is ranked by p.")]
    own_set, common_set = set(own), set(common)
    ov = [["own complete cases (current data)", len(own), len(own_set & common_set), len(own_set - common_set),
           own_sha == common_sha],
          ["original result (as recorded)", src.n_used, len(own_set & common_set) if reproducible else None,
           (len(own_set - common_set) if reproducible else None), (src_sha == common_sha) if src_sha else None]]
    tables.append(Table("Sample overlap and exclusions", ["sample", "n", "rows_in_common_sample",
                                                          "rows_excluded_from_common_sample", "same_rows_as_common"],
                        ov, notes=f"Common eligible sample: {len(common)} rows (complete on "
                        f"{', '.join(p.view.var(n).display_name for n in dict.fromkeys(v for i in p.items for vs in i.variables.values() for v in vs))}"
                        f"{' after the current filters' if p.view.filters else ''}). "
                        + ("" if reproducible else "The original result's rows cannot be re-derived from the current "
                           "data (its row identity differs or was not recorded): its overlap is not computed, only n "
                           "is compared.")))
    side = []
    for item, res in fits:
        for f in _facts(res):
            side.append([item.label, f.table, f.label, f.estimate[0] if f.estimate else None,
                         f.estimate[1] if f.estimate else None, f.ratio[0] if f.ratio else None,
                         f.ratio[1] if f.ratio else None, f.ci[0] if f.ci else None, f.ci[1] if f.ci else None,
                         f.statistic[0] if f.statistic else None, f.statistic[1] if f.statistic else None,
                         "; ".join(f"{c} {v:g}" for c, v in f.df) or None, f.p, f.log10_p])
    tables.append(Table("Estimates side by side", ["approach", "table", "row", "estimate_column", "estimate",
                                                   "ratio_column", "ratio", "ci_low", "ci_high", "statistic_name",
                                                   "statistic", "df", "p", "log10_p"], side,
                        notes="Each fit's own estimates, intervals and tests as stored in its result. Approaches with "
                        "different estimands (see 'How the approaches differ') are shown side by side, not as the "
                        "same quantity. Nothing is ranked by p."))
    tables.append(_criteria(p, fits))
    tables.append(Table("How the approaches differ", ["approach", "analysis", "estimand"],
                        [[i.label, i.approach.key, i.approach.estimand] for i in p.items],
                        notes=p.group.relation))
    status = Status.WARNING if msgs else Status.OK
    eng = fits[0][1].engine if fits else EngineInfo("R", "")
    cmp = AnalysisResult(
        kind="approach_comparison", title=f"Compare approaches — {p.group.label}", engine=eng,
        script="# This comparison runs no R code of its own: each approach is a separate fit whose exact script is "
               "its own result\n# (View Code > Sensitivity on this comparison shows them in roster order).\n",
        inputs={"source_result": src.id, "group": p.group.id, "mode": p.mode,
                "options": {"conf": (src.inputs.get("options") or {}).get("conf", 0.95)},
                "approaches": [i.label for i in p.items]},
        status=status, n_used=len(common), tables=tables, messages=msgs,
        missing_data=("Common eligible sample: rows complete on every approach's variables (explicit 'is not missing' "
                      "filters)" if p.mode == "common" else "Each approach on its own complete cases"))
    cmp.id = p.id
    cmp.values["comparison"] = {"source_result": src.id, "group": p.group.id, "mode": p.mode, "roster": roster,
                                "common_rows_sha256": common_sha, "own_rows_sha256": own_sha,
                                "source_rows_sha256": src_sha, "selection": "none: no approach is chosen"}
    cmp.values["notes"] = [p.group.relation, "No approach is selected and nothing is ranked by p-value."]
    return cmp


def _ic_signature(item: PlanItem, res: AnalysisResult) -> dict[str, Any]:
    """EXT-A3-06: what must be identical (and recorded) before AIC / BIC are differenced."""
    from .ic_compat import coding_of, offset_of, signature

    ident = res.values.get("identity") if isinstance(res.values.get("identity"), dict) else {}
    return signature(response=ident.get("response"),
                     rows=(res.values.get("sample_flow") or {}).get("row_positions_sha256"),
                     coding=coding_of(res.inputs.get("options")), likelihood=item.approach.likelihood,
                     offset=offset_of(res.inputs.get("variables")))


def _criteria(p: Plan, fits: list[tuple[PlanItem, AnalysisResult]]) -> Table:
    """AIC / BIC only between ordinary likelihoods fitted to identical rows, response values, coding and offset (all
    recorded); a reason for everything else (EXT-A3-06)."""
    from .ic_compat import deltas, why_not_comparable

    ml = [(item, res, _fit_row(res), _ic_signature(item, res))
          for item, res in fits if item.approach.likelihood == "ml" and _fit_row(res).get("AIC") is not None
          and res.status in (Status.OK, Status.WARNING)]
    why_not = why_not_comparable([m[3] for m in ml])
    comparable = not why_not
    in_ml = {id(m[1]) for m in ml}
    rows = []
    for item, res in fits:                 # roster order (AUD9-06)
        if id(res) in in_ml:
            fr = _fit_row(res)
            rows.append([item.label, fr.get("logLik"), fr.get("AIC"), fr.get("BIC"), None, None, why_not])
            continue
        lk = item.approach.likelihood
        why = {"quasi": "quasi-likelihood: no ordinary likelihood, so no AIC / BIC (never compared)",
               "same_fit": "the same fitted model as the classical fit; information criteria cannot compare "
                           "covariance estimators",
               "": "a test, not a likelihood model: no information criterion"}.get(lk, "no AIC reported by this fit")
        if lk == "ml" and res.status not in (Status.OK, Status.WARNING):
            why = "the fit did not complete"
        rows.append([item.label, None, None, None, None, None, why])
    da = deltas([r[2] if id(res) in in_ml else None for r, (_i, res) in zip(rows, fits)], comparable)
    db = deltas([r[3] if id(res) in in_ml else None for r, (_i, res) in zip(rows, fits)], comparable)
    for r, a, b in zip(rows, da, db):
        r[4], r[5] = a, b
    note = ("Differences from the smallest value among ordinary likelihood fits to identical rows, outcome values, "
            "outcome coding and offset (each recorded by the fit; otherwise the differences are blank with the reason). "
            "A difference describes penalized fit; it is not a test and does not select an approach.")
    if p.group.id == "counts":
        note += (" Poisson is the boundary case of NB2 (theta -> infinity): the usual chi-square likelihood-ratio test "
                 "is not valid there and is not reported.")
    return Table("Fit criteria (commensurate likelihoods only)",
                 ["approach", "logLik", "AIC", "BIC", "delta_AIC", "delta_BIC", "not_available_reason"], rows, notes=note)
