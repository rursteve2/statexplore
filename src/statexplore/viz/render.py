"""R drawing scripts for Studio payloads (D-03 / D-11 / D-12 / D-14).

Each script reads the payload table (`plot_data.csv`, written by Python with shortest round-trip float text, so R reads
the identical doubles) and DRAWS it: ggplot2 with identity geoms only, Base R with points / lines / polygon / arrows /
rect, or flexplot (raw mode only: flexplot computes its own summaries / fit from the raw rows, labelled). A drawing
script never fits a model, predicts or summarises (`FORBIDDEN` is checked by the tests). The same script is the exact
reproducible "renderer replay" code shown and exported (paths relative to the bundle folder).

After drawing, the script returns the coordinates that were actually drawn — `ggplot2::ggplot_build()` layer data for
ggplot2 / flexplot, and the recorded vectors handed to each Base R primitive — so `verify_layers` can compare what was
drawn with the payload numerically, not by pixels.
"""
from __future__ import annotations

import csv
import io
import json
import math
from pathlib import Path
from typing import Any

from ..rbridge.codegen import r_str
from . import style as st
from .payload import COLUMNS, Payload

FORMATS = {"png": "PNG (raster)", "tiff": "TIFF (raster, LZW)", "svg": "SVG (vector)", "pdf": "PDF (vector)"}
RASTER = ("png", "tiff")
FORBIDDEN = ("lm(", "glm(", "predict(", "geom_smooth", "stat_summary", "loess(", "emmeans", "lmer(", "geeglm(",
             "stat_smooth", "fitted(")
SHAPES = [16, 17, 15, 18, 1, 2, 0, 5]
LINETYPES = ["solid", "dashed", "dotted", "dotdash", "longdash", "twodash", "solid", "dashed"]
_PER_UNIT = ("observed", "pairs")


def _cell(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, float):                         # incl. numpy float64: repr of the plain float (round trip)
        return repr(float(v)) if math.isfinite(v) else ""
    if hasattr(v, "dtype") and getattr(v.dtype, "kind", "") in "iu":
        return str(int(v))
    return str(v)


def table_csv(p: Payload) -> str:
    """The payload table as CSV text (UTF-8; floats as Python repr = exact round trip in R)."""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(COLUMNS + ("label",))
    for ly in p.layers:
        n = ly.n()
        for i in range(n):
            row = [ly.id, ly.kind, ly.role]
            for c in COLUMNS[3:]:
                vals = ly.rows.get(c)
                row.append(_cell(vals[i] if vals is not None else None))
            row.append(ly.label)
            w.writerow(row)
        if n == 0:                                   # parameter-free layer (identity line)
            w.writerow([ly.id, ly.kind, ly.role] + [""] * (len(COLUMNS) - 3) + [ly.label])
    return buf.getvalue()


def _vec(xs: list[str]) -> str:
    return "c(" + ", ".join(r_str(x) for x in xs) + ")"


def _labels(p: Payload, s: dict[str, Any]) -> dict[str, str]:
    title = s["title"] if s["title"] is not None else p.title
    return {"title": title or "", "subtitle": s["subtitle"] or "", "caption": s["caption"] or "",
            "x": s["xlab"] if s["xlab"] is not None else p.xlab, "y": s["ylab"] if s["ylab"] is not None else p.ylab}


def _device_open(fmt: str, out: str, s: dict[str, Any], dpi: int) -> str:
    w, h = st.inches(s)
    if fmt == "png":
        return (f"grDevices::png({out}, width = {w!r}, height = {h!r}, units = \"in\", res = {dpi}, type = \"cairo\", "
                "bg = \"white\")")
    if fmt == "tiff":
        return (f"grDevices::tiff({out}, width = {w!r}, height = {h!r}, units = \"in\", res = {dpi}, "
                "compression = \"lzw\", type = \"cairo\", bg = \"white\")")
    if fmt == "svg":
        return f"grDevices::svg({out}, width = {w!r}, height = {h!r}, family = {r_str(_family(s))})"
    if fmt == "pdf":
        return f"grDevices::cairo_pdf({out}, width = {w!r}, height = {h!r}, family = {r_str(_family(s))})"
    raise ValueError(f"unsupported format {fmt!r}")


def _family(s: dict[str, Any]) -> str:
    return {"sans": "sans", "serif": "serif", "mono": "mono"}[s["font"]]


def engine_refusal(p: Payload, engine: str) -> str | None:
    """REQ-07: why `engine` cannot draw `p` exactly (None = it can). The API refuses per class before anything is
    written, as the Studio does (never a KeyError on a fitted payload)."""
    if engine != "flexplot":
        return None
    from . import engines
    if p.mode != "raw":
        why = engines.FLEXPLOT_FITTED_REFUSAL.get(p.plot_type, "flexplot cannot draw a stored result exactly")
        return f"flexplot is not offered for fitted results ({p.plot_type}): {why}"
    if p.plot_type not in engines.FLEXPLOT_TYPES or not p.flexplot:
        return f"flexplot has no route for a {p.plot_type} plot here"
    return None


def script(p: Payload, s: dict[str, Any], engine: str, csv_path: str, out_path: str, fmt: str = "png",
           dpi: int | None = None, standalone: bool = False, viewports: bool = False,
           flex_path: str = "flexplot_data.csv") -> str:
    """The complete drawing script. It assigns `sx_result` (drawn coordinates) for the worker; standalone it just
    draws the file. `viewports` (preview only) also returns where each panel lies on the device, for the preview's
    data tooltips (REQ-09); exported replay scripts never contain it."""
    if fmt not in FORMATS:
        raise ValueError(f"unsupported format {fmt!r}")
    refusal = engine_refusal(p, engine)
    if refusal:
        raise ValueError(refusal)
    dpi = int(dpi or s["dpi"])
    head = [
        "# StatExplore Visualization Studio — renderer replay (draws the stored payload; fits nothing)",
        f"# payload {p.payload_id}",
        f"# presentation {st.presentation_id(s, engine)}  engine {engine}  format {fmt}  dpi {dpi}",
        "invisible(local({" if standalone else "sx_result <- local({",
    ]
    if engine == "flexplot":
        # flexplot reads its raw rows from flexplot_data.csv (EXT-A4-04: never embedded in the script text)
        head += [f"sx_csv_sha <- unname(tools::sha256sum({r_str(flex_path)}))"]
    else:
        head += [
            f"sx_csv_sha <- unname(tools::sha256sum({r_str(csv_path)}))   # identity of the data actually drawn",
            f"sx_t <- utils::read.csv({r_str(csv_path)}, stringsAsFactors = FALSE, na.strings = \"\", "
            "fileEncoding = \"UTF-8\", colClasses = c(layer = \"character\", kind = \"character\", role = \"character\", "
            "series = \"character\", panel = \"character\", label = \"character\"))",
            "for (sx_c in c(\"x\", \"xd\", \"y\", \"lo\", \"hi\", \"q1\", \"med\", \"q3\", \"wlo\", \"whi\", \"xmin\", \"xmax\"))"
            " sx_t[[sx_c]] <- as.numeric(sx_t[[sx_c]])",
            "sx_t$series[is.na(sx_t$series)] <- \"all\"; sx_t$panel[is.na(sx_t$panel)] <- \"all\"",
            "sx_t$xd <- ifelse(is.na(sx_t$xd), sx_t$x, sx_t$xd)",
            "sx_t$sx_row <- stats::ave(seq_len(nrow(sx_t)), sx_t$layer, FUN = seq_along)   # row number within its layer",
        ]
    if engine == "flexplot":
        body = _flexplot(p, s, r_str(out_path), fmt, dpi, viewports, flex_path)
    else:
        body = {"ggplot2": _ggplot, "base": _base}[engine](p, s, r_str(out_path), fmt, dpi, viewports)
    return "\n".join(head + body + ["}))" if standalone else "})", ""])


