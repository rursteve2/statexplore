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
    key_kind: str       # "globally_unique" | "nested_declared" | "nested_reused" | "reused_undeclared"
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
    # Row-count metric (kept from v1.6.0, relabelled in v1.6.1): identifiable persons with >= 2 ROWS holding an observed
    # value of the first value variable. Duplicate-time and missing-time rows count here; it is not visit eligibility.
    repeated_eligible: int
    notes: list[str] = field(default_factory=list)
    # v1.6.1 (AUD160-001 / -002): rows that cannot be attributed to a visit are reported, never repaired or counted.
    n_rows_filtered_out: int = 0                                         # rows excluded by the active filters / holdout
    incomplete_key_rows: int = 0                                         # a part of the declared person key is missing
    incomplete_key_by_column: dict[str, int] = field(default_factory=dict)
    missing_time_rows: int = 0                                           # complete key, time value missing
    # per value variable, over complete-key rows with a valid time: distinct (person, time) cells with an observed
    # value, persons with >= 2 such distinct times (distinct-visit eligibility), and duplicate cells whose observed
    # values conflict (OWN-161-04: such a time still counts once toward eligibility; it is reported, not resolved)
    distinct_visits: dict[str, int] = field(default_factory=dict)
    eligible_distinct: dict[str, int] = field(default_factory=dict)
    conflicting_cells: dict[str, int] = field(default_factory=dict)
    conflicting_persons: dict[str, int] = field(default_factory=dict)

    def lines(self) -> list[str]:
        ambiguous = self.key_kind == "reused_undeclared"
        out = [f"{self.n_rows} rows" + (f" ({self.n_rows_filtered_out} more excluded by the active filter / holdout)"
                                        if self.n_rows_filtered_out else "")
               + f"; person key {' + '.join(self.key)} ({self.key_kind.replace('_', ' ')}): "
               f"{self.n_persons} persons with a complete key" + (f", {self.local_ids_reused} local id(s) reused across groups"
                                                           if self.local_ids_reused else "")]
        if self.incomplete_key_rows:
            out.append(f"Rows with an incomplete person key (not counted as persons; excluded from the checks below): "
                       f"{self.incomplete_key_rows} (" + ", ".join(f"{k} missing {v}" for k, v in
                                                                   self.incomplete_key_by_column.items() if v) + ")")
        if self.missing_time_rows:
            out.append(f"Rows with a missing time value (excluded from the visit checks below): {self.missing_time_rows}")
        out += [f"Duplicate (person, time) cells: {len(self.duplicate_cells)} (ties with different values: {self.ties})"]
        if ambiguous:        # review R1-F3: per-person visit counts are artefacts while local ids are ambiguous
            out.append("Visit conflicts and repeated-measures eligibility: not reported while the person key is "
                       "ambiguous (declare the nesting first)")
        elif any(self.conflicting_cells.values()):
            out.append("Duplicate cells with conflicting observed values (each still counts as one visit; not "
                       "resolved): " + ", ".join(f"{k} {v} cell(s) in {self.conflicting_persons.get(k, 0)} person(s)"
                                                 for k, v in self.conflicting_cells.items() if v))
        out += [f"Singletons (one row): {len(self.singletons)}; persons with irregular gaps: "
                f"{self.persons_irregular_gaps}" + (f" (gaps between distinct times {self.gap_range[0]:g} to "
                                                    f"{self.gap_range[1]:g})" if self.gap_range else ""),
                "Missing visits (row present, value missing): " + ", ".join(f"{k} {v}" for k, v in
                                                                             self.missing_visits.items()),
                f"Structurally absent visits (no row, declared schedule): {self.absent_cells}",
                f"Empty declared visits: {self.empty_levels or 'none'}"]
        if not ambiguous:
            out.append("Persons with >= 2 distinct observed visits (repeated-measures eligible): "
                       + (", ".join(f"{k} {v}" for k, v in self.eligible_distinct.items()) or "none")
                       + (" -- no person is eligible" if self.eligible_distinct
                          and not any(self.eligible_distinct.values()) else ""))
        out.append(f"Row count, not visits: persons with >= 2 rows holding an observed value: {self.repeated_eligible}")
        return out + self.notes


