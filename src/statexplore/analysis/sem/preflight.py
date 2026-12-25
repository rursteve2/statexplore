"""Data preflight of a bound SEM model: what will be analysed, and why the analysis N differs from the imported N.

Nothing is dropped, merged or recoded here or later without being listed: the engine refuses a fit whose actual lavaan
sample differs from the preflight sample (engine._check_sample). Blocking issues (zero variance, duplicate columns, a
non-positive-definite covariance matrix, an empty declared category of an ordered indicator, an empty group, too few
rows) stop the fit with a typed refusal; the report itself is always available for preview.

v171/pre: item coverage (observed values per item, group and pair; AUD170-001) is reported and judged separately from
complete-row counts, and every matrix diagnostic runs on internally rescaled COPIES of the columns, so the units of a
variable can neither break it nor look like a singularity (AUD170-002). The analysed data are never rescaled.
"""
from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from . import coverage as COV
from .binding import Binding
from .refusals import lookup

PREFLIGHT_SCHEMA = "sx-sem-preflight/1"
MAX_PATTERNS = 25
MAX_NAMED = 8               # names listed in one message
LOW_COVERAGE = 0.10         # lavaan's own coverage warning level
# v171/pre: standard deviations against the exactly rescaled fit (WS_PRE_NOTES.md). SD_RANGE: outside it the pinned lavaan
# stops, does not converge or converges to a wrong solution (refused). SD_SE_RANGE: inside it z statistics agree within
# 0.3 %; outside, the numerically differentiated information is wrong by up to 100 % without any message (the standard
# errors are withheld). Exogenous predictors (fixed.x) have no estimated variance: only SD_RANGE applies.
SD_RANGE = (5e-5, 2e5)
SD_SE_RANGE = (5e-3, 1e4)
SD_CAUTION = (1e-2, 1e3)
SD_RATIO_CAUTION = 1e3
SINGULAR_TOL = 1e-10        # smallest / largest eigenvalue of a correlation matrix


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
    # ---- v171/pre ----
    item_coverage: list[dict[str, Any]] = field(default_factory=list)    # observed values per group and item
    pair_coverage: list[dict[str, Any]] = field(default_factory=list)    # least covered pair, unobserved pairs per group
    identification: dict[str, Any] | None = None    # only with an unobserved item / pair (coverage.identification)
    scales: list[dict[str, Any]] = field(default_factory=list)           # standard deviation per variable

    @property
    def blocked(self) -> bool:
        return any(i.severity == "block" for i in self.issues)

    @property
    def saturated_unavailable(self) -> bool:
        """The unrestricted (saturated) model has moments without data: the model may be estimable, but no test or fit
        index against the saturated model exists (engine.build_body fits without it)."""
        return self.identification is not None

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


COVERAGE_RIDS = ("sem.data.item_not_observed_constrained", "sem.data.pair_not_observed_identified",
                 "sem.data.low_item_coverage")
SCALE_RIDS = ("sem.data.scale_se_unreliable", "sem.data.scale_caution")


def coverage_notes(pre: "Preflight") -> list[str]:
    """The coverage and unit warnings for the result messages (a warning of the preflight is never only a preview)."""
    return [f"{lookup(i.rid).reason[0].upper()}{lookup(i.rid).reason[1:]}: {i.detail}. {lookup(i.rid).alternative[0].upper()}"
            f"{lookup(i.rid).alternative[1:]}. [{i.rid}]"
            for i in pre.issues if i.severity == "warn" and i.rid in COVERAGE_RIDS + SCALE_RIDS]


def uncovered(pre: "Preflight") -> list[str]:
    """The absent items / pairs of a model that is identified without them (details of their warnings)."""
    return [i.detail for i in pre.issues if i.rid in COVERAGE_RIDS[:2]]


