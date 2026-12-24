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
    return (f"<!doctype html>\n<html><head><meta charset=\"utf-8\"><title>{html.escape(title)}</title>\n"
            "<style>body{font-family:sans-serif;font-size:10pt}table{border-collapse:collapse}td,th{padding:2px 8px;"
            "border-bottom:1px solid #ccc;text-align:left}</style></head><body>\n"
            f"<h1>{html.escape(title)}</h1>\n<p>{fit}</p>\n<table><tr>{head}</tr>\n{body}\n</table>\n<p>{note}</p>\n"
            "</body></html>\n")


def _diagram_names(c: dict[str, Any]) -> list[tuple[int, str, str]]:
    gs = D.groups(c)
    out = []
    for g, lab in gs:
        suffix = f"_g{g}" if len(gs) > 1 else ""
        out += [(g, lab, f"diagram_unstandardized{suffix}"), (g, lab, f"diagram_standardized{suffix}")]
    return out


def planned(c: dict[str, Any]) -> list[str]:
    rels = [f"{n}.{fmt}" for _g, _l, n in _diagram_names(c) for fmt in D.FORMATS]
    rels += ["results_table.csv", "results_table.html", "narrative.md", MANIFEST, "R/complete.R", "R/educational.R",
             "R/visualization.R", "R/NOT_AVAILABLE.txt"] + [f"explanation_{lv}.md" for lv in RP.LEVELS]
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
        put("results_table.csv", _csv(RP.COMPACT_COLUMNS, ([r[k] for k in RP.COMPACT_COLUMNS] for r in rows)),
            "results")
        put("results_table.html", _html_table(c, title), "report")
        for i, t in enumerate(RP.block_tables(c)):
            put(f"block_{i:02d}.csv", f"# {t.name}\n" + _csv(list(t.columns), t.rows), "results")
        put("narrative.md", RP.narrative(result, project, title=title), "report")
        for lv in RP.LEVELS:
            put(f"explanation_{lv}.md", RP.explanation(result, lv), "report")
        from .code_views import VIEW_LABELS, result_views

        views = result_views(result, project.dataset, project)
        na = []
        for key, rel in (("complete", "R/complete.R"), ("educational", "R/educational.R"),
                         ("visualization", "R/visualization.R")):
            v = views[key]
            if v.available:
                put(rel, v.text, "script")
            else:
                na.append(f"{VIEW_LABELS[key]}: {v.reason}")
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
               "current": True, "raw_records_included": False, "files": dict(sorted(files.items()))}
        tx.write_text(MANIFEST, json.dumps(man, indent=2, default=str) + "\n", "manifest")
        rels = list(files) + [MANIFEST]
    return tx.published(rels)
