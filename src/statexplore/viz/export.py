"""Studio figure export (D-11 / D-12).

An export writes a NEW folder (never into an existing one, never over unrelated files) containing the figure, the
renderer replay script and a manifest with SHA-256 checksums. Nothing leaves the computer.

* EXT-A4-14: everything is written into a private staging folder next to the destination; only a complete, verified
  bundle is renamed to its final name. A failure or a cancellation removes the staging folder (and nothing else), so
  no partial bundle, staged plot data or false "completed" folder is left behind.
* EXT-A4-18: the exported figure is the renderer's actual output, and its drawn layers are verified numerically
  against the payload (complete coordinate tuples, payload id, SHA-256 of the data the renderer read) before the
  bundle is completed; a mismatch or an unverifiable drawing record fails the export.
* EXT-A4-04: every data file that holds individual observed values (raw points, outliers, whisker ends, flexplot's
  own data) needs consent, and the manifest discloses what the figure and the files actually contain.
* EXT-A4-19: `plot_data.csv` / `flexplot_data.csv` are LOSSLESS replay files (exact text and numbers, not protected
  for spreadsheets); an optional `plot_data_spreadsheet.csv` is the spreadsheet-safe presentation copy.
"""
from __future__ import annotations

import csv
import datetime as _dt
import hashlib
import io
import shutil
import struct
import uuid
from pathlib import Path
from typing import Any, Callable

from .. import __version__
from . import render, style as st
from .payload import Payload, disclosure, row_level

BUNDLE_SCHEMA = "sx-viz-export/2"
STAGING_PREFIX = ".sx_export_"
STAGING_SUFFIX = ".partial"


class ExportCancelled(Exception):
    pass


class ExportError(RuntimeError):
    pass


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _stem(stem: str) -> str:
    return "".join(c if c.isalnum() or c in "-_" else "_" for c in stem)[:60] or "figure"


def new_folder(parent: Path, stem: str) -> Path:
    stem = _stem(stem)
    stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    for i in range(1000):
        d = parent / (f"{stem}_{stamp}" + (f"_{i}" if i else ""))
        try:
            d.mkdir(parents=True)
            return d
        except FileExistsError:
            continue
    raise RuntimeError("could not create a new export folder")


def _publish(staging: Path, parent: Path, stem: str) -> Path:
    """Rename the complete staging folder to a new, unused final name (a rename never merges into an existing
    folder)."""
    stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    for i in range(1000):
        d = parent / (f"{_stem(stem)}_{stamp}" + (f"_{i}" if i else ""))
        if d.exists():
            continue
        try:
            staging.rename(d)
            return d
        except (FileExistsError, IsADirectoryError, PermissionError, OSError):
            if d.exists():
                continue
            raise
    raise RuntimeError("could not create a new export folder")