def coverage_lines(pre: dict[str, Any]) -> list[str]:
    """Item coverage of a stored preflight as text lines (narrative, exports): every item that is not complete, per
    group. [] for results made before v1.7.1 (no coverage recorded)."""
    cov = pre.get("item_coverage") or []
    if not cov:
        return []
    out = []
    for g in dict.fromkeys(c["group"] for c in cov):
        part = [c for c in cov if c["group"] == g]
        head = f"Item coverage{f' in group {g}' if g else ''}: "
        gaps = [f"{c['display']} {c['observed']:,} of {c['rows']:,}" for c in part if c["observed"] < c["rows"]]
        out.append(head + (("observed values " + ", ".join(gaps) + ("; the other items complete" if len(gaps) < len(part)
                                                                   else "")) if gaps else
                           f"every item observed in all {part[0]['rows']:,} rows") + ".")
    for p in pre.get("pair_coverage") or []:
        if p.get("unobserved_pairs"):
            out.append("Never observed together" + (f" in group {p['group']}" if p["group"] else "") + ": "
                       + _names([" and ".join(x) for x in p["unobserved_pairs"]]) + ".")
    return out


def _names(xs: list[str]) -> str:
    return ", ".join(xs[:MAX_NAMED]) + (f" and {len(xs) - MAX_NAMED} more" if len(xs) > MAX_NAMED else "")


def scaled(x: np.ndarray) -> np.ndarray:
    """Columns divided by their largest absolute value and centred: diagnostics only, finite for every finite input."""
    top = np.abs(x).max(axis=0) if len(x) else np.ones(x.shape[1])
    z = x / np.where(top > 0, top, 1.0)
    return z - z.mean(axis=0) if len(z) else z


def correlation(x: np.ndarray) -> np.ndarray | None:
    """Correlation matrix, independent of the columns' units; None when a column is constant."""
    z = scaled(x)
    n = np.sqrt((z ** 2).sum(axis=0))
    if not (n > 0).all():
        return None
    z = z / n
    return z.T @ z