_VP_GG = ("sx_vp <- tryCatch({ grid::grid.force(); sx_vn <- unique(grid::grid.ls(viewports = TRUE, print = FALSE)$name); "
          "sx_vn <- sx_vn[grepl(\"^panel(-[0-9]+)*[.][0-9]+-[0-9]+-[0-9]+-[0-9]+$\", sx_vn)]; "
          "lapply(sx_vn, function(sx_v) { grid::seekViewport(sx_v); "
          "sx_a <- grid::deviceLoc(grid::unit(0, \"npc\"), grid::unit(0, \"npc\")); "
          "sx_z <- grid::deviceLoc(grid::unit(1, \"npc\"), grid::unit(1, \"npc\")); grid::upViewport(0); "
          "list(name = sx_v, x0 = grid::convertX(sx_a$x, \"in\", TRUE), y0 = grid::convertY(sx_a$y, \"in\", TRUE), "
          "x1 = grid::convertX(sx_z$x, \"in\", TRUE), y1 = grid::convertY(sx_z$y, \"in\", TRUE)) }) }, "
          "error = function(e) NULL)")
_VP_GG_RANGES = ("viewports = sx_vp, panel_ranges = lapply(sx_b$layout$panel_params, function(sx_pp) "
                 "list(x = I(sx_pp$x.range), y = I(sx_pp$y.range))), panel_layout = list(PANEL = "
                 "I(as.integer(sx_b$layout$layout$PANEL)), ROW = I(sx_b$layout$layout$ROW), COL = "
                 "I(sx_b$layout$layout$COL)), ")


# ---- ggplot2 -----------------------------------------------------------------------------------------------------------------

def _scales(p: Payload, s: dict[str, Any]) -> list[str]:
    pal = st.PALETTES[s["palette"]]
    order = p.series_order or ["all"]
    cols = [pal[i % len(pal)] for i in range(len(order))]
    vals = "c(" + ", ".join(f"{r_str(o)} = {r_str(c)}" for o, c in zip(order, cols)) + ")"
    shp = "c(" + ", ".join(f"{r_str(o)} = {SHAPES[i % len(SHAPES)]}" for i, o in enumerate(order)) + ")"
    lty = "c(" + ", ".join(f"{r_str(o)} = {r_str(LINETYPES[i % len(LINETYPES)])}" for i, o in enumerate(order)) + ")"
    title = r_str(p.series_title or "")
    guide = "\"legend\"" if p.series_order else "\"none\""
    return [
        f"sx_p <- sx_p + ggplot2::scale_colour_manual(values = {vals}, breaks = {_vec(order)}, name = {title}, guide = {guide})",
        f"sx_p <- sx_p + ggplot2::scale_fill_manual(values = {vals}, breaks = {_vec(order)}, name = {title}, guide = {guide})",
        f"sx_p <- sx_p + ggplot2::scale_shape_manual(values = {shp}, breaks = {_vec(order)}, name = {title}, guide = {guide})",
        f"sx_p <- sx_p + ggplot2::scale_linetype_manual(values = {lty}, breaks = {_vec(order)}, name = {title}, guide = {guide})",
    ]


def _theme(s: dict[str, Any]) -> list[str]:
    base = {"minimal": "theme_minimal", "classic": "theme_classic", "monochrome": "theme_bw",
            "publication": "theme_classic"}[s["theme"]]
    L = [f"sx_p <- sx_p + ggplot2::{base}(base_size = {s['base_size']!r}, base_family = {r_str(_family(s))})",
         f"sx_p <- sx_p + ggplot2::theme(legend.position = {r_str(s['legend'])}, plot.title.position = \"plot\")"]
    if not s["grid"]:
        L.append("sx_p <- sx_p + ggplot2::theme(panel.grid = ggplot2::element_blank())")
    if s["theme"] == "publication":
        L.append("sx_p <- sx_p + ggplot2::theme(text = ggplot2::element_text(colour = \"black\"), "
                 "axis.text = ggplot2::element_text(colour = \"black\"))")
    return L


def _gg_key(by: str, data: str = "sx_d") -> str:
    """The group factor of one geom (EXT-A4-01): one group per payload row ("row") or per series ("series"). ggplot
    numbers groups in the factor's level order, so the drawn record maps every built row back to its payload row or
    series exactly (no reliance on colours, which repeat after 8 series)."""
    src = f"{data}$sx_row" if by == "row" else f"{data}$series"
    return f"{data}$sx_g <- factor({src}, levels = unique({src}))"


def _gg_note(lid: str, part: str, by: str, data: str = "sx_d") -> str:
    return (f"sx_k[[length(sx_k) + 1]] <- list(layer = {r_str(lid)}, part = {r_str(part)}, by = {r_str(by)}, "
            f"key = I(levels({data}$sx_g)))")


