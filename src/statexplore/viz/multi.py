"""Comparable multi-model visualization (REQ-08 / D-07, EXT-A5-01).

Several stored results are drawn in ONE payload only when they are comparable, checked on exact identities, never
on names or row numbers alone. Every result's plot data must be bound to it and verified (EXT-A4-07 / EXT-A3-03), and
all of them must have:

  data       the same data CONTENT and VIEW identity recorded at fit time (filters, holdout, derived variables, coding):
             the same row numbers of different data are different data (EXT-A5-01);
  sample     exactly the same analysed rows (row fingerprint) and n, and the same fit row fingerprint when recorded;
  response   the same response variable, and the same response fingerprint (values and coding) when recorded;
  estimand   the same panel estimand: the fitted mean over the same predictor on the same target scale and link with
             the same exposure basis (`fitted_line`); the same difference / mean with the same group order and
             sidedness (`estimate`); the means of the same single factor (`cell_means`);
  grid       exactly the same x values / cells;
  scale      the same target scale text;
  interval   the same interval level. The interval METHOD (each model's own covariance, pooled vs separate variances)
             may differ: that is what such a comparison shows, and it is named per series.

Eligible panels (REQ-08): the fitted relationship of a one-predictor regression (`fitted_line`), the test estimate
with its interval of a t test (`estimate`), the group means of a one-factor ANOVA (`cell_means`). Anything else is
refused with every reason; nothing is refitted or interpolated, and results on different data are never overlaid
(separate panels: open each result in the Studio on its own).
"""
from __future__ import annotations

from typing import Any

from .payload import Layer, Payload, PayloadError, _dodge, fitted_payloads

PANEL = "fitted_line"
PANELS = {"fitted_line": "fitted relationship (line and band)", "estimate": "test estimate with its interval",
          "cell_means": "group means with intervals (one factor)"}
_TYPES = {"fitted_line": "lines", "estimate": "estimates", "cell_means": "cells"}


def _vars(result, slot: str) -> tuple:
    vs = (result.inputs.get("variables") or {}) if isinstance(result.inputs, dict) else {}
    return tuple(v.get("name") if isinstance(v, dict) else v for v in vs.get(slot) or [])


def _resp(result) -> tuple:
    if _vars(result, "dependent"):
        return _vars(result, "dependent")
    return _vars(result, "first") + _vars(result, "second")


def _prov(result) -> dict[str, Any]:
    v = result.values if isinstance(result.values, dict) else {}
    return v.get("analysis_provenance") if isinstance(v.get("analysis_provenance"), dict) else {}


def _ident(result) -> dict[str, Any]:
    v = result.values if isinstance(result.values, dict) else {}
    return v.get("identity") if isinstance(v.get("identity"), dict) else {}


def common_panels(results: list) -> list[str]:
    """Eligible panel ids every result has (cheap: stored plot data only, no verification)."""
    from ..analysis import plots as std

    out = []
    for pid in PANELS:
        if results and all(std.has_panels(r) and any(pn.get("id") == pid for pn in std.panels(r)) for r in results):
            out.append(pid)
    return out


def _estimand(result, panel: str) -> Any:
    pd_ = result.values["plot_data"]
    if panel == PANEL:
        g = pd_.get("grid") or {}
        return ("fitted mean", g.get("predictor"), pd_.get("link"), "rate per one unit of exposure"
                if pd_.get("has_offset") else "no exposure")
    if panel == "estimate":
        return (pd_.get("kind"), tuple(pd_.get("groups") or ()), pd_.get("alternative"), pd_.get("mu"))
    return ("group means", tuple(pd_.get("factor_names") or pd_.get("factors") or ()))


def _grid(result, panel: str) -> Any:
    pd_ = result.values["plot_data"]
    if panel == PANEL:
        return tuple((pd_.get("grid") or {}).get("x") or ())
    if panel == "cell_means":
        return tuple(tuple(lv) for lv in (pd_.get("levels") or []))
    return ("estimate",)


