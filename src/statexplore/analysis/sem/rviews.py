"""v1.7.0 workstream res (E): the five existing R views (export.code_views, B-06) for SEM results.

* complete       - the recorded script (data load + lavaan body): exact replay in a fresh `Rscript --vanilla` with the
                   pinned library, self-contained (no worker state).
* educational    - the edu.sem route (export/sem_edu.py: concise lavaan on the prepared data, EXACT_EQUIVALENT), else
                   the generic educational view of the exact script with the reason.
* visualization  - the exact script followed by base-R drawing of the path diagram of THAT fit: the same deterministic
                   layout as the publication diagram (viz.sem_diagram, coordinates written into the script) and the
                   numbers read from `sx_fit` of the same R run (lavaan::parameterEstimates), never from Python.
* sensitivity    - the exact scripts of the other fitted copies of the same model slot's compare copies, when the
                   project holds them (each its own recorded result); otherwise the reason.
* design         - not a research-design calculation (the reason, as for every observed result).
A failed / refused SEM result has no fit: every view gives its reason (no code is invented for a fit that did not
happen). No view installs packages or uses the network.
"""
from __future__ import annotations

import json
import re
from typing import Any

PLOT_MARKER = "# ---- StatExplore: SEM path diagram from the fitted object above"


def _r_names(contract: dict[str, Any]) -> dict[str, str]:
    return dict(((contract.get("binding") or {}).get("names") or {}).get("to_r") or {})


def drawing_code(contract: dict[str, Any], standardized: bool = False, group: int = 1) -> str:
    """Base-R drawing of the diagram from `sx_fit` (defined by the exact script above it)."""
    from ...viz import sem_diagram as D

    lay = D.layout(contract, group)
    to_r = _r_names(contract)
    disp = dict(((contract.get("binding") or {}).get("names") or {}).get("display") or {})
    col = "std.all" if standardized else "est"
    L = [PLOT_MARKER + (" (standardized) ----" if standardized else " (unstandardized) ----"),
         "# Layout: StatExplore's deterministic diagram layout (inches); numbers: parameterEstimates() of sx_fit.",
         "sx_num_run <- if (exists(\"sx_numerics\")) sx_numerics else identity      # small standard errors are kept",
         "sx_num_run(sx_pe2 <- lavaan::parameterEstimates(sx_fit, standardized = TRUE, remove.nonfree = FALSE))",
         "if (is.null(sx_pe2$group)) sx_pe2$group <- 1L",
         f"sx_pe2 <- sx_pe2[sx_pe2$group %in% c(0L, {int(group)}L), , drop = FALSE]",
         "sx_val <- function(lhs, op, rhs) { i <- which(sx_pe2$lhs == lhs & sx_pe2$op == op & sx_pe2$rhs == rhs)",
         f"  if (!length(i)) return(\"-\"); v <- sx_pe2[[\"{col}\"]][i[1]]",
         "  if (is.na(v)) return(\"-\")" + ("" if standardized else
                                                "; if (sx_pe2$se[i[1]] == 0) return(sprintf(\"%.2f (fixed)\", v))") +
         ("; sprintf(\"%.2f\", v) }" if standardized else "; sprintf(\"%.2f (%.2f)\", v, sx_pe2$se[i[1]]) }"),
         f"sx_W <- {lay.width + 1:.4f}; sx_H <- {lay.height + 1:.4f}",
         "png(\"sem_diagram.png\", width = sx_W, height = sx_H, units = \"in\", res = 150)",
         "par(mar = c(0, 0, 0, 0)); plot.new(); plot.window(c(-0.5, sx_W - 0.5), c(-0.5, sx_H - 0.5), asp = 1)",
         "sx_ell <- function(x, y, w, h) { t <- seq(0, 2 * pi, length.out = 200); "
         "polygon(x + w / 2 * cos(t), y + h / 2 * sin(t), col = \"white\") }",
         "sx_arc <- function(x0, y0, x1, y1, rad, both = TRUE) {",
         "  cx <- (x0 + x1) / 2 + rad * (y1 - y0); cy <- (y0 + y1) / 2 - rad * (x1 - x0)",
         "  t <- seq(0, 1, length.out = 60); x <- (1 - t)^2 * x0 + 2 * (1 - t) * t * cx + t^2 * x1",
         "  y <- (1 - t)^2 * y0 + 2 * (1 - t) * t * cy + t^2 * y1; lines(x, y, col = \"grey35\")",
         "  arrows(x[59], y[59], x[60], y[60], length = 0.06, col = \"grey35\")",
         "  if (both) arrows(x[2], y[2], x[1], y[1], length = 0.06, col = \"grey35\")",
         "  c((x0 + x1) / 2 + rad * (y1 - y0) / 2, (y0 + y1) / 2 - rad * (x1 - x0) / 2) }"]
    for e in lay.edges:
        a, b = lay.nodes[e.src], lay.nodes[e.dst]
        p = e.param
        val = f"sx_val({json.dumps(to_r.get(p['lhs'], p['lhs']))}, {json.dumps(p['op'])}, " \
              f"{json.dumps(to_r.get(p['rhs'], p['rhs']))})"
        if e.kind in ("loading", "regression"):
            if e.rad:
                L.append(f"sx_m <- sx_arc({a.x:.4f}, {a.y:.4f}, {b.x:.4f}, {b.y:.4f}, {e.rad}, both = FALSE)")
            else:
                L.append(f"arrows({a.x:.4f}, {a.y:.4f}, {b.x:.4f}, {b.y:.4f}, length = 0.08"
                         + (", lty = 2" if p.get("free") == 0 else "") + ")")
                L.append(f"sx_m <- c({a.x + 0.62 * (b.x - a.x):.4f}, {a.y + 0.62 * (b.y - a.y):.4f})")
        else:
            src, dst, _res = D.edge_ends(lay, e)
            rad = D.signed_rad(lay, e, src, dst)
            L.append(f"sx_m <- sx_arc({src[0]:.4f}, {src[1]:.4f}, {dst[0]:.4f}, {dst[1]:.4f}, {rad})")
        L.append(f"text(sx_m[1], sx_m[2], {val}, cex = 0.7)")
    for n in lay.nodes.values():
        if n.kind == "latent":
            L.append(f"sx_ell({n.x:.4f}, {n.y:.4f}, {n.w:.4f}, {n.h:.4f})")
        else:
            L.append(f"rect({n.x - n.w / 2:.4f}, {n.y - n.h / 2:.4f}, {n.x + n.w / 2:.4f}, {n.y + n.h / 2:.4f}, "
                     "col = \"white\")")
        L.append(f"text({n.x:.4f}, {n.y:.4f}, {json.dumps(disp.get(n.name, n.name))}, cex = 0.8"
                 + (", font = 2" if n.kind == "latent" else "") + ")")
        if n.residual:
            rx, ry = n.residual
            r = to_r.get(n.name, n.name)
            L.append(f"symbols({rx:.4f}, {ry:.4f}, circles = {D.RES_R}, inches = FALSE, add = TRUE, bg = \"white\")")
            L.append(f"text({rx:.4f}, {ry - D.RES_R - 0.12:.4f}, sx_val({json.dumps(r)}, \"~~\", {json.dumps(r)}), "
                     "cex = 0.65)")
    L += [f"title(main = {json.dumps(D.caption(contract, group, standardized))}, cex.main = 0.7, line = -1)",
          "invisible(dev.off())"]
    return "\n".join(L) + "\n"