def _ggplot(p: Payload, s: dict[str, Any], out: str, fmt: str, dpi: int, viewports: bool = False) -> list[str]:
    L = ["sx_p <- ggplot2::ggplot()", "sx_ids <- character()", "sx_k <- list()"]
    if p.panels:
        L.append(f"sx_t$panel <- factor(sx_t$panel, levels = {_vec(p.panels)})")
    k = max(1, len(p.series_order))
    for ly in p.layers:
        if ly.role == "raw" and not s["show_raw"]:
            continue
        if ly.kind == "ribbon" and not s["show_intervals"]:
            continue
        L.append(f"sx_d <- sx_t[sx_t$layer == {r_str(ly.id)}, , drop = FALSE]")
        per_unit = ly.id in _PER_UNIT
        by = "series" if ly.kind in ("line", "ribbon") else "row"
        if ly.kind != "identity":
            L.append(_gg_key(by))
        if ly.kind == "point":
            L.append("sx_p <- sx_p + ggplot2::geom_point(data = sx_d, ggplot2::aes(x = xd, y = y, colour = series, "
                     f"shape = series, group = sx_g), size = {s['point_size']!r}, alpha = {s['point_alpha']!r})")
        elif ly.kind == "line":
            if per_unit:
                L.append("sx_p <- sx_p + ggplot2::geom_line(data = sx_d, ggplot2::aes(x = xd, y = y, group = sx_g), "
                         f"colour = \"grey65\", linewidth = {s['line_width'] * 0.5!r}, alpha = 0.7)")
            else:
                L.append("sx_p <- sx_p + ggplot2::geom_line(data = sx_d, ggplot2::aes(x = xd, y = y, colour = series, "
                         f"linetype = series, group = sx_g), linewidth = {s['line_width']!r})")
        elif ly.kind == "ribbon":
            L.append("sx_p <- sx_p + ggplot2::geom_ribbon(data = sx_d, ggplot2::aes(x = x, ymin = lo, ymax = hi, "
                     f"fill = series, group = sx_g), alpha = {s['ribbon_alpha']!r}, colour = NA)")
        elif ly.kind == "pointrange":
            if s["show_intervals"]:
                L += ["sx_e <- sx_d[!is.na(sx_d$lo) & !is.na(sx_d$hi), , drop = FALSE]", _gg_key("row", "sx_e"),
                      "sx_p <- sx_p + ggplot2::geom_errorbar(data = sx_e, ggplot2::aes(x = xd, ymin = lo, ymax = hi, "
                      f"colour = series, group = sx_g), width = {0.15 / k!r}, linewidth = {s['line_width'] * 0.7!r})",
                      _gg_note(ly.id, "interval", "row", "sx_e")]
            L.append("sx_p <- sx_p + ggplot2::geom_point(data = sx_d, ggplot2::aes(x = xd, y = y, colour = series, "
                     f"shape = series, group = sx_g), size = {s['point_size'] * 1.7!r})")
        elif ly.kind == "rect":
            L.append("sx_p <- sx_p + ggplot2::geom_rect(data = sx_d, ggplot2::aes(xmin = xmin, xmax = xmax, ymin = 0, "
                     "ymax = y, fill = series, group = sx_g), colour = \"white\", alpha = "
                     f"{0.85 if k == 1 else 0.45!r}, linewidth = 0.2)")
        elif ly.kind == "box":
            L.append("sx_p <- sx_p + ggplot2::geom_boxplot(data = sx_d, stat = \"identity\", ggplot2::aes(x = xd, "
                     "lower = q1, middle = med, upper = q3, ymin = wlo, ymax = whi, fill = series, "
                     f"group = sx_g), width = {0.5 / k!r}, alpha = 0.35)")
        elif ly.kind == "bar":
            L.append("sx_p <- sx_p + ggplot2::geom_rect(data = sx_d, ggplot2::aes(xmin = xd - "
                     f"{0.3 / k!r}, xmax = xd + {0.3 / k!r}, ymin = 0, ymax = y, fill = series, group = sx_g), "
                     "alpha = 0.85)")
        elif ly.kind == "hline":
            L.append("sx_p <- sx_p + ggplot2::geom_hline(data = sx_d, ggplot2::aes(yintercept = y, group = sx_g), "
                     "linetype = 2, colour = \"grey30\")")
        elif ly.kind == "identity":
            L.append("sx_p <- sx_p + ggplot2::geom_abline(intercept = 0, slope = 1, linetype = 2, colour = \"grey30\")")
        L.append(_gg_note(ly.id, "main", by) if ly.kind != "identity" else
                 f"sx_k[[length(sx_k) + 1]] <- list(layer = {r_str(ly.id)}, part = \"main\", by = \"none\", "
                 "key = I(character()))")
        L.append(f"sx_ids <- c(sx_ids, {r_str(ly.id)})")
    L += _scales(p, s)
    if p.x_categories is not None:
        L.append(f"sx_p <- sx_p + ggplot2::scale_x_continuous(breaks = seq_len({len(p.x_categories)}), labels = "
                 f"{_vec(p.x_categories)})")
    if p.y_log:
        L.append("sx_p <- sx_p + ggplot2::scale_y_log10()")
    if p.panels:
        L.append("sx_p <- sx_p + ggplot2::facet_wrap(ggplot2::vars(panel))")
    lab = _labels(p, s)
    L.append(f"sx_p <- sx_p + ggplot2::labs(title = {r_str(lab['title'])}, subtitle = {_opt(lab['subtitle'])}, "
             f"caption = {_opt(lab['caption'])}, x = {r_str(lab['x'])}, y = {r_str(lab['y'])})")
    L += _theme(s)
    if s["xlim"] or s["ylim"]:
        L.append(f"sx_p <- sx_p + ggplot2::coord_cartesian(xlim = {_lim(s['xlim'])}, ylim = {_lim(s['ylim'])})")
    L += [_device_open(fmt, out, s, dpi), "print(sx_p)"]
    L.append(_VP_GG if viewports else "sx_vp <- NULL")
    L += ["invisible(grDevices::dev.off())",
          "sx_b <- ggplot2::ggplot_build(sx_p)",
          "sx_keep <- c(\"x\", \"y\", \"ymin\", \"ymax\", \"xmin\", \"xmax\", \"lower\", \"middle\", \"upper\", \"yintercept\","
          " \"PANEL\", \"group\")",
          "sx_pnames <- if (\"panel\" %in% names(sx_b$layout$layout)) as.character(sx_b$layout$layout$panel) else NULL",
          "list(engine = \"ggplot2\", ids = I(sx_ids), payload = " + r_str(p.payload_id) + ", data_sha256 = sx_csv_sha, "
          + ("" if not viewports else _VP_GG_RANGES) +
          "panel_names = if (is.null(sx_pnames)) NULL else I(sx_pnames), "
          "geoms = Map(function(sx_l, sx_m) { "
          "sx_l <- as.data.frame(sx_l)[, intersect(names(sx_l), sx_keep), drop = FALSE]; "
          "sx_out <- lapply(sx_l, function(v) if (is.factor(v)) as.character(v) else I(v)); "
          "sx_out$PANEL <- I(as.integer(sx_l$PANEL)); "
          "sx_out$key <- if (identical(sx_m$by, \"none\")) NULL else I(sx_m$key[ifelse(sx_l$group >= 1, sx_l$group, NA)]); "
          "list(layer = sx_m$layer, part = sx_m$part, by = sx_m$by, data = sx_out) }, sx_b$data, sx_k), "
          "versions = list(ggplot2 = as.character(utils::packageVersion(\"ggplot2\")), R = R.version.string))"]
    return L


def _opt(v: str) -> str:
    return r_str(v) if v else "NULL"


def _lim(v: Any) -> str:
    return "NULL" if not v else f"c({v[0]!r}, {v[1]!r})"


# ---- Base R --------------------------------------------------------------------------------------------------------------------

