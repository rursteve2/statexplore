"""v1.9.0: the SYNTHETIC admissions of the time-to-event lessons (S01-S03).

200 simulated admissions, followed for at most 30 days, end with a first restraint, a discharge without restraint, or the
end of observation. Same random stream as tests/fixtures/v190/survival/make_reference.py (cohort.csv), so the worked
examples are compared with reference values that were calculated without R and without StatExplore.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .datasets import DatasetSpec, Var, _rng

STATUS = ("Still observed", "Restraint", "Discharge")          # codes 0, 1, 2 of the reference table
ADMISSION = ("Elective", "Emergency")                          # codes 0, 1


def _frame(seed: int) -> pd.DataFrame:
    g, n = _rng(seed), 200
    group = g.permutation(np.repeat([0, 1], n // 2))
    age = np.round(np.clip(g.normal(70, 11, n), 30, 98), 1)
    unit = g.choice(list("ABC"), n, p=[.4, .35, .25])
    b, c = unit == "B", unit == "C"
    rate1 = .035 * np.exp(.75 * group + .02 * (age - 70) + .30 * b - .25 * c)
    rate2 = .035 * np.exp(-.30 * group - .015 * (age - 70) + .20 * c)
    t1, t2 = g.exponential(1 / rate1), g.exponential(1 / rate2)
    end = np.minimum(g.exponential(60, n), 30)
    day = np.ceil(np.minimum(np.minimum(t1, t2), end)).astype(int)
    status = np.where((t1 <= t2) & (t1 <= end), 1, np.where((t2 < t1) & (t2 <= end), 2, 0))
    return pd.DataFrame({"id": np.arange(1, n + 1), "day": day, "ending": np.array(STATUS)[status],
                         "admission": np.array(ADMISSION)[group], "age": age, "unit": unit})


SPEC = DatasetSpec(
    "ds.restraint_admissions", "Synthetic admissions: days to first restraint or discharge", "nursing", 19101,
    "One row per admission (200 independent admissions). Day 0 is the admission. Observation ends with the first restraint, "
    "with discharge before any restraint, or after at most 30 days.",
    "Constant event rates. Restraint: log hazard ratio 0.75 for emergency admission, 0.02 per year of age, 0.30 for unit B and "
    "-0.25 for unit C. Discharge: -0.30 for emergency admission.",
    {"id": Var("Admission number", "id", "id"),
     "day": Var("Days from admission to the end of observation", "time", "outcome", "days"),
     "ending": Var("How the observation ended", "nominal", "outcome", levels=STATUS),
     "admission": Var("Kind of admission", "binary", "group", levels=ADMISSION),
     "age": Var("Age", "continuous", "covariate", "years"),
     "unit": Var("Unit", "nominal", "covariate", levels=("A", "B", "C"))},
    _frame)

SURV_DATASETS: dict[str, DatasetSpec] = {SPEC.id: SPEC}

from . import datasets as _D  # noqa: E402

for _s in SURV_DATASETS.values():
    if _D.DATASETS.get(_s.id, _s) is not _s:
        raise ValueError(f"duplicate teaching dataset {_s.id}")
    _D.DATASETS[_s.id] = _s
