"""Data preflight of a bound SEM model: what will be analysed, and why the analysis N differs from the imported N.

Nothing is dropped, merged or recoded here or later without being listed: the engine refuses a fit whose actual lavaan
sample differs from the preflight sample (engine._check_sample). Blocking issues (zero variance, duplicate columns, a
non-positive-definite covariance matrix, an empty declared category of an ordered indicator, an empty group, too few
rows) stop the fit with a typed refusal; the report itself is always available for preview.
"""
from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from .binding import Binding

PREFLIGHT_SCHEMA = "sx-sem-preflight/1"
MAX_PATTERNS = 25


@dataclass
class Issue:
    rid: str
    severity: str            # block | warn | info
    detail: str
    facts: dict[str, Any] = field(default_factory=dict)


@dataclass
class Preflight:
    imported_n: int
    after_filters_n: int
    view_n: int                         # after filters and holdout (the analysable view)
    missing_group_n: int
    analysis_n: int
    rule: str
    reasons: list[str]
    per_group: list[dict[str, Any]]
    variables: list[dict[str, Any]]
    patterns: list[dict[str, Any]]
    n_patterns: int
    duplicates: list[list[str]]
    empty_categories: list[dict[str, Any]]
    reverse_scored: list[dict[str, Any]]
    covariance: list[dict[str, Any]]
    issues: list[Issue]
    case_rows: list[int]                # 1-based row numbers of the imported data that enter the analysis
    case_groups: list[str]              # group label of each case row ("" without groups)

    @property
    def blocked(self) -> bool:
        return any(i.severity == "block" for i in self.issues)

    def blockers(self) -> list[Issue]:
        return [i for i in self.issues if i.severity == "block"]

    def case_rows_sha256(self) -> str:
        return rows_sha256(self.case_rows)

    def to_dict(self, *, with_rows: bool = True) -> dict[str, Any]:
        d = asdict(self)
        d["schema"] = PREFLIGHT_SCHEMA
        d["blocked"] = self.blocked
        d["case_rows_sha256"] = self.case_rows_sha256()
        if not with_rows:
            d.pop("case_rows")
            d.pop("case_groups")
        return d


def fiml_disclosure(pre: "Preflight") -> str:
    """v170/fix2 (review F-3): one sentence for the result messages stating the FIML analysis N and every row count
    lavaan's own row rule excluded or kept without outcome information ('' for listwise or when nothing applies)."""
    if not pre.rule.startswith("full-information"):
        return ""
    keys = ("every model variable missing", "missing exogenous predictor", "endogenous variables are all missing")
    lines = [r.strip().lstrip("-(").rstrip(")").strip() for r in pre.reasons if any(k in r for k in keys)]
    if not lines:
        return ""
    return f"FIML sample (lavaan's row rule for missing = \"ml\", fixed.x): analysis N {pre.analysis_n:,}; " + \
        "; ".join(lines) + "."


def rows_sha256(rows: list[int]) -> str:
    """SHA-256 of the case row numbers written as text: comma-separated, ascending order as given."""
    return hashlib.sha256(",".join(str(int(r)) for r in rows).encode("ascii")).hexdigest()


def _same(a: pd.Series, b: pd.Series) -> bool:
    na, nb = a.isna().to_numpy(), b.isna().to_numpy()
    if not np.array_equal(na, nb):
        return False
    return bool(np.array_equal(a.to_numpy()[~na], b.to_numpy()[~nb]))