def _base(p: Payload, s: dict[str, Any], out: str, fmt: str, dpi: int, viewports: bool = False) -> list[str]:
    pal = st.PALETTES[s["palette"]]
    order = p.series_order or ["all"]
    cols = "c(" + ", ".join(f"{r_str(o)} = {r_str(pal[i % len(pal)])}" for i, o in enumerate(order)) + ")"
    pch = "c(" + ", ".join(f"{r_str(o)} = {SHAPES[i % len(SHAPES)]}" for i, o in enumerate(order)) + ")"
    lty = "c(" + ", ".join(f"{r_str(o)} = {i % 6 + 1}" for i, o in enumerate(order)) + ")"
    k = max(1, len(p.series_order))
    lab = _labels(p, s)
    panels = p.panels or ["all"]
    shown = [ly for ly in p.layers if not (ly.role == "raw" and not s["show_raw"])
             and not (ly.kind == "ribbon" and not s["show_intervals"])]
    L = [
        f"sx_cols <- {cols}; sx_pch <- {pch}; sx_lty <- {lty}",
        "sx_rec <- list(); sx_vp <- list()",
        # every record names its layer, part, series and panel (EXT-A4-01: complete tuples, not column multisets)
        "sx_note <- function(id, part, series, panel, ...) { sx_v <- list(...); sx_n <- if (length(sx_v)) "
        "max(lengths(sx_v)) else 0L; sx_rec[[length(sx_rec) + 1]] <<- c(list(layer = id, part = part, "
        "series = I(rep_len(as.character(series), sx_n)), panel = I(rep_len(as.character(panel), sx_n))), "
        "lapply(sx_v, I)) }",
        f"sx_cex <- {s['base_size'] / 12!r}",
        f"sx_ylog <- {'TRUE' if p.y_log else 'FALSE'}",
        f"sx_ids <- {_vec([ly.id for ly in shown])}",
        "sx_u <- sx_t[sx_t$layer %in% sx_ids, , drop = FALSE]",
        "sx_xr <- range(c(sx_u$xd, sx_u$x, sx_u$xmin, sx_u$xmax), na.rm = TRUE, finite = TRUE)",
        "sx_yv <- c(sx_u$y, sx_u$lo, sx_u$hi, sx_u$wlo, sx_u$whi)",
        "if (any(sx_u$kind %in% c(\"rect\", \"bar\"))) sx_yv <- c(sx_yv, 0)",
        "sx_yr <- range(sx_yv, na.rm = TRUE, finite = TRUE)",
    ]
    if p.x_categories is not None:
        L.append(f"sx_xr <- c(0.5, {len(p.x_categories)} + 0.5)")
    if s["xlim"]:
        L.append(f"sx_xr <- {_lim(s['xlim'])}")
    if s["ylim"]:
        L.append(f"sx_yr <- {_lim(s['ylim'])}")
    L += [
        "sx_draw <- function() {",
        f"graphics::par(mfrow = c(1, {len(panels)}), mar = c(4.5, 4.5, 3.2, 1), cex = sx_cex, family = "
        f"{r_str(_family(s))})",
        f"for (sx_pn in {_vec(panels)}) {{",
        "graphics::plot.new()",
        "graphics::plot.window(xlim = sx_xr, ylim = sx_yr, log = if (sx_ylog) \"y\" else \"\")",
    ]
    if viewports:
        L.append("sx_vp[[length(sx_vp) + 1]] <<- list(name = sx_pn, x = I(graphics::grconvertX(c(0, 1), \"npc\", "
                 "\"ndc\")), y = I(graphics::grconvertY(c(0, 1), \"npc\", \"ndc\")), usr = I(graphics::par(\"usr\")))")
    if s["grid"] and s["theme"] in ("minimal", "monochrome"):
        L.append("graphics::grid(col = \"grey90\", lty = 1)")
    if p.x_categories is not None:
        L.append(f"graphics::axis(1, at = seq_len({len(p.x_categories)}), labels = {_vec(p.x_categories)})")
    else:
        L.append("graphics::axis(1)")
    L += ["graphics::axis(2, las = 1)", f"graphics::box(bty = {r_str('o' if s['theme'] == 'monochrome' else 'l')})"]
    ttl = lab["title"] if len(panels) == 1 else None
    L.append(f"graphics::title(main = {r_str(ttl) if ttl is not None else 'sx_pn'}, xlab = {r_str(lab['x'])}, "
             f"ylab = {r_str(lab['y'])})")
    for ly in shown:
        lid = r_str(ly.id)
        L.append(f"sx_d <- sx_t[sx_t$layer == {lid} & sx_t$panel %in% c(sx_pn, \"all\"), , drop = FALSE]")
        per_unit = ly.id in _PER_UNIT
        if ly.kind == "point":
            L.append("for (sx_s in unique(sx_d$series)) { sx_q <- sx_d[sx_d$series == sx_s, ]; "
                     f"graphics::points(sx_q$xd, sx_q$y, pch = sx_pch[[sx_s]], cex = {s['point_size'] / 1.8!r}, "
                     f"col = grDevices::adjustcolor(sx_cols[[sx_s]], {s['point_alpha']!r})); "
                     f"sx_note({lid}, \"main\", sx_s, sx_pn, x = sx_q$xd, y = sx_q$y) }}")
        elif ly.kind == "line":
            colr = "\"grey65\"" if per_unit else "sx_cols[[sx_s]]"
            lt = "1" if per_unit else "sx_lty[[sx_s]]"
            L.append("for (sx_s in unique(sx_d$series)) { sx_q <- sx_d[sx_d$series == sx_s, ]; "
                     f"graphics::lines(sx_q$xd, sx_q$y, col = {colr}, lty = {lt}, lwd = {s['line_width'] * 1.6!r}); "
                     f"sx_note({lid}, \"main\", sx_s, sx_pn, x = sx_q$xd, y = sx_q$y) }}")
        elif ly.kind == "ribbon":
            L.append("for (sx_s in unique(sx_d$series)) { sx_q <- sx_d[sx_d$series == sx_s & !is.na(sx_d$lo), ]; "
                     "if (nrow(sx_q)) { graphics::polygon(c(sx_q$x, rev(sx_q$x)), c(sx_q$lo, rev(sx_q$hi)), "
                     f"col = grDevices::adjustcolor(sx_cols[[sx_s]], {s['ribbon_alpha']!r}), border = NA) }}; "
                     f"sx_note({lid}, \"main\", sx_s, sx_pn, x = sx_q$x, ymin = sx_q$lo, ymax = sx_q$hi) }}")
        elif ly.kind == "pointrange":
            if s["show_intervals"]:
                L.append("sx_q <- sx_d[!is.na(sx_d$lo) & !is.na(sx_d$hi), ]; if (nrow(sx_q)) { "
                         "graphics::arrows(sx_q$xd, sx_q$lo, sx_q$xd, sx_q$hi, angle = 90, code = 3, length = 0.04, "
                         "col = sx_cols[sx_q$series]); "
                         f"sx_note({lid}, \"interval\", sx_q$series, sx_pn, x = sx_q$xd, ymin = sx_q$lo, "
                         "ymax = sx_q$hi) }")
            L.append("graphics::points(sx_d$xd, sx_d$y, pch = sx_pch[sx_d$series], col = sx_cols[sx_d$series], "
                     f"cex = {s['point_size'] / 1.2!r}); sx_note({lid}, \"main\", sx_d$series, sx_pn, x = sx_d$xd, "
                     "y = sx_d$y)")
        elif ly.kind == "rect":
            a = 0.85 if k == 1 else 0.45
            L.append("graphics::rect(sx_d$xmin, 0, sx_d$xmax, sx_d$y, col = grDevices::adjustcolor(sx_cols[sx_d$series], "
                     f"{a!r}), border = \"white\"); sx_note({lid}, \"main\", sx_d$series, sx_pn, xmin = sx_d$xmin, "
                     "xmax = sx_d$xmax, y = sx_d$y)")
        elif ly.kind == "box":
            w = 0.25 / k
            L.append(f"graphics::rect(sx_d$xd - {w!r}, sx_d$q1, sx_d$xd + {w!r}, sx_d$q3, "
                     "col = grDevices::adjustcolor(sx_cols[sx_d$series], 0.35)); "
                     f"graphics::segments(sx_d$xd - {w!r}, sx_d$med, sx_d$xd + {w!r}, sx_d$med, lwd = 2); "
                     "graphics::segments(sx_d$xd, sx_d$q3, sx_d$xd, sx_d$whi); "
                     "graphics::segments(sx_d$xd, sx_d$q1, sx_d$xd, sx_d$wlo); "
                     f"sx_note({lid}, \"main\", sx_d$series, sx_pn, x = sx_d$xd, lower = sx_d$q1, middle = sx_d$med, "
                     "upper = sx_d$q3, ymin = sx_d$wlo, ymax = sx_d$whi)")
        elif ly.kind == "bar":
            w = 0.3 / k
            L.append(f"graphics::rect(sx_d$xd - {w!r}, 0, sx_d$xd + {w!r}, sx_d$y, "
                     "col = grDevices::adjustcolor(sx_cols[sx_d$series], 0.85), border = NA); "
                     f"sx_note({lid}, \"main\", sx_d$series, sx_pn, x = sx_d$xd, y = sx_d$y)")
        elif ly.kind == "hline":
            L.append(f"graphics::abline(h = sx_d$y, lty = 2, col = \"grey30\"); sx_note({lid}, \"main\", "
                     "sx_d$series, sx_pn, yintercept = sx_d$y)")
        elif ly.kind == "identity":
            L.append(f"graphics::abline(0, 1, lty = 2, col = \"grey30\"); sx_note({lid}, \"main\", character(), "
                     "sx_pn)")
    if p.series_order and s["legend"] != "none":
        pos = {"bottom": "bottomright", "right": "topright", "top": "top", "left": "topleft"}[s["legend"]]
        L.append(f"graphics::legend({r_str(pos)}, legend = names(sx_cols), col = sx_cols, pch = sx_pch, "
                 f"lty = sx_lty, bty = \"n\", title = {r_str(p.series_title)})")
    L.append("}")
    if lab["subtitle"] or lab["caption"]:
        L.append(f"graphics::mtext({r_str(' — '.join(x for x in (lab['subtitle'], lab['caption']) if x))}, side = 1, "
                 "line = -1, outer = TRUE, cex = 0.75)")
    L.append("}")
    L += [_device_open(fmt, out, s, dpi), "sx_draw()", "invisible(grDevices::dev.off())",
          "list(engine = \"base\", ids = I(sx_ids), payload = " + r_str(p.payload_id) + ", data_sha256 = sx_csv_sha, "
          "recorded = sx_rec, " + ("viewports = sx_vp, " if viewports else "")
          + "versions = list(R = R.version.string))"]
    return L


# ---- flexplot (raw exploratory; its own summaries / fit) ------------------------------------------------------------------

