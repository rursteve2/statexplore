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


def script(p: Payload, s: dict[str, Any], engine: str, csv_path: str, out_path: str, fmt: str = "png",
           dpi: int | None = None, standalone: bool = False) -> str:
    """The complete drawing script. It assigns `sx_result` (drawn coordinates) for the worker; standalone it just
    draws the file."""
    if fmt not in FORMATS:
        raise ValueError(f"unsupported format {fmt!r}")
    dpi = int(dpi or s["dpi"])
    head = [
        "# StatExplore Visualization Studio — renderer replay (draws the stored payload; fits nothing)",
        f"# payload {p.payload_id}",
        f"# presentation {st.presentation_id(s, engine)}  engine {engine}  format {fmt}  dpi {dpi}",
        "invisible(local({" if standalone else "sx_result <- local({",
        f"sx_t <- utils::read.csv({r_str(csv_path)}, stringsAsFactors = FALSE, na.strings = \"\", "
        "fileEncoding = \"UTF-8\", colClasses = c(layer = \"character\", kind = \"character\", role = \"character\", "
        "series = \"character\", panel = \"character\", label = \"character\"))",
        "for (sx_c in c(\"x\", \"xd\", \"y\", \"lo\", \"hi\", \"q1\", \"med\", \"q3\", \"wlo\", \"whi\", \"xmin\", \"xmax\"))"
        " sx_t[[sx_c]] <- as.numeric(sx_t[[sx_c]])",
        "sx_t$series[is.na(sx_t$series)] <- \"all\"; sx_t$panel[is.na(sx_t$panel)] <- \"all\"",
        "sx_t$xd <- ifelse(is.na(sx_t$xd), sx_t$x, sx_t$xd)",
    ]
    body = {"ggplot2": _ggplot, "base": _base, "flexplot": _flexplot}[engine](p, s, r_str(out_path), fmt, dpi)
    return "\n".join(head + body + ["}))" if standalone else "})", ""])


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


