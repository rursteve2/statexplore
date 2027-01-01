"""v1.9.0: does a stored result still describe the project's data?

run_analysis records for the analyses of v1.9.0 (AnalysisSpec.track_data) a fingerprint of exactly what the analysis read: the kept rows, the values
of its variables after missing codes and derivations, and their coding. A change of anything else (another variable, a new derived variable) leaves
the result current. A result that is out of date stays readable with the reason; it is not exported. Results without a record are not judged."""
from __future__ import annotations

from typing import Any

from .identity import IdentityError, _level, digest, values_digest

KEY, SCHEMA = "data_used", 1


def _parts(ds: Any, names: list[str]) -> dict[str, str]:
    frame = ds.analysis_frame(names)
    coding = []
    for n in names:
        v = ds.var(n)
        levels = ds.levels(n) if v.is_categorical else None
        ref = v.reference_level if levels and v.reference_level in levels else None      # as the R load script uses it
        coding.append([n, str(getattr(v.measure, "value", v.measure)),
                       None if levels is None else [[_level(x), str(v.value_labels.get(x, ""))] for x in levels],
                       None if ref is None else _level(ref)])
    return {"rows": digest([str(i) for i in frame.index]), "values": values_digest(frame), "coding": digest(coding)}


def record(ds: Any, names: list[str]) -> dict[str, Any] | None:
    names = list(dict.fromkeys(names))
    try:
        return {"schema": SCHEMA, "names": names, **_parts(ds, names)}
    except IdentityError:
        return None


def problem(result: Any, ds: Any) -> str:
    """"" = current (or not recorded); otherwise why the result is out of date."""
    values = getattr(result, "values", None)
    rec = values.get(KEY) if isinstance(values, dict) else None
    if not isinstance(rec, dict) or ds is None:
        return ""
    names = rec.get("names")
    if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
        return "its record of the data it used is damaged"
    gone = [n for n in names if n not in ds.variables and n not in ds.derived]
    if gone:
        return f"the project no longer has {', '.join(map(repr, gone))}"
    try:
        now = _parts(ds, names)
    except (IdentityError, KeyError, ValueError) as e:
        return f"the variables it used cannot be read ({e})"
    if rec.get("rows") != now["rows"]:
        return "other rows are selected now (filters or holdout)"
    if rec.get("values") != now["values"]:
        return "values or missing codes of its variables changed"
    return "the coding, labels or reference category of its variables changed" if rec.get("coding") != now["coding"] else ""


def out_of_date(result: Any, ds: Any) -> str:
    why = problem(result, ds)
    return f"{why}. Run the analysis again, or restore the earlier data settings" if why else ""
