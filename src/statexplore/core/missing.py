"""Missing-data summaries (§17): counts, percentages, patterns, usable n per model."""
from __future__ import annotations

from typing import Any

import numpy as np

import pandas as pd

from .dataset import Dataset


def by_variable(ds: Dataset, names: list[str]) -> pd.DataFrame:
    frame = ds.analysis_frame(names)
    n = len(frame)
    miss = frame.isna().sum()
    out = pd.DataFrame({
        "variable": [ds.var(c).display_name for c in frame.columns],
        "missing": miss.to_numpy(),
        "percent": (100 * miss / n).to_numpy() if n else 0.0,
        "user_missing_codes": [int(ds.user_missing_mask(c)[frame.index].sum()) for c in frame.columns],
    })
    return out.sort_values("missing", ascending=False, kind="stable").reset_index(drop=True)


def patterns(ds: Dataset, names: list[str], top: int = 15) -> pd.DataFrame:
    """Most common missingness patterns: one column per variable (X = missing), with counts."""
    frame = ds.analysis_frame(names).isna()
    if frame.empty:
        return pd.DataFrame()
    key = frame.apply(lambda r: "".join("1" if v else "0" for v in r), axis=1)
    counts = key.value_counts().head(top)
    rows = []
    for k, cnt in counts.items():
        row: dict[str, Any] = {ds.var(c).display_name: ("X" if ch == "1" else "") for c, ch in zip(frame.columns, k)}
        row["rows"] = int(cnt)
        row["percent"] = 100 * cnt / len(frame)
        row["variables_missing"] = k.count("1")
        rows.append(row)
    return pd.DataFrame(rows)


def usable_n(ds: Dataset, models: list[tuple[str, list[str]]]) -> pd.DataFrame:
    """Complete-case n for each (label, variables) model, and how it differs from the largest."""
    rows = []
    for label, vars_ in models:
        frame = ds.analysis_frame(list(dict.fromkeys(vars_)))
        rows.append({"model": label, "variables": len(set(vars_)), "usable_n": int(frame.notna().all(axis=1).sum())})
    out = pd.DataFrame(rows)
    if not out.empty:
        out["difference_from_largest"] = out["usable_n"] - out["usable_n"].max()
    return out


def sample_flow(ds: Dataset, names: list[str], id_var: str | None = None) -> dict[str, Any]:
    """How the analysed sample arises (Milestone B-04): imported rows, then mutually exclusive SEQUENTIAL exclusions in
    the recorded order -- each filter, the holdout, then each analysis variable's missing values (user-missing codes
    count as missing) among the rows still in -- and the realized complete-case rows. Per-variable missing counts are
    reported separately (not sequential; they overlap). No imputation; nothing is dropped beyond complete cases.
    With `id_var`, the unique participants at each step are counted too (rows vs participants kept apart)."""
    from .derive import filter_mask

    names = list(dict.fromkeys(names))
    keep = pd.Series(True, index=ds.raw.index)
    ids = ds.analysis_column(id_var) if id_var else None

    def n_ids(mask: pd.Series) -> int | None:
        return None if ids is None else int(ids[mask].dropna().nunique())

    steps = [{"step": "imported rows", "excluded": 0, "remaining": int(keep.sum()), "participants": n_ids(keep)}]
    for f in ds.filters:
        new = keep & filter_mask(f, ds.analysis_column(f.variable))
        steps.append({"step": f"filter: {f.describe()}", "excluded": int((keep & ~new).sum()), "remaining": int(new.sum()),
                      "participants": n_ids(new)})
        keep = new
    hold = getattr(ds, "_holdout_mask", None)
    if hold is not None:
        new = keep & ~hold
        steps.append({"step": "holdout (reserved for validation)", "excluded": int((keep & ~new).sum()),
                      "remaining": int(new.sum()), "participants": n_ids(new)})
        keep = new
    per_variable = []
    for n in names:
        col = ds.analysis_column(n)
        miss = col.isna()
        per_variable.append({"variable": ds.var(n).display_name, "missing_in_filtered_rows": int((keep & miss).sum()),
                             "user_missing_codes": int((keep & ds.user_missing_mask(n)).sum())})
    for n in names:
        new = keep & ds.analysis_column(n).notna()
        steps.append({"step": f"missing {ds.var(n).display_name}", "excluded": int((keep & ~new).sum()),
                      "remaining": int(new.sum()), "participants": n_ids(new)})
        keep = new
    total_excluded = sum(s["excluded"] for s in steps)
    assert steps[0]["remaining"] - total_excluded == int(keep.sum())   # mutually exclusive steps reconcile
    return {"steps": steps, "per_variable": per_variable, "analysed_rows": int(keep.sum()),
            "analysed_participants": n_ids(keep), "order": "filters, holdout, then variables in analysis order",
            # AUD22-02: vectorized (was one .iloc access per row: ~0.3 s per analysis at 100k rows); same list
            "row_positions": (np.flatnonzero(keep.to_numpy(dtype=bool)) + 1).tolist()}


def flow_record(flow: dict[str, Any]) -> dict[str, Any]:
    """What a result stores: the flow without the row list, plus the SHA-256 of the 1-based row positions (exact sample
    membership can be verified without storing or exporting identifying values)."""
    import hashlib

    rec = {k: v for k, v in flow.items() if k != "row_positions"}
    rec["row_positions_sha256"] = hashlib.sha256(",".join(map(str, flow["row_positions"])).encode()).hexdigest()
    return rec
