"""The five R code views of B-06: exact reproducible, educational, visualization, sensitivity, research design.

Every view is either REAL code (the script that ran, or code built from it / from the same function that produced the
numbers shown) or an explicit reason why the view does not apply to this result. Nothing here invents code for a fit
that did not happen: a sensitivity script exists only when explicit alternative fits were recorded (Compare approaches,
the Likert sensitivity analysis), a visualization script only when the result's plots or plot data came from its own
fit. No view installs packages or touches the network: scripts stop with a message when a package is missing.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

VIEW_ORDER = ("complete", "educational", "visualization", "sensitivity", "design")
VIEW_LABELS = {
    "complete": "Exact reproducible script (exact; self-checking)",
    "educational": "Educational R code (short, readable; didactic, not an exact reproduction)",
    "visualization": "Visualization code (the plots of this fit)",
    "sensitivity": "Sensitivity code (explicit alternative fits)",
    "design": "Research design script (power / sample size)",
}
NO_INSTALL = ("# No package is installed or downloaded by this script: a missing package stops it with a message.\n")


@dataclass(frozen=True)
class View:
    text: str = ""
    reason: str = ""          # why the view is not available ("" = available)

    @property
    def available(self) -> bool:
        return bool(self.text) and not self.reason


def _package_guard(packages: list[str]) -> str:
    pk = [p for p in packages if p not in ("stats", "base", "utils", "graphics", "grDevices", "methods")]
    if not pk:
        return ""
    vec = ", ".join(f'"{p}"' for p in pk)
    return (f"for (sx_pkg in c({vec})) if (!requireNamespace(sx_pkg, quietly = TRUE))\n"
            "  stop(\"R package '\", sx_pkg, \"' is not installed; install it yourself (offline: install.packages('<file>.zip', "
            "repos = NULL)) and run again.\", call. = FALSE)\n")


PAYLOAD_MARKER = "# ---- StatExplore: standard plot data from the fitted object above"


def strip_plot_payload(script: str) -> str:
    """The analysis without the appended plot-data block (AUD11-08: the Educational view shows the analysis only; the
    block is appended last, so everything from its marker on is plot data)."""
    i = (script or "").find(PAYLOAD_MARKER)
    return script if i < 0 else script[:i].rstrip("\n") + "\n"


def visualization_view(result) -> View:
    """Plots drawn from the result's own fit: the exact script (which fits the model and computes the plot data in the
    same R run) followed by base-R drawing of exactly that plot data. Results without plot data or plots: a reason."""
    from ..analysis import plots as std

    pd_ = result.values.get("plot_data") if isinstance(result.values, dict) else None
    if isinstance(pd_, dict) and pd_.get("status") == "ok":
        draw = std.drawing_code(result)
        if draw:
            return View("# VISUALIZATION VIEW - the exact script of this result (data load, the fit, and the plot data "
                        "computed\n# from that fitted object in the same R run), then base-R drawing of exactly that "
                        "plot data.\n" + NO_INSTALL + "\n" + result.script.rstrip("\n") + "\n\n"
                        "# ---- StatExplore: standard plots from the fitted object above ----\n" + draw)
    if result.plots and result.script:
        return View("# VISUALIZATION VIEW - this result's plots are drawn by its exact script below: the lines that "
                    "build\n# and save the plot (ggplot2 / ggsave or png()) use the fitted model and data of the same "
                    "run.\n" + NO_INSTALL + "\n" + result.script)
    if isinstance(pd_, dict) and pd_.get("status") not in (None, "ok"):
        return View(reason=f"the standard plot data of this result is {pd_.get('status')}: {pd_.get('reason', '')}")
    return View(reason="this result has no plot drawn from its fit (no plot data was computed when it was fitted; "
                       "results fitted before Alpha.3 have none, and nothing is refitted to make one)")


def sensitivity_view(result, project=None) -> View:
    """Explicit alternative fits recorded for this result: the Likert sensitivity analysis itself, or the fits of a
    Compare approaches run whose source is this result (each fit's exact script, in roster order)."""
    if result.kind == "likert_sensitivity":
        return View("# SENSITIVITY VIEW - the Likert sensitivity analysis fits every alternative treatment explicitly; "
                    "this is its exact script.\n" + NO_INSTALL + "\n" + result.script)
    if result.kind == "approach_comparison":
        return _comparison_scripts(result, project)
    if project is not None:
        runs = [r for r in project.results if r.kind == "approach_comparison"
                and (r.values.get("comparison") or {}).get("source_result") == result.id]
        views = [v for v in (_comparison_scripts(r, project) for r in runs) if v.available]
        if views:                          # every recorded comparison of this result, oldest first (AUD9-06)
            return View("\n\n".join(v.text for v in views))
    return View(reason="no alternative fits were recorded for this result: use Compare approaches to fit explicit "
                       "alternatives (they are kept as their own results); no alternative is chosen or fitted here")


def _comparison_scripts(cmp, project) -> View:
    roster = (cmp.values.get("comparison") or {}).get("roster") or []
    by_id = {r.id: r for r in (project.results if project is not None else [])}
    parts = [f"# SENSITIVITY VIEW - the explicit fits of comparison {cmp.id} (each fit's exact script, in roster order).",
             "# Each fit is its own recorded result; nothing here selects a 'best' approach.", NO_INSTALL.rstrip("\n")]
    missing = []
    for row in roster:
        rid = row.get("result_id")
        r = by_id.get(rid)
        if r is None:
            missing.append(str(rid))
            continue
        parts += ["", f"# ==== {row.get('label', r.title)} (result {r.id}, {row.get('sample', '')}) ====", r.script]
    if not roster or len(missing) == len(roster):
        return View(reason="the fits of this comparison are not in the project (deleted or from another project)")
    if missing:
        parts.append(f"# not available in this project: results {', '.join(missing)}")
    return View("\n".join(parts) + "\n")


def design_view(result=None, design: dict[str, Any] | None = None) -> View:
    if design is not None:
        return View(design["r_code"])
    return View(reason="this is not a research-design calculation; power and sample size are planned on the Research "
                       "Design page (its script is shown there), never computed from an observed result")


def design_curve_code(design: dict[str, Any]) -> str:
    """The power curve of a Research Design calculation drawn from the SAME power_at() function as the scalar
    results, at the n values the page plotted."""
    ns = [int(n) for n, _p in design.get("curve") or []]
    if not ns:
        return ""
    return (design["r_code"].rstrip("\n") + "\n\n# ---- power curve: the same power_at() at the plotted sizes ----\n"
            f"ns <- c({', '.join(str(n) for n in ns)})\n"
            "pw <- vapply(ns, function(n) power_at(n), 0)\n"
            "plot(ns, pw, type = \"l\", ylim = c(0, 1), xlab = \"n (analysable)\", ylab = \"power\")\n"
            "abline(h = target, lty = 2)\n"
            "print(data.frame(n = ns, power = pw))\n")


def result_views(result, dataset=None, project=None, educational: str | None = None) -> dict[str, View]:
    from ..gui.pages.eda import educational_from_script

    if result.kind == "sem":                   # v1.7.0 (workstream res): the five views of a SEM result
        from ..analysis.sem.rviews import views as sem_views

        return sem_views(result, dataset, project)
    if result.kind == "meta_analysis":         # v1.8.0: self-contained code with the fields selected for export
        from ..analysis.meta.rviews import views as meta_views

        return meta_views(result, project)
    if result.kind == "approach_comparison":   # AUD9-05: no R code of its own; the fits' scripts are the sensitivity view
        why = ("a comparison runs no R code of its own: each approach is a separate result with its own exact script "
               "(see the Sensitivity view, or open each fit)")
        return {"complete": View(reason=why), "educational": View(reason=why), "visualization": View(reason=why),
                "sensitivity": sensitivity_view(result, project), "design": design_view(result)}
    edu = educational or educational_from_script(strip_plot_payload(result.script), dataset)
    return {
        "complete": View(result.script) if result.script else View(reason="no script was recorded for this result"),
        "educational": View(edu) if edu else View(reason="no script was recorded for this result"),
        "visualization": visualization_view(result),
        "sensitivity": sensitivity_view(result, project),
        "design": design_view(result),
    }


def design_views(design: dict[str, Any]) -> dict[str, View]:
    curve = design_curve_code(design)
    return {
        "complete": View(reason="a research-design calculation fits no data: there is no fitted result to replay; the "
                                "Research design script reproduces the calculation and its integer rounding"),
        "educational": View(reason="the research-design script is already plain base R written for reading"),
        "visualization": View(curve) if curve else View(reason="no power curve was computed"),
        "sensitivity": View(reason="vary the assumptions on the Research Design page; each calculation has its own "
                                   "script"),
        "design": View(design["r_code"]),
    }