def std_dev(v: np.ndarray) -> float:
    """Sample SD computed on the rescaled column (0 / inf only when the SD itself is outside the number range)."""
    if len(v) < 2:
        return 0.0
    top = float(np.abs(v).max())
    if top == 0:
        return 0.0
    with np.errstate(over="ignore", under="ignore"):
        return float(np.float64(np.std(v / top, ddof=1)) * np.float64(top))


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
        if n_rows:                   # v171/pre: name the item, not only the empty sample its absence causes
            for n in obs if o.missing == "listwise" else m.exogenous_observed():
                if miss[n].to_numpy()[sel].all():
                    issues.append(Issue("sem.data.item_not_observed", "block", f"{disp(n)}" + (f" in group {lab}" if lab
                                        else "") + f" (0 of {n_rows:,} values observed; every row is excluded: "
                                        + ("listwise deletion)" if o.missing == "listwise" else "missing predictor)"),
                                        {"variable": n, "group": lab, "observed": 0, "rows": n_rows}))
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
    # v171/pre (AUD170-001): observed values per item and pair; what a gap means for the model
    item_cov, pair_cov, ident = _coverage(b, obs, disp, glabels, gl, miss, use_np, issues)
    scales = _scales(b, obs, disp, glabels, gl[use_np], an, issues)
    # missing patterns (over the rows after filters / groups, before deletion)
    pat = miss.apply(lambda r: "".join("1" if x else "0" for x in r), axis=1) if len(miss) else pd.Series(dtype=str)
    counts = pat.value_counts()
    patterns = [{"pattern": p, "missing": [obs[i] for i, ch in enumerate(p) if ch == "1"], "rows": int(c)}
                for p, c in counts.head(MAX_PATTERNS).items()]
    # duplicate columns (whole sample, else v171/pre: within a group, also when the two items are missing on different
    # rows: identical on every row where both are observed)
    dups = []
    for i, a in enumerate(obs):
        for c in obs[i + 1:]:
            if _same(an[a], an[c]) and an[a].notna().any():
                dups.append([a, c])
                issues.append(Issue("sem.data.duplicate_columns", "block", f"{disp(a)} and {disp(c)}",
                                    {"variables": [a, c]}))
                continue
            for lab in glabels:
                sel = (gl[use_np] == lab).to_numpy() if o.group else np.ones(analysis_n, bool)
                if _duplicate(an[a][sel], an[c][sel]):
                    dups.append([a, c])
                    issues.append(Issue("sem.data.duplicate_columns", "block", f"{disp(a)} and {disp(c)}"
                                        + (f" in group {lab}" if lab else ""), {"variables": [a, c], "group": lab}))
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
            where = f" in group {lab}" if lab else ""
            if not np.isfinite(x).all():             # infinite values: refused by the unit check (_scales)
                cov_rep.append({"group": lab, "rows": int(len(x)), "status": "not computed (infinite values)"})
                continue
            if len(x) <= len(cont):
                cov_rep.append({"group": lab, "rows": int(len(x)), "status": "too few complete rows"})
                if o.missing == "listwise":
                    issues.append(Issue("sem.data.not_positive_definite", "block",
                                        f"{len(x)} complete rows for {len(cont)} variables{where}", {"group": lab}))
                else:                       # FIML needs no complete rows: collinear pairs on their common rows
                    for i, j in _collinear_pairs(an[cont][sel]):
                        issues.append(Issue("sem.data.not_positive_definite", "warn",
                                            f"{disp(cont[i])} and {disp(cont[j])} are perfectly correlated on the rows "
                                            f"where both are observed{where}",
                                            {"group": lab, "variables": [cont[i], cont[j]]}))
                continue
            # v170/fix2 (re-review F-14) judged the CORRELATION matrix (free of units); v171/pre (AUD170-002): it is
            # computed from rescaled columns, so 1e200 cannot overflow and 1e-200 cannot vanish. A constant column is
            # the zero-variance check's finding (blocking), and its matrix is not positive definite.
            R = correlation(x)
            if R is not None:
                evr, vec = np.linalg.eigh(R)
                ok = bool(evr.min() > SINGULAR_TOL * evr.max())
                involved = [cont[i] for i in range(len(cont)) if abs(vec[i, 0]) > 1e-3]
            else:
                evr, ok = np.array([0.0]), False
                involved = [cont[i] for i in range(len(cont)) if len(np.unique(x[:, i])) == 1]
            cov_rep.append({"group": lab, "rows": int(len(x)), "min_correlation_eigenvalue": float(evr.min()),
                            "max_correlation_eigenvalue": float(evr.max()),
                            "status": "positive definite" if ok else "not positive definite"})
            if not ok:
                issues.append(Issue("sem.data.not_positive_definite", "block" if o.missing == "listwise" else "warn",
                                    f"smallest eigenvalue of the correlation matrix {evr.min():.3g}{where}; variables "
                                    f"involved: {_names([disp(n) for n in involved])}",
                                    {"group": lab, "variables": involved}))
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
                     patterns, int(len(counts)), dups, empty_cats, rev, cov_rep, issues, case_rows, case_groups,
                     item_cov, pair_cov, ident, scales)


# ---- v171/pre helpers ------------------------------------------------------------------------------------------------

def _duplicate(a: pd.Series, b: pd.Series) -> bool:
    """Identical (non-constant) values on every row where both are observed: the same missing rows, or at least ten
    common rows when the two items are missing on different rows."""
    both = (a.notna() & b.notna()).to_numpy()
    n = int(both.sum())
    if n < 2 or (n < 10 and not np.array_equal(a.isna().to_numpy(), b.isna().to_numpy())):
        return False
    x = a.to_numpy()[both]
    return bool(np.array_equal(x, b.to_numpy()[both])) and len(pd.unique(x)) > 1


def _collinear_pairs(d: pd.DataFrame) -> list[tuple[int, int]]:
    x = d.to_numpy(dtype=float)
    out = []
    for i in range(x.shape[1]):
        for j in range(i + 1, x.shape[1]):
            y = x[:, [i, j]][np.isfinite(x[:, [i, j]]).all(axis=1)]
            R = correlation(y) if len(y) >= 3 else None
            if R is not None and 1.0 - abs(R[0, 1]) <= SINGULAR_TOL:
                out.append((i, j))
    return out