def flexplot_csv(p: Payload) -> str:
    """The raw rows flexplot draws (EXT-A4-04: a separate data file, never embedded in the replay script; written only
    with consent). Numbers as shortest round-trip text, categories as their labels."""
    fx = p.flexplot or {}
    data = fx.get("data") or {}
    names = list(data)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(names)
    n = len(next(iter(data.values()))) if data else 0
    for i in range(n):
        w.writerow([_cell(data[c][i]) for c in names])
    return buf.getvalue()


def _flexplot(p: Payload, s: dict[str, Any], out: str, fmt: str, dpi: int, viewports: bool = False,
              flex_path: str = "flexplot_data.csv") -> list[str]:
    fx = p.flexplot or {}
    data = fx.get("data") or {}
    levels = fx.get("levels") or {}
    classes = ", ".join(f"{name} = {r_str('character' if name in levels else 'numeric')}" for name in data)
    lab = _labels(p, s)
    method = f", method = {r_str(fx['method'])}" if fx.get("method") else ""
    L = [
        "if (!requireNamespace(\"flexplot\", quietly = TRUE)) stop(\"The flexplot package is not installed.\")",
        f"sx_fd <- utils::read.csv({r_str(flex_path)}, stringsAsFactors = FALSE, na.strings = \"\", "
        f"fileEncoding = \"UTF-8\", colClasses = c({classes}))",
    ]
    for name, lv in levels.items():
        L.append(f"sx_fd${name} <- factor(sx_fd${name}, levels = {_vec([str(v) for v in lv])})")
    L += [
        f"sx_p <- flexplot::flexplot({fx['formula']}, data = sx_fd{method})",
        f"sx_p <- sx_p + ggplot2::labs(title = {r_str(lab['title'])}, x = {r_str(lab['x'])}, y = {r_str(lab['y'])})",
        _device_open(fmt, out, s, dpi), "print(sx_p)", _VP_GG if viewports else "sx_vp <- NULL",
        "invisible(grDevices::dev.off())",
        "sx_b <- ggplot2::ggplot_build(sx_p)",
        "sx_keep <- c(\"x\", \"y\", \"ymin\", \"ymax\", \"xmin\", \"xmax\", \"count\", \"PANEL\", \"group\")",
        "sx_lay <- sx_b$layout$layout",
        "sx_xs <- sx_b$layout$panel_scales_x[[1]]",
        "sx_xlv <- if (!is.null(sx_xs) && sx_xs$is_discrete()) as.character(sx_xs$get_limits()) else NULL",
        "list(engine = \"flexplot\", ids = I(character()), payload = " + r_str(p.payload_id) + ", data_sha256 = sx_csv_sha, "
        "n_layers = length(sx_b$data), x_levels = if (is.null(sx_xlv)) NULL else I(sx_xlv), "
        "panel_names = if (\"sx_panel\" %in% names(sx_lay)) I(as.character(sx_lay$sx_panel)) else NULL, "
        "flex_layers = Map(function(sx_l, sx_y) { sx_l <- as.data.frame(sx_l)[, intersect(names(sx_l), sx_keep), "
        "drop = FALSE]; list(geom = class(sx_y$geom)[1], stat = class(sx_y$stat)[1], data = lapply(sx_l, function(v) "
        "I(if (is.factor(v)) as.character(v) else v))) }, sx_b$data, sx_p$layers), "
        + ("" if not viewports else _VP_GG_RANGES) +
        "versions = list(flexplot = as.character(utils::packageVersion(\"flexplot\")), "
        "ggplot2 = as.character(utils::packageVersion(\"ggplot2\")), R = R.version.string))",
    ]
    return L


# ---- running + verification -------------------------------------------------------------------------------------------------

def csv_bytes(p: Payload) -> bytes:
    """The exact bytes of plot_data.csv (LF line ends on every platform: the identity the renderer reports back)."""
    return table_csv(p).encode("utf-8")


def flex_bytes(p: Payload) -> bytes:
    return flexplot_csv(p).encode("utf-8")


def write_inputs(p: Payload, folder: Path, engine: str = "ggplot2") -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    if engine == "flexplot":
        path = folder / "flexplot_data.csv"
        path.write_bytes(flex_bytes(p))
        return path
    path = folder / "plot_data.csv"
    path.write_bytes(csv_bytes(p))
    return path


def render(worker, p: Payload, s: dict[str, Any], engine: str, folder: Path, fmt: str = "png",
           dpi: int | None = None, name: str = "figure", timeout: float = 180.0,
           viewports: bool = False) -> dict[str, Any]:
    """Draw `p` into folder/<name>.<fmt> with the R worker. Returns the drawn layer data, versions and paths."""
    from . import engines

    refusal = engine_refusal(p, engine)
    if refusal:
        raise ValueError(refusal)
    data_path = write_inputs(p, folder, engine)
    out = folder / f"{name}.{fmt}"
    if out.exists():
        out.unlink()                                  # never show a stale file from an earlier render
    if engine == "flexplot":
        code = script(p, s, engine, "", out.as_posix(), fmt, dpi, viewports=viewports,
                      flex_path=data_path.as_posix())
    else:
        code = script(p, s, engine, data_path.as_posix(), out.as_posix(), fmt, dpi, viewports=viewports)
    resp = worker.run(code, packages=engines.PACKAGES[engine], timeout=timeout)  # self-isolated: sx_result <- local({..})
    res = resp.result if isinstance(resp.result, dict) else {}
    if res.get("engine") == "ggplot2" and isinstance(res.get("geoms"), list):
        # alpha.4 record shape: `layers` = the built data of each geom (the SAME objects as geoms[i]["data"])
        res["layers"] = [g.get("data") if isinstance(g, dict) else {} for g in res["geoms"]]
    if not out.is_file():
        raise RuntimeError("the renderer produced no file")
    return {"file": out, "script": code, "drawn": res, "warnings": list(resp.warnings or []),
            "versions": dict(resp.versions or {}, **(res.get("versions") or {})), "engine": engine,
            "fmt": fmt, "dpi": int(dpi or s["dpi"])}


def replay_script(p: Payload, s: dict[str, Any], engine: str, fmt: str, dpi: int | None = None,
                  name: str = "figure") -> str:
    """The exact renderer replay for an export bundle (relative paths; run with the bundle folder as working dir)."""
    return script(p, s, engine, "plot_data.csv", f"{name}.{fmt}", fmt, dpi, standalone=True)


def _vals(v: Any) -> list[float | None]:
    if v is None:
        return []
    if not isinstance(v, list):
        v = [v]
    out = []
    for x in v:
        out.append(float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) else None)
    return out


def _strs(v: Any) -> list[str | None]:
    if v is None:
        return []
    if not isinstance(v, list):
        v = [v]
    return [None if x is None else str(x) for x in v]


# (payload column, ggplot built column, Base R recorded column) per layer kind and part — EXT-A4-01
_COORDS: dict[tuple[str, str], list[tuple[str, str, str]]] = {
    ("point", "main"): [("xd", "x", "x"), ("y", "y", "y")],
    ("line", "main"): [("xd", "x", "x"), ("y", "y", "y")],
    ("ribbon", "main"): [("x", "x", "x"), ("lo", "ymin", "ymin"), ("hi", "ymax", "ymax")],
    ("pointrange", "main"): [("xd", "x", "x"), ("y", "y", "y")],
    ("pointrange", "interval"): [("xd", "x", "x"), ("lo", "ymin", "ymin"), ("hi", "ymax", "ymax")],
    ("rect", "main"): [("xmin", "xmin", "xmin"), ("xmax", "xmax", "xmax"), ("y", "ymax", "y")],
    ("box", "main"): [("xd", "x", "x"), ("q1", "lower", "lower"), ("med", "middle", "middle"), ("q3", "upper", "upper"),
                      ("wlo", "ymin", "ymin"), ("whi", "ymax", "ymax")],
    ("bar", "main"): [("xd", "@mid", "x"), ("y", "ymax", "y")],
    ("hline", "main"): [("y", "yintercept", "yintercept")],
    ("identity", "main"): [],
}
_YCOLS = ("y", "ymin", "ymax", "lower", "middle", "upper", "yintercept")


