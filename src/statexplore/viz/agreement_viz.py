"""Agreement visualizations (v1.6.0 workstream C): Bland-Altman plot, ICC interval display and the pairwise agreement
display, as typed `viz.payload.Payload`s built ONLY from the numbers an agreement result stored (result.values
["agreement"] / its tables): nothing is recomputed or refitted. Panel types are registered for the Visualization
Studio adapters (hook VIZ_ADAPTERS); `payloads(result)` gives the ready payloads, and `heat_cells` gives the shaded
cells of the confusion / pairwise agreement matrices (heat-map table in the Agreement workspace).
"""
from __future__ import annotations

from typing import Any

from .payload import Layer, Payload, _nums


def _f(v: Any) -> float | None:
    out = _nums([v])[0]
    return out


def _fit_ba(p: Payload, pn: dict[str, Any]) -> None:
    x, y = _nums(pn["x"]), _nums(pn["y"])
    p.layers.append(Layer("pairs", "point", "raw", "one point per subject: pair mean vs difference", {"x": x, "xd": x, "y": y},
                          len(x), len(x)))
    for lid, lab, v in (("bias", "bias (mean difference)", pn["bias"]), ("lower", "lower limit of agreement", pn["lower"]),
                        ("upper", "upper limit of agreement", pn["upper"])):
        p.layers.append(Layer(lid, "hline", "summary", lab, {"y": [_f(v)]}))
    for lid, lab, ci in (("bias_ci", "CI of the bias", pn.get("bias_ci")), ("lower_ci", "CI of the lower limit",
                                                                            pn.get("lower_ci")),
                         ("upper_ci", "CI of the upper limit", pn.get("upper_ci"))):
        if ci and all(_f(c) is not None for c in ci):
            p.layers.append(Layer(lid, "hline", "reference", lab, {"y": [_f(ci[0]), _f(ci[1])]}))
    reg = pn.get("regression")
    if reg:
        xs = sorted(v for v in x if v is not None)
        lo, hi = xs[0], xs[-1]
        b0, b1 = reg["b"]
        c0, c1 = reg["c"]
        k = reg["k"]
        grid = [lo + (hi - lo) * i / 20 for i in range(21)]
        for lid, sign, lab in (("reg_bias", 0, "regression bias(m)"), ("reg_lower", -1, "regression lower limit(m)"),
                               ("reg_upper", 1, "regression upper limit(m)")):
            p.layers.append(Layer(lid, "line", "model", lab,
                                  {"x": grid, "y": [b0 + b1 * m + sign * k * (c0 + c1 * m) for m in grid]}))
    p.xlab, p.ylab = pn.get("xlab", "pair mean (A + B) / 2"), pn.get("ylab", "difference B - A")


def _fit_icc_forms(p: Payload, pn: dict[str, Any]) -> None:
    labels = [str(v) for v in pn["labels"]]
    xs = [i + 1.0 for i in range(len(labels))]
    p.x_categories = labels
    p.layers.append(Layer("forms", "pointrange", "model", "ICC estimate with its interval (method per form)",
                          {"x": xs, "xd": xs, "y": _nums(pn["y"]), "lo": _nums(pn["lo"]), "hi": _nums(pn["hi"])}))
    p.layers.append(Layer("zero", "hline", "reference", "ICC = 0", {"y": [0.0]}))
    p.ylab = "intraclass correlation"


def _fit_pairwise(p: Payload, pn: dict[str, Any]) -> None:
    labels = [str(v) for v in pn["labels"]]
    xs = [i + 1.0 for i in range(len(labels))]
    p.x_categories = labels
    p.layers.append(Layer("kappa", "bar", "summary", "Cohen's kappa per rater pair (pairwise available subjects)",
                          {"x": xs, "xd": xs, "y": _nums(pn["y"])}))
    p.ylab = "kappa"


ADAPTERS = {"agreement_ba": _fit_ba, "agreement_icc_forms": _fit_icc_forms, "agreement_pairwise": _fit_pairwise}

_SHORT = (("one-way random, absolute agreement, single", "ICC(1)"), ("one-way random, absolute agreement, average", "ICC(k)"),
          ("absolute agreement, single measure", "ICC(A,1)"), ("absolute agreement, average measure", "ICC(A,k)"),
          ("consistency, single measure", "ICC(C,1)"), ("consistency, average measure", "ICC(C,k)"))