def _ggplot(p: Payload, s: dict[str, Any], out: str, fmt: str, dpi: int) -> list[str]:
    L = ["sx_p <- ggplot2::ggplot()", "sx_ids <- character()"]
    k = max(1, len(p.series_order))
    for ly in p.layers:
        if ly.role == "raw" and not s["show_raw"]:
            continue
        if ly.kind in ("ribbon", "pointrange") and not s["show_intervals"] and ly.kind == "ribbon":
            continue
        d = f"sx_t[sx_t$layer == {r_str(ly.id)}, , drop = FALSE]"
        L.append(f"sx_d <- {d}")
        per_unit = ly.id in _PER_UNIT
        if ly.kind == "point":
            L.append("sx_p <- sx_p + ggplot2::geom_point(data = sx_d, ggplot2::aes(x = xd, y = y, colour = series, "
                     f"shape = series), size = {s['point_size']!r}, alpha = {s['point_alpha']!r})")
        elif ly.kind == "line":
            if per_unit:
                L.append("sx_p <- sx_p + ggplot2::geom_line(data = sx_d, ggplot2::aes(x = xd, y = y, group = series), "
                         f"colour = \"grey65\", linewidth = {s['line_width'] * 0.5!r}, alpha = 0.7)")
            else:
                L.append("sx_p <- sx_p + ggplot2::geom_line(data = sx_d, ggplot2::aes(x = xd, y = y, colour = series, "
                         f"linetype = series, group = series), linewidth = {s['line_width']!r})")
        elif ly.kind == "ribbon":
            L.append("sx_p <- sx_p + ggplot2::geom_ribbon(data = sx_d, ggplot2::aes(x = x, ymin = lo, ymax = hi, "
                     f"fill = series, group = series), alpha = {s['ribbon_alpha']!r}, colour = NA)")
        elif ly.kind == "pointrange":
            if s["show_intervals"]:
                L.append("sx_p <- sx_p + ggplot2::geom_errorbar(data = sx_d[!is.na(sx_d$lo) & !is.na(sx_d$hi), , "
                         "drop = FALSE], ggplot2::aes(x = xd, ymin = lo, ymax = hi, colour = series), width = "
                         f"{0.15 / k!r}, linewidth = {s['line_width'] * 0.7!r})")
            L.append("sx_p <- sx_p + ggplot2::geom_point(data = sx_d, ggplot2::aes(x = xd, y = y, colour = series, "
                     f"shape = series), size = {s['point_size'] * 1.7!r})")
        elif ly.kind == "rect":
            L.append("sx_p <- sx_p + ggplot2::geom_rect(data = sx_d, ggplot2::aes(xmin = xmin, xmax = xmax, ymin = 0, "
                     "ymax = y, fill = series), colour = \"white\", alpha = "
                     f"{0.85 if k == 1 else 0.45!r}, linewidth = 0.2)")
        elif ly.kind == "box":
            L.append("sx_p <- sx_p + ggplot2::geom_boxplot(data = sx_d, stat = \"identity\", ggplot2::aes(x = xd, "
                     "lower = q1, middle = med, upper = q3, ymin = wlo, ymax = whi, fill = series, "
                     f"group = interaction(xd, series, panel)), width = {0.5 / k!r}, alpha = 0.35)")
        elif ly.kind == "bar":
            L.append("sx_p <- sx_p + ggplot2::geom_rect(data = sx_d, ggplot2::aes(xmin = xd - "
                     f"{0.3 / k!r}, xmax = xd + {0.3 / k!r}, ymin = 0, ymax = y, fill = series), alpha = 0.85)")
        elif ly.kind == "hline":
            L.append("sx_p <- sx_p + ggplot2::geom_hline(data = sx_d, ggplot2::aes(yintercept = y), linetype = 2, "
                     "colour = \"grey30\")")
        elif ly.kind == "identity":
            L.append("sx_p <- sx_p + ggplot2::geom_abline(intercept = 0, slope = 1, linetype = 2, colour = \"grey30\")")
        L.append(f"sx_ids <- c(sx_ids, {r_str(ly.id)})")
    L += _scales(p, s)
    if p.x_categories is not None:
        L.append(f"sx_p <- sx_p + ggplot2::scale_x_continuous(breaks = seq_len({len(p.x_categories)}), labels = "
                 f"{_vec(p.x_categories)})")
    if p.y_log:
        L.append("sx_p <- sx_p + ggplot2::scale_y_log10()")
    if p.panels:
        L.append(f"sx_t$panel <- factor(sx_t$panel, levels = {_vec(p.panels)})")
        L.append(f"sx_p <- sx_p + ggplot2::facet_wrap(ggplot2::vars(factor(panel, levels = {_vec(p.panels)})))")
    lab = _labels(p, s)
    L.append(f"sx_p <- sx_p + ggplot2::labs(title = {r_str(lab['title'])}, subtitle = {_opt(lab['subtitle'])}, "
             f"caption = {_opt(lab['caption'])}, x = {r_str(lab['x'])}, y = {r_str(lab['y'])})")
    L += _theme(s)
    if s["xlim"] or s["ylim"]:
        L.append(f"sx_p <- sx_p + ggplot2::coord_cartesian(xlim = {_lim(s['xlim'])}, ylim = {_lim(s['ylim'])})")
    L += [_device_open(fmt, out, s, dpi), "print(sx_p)", "invisible(grDevices::dev.off())",
          "sx_b <- ggplot2::ggplot_build(sx_p)",
          "sx_keep <- c(\"x\", \"y\", \"ymin\", \"ymax\", \"xmin\", \"xmax\", \"lower\", \"middle\", \"upper\", \"yintercept\","
          " \"PANEL\", \"group\")",
          "list(engine = \"ggplot2\", ids = sx_ids, layers = lapply(sx_b$data, function(sx_l) { "
          "sx_l <- as.data.frame(sx_l)[, intersect(names(sx_l), sx_keep), drop = FALSE]; "
          "lapply(sx_l, function(v) if (is.factor(v)) as.character(v) else v) }), "
          "versions = list(ggplot2 = as.character(utils::packageVersion(\"ggplot2\")), R = R.version.string))"]
    return L


def _opt(v: str) -> str:
    return r_str(v) if v else "NULL"


def _lim(v: Any) -> str:
    return "NULL" if not v else f"c({v[0]!r}, {v[1]!r})"


# ---- Base R --------------------------------------------------------------------------------------------------------------------