def png_size(path: Path) -> tuple[int, int]:
    b = path.read_bytes()[:24]
    if b[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG file")
    return struct.unpack(">II", b[16:24])


def tiff_size(path: Path) -> tuple[int, int]:
    """Width and height of a (baseline) TIFF."""
    b = path.read_bytes()
    end = {b"II": "<", b"MM": ">"}.get(b[:2])
    if end is None:
        raise ValueError("not a TIFF file")
    off = struct.unpack(end + "I", b[4:8])[0]
    n = struct.unpack(end + "H", b[off:off + 2])[0]
    w = h = None
    for i in range(n):
        e = b[off + 2 + 12 * i: off + 14 + 12 * i]
        tag, typ = struct.unpack(end + "HH", e[:4])
        val = struct.unpack(end + ("H" if typ == 3 else "I"), e[8:10] if typ == 3 else e[8:12])[0]
        if tag == 256:
            w = val
        elif tag == 257:
            h = val
    if w is None or h is None:
        raise ValueError("TIFF without width / height")
    return w, h


def check_file(path: Path, fmt: str, s: dict[str, Any], dpi: int) -> list[str]:
    """Is the file what it claims to be (format signature; raster pixel size = inches × DPI)? This is a FORMAT check
    only; the statistical content is verified from the drawing record (`render.verify_layers`)."""
    head = path.read_bytes()[:8]
    bad = []
    try:
        if fmt == "png":
            w, h = png_size(path)
            want = st.pixel_size(s, dpi)
            if abs(w - want[0]) > 1 or abs(h - want[1]) > 1:
                bad.append(f"PNG is {w}×{h} px, expected {want[0]}×{want[1]} px")
        elif fmt == "tiff":
            w, h = tiff_size(path)
            want = st.pixel_size(s, dpi)
            if abs(w - want[0]) > 1 or abs(h - want[1]) > 1:
                bad.append(f"TIFF is {w}×{h} px, expected {want[0]}×{want[1]} px")
        elif fmt == "pdf" and not head.startswith(b"%PDF"):
            bad.append("not a PDF file")
        elif fmt == "svg" and b"<svg" not in path.read_bytes()[:2000]:
            bad.append("not an SVG file")
    except (ValueError, struct.error) as e:
        bad.append(str(e))
    return bad


def spreadsheet_csv(p: Payload) -> str:
    """The plot data for people (EXT-A4-19): the same rows and numbers as plot_data.csv, with every TEXT cell that a
    spreadsheet would run as a formula neutralized (leading apostrophe). Not used for replay.
    LOCAL HELPER: switch `neutralize` to WS-A's shared presentation-CSV protection when it is merged."""
    from ..export.safe_text import neutralize

    src = list(csv.reader(io.StringIO(render.table_csv(p))))
    num = {"x", "xd", "y", "lo", "hi", "q1", "med", "q3", "wlo", "whi", "xmin", "xmax"}
    head = src[0]
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow([neutralize(h) for h in head])
    for row in src[1:]:
        w.writerow([c if head[j] in num else neutralize(c) for j, c in enumerate(row)])
    return buf.getvalue()


def _check(cancel: Callable[[], bool] | None) -> None:
    if cancel is not None and cancel():
        raise ExportCancelled("the export was cancelled")


def export(worker, p: Payload, s: dict[str, Any], engine: str, parent: Path, fmt: str, *, dpi: int | None = None,
           include_data: bool = False, consent: bool = False, reason: str = "", spreadsheet_copy: bool = False,
           cancel: Callable[[], bool] | None = None, snapshot: dict[str, Any] | None = None) -> dict[str, Any]:
    """Write a new export folder atomically. A data file holding individual observed values needs `consent`
    (PermissionError otherwise, before anything is written). `cancel()` is polled between steps (ExportCancelled).
    Returns {"folder", "manifest", "problems" ([] after a successful export)}."""
    if fmt not in render.FORMATS:
        raise ValueError(f"unsupported format {fmt!r}")
    disc = disclosure(p, engine)
    if (include_data or spreadsheet_copy) and disc["consent_needed"] and not consent:
        raise PermissionError("the plot data contains individual observed values (" + disc["text"].rstrip(".")
                              + "); tick the consent box to include it")
    dpi = int(dpi or s["dpi"])
    parent = Path(parent)
    if not parent.is_dir():
        raise FileNotFoundError(f"the export destination {parent} does not exist")
    staging = parent / f"{STAGING_PREFIX}{uuid.uuid4().hex}{STAGING_SUFFIX}"
    staging.mkdir()
    try:
        _check(cancel)
        res = render.render(worker, p, s, engine, staging / ".render", fmt=fmt, dpi=dpi, name="figure")
        _check(cancel)
        layer_bad = render.verify_layers(p, s, res["drawn"])
        if layer_bad:
            raise ExportError("the exported figure failed numerical verification against the plot data: "
                              + "; ".join(layer_bad[:4]))
        fig = staging / f"figure.{fmt}"
        res["file"].replace(fig)
        problems = check_file(fig, fmt, s, dpi)
        if problems:
            raise ExportError("the exported file is not what it claims to be: " + "; ".join(problems))
        files = {fig.name: _sha(fig)}
        code = staging / "draw_figure.R"
        code.write_bytes(render.replay_script(p, s, engine, fmt, dpi).encode("utf-8"))
        files[code.name] = _sha(code)
        data_written = flex_written = sheet_written = False
        if include_data:
            if engine == "flexplot":
                (staging / "flexplot_data.csv").write_bytes(render.flex_bytes(p))
                files["flexplot_data.csv"] = _sha(staging / "flexplot_data.csv")
                flex_written = True
            (staging / "plot_data.csv").write_bytes(render.csv_bytes(p))
            files["plot_data.csv"] = _sha(staging / "plot_data.csv")
            data_written = True
        if spreadsheet_copy:
            (staging / "plot_data_spreadsheet.csv").write_bytes(spreadsheet_csv(p).encode("utf-8-sig"))
            files["plot_data_spreadsheet.csv"] = _sha(staging / "plot_data_spreadsheet.csv")
            sheet_written = True
        shutil.rmtree(staging / ".render")
        _check(cancel)
        w, h = st.inches(s)
        runnable = flex_written if engine == "flexplot" else data_written
        need = "flexplot_data.csv" if engine == "flexplot" else "plot_data.csv"
        drawn = res["drawn"]
        manifest = {
            "schema": BUNDLE_SCHEMA, "app_version": __version__, "status": "complete",
            "created": _dt.datetime.now().isoformat(timespec="seconds"),
            "payload": p.to_dict(), "presentation_id": st.presentation_id(s, engine), "style": s,
            "engine": {"effective": engine, "versions": res["versions"], "reason": reason},
            "figure": {"file": fig.name, "format": fmt, "width_in": w, "height_in": h,
                       "dpi": dpi if fmt in render.RASTER else None,
                       "pixels": list(st.pixel_size(s, dpi)) if fmt in render.RASTER else None,
                       "vector": fmt in ("svg", "pdf"), "check": "ok"},
            "verification": {
                "status": "ok", "payload_id": drawn.get("payload"), "data_sha256": drawn.get("data_sha256"),
                "what": ("flexplot's raw points and its own summaries against independent computations"
                         if engine == "flexplot" else
                         "every drawn coordinate tuple (panel, series, coordinates) of every layer equals the payload"),
                "source_checks": list(p.verification),
            },
            "snapshot": snapshot or {},
            "plot_data": {"included": data_written, "row_level": row_level(p), "consent": bool(consent and (
                data_written or sheet_written))},
            "data_file_kinds": {"plot_data.csv": "lossless replay input (exact; not spreadsheet-protected)"
                                if data_written else None,
                                "plot_data_spreadsheet.csv": "spreadsheet-safe presentation copy (text cells "
                                "neutralized; not for replay)" if sheet_written else None},
            "flexplot_data": {"included": flex_written, "rows": (disc["flexplot_data"] or {}).get("rows")}
            if engine == "flexplot" else None,
            "disclosure": disc["text"],
            "privacy": ("The figure shows individual rows (raw points, outliers or lines); the figure itself can "
                        "disclose them." if row_level(p) or engine == "flexplot" else
                        "The figure shows summaries / model values only."),
            "data_files": ("plot_data.csv / flexplot_data.csv are exact, lossless replay inputs: text cells are NOT "
                           "protected against spreadsheet formulas, so do not open them in a spreadsheet; "
                           "plot_data_spreadsheet.csv (if present) is the protected copy for people."),
            "replay": "Run draw_figure.R with this folder as the working directory"
                      + (f" (needs {need}, included)" if runnable else
                         f" — {need} was not exported, so the replay script cannot run from this folder alone"),
            "warnings": res["warnings"], "files": files,
        }
        (staging / "manifest.json").write_bytes(render.manifest_json(manifest).encode("utf-8"))
        _check(cancel)
        folder = _publish(staging, parent, p.title or p.plot_type)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return {"folder": folder, "manifest": manifest, "problems": []}


def stale_staging(parent: Path) -> list[Path]:
    """Staging folders an interrupted export (process killed) left in `parent`; only names this module creates."""
    parent = Path(parent)
    return sorted(d for d in parent.glob(f"{STAGING_PREFIX}*{STAGING_SUFFIX}") if d.is_dir()) if parent.is_dir() else []