def _short(form: str) -> str:
    uni = " random" if "random raters" in form else " fixed" if "fixed raters" in form else ""
    for key, s in _SHORT:
        if key in form:
            return s + uni
    return form[:24]


def _cols(x: Any) -> dict[str, list[Any]] | None:
    """A stored R data frame: jsonlite writes rows (list of objects); accept columns too."""
    if isinstance(x, dict):
        return x
    if isinstance(x, list) and x and all(isinstance(r, dict) for r in x):
        keys = list(x[0])
        return {k: [r.get(k) for r in x] for k in keys}
    return None


def panels(result) -> list[dict[str, Any]]:
    """Plot-ready panels of an agreement result (every coordinate a stored value)."""
    ag = result.values.get("agreement") or (result.values.get("supplement") or {}).get("agreement")
    if not isinstance(ag, dict) or result.status.value not in ("ok", "warning"):
        return []
    route = str(ag.get("route", ""))
    out: list[dict[str, Any]] = []
    if route.startswith("A07") and isinstance(ag.get("mean"), list):
        reg = ag.get("regression_loa")
        out.append({"id": "bland_altman", "type": "agreement_ba", "title": "Bland-Altman plot",
                    "x": ag["mean"], "y": ag["difference"], "bias": ag["bias"], "lower": ag["lower"], "upper": ag["upper"],
                    "bias_ci": ag.get("bias_ci"), "lower_ci": ag.get("lower_ci"), "upper_ci": ag.get("upper_ci"),
                    "regression": ({"b": reg["b"], "c": reg["c"], "k": float(ag["z"]) * (3.141592653589793 / 2) ** 0.5}
                                   if isinstance(reg, dict) else None),
                    "ylab": ("log(B) - log(A)" if ag.get("scale") == "log_ratio" else f"difference {ag.get('direction', 'B - A')}"),
                    "scale": "log scale (natural log ratio)" if ag.get("scale") == "log_ratio" else "measurement units",
                    "interval": f"limits = bias +/- {float(ag['z']):.4g} SD; CI of the bias (t) and of each limit "
                                f"({ag.get('loa_method')}) drawn as dashed pairs"})
    forms = _cols(ag.get("all_forms"))
    if route.startswith(("A05", "A06.test_retest")) and forms and forms.get("form"):
        out.append({"id": "icc_forms", "type": "agreement_icc_forms", "title": "ICC forms with their intervals",
                    "labels": [_short(f) for f in forms["form"]], "y": forms["estimate"], "lo": forms["ci_low"],
                    "hi": forms["ci_high"], "scale": "intraclass correlation",
                    "interval": "exact F (one-way / consistency) or approximate (absolute agreement), McGraw & Wong 1996"})
    pw = _cols(ag.get("pairwise"))
    if pw and pw.get("kappa"):
        out.append({"id": "pairwise", "type": "agreement_pairwise", "title": "Pairwise agreement (kappa per rater pair)",
                    "labels": [f"{a} - {b}" for a, b in zip(pw["rater_1"], pw["rater_2"])], "y": pw["kappa"],
                    "scale": "Cohen's kappa", "interval": "none"})
    return out


def payloads(result) -> list[Payload]:
    out = []
    for pn in panels(result):
        p = Payload(plot_type=f"fitted_{pn['type']}", mode="fitted", title=pn["title"],
                    source={"kind": "result", "result_id": result.id, "result_kind": result.kind, "panel": pn["id"]},
                    spec={"panel": pn["id"], "result_id": result.id}, layers=[], scale=pn.get("scale", ""),
                    interval=pn.get("interval", "none"), teaching_key=f"fitted_{pn['type']}")
        ADAPTERS[pn["type"]](p, pn)
        p.notes.append(f"Drawn from the stored values of result {result.id} ({result.title}); nothing is recomputed.")
        out.append(p)
    return out


def heat_cells(matrix: list[list[float | None]], lo: float = 0.0, hi: float | None = None) -> list[list[float | None]]:
    """Shade fraction 0..1 of every cell (None stays None) for a heat-map table: counts by the largest count, agreement
    coefficients clipped to [lo, hi]. Purely presentational; the numbers shown are the stored ones."""
    vals = [v for r in matrix for v in r if v is not None]
    top = hi if hi is not None else (max(vals) if vals else 1.0)
    span = (top - lo) or 1.0
    return [[None if v is None else min(1.0, max(0.0, (v - lo) / span)) for v in r] for r in matrix]