def run(b: Binding, ds: Any) -> Preflight:
    """`ds` is the analysis view (engine.analysis_view: explicit continuous treatments applied)."""
    m, o = b.model, b.model.options
    obs = m.observed()
    disp = lambda n: ds.var(n).display_name  # noqa: E731
    imported = int(len(ds.raw))
    after_filters = int(ds.row_mask("all").sum())
    view_mask = ds.row_mask("train")
    view_n = int(view_mask.sum())
    cols = obs + ([o.group] if o.group else [])
    frame = ds.analysis_frame(cols, filtered=True)
    rows = ds.raw.index.get_indexer(frame.index) + 1
    issues: list[Issue] = []
    reasons = [f"Imported rows: {imported:,}"]
    if after_filters != imported:
        reasons.append(f"- {imported - after_filters:,} rows removed by row filters")
    if view_n != after_filters:
        reasons.append(f"- {after_filters - view_n:,} rows reserved as holdout")
    missing_group = 0
    gl = pd.Series([""] * len(frame), index=frame.index)
    if o.group:
        g = frame[o.group]
        missing_group = int(g.isna().sum())
        if missing_group:
            reasons.append(f"- {missing_group:,} rows without a group ({disp(o.group)} missing)")
        lab = dict(zip(b.groups, b.group_labels))
        gl = g.map(lambda x: lab.get(x, None) if pd.notna(x) else None)
        other = int((g.notna() & gl.isna()).sum())
        if other:   # codes not in the declared group order: excluded, and said so
            reasons.append(f"- {other:,} rows in groups that are not part of the model's group list")
        keep = gl.notna()
        frame, rows, gl = frame[keep], rows[keep.to_numpy()], gl[keep]
    data = frame[obs]
    miss = data.isna()
    if o.missing == "listwise":
        use = ~miss.any(axis=1)
        rule = "complete cases on every model variable (listwise)"
        dropped = int((~use).sum())
        if dropped:
            reasons.append(f"- {dropped:,} rows with a missing value on a model variable (listwise deletion)")
    else:
        # v170/fix2 (review F-3, owner disclosure item): lavaan 0.7-4's own row rule for missing = "ml" with
        # fixed.x = TRUE, followed exactly: a row is ignored only when EVERY model variable is missing ("some cases
        # are empty and will be ignored"); a row with a missing exogenous predictor is excluded (fixed.x); a row
        # whose predictors are observed but whose outcomes are all missing is KEPT, as lavaan keeps it. Each count is
        # stated in the sample flow (and so in the result and the narrative).
        endo = [n for n in obs if n not in m.exogenous_observed()]
        exo = m.exogenous_observed()
        use = ~miss.all(axis=1)
        rule = "full-information ML: rows with at least one observed model variable (lavaan ignores empty rows)"
        empty = int((~use).sum())
        if empty:
            reasons.append(f"- {empty:,} rows with every model variable missing (no information; excluded, as "
                           f"lavaan ignores empty rows)")
        if exo:
            rule += "; complete on the exogenous predictors (fixed.x)"
            bad_x = use & miss[exo].any(axis=1)
            if int(bad_x.sum()):
                reasons.append(f"- {int(bad_x.sum()):,} rows with a missing exogenous predictor (excluded: fixed.x; "
                               f"the predictors' distribution is not modelled)")
            use &= ~miss[exo].any(axis=1)
            no_y = int((use & miss[endo].all(axis=1)).sum()) if endo else 0
            if no_y:
                reasons.append(f"  (the analysis N includes {no_y:,} rows whose endogenous variables are all missing: "
                               f"lavaan keeps them because their predictors are observed; they carry no information "
                               f"on the outcomes)")
    use_np = use.to_numpy()
    an = data[use_np]
    analysis_n = int(use_np.sum())
    reasons.append(f"= analysis N {analysis_n:,} ({rule})")
    case_rows = [int(r) for r in rows[use_np]]
    case_groups = [str(x) for x in gl[use_np]] if o.group else [""] * analysis_n
    # per group
    per_group = []
    glabels = b.group_labels if o.group else [""]
    for lab in glabels:
        sel = (gl == lab).to_numpy() if o.group else np.ones(len(frame), bool)
        n_rows, n_use = int(sel.sum()), int((sel & use_np).sum())
        per_group.append({"group": lab, "rows": n_rows, "analysis_n": n_use,
                          "complete": int((sel & ~miss.any(axis=1).to_numpy()).sum())})
        if n_use < 2:
            issues.append(Issue("sem.data.empty_group" if o.group and n_use == 0 else "sem.data.too_few_rows",
                                "block", f"{lab or 'all rows'}: {n_use} usable rows", {"group": lab, "n": n_use}))
    # per variable
    variables = []
    for n in obs:
        col = an[n]
        v = {"name": n, "display": disp(n), "kind": b.kinds[n], "missing_view": int(miss[n].sum()),
             "missing_analysis": int(col.isna().sum()), "distinct": int(col.dropna().nunique())}
        variables.append(v)
        for lab in glabels:
            sel = (gl[use_np] == lab).to_numpy() if o.group else np.ones(analysis_n, bool)
            vals = col[sel].dropna()
            if len(vals) and vals.nunique() <= 1:
                issues.append(Issue("sem.data.zero_variance", "block", f"{disp(n)}" + (f" in group {lab}" if lab else "")
                                    + f" (every value {vals.iloc[0]!r})", {"variable": n, "group": lab}))
    # missing patterns (over the rows after filters / groups, before deletion)
    pat = miss.apply(lambda r: "".join("1" if x else "0" for x in r), axis=1) if len(miss) else pd.Series(dtype=str)
    counts = pat.value_counts()
    patterns = [{"pattern": p, "missing": [obs[i] for i, ch in enumerate(p) if ch == "1"], "rows": int(c)}
                for p, c in counts.head(MAX_PATTERNS).items()]
    # duplicate columns
    dups = []
    for i, a in enumerate(obs):
        for c in obs[i + 1:]:
            if _same(an[a], an[c]):
                dups.append([a, c])
                issues.append(Issue("sem.data.duplicate_columns", "block", f"{disp(a)} and {disp(c)}",
                                    {"variables": [a, c]}))
    # empty categories of ordered indicators
    empty_cats = []
    for n in obs:
        if b.kinds[n] != "ordered":
            continue
        for lab in glabels:
            sel = (gl[use_np] == lab).to_numpy() if o.group else np.ones(analysis_n, bool)
            present = set(an[n][sel].dropna().tolist())
            for code, clab in zip(b.levels[n], b.level_labels[n]):
                if code not in present:
                    empty_cats.append({"variable": n, "group": lab, "category": clab})
                    issues.append(Issue("sem.data.empty_category", "block",
                                        f"{disp(n)} category {clab!r}" + (f" in group {lab}" if lab else ""),
                                        {"variable": n, "group": lab, "category": clab}))
    # covariance matrix of the continuous variables (complete rows, per group)
    cont = [n for n in obs if b.kinds[n] == "continuous"]
    cov_rep = []
    if len(cont) >= 2:
        for lab in glabels:
            sel = (gl[use_np] == lab).to_numpy() if o.group else np.ones(analysis_n, bool)
            x = an[cont][sel].dropna().to_numpy(dtype=float)
            if len(x) <= len(cont):
                cov_rep.append({"group": lab, "rows": int(len(x)), "status": "too few complete rows"})
                if o.missing == "listwise":
                    issues.append(Issue("sem.data.not_positive_definite", "block",
                                        f"{len(x)} complete rows for {len(cont)} variables"
                                        + (f" in group {lab}" if lab else ""), {"group": lab}))
                continue
            cv = np.cov(x, rowvar=False)
            ev = np.linalg.eigvalsh(cv)
            # v170/fix2 (re-review F-14): judged on the CORRELATION matrix (free of the variables' units); a zero
            # variance is not positive definite (and is reported as such by the zero-variance check too)
            sd = np.sqrt(np.clip(np.diag(cv), 0.0, None))
            if (sd > 0).all():
                evr = np.linalg.eigvalsh(cv / np.outer(sd, sd))
                ok = bool(evr.min() > 1e-10 * max(evr.max(), 1e-300))
            else:
                evr, ok = np.array([0.0]), False
            cov_rep.append({"group": lab, "rows": int(len(x)), "min_eigenvalue": float(ev.min()),
                            "max_eigenvalue": float(ev.max()), "min_correlation_eigenvalue": float(evr.min()),
                            "status": "positive definite" if ok else "not positive definite"})
            if not ok:
                issues.append(Issue("sem.data.not_positive_definite", "block" if o.missing == "listwise" else "warn",
                                    f"smallest eigenvalue of the correlation matrix {evr.min():.3g}"
                                    + (f" in group {lab}" if lab else ""), {"group": lab}))
    # reverse-scored mapping (derived variables) and declared coding directions
    rev = []
    for n in obs:
        spec = ds.derived.get(n) if ds.is_derived(n) else None
        if spec is not None and spec.op == "reverse":
            rev.append({"variable": n, "source": spec.sources[0], "min": spec.params.get("min"),
                        "max": spec.params.get("max"), "rule": "min + max - x"})
        elif spec is not None and spec.op == "scale_score":
            rev.append({"variable": n, "source": ", ".join(spec.sources), "rule": "scale score (see its definition)"})
        cd = ds.var(n).coding_direction
        if cd:
            rev.append({"variable": n, "coding_direction": cd})
    return Preflight(imported, after_filters, view_n, missing_group, analysis_n, rule, reasons, per_group, variables,
                     patterns, int(len(counts)), dups, empty_cats, rev, cov_rep, issues, case_rows, case_groups)