def _coverage(b: Binding, obs: list[str], disp: Any, glabels: list[str], gl: pd.Series, miss: pd.DataFrame,
              use: np.ndarray, issues: list[Issue]) -> tuple[list[dict[str, Any]], list[dict[str, Any]],
                                                            dict[str, Any] | None]:
    """Observed values per item (FIML: of the analysed rows; listwise: of the rows before deletion) and pair. FIML
    gaps are judged by identification: a free parameter that no observed moment informs is refused with its name; a
    model that stays identified through its constraints is allowed with a warning."""
    fiml = b.model.options.missing == "fiml"
    grouped = bool(b.model.options.group)
    seen = ~miss.to_numpy()
    items, pairs = [], []
    item_ok, pair_ok = np.ones((len(glabels), len(obs)), bool), np.ones((len(glabels), len(obs), len(obs)), bool)
    judged = fiml
    for g, lab in enumerate(glabels):
        sel = (gl == lab).to_numpy() if grouped else np.ones(len(miss), bool)
        if fiml:
            sel = sel & use
        x = seen[sel].astype(np.int64)
        rows, n = len(x), x.sum(axis=0) if len(x) else np.zeros(len(obs), int)
        for i, v in enumerate(obs):
            items.append({"group": lab, "variable": v, "display": disp(v), "rows": rows, "observed": int(n[i])})
        if rows < 2:
            judged = False                   # the empty / too small group is refused as such
            continue
        both = x.T @ x
        item_ok[g], pair_ok[g] = n > 0, both > 0
        low = [(int(both[i, j]), obs[i], obs[j]) for i in range(len(obs)) for j in range(i)]
        rec: dict[str, Any] = {"group": lab, "rows": rows, "complete_rows": int(x.all(axis=1).sum()),
                               "unobserved_pairs": [[disp(obs[i]), disp(obs[j])] for i in range(len(obs))
                                                    for j in range(i + 1, len(obs))
                                                    if both[i, j] == 0 and n[i] and n[j]]}
        if low:
            m = min(low, key=lambda t: t[0])
            rec.update(least_pair=[disp(m[2]), disp(m[1])], least_pair_rows=m[0])
        pairs.append(rec)
        if fiml:
            for i, v in enumerate(obs):
                if 0 < n[i] < LOW_COVERAGE * rows:
                    issues.append(Issue("sem.data.low_item_coverage", "warn", f"{disp(v)}: {n[i]:,} of {rows:,} values "
                                        f"observed" + (f" in group {lab}" if lab else ""),
                                        {"variable": v, "group": lab, "observed": int(n[i]), "rows": rows}))
    if not judged or (item_ok.all() and pair_ok.all()):
        return items, pairs, None
    ident = COV.identification(b.model, glabels, item_ok, pair_ok)
    size = {p["group"]: p["rows"] for p in pairs}
    bad_items = bool(ident["other"])
    for it in ident["items"]:
        lab, v = it["group"], it["variable"]
        lost = it["parameters"]
        bad_items |= bool(lost)
        what = f"{disp(v)}" + (f" in group {lab}" if lab else "") + f" (0 of {size[lab]:,} values observed)"
        facts = {"variable": v, "group": lab, "observed": 0, "rows": size[lab], "parameters": lost}
        if lost:
            issues.append(Issue("sem.data.item_not_observed", "block", f"{what}; not identified: {_names(lost)}", facts))
        else:
            issues.append(Issue("sem.data.item_not_observed_constrained", "warn", what, facts))
    if ident["other"]:
        issues.append(Issue("sem.data.item_not_observed", "block", "the absent items together leave these parameters "
                            f"not identified: {_names(ident['other'])}",
                            {"variable": "", "group": "", "parameters": ident["other"]}))
    for p in pairs:
        if p["unobserved_pairs"]:
            what = _names([" and ".join(x) for x in p["unobserved_pairs"]]) + (f" in group {p['group']}" if p["group"]
                                                                              else "")
            facts = {"group": p["group"], "pairs": p["unobserved_pairs"], "parameters": ident["pairs"]}
            if ident["pairs"]:
                issues.append(Issue("sem.data.pair_not_observed", "block",
                                    f"{what}; not identified: {_names(ident['pairs'])}", facts))
            elif not bad_items:
                issues.append(Issue("sem.data.pair_not_observed_identified", "warn", what, facts))
    opts = b.model.options
    needs = "bootstrap intervals" if opts.bootstrap else ("the robust standard errors and scaled test of MLR (choose ML)"
                                                          if opts.estimator != "ML" else "")
    if needs and not any(i.severity == "block" for i in issues):
        issues.append(Issue("sem.data.no_saturated_model", "block", needs, {}))
    return items, pairs, ident