def comparability(results: list, panel: str | None = None) -> tuple[list[Payload], list[str]]:
    """(the panel payloads, reasons they are NOT comparable); reasons == [] means comparable."""
    from ..analysis import plots as std
    from .binding import rows_identity

    why: list[str] = []
    if len(results) < 2:
        return [], ["choose at least two results"]
    if len({r.id for r in results}) != len(results):
        return [], ["the same result is chosen twice"]
    if panel is None:
        common = common_panels(results)
        if not common:
            return [], ["the chosen results have no common comparable panel (" + "; ".join(PANELS.values())
                        + "): only results with the same kind of panel can be compared"]
        panel = common[0]
    if panel not in PANELS:
        return [], [f"multi-model comparison is not defined for the panel {panel!r}"]
    pays = []
    for r in results:
        try:
            p = next((x for x in fitted_payloads(r) if x.source.get("panel") == panel), None) \
                if std.has_panels(r) else None
        except PayloadError as e:
            why.append(f"{r.title} [{r.id}]: {e}")
            continue
        if p is None:
            why.append(f"{r.title} [{r.id}]: has no {PANELS[panel]} panel")
            continue
        if panel == "cell_means" and len(p.series_order) > 1:
            why.append(f"{r.title} [{r.id}]: its cell means have several series (several factors); only one-factor "
                       "group means are overlaid per model")
            continue
        pays.append((r, p))
    if why:
        return [], why
    r0, p0 = pays[0]
    for r, p in pays[1:]:
        tag = f"{r.title} [{r.id}] vs {r0.title} [{r0.id}]"
        a, b = _prov(r), _prov(r0)
        if a.get("content_id") != b.get("content_id"):
            why.append(f"{tag}: fitted to different data (the data content identity differs: other values with the "
                       "same row numbers are not the same data)")
        elif a.get("view_id") != b.get("view_id"):
            why.append(f"{tag}: fitted to different data views (filters, holdout, derived variables or coding differ)")
        if rows_identity(r) != rows_identity(r0) or r.n_used != r0.n_used:
            why.append(f"{tag}: fitted to different rows (row fingerprint or n differs)")
        ia, ib = _ident(r), _ident(r0)
        if ia.get("rows") and ib.get("rows") and ia["rows"] != ib["rows"]:
            why.append(f"{tag}: the fits' own row fingerprints differ")
        if _resp(r) != _resp(r0) or not _resp(r):
            why.append(f"{tag}: different response variables {_resp(r)} / {_resp(r0)}")
        elif ia.get("response") and ib.get("response") and ia["response"] != ib["response"]:
            why.append(f"{tag}: the response values or coding differ (response fingerprint)")
        if panel == PANEL and _estimand(r, panel)[1] != _estimand(r0, panel)[1]:
            why.append(f"{tag}: different predictors ({_estimand(r, panel)[1]} / {_estimand(r0, panel)[1]})")
        elif _estimand(r, panel) != _estimand(r0, panel):
            why.append(f"{tag}: different estimands ({_estimand(r, panel)} / {_estimand(r0, panel)})")
        if _grid(r, panel) != _grid(r0, panel):
            why.append(f"{tag}: the prediction grids / cells differ (not the same x values or cells)")
        if p.scale != p0.scale:
            why.append(f"{tag}: different target scales ({p.scale} / {p0.scale})")
        lvl, lvl0 = r.values["plot_data"].get("conf"), r0.values["plot_data"].get("conf")
        if lvl != lvl0:
            why.append(f"{tag}: different interval levels ({lvl} / {lvl0})")
        if p.x_categories != p0.x_categories:
            why.append(f"{tag}: different categories on the x axis")
    return [p for _, p in pays], why


