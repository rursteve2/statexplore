"""v1.8.0: the meta-analysis worked example on the INVENTED studies of datasets_meta.py (surface "meta")."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .datasets_meta import INVENTED_TEXT, SPEC, STUDIES

EXAMPLE_ID = "ex.META01"
TITLE = "Worked example: twelve invented studies of staff training and patient restraint"
INVENTED = "These studies are invented for teaching. They are not real research."
STEPS = (
    "Load the teaching dataset 'Invented studies: staff training and patient restraint'. No study in it is real.",
    "Meta-analysis, step Define: outcome 'restrained at least once in 30 days', measure risk ratio.",
    "Step Map: assign study, cohort, the two event counts and the two totals. Training is the intervention. Confirm the "
    "direction.",
    "Step Check: twelve independent studies, no zero cells, nothing excluded.",
    "Step Specify: random effects (REML) with the modified Knapp-Hartung interval. Choose the model from the question, not "
    "from a test.",
    "Run. Read the pooled risk ratio, its confidence interval and the prediction interval together.",
)
INTERPRETATION = (
    "In these invented studies the risk of restraint was lower with training on average, and the confidence interval of the "
    "mean does not include 1. The prediction interval includes 1: a new, similar study could have a true effect in either "
    "direction. The numbers do not show why the studies differ and support no decision about care. " + INVENTED_TEXT)
COLUMN_ROLES = {"study": "study", "cohort": "cohort", "event_t": "event_T", "total_t": "total_T", "event_c": "event_C",
                "total_c": "total_C", "time": "days", "moderator": "setting"}


def synthesis(**kw: Any):
    from ..analysis.meta import Synthesis

    q = {"population": "patients of invented wards", "intervention": "staff training", "comparator": "usual care",
         "outcome": "restrained at least once in 30 days", "design": "parallel groups", "time_window": "30 days",
         "unit": "patient", "better": "lower"}
    return Synthesis(**{"kind": "binary", "measure": "RR", "columns": dict(COLUMN_ROLES), "direction_confirmed": True,
                        "question": q, **kw}).validate()


def to_dataset(folder: Any) -> Any:
    """Import the invented study table into a NEW dataset. `folder`: a private writable directory."""
    from ..core.importers import import_file

    Path(folder).mkdir(parents=True, exist_ok=True)
    p = Path(folder) / "invented_meta_studies.csv"
    p.write_text(SPEC.csv_text(), encoding="utf-8", newline="")
    return import_file(p)


def is_example_result(contract: dict[str, Any]) -> bool:
    """Do all counted studies come from the invented table (either direction)?"""
    if (contract.get("synthesis") or {}).get("kind") != "binary":
        return False
    known = {tuple(map(float, r[3:7])) for r in STUDIES}
    known |= {(c, d, a, b) for a, b, c, d in known}
    cells = [x.get("cells") or {} for x in contract.get("studies") or [] if x.get("state") == "included"]
    rows = [tuple(c.get(k) for k in ("event_t", "total_t", "event_c", "total_c")) for c in cells]
    return bool(rows) and all(r in known for r in rows)