def _base(p: Payload, s: dict[str, Any], out: str, fmt: str, dpi: int) -> list[str]:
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
        "sx_rec <- list()",
        "sx_note <- function(id, ...) sx_rec[[length(sx_rec) + 1]] <<- c(list(layer = id), list(...))",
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
        L.append(f"sx_d <- sx_t[sx_t$layer == {r_str(ly.id)} & sx_t$panel %in% c(sx_pn, \"all\"), , drop = FALSE]")
        per_unit = ly.id in _PER_UNIT
        if ly.kind == "point":
            L.append("for (sx_s in unique(sx_d$series)) { sx_q <- sx_d[sx_d$series == sx_s, ]; "
                     f"graphics::points(sx_q$xd, sx_q$y, pch = sx_pch[[sx_s]], cex = {s['point_size'] / 1.8!r}, "
                     f"col = grDevices::adjustcolor(sx_cols[[sx_s]], {s['point_alpha']!r})); "
                     f"sx_note({r_str(ly.id)}, x = sx_q$xd, y = sx_q$y) }}")
        elif ly.kind == "line":
            colr = "\"grey65\"" if per_unit else "sx_cols[[sx_s]]"
            lt = "1" if per_unit else "sx_lty[[sx_s]]"
            L.append("for (sx_s in unique(sx_d$series)) { sx_q <- sx_d[sx_d$series == sx_s, ]; "
                     f"graphics::lines(sx_q$xd, sx_q$y, col = {colr}, lty = {lt}, lwd = {s['line_width'] * 1.6!r}); "
                     f"sx_note({r_str(ly.id)}, x = sx_q$xd, y = sx_q$y) }}")
        elif ly.kind == "ribbon":
            L.append("for (sx_s in unique(sx_d$series)) { sx_q <- sx_d[sx_d$series == sx_s & !is.na(sx_d$lo), ]; "
                     "if (nrow(sx_q)) { graphics::polygon(c(sx_q$x, rev(sx_q$x)), c(sx_q$lo, rev(sx_q$hi)), "
                     f"col = grDevices::adjustcolor(sx_cols[[sx_s]], {s['ribbon_alpha']!r}), border = NA) }}; "
                     f"sx_note({r_str(ly.id)}, x = sx_q$x, ymin = sx_q$lo, ymax = sx_q$hi) }}")
        elif ly.kind == "pointrange":
            if s["show_intervals"]:
                L.append("sx_q <- sx_d[!is.na(sx_d$lo) & !is.na(sx_d$hi), ]; if (nrow(sx_q)) { "
                         "graphics::arrows(sx_q$xd, sx_q$lo, sx_q$xd, sx_q$hi, angle = 90, code = 3, length = 0.04, "
                         "col = sx_cols[sx_q$series]); "
                         f"sx_note({r_str(ly.id)}, xi = sx_q$xd, ymin = sx_q$lo, ymax = sx_q$hi) }}")
            L.append("graphics::points(sx_d$xd, sx_d$y, pch = sx_pch[sx_d$series], col = sx_cols[sx_d$series], "
                     f"cex = {s['point_size'] / 1.2!r}); sx_note({r_str(ly.id)}, x = sx_d$xd, y = sx_d$y)")
        elif ly.kind == "rect":
            a = 0.85 if k == 1 else 0.45
            L.append("graphics::rect(sx_d$xmin, 0, sx_d$xmax, sx_d$y, col = grDevices::adjustcolor(sx_cols[sx_d$series], "
                     f"{a!r}), border = \"white\"); sx_note({r_str(ly.id)}, xmin = sx_d$xmin, xmax = sx_d$xmax, "
                     "y = sx_d$y)")
        elif ly.kind == "box":
            w = 0.25 / k
            L.append(f"graphics::rect(sx_d$xd - {w!r}, sx_d$q1, sx_d$xd + {w!r}, sx_d$q3, "
                     "col = grDevices::adjustcolor(sx_cols[sx_d$series], 0.35)); "
                     f"graphics::segments(sx_d$xd - {w!r}, sx_d$med, sx_d$xd + {w!r}, sx_d$med, lwd = 2); "
                     "graphics::segments(sx_d$xd, sx_d$q3, sx_d$xd, sx_d$whi); "
                     "graphics::segments(sx_d$xd, sx_d$q1, sx_d$xd, sx_d$wlo); "
                     f"sx_note({r_str(ly.id)}, x = sx_d$xd, lower = sx_d$q1, middle = sx_d$med, upper = sx_d$q3, "
                     "ymin = sx_d$wlo, ymax = sx_d$whi)")
        elif ly.kind == "bar":
            w = 0.3 / k
            L.append(f"graphics::rect(sx_d$xd - {w!r}, 0, sx_d$xd + {w!r}, sx_d$y, "
                     "col = grDevices::adjustcolor(sx_cols[sx_d$series], 0.85), border = NA); "
                     f"sx_note({r_str(ly.id)}, x = sx_d$xd, y = sx_d$y)")
        elif ly.kind == "hline":
            L.append(f"graphics::abline(h = sx_d$y, lty = 2, col = \"grey30\"); sx_note({r_str(ly.id)}, "
                     "yintercept = sx_d$y)")
        elif ly.kind == "identity":
            L.append(f"graphics::abline(0, 1, lty = 2, col = \"grey30\"); sx_note({r_str(ly.id)})")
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
          "list(engine = \"base\", ids = sx_ids, recorded = sx_rec, versions = list(R = R.version.string))"]
    return L


