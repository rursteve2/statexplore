"""v1.7.0 workstream res (E): publication export of ONE SEM result.

`export_publication(project, result_id, parent)` writes a NEW folder (export.bundle.export_transaction: staged, only a
complete bundle is published, a failure leaves nothing) with:

    diagram_unstandardized[_g<k>].{svg,pdf,png}   path diagram per group (viz.sem_diagram; SVG / PDF zoom-independent)
    diagram_standardized[_g<k>].{svg,pdf,png}
    results_table.csv / results_table.html        compact table (raw numbers in the CSV, publication text in HTML)
    block_<name>.csv                              every further result block (generic tables; failed blocks with error)
    narrative.md                                  publication-style narrative (analysis.sem.report.narrative)
    explanation_{beginner,intermediate,advanced}.md   teaching levels (Intermediate = default)
    R/complete.R, R/educational.R, R/visualization.R  the available R views; R/NOT_AVAILABLE.txt names the others
    sem_export_manifest.json                      model hash, data identity, case-row digest, engine versions,
                                                  SHA-256 of every file

Refused before anything is written: a result that is not the current fit of an unchanged model on unchanged data
(sem.state.stale via report.require_current), and a failed / refused result. No raw records are written (the case
identifiers are a SHA-256 digest of row numbers); data files belong to the consented reproducibility exports only.
"""
from __future__ import annotations

import csv
import hashlib
import html
import io
import json
from pathlib import Path
from typing import Any, Callable, Iterable

from ..analysis.sem import report as RP
from ..analysis.sem.refusals import SemRefused
from ..viz import sem_diagram as D
from .bundle import ExportError, export_transaction
from .safe_text import cell_text

MANIFEST = "sem_export_manifest.json"
MANIFEST_SCHEMA = "sx-sem-publication/1"