def inspect(ds: Dataset, person: list[str], time: str, values: list[str], *, group: str | None = None,
            nested: bool = False, coding: Any = None) -> InspectionReport:
    from ..core.structure import TimeCoding, _finite_times, equally_spaced

    cols = list(dict.fromkeys(list(person) + [time] + list(values) + ([group] if group else [])))
    # review G5-02: positional labels, so duplicate-cell lookups never pick up rows that share an index label
    f = ds.analysis_frame(cols, filtered=True).reset_index(drop=True)
    n_filtered_out = int(len(ds.analysis_frame(cols, filtered=False)) - len(f))
    notes: list[str] = []
    reused = 0
    n_local = int(f[list(person)].dropna().drop_duplicates().shape[0])
    key = list(person)
    kind = "globally_unique"
    if group:
        per = f.dropna(subset=list(person) + [group]).groupby(list(person), sort=False)[group].nunique()
        reused = int((per > 1).sum())
        if nested:           # AUD160-002: a declared nesting defines the key even when no local id is reused
            key = [group] + key
            kind = "nested_reused" if reused else "nested_declared"
        elif reused:
            kind = "reused_undeclared"
            notes.append(f"Local ids are reused across {group}: declare the nesting before reshaping or "
                         "modelling [d03.keys.ambiguous_nesting].")
    coding = coding or TimeCoding("numeric", units="(as recorded)")
    # AUD160-001: a row whose declared key is incomplete identifies no person; a row without a time is no visit
    key_ok = f[key].notna().all(axis=1)
    by_col = {c: int(f[c].isna().sum()) for c in key}
    g = f[key_ok]
    # AUD160-003: every row's time is validated (invalid non-missing / non-finite values are refused); the occasion
    # index is ranked, and its equal spacing judged, over the included rows only (review R1-F2)
    if coding.kind == "occasion_index":
        coding.validate()
        _finite_times(f[time], "occasion-index coding of a non-numeric time value")
        t = coding.encode(g[time])
    else:
        t = coding.encode(f[time])[key_ok]
    k = pd.Series(list(zip(*[g[c].tolist() for c in key])), index=g.index, dtype=object)
    sizes = pd.DataFrame({"k": k}).groupby("k", sort=False).size()   # rows per identifiable person (first-seen order)
    singletons = [kk for kk, n in sizes.items() if n == 1]
    tok = t.notna()
    n_missing_time = int((~tok).sum())
    cells = pd.DataFrame({"k": k[tok], "t": t[tok]})
    vf = g.loc[tok, list(values)]
    counts = cells.groupby(["k", "t"], sort=False).size()
    dups = [(kk, tt, int(n)) for (kk, tt), n in counts.items() if n > 1]
    ties = 0
    conflicts = {v: 0 for v in values}
    conflict_persons: dict[str, set] = {v: set() for v in values}
    dmask = cells.duplicated(["k", "t"], keep=False).to_numpy()     # only duplicate-cell rows (review R1-F5)
    dcells = cells[dmask]
    for (kk, _tt), idx in dcells.groupby(["k", "t"], sort=False).groups.items():
        sub = vf.loc[idx]
        if values and len(sub.drop_duplicates()) > 1:     # review G5-03: no value variable -> no tie
            ties += 1
        for v in values:
            if sub[v].dropna().nunique() > 1:
                conflicts[v] += 1
                conflict_persons[v].add(kk)
    irregular, gmin, gmax = 0, np.inf, -np.inf
    for _kk, gg in cells.groupby("k", sort=False):
        gaps = np.diff(np.unique(gg["t"].to_numpy(float)))      # gaps between DISTINCT valid times
        if len(gaps):
            gmin, gmax = min(gmin, gaps.min()), max(gmax, gaps.max())
        if not equally_spaced(gaps):     # v1.6.2 G5-04: the occasion-index spacing tolerance (raw gaps reported)
            irregular += 1
    schedule = (list(range(1, len(coding.levels) + 1)) if coding.kind == "ordered_visit"
                else sorted(cells["t"].unique().tolist()))
    present = set(zip(cells.k, cells.t))
    absent = sum(1 for kk in sizes.index for tt in schedule if (kk, float(tt)) not in present)
    empty = [lv for i, lv in enumerate(coding.levels or []) if not (cells.t == i + 1).any()] \
        if coding.kind == "ordered_visit" else []
    missing = {v: int(vf[v].isna().sum()) for v in values}
    distinct, eligible = {}, {}
    for v in values:
        obs = cells[vf[v].notna().to_numpy()].drop_duplicates()
        distinct[v] = int(len(obs))
        eligible[v] = int((obs.groupby("k", sort=False).size() >= 2).sum())
    first = values[0] if values else None
    rep = int((pd.DataFrame({"k": k[g[first].notna()]}).groupby("k").size() >= 2).sum()) if first else 0
    return InspectionReport(len(f), key, kind, int(sizes.shape[0]), n_local, reused, dups, ties, singletons, irregular,
                            (float(gmin), float(gmax)) if np.isfinite(gmin) else None, empty, missing, absent, rep,
                            notes, n_filtered_out, int((~key_ok).sum()), by_col, n_missing_time, distinct, eligible,
                            conflicts, {v: len(s) for v, s in conflict_persons.items()})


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
