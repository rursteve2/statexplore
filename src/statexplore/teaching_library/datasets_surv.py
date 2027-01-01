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



def _mobility_rows(g: np.random.Generator) -> pd.DataFrame:
    """Rows (start, stop] per person; same random stream as startstop.csv of tests/fixtures/v190/extensions."""
    rows, pid = [], 0
    while pid < 150:
        age = round(float(np.clip(g.normal(65, 10), 35, 92)), 1)
        site = str(g.choice(["north", "south", "west"], p=[.4, .35, .25]))
        entry = int(g.integers(1, 9)) if g.random() < .25 else 0
        switch = int(g.integers(2, 20)) if g.random() < .6 else 999
        end, event, t = int(min(40, np.ceil(g.exponential(35)))), 0, 0
        while t < end:
            t += 1
            lp = .03 * (age - 65) - .8 * (t > switch) + {"north": 0, "south": .4, "west": -.3}[site]
            if g.random() < .045 * np.exp(lp):
                event = 1
                break
        if t <= entry:                       # never under observation
            continue
        pid += 1
        cuts = {switch} if entry < switch < t else set()
        room = [c for c in range(entry + 1, t) if c not in cuts]
        extra = min(int(g.integers(0, 3)), len(room))
        cuts |= {int(c) for c in g.choice(room, extra, replace=False)} if extra else set()
        edge = [entry, *sorted(cuts), t]
        for a, b in zip(edge[:-1], edge[1:]):
            rows.append((pid, a, b, FALL[event if b == t else 0], STARTED[int(a >= switch)], age, site))
    return pd.DataFrame(rows, columns=["id", "start", "stop", "ending", "programme", "age", "site"])


def _mobility(seed: int) -> pd.DataFrame:
    return _mobility_rows(_rng(seed))


def _readmission(seed: int) -> pd.DataFrame:
    """Same random stream as aft.csv of that fixture, which draws two other tables first."""
    g, n, late = _rng(seed), 150, 0
    _mobility_rows(g)
    while late < 120:                        # the late-entry table of the fixture, not used here
        x = int(g.random() < .5)
        entry = 0 if g.random() < .45 else int(g.integers(1, 21))
        t = int(np.ceil(g.exponential(1 / (.035 * np.exp(.6 * x)))))
        late += min(t, entry + int(np.ceil(min(g.exponential(45), 40)))) > entry
    grp = g.permutation(np.repeat([0, 1], n // 2))
    age = np.round(np.clip(g.normal(60, 12, n), 25, 90), 1)
    t = np.exp(3.2 + .45 * grp - .015 * (age - 60) + .7 * np.log(g.exponential(1, n)))
    end = g.uniform(5, 85, n)
    return pd.DataFrame({"id": np.arange(1, n + 1), "days": np.maximum(np.round(np.minimum(t, end), 3), .001),
                         "ending": np.array(READMITTED)[(t <= end).astype(int)], "programme": np.array(PROGRAMME)[grp], "age": age})


FALL, STARTED = ("No fall", "Fall"), ("Not started", "Started")
READMITTED, PROGRAMME = ("Not readmitted", "Readmitted"), ("No programme", "Programme")
MOBILITY = DatasetSpec(
    "ds.falls_start_stop", "Synthetic stays: falls before and after the start of a mobility programme", "nursing", 19102,
    "Several rows per person (150 persons). Each row covers the days after start up to and including stop, in which nothing changes. Some "
    "persons come under observation late. A fall can only end the last row of a person.",
    "Daily risk of a fall 0.045. Log hazard ratio of the running programme -0.8, of one year of age 0.03, of site south 0.4, west -0.3.",
    {"id": Var("Person", "nominal", "covariate"), "start": Var("Start of the row (day)", "time", "covariate", "days"),
     "stop": Var("End of the row (day)", "time", "outcome", "days"), "ending": Var("How the row ended", "binary", "outcome", levels=FALL),
     "programme": Var("Mobility programme at the start of the row", "binary", "group", levels=STARTED),
     "age": Var("Age", "continuous", "covariate", "years"), "site": Var("Site", "nominal", "covariate", levels=("north", "south", "west"))},
    _mobility)
READMISSION = DatasetSpec(
    "ds.readmission_times", "Synthetic discharges: days until readmission with and without a programme", "nursing", 19102,
    "One row per discharged patient (150 patients), observed until readmission or the end of the study.",
    "Weibull times with scale 0.7. Log time ratio of the programme 0.45, of one year of age -0.015.",
    {"id": Var("Patient", "id", "id"), "days": Var("Days from discharge to the end of observation", "time", "outcome", "days"),
     "ending": Var("How the observation ended", "binary", "outcome", levels=READMITTED),
     "programme": Var("Follow-up programme", "binary", "group", levels=PROGRAMME), "age": Var("Age", "continuous", "covariate", "years")},
    _readmission)
SURV_DATASETS: dict[str, DatasetSpec] = {s.id: s for s in (SPEC, MOBILITY, READMISSION)}

from . import datasets as _D  # noqa: E402

for _s in SURV_DATASETS.values():
    if _D.DATASETS.get(_s.id, _s) is not _s:
        raise ValueError(f"duplicate teaching dataset {_s.id}")
    _D.DATASETS[_s.id] = _s