def _expected(p: Payload, s: dict[str, Any]) -> dict[tuple[str, str], list[tuple]]:
    """Every coordinate tuple the payload asks to draw: (panel, series, coordinates...) per (layer, part). A tuple keeps
    a missing coordinate as None (EXT-A4-01: nullability is part of the roster); `_split` separates the complete tuples
    (which must ALL be drawn exactly) from the incomplete ones (an explicitly supported missing value: a renderer may
    leave it out or record it with the same missing positions, never with other values)."""
    want: dict[tuple[str, str], list[tuple]] = {}
    for ly in p.layers:
        if ly.role == "raw" and not s["show_raw"] or ly.kind == "ribbon" and not s["show_intervals"]:
            continue
        parts = ["main"] + (["interval"] if ly.kind == "pointrange" and s["show_intervals"] else [])
        n = ly.n()
        for part in parts:
            spec = _COORDS[(ly.kind, part)]
            rows = []
            for i in range(n):
                vals = []
                for pc, _, _ in spec:
                    col = ly.rows.get(pc)
                    if pc == "xd" and col is None:
                        col = ly.rows.get("x")
                    v = col[i] if col is not None else None
                    if pc == "xd" and v is None:
                        xs = ly.rows.get("x")
                        v = xs[i] if xs is not None else None
                    vals.append(_vals(v)[0] if _vals(v) else None)
                pan = (ly.rows.get("panel") or [None] * n)[i]
                ser = (ly.rows.get("series") or [None] * n)[i]
                rows.append((str(pan) if pan is not None else "all", str(ser) if ser is not None else "all", *vals))
            want[(ly.id, part)] = rows
    return want


def _split(rows: list[tuple]) -> tuple[list[tuple], list[tuple]]:
    """(complete tuples, tuples with a missing coordinate)."""
    full = [r for r in rows if None not in r[2:]]
    return full, [r for r in rows if None in r[2:]]


def _drawn_ggplot(p: Payload, drawn: dict[str, Any], bad: list[str]) -> dict[tuple[str, str], list[tuple]]:
    got: dict[tuple[str, str], list[tuple]] = {}
    kinds = {ly.id: ly for ly in p.layers}
    pnames = _strs(drawn.get("panel_names"))
    geoms = drawn.get("geoms") or []
    if isinstance(geoms, dict):
        geoms = [geoms]
    for g in geoms:
        if not isinstance(g, dict):
            bad.append("a malformed drawing record")
            continue
        lid, part = g.get("layer"), g.get("part")
        ly = kinds.get(lid)
        if ly is None or (ly.kind, part) not in _COORDS:
            bad.append(f"drawn layer {lid!r} ({part}) is not in the payload")
            continue
        if (lid, part) in got:
            bad.append(f"{lid}: drawn more than once")
            continue
        d = g.get("data") or {}
        spec = _COORDS[(ly.kind, part)]
        need = [c for _, c, _ in spec if c != "@mid"] + (["xmin", "xmax"] if any(c == "@mid" for _, c, _ in spec)
                                                          else [])
        absent = [c for c in need if c not in d]
        if absent and ly.n():
            bad.append(f"{lid}: the drawing record has no field {absent[0]!r} (missing field)")
            continue
        keys = _strs(d.get("key"))
        panel_ix = _vals(d.get("PANEL"))
        lens = {len(_vals(d.get(c))) for c in need}
        n = max(lens | {0})
        by = g.get("by")
        if len(lens) > 1 or (by in ("row", "series") and len(keys) != n) or (pnames and len(panel_ix) != n):
            bad.append(f"{lid}: the drawing record's fields have different lengths (ragged record)")
            continue
        cols = {}
        for _, c, _ in spec:
            if c == "@mid":
                a, b = _vals(d.get("xmin")), _vals(d.get("xmax"))
                cols[c] = [(x + y) / 2 if x is not None and y is not None else None for x, y in zip(a, b)]
            else:
                v = _vals(d.get(c))
                if p.y_log and c in _YCOLS:
                    v = [10 ** x if x is not None else None for x in v]
                cols[c] = v
        rows = []
        for i in range(n):
            vals = [cols[c][i] for _, c, _ in spec]
            pi = panel_ix[i] if i < len(panel_ix) else None
            if pnames and (pi is None or not 1 <= pi <= len(pnames)):
                bad.append(f"{lid}: a drawn element is not in a declared panel")
                break
            pan = pnames[int(pi) - 1] if pnames else "all"
            key = keys[i] if i < len(keys) else None
            if by == "row":
                try:
                    j = int(key) - 1
                    if j < 0:
                        raise IndexError
                    ser_col = ly.rows.get("series")
                    ser = str(ser_col[j]) if ser_col is not None and ser_col[j] is not None else "all"
                except (TypeError, ValueError, IndexError):
                    bad.append(f"{lid}: a drawn element is not tied to a payload row")
                    break
            elif by == "series":
                if key is None:
                    bad.append(f"{lid}: a drawn element has no series")
                    break
                ser = key
            else:
                ser = "all"
            rows.append((pan, ser, *vals))
        got[(lid, part)] = rows
    return got


def _drawn_base(p: Payload, drawn: dict[str, Any], bad: list[str]) -> dict[tuple[str, str], list[tuple]]:
    got: dict[tuple[str, str], list[tuple]] = {}
    kinds = {ly.id: ly for ly in p.layers}
    rec = drawn.get("recorded") or []
    for r in rec if isinstance(rec, list) else [rec]:
        if not isinstance(r, dict):
            bad.append("a malformed drawing record")
            continue
        lid, part = r.get("layer"), r.get("part")
        ly = kinds.get(lid)
        if ly is None or (ly.kind, part) not in _COORDS:
            bad.append(f"drawn layer {lid!r} ({part}) is not in the payload")
            continue
        spec = _COORDS[(ly.kind, part)]
        absent = [c for _, _, c in spec if c not in r]
        if absent:
            bad.append(f"{lid}: the drawing record has no field {absent[0]!r} (missing field)")
            continue
        cols = [_vals(r.get(c)) for _, _, c in spec]
        ser, pan = _strs(r.get("series")), _strs(r.get("panel"))
        n = max([len(c) for c in cols] + [0])
        if any(len(c) != n for c in cols) or len(ser) != n or len(pan) != n:
            bad.append(f"{lid}: the drawing record's fields have different lengths (ragged record)")
            continue
        rows = got.setdefault((lid, part), [])
        for i in range(n):
            if ser[i] is None or pan[i] is None:
                bad.append(f"{lid}: a drawn element has no series or panel")
                break
            rows.append((pan[i], ser[i], *[c[i] for c in cols]))
    return got


def _tkey(t: tuple) -> tuple:
    return tuple((0, v) if isinstance(v, str) else (2, 0.0) if v is None else (1, v) for v in t)


def _same_tuples(a: list[tuple], b: list[tuple], tol: float) -> str:
    """'' when the two lists hold the same complete tuples (any order); else what differs."""
    if len(a) != len(b):
        return f"{len(b)} drawn elements, the payload has {len(a)}"
    for x, y in zip(sorted(a, key=_tkey), sorted(b, key=_tkey)):
        if x[:2] != y[:2]:
            return f"element of {x[1]!r} / panel {x[0]!r} drawn as {y[1]!r} / panel {y[0]!r}"
        if any(abs(u - v) > tol * max(1.0, abs(u)) for u, v in zip(x[2:], y[2:])):
            return f"drawn coordinates {tuple(y[2:])} differ from the payload's {tuple(x[2:])}"
    return ""