DATA_LINE = re.compile(r'^sx_data_file <- "[^"\n]*"$', re.M)


SAVED_DATA_NAME = "data.csv"


def neutral_data_path(script: str) -> str:
    """v170/fix2 (review F-11): a SAVED copy of a view never carries the session's temporary data path (it holds the
    Windows user name): the data line becomes the portable export's locator for a neutral file name next to the
    script. The recorded SHA-256 input check that follows it is unchanged, so the saved script still stops on any
    file other than the data this result analysed (the in-app view itself keeps the exact, runnable path)."""
    from ...export.exporters import DATA_LOCATOR

    note = ("# The data file: put the data this result analysed next to this script as " + SAVED_DATA_NAME +
            " (or set sx_data_file);\n# the SHA-256 check below stops on any other file. Export > portable "
            "writes a runnable copy with its data.")
    return DATA_LINE.sub(lambda _m: note + "\n" + DATA_LOCATOR.format(name=SAVED_DATA_NAME), script or "", count=1)


def data_check(sha: str, what: str) -> str:
    """R lines (after the data file is located) that stop unless the data file has the recorded SHA-256."""
    return (f'sx_input_sha256 <- "{sha}"  # SHA-256 of {what}\n'
            "if (!identical(unname(tools::sha256sum(sx_data_file)), sx_input_sha256))\n"
            "  stop(\"The data file \", sx_data_file, \" is not the data this SEM result analysed (SHA-256 differs): \",\n"
            "       \"this run would not be a replay of the result.\", call. = FALSE)")


def with_data_check(script: str, sha: str | None) -> str:
    """The in-app exact script with the recorded input check inserted right after its data-file line (the replay
    itself is unchanged; on other data the script stops instead of silently fitting them)."""
    if not sha or not DATA_LINE.search(script or "") or "\nsx_input_sha256 <- " in script:
        return script                     # v170/integ: the recorded script carries its own check already
    return DATA_LINE.sub(lambda m: m.group(0) + "\n" + data_check(sha, "the analysed data file, recorded with the "
                                                                    "result"), script, count=1)


def stale_header(result: Any, project: Any) -> str:
    """R comment lines labelling a result that is not confirmed as the current fit ('' when it is)."""
    from . import report as RP

    lines = [x for x in RP.stale_banner(result, project) if x]
    if not lines:
        return ""
    return "".join(f"# {x.replace('**', '')}\n" for x in lines) + "#\n"


