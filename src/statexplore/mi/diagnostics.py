"""Deterministic diagnostics of an imputation set (v1.5.0, M07): chain traces, observed versus imputed distributions,
PMM donor plausibility, logged events and failure accounting.

Every payload is computed once from the stored set (never refitted; a style change only changes the presentation
identity, see viz.payload) and uses the Visualization Studio payload conventions (layers in data coordinates, typed
series, labelled denominators). Traces show the mean / SD (numeric) or category proportions (categorical) of the
imputed cells at every iteration of every chain: they help judge chain mixing and stabilisation; they do not prove
convergence, and nothing here tests MAR.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np

from ..viz.payload import Layer, Payload
from .store import ImputationSet

TRACE_NOTE = ("Traces of the imputed values per iteration and chain (one chain per imputation, independent streams). "
              "Overlapping, trendless chains are consistent with stabilisation; they do not prove convergence.")
DIST_NOTE = ("Observed versus imputed values. Differences are expected when data are MAR (imputed values follow the "
             "predictors); they are not evidence for or against MAR / MNAR.")


def _src(s: ImputationSet, name: str) -> dict[str, Any]:
    return {"set_id": s.set_id, "manifest_sha256": s.manifest_sha256, "variable": name}


def _var(s: ImputationSet, name: str) -> dict[str, Any]:
    return next(v for v in s.variables if v["name"] == name)


def trace_payload(s: ImputationSet, name: str) -> Payload:
    """Per-chain iteration traces: numeric -> panels "mean" and "SD"; categorical -> one panel per category
    (proportion of the imputed cells)."""
    v = _var(s, name)
    layers, panels, series = [], [], []
    chains = [c for c in s.chains if name in (c.get("trace") or {})]
    if v["levels"] is None:
        panels = ["mean", "SD"]
        for c in chains:
            tr = c["trace"][name]
            lab = f"chain {c['stream']}"
            series.append(lab)
            it = list(range(1, len(tr["mean"]) + 1))
            for panel, key in (("mean", "mean"), ("SD", "sd")):
                ys = [None if y is None or not math.isfinite(y) else float(y) for y in tr[key]]
                layers.append(Layer(f"{panel}_{c['stream']}", "line", "summary", f"{panel} of imputed {name}, {lab}",
                                    {"x": it, "y": ys, "series": [lab] * len(it), "panel": [panel] * len(it)}))
        ylab = "imputed values"
    else:
        labels = v["level_labels"]
        panels = list(labels)
        for c in chains:
            tr = c["trace"][name]
            lab = f"chain {c['stream']}"
            series.append(lab)
            for k, cat in enumerate(labels):
                it, ys = [], []
                for i, (n, cnt) in enumerate(zip(tr["n"], tr["counts"])):
                    it.append(i + 1)
                    ys.append(cnt[k] / n if n else None)
                layers.append(Layer(f"p{k}_{c['stream']}", "line", "summary", f"share of {cat}, {lab}",
                                    {"x": it, "y": ys, "series": [lab] * len(it), "panel": [cat] * len(it)}))
        ylab = "proportion of imputed cells"
    n_imp = s.manifest["masks"][name]["imputed_cells"]
    return Payload(plot_type="mi_trace", mode="mi", title=f"Chain traces: {name}", source=_src(s, name),
                   spec={"variable": name, "kind": "trace", "chains": [c["stream"] for c in chains],
                         "denominator": f"{n_imp} imputed cells per chain and iteration"},
                   layers=layers, xlab="iteration", ylab=ylab, series_order=series, series_title="chain",
                   panels=panels, notes=[TRACE_NOTE, f"Denominator: {n_imp} imputed cells per chain and iteration."])


def _values(s: ImputationSet, name: str) -> tuple[np.ndarray, list[np.ndarray]]:
    v = _var(s, name)
    j = list(s.original.columns).index(name)
    obs = s.states[:, j] == 0
    col = s.original[name].to_numpy()
    if v["levels"] is None:
        return col[obs].astype(float), [imp[name].astype(float) for imp in s.imputed]
    idx = {(("s", c) if isinstance(c, str) else ("n", float(c))): k for k, c in enumerate(v["levels"])}
    o = np.array([idx[("s", x) if isinstance(x, str) else ("n", float(x))] for x in col[obs]], dtype=int)
    return o, [imp[name].astype(int) for imp in s.imputed]


def distribution_payloads(s: ImputationSet, name: str, grid: int = 128) -> list[Payload]:
    """Observed vs imputed: numeric -> density (Gaussian KDE, Scott bandwidth; skipped with a note when not
    estimable), ECDF, histogram on shared bins and Tukey boxes; categorical -> category proportions. Every series label
    carries its denominator."""
    v = _var(s, name)
    obs, imps = _values(s, name)
    src = _src(s, name)
    labs = [f"observed (n = {len(obs)})"] + [f"imputation {i + 1} (n = {len(a)} imputed)" for i, a in enumerate(imps)]
    out = []
    if v["levels"] is not None:
        cats = list(v["level_labels"])
        layers = []
        for lab, arr in zip(labs, [obs] + imps):
            n = len(arr)
            counts = np.bincount(arr, minlength=len(cats)) if n else np.zeros(len(cats), int)
            layers.append(Layer(f"bar_{len(layers)}", "bar", "summary", lab,
                                {"x": list(range(1, len(cats) + 1)), "y": [c / n if n else None for c in counts],
                                 "series": [lab] * len(cats)}))
        out.append(Payload(plot_type="mi_categories", mode="mi", title=f"Observed vs imputed categories: {name}",
                           source=src, spec={"variable": name, "kind": "categories"}, layers=layers,
                           xlab=name, ylab="proportion", x_categories=cats, series_order=labs,
                           series_title="data", notes=[DIST_NOTE]))
        return out
    allv = np.concatenate([obs] + imps) if len(obs) or any(len(a) for a in imps) else np.array([])
    if len(allv) == 0:
        return out
    lo, hi = float(allv.min()), float(allv.max())
    # ECDF
    layers = []
    for lab, arr in zip(labs, [obs] + imps):
        if len(arr) == 0:
            continue
        xs = np.sort(arr)
        layers.append(Layer(f"ecdf_{len(layers)}", "line", "raw", lab,
                            {"x": xs.tolist(), "y": (np.arange(1, len(xs) + 1) / len(xs)).tolist(),
                             "series": [lab] * len(xs)}))
    out.append(Payload(plot_type="mi_ecdf", mode="mi", title=f"ECDF observed vs imputed: {name}", source=src,
                       spec={"variable": name, "kind": "ecdf"}, layers=layers, xlab=name, ylab="cumulative proportion",
                       series_order=labs, series_title="data", notes=[DIST_NOTE]))
    # density
    from scipy import stats

    layers, skipped = [], []
    xg = np.linspace(lo, hi, grid) if hi > lo else np.array([lo])
    for lab, arr in zip(labs, [obs] + imps):
        if len(arr) < 2 or float(np.std(arr)) == 0.0:
            skipped.append(lab)
            continue
        dens = stats.gaussian_kde(arr, bw_method="scott")(xg)
        layers.append(Layer(f"dens_{len(layers)}", "line", "summary", lab,
                            {"x": xg.tolist(), "y": dens.tolist(), "series": [lab] * len(xg)}))
    notes = [DIST_NOTE, "Gaussian kernel density, Scott bandwidth, evaluated on a common grid."]
    if skipped:
        notes.append("No density for: " + "; ".join(skipped) + " (fewer than 2 values or no spread).")
    out.append(Payload(plot_type="mi_density", mode="mi", title=f"Density observed vs imputed: {name}", source=src,
                       spec={"variable": name, "kind": "density", "grid": grid, "bandwidth": "scott"},
                       layers=layers, xlab=name, ylab="density", series_order=[lab for lab in labs if lab not in skipped],
                       series_title="data", notes=notes))
    # histogram on shared bins
    edges = np.histogram_bin_edges(allv, bins="sturges")
    layers = []
    for lab, arr in zip(labs, [obs] + imps):
        if len(arr) == 0:
            continue
        cnt, _ = np.histogram(arr, bins=edges)
        layers.append(Layer(f"hist_{len(layers)}", "rect", "summary", lab,
                            {"xmin": edges[:-1].tolist(), "xmax": edges[1:].tolist(),
                             "y": (cnt / len(arr)).tolist(), "series": [lab] * len(cnt)}))
    out.append(Payload(plot_type="mi_histogram", mode="mi", title=f"Histogram observed vs imputed: {name}", source=src,
                       spec={"variable": name, "kind": "histogram", "bins": "sturges", "edges": edges.tolist()},
                       layers=layers, xlab=name, ylab="proportion of the series", series_order=labs,
                       series_title="data", notes=[DIST_NOTE]))
    # boxes
    rows = {k: [] for k in ("x", "q1", "med", "q3", "wlo", "whi", "series")}
    cats = []
    for i, (lab, arr) in enumerate(zip(labs, [obs] + imps)):
        if len(arr) == 0:
            continue
        q1, med, q3 = np.percentile(arr, [25, 50, 75])
        iqr = q3 - q1
        wlo = float(arr[arr >= q1 - 1.5 * iqr].min())
        whi = float(arr[arr <= q3 + 1.5 * iqr].max())
        cats.append(lab)
        for k, val in (("x", len(cats)), ("q1", float(q1)), ("med", float(med)), ("q3", float(q3)), ("wlo", wlo),
                       ("whi", whi), ("series", lab)):
            rows[k].append(val)
    out.append(Payload(plot_type="mi_box", mode="mi", title=f"Boxes observed vs imputed: {name}", source=src,
                       spec={"variable": name, "kind": "box", "quantiles": "numpy linear (type 7)"},
                       layers=[Layer("boxes", "box", "summary", "Tukey boxes (1.5 IQR whiskers)", rows)],
                       xlab="data", ylab=name, x_categories=cats, series_order=cats, series_title="data",
                       notes=[DIST_NOTE]))
    return out


def donor_plausibility(s: ImputationSet, name: str) -> dict[str, Any]:
    """PMM donor checks per imputation: every imputed value must be an observed value (donor membership), plus the
    number of distinct donor values used, the largest reuse of one value and the ranges."""
    v = _var(s, name)
    if v["method"] != "pmm":
        return {"variable": name, "applicable": False, "reason": f"method {v['method']!r} is not PMM"}
    obs, imps = _values(s, name)
    donors = set(obs.tolist())
    rows = []
    for i, a in enumerate(imps):
        vals, counts = np.unique(a, return_counts=True)
        rows.append({"imputation": i + 1, "n_imputed": int(len(a)),
                     "share_observed_values": float(np.mean([x in donors for x in a.tolist()])) if len(a) else None,
                     "distinct_donor_values": int(len(vals)), "max_reuse": int(counts.max()) if len(a) else 0,
                     "imputed_min": float(a.min()) if len(a) else None, "imputed_max": float(a.max()) if len(a) else None})
    return {"variable": name, "applicable": True, "n_observed": int(len(obs)), "observed_min": float(obs.min()),
            "observed_max": float(obs.max()), "per_imputation": rows,
            "all_members": all(r["share_observed_values"] in (None, 1.0) for r in rows)}


def events(s: ImputationSet) -> dict[str, Any]:
    """Logged events, warnings and failure accounting (planned / completed / failed, review state)."""
    mf = s.manifest
    return {"m_planned": mf["m_planned"], "m_completed": mf["m_completed"], "m_failed": mf["m_failed"],
            "failures": mf["failures"], "status": mf["status"], "status_reason": mf["status_reason"],
            "eligible_for_pooling": s.eligible_for_pooling, "review": mf["review"],
            "logged_events": [{"stream": c["stream"], "events": c.get("logged_events") or []} for c in s.chains],
            "warnings": [{"stream": c["stream"], "warnings": c.get("warnings") or []} for c in s.chains
                         if c.get("warnings")]}


def summary(s: ImputationSet) -> dict[str, Any]:
    """All diagnostics of a set as plain data (payload dicts + tables); deterministic for a given set."""
    names = [x["name"] for x in s.manifest["layout"]]
    return {"schema": "sx-mi-diagnostics/1", "set_id": s.set_id, "manifest_sha256": s.manifest_sha256,
            "traces": {n: trace_payload(s, n).to_dict() for n in names},
            "distributions": {n: [p.to_dict() for p in distribution_payloads(s, n)] for n in names},
            "donors": {n: donor_plausibility(s, n) for n in names}, "events": events(s),
            "notes": [TRACE_NOTE, DIST_NOTE]}
