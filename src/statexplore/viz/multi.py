"""Comparable multi-model visualization (REQ-08).

Several stored results are drawn in ONE payload only when they are comparable, checked on exact identities, never
on names alone: every result's plot data must be bound to it and verified (EXT-A4-07 / EXT-A3-03); all must have the
same panel type (the fitted relationship, `line_band`), the same response variable and predictor, exactly the same
analysed rows (row fingerprint) and n, exactly the same grid of x values, the same target scale (response scale and
link; exposure), and the same interval level and type. The covariance behind each band may differ (it is the model's
own) and is named per series. Anything else is refused with every reason; nothing is refitted or interpolated.
"""
from __future__ import annotations

from typing import Any

from .payload import Layer, Payload, PayloadError, fitted_payloads

PANEL = "fitted_line"


def _resp(result) -> tuple:
    vs = (result.inputs.get("variables") or {}) if isinstance(result.inputs, dict) else {}
    dep = vs.get("dependent") or []
    return tuple(v.get("name") if isinstance(v, dict) else v for v in dep)


def _line(result) -> Payload | None:
    return next((p for p in fitted_payloads(result) if p.source.get("panel") == PANEL), None)


def comparability(results: list) -> tuple[list[Payload], list[str]]:
    """(the line payloads, reasons they are NOT comparable); reasons == [] means comparable."""
    why: list[str] = []
    if len(results) < 2:
        return [], ["choose at least two results"]
    if len({r.id for r in results}) != len(results):
        return [], ["the same result is chosen twice"]
    pays = []
    for r in results:
        try:
            p = _line(r)
        except PayloadError as e:
            why.append(f"{r.title} [{r.id}]: {e}")
            continue
        if p is None:
            why.append(f"{r.title} [{r.id}]: has no fitted-relationship panel (only results with one numeric predictor "
                       "have one; multi-model overlays are defined for that panel)")
            continue
        pays.append((r, p))
    if why:
        return [], why
    r0, p0 = pays[0]
    g0 = r0.values["plot_data"]["grid"]
    for r, p in pays[1:]:
        g = r.values["plot_data"]["grid"]
        tag = f"{r.title} [{r.id}] vs {r0.title} [{r0.id}]"
        if _resp(r) != _resp(r0) or not _resp(r):
            why.append(f"{tag}: different response variables {_resp(r)} / {_resp(r0)}")
        if g.get("predictor") != g0.get("predictor"):
            why.append(f"{tag}: different predictors ({g.get('predictor')} / {g0.get('predictor')})")
        if (p.source.get("binding") or {}).get("rows") != (p0.source.get("binding") or {}).get("rows") or \
                r.n_used != r0.n_used:
            why.append(f"{tag}: fitted to different rows (row fingerprint or n differs)")
        if list(g.get("x") or []) != list(g0.get("x") or []):
            why.append(f"{tag}: the prediction grids differ (not the same x values)")
        if p.scale != p0.scale:
            why.append(f"{tag}: different targets ({p.scale} / {p0.scale})")
        lvl, lvl0 = p.interval.split(";")[0], p0.interval.split(";")[0]
        if lvl != lvl0:
            why.append(f"{tag}: different intervals ({lvl} / {lvl0})")
    return [p for _, p in pays], why


def compare_payload(results: list) -> Payload:
    """One payload with one series per result (exact stored numbers), or PayloadError with every reason."""
    pays, why = comparability(results)
    if why:
        raise PayloadError("these results are not comparable: " + "; ".join(why))
    names = [f"{r.title} [{r.id}]" for r in results]
    band = {c: [] for c in ("series", "x", "lo", "hi")}
    fit = {c: [] for c in ("series", "x", "y")}
    notes = []
    for name, p in zip(names, pays):
        b = next(ly for ly in p.layers if ly.id == "band")
        f = next(ly for ly in p.layers if ly.id == "fit")
        band["series"] += [name] * b.n(); band["x"] += b.rows["x"]; band["lo"] += b.rows["lo"]; band["hi"] += b.rows["hi"]
        fit["series"] += [name] * f.n(); fit["x"] += f.rows["x"]; fit["y"] += f.rows["y"]
        cov = p.interval.split(";")[1].strip() if ";" in p.interval else "model covariance"
        notes.append(f"{name}: band from {cov}.")
    p0 = pays[0]
    source: dict[str, Any] = {"kind": "result_set", "panel": PANEL,
                              "results": [{"result_id": r.id, "result_kind": r.kind, "binding": p.source.get("binding")}
                                          for r, p in zip(results, pays)]}
    out = Payload(plot_type="fitted_compare_lines", mode="fitted", title="Fitted relationships of "
                  f"{len(results)} models: {results[0].values['plot_data']['grid'].get('predictor')}",
                  source=source, spec={"compare": [r.id for r in results], "panel": PANEL}, layers=[],
                  series_order=names, series_title="model", scale=p0.scale, interval=p0.interval.split(";")[0]
                  + "; each model's own covariance", teaching_key="fitted_compare_lines",
                  xlab=str(results[0].values["plot_data"]["grid"].get("predictor")), ylab="fitted mean")
    out.layers.append(Layer("band", "ribbon", "model", "interval of each model's fitted mean", band))
    out.layers.append(Layer("fit", "line", "model", "fitted mean of each model", fit))
    out.notes += ["Same response, predictor, analysed rows, grid, target scale and interval level (checked); each "
                  "series is a stored result, nothing is refitted."] + notes
    out.verification = [c for p in pays for c in p.verification]
    return out
