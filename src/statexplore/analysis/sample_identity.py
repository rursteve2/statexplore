"""Sample identity of survey and validation results (EXT-A4-07 / REQ-11, Alpha.6).

Survey and validation results have no fit identity or plot data; the Studio draws their stored tables. Each such
result now records, from the R run itself, `values["sample_identity"]` (schema 1):

  n          the analysed n (equals the result's n used);
  rows       SHA-256 of the analysed rows' names in canonical order (numeric row names ascending), written exactly as the
             fit identity's row fingerprint (`sx_put_txt`);
  partition  validation only: SHA-256 of the canonical rows followed by each row's fold (cross-validation: the fold
             number, or the occasion position of a temporal split) or of the training rows followed by the test rows
             (holdout).

The R lines are appended to the analysis script (the recorded script is exactly what ran); a failure never costs the
result: the identity is then absent, and the Studio refuses to draw the result (stated).
"""
from __future__ import annotations

from typing import Any

SCHEMA = 1

_HELPER = ("sx_si_o <- function(rn) { rid <- suppressWarnings(as.numeric(rn)); if (anyNA(rid)) order(rn) else "
           "order(rid) }\n"
           "sx_si_rows <- function(rn) sx_sha_raw(function(con) sx_put_txt(con, rn[sx_si_o(rn)]))\n")

_R = {
    "cross_validation": (
        "sx_result$sample_identity <- tryCatch(local({ rn <- rownames(sx_d); o <- sx_si_o(rn)\n"
        "  f <- @FOLD@\n"
        "  list(schema = 1L, n = nrow(sx_d), rows = sx_si_rows(rn), partition = sx_sha_raw(function(con) {\n"
        "    sx_put_txt(con, rn[o]); sx_put_num(con, f[o]) })) }), error = function(e) NULL)\n"),
    "holdout_evaluation": (
        "sx_result$sample_identity <- tryCatch(local({ a <- rownames(sx_train); b <- rownames(sx_test)\n"
        "  list(schema = 1L, n = nrow(sx_test), rows = sx_si_rows(b), partition = sx_sha_raw(function(con) {\n"
        "    sx_put_txt(con, a[sx_si_o(a)]); sx_put_txt(con, b[sx_si_o(b)]) })) }), error = function(e) NULL)\n"),
    "prediction_uncertainty": (
        "sx_result$sample_identity <- tryCatch(list(schema = 1L, n = nrow(sx_d), rows = sx_si_rows(rownames(sx_d))),\n"
        "  error = function(e) NULL)\n"),
    "survey": (
        "sx_result$sample_identity <- tryCatch(list(schema = 1L, n = sum(sx_keep),\n"
        "  rows = sx_si_rows(rownames(sx_dd)[sx_keep])), error = function(e) NULL)\n"),
}


def r_lines(kind: str, scheme: str | None = None) -> str:
    """The R lines that record the sample identity of a `kind` result ('' when none is defined). Cross-validation:
    the fold vector of THIS script's scheme (`sx_fold`; a temporal split: the occasion position `sx_pos`), never an
    object left in the worker by another run."""
    if kind not in _R:
        return ""
    return ("\n# ---- StatExplore: sample identity of this result (analysed rows, n, partition) ----\n" + _HELPER
            + _R[kind].replace("@FOLD@", "sx_pos" if scheme == "temporal" else "sx_fold"))


def parse(raw: Any) -> dict[str, Any] | None:
    """The `sample_identity` returned by R, flattened, or None."""
    if not isinstance(raw, dict):
        return None
    si = raw.get("sample_identity")
    if not isinstance(si, dict):
        return None
    out = {k: (v[0] if isinstance(v, list) and len(v) == 1 else v) for k, v in si.items()}
    try:
        out["schema"] = int(out.get("schema"))
        out["n"] = int(out.get("n"))
    except (TypeError, ValueError):
        return None
    return out