def _csv(columns: list[str], rows: Iterable[Iterable[Any]]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(columns)
    for r in rows:
        w.writerow(["" if x is None else (cell_text(x) if isinstance(x, str) else repr(x) if isinstance(x, float)
                                          else x) for x in r])
    return buf.getvalue()


def _html_table(c: dict[str, Any], title: str) -> str:
    rows = RP.formatted_rows(c)
    head = "".join(f"<th>{html.escape(h)}</th>" for h in RP.FORMATTED_COLUMNS)
    body = "\n".join("<tr>" + "".join(f"<td>{html.escape(str(x))}</td>" for x in r) + "</tr>" for r in rows)
    note = html.escape(RP.compact_table(c).notes)
    fit = html.escape(RP.fit_sentence(c))
    notice = _synthetic(c)
    if notice:
        fit = f"<strong>{html.escape(notice)}</strong></p>\n<p>" + fit
    ni = RP.not_interpretable(c)               # v170/integ (review B P1-1)
    if ni:
        fit = (f"<strong style=\"color:#b71c1c\">{RP.NOT_INTERPRETABLE}: {html.escape(' '.join(ni))} Values for "
               "diagnosis only: do not interpret or report them.</strong></p>\n<p>") + fit
    return (f"<!doctype html>\n<html><head><meta charset=\"utf-8\"><title>{html.escape(title)}</title>\n"
            "<style>body{font-family:sans-serif;font-size:10pt}table{border-collapse:collapse}td,th{padding:2px 8px;"
            "border-bottom:1px solid #ccc;text-align:left}</style></head><body>\n"
            f"<h1>{html.escape(title)}</h1>\n<p>{fit}</p>\n<table><tr>{head}</tr>\n{body}\n</table>\n<p>{note}</p>\n"
            "</body></html>\n")


def _synthetic(c: dict[str, Any]) -> str:
    from ..teaching_library.examples_sem import is_example_result

    if not is_example_result(c):
        return ""
    from ..teaching_library.datasets_sem import NOT_VALIDATED

    return "SYNTHETIC worked-example data. " + NOT_VALIDATED


def _diagram_names(c: dict[str, Any]) -> list[tuple[int, str, str]]:
    gs = D.groups(c)
    out = []
    for g, lab in gs:
        suffix = f"_g{g}" if len(gs) > 1 else ""
        out += [(g, lab, f"diagram_unstandardized{suffix}"), (g, lab, f"diagram_standardized{suffix}")]
    return out


DATA_NAME = "analysis_data.csv"
README_R = ("complete.R and visualization.R are portable copies of the exact script of this SEM result: the data file is "
            "found by its relative name ({name}, next to the scripts) and its SHA-256 must be\n{sha}\n- otherwise the "
            "script stops (a run on other data would not be a replay). The data file is NOT part of this publication "
            "bundle (no raw records); export a reproducibility bundle (R, with your consent for the data) to get it.\n"
            "educational.R reads the prepared data file analysis_data.csv of 'Export prepared data' (consent).\n")


def portable_scripts(result: Any, project: Any, scratch: Path) -> tuple[dict[str, str] | None, str]:
    """Portable copies of the exact and visualization scripts (exporters.portable_text: relative data name, only the
    analysis columns, a data SHA-256 check that stops on mismatch). The data view is proven first
    (historical.resolve); when it cannot be, no runnable copy is written and the reason is returned."""
    from .code_views import NO_INSTALL
    from .exporters import _sha256, export_data_csv, portable_text, used_aliases
    from .historical import Unverified, resolve
    from ..analysis.sem.rviews import data_check, visualization_text

    try:
        view = resolve(result, project.dataset, scratch)
    except Unverified as e:
        return None, str(e)
    used = used_aliases(result.script)
    tmp = scratch / f"sem_{result.id}_data.csv"
    export_data_csv(view, tmp, used)
    sha = _sha256(tmp)
    tmp.unlink(missing_ok=True)
    check = data_check(sha, f"{DATA_NAME} (analysis columns of the analysed data, see README.txt)")
    from ..analysis.session import row_column_needed

    rc = row_column_needed(view, used)
    complete, _u = portable_text(result.script, DATA_NAME, check, row_column=rc)
    vis, _u = portable_text(visualization_text(RP.contract_of(result), result.script, NO_INSTALL), DATA_NAME, check,
                            row_column=rc)
    ni = RP.not_interpretable(RP.contract_of(result))
    if ni:                                    # v170/fix2 (review F-11): the verdict travels with the published code
        head = f"# {RP.NOT_INTERPRETABLE}: {' '.join(ni)}\n# Values for diagnosis only.\n#\n"
        complete, vis = head + complete, head + vis
    from ..analysis.sem.stored_notices import result_text

    if result_text(result):                   # v1.7.1 R2-3: the recorded v1.7.0 script repeats the wrong computation
        complete, vis = f"# {result_text(result)}\n#\n" + complete, f"# {result_text(result)}\n#\n" + vis
    return {"complete": complete, "visualization": vis, "sha256": sha}, ""


def planned(c: dict[str, Any]) -> list[str]:
    rels = [f"{n}.{fmt}" for _g, _l, n in _diagram_names(c) for fmt in D.FORMATS]
    rels += ["results_table.csv", "results_table.html", "narrative.md", MANIFEST, "R/complete.R", "R/educational.R",
             "R/visualization.R", "R/NOT_AVAILABLE.txt", "R/README.txt"] + [f"explanation_{lv}.md" for lv in RP.LEVELS]
    rels += [f"block_{i:02d}.csv" for i in range(len(RP.block_tables(c)))]
    return rels


def export_publication(project: Any, result_id: str, parent: str | Path, *, formats: Iterable[str] = D.FORMATS,
                       title: str = "", cancelled: Callable[[], bool] | None = None) -> list[Path]:
    """Write the publication bundle of a CURRENT SEM result; returns the published paths (manifest included)."""
    result = next((r for r in project.results if r.id == result_id), None)
    if result is None:
        raise ExportError(f"Not exported: no result {result_id} in the project")
    try:
        RP.require_current(project, result)
    except SemRefused as e:
        raise ExportError("Not exported: " + e.text()) from None
    from ..analysis.sem.stored_notices import notices as stored_notices

    c = RP.contract_of(result)
    fmts = [f for f in formats if f in D.FORMATS]
    title = title or result.title
    files: dict[str, str] = {}
    with export_transaction(parent, "statexplore_sem_publication", False, planned=planned(c)) as tx:
        def put(rel: str, data: bytes | str, kind: str) -> None:
            if cancelled is not None and cancelled():
                raise ExportError("export cancelled")
            b = data.encode("utf-8") if isinstance(data, str) else data
            tx.write_bytes(rel, b, kind)
            files[rel] = hashlib.sha256(b).hexdigest()

        for g, lab, name in _diagram_names(c):
            std = "standardized" in name and "unstandardized" not in name
            for fmt in fmts:
                put(f"{name}.{fmt}", D.render(c, fmt, standardized=std, group=g, title=title), "plot")
        rows = RP.compact_rows(c)
        notice = _synthetic(c)
        ni = RP.not_interpretable(c)
        from ..analysis.sem.stored_notices import text as stored_text

        put("results_table.csv", (f"# {notice}\n" if notice else "") + (f"# {stored_text(c)}\n" if any(
            n.concerns(RP.compact_table(c)) for n in stored_notices(c)) else "")
            + (f"# {RP.NOT_INTERPRETABLE}: {' '.join(ni)} Values for diagnosis only.\n" if ni else "")
            + _csv(RP.COMPACT_COLUMNS, ([r[k] for k in RP.COMPACT_COLUMNS] for r in rows)), "results")
        put("results_table.html", _html_table(c, title), "report")
        from ..analysis.sem.stored_notices import table_text        # v1.7.1

        for i, t in enumerate(RP.block_tables(c)):
            put(f"block_{i:02d}.csv", f"# {t.name}\n" + (f"# {RP.NOT_INTERPRETABLE} solution: values for diagnosis "
                                                         "only.\n" if ni else "")
                + (f"# {table_text(result, t)}\n" if table_text(result, t) else "") + _csv(list(t.columns), t.rows),
                "results")
        put("narrative.md", RP.narrative(result, project, title=title), "report")
        for lv in RP.LEVELS:
            put(f"explanation_{lv}.md", RP.explanation(result, lv, project), "report")
        from .code_views import VIEW_LABELS, result_views

        views = result_views(result, project.dataset, project)
        na = []
        portable, why = portable_scripts(result, project, tx.scratch())
        for key, rel in (("complete", "R/complete.R"), ("educational", "R/educational.R"),
                         ("visualization", "R/visualization.R")):
            v = views[key]
            if key in ("complete", "visualization"):
                if portable is None:
                    na.append(f"{VIEW_LABELS[key]}: not exported - {why}")
                else:
                    put(rel, portable[key], "script")
            elif v.available:
                put(rel, v.text, "script")
            else:
                na.append(f"{VIEW_LABELS[key]}: {v.reason}")
        if portable is not None:
            put("R/README.txt", README_R.format(name=DATA_NAME, sha=portable["sha256"]), "readme")
        for key in ("sensitivity", "design"):
            v = views[key]
            na.append(f"{VIEW_LABELS[key]}: " + ("available in the application (explicit alternative fits are their "
                                                  "own results)" if v.available else v.reason))
        put("R/NOT_AVAILABLE.txt", "\n".join(na) + "\n", "readme")
        man = {"schema": MANIFEST_SCHEMA, "result_id": result.id, "title": title, "model_hash": c.get("model_hash"),
               "data_identity": c.get("data_identity"), "contract_schema": c.get("schema"),
               "analysis_n": (c.get("sample") or {}).get("analysis_n"),
               "case_id_kind": (c.get("sample") or {}).get("case_id_kind"),
               "case_rows_sha256": (c.get("sample") or {}).get("case_rows_sha256"),
               "engine": c.get("engine"), "lavaan_options": c.get("lavaan_options"), "options": c.get("options"),
               "seed": c.get("seed"), "warnings": c.get("warnings"),
               "script_sha256": hashlib.sha256((result.script or "").encode("utf-8")).hexdigest(),
               "current": True, "raw_records_included": False, "synthetic_example": bool(_synthetic(c)),
               "interpretable": not RP.not_interpretable(c), "not_interpretable_reasons": list(RP.not_interpretable(c)),
               "notice": _synthetic(c) or None, "files": dict(sorted(files.items()))}
        tx.write_text(MANIFEST, json.dumps(man, indent=2, default=str) + "\n", "manifest")
        rels = list(files) + [MANIFEST]
    return tx.published(rels)
