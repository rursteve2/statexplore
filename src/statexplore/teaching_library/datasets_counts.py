"""v1.9.0: SYNTHETIC tables of the count and diagnostic-accuracy lessons (N01-N03, D01, D02R). Same random streams as counts2.csv and
roc200.csv of tests/fixtures/v190 (independent reference values)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .datasets import DatasetSpec, Var, _rng

TRAINING = ("No training", "Training")
AGITATED = ("Not agitated", "Agitated")


def _initiations(seed: int) -> pd.DataFrame:
    g, n = _rng(seed), 400
    group, x = g.integers(0, 2, n), np.round(g.normal(0, 1, n), 2)
    unit, hours = np.array(["A", "B", "C"])[g.integers(0, 3, n)], g.integers(40, 181, n)
    mu = hours / 100 * np.exp(0.8 - 0.45 * group + 0.30 * x)
    p = 1 / (1 + np.exp(-(-0.8 + 0.7 * x + 0.9 * (unit == "B") - 0.4 * (unit == "C"))))
    y = np.where(g.random(n) < p, 0, g.poisson(g.gamma(2.0, mu / 2.0)))
    return pd.DataFrame({"nurse": np.arange(1, n + 1), "initiations": y, "hours": hours, "training": np.array(TRAINING)[group], "strain": x, "unit": unit})


def _register(seed: int) -> pd.DataFrame:
    d = _initiations(seed)
    return d[d["initiations"] > 0].reset_index(drop=True)


def _screening(seed: int) -> pd.DataFrame:
    g, n = _rng(seed), 200
    ref = (g.random(n) < 0.35).astype(int)
    e = g.multivariate_normal([0, 0], [[1, .6], [.6, 1]], n)
    a = np.clip(np.round(10 + 3.0 * ref + 3 * e[:, 0]), 0, 20)
    b = np.round(50 + 6.0 * ref + 10 * e[:, 1])
    idx, r = g.permutation(n), np.array(AGITATED, dtype=object)[ref]
    r[idx[:5]], a[idx[5:12]], b[idx[10:18]] = None, np.nan, np.nan
    return pd.DataFrame({"person": np.arange(1, n + 1), "rating": r, "short_score": a, "long_score": b})


_N = {"nurse": Var("Nurse", "id", "id"), "initiations": Var("Restraint initiations in the period", "count", "outcome", "events"),
      "hours": Var("Hours worked in the period", "continuous", "exposure", "hours"), "training": Var("De-escalation training", "binary", "group", levels=TRAINING),
      "strain": Var("Work strain (standardised)", "continuous", "covariate"), "unit": Var("Unit", "nominal", "covariate", levels=("A", "B", "C"))}
COUNTS = DatasetSpec(
    "ds.restraint_initiations", "Synthetic nurses: restraint initiations and hours worked", "nursing", 19102,
    "One row per nurse (400 independent nurses), one period.",
    "Extra zeros: logit -0.8 + 0.7 strain + 0.9 (unit B) - 0.4 (unit C). Other counts: NB2 with theta 2, rate per 100 hours exp(0.8 - 0.45 training + 0.30 strain).",
    _N, _initiations)
REGISTER = DatasetSpec(
    "ds.initiation_register", "Synthetic register: nurses with at least one restraint initiation", "nursing", 19102,
    "The register lists only nurses with at least one initiation, so a count of 0 cannot occur in it.", "The rows with a count above 0 of ds.restraint_initiations.",
    dict(_N), _register)
SCREENING = DatasetSpec(
    "ds.agitation_screening", "Synthetic patients: two agitation scores and an independent rating", "nursing", 19103,
    "One row per patient (200 patients). An independent rater judged agitation at the same time, without knowing the scores. Some values are missing.",
    "About 35 percent agitated. Short score 10 + 3 (agitated), SD 3; long score 50 + 6 (agitated), SD 10; correlation 0.6.",
    {"person": Var("Patient", "id", "id"), "rating": Var("Independent rating", "binary", "outcome", levels=AGITATED),
     "short_score": Var("Short agitation score", "continuous", "predictor", "points"), "long_score": Var("Long agitation score", "continuous", "predictor", "points")},
    _screening)
DATASETS_190 = {s.id: s for s in (COUNTS, REGISTER, SCREENING)}

from . import datasets as _D  # noqa: E402

for _s in DATASETS_190.values():
    if _D.DATASETS.get(_s.id, _s) is not _s:
        raise ValueError(f"duplicate teaching dataset {_s.id}")
    _D.DATASETS[_s.id] = _s