# ---- flexplot (raw exploratory; its own summaries / fit) ------------------------------------------------------------------

def _flexplot(p: Payload, s: dict[str, Any], out: str, fmt: str, dpi: int) -> list[str]:
    fx = p.flexplot or {}
    data = fx.get("data") or {}
    cols = []
    for name, vals in data.items():
        if vals and isinstance(vals[0], str):
            cols.append(f"{name} = factor({_vec([str(v) for v in vals])}, levels = "
                        f"{_vec(list(dict.fromkeys(str(v) for v in vals)))})")
        else:
            cols.append(f"{name} = c(" + ", ".join(_cell(v) or "NA" for v in vals) + ")")
    lab = _labels(p, s)
    method = f", method = {r_str(fx['method'])}" if fx.get("method") else ""
    return [
        "if (!requireNamespace(\"flexplot\", quietly = TRUE)) stop(\"The flexplot package is not installed.\")",
        "sx_fd <- data.frame(" + ", ".join(cols) + ")",
        f"sx_p <- flexplot::flexplot({fx['formula']}, data = sx_fd{method})",
        f"sx_p <- sx_p + ggplot2::labs(title = {r_str(lab['title'])}, x = {r_str(lab['x'])}, y = {r_str(lab['y'])})",
        _device_open(fmt, out, s, dpi), "print(sx_p)", "invisible(grDevices::dev.off())",
        "sx_b <- ggplot2::ggplot_build(sx_p)",
        "list(engine = \"flexplot\", ids = character(), n_layers = length(sx_b$data), versions = list(flexplot = "
        "as.character(utils::packageVersion(\"flexplot\")), ggplot2 = as.character(utils::packageVersion(\"ggplot2\")),"
        " R = R.version.string))",
    ]


# ---- running + verification -------------------------------------------------------------------------------------------------