def _scales(b: Binding, obs: list[str], disp: Any, glabels: list[str], groups: pd.Series, an: pd.DataFrame,
            issues: list[Issue]) -> list[dict[str, Any]]:
    """Standard deviation of every continuous variable per group, and the range the engine was verified for."""
    exo = set(b.model.exogenous_observed())
    out = []
    for n in obs:
        if b.kinds[n] != "continuous":
            continue
        for lab in glabels:
            v = an[n][(groups == lab).to_numpy()] if lab else an[n]
            v = v.dropna().to_numpy(dtype=float)
            if np.isinf(v).any():
                out.append({"group": lab, "variable": n, "display": disp(n), "largest": float("inf"), "sd": None,
                            "supported": False})
                continue
            if len(v) < 2 or len(np.unique(v)) < 2:
                continue                     # no observations / zero variance: reported by their own checks
            sd = std_dev(v)
            lo, hi = SD_RANGE
            out.append({"group": lab, "variable": n, "display": disp(n), "largest": float(np.abs(v).max()),
                        "sd": sd if np.isfinite(sd) else None, "supported": bool(lo <= sd <= hi)})
    for n in obs:
        bad = [s for s in out if s["variable"] == n and not s["supported"]]
        if bad:
            s = bad[0]
            lo, hi = SD_RANGE
            sd = "above the number range" if s["sd"] is None else f"{s['sd']:.3g}"
            issues.append(Issue("sem.data.scale_unsupported", "block", f"{disp(n)}"
                                + (f" in group {s['group']}" if s["group"] else "")
                                + f" (standard deviation {sd}, largest absolute value {s['largest']:.3g}; supported "
                                  f"standard deviations {lo:g} to {hi:,.0f})",
                                {"variable": n, "group": s["group"], "sd": s["sd"], "largest": s["largest"]}))
    est = [s for s in out if s["variable"] not in exo and s["supported"]]
    off = [s for s in est if not SD_SE_RANGE[0] <= s["sd"] <= SD_SE_RANGE[1]]
    for n in dict.fromkeys(s["variable"] for s in off):
        s = next(x for x in off if x["variable"] == n)
        issues.append(Issue(SCALE_RIDS[0], "warn", f"{s['display']}" + (f" in group {s['group']}" if s["group"] else "")
                            + f" (standard deviation {s['sd']:.3g}; verified range {SD_SE_RANGE[0]:g} to "
                              f"{SD_SE_RANGE[1]:,.0f})", {"variable": n, "group": s["group"], "sd": s["sd"]}))
    if est and not off and all(s["supported"] for s in out):
        a, z = min(est, key=lambda s: s["sd"]), max(est, key=lambda s: s["sd"])
        if a["sd"] < SD_CAUTION[0] or z["sd"] > SD_CAUTION[1] or z["sd"] / a["sd"] >= SD_RATIO_CAUTION:
            issues.append(Issue(SCALE_RIDS[1], "warn", f"standard deviations from {a['sd']:.3g} ({a['display']}) to "
                                f"{z['sd']:.3g} ({z['display']})", {"variables": [a["variable"], z["variable"]]}))
    return out
