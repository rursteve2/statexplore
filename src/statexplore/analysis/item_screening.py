"""v1.6.0 R09: item screening and scale dashboard (descriptive; workstream B).

Pinned contract (binding CONTRACTS.md section 2, R09):
  - every percentage carries its denominator: response counts and floor / ceiling use the respondents who ANSWERED
    the item (n_answered = rows in the view - ordinary missing - structural); ordinary and structural missing are counted
    separately; structural cells (declared not-applicable codes or a declared mask, e.g. from the Score definition)
    never enter a denominator;
  - categories are the item's declared categories (labelled codes, even when unobserved: count 0 = empty) in the declared
    order; a category is "sparse" when its count is below a user-configurable descriptive threshold (default 5); there
    is no universal cutoff and nothing is recoded, collapsed or removed;
  - floor / ceiling = the lowest / highest DECLARED category (continuous items: observed minimum / maximum, labelled);
  - inter-item correlations: Pearson on the listwise sample of the screened items (n reported);
  - reverse-scored items are shown only when DECLARED by the caller (scale definition); direction is never inferred.
Pure Python (pandas / numpy); the result is an ordinary AnalysisResult (kind "item_screening") with exact values.
"""
from __future__ import annotations

import time
from typing import Any, Iterable, Mapping

import numpy as np
import pandas as pd

from ..core.dataset import Dataset
from ..core.schema import AnalysisResult, EngineInfo, Status, Table

DEFAULT_SPARSE_THRESHOLD = 5
MAX_OBSERVED_VALUES = 20     # numeric items without declared categories: value counts when at most this many values
KIND = "item_screening"


def _structural_mask(ds: Dataset, name: str, structural: Mapping[str, Any] | None) -> pd.Series:
    spec = (structural or {}).get(name)
    raw = ds.column(name)
    if spec is None:
        return pd.Series(False, index=raw.index)
    if isinstance(spec, pd.Series):
        if not spec.index.equals(raw.index):
            raise ValueError(f"structural mask of {name!r} does not match the dataset rows")
        return spec.astype(bool)
    codes = list(spec)
    return raw.isin(codes)