def views(result: Any, dataset: Any = None, project: Any = None) -> dict[str, Any]:
    """The five views; every available view of a result that is not confirmed current starts with the PREVIOUS
    RESULT (or 'currentness not checked') label, so a saved copy carries it too."""
    from ...export.code_views import View

    out = _views(result, dataset, project)
    head = stale_header(result, project) if (getattr(result, "values", None) or {}).get("sem", {}).get(
        "state") == "fitted" else ""
    if (getattr(result, "values", None) or {}).get("sem", {}).get("state") == "fitted":
        from . import report as RP

        ni = RP.not_interpretable(result.values["sem"])      # v170/integ (review B P1-1)
        if ni:
            head = f"# {RP.NOT_INTERPRETABLE}: {' '.join(ni)}\n# Values for diagnosis only.\n#\n" + head
    if head:
        out = {k: (View(head + v.text) if v.available else v) for k, v in out.items()}
    return out


def _views(result: Any, dataset: Any = None, project: Any = None) -> dict[str, Any]:
    from ...export.code_views import NO_INSTALL, View, design_view

    c = (getattr(result, "values", None) or {}).get("sem") or {}
    if c.get("state") != "fitted" or getattr(getattr(result, "status", None), "value", "") not in ("ok", "warning"):
        why = (f"this SEM result was not fitted (state {c.get('state')}): there is no fit to replay or teach from; the "
               "refusal / failure reason is in the result")
        return {"complete": View(result.script) if result.script else View(reason=why),
                "educational": View(reason=why), "visualization": View(reason=why),
                "sensitivity": View(reason=why), "design": design_view(result)}
    from ...export.edu_code import for_result

    sha = ((getattr(result, "values", None) or {}).get("analysis_provenance") or {}).get("input_sha256")
    script = with_data_check(result.script, sha)
    edu = for_result(result, project=project)
    if edu.status != "NOT_AVAILABLE" and edu.code:
        educational = View(edu.code)
    else:
        from ...gui.pages.eda import educational_from_script

        educational = View("# The concise lavaan route is not available for this result: " + (edu.reason or "") +
                           "\n" + educational_from_script(result.script, dataset))
    try:
        vis = View(visualization_text(c, script, NO_INSTALL))
    except Exception as e:  # noqa: BLE001 - a diagram that cannot be laid out is a reason, not a crash
        vis = View(reason=f"the path diagram cannot be drawn for this result ({e})")
    return {"complete": View(script) if script else View(reason="no script was recorded"),
            "educational": educational, "visualization": vis,
            "sensitivity": sensitivity_view(result, project), "design": design_view(result)}


def visualization_text(c: dict[str, Any], script: str, no_install: str) -> str:
    draw = drawing_code(c, standardized=False) + "\n" + drawing_code(c, standardized=True).replace(
        "sem_diagram.png", "sem_diagram_standardized.png")
    return ("# VISUALIZATION VIEW - the exact script of this SEM result (data load and the lavaan fit), then base-R "
            "drawing of\n# its path diagram from that fitted object (same R run).\n" + no_install + "\n"
            + script.rstrip("\n") + "\n\n" + draw)


def _one_line(text: Any) -> str:
    """A label for an R comment line: line breaks and other control characters become spaces."""
    return re.sub(r"[\x00-\x1f\x7f\u0085\u2028\u2029]+", " ", str(text or "")).strip()


def sensitivity_view(result: Any, project: Any = None):
    """Fitted compare copies: other SEM results in the project fitted on the same data identity whose slot is a copy
    of (or the slot of) this result's model slot are explicit alternative fits; their exact scripts, oldest first."""
    from ...export.code_views import NO_INSTALL, View

    c = result.values.get("sem") or {}
    if project is None:
        return View(reason="open the result from its project to see its explicit alternative fits")
    alts = [r for r in project.results if r.id != result.id and isinstance((r.values or {}).get("sem"), dict)
            and r.values["sem"].get("state") == "fitted"
            and r.values["sem"].get("data_identity") == c.get("data_identity")
            and r.values["sem"].get("model_hash") != c.get("model_hash")]
    if not alts:
        return View(reason="no alternative SEM fits on the same data are recorded: fit a compare copy of the model "
                           "(each copy is its own result); nothing is chosen or fitted here")
    parts = [f"# SENSITIVITY VIEW - explicit alternative SEM fits on the same data as result {result.id} (each its "
             "own recorded result, exact script, oldest first). Nothing here selects a 'best' model.",
             NO_INSTALL.rstrip("\n")]
    for r in alts:
        title = _one_line(r.title)                # review F-11: a name never becomes an R line
        parts += ["", f"# ==== {title} (result {r.id}, model {r.values['sem'].get('model_hash', '')[:12]}) ====",
                  r.script]
    return View("\n".join(parts) + "\n")