def _match_incomplete(want: list[tuple], got: list[tuple], tol: float) -> str:
    """'' when every drawn incomplete tuple is a DISTINCT payload tuple with the same panel, series, the same missing
    positions and the same values elsewhere (EXT-A4-01: extra, duplicated or relocated incomplete records are refused;
    a renderer may leave a missing value out entirely)."""
    pool = list(want)
    for y in got:
        hit = next((k for k, x in enumerate(pool) if x[:2] == y[:2] and all(
            (u is None) == (v is None) and (u is None or abs(u - v) <= tol * max(1.0, abs(u)))
            for u, v in zip(x[2:], y[2:]))), None)
        if hit is None:
            return f"an incomplete drawn element {y} has no counterpart in the payload"
        pool.pop(hit)
    return ""


def verify_layers(p: Payload, s: dict[str, Any], drawn: dict[str, Any], tol: float = 1e-9) -> list[str]:
    """Compare what the renderer actually drew with the payload (D-14). [] = every scientific coordinate matches.
    EXT-A4-01: the complete coordinate ROSTER is compared per layer and part: (panel, series, x / position, y, interval
    pair or box statistics) tuples as multisets, so a missing, extra, duplicated or swapped value, series or facet is
    detected; every drawn layer must be a payload layer and every shown payload layer must be drawn exactly once; a
    drawing record with a missing field, ragged fields or an element without series / panel is refused; an incomplete
    drawn element (a missing coordinate) must be one of the payload's explicitly missing values, at the same position
    with the same other coordinates. EXT-A4-18: the renderer reports the SHA-256 of the data file it read and the
    payload id; both must be this payload's. Display-only jitter / dodge (`xd`) is compared to the payload's own
    display column."""
    eng = drawn.get("engine") if isinstance(drawn, dict) else None
    if eng == "flexplot":
        return verify_flexplot(p, s, drawn)
    if eng not in ("ggplot2", "base"):
        return [f"unknown engine in the drawn record: {eng!r} (no verifiable drawing record)"]
    bad: list[str] = []
    bad += _identity_problems(p, drawn, csv_bytes(p))
    got = _drawn_ggplot(p, drawn, bad) if eng == "ggplot2" else _drawn_base(p, drawn, bad)
    want = _expected(p, s)
    for key, rows in want.items():
        lid, part = key
        if key not in got:
            bad.append(f"{lid}: not drawn" + ("" if part == "main" else f" ({part})"))
            continue
        w_full, w_part = _split(rows)
        g_full, g_part = _split(got[key])
        diff = _same_tuples(w_full, g_full, tol) or _match_incomplete(w_part, g_part, tol)
        if diff:
            bad.append(f"{lid}" + ("" if part == "main" else f" {part}") + f": {diff}")
    for key in got:
        if key not in want:
            bad.append(f"{key[0]}: drawn although it is hidden or not in the payload")
    return bad


def _identity_problems(p: Payload, drawn: dict[str, Any], data: bytes) -> list[str]:
    import hashlib

    bad = []
    if drawn.get("payload") != p.payload_id:
        bad.append("the drawing record is not for this payload (payload id differs)")
    if drawn.get("data_sha256") != hashlib.sha256(data).hexdigest():
        bad.append("the renderer did not read this payload's data (data file SHA-256 differs)")
    return bad


# ---- flexplot (REQ-07): its own summaries, verified against independent computations --------------------------------

def verify_flexplot(p: Payload, s: dict[str, Any], drawn: dict[str, Any], tol: float = 1e-8) -> list[str]:
    """flexplot draws the raw rows and computes its OWN summaries. Verified (REQ-07): the data file identity, every
    raw point (exact y; exact x for a numeric x, the category for a categorical x whose position flexplot jitters),
    histogram bin counts (right-closed, like R hist()), the lm lines and 95% bands of a scatter against independent
    OLS fits per series and panel, and medians / quartiles (type 7) of a categorical plot. [] = all agree."""
    bad = _identity_problems(p, drawn, flex_bytes(p))
    fx = p.flexplot or {}
    data = fx.get("data") or {}
    levels = fx.get("levels") or {}
    lay = drawn.get("flex_layers") or []
    if isinstance(lay, dict):
        lay = [lay]
    if not lay:
        return bad + ["flexplot returned no drawn layers"]
    pnames = _strs(drawn.get("panel_names"))
    y_name = "sx_x" if p.plot_type == "histogram" else "sx_y"
    ys = _vals(data.get(y_name))
    xcat = "sx_x" in levels
    # flexplot orders the categories itself (by its summary): positions are read from ITS axis, which must hold
    # exactly the payload's categories
    cats = _strs(drawn.get("x_levels")) if xcat else []
    if xcat and sorted(cats) != sorted(levels.get("sx_x") or []):
        return bad + ["flexplot's category axis does not hold exactly the plotted categories"]
    xs = data.get("sx_x") if p.plot_type != "histogram" else None
    seen = set()
    for L in lay:
        geom, stat, d = L.get("geom"), L.get("stat"), L.get("data") or {}
        if p.plot_type == "histogram":
            if stat == "StatBin":
                seen.add("bins")
                bad += _flex_hist(ys, d)
            continue
        if geom == "GeomPoint" and stat == "StatIdentity":
            seen.add("points")
            gx, gy = _vals(d.get("x")), _vals(d.get("y"))
            if xcat:
                want = sorted((cats.index(str(c)) + 1, float(y)) for c, y in zip(xs, ys))
                got = sorted((round(x) if x is not None else None, y) for x, y in zip(gx, gy))
                if any(x is not None and abs(x - round(x)) >= 0.5 for x in gx) or \
                        not _pairs_equal(want, got, tol):
                    bad.append("flexplot's raw points are not exactly the plotted rows")
            else:
                want = sorted((float(a), float(b)) for a, b in zip(_vals(xs), ys))
                if not _pairs_equal(want, sorted(zip(gx, gy), key=lambda t: (t[0] is None, t)), tol):
                    bad.append("flexplot's raw points are not exactly the plotted rows")
        elif stat == "StatSmooth":
            seen.add("smooth")
            bad += _flex_smooth(p, data, d, pnames, tol)
        elif stat == "StatSummary":
            seen.add("summary")
            bad += _flex_summary(data, cats, d, tol)
    need = {"histogram": {"bins"}, "scatter": {"points", "smooth"}, "box": {"points", "summary"},
            "means": {"points", "summary"}}.get(p.plot_type, set())
    for m in sorted(need - seen):
        bad.append(f"flexplot drew no {m} layer (expected for a {p.plot_type} plot)")
    return bad


def _pairs_equal(a: list, b: list, tol: float) -> bool:
    if len(a) != len(b):
        return False
    for x, y in zip(a, b):
        if None in x or None in y or x[0] != y[0] and abs(x[0] - y[0]) > tol * max(1.0, abs(x[0])) or \
                abs(x[1] - y[1]) > tol * max(1.0, abs(x[1])):
            return False
    return True


def _flex_hist(ys: list, d: dict) -> list[str]:
    from .payload import hist_counts
    import numpy as np

    lo, hi, cnt = _vals(d.get("xmin")), _vals(d.get("xmax")), _vals(d.get("count"))
    if not lo or len(lo) != len(cnt):
        return ["flexplot's histogram has no bin record"]
    if sum(c for c in cnt if c is not None) != len(ys):
        return [f"flexplot's histogram counts {sum(c for c in cnt if c is not None):g} rows, the data have {len(ys)}"]
    edges = np.array(lo + [hi[-1]])
    x = np.array([v for v in ys if v is not None])
    inside = x[(x >= edges[0]) & (x <= edges[-1])]
    if len(inside) != len(x):
        return ["flexplot's histogram bins do not cover every value"]
    # ggplot bins are right-closed with a relative fuzz of 1e-8 bin widths at the edges (stat_bin closed = "right")
    want = hist_counts(x, edges)
    if [int(c) for c in cnt] != want:
        return ["flexplot's histogram counts differ from right-closed counts on its own bin edges"]
    return []


