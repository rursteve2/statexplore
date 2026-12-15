"""v1.6.0 D03: longitudinal inspector -- keys, schedule and crossed-design connectivity (pure pandas, no R).

Reports, never repairs: globally unique vs nested (reused local) person ids, duplicate (person, time) cells and ties,
irregular gaps, empty declared visits, singletons, missing visits (row present, value missing) vs structurally absent
visits (no row), repeated-measures eligibility, and connected components of a crossed grouping (union-find). The
schedule is never inferred from the row order: time comes from a declared variable and coding.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from ..core.dataset import Dataset
from ..core.derive import DeriveRefused


def check_nesting(ds: Dataset, person: list[str], group: str, nested: bool) -> None:
    """`d03.keys.ambiguous_nesting` when local person ids occur in more than one group and nesting is not declared."""
    if nested:
        return
    f = ds.analysis_frame(list(dict.fromkeys(list(person) + [group])), filtered=True).dropna()
    per = f.groupby(list(person), sort=False)[group].nunique()
    reused = int((per > 1).sum())
    if reused:
        raise DeriveRefused("d03.keys.ambiguous_nesting", f"{reused} person id(s) occur in more than one {group}")


@dataclass
class InspectionReport:
    n_rows: int
    key: list[str]
    key_kind: str                       # "globally_unique" | "nested_reused" | "reused_undeclared"
    n_persons: int
    n_local_ids: int
    local_ids_reused: int
    duplicate_cells: list[tuple[Any, Any, int]]
    ties: int                           # duplicate cells whose rows hold different values
    singletons: list[Any]
    persons_irregular_gaps: int
    gap_range: tuple[float, float] | None
    empty_levels: list[Any]
    missing_visits: dict[str, int]
    absent_cells: int
    repeated_eligible: int              # persons with >= 2 rows with an observed value (first value variable)
    notes: list[str] = field(default_factory=list)

    def lines(self) -> list[str]:
        out = [f"{self.n_rows} rows; person key {' + '.join(self.key)} ({self.key_kind.replace('_', ' ')}): "
               f"{self.n_persons} persons" + (f", {self.local_ids_reused} local id(s) reused across groups"
                                              if self.local_ids_reused else ""),
               f"Duplicate (person, time) cells: {len(self.duplicate_cells)} (ties with different values: {self.ties})",
               f"Singletons (one row): {len(self.singletons)}; persons with irregular gaps: "
               f"{self.persons_irregular_gaps}" + (f" (gaps {self.gap_range[0]:g} to {self.gap_range[1]:g})"
                                                   if self.gap_range else ""),
               "Missing visits (row present, value missing): " + ", ".join(f"{k} {v}" for k, v in
                                                                            self.missing_visits.items()),
               f"Structurally absent visits (no row, declared schedule): {self.absent_cells}",
               f"Empty declared visits: {self.empty_levels or 'none'}; persons with >= 2 observed values: "
               f"{self.repeated_eligible}"]
        return out + self.notes


def inspect(ds: Dataset, person: list[str], time: str, values: list[str], *, group: str | None = None,
            nested: bool = False, coding: Any = None) -> InspectionReport:
    from ..core.structure import TimeCoding

    cols = list(dict.fromkeys(list(person) + [time] + list(values) + ([group] if group else [])))
    f = ds.analysis_frame(cols, filtered=True)
    notes: list[str] = []
    reused = 0
    n_local = int(f[list(person)].dropna().drop_duplicates().shape[0])
    key = list(person)
    kind = "globally_unique"
    if group:
        per = f.dropna(subset=list(person) + [group]).groupby(list(person), sort=False)[group].nunique()
        reused = int((per > 1).sum())
        if reused:
            kind = "nested_reused" if nested else "reused_undeclared"
            if nested:
                key = [group] + key
            else:
                notes.append(f"Local ids are reused across {group}: declare the nesting before reshaping or "
                             "modelling [d03.keys.ambiguous_nesting].")
    coding = coding or TimeCoding("numeric", units="(as recorded)")
    t = coding.encode(f[time])
    k = pd.Series(list(zip(*[f[c].tolist() for c in key])), index=f.index)
    cells = pd.DataFrame({"k": k, "t": t})
    counts = cells.groupby(["k", "t"], sort=False).size()
    dups = [(kk, tt, int(n)) for (kk, tt), n in counts.items() if n > 1]
    ties = 0
    for kk, tt, _n in dups:
        sub = f.loc[(cells.k == kk) & (cells.t == tt), list(values)]
        if len(sub.drop_duplicates()) > 1:
            ties += 1
    sizes = cells.groupby("k", sort=False).size()
    singletons = [kk for kk, n in sizes.items() if n == 1]
    irregular, gmin, gmax = 0, np.inf, -np.inf
    for _kk, g in cells.dropna(subset=["t"]).groupby("k", sort=False):
        ts = np.sort(g["t"].to_numpy(float))
        gaps = np.diff(ts)
        if len(gaps):
            gmin, gmax = min(gmin, gaps.min()), max(gmax, gaps.max())
        if len(set(gaps.tolist())) > 1:
            irregular += 1
    schedule = (list(range(1, len(coding.levels) + 1)) if coding.kind == "ordered_visit"
                else sorted(cells["t"].dropna().unique().tolist()))
    present = set(zip(cells.k, cells.t))
    absent = sum(1 for kk in sizes.index for tt in schedule if (kk, float(tt)) not in present)
    empty = [lv for i, lv in enumerate(coding.levels or []) if not (cells.t == i + 1).any()] \
        if coding.kind == "ordered_visit" else []
    missing = {v: int(f[v].isna().sum()) for v in values}
    first = values[0] if values else None
    rep = int((f.assign(_k=k)[f[first].notna()].groupby("_k").size() >= 2).sum()) if first else 0
    return InspectionReport(len(f), key, kind, int(sizes.shape[0]), n_local, reused, dups, ties, singletons, irregular,
                            (float(gmin), float(gmax)) if np.isfinite(gmin) else None, empty, missing, absent, rep,
                            notes)


def connected_components(ds: Dataset, a: str, b: str) -> list[list[tuple[str, Any]]]:
    """Connected components of the bipartite graph of a crossed grouping (union-find), largest first."""
    f = ds.analysis_frame([a, b], filtered=True).dropna()
    parent: dict[Any, Any] = {}

    def find(x: Any) -> Any:
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for x, y in zip(f[a].tolist(), f[b].tolist()):
        rx, ry = find((a, x)), find((b, y))
        if rx != ry:
            parent[rx] = ry
    groups: dict[Any, list] = {}
    for node in list(parent):
        groups.setdefault(find(node), []).append(node)
    return sorted(groups.values(), key=lambda g: (-len(g), str(g[0])))