def screen(ds: Dataset, items: list[str], *, sparse_threshold: int = DEFAULT_SPARSE_THRESHOLD,
           structural: Mapping[str, Any] | None = None, reverse_items: Iterable[str] = ()) -> AnalysisResult:
    if not items:
        raise ValueError("choose at least one item")
    if sparse_threshold < 0:
        raise ValueError("the sparse-category threshold must be >= 0")
    t0 = time.perf_counter()
    reverse = set(reverse_items)
    unknown = reverse - set(items)
    if unknown:
        raise ValueError(f"declared reverse items are not screened items: {sorted(unknown)}")
    keep = ds.row_mask()
    n_rows = int(keep.sum())
    counts_rows, summary_rows, values = [], [], {}
    for name in items:
        v = ds.var(name)
        col = ds.analysis_column(name)[keep]
        smask = _structural_mask(ds, name, structural)[keep]
        n_struct = int(smask.sum())
        answered = col[~smask].dropna()
        n_ans = int(len(answered))
        n_miss = int(n_rows - n_struct - n_ans)
        if v.is_categorical:
            cats, cat_src = ds.levels(name), "declared"
        else:   # numeric items without declared categories: observed values, when few (else distribution only)
            obs = sorted(pd.unique(answered)) if len(answered) else []
            cats, cat_src = (obs, "observed values") if len(obs) <= MAX_OBSERVED_VALUES else ([], "")
        structural_codes = set((structural or {}).get(name, []) if not isinstance((structural or {}).get(name),
                                                                                    pd.Series) else [])
        cats = [c for c in cats if c not in structural_codes]
        n_sparse = n_empty = 0
        for c in cats:
            cnt = int((answered == c).sum())
            sparse = cnt < sparse_threshold
            n_sparse += sparse
            n_empty += cnt == 0
            counts_rows.append([v.display_name, c, ds.level_label(name, c) if cat_src == "declared" else str(c),
                                cat_src, cnt, n_ans, 100.0 * cnt / n_ans if n_ans else None,
                                "empty" if cnt == 0 else ("sparse" if sparse else "")])
        num = pd.to_numeric(answered, errors="coerce") if len(answered) else answered
        numeric = len(num) > 0 and not num.isna().any()
        if cat_src == "declared" and cats and all(isinstance(c, (int, float, np.integer, np.floating)) for c in cats):
            lo, hi, src = min(cats), max(cats), "declared categories"
        elif numeric:
            lo, hi, src = float(num.min()), float(num.max()), "observed"
        else:
            lo = hi = None
            src = "not available (text categories)"
        fl = int((answered == lo).sum()) if lo is not None else None
        ce = int((answered == hi).sum()) if hi is not None else None
        summary_rows.append([
            v.display_name, n_rows, n_ans, n_miss, n_struct,
            float(num.mean()) if numeric else None, float(num.std(ddof=1)) if numeric and n_ans > 1 else None,
            float(num.min()) if numeric else None, float(num.max()) if numeric else None,
            src, lo, fl, 100.0 * fl / n_ans if fl is not None and n_ans else None,
            hi, ce, 100.0 * ce / n_ans if ce is not None and n_ans else None,
            "declared reverse" if name in reverse else "", int(n_sparse), int(n_empty)])
        values[name] = {"n_answered": n_ans, "n_missing": n_miss, "n_structural": n_struct}
    # inter-item correlations on the listwise sample of numeric items
    base = ds.analysis_frame(items)          # read-only buffers: build a new frame, never write into the view
    frame = pd.DataFrame({name: pd.to_numeric(pd.Series(base[name].to_numpy(copy=True)), errors="coerce").to_numpy(dtype=float)
                          for name in items}, index=base.index)
    for name in items:
        sm = _structural_mask(ds, name, structural).reindex(frame.index).to_numpy(bool)
        frame[name] = np.where(sm, np.nan, frame[name].to_numpy())
    frame = frame.dropna()
    n_list = int(len(frame))
    labels = [ds.var(n).display_name for n in items]
    if n_list >= 3:
        sd = frame.std(ddof=1)
        corr = np.array(frame.corr().to_numpy(), dtype=float)
        corr[:, (sd == 0).to_numpy()] = np.nan
        corr[(sd == 0).to_numpy(), :] = np.nan
        cm = [[None if np.isnan(x) else float(x) for x in row] for row in corr]
    else:
        cm = [[None] * len(items) for _ in items]
    tables = [
        Table("Item summary", ["item", "n_rows", "n_answered", "n_missing", "n_structural", "mean", "sd", "min", "max",
                               "range_source", "floor_value", "floor_n", "floor_pct", "ceiling_value", "ceiling_n",
                               "ceiling_pct", "reverse", "n_sparse_categories", "n_empty_categories"], summary_rows,
              notes=(f"Denominators: n_answered (structural cells and missing answers excluded). Floor / ceiling = "
                     f"lowest / highest declared category. Reverse = declared in the scale definition, never inferred. "
                     f"Descriptive screening only: no item is removed or recoded.")),
        Table("Item response counts", ["item", "code", "category", "category_source", "count", "n_answered", "percent",
                                       "flag"],
              counts_rows, notes=(f"'sparse' = fewer than {sparse_threshold} answers (your descriptive threshold, not "
                                  f"a rule); 'empty' = declared category with no answers.")),
        Table("Inter-item correlations (listwise)", labels, cm, row_names=labels,
              notes=f"Pearson r on the {n_list} respondents who answered every screened item."),
    ]
    res = AnalysisResult(kind=KIND, title="Item screening", engine=EngineInfo("Python", "pandas " + pd.__version__),
                         script="", inputs={"analysis": KIND, "items": list(items), "sparse_threshold": sparse_threshold,
                                            "reverse_items": sorted(reverse),
                                            "structural": {k: (list(v) if not isinstance(v, pd.Series) else "mask")
                                                           for k, v in (structural or {}).items()}},
                         status=Status.OK, n_used=n_rows, tables=tables,
                         missing_data="Per item: respondents who answered (structural and missing counted separately); "
                                      "correlations: listwise.",
                         values={"screening": values, "n_listwise": n_list, "route": "R09"},
                         elapsed_s=time.perf_counter() - t0)
    return res
