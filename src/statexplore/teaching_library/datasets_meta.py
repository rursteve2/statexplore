"""v1.8.0: the INVENTED study table of the meta-analysis lesson.

Twelve invented ward studies compare staff training with usual care. The outcome is the number of patients who were
restrained at least once in 30 days. Every number was made up for teaching: no study, hospital, ward or patient is real.
The values are fixed (no random numbers), so the seed has no effect.
"""
from __future__ import annotations

import pandas as pd

from .datasets import DatasetSpec, Var

INVENTED_TEXT = ("Invented teaching data: the twelve studies, their names and all counts were made up. They describe no "
                 "real study, ward or patient.")
# study, cohort, setting, events and patients with training, events and patients with usual care
STUDIES = (
    ("Ward-01", "C1", "Acute", 12, 90, 21, 95), ("Ward-02", "C2", "General", 18, 110, 24, 112),
    ("Ward-03", "C3", "Acute", 7, 80, 16, 86), ("Ward-04", "C4", "General", 23, 125, 21, 120),
    ("Ward-05", "C5", "Acute", 11, 101, 25, 100), ("Ward-06", "C6", "General", 16, 94, 18, 92),
    ("Ward-07", "C7", "Acute", 8, 75, 20, 80), ("Ward-08", "C8", "General", 28, 150, 27, 149),
    ("Ward-09", "C9", "Acute", 14, 98, 16, 103), ("Ward-10", "C10", "General", 9, 88, 20, 89),
    ("Ward-11", "C11", "Acute", 31, 165, 30, 161), ("Ward-12", "C12", "General", 11, 95, 25, 96))
COLUMNS = ("study", "cohort", "setting", "event_T", "total_T", "event_C", "total_C", "days")


def _frame(_seed: int) -> pd.DataFrame:
    return pd.DataFrame([(*r, 30) for r in STUDIES], columns=list(COLUMNS))


SPEC = DatasetSpec(
    "ds.meta_training_restraint", "Invented studies: staff training and patient restraint (twelve studies)", "nursing",
    180001,
    "One row per study: twelve invented parallel-group ward studies compare staff training (T) with usual care (C). The "
    "outcome is the number of different patients restrained at least once in 30 days. " + INVENTED_TEXT,
    "Fixed invented counts, no random numbers and no built-in true value.",
    {"study": Var("Study name (invented)", "id", "id"),
     "cohort": Var("Patient group identifier (invented)", "nominal", "covariate"),
     "setting": Var("Kind of ward (invented)", "binary", "group", levels=("Acute", "General")),
     "event_T": Var("Patients restrained at least once, training", "count", "outcome", "patients"),
     "total_T": Var("Patients in the training group", "count", "covariate", "patients"),
     "event_C": Var("Patients restrained at least once, usual care", "count", "outcome", "patients"),
     "total_C": Var("Patients in the usual-care group", "count", "covariate", "patients"),
     "days": Var("Time window", "count", "covariate", "days")},
    _frame, notes=(INVENTED_TEXT,))

META_DATASETS: dict[str, DatasetSpec] = {SPEC.id: SPEC}

from . import datasets as _D  # noqa: E402

for _s in META_DATASETS.values():
    if _D.DATASETS.get(_s.id, _s) is not _s:
        raise ValueError(f"duplicate teaching dataset {_s.id}")
    _D.DATASETS[_s.id] = _s
