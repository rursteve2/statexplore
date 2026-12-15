"""v1.6.0 F09: side-by-side comparison of stored factor solutions, loading diagnostics, publication table and the
explicit user selection record (owner decisions D13 / D14; WS_EFA_NOTES.md 1.9).

Rules:
  - works only on STORED results (immutable): numbers are copied out of `result.values["supplement"]["factor"]`;
    nothing is refitted and no result is changed;
  - solutions are compared to a user-chosen reference after the permutation maximising sum |Tucker congruence|
    (exhaustive) and sign alignment; rotational indeterminacy means raw coefficients are not expected to be identical;
    an unmatched factor is shown, never forced;
  - "same sample" needs identical n, sample flow, matrix type and items; otherwise every comparison is labelled
    different-sample (`f09.compare.different_samples`) and N differences are flagged;
  - loading diagnostics use user-configurable DESCRIPTIVE thresholds (no universal cutoffs);
  - the selection is an explicit, reasoned, append-only record; items are never deleted automatically
    (`f09.auto_delete`).
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import itertools
import json
from dataclasses import asdict, dataclass, field
from typing import Any

import numpy as np

from ..core.refusals import Refused

SELECTION_PAYLOAD = "sx-factor-selection/1"
UNMATCHED_CONGRUENCE = 0.85


class CompareError(ValueError):
    pass


def _now() -> str:
    return _dt.datetime.now().isoformat(timespec="seconds")


@dataclass(frozen=True)
class Solution:
    result_id: str
    kind: str                       # fa_efa | fa_pca
    label: str
    items: tuple[str, ...]
    pattern: np.ndarray             # p x m (PCA: variable-component correlations of the kept components)
    structure: np.ndarray
    phi: np.ndarray
    communality: np.ndarray
    n: int | None
    sample_key: str
    matrix_label: str
    method: str
    rotation: str
    oblique: bool

    @property
    def m(self) -> int:
        return int(self.pattern.shape[1])

    def spec(self) -> dict[str, Any]:
        return {"result_id": self.result_id, "kind": self.kind, "method": self.method, "rotation": self.rotation,
                "factors": self.m, "matrix": self.matrix_label, "n": self.n, "items": list(self.items)}


def _mat(rows: Any) -> np.ndarray:
    return np.array([[float("nan") if v is None else float(v) for v in (r if isinstance(r, list) else [r])]
                     for r in rows], dtype=float)


def _sample_key(result: Any, sup: dict) -> str:
    flow = (getattr(result, "values", {}) or {}).get("sample_flow") or {}
    mat = sup.get("matrix") or {}
    body = {"n": getattr(result, "n_used", None), "flow": flow, "type": mat.get("label"), "items": mat.get("items")}
    return hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode("utf-8")).hexdigest()


def solution(result: Any) -> Solution:
    """The factor solution stored in a fa_efa / fa_pca result (copied; the result is not modified)."""
    sup = ((getattr(result, "values", {}) or {}).get("supplement") or {}).get("factor")
    if not isinstance(sup, dict) or result.kind not in ("fa_efa", "fa_pca"):
        raise CompareError(f"{getattr(result, 'title', result)!r} is not a stored PCA / EFA result")
    mat = sup.get("matrix") or {}
    items = tuple(mat.get("items") or [])
    if result.kind == "fa_efa":
        P = _mat(sup["pattern"])
        Phi = _mat(sup["phi"])
        lab = f"{sup['method'].upper()} {sup['m']}F, {sup['rotation']}"
        method, rot, obl = sup["method"], sup["rotation"], bool(sup.get("oblique"))
    else:
        k = int(sup.get("n_comp") or 0)
        P = _mat(sup["rotated"]) if sup.get("rotated") else _mat(sup["loadings_corr"])[:, :k]
        Phi = np.eye(P.shape[1])
        rot = "varimax" if sup.get("rotated") else "none"
        lab = f"PCA {P.shape[1]}C ({sup.get('basis')}), {rot}"
        method, obl = "pca", False
    S = P @ Phi
    h2 = np.sum(S * P, axis=1)
    return Solution(getattr(result, "id", "") or "", result.kind, lab, items, P, S, Phi, h2,
                    getattr(result, "n_used", None), _sample_key(result, sup), str(mat.get("label")), method, rot, obl)


# ------------------------------------------------------------------------------------------------ alignment

def congruence(A: np.ndarray, B: np.ndarray) -> np.ndarray:
    """Tucker congruence between the columns of A (p x a) and B (p x b)."""
    num = A.T @ B
    return num / np.sqrt(np.outer(np.sum(A ** 2, axis=0), np.sum(B ** 2, axis=0)))


@dataclass
class Alignment:
    order: list[int | None]          # for each reference factor: the matched column of the other solution (or None)
    signs: list[float]
    congruence: list[float | None]   # matched |congruence| per reference factor
    unmatched_other: list[int]       # columns of the other solution matched to no reference factor
    aligned: np.ndarray              # other's pattern permuted / reflected to the reference (NaN columns if unmatched)
    note: str = ""


def align(ref: np.ndarray, other: np.ndarray, threshold: float = UNMATCHED_CONGRUENCE) -> Alignment:
    """Best assignment of other's columns to ref's (maximum sum |congruence|, exhaustive over injective maps), then
    signs; a pair with |congruence| < threshold is reported as unmatched (never forced)."""
    C = congruence(ref, other)
    a, b = C.shape
    if max(a, b) > 9:
        raise CompareError("alignment is exhaustive: at most 9 factors per solution")
    best, best_map = -1.0, None
    if a <= b:
        for cols in itertools.permutations(range(b), a):
            s = sum(abs(C[i, j]) for i, j in enumerate(cols))
            if s > best + 1e-15:
                best, best_map = s, list(cols)
        mapping: list[int | None] = list(best_map)
    else:
        for rows in itertools.permutations(range(a), b):
            s = sum(abs(C[i, j]) for j, i in enumerate(rows))
            if s > best + 1e-15:
                best, best_map = s, list(rows)
        mapping = [None] * a
        for j, i in enumerate(best_map):
            mapping[i] = j
    order, signs, cong = [], [], []
    out = np.full((ref.shape[0], a), np.nan)
    for i, j in enumerate(mapping):
        if j is None or abs(C[i, j]) < threshold:
            order.append(None if j is None else j)
            signs.append(float("nan"))
            cong.append(None if j is None else float(abs(C[i, j])))
            continue
        s = 1.0 if C[i, j] >= 0 else -1.0
        order.append(j)
        signs.append(s)
        cong.append(float(abs(C[i, j])))
        out[:, i] = s * other[:, j]
    used = {j for i, j in enumerate(mapping) if j is not None and cong[i] is not None and cong[i] >= threshold}
    unmatched = [j for j in range(b) if j not in used]
    return Alignment(order, signs, cong, unmatched, out,
                     note="" if a == b else f"different numbers of factors ({a} vs {b}): extra factors are unmatched")


# ------------------------------------------------------------------------------------------------ diagnostics

@dataclass(frozen=True)
class Thresholds:
    """Descriptive, user-configurable display thresholds (NOT universal cutoffs)."""
    salient: float = 0.30
    low_communality: float = 0.20
    use: str = "pattern"            # pattern | structure

    def __post_init__(self) -> None:
        if not (0 < self.salient < 1 and 0 <= self.low_communality < 1):
            raise CompareError("thresholds must lie in (0, 1)")
        if self.use not in ("pattern", "structure"):
            raise CompareError("use must be 'pattern' or 'structure'")


def diagnostics(sol: Solution, th: Thresholds = Thresholds()) -> list[dict[str, Any]]:
    """Per item: salient factors, cross-loading, no salient loading, low communality (descriptive flags)."""
    M = sol.pattern if th.use == "pattern" else sol.structure
    out = []
    for i, item in enumerate(sol.items):
        row = M[i]
        sal = [j + 1 for j in range(sol.m) if abs(row[j]) >= th.salient]
        j = int(np.argmax(np.abs(row)))
        out.append({"item": item, "max_abs_loading": float(abs(row[j])), "primary_factor": j + 1,
                    "salient_factors": sal, "cross_loading": len(sal) >= 2, "no_salient": not sal,
                    "communality": float(sol.communality[i]),
                    "low_communality": bool(sol.communality[i] < th.low_communality),
                    "basis": th.use, "thresholds": {"salient": th.salient, "low_communality": th.low_communality}})
    return out


# ------------------------------------------------------------------------------------------------ comparison

def same_sample(a: Solution, b: Solution) -> bool:
    return a.sample_key == b.sample_key and a.n == b.n and a.items == b.items


def compare(solutions: list[Solution], reference: int = 0, th: Thresholds = Thresholds()) -> dict[str, Any]:
    """Side-by-side comparison against `solutions[reference]` (aligned; different samples labelled, never hidden)."""
    if len(solutions) < 2:
        raise CompareError("choose at least two stored solutions to compare")
    ref = solutions[reference]
    rows = []
    for k, s in enumerate(solutions):
        entry: dict[str, Any] = {"index": k, "spec": s.spec(), "label": s.label, "reference": k == reference,
                                 "same_sample": same_sample(ref, s), "n_difference": (None if s.n is None or ref.n is None
                                                                                     else s.n - ref.n),
                                 "diagnostics": diagnostics(s, th)}
        if s.items != ref.items:
            common = [i for i in ref.items if i in s.items]
            ia = [ref.items.index(i) for i in common]
            ib = [s.items.index(i) for i in common]
            al = align(ref.pattern[ia], s.pattern[ib])
            entry["items_note"] = f"different item sets: aligned on {len(common)} common items"
        else:
            al = align(ref.pattern, s.pattern)
        entry["alignment"] = {"order": al.order, "signs": al.signs, "congruence": al.congruence,
                              "unmatched_other": al.unmatched_other, "note": al.note,
                              "aligned_pattern": al.aligned.tolist()}
        if not entry["same_sample"]:
            entry["refusal"] = Refused("f09.compare.different_samples",
                                       f"n = {s.n} vs n = {ref.n} (reference)").as_dict()
            entry["label_note"] = "Descriptive side-by-side (different samples): not a same-sample comparison"
        rows.append(entry)
    return {"reference": reference, "thresholds": asdict(th), "solutions": rows,
            "note": ("Factor order and signs are arbitrary and rotations are not unique: solutions are compared after "
                     "permutation / sign alignment; congruence < 0.85 is shown as unmatched.")}


def publication_table(sol: Solution) -> dict[str, Any]:
    """Rows of a publication table: pattern (and structure when oblique), communality / uniqueness, Phi, metadata."""
    fac = [f"{'PC' if sol.kind == 'fa_pca' else 'F'}{j + 1}" for j in range(sol.m)]
    rows = []
    for i, item in enumerate(sol.items):
        r = {"item": item}
        r.update({f"{f} pattern" if sol.oblique else f: float(sol.pattern[i, j]) for j, f in enumerate(fac)})
        if sol.oblique:
            r.update({f"{f} structure": float(sol.structure[i, j]) for j, f in enumerate(fac)})
        r["communality"] = float(sol.communality[i])
        r["uniqueness"] = float(1 - sol.communality[i])
        rows.append(r)
    return {"columns": list(rows[0]), "rows": rows, "phi": sol.phi.tolist() if sol.oblique else None,
            "factors": fac, "meta": {"matrix": sol.matrix_label, "n": sol.n, "method": sol.method,
                                     "rotation": sol.rotation, "kind": "principal components" if sol.kind == "fa_pca"
                                     else "common factors"},
            "notes": ("Pattern coefficients and structure coefficients are labelled; Phi = factor correlations. "
                      + ("Components (PCA) are not common factors. " if sol.kind == "fa_pca" else "")
                      + "Signs and order of factors are arbitrary.")}


# ------------------------------------------------------------------------------------------------ selection (D13/D14)

@dataclass
class FactorSelection:
    """The user's explicit selection (factor count, extraction, rotation, matrix, retained items), append-only."""
    items_pool: tuple[str, ...]
    entries: list[dict[str, Any]] = field(default_factory=list)

    @property
    def current(self) -> dict[str, Any] | None:
        return self.entries[-1] if self.entries else None

    def select(self, chosen: Solution, *, items: list[str], reason: str, confirmed: bool,
               evidence: dict[str, Any] | None = None) -> dict[str, Any]:
        if not confirmed:
            raise CompareError("the selection was not confirmed: nothing is recorded until you confirm it")
        if not reason.strip():
            raise CompareError("state the reason for this selection (kept in the history)")
        unknown = [i for i in items if i not in self.items_pool]
        if unknown:
            raise CompareError(f"items not in the item pool: {unknown}")
        if len(set(items)) != len(items) or len(items) < 2:
            raise CompareError("choose at least two distinct items")
        prev = set(self.current["items"]) if self.current else set(self.items_pool)
        entry = {"at": _now(), "number": len(self.entries) + 1, "solution": chosen.spec(), "label": chosen.label,
                 "factors": chosen.m, "method": chosen.method, "rotation": chosen.rotation,
                 "matrix": chosen.matrix_label, "items": list(items), "removed": [i for i in prev if i not in items],
                 "reason": reason.strip(), "confirmed_by_user": True, "evidence": dict(evidence or {})}
        entry["digest"] = hashlib.sha256(json.dumps({k: entry[k] for k in ("number", "solution", "items", "reason")},
                                                    sort_keys=True).encode("utf-8")).hexdigest()
        self.entries.append(entry)
        return dict(entry)

    @staticmethod
    def auto_delete(*_a: Any, **_k: Any) -> None:
        raise Refused("f09.auto_delete", "an automatic item-deletion rule was requested")

    def to_dict(self) -> dict[str, Any]:
        return {"payload": SELECTION_PAYLOAD, "items_pool": list(self.items_pool), "entries": list(self.entries)}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "FactorSelection":
        if d.get("payload") != SELECTION_PAYLOAD:
            raise CompareError(f"unsupported factor-selection payload {d.get('payload')!r} (this version reads "
                               f"{SELECTION_PAYLOAD}); nothing was read")
        sel = cls(tuple(d["items_pool"]), [])
        for e in d["entries"]:
            dig = hashlib.sha256(json.dumps({k: e[k] for k in ("number", "solution", "items", "reason")},
                                            sort_keys=True).encode("utf-8")).hexdigest()
            if dig != e.get("digest"):
                raise CompareError(f"selection entry {e.get('number')}: digest mismatch (damaged payload)")
            sel.entries.append(dict(e))
        return sel


def scale_step_evidence(selection: FactorSelection) -> dict[str, Any]:
    """Evidence for the Scale Development Assistant's factor-analysis step (workstream B, R10):
    `assistant.attach("factor", **scale_step_evidence(sel))`. Diagnostics only: the assistant still requires the user
    to confirm the step and any new scale version (items are never removed by this call)."""
    cur = selection.current
    if cur is None:
        raise CompareError("no factor selection has been made yet")
    return {"reviewed": cur["solution"].get("result_id", ""), "factor_selection": {
        "payload": SELECTION_PAYLOAD, "number": cur["number"], "digest": cur["digest"], "label": cur["label"],
        "factors": cur["factors"], "method": cur["method"], "rotation": cur["rotation"], "matrix": cur["matrix"],
        "items": list(cur["items"]), "removed_by_user": list(cur["removed"]), "reason": cur["reason"]}}