def compare_payload(results: list, panel: str | None = None) -> Payload:
    """One payload with one series per result (exact stored numbers), or PayloadError with every reason."""
    pays, why = comparability(results, panel)
    if why:
        raise PayloadError("these results are not comparable: " + "; ".join(why))
    panel = pays[0].source.get("panel")
    names = [f"{r.title} [{r.id}]" for r in results]
    p0 = pays[0]
    source: dict[str, Any] = {"kind": "result_set", "panel": panel,
                              "results": [{"result_id": r.id, "result_kind": r.kind, "binding": p.source.get("binding"),
                                           "content_id": _prov(r).get("content_id"), "view_id": _prov(r).get("view_id"),
                                           "script_sha256": _prov(r).get("script_sha256")}
                                          for r, p in zip(results, pays)]}
    lvl = f"{(results[0].values['plot_data'].get('conf') or 0.95) * 100:g}%"
    out = Payload(plot_type="fitted_compare_" + _TYPES[panel], mode="fitted", title="", source=source,
                  spec={"compare": [r.id for r in results], "panel": panel}, layers=[], series_order=names,
                  series_title="model", scale=p0.scale, interval=f"{lvl} interval; each model's own method (named per "
                  "model)", teaching_key="fitted_compare_" + _TYPES[panel], xlab=p0.xlab, ylab=p0.ylab,
                  x_categories=p0.x_categories)
    if panel == PANEL:
        band = {c: [] for c in ("series", "x", "lo", "hi")}
        fit = {c: [] for c in ("series", "x", "y")}
        for name, p in zip(names, pays):
            b = next((ly for ly in p.layers if ly.id == "band"), None)   # EXT-A3-03: None = withheld (unverified)
            f = next(ly for ly in p.layers if ly.id == "fit")
            if b is not None:
                band["series"] += [name] * b.n(); band["x"] += b.rows["x"]; band["lo"] += b.rows["lo"]
                band["hi"] += b.rows["hi"]
            else:
                out.notes.append(f"{name}: interval band withheld (UNVERIFIED: no covariance stored with this fit)")
            fit["series"] += [name] * f.n(); fit["x"] += f.rows["x"]; fit["y"] += f.rows["y"]
        pred = results[0].values["plot_data"]["grid"].get("predictor")
        out.title = f"Fitted relationships of {len(results)} models: {pred}"
        out.xlab = out.xlab or str(pred)
        if band["x"]:
            out.layers.append(Layer("band", "ribbon", "model", "interval of each model's fitted mean", band))
        out.layers.append(Layer("fit", "line", "model", "fitted mean of each model", fit))
    else:
        rows = {c: [] for c in ("series", "x", "xd", "y", "lo", "hi")}
        k = len(pays)
        open_ends = False
        for si, (name, p) in enumerate(zip(names, pays)):
            ly = next(x for x in p.layers if x.kind == "pointrange")
            open_ends = open_ends or ly.open_ends
            for i in range(ly.n()):
                rows["series"].append(name)
                rows["x"].append(ly.rows["x"][i])
                rows["xd"].append(ly.rows["x"][i] + _dodge(k, si) * 0.6)
                for c in ("y", "lo", "hi"):
                    rows[c].append(ly.rows[c][i])
        est = panel == "estimate"
        out.title = f"Test estimates of {len(results)} models" if est else f"Group means of {len(results)} models"
        out.layers.append(Layer("estimate" if est else "cells", "pointrange", "model" if est else "summary",
                                ("estimate" if est else "group means") + " of each model with its own interval", rows,
                                open_ends=open_ends))
        out.layers += [Layer(ly.id, ly.kind, ly.role, ly.label, dict(ly.rows)) for ly in p0.layers if ly.kind == "hline"]
    out.notes += ["Same data content and view, analysed rows, response, estimand, grid / cells, target scale and "
                  "interval level (checked exactly); each series is a stored result, nothing is refitted. The interval "
                  "methods may differ and are named per model."] + [f"{n}: {p.interval}." for n, p in zip(names, pays)]
    out.verification = [c for p in pays for c in p.verification]
    return out
