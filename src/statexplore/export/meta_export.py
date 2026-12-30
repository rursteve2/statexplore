"""v1.8.0: export of one meta-analysis result.

`plan` prepares every file from the redacted contract (export.meta_fields) and knows every figure by name, so the preview shows
exactly what `export_publication` writes. The folder is new, and only a complete export is published (export.bundle).

    manuscript.md            one paragraph for a manuscript
    methods.md               methods with model, interval method, definitions and versions
    effects.csv              included studies: effect, variance, interval, weights (entered numbers only with consent)
    excluded_rows.csv        every other row with its state and reason
    sensitivity.csv          comparison analyses and leave-one-out, with row numbers
    subgroups.csv            subgroup estimates (when there are any)
    explanation_<level>.md   the three teaching levels
    notes.md                 free notes (only when selected)
    forest..., funnel...     figures of viz.meta_plots
    R/*.R, R/NOT_AVAILABLE.txt, R/study_data.csv
    versions.json            versions, digests, selected fields, SHA-256 of every file

Entered numbers of the studies (counts, means, SDs, published values) are written only with `include_data`; the R code
holds them, so without consent there is no R code file. No source is cited: the program knows none.
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
from pathlib import Path
from typing import Any, Callable, Iterable

from ..analysis.meta import report as RP
from ..analysis.meta import rviews as RV
from ..analysis.meta import teaching as T
from ..analysis.meta.check import DIGITS_FROM
from ..analysis.meta.model import MEASURE_NAMES, MODELS, Synthesis
from ..analysis.meta.refusals import MetaRefused
from ..analysis.meta.state import contract as contract_of
from ..analysis.meta.state import export_guard
from . import meta_fields as MF
from .bundle import INVENTORY, ExportError, export_transaction
from .sem_export import _csv

KIND = "meta_analysis"
MANIFEST, MANIFEST_SCHEMA = "versions.json", "sx-meta-publication/1"
FIGURE_FORMATS = ("svg", "pdf", "png")
FIGURES = ("forest", "funnel", "bubble", "leave_one_out")
NO_DATA = "the code holds the entered numbers of the studies, and you chose not to export them"
NO_SOURCES = ("The program knows no sources of the studies. Add their references yourself; none were made up.")
_ROLE = {"event_t": "events_intervention", "total_t": "total_intervention", "event_c": "events_comparison",
         "total_c": "total_comparison", "mean_t": "mean_intervention", "sd_t": "sd_intervention", "n_t": "n_intervention",
         "mean_c": "mean_comparison", "sd_c": "sd_comparison", "n_c": "n_comparison", "yi": "entered_estimate",
         "se": "entered_se", "vi": "entered_variance", "ci_low": "entered_ci_low", "ci_high": "entered_ci_high"}


# ---- texts -----------------------------------------------------------------------------------------------------------

def manuscript(c: dict[str, Any]) -> list[T.Sentence]:
    """One paragraph. Numbers are traced as in the teaching texts."""
    r = T._C(c)
    if c["state"] not in ("fitted", "single"):
        return T._no_result(r)
    out = []
    q = c["synthesis"]["question"]
    if all(q.get(k, "").strip() for k in ("intervention", "comparator", "outcome")):
        out.append(T.say("Question: {a} compared with {b}; outcome: {o}.", a=r.text("synthesis.question.intervention"),
                         b=r.text("synthesis.question.comparator"), o=r.text("synthesis.question.outcome")))
    if T._reversed(c):
        out.append(T.Sentence(T._reversed(c)))
    m = T._measure(r)
    if c["state"] == "single":
        out.append(T.say("One study was included, so nothing was pooled. Its " + m + " was {est} ({lv} CI {lo} to {hi}).",
                         lv=r.level(), **r.shown("single")))
    else:
        out.append(T.say("We combined {k} studies with a " + T._method_words(r) + ".", k=r.count("counts.k")))
        out.append(T.say("The pooled " + m + " was {est} ({lv} CI {lo} to {hi}, {p}; " + T._interval_words(r) + ").",
                         lv=r.level(), p=r.p("main.p[0]", "main.log10p[0]"), **r.shown("main")))
        p = c.get("prediction") or {}
        if "low" in p:
            x = r.shown("prediction", ("low_shown", "low_shown", "high_shown"), ("low", "low", "high"))
            out.append(T.say("The {lv} prediction interval for a new, similar study was {lo} to {hi}.", lv=r.level(),
                             lo=x["lo"], hi=x["hi"]))
        if c["main"].get("I2") is not None:
            out.append(T.say("Q was {q} ({df} degrees of freedom, {p}); I², calculated from Q, was {i2}" + (
                "; τ² was {t}." if c["synthesis"]["model"] == "random" else "."), q=r.num("main.Q", "stat"),
                df=r.num("main.Q_df", "df"), p=r.p("main.Q_p", "main.Q_log10p"), i2=r.num("main.I2", "percent"),
                **({"t": r.num("main.tau2")} if c["synthesis"]["model"] == "random" else {})))
        out += T._cautions(r, "intermediate") + T._comparisons(r, "intermediate") + T._moderators(r, "intermediate") \
            + T._egger(r, "intermediate")
    return out + _left_out(c)


def _left_out(c: dict[str, Any]) -> list[T.Sentence]:
    return [T.Sentence("A moderator analysis was part of this result. You chose not to export it.")] \
        if c.get("moderator_left_out") else []


def _versions(c: dict[str, Any], result: Any) -> dict[str, Any]:
    from .exporters import build_id

    return {"statexplore": build_id(), "r": (c.get("versions") or {}).get("r") or result.engine.version,
            "engine_pin": c.get("engine_pin"), "packages": dict(result.engine.packages or {})}


def methods(c: dict[str, Any], result: Any) -> str:
    s, v = Synthesis.from_dict(c["synthesis"]), _versions(c, result)
    q = s.question
    L = ["# Methods of the meta-analysis", ""]
    names = {"population": "Population", "intervention": "Intervention", "comparator": "Comparison", "outcome": "Outcome",
             "design": "Study design", "time_window": "Time window", "unit": "Unit"}
    L += [f"- {names[k]}: {q[k].strip()}" for k in names if q.get(k, "").strip()] + ([""] if q else [])
    L.append(f"- Effect measure: {MEASURE_NAMES[s.measure]}" + (", analysed on the log scale" if s.is_ratio else "") + ".")
    if s.kind == "generic":
        L.append("- Direction: as in the published effects" + ("." if not s.swap_arms else ", but turned around. " + s.reversed_text))
    else:
        L.append("- Direction: intervention " + ("divided by" if s.is_ratio else "minus") + " comparison"
                 + ("; the entered arms were exchanged." if s.swap_arms else "."))
    L.append(f"- Model: {MODELS[s.model]}." + (
        " Confidence interval: " + {"adhoc": "modified Knapp-Hartung (the variance factor is at least 1), t distribution",
                                    "knha": "plain Knapp-Hartung, t distribution", "z": "normal limits"}[s.test] + "."
        if s.model == "random" else " Confidence interval: normal limits."))
    L.append(f"- Confidence level: {T.numfmt.fmt_level(s.level)}.")
    if s.model == "random":
        L.append("- Prediction interval: t distribution with k - 2 degrees of freedom, from five studies.")
    if s.model != "mh":
        L.append("- I² was calculated from Cochran's Q: 100 max(0, 1 - df/Q) percent.")
    if s.kind == "generic" and s.uncertainty == "ci":
        L.append(f"- Standard errors were calculated from {T.numfmt.fmt_level(s.ci_level)} confidence limits as symmetric "
                 "normal limits.")
        how = {}
        for x in c["studies"]:
            if x["state"] == "included":
                how.setdefault(DIGITS_FROM.get(x.get("digits_from"), "not recorded"), []).append(x["row"])
        L.append("- Published decimals of the limits, by source: " + "; ".join(f"{k}: {len(v)} studies" for k, v in how.items()) + ".")
    if s.kind == "binary":
        L.append("- Zero cells: " + ("original counts, no correction." if s.model == "mh" else
                                     "0.5 was added to all four cells of studies without a usable estimate (sensitivity choice)."
                                     if s.sparse == "add_half" else "no correction was used."))
    n = c["counts"]
    by_filter = sum(x["reason_id"] == "meta.row.filtered" for x in c["studies"])
    L.append(f"- Rows: {n['imported_rows']} imported, {n['k']} studies in the analysis, {n['excluded'] - by_filter} excluded by the "
             f"user, {by_filter} left out by the data filter, "
             f"{n['not contributing']} without a contribution. See excluded_rows.csv.")
    late = [d for d in s.decisions if d.post_hoc] + [x for x in s.exclusion_sets if x.post_hoc]
    if late:
        L.append(f"- {len(late)} exclusion decision(s) were made after seeing results.")
    for k, text in (("reports_independent", "Several rows of one report were kept because"),
                    ("time_reason", "Different time points were combined because"),
                    ("adjustment_reason", "Adjusted and unadjusted estimates were combined because")):
        if getattr(s, k).strip():
            L.append(f"- {text}: {getattr(s, k).strip()}")
    L += [f"- The group name \"{k}\" was used by several studies for different participants: {v}" for k, v in ((x.name, x.reason) for x in s.local_arms)]
    if s.moderator_type != "none":
        L.append(f"- Moderator: {s.columns.get('moderator', '')} ({s.moderator_type}). A test needs ten studies per coefficient "
                 "and one shared between-study variance.")
    L += [f"- {x.text}" for x in _left_out(c)]
    pk = ", ".join(f"{k} {x}" for k, x in sorted(v["packages"].items()))
    L += ["", f"Software: StatExplore {v['statexplore']}; {v['r']}; {pk or v['engine_pin']}.", "", f"Sources: {NO_SOURCES}", ""]
    from ..teaching_library.examples_meta import INVENTED, is_example_result

    if is_example_result(c):
        L[1:1] = ["", f"**{INVENTED}**"]
    return "\n".join(L)


def _paragraph(sentences: Iterable[T.Sentence]) -> str:
    return " ".join(x.text for x in sentences)


# ---- tables ----------------------------------------------------------------------------------------------------------

def _id_columns(c: dict[str, Any]) -> list[str]:
    have = {k for x in c["studies"] for k in x["ids"]}
    return [k for k in MF.ROW_FIELDS if k in have]


def _ids(x: dict[str, Any], cols: list[str]) -> list[str]:
    return [x["ids"].get(k) or ("(missing)" if k == "report" else "") for k in cols]


def effects_csv(c: dict[str, Any], entered: bool) -> str:
    ids = _id_columns(c)
    mod = c["synthesis"]["moderator_type"] != "none"
    raw = [k for k in _ROLE if any(k in x["raw"] for x in c["studies"])] if entered else []
    cols = ["row", "study", *ids, *(["moderator"] if mod else []), *(_ROLE[k] for k in raw), "yi_analysis_scale", "vi",
            "se", "estimate", "ci_low", "ci_high", "weight_percent", "weight_unscaled", "zero_cell_correction"]
    rows = [[x["row"], x["label"], *_ids(x, ids), *([x["moderator"]] if mod else []), *(x["raw"].get(k) for k in raw),
             x["yi"], x["vi"], x["se"], x["shown"], x["low_shown"], x["high_shown"],
             100 * x["weight"] if x["weight"] is not None else None, x["weight_raw"], "0.5" if x["corrected"] else ""]
            for x in c["studies"] if x["state"] == "included"]
    return _csv(cols, rows)


def excluded_csv(c: dict[str, Any]) -> str:
    ids = _id_columns(c)
    return _csv(["row", "study", *ids, "state", "reason_id", "reason"],
                [[x["row"], x["label"], *_ids(x, ids), x["state"], x["reason_id"], x["reason"]]
                 for x in c["studies"] if x["state"] != "included"])


def _fit_cells(f: dict[str, Any]) -> list[Any]:
    if "withheld" in f:
        return [None] * 7 + [RP._why(f)]
    p = f.get("prediction") or {}
    return [f.get("k"), f["estimate_shown"], f["low_shown"], f["high_shown"], f.get("tau2"), p.get("low_shown"),
            p.get("high_shown"), ""]


def sensitivity_csv(c: dict[str, Any]) -> str:
    cols = ["analysis", "rows_left_out", "k", "estimate", "ci_low", "ci_high", "tau2", "pi_low", "pi_high", "no_result_because",
            "reason"]
    inc = [x["row"] for x in c["studies"] if x["state"] == "included"]
    rows = []
    if c.get("main"):
        rows.append(["Main result", "", *_fit_cells(c["main"]), ""])
    for x in c["compare"]:
        out = [r for r in inc if x["rows"] is not None and r not in x["rows"]]
        rows.append([x["name"], " ".join(map(str, out)), *_fit_cells(x["fit"]), x["reason"]])
    loo = c.get("leave_one_out") or {}
    if "withheld" in loo:
        rows.append(["Leave-one-out", "", *_fit_cells(loo), ""])
    rows += [[f"Without {x['label']}", str(x["row"]), *_fit_cells(x["fit"]), "leave-one-out"] for x in loo.get("fits") or []]
    return _csv(cols, rows)


def subgroups_csv(c: dict[str, Any]) -> str:
    by = {x["row"]: x for x in c["studies"]}
    rows = []
    for g in c["groups"]:
        f = g["fit"]
        if "single" in f:
            x = by[f["single"]]
            rows.append([g["group"], 1, x["shown"], x["low_shown"], x["high_shown"], None, None, None, "one study, not pooled"])
        else:
            rows.append([g["group"], g["k"], *_fit_cells(f)[1:]])
    return _csv(["group", "k", "estimate", "ci_low", "ci_high", "tau2", "pi_low", "pi_high", "remark"], rows)


def study_data_csv(c: dict[str, Any]) -> str:
    """The numbers that the R code holds, as a table."""
    roles = RV._used_roles(Synthesis.from_dict(c["synthesis"]))
    return _csv(["row", "study", *roles], [[x["row"], x["label"], *((x["moderator"] if r == "moderator" else x["raw"][r])
                                                                   for r in roles)]
                                          for x in c["studies"] if x["state"] == "included"])


# ---- figures: the one place that knows viz.meta_plots ----------------------------------------------------------------

def figures(c: dict[str, Any], formats: Iterable[str] = FIGURE_FORMATS, entered: bool = False) -> dict[str, tuple[Any, str, int | None]]:
    """{file name: (plot, format, page; None = all pages)} of the plots that this result has. Nothing is drawn yet.
    viz.meta_plots has one function per plot; it gets the redacted contract, so names and notes that were left out cannot
    appear. `entered`: the forest plot shows the entered numbers of both arms. Without the module: no figures."""
    try:
        from ..viz import meta_plots
    except ImportError:
        return {}
    formats, out = tuple(formats), {}
    if set(formats) - set(FIGURE_FORMATS):
        raise ValueError(f"unknown figure format in {formats}")
    for kind in FIGURES if formats else ():
        p = getattr(meta_plots, kind)(c, {"entered": entered} if kind == "forest" else None)
        for f in formats if p.ok else ():
            if f == "pdf":
                out[f"{kind}.pdf"] = (p, f, None)
            else:
                out |= {f"{kind}{f'_{i + 1}' if p.pages > 1 else ''}.{f}": (p, f, i) for i in range(p.pages)}
    return out


# ---- all files -------------------------------------------------------------------------------------------------------

_KIND = {".csv": "results", ".md": "report", ".R": "script", ".txt": "readme", ".svg": "plot", ".pdf": "plot", ".png": "plot"}
_WHAT = {"manuscript.md": "One paragraph for a manuscript", "methods.md": "Methods with versions",
         "effects.csv": "Included studies: effects, intervals, weights", "excluded_rows.csv": "Rows not in the analysis, with reasons",
         "sensitivity.csv": "Comparison analyses and leave-one-out", "subgroups.csv": "Subgroup estimates",
         "notes.md": "Your free notes", "R/study_data.csv": "Entered numbers of the included studies",
         "R/NOT_AVAILABLE.txt": "R views that are not in this export, with reasons",
         MANIFEST: "Versions, digests and selected fields", INVENTORY: "List of all files"}


def code_files(result: Any, project: Any, fields: Iterable[str], include_data: bool, pre: str = "R/") -> dict[str, str]:
    from .code_views import VIEW_LABELS, VIEW_ORDER

    out, no = {}, []
    vs = RV.views(result, project, fields)
    for k in VIEW_ORDER:
        if not vs[k].available:
            no.append(f"{VIEW_LABELS[k]}: {vs[k].reason}")
        elif not include_data:
            no.append(f"{VIEW_LABELS[k]}: {NO_DATA}")
        else:
            out[f"{pre}{k}.R"] = vs[k].text
    if out:
        out[f"{pre}study_data.csv"] = study_data_csv(MF.redact(contract_of(result), fields))
    out[f"{pre}NOT_AVAILABLE.txt"] = "\n".join(no) + "\n"
    return out


class Stopped(ExportError):
    """The person stopped the export. Nothing was written."""


@dataclasses.dataclass
class Plan:
    """One export before it is written: every text file is ready, every figure is known by name and drawn on demand. The
    same plan always gives the same files."""
    result: Any
    fields: tuple[str, ...]
    include_data: bool
    texts: dict[str, bytes]
    plots: dict[str, tuple[Any, str, int | None]]
    about: dict[str, Any]

    @property
    def names(self) -> list[str]:
        return [*self.texts, *self.plots, MANIFEST, INVENTORY]

    @property
    def steps(self) -> int:
        """Pages to draw."""
        return sum(p.pages if page is None else 1 for p, _f, page in self.plots.values())

    def draw(self, progress: Callable[[int, int], bool | None] | None = None) -> dict[str, bytes]:
        """All files. `progress(pages drawn, pages)` may return False to stop."""
        done, total, out = 0, self.steps, dict(self.texts)

        def step(n: int = 1) -> None:
            nonlocal done
            done += n
            if progress is not None and progress(done, total) is False:
                raise Stopped("Stopped. Nothing was exported.")

        step(0)
        for name, (p, f, page) in self.plots.items():
            if page is not None:
                out[name] = p.render(f, page)
                step()
                continue
            before = done
            out[name] = p.render_pdf(lambda i, _n, b=before: step(b + i - done))
        man = {**self.about, "files": {k: hashlib.sha256(v).hexdigest() for k, v in sorted(out.items())}}
        out[MANIFEST] = (json.dumps(man, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        return out


def require_current(project: Any, result: Any) -> dict[str, Any]:
    """The contract of a current result with numbers; otherwise an ExportError with the reason."""
    try:
        export_guard(project, [result])
        c = contract_of(result)
    except MetaRefused as e:
        raise ExportError("Not exported: " + e.text()) from None
    if c.get("state") not in ("fitted", "single"):
        raise ExportError("Not exported: " + RV._no_numbers(c) + ".")
    return c


def plan(project: Any, result: Any, *, fields: Iterable[str] | None = None, include_data: bool,
         formats: Iterable[str] = FIGURE_FORMATS) -> Plan:
    """Prepare the export. Refuses a result that is not current or has no numbers."""
    if type(include_data) is not bool:
        raise ExportError("explicit data consent (True / False) is required")
    c0 = require_current(project, result)
    chosen = MF.fields_of(project) if fields is None else MF.checked(fields)
    c = MF.redact(c0, chosen)
    from ..teaching_library.examples_meta import INVENTED, is_example_result

    note = f"**{INVENTED}**\n\n" if is_example_result(c) else ""
    out: dict[str, str] = {
        "manuscript.md": f"{note}{_paragraph(manuscript(c))}\n\n{NO_SOURCES}\n", "methods.md": methods(c, result),
        "effects.csv": effects_csv(c, include_data), "excluded_rows.csv": excluded_csv(c),
        "sensitivity.csv": sensitivity_csv(c)}
    if c["groups"]:
        out["subgroups.csv"] = subgroups_csv(c)
    for lv in T.LEVELS:
        out[f"explanation_{lv}.md"] = "\n\n".join(T.explain(c, lv) + [x.text for x in _left_out(c)]) + "\n"
    if c["synthesis"]["notes"].strip():
        out["notes.md"] = c["synthesis"]["notes"].strip() + "\n"
    out.update(code_files(result, project, chosen, include_data))
    fig = figures(c, formats, include_data)
    about = {"schema": MANIFEST_SCHEMA, "result_id": result.id, "result_state": c["state"], "current": True,
             "versions": _versions(c, result), "definition_sha256": c["model_hash"], "input_sha256": c["input_digest"],
             "exported_fields": [MF.FIELDS[k][0] for k in chosen],
             "fields_left_out": [MF.FIELDS[k][0] for k in MF.FIELDS if k not in chosen],
             "entered_numbers_included": include_data, "moderator_analysis_left_out": c["moderator_left_out"],
             "figures": sorted(fig) or "none", "invented_example": bool(note), "sources": NO_SOURCES}
    return Plan(result, chosen, include_data, {k: v.encode("utf-8") for k, v in out.items()}, fig, about)


def files(project: Any, result: Any, *, fields: Iterable[str] | None = None, include_data: bool,
          formats: Iterable[str] = FIGURE_FORMATS) -> dict[str, bytes]:
    """Every file of the export, in memory."""
    return plan(project, result, fields=fields, include_data=include_data, formats=formats).draw()


def field_table(result: Any, chosen: Iterable[str]) -> list[dict[str, Any]]:
    """Every field with its label, whether it is selected and how many entries it has."""
    c = contract_of(result)

    def filled(k: str) -> int:
        if k == "study":
            return len(c["studies"])
        if k in MF.ROW_FIELDS:
            return sum(bool((x.get("ids") or {}).get(k)) for x in c["studies"])
        s = c["synthesis"]
        return {"moderator": sum(x.get("moderator") is not None for x in c["studies"]),
                "question": sum(bool(str(v).strip()) for v in s["question"].values()),
                "reasons": len(s["decisions"]) + len(s["exclusion_sets"]) + len(s.get("local_arms") or ()) + sum(
                    bool(s[x].strip()) for x in ("reports_independent", "time_reason", "adjustment_reason")),
                "free_notes": int(bool(s["notes"].strip()))}[k]

    chosen = set(chosen)
    return [{"field": k, "label": lab, "selected": k in chosen, "values": filled(k)} for k, (lab, _on) in MF.FIELDS.items()]


def describe(name: str) -> str:
    return _WHAT.get(name) or ("Figure" if _KIND.get(Path(name).suffix) == "plot" else "R code" if name.endswith(".R") else
                               "Explanation in plain words")


def preview(project: Any, result: Any, *, fields: Iterable[str] | None = None, include_data: bool,
            formats: Iterable[str] = FIGURE_FORMATS) -> dict[str, Any]:
    """What an export would write, before anything is written: the files (sizes of figures are known only when they are drawn),
    every field with its state, the excluded rows, and the `plan` that `export_publication` can write."""
    p = plan(project, result, fields=fields, include_data=include_data, formats=formats)
    red = MF.redact(contract_of(result), p.fields)
    return {"files": [{"file": k, "content": describe(k), "bytes": len(p.texts[k]) if k in p.texts else None} for k in p.names],
            "fields": field_table(result, p.fields),
            "excluded_rows": [{"row": x["row"], "study": x["label"], "reason": x["reason"]} for x in red["studies"]
                              if x["state"] != "included"], "plan": p}


def _write(tx: Any, data: dict[str, bytes], pre: str = "") -> list[str]:
    rels = []
    for rel, b in data.items():
        if rel.endswith("study_data.csv"):
            tx.write_data(pre + rel, lambda p, b=b: Path(p).write_bytes(b))
            tx.bundle_kind = "runnable"
        else:
            tx.write_bytes(pre + rel, b, "manifest" if rel == MANIFEST else _KIND[Path(rel).suffix])
        rels.append(pre + rel)
    return rels


def export_publication(project: Any, result_id: str, parent: str | Path, *, fields: Iterable[str] | None = None,
                       include_data: bool, formats: Iterable[str] = FIGURE_FORMATS, prepared: Plan | None = None,
                       progress: Callable[[int, int], bool | None] | None = None) -> list[Path]:
    """Write the export into a NEW folder inside `parent`; returns the paths. Existing files are never touched. `fields`: the
    user's choice (default: the choice stored with the project). `prepared`: the plan of a preview, written as it is.
    `progress(pages drawn, pages)` may return False to stop. All figures are drawn before the first file is written, so a stop
    or an error leaves nothing behind."""
    result = next((r for r in project.results if r.id == result_id), None)
    if result is None:
        raise ExportError(f"Not exported: no result {result_id} in the project")
    p = prepared if prepared is not None else plan(project, result, fields=fields, include_data=include_data, formats=formats)
    if p.result is not result or p.include_data is not include_data or (fields is not None and p.fields != MF.checked(fields)):
        raise ExportError("Not exported: the preview belongs to other settings")
    data = p.draw(progress)
    require_current(project, result)                                   # drawing can take minutes: is the result still current?
    with export_transaction(parent, "statexplore_meta_analysis", include_data, planned=list(data)) as tx:
        rels = _write(tx, data)
        if progress is not None and progress(p.steps, p.steps) is False:
            raise Stopped("Stopped. Nothing was exported.")
    return tx.published(rels)


# ---- the general reports export (export.exporters) -------------------------------------------------------------------

def for_export(project: Any, result: Any, include_data: bool = False, *, code: bool = True) -> Any:
    """A copy of a meta-analysis result with the selected fields only: title, messages, tables, inputs and code. Another
    kind of result comes back unchanged."""
    if getattr(result, "kind", "") != KIND:
        return result
    from ..analysis.meta.engine import title_of

    c0 = (result.values or {}).get("meta") or {}
    if "synthesis" not in c0:
        return dataclasses.replace(result, script="", values={}, inputs={})
    chosen = MF.fields_of(project)
    c = MF.redact(c0, chosen)
    syn = Synthesis.from_dict(c["synthesis"])
    scrub = MF._scrubber(c0, chosen)
    own = result.title != title_of(Synthesis.from_dict(c0["synthesis"]))
    title = scrub(result.title) if own and "question" in chosen else title_of(syn)
    if c["state"] == "fitted":
        messages = RP.warnings_of(c)
    elif c["state"] == "single":
        messages = list(result.messages)
    else:
        ref = c["refusal"]
        messages = [ref["reason"] + (f": {ref['detail']}" if ref.get("detail") else "") + f". What you can do: {ref['alternative']}"]
    messages += [x.text for x in _left_out(c)]
    script = ""
    if code:
        view = RV.views(result, project, chosen)["complete"]
        script = f"# No code: {view.reason}\n" if not view.available else view.text if include_data else f"# No code: {NO_DATA}\n"
    return dataclasses.replace(result, title=title, messages=messages, script=script, inputs={"analysis": KIND},
                               tables=RP.tables(c) if c["state"] in ("fitted", "single") else [], values={"meta": c})


def code_into(tx: Any, sub: str, project: Any, result: Any) -> list[str]:
    data = code_files(result, project, MF.fields_of(project), tx.include_data, pre="")
    return _write(tx, {k: v.encode("utf-8") for k, v in data.items()}, f"{sub}/")


def hidden_columns(project: Any) -> set[str]:
    """Names of dataset columns that hold left-out fields of any synthesis in the project."""
    f, out = MF.fields_of(project), set()
    for r in project.results:
        c = (r.values or {}).get("meta") if r.kind == KIND else None
        if c and "synthesis" in c:
            out |= MF.hidden_columns(c, f)
    return out
