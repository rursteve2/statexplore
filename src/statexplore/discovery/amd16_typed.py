"""v1.6.0 integration round 3: typed records (schema sx-typed-result/0.12) of the Structured Model Discovery workspace
kinds amd_structured_search (V01) and amd_structured_validation (V02 / V03).

Both are WORKSPACE kinds: they have no Analysis Builder spec, hence no core.registry row and no `options`. Their
Capability is declared here (core.typed_result.TypedKind(capability=...)) and their request identity is the stored
spec (inputs "spec"; validation also the validated models), so the record's test ID changes with the search / validation
specification exactly as registry options do for the other kinds.

Record bodies are built from the stored numeric payload only (values["search"] / values["validation"]), never from
display text; a non-numeric criterion or metric is refused (TypedResultError). verify_stored re-derives the body from
the stored result and compares facts, so an edited stored record (or a record of another search) is refused.
"""
from __future__ import annotations

import math
from typing import Any

from .amd16 import KIND_SEARCH, LIMITATIONS
from .amd16_cv import KIND_VALIDATION

_NUM = (int, float)


def _num(v: Any, what: str) -> float | None:
    from ..core.typed_result import TypedResultError

    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, _NUM) or not math.isfinite(float(v)):
        raise TypedResultError(f"non-numeric or non-finite {what}: {v!r}")
    return float(v)


def capabilities() -> dict[str, Any]:
    from ..core.effects import FeatureStatus
    from ..core.registry import Capability, _ops

    U = FeatureStatus.IMPLEMENTED_UNVERIFIED
    fam = "Automated model discovery (structured mixed / longitudinal models)"
    return {
        KIND_SEARCH: Capability(
            "V01", KIND_SEARCH, U, fam,
            design="declared roster of structured mixed / growth models (deterministic axis order) on one analysed sample",
            roles={"outcome": "declared by the roster", "subject": "identifier", "time": "numeric with units"},
            estimator="each candidate fitted by the structured mixed-model route (lme4 / ordinal / mmrm / nlme), ML "
                      "unless the fixed part is identical (REML)",
            engine="R lme4 / ordinal / mmrm / nlme (analysis.mixed_struct)", inference="none (descriptive ranking)",
            estimand="ranking of the fitted candidates by AIC or BIC within one likelihood on identical rows",
            sample_policy="listwise complete cases on every roster variable (identical for every candidate)",
            packages=("lme4", "lmerTest", "ordinal", "mmrm", "nlme"), operations=_ops(),
            contract_id="CON-V01", reference_candidates=("PF125", "PF127"), limitations=LIMITATIONS),
        KIND_VALIDATION: Capability(
            "V02", KIND_VALIDATION, U, fam,
            design="grouped / time-aware / crossed held-out validation of a fixed candidate or the whole selection "
                   "pipeline; training-only preprocessing and imputation inside each part (V03)",
            roles={"outcome": "declared by the model", "unit": "identifier"},
            estimator="each training part refitted by the candidate's structured route; predictions in Python from the "
                      "returned parameters",
            engine="R lme4 / ordinal / mmrm (+ mice for training-only imputation)", inference="none (prediction error)",
            estimand="held-out prediction metrics per part and pooled over parts (observation-weighted)",
            sample_policy="complete cases on every model variable; partitions by unit before any fit",
            packages=("lme4", "lmerTest", "ordinal", "mmrm", "nlme", "MASS", "mice"), operations=_ops(),
            contract_id="CON-V02", reference_candidates=("PF125", "PF126"),
            limitations=("calibrated targets only (OWN-160-09): GLMM validation refused; CLMM / mmrm new clusters only",
                         "observation-weighted pooled metrics (no unit-weighted metric)")),
    }


def _search_body(result: Any, cap: Any, _opts: dict) -> dict[str, Any]:
    from ..core.typed_result import TypedResultError

    rec = result.values.get("search")
    if not isinstance(rec, dict) or rec.get("schema") != "sx-amd-structured-search/1":
        raise TypedResultError(f"{result.kind}: no stored search record")
    cands = []
    for r in rec.get("roster") or []:
        cands.append({"idx": int(r["idx"]), "label": r.get("label"), "engine": r.get("engine"),
                      "approximation": r.get("approximation"), "status": r.get("status"),
                      "refusal_id": r.get("refusal_id"), "model_digest": r.get("model_digest"),
                      "logLik": _num(r.get("logLik"), "logLik"), "k": _num(r.get("k"), "k"),
                      "AIC": _num(r.get("AIC"), "AIC"), "BIC": _num(r.get("BIC"), "BIC"),
                      "n": _num(r.get("n"), "n"), "rows_digest": r.get("rows_digest"),
                      "singular": r.get("singular"), "converged": r.get("converged")})
    rk = rec.get("ranking") or {}
    order = [{"rank": int(o["rank"]), "idx": int(o["idx"]), "criterion": _num(o["criterion"], "criterion"),
              "delta": _num(o["delta"], "delta")} for o in rk.get("order") or []]
    return {"sample": {"n": rec["data"].get("n"), "rows_digest": rec["data"].get("rows_digest"),
                       "rule": rec["data"].get("sample_rule"), "data_signature": rec["data"].get("signature")},
            "estimand": {"quantity": cap.estimand, "objective": rec.get("objective"), "rule": rk.get("rule"),
                         "roster": rec.get("roster_kind"), "roster_digest": rec.get("roster_digest"),
                         "order_rule": rec.get("order_rule"), "seed": rec.get("seed")},
            "effects": cands,
            "ranking": {"selected": rk.get("selected"), "order": order,
                        "refusal": (rk.get("refusal") or {}).get("id")},
            "diagnostics": [{"check": "counts", **rec.get("counts", {})}]}


def _validation_body(result: Any, cap: Any, _opts: dict) -> dict[str, Any]:
    from ..core.typed_result import TypedResultError

    rec = result.values.get("validation")
    if not isinstance(rec, dict) or rec.get("schema") is None or "metrics" not in rec:
        raise TypedResultError(f"{result.kind}: no stored validation record")
    mets = []
    for m in rec.get("metrics") or []:
        row = {}
        for k, v in m.items():     # an undefined metric (NaN, e.g. R-squared of a constant part) is stored as None
            if isinstance(v, _NUM) and not isinstance(v, bool):
                v = float(v) if math.isfinite(float(v)) else None
            row[k] = v
        mets.append(row)
    spec = rec.get("spec") or {}
    return {"sample": {"n": result.n_used, "rule": result.missing_data,
                       "data_signature": rec.get("data_signature")},
            "estimand": {"quantity": cap.estimand, "target": rec.get("target"), "pipeline": rec.get("pipeline"),
                         "metric_kind": rec.get("metric_kind"), "partition_digest": rec.get("partition_digest"),
                         "k": spec.get("k"), "repeats": spec.get("repeats"), "seed": spec.get("seed"),
                         "candidates": rec.get("candidates")},
            "effects": mets,
            "diagnostics": [{"check": "counts", **(rec.get("counts") or {})},
                            *({"check": "failed part", **f} for f in rec.get("failures") or [])]}


def typed_kinds() -> dict[str, Any]:
    from ..core.typed_result import TypedKind

    caps = capabilities()
    meta = {"estimand": ("quantity",)}
    return {KIND_SEARCH: TypedKind(_search_body, meta, capability=caps[KIND_SEARCH], request_keys=("spec",)),
            KIND_VALIDATION: TypedKind(_validation_body, meta, capability=caps[KIND_VALIDATION],
                                       request_keys=("spec", "models"))}