def _ols(xs, ys):
    import numpy as np

    x, y = np.asarray(xs, float), np.asarray(ys, float)
    if len(x) < 3 or np.ptp(x) == 0:
        return None
    b1, b0 = np.polyfit(x, y, 1)
    r = y - (b0 + b1 * x)
    df = len(x) - 2
    return b0, b1, float(r @ r) / df, x.mean(), float(((x - x.mean()) ** 2).sum()), len(x), df


def _flex_smooth(p, data, d, pnames, tol) -> list[str]:
    """Every drawn point of flexplot's lm line (and its 95% band) lies on the independent OLS fit of one series in
    its panel."""
    import scipy.stats as sst

    xs, ys = _vals(data.get("sx_x")), _vals(data.get("sx_y"))
    ser = data.get("sx_group") or ["all"] * len(xs)
    pan = data.get("sx_panel") or ["all"] * len(xs)
    fits: dict[str, list] = {}
    for pn in dict.fromkeys(pan):
        for sv in dict.fromkeys(ser):
            idx = [i for i in range(len(xs)) if pan[i] == pn and ser[i] == sv]
            f = _ols([xs[i] for i in idx], [ys[i] for i in idx])
            if f is not None:
                fits.setdefault(str(pn), []).append(f)
    gx, gy, glo, ghi, gp = (_vals(d.get(c)) for c in ("x", "y", "ymin", "ymax", "PANEL"))
    for i, (x, y) in enumerate(zip(gx, gy)):
        pi = gp[i] if i < len(gp) else 1
        pn = pnames[int(pi) - 1] if pnames and pi else "all"
        ok = False
        for b0, b1, s2, xbar, sxx, n, df in fits.get(pn, []):
            fit = b0 + b1 * x
            if abs(fit - y) > 1e-7 * max(1.0, abs(fit)):
                continue
            if glo and ghi and i < len(glo) and glo[i] is not None:
                h = sst.t.ppf(0.975, df) * math.sqrt(s2 * (1 / n + (x - xbar) ** 2 / sxx))
                if abs(glo[i] - (fit - h)) > 1e-7 * max(1.0, abs(fit)) or abs(ghi[i] - (fit + h)) > 1e-7 * max(1.0, abs(fit)):
                    continue
            ok = True
            break
        if not ok:
            return [f"flexplot's fitted line at x = {x:.6g} is not the OLS fit of any series in its panel"]
    return []


def _flex_summary(data, cats, d, tol) -> list[str]:
    """flexplot's categorical summary = median with the first and third quartiles (type 7) of each cell."""
    import numpy as np

    xs, ys = data.get("sx_x") or [], _vals(data.get("sx_y"))
    ser = data.get("sx_group") or ["all"] * len(xs)
    pan = data.get("sx_panel") or ["all"] * len(xs)
    cells = {}
    for c, s_, pn, y in zip(xs, ser, pan, ys):
        cells.setdefault((cats.index(str(c)) + 1, s_, pn), []).append(y)
    want = [(k[0], *(float(v) for v in np.quantile(np.asarray(v_), [0.5, 0.25, 0.75]))) for k, v_ in cells.items()]
    gx, gy, glo, ghi = (_vals(d.get(c)) for c in ("x", "y", "ymin", "ymax"))
    for x, y, lo, hi in zip(gx, gy, glo, ghi):
        if x is None or y is None:
            continue
        c = round(x)
        if not any(w[0] == c and all(abs(a - b) <= 1e-9 * max(1.0, abs(a)) for a, b in zip(w[1:], (y, lo, hi)))
                   for w in want):
            return [f"flexplot's summary in category {c} is not a cell's median and quartiles"]
    return []


# ---- preview tooltips (REQ-09): device position -> payload row, no recomputation -------------------------------------

def panel_frames(p: Payload, s: dict[str, Any], drawn: dict[str, Any], dpi: int) -> list[dict[str, Any]]:
    """Where each drawn panel lies in the preview image (pixels) and its data ranges. [] = not available."""
    w_in, h_in = st.inches(s)
    W, H = w_in * dpi, h_in * dpi
    vps = drawn.get("viewports") or []
    if isinstance(vps, dict):
        vps = [vps]
    out = []
    if drawn.get("engine") == "base":
        for v in vps:
            x, y, u = _vals(v.get("x")), _vals(v.get("y")), _vals(v.get("usr"))
            if len(x) != 2 or len(y) != 2 or len(u) != 4:
                return []
            out.append({"panel": str(v.get("name")), "px": (x[0] * W, x[1] * W), "py": ((1 - y[1]) * H, (1 - y[0]) * H),
                        "xr": (u[0], u[1]), "yr": (u[2], u[3]), "ylog": p.y_log})
        return out
    import re

    ranges = drawn.get("panel_ranges") or []
    if isinstance(ranges, dict):
        ranges = [ranges]
    lay = drawn.get("panel_layout") or {}
    pnames = _strs(drawn.get("panel_names"))
    order = sorted(zip(_vals(lay.get("PANEL")), _vals(lay.get("ROW")), _vals(lay.get("COL"))), key=lambda t: (t[1], t[2]))
    named = []
    for v in vps:
        m = re.search(r"\.(\d+)-(\d+)-(\d+)-(\d+)$", str(v.get("name", "")))
        if m:
            named.append((int(m.group(1)), int(m.group(2)), v))
    named.sort(key=lambda t: (t[0], t[1]))
    if not named or len(named) != len(order) or len(ranges) < len(order):
        return []
    for (panel_no, _, _), (_, _, v) in zip(order, named):
        r = ranges[int(panel_no) - 1]
        xr, yr = _vals(r.get("x")), _vals(r.get("y"))
        x0, x1, y0, y1 = (float(v.get(k)) for k in ("x0", "x1", "y0", "y1"))
        out.append({"panel": pnames[int(panel_no) - 1] if pnames else "all",
                    "px": (x0 * dpi, x1 * dpi), "py": ((h_in - y1) * dpi, (h_in - y0) * dpi),
                    "xr": tuple(xr), "yr": tuple(yr), "ylog": p.y_log})
    return out


def locate(p: Payload, frames: list[dict[str, Any]], px: float, py: float, radius: float = 10.0) -> dict | None:
    """The payload row drawn nearest to image pixel (px, py) — looked up in the payload table, never recomputed."""
    for f in frames:
        (a, b), (c, d) = f["px"], f["py"]
        if not (a <= px <= b and c <= py <= d):
            continue
        (xa, xb), (ya, yb) = f["xr"], f["yr"]

        def to_px(x, y):
            if f["ylog"]:
                if y is None or y <= 0:
                    return None
                y = math.log10(y)
            return a + (x - xa) / (xb - xa) * (b - a), d - (y - ya) / (yb - ya) * (d - c)
        best = None
        for ly in p.layers:
            n = ly.n()
            xcol = ly.rows.get("xd") or ly.rows.get("x")
            ycol = ly.rows.get("y") or ly.rows.get("med")
            if ly.kind == "rect":
                xcol = [None if u is None or v is None else (u + v) / 2 for u, v in
                        zip(ly.rows.get("xmin", []), ly.rows.get("xmax", []))]
            if not xcol or not ycol:
                continue
            pans = ly.rows.get("panel") or ["all"] * n
            for i in range(n):
                x, y = xcol[i], ycol[i]
                if x is None or y is None or str(pans[i] if pans[i] is not None else "all") not in (f["panel"], "all"):
                    continue
                q = to_px(x, y)
                if q is None:
                    continue
                dist = math.hypot(q[0] - px, q[1] - py)
                if dist <= radius and (best is None or dist < best[0]):
                    best = (dist, ly, i)
        if best is None:
            return None
        _, ly, i = best
        vals = {c: ly.rows[c][i] for c in ly.rows if c != "xd"}
        return {"layer": ly.id, "label": ly.label, "row": i + 1, "values": vals}
    return None


def manifest_json(obj: Any) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=True, default=str)