def write_inputs(p: Payload, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "plot_data.csv"
    path.write_text(table_csv(p), encoding="utf-8")
    return path


def render(worker, p: Payload, s: dict[str, Any], engine: str, folder: Path, fmt: str = "png",
           dpi: int | None = None, name: str = "figure", timeout: float = 180.0) -> dict[str, Any]:
    """Draw `p` into folder/<name>.<fmt> with the R worker. Returns the drawn layer data, versions and paths."""
    from . import engines

    csv_path = write_inputs(p, folder)
    out = folder / f"{name}.{fmt}"
    if out.exists():
        out.unlink()                                  # never show a stale file from an earlier render
    code = script(p, s, engine, csv_path.as_posix(), out.as_posix(), fmt, dpi)
    resp = worker.run(code, packages=engines.PACKAGES[engine], timeout=timeout)
    res = resp.result if isinstance(resp.result, dict) else {}
    if not out.is_file():
        raise RuntimeError("the renderer produced no file")
    return {"file": out, "script": code, "drawn": res, "warnings": list(resp.warnings or []),
            "versions": dict(resp.versions or {}, **(res.get("versions") or {}))}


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


def verify_layers(p: Payload, s: dict[str, Any], drawn: dict[str, Any], tol: float = 1e-9) -> list[str]:
    """Compare the coordinates the renderer actually drew with the payload (D-14). [] = every scientific coordinate
    matches. Display-only jitter / dodge (`xd`) is compared to the payload's own display column."""
    eng = drawn.get("engine")
    if eng == "flexplot":
        return []                                    # flexplot's own summaries: not an exact-payload route
    bad: list[str] = []
    want: dict[str, dict[str, list]] = {}
    for ly in p.layers:
        rows = ly.rows
        cmp: dict[str, list] = {}
        xd = rows.get("xd") or rows.get("x") or []
        if ly.kind in ("point", "line"):
            cmp = {"x": xd, "y": rows.get("y", [])}
        elif ly.kind == "ribbon":
            cmp = {"x": rows.get("x", []), "ymin": rows.get("lo", []), "ymax": rows.get("hi", [])}
        elif ly.kind == "pointrange":
            cmp = {"x": xd, "y": rows.get("y", [])}
        elif ly.kind == "rect":
            cmp = {"xmin": rows.get("xmin", []), "xmax": rows.get("xmax", []), "y": rows.get("y", [])}
        elif ly.kind == "box":
            cmp = {"x": xd, "lower": rows["q1"], "middle": rows["med"], "upper": rows["q3"], "ymin": rows["wlo"],
                   "ymax": rows["whi"]}
        elif ly.kind == "bar":
            cmp = {"x": xd, "y": rows.get("y", [])}
        elif ly.kind == "hline":
            cmp = {"yintercept": rows.get("y", [])}
        want[ly.id] = cmp
    got: dict[str, dict[str, list]] = {}
    if eng == "ggplot2":
        ids = drawn.get("ids") or []
        layers = drawn.get("layers") or []
        li = 0
        for lid in ids if isinstance(ids, list) else [ids]:
            kind = next(ly.kind for ly in p.layers if ly.id == lid)
            n_geoms = 2 if kind == "pointrange" and s["show_intervals"] else 1
            for j in range(n_geoms):
                d = layers[li] if li < len(layers) else {}
                li += 1
                g = {k: _vals(v) for k, v in d.items() if k not in ("PANEL", "group")}
                if p.y_log:
                    for c in ("y", "ymin", "ymax", "lower", "middle", "upper", "yintercept"):
                        if c in g:
                            g[c] = [10 ** v if v is not None else None for v in g[c]]
                if kind == "rect" or kind == "bar":
                    g = {"xmin": g.get("xmin", []), "xmax": g.get("xmax", []), "y": g.get("ymax", []),
                         **({"x": [(a + b) / 2 if None not in (a, b) else None for a, b in
                                   zip(g.get("xmin", []), g.get("xmax", []))]} if kind == "bar" else {})}
                if kind == "pointrange" and n_geoms == 2 and j == 0:
                    got.setdefault(lid + "#interval", g)
                else:
                    got.setdefault(lid, {}).update(g)
    elif eng == "base":
        rec = drawn.get("recorded") or []
        for r in rec if isinstance(rec, list) else [rec]:
            lid = r.get("layer")
            for k, v in r.items():
                if k == "layer":
                    continue
                got.setdefault(lid, {}).setdefault(k, []).extend(_vals(v))
    else:
        return [f"unknown engine in the drawn record: {eng!r}"]
    for ly in p.layers:
        if ly.role == "raw" and not s["show_raw"] or ly.kind == "ribbon" and not s["show_intervals"]:
            continue
        if ly.kind == "identity":
            continue
        g = got.get(ly.id)
        if g is None:
            bad.append(f"{ly.id}: not drawn")
            continue
        for col, w in want[ly.id].items():
            gv = g.get(col)
            if gv is None:
                continue
            if not _same_multiset(w, gv, tol):
                bad.append(f"{ly.id}: drawn {col} differs from the payload")
        if ly.kind == "pointrange" and s["show_intervals"]:
            gi = got.get(ly.id + "#interval") if eng == "ggplot2" else g
            keep = [i for i, (a, b) in enumerate(zip(ly.rows.get("lo", []), ly.rows.get("hi", [])))
                    if a is not None and b is not None]
            for col, src in (("ymin", "lo"), ("ymax", "hi")):
                w = [ly.rows[src][i] for i in keep]
                if gi is None or not _same_multiset(w, gi.get(col, []), tol):
                    bad.append(f"{ly.id}: drawn interval {col} differs from the payload")
    return bad


def _same_multiset(a: list, b: list, tol: float) -> bool:
    fa = sorted(x for x in (_vals(a)) if x is not None)
    fb = sorted(x for x in (_vals(b)) if x is not None)
    if len(fa) != len(fb):
        return False
    return all(abs(x - y) <= tol * max(1.0, abs(x)) for x, y in zip(fa, fb))


def manifest_json(obj: Any) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=True, default=str)
