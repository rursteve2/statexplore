"""Studio figure export (D-11 / D-12).

An export writes a NEW folder (never into an existing one, never over unrelated files) containing the figure, the
renderer replay script and a manifest with SHA-256 checksums. The plot-data table is included only with explicit
consent, because it can contain row-level values (raw points); a figure of raw points can itself disclose rows, which
the manifest states. Nothing leaves the computer.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import struct
from pathlib import Path
from typing import Any

from .. import __version__
from . import render, style as st
from .payload import Payload

BUNDLE_SCHEMA = "sx-viz-export/1"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def row_level(p: Payload) -> bool:
    """Does the payload carry row-level values (raw points / per-participant lines)?"""
    return any(ly.role == "raw" for ly in p.layers)


def new_folder(parent: Path, stem: str) -> Path:
    stem = "".join(c if c.isalnum() or c in "-_" else "_" for c in stem)[:60] or "figure"
    stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    for i in range(1000):
        d = parent / (f"{stem}_{stamp}" + (f"_{i}" if i else ""))
        try:
            d.mkdir(parents=True)
            return d
        except FileExistsError:
            continue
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
    """Is the file what it claims to be (format signature; raster pixel size = inches × DPI)?"""
    head = path.read_bytes()[:8]
    bad = []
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
    return bad


def export(worker, p: Payload, s: dict[str, Any], engine: str, parent: Path, fmt: str, *, dpi: int | None = None,
           include_data: bool = False, consent: bool = False, reason: str = "") -> dict[str, Any]:
    """Write a new export folder. Row-level plot data requires `consent`; without it only aggregate layers' data is
    written (or none). Returns the manifest."""
    if fmt not in render.FORMATS:
        raise ValueError(f"unsupported format {fmt!r}")
    if include_data and row_level(p) and not consent:
        raise PermissionError("the plot data contains row-level values; tick the consent box to include it")
    dpi = int(dpi or s["dpi"])
    folder = new_folder(Path(parent), p.title or p.plot_type)
    work = folder / ".render"
    res = render.render(worker, p, s, engine, work, fmt=fmt, dpi=dpi, name="figure")
    fig = folder / f"figure.{fmt}"
    res["file"].replace(fig)
    problems = check_file(fig, fmt, s, dpi) if fmt in ("png", "tiff", "pdf", "svg") else []
    files = {fig.name: _sha(fig)}
    code = folder / "draw_figure.R"
    code.write_text(render.replay_script(p, s, engine, fmt, dpi), encoding="utf-8")
    files[code.name] = _sha(code)
    data_written = False
    if include_data:
        (folder / "plot_data.csv").write_text(render.table_csv(p), encoding="utf-8")
        files["plot_data.csv"] = _sha(folder / "plot_data.csv")
        data_written = True
    for f in work.iterdir():
        f.unlink()
    work.rmdir()
    w, h = st.inches(s)
    manifest = {
        "schema": BUNDLE_SCHEMA, "app_version": __version__,
        "created": _dt.datetime.now().isoformat(timespec="seconds"),
        "payload": p.to_dict(), "presentation_id": st.presentation_id(s, engine), "style": s,
        "engine": {"effective": engine, "versions": res["versions"], "reason": reason},
        "figure": {"file": fig.name, "format": fmt, "width_in": w, "height_in": h,
                   "dpi": dpi if fmt in render.RASTER else None,
                   "pixels": list(st.pixel_size(s, dpi)) if fmt in render.RASTER else None,
                   "vector": fmt in ("svg", "pdf"), "check": problems or "ok"},
        "plot_data": {"included": data_written, "row_level": row_level(p), "consent": bool(consent and data_written)},
        "privacy": ("The figure shows individual rows (raw points or lines); the figure itself can disclose them."
                    if row_level(p) else "The figure shows summaries / model values only."),
        "replay": "Run draw_figure.R with this folder as the working directory"
                  + (" (needs plot_data.csv, included)" if data_written else
                     " — plot_data.csv was not exported, so the replay script cannot run from this folder alone"),
        "warnings": res["warnings"], "files": files,
    }
    (folder / "manifest.json").write_text(render.manifest_json(manifest), encoding="utf-8")
    return {"folder": folder, "manifest": manifest, "problems": problems}
